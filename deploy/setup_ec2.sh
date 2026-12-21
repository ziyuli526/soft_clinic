#!/usr/bin/env bash
# 在 EC2（Ubuntu 24.04）上以 sudo 執行，第一次部署時跑一次；之後重跑也不會壞（idempotent）。
#
#   sudo bash /opt/clinic/deploy/setup_ec2.sh
#
# 前提：程式碼已由 deploy_backend.sh 上傳並解壓到 /opt/clinic（backend/、db/、deploy/）。
# 做的事：
#   1. apt 安裝 python3-venv、nginx、mariadb-client 等套件；時區設為 Asia/Taipei（只影響日誌顯示）
#   2. 建立 /opt/clinic/venv 並 pip install -r backend/requirements.txt
#   3. 若 backend/db.ini 不存在：從 db.ini.example 建立，詢問 RDS 端點、帳號、密碼，並產生隨機 jwt_secret
#   4. 安裝 nginx 設定與 systemd unit（clinic.service），啟用並啟動；
#      第一次會把 API Gateway 共用密鑰寫進 /etc/nginx/conf.d/clinic-origin.conf（權限 640，不進版控）
#
# 可用環境變數跳過互動詢問（例如：sudo DB_HOST=xxx DB_USER=admin DB_PASSWORD=yyy bash setup_ec2.sh）：
#   DB_HOST、DB_PORT（預設 3306）、DB_USER（預設 admin）、DB_PASSWORD、DB_NAME（預設 clinic）
#   PROXY_HOPS（預設 1：nginx 把 API Gateway 給的使用者 IP 放進 X-Forwarded-For）
#   ORIGIN_SECRET（API Gateway 轉發時帶的 X-Origin-Verify 值，與 create_apigw.sh 用同一個）
set -euo pipefail

# ---- 設定 -------------------------------------------------------------
APP_DIR=/opt/clinic
APP_USER=ubuntu
VENV="$APP_DIR/venv"
BACKEND="$APP_DIR/backend"
DB_INI="$BACKEND/db.ini"
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NGINX_SITE=/etc/nginx/sites-available/clinic
ORIGIN_CONF=/etc/nginx/conf.d/clinic-origin.conf
UNIT=/etc/systemd/system/clinic.service
TZ_NAME=Asia/Taipei
# -----------------------------------------------------------------------

if [[ $EUID -ne 0 ]]; then
  echo "請用 sudo 執行：sudo bash $0" >&2
  exit 1
fi
if [[ ! -f "$BACKEND/requirements.txt" ]]; then
  echo "找不到 $BACKEND/requirements.txt：請先在自己電腦執行 deploy/deploy_backend.sh 上傳程式碼" >&2
  exit 1
fi

echo "==> 1/4 安裝系統套件"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip nginx mariadb-client curl ca-certificates
timedatectl set-timezone "$TZ_NAME" || true

echo "==> 2/4 建立 Python 虛擬環境並安裝套件"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
if [[ ! -x "$VENV/bin/python" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$VENV"
fi
sudo -u "$APP_USER" "$VENV/bin/pip" install --upgrade pip
sudo -u "$APP_USER" "$VENV/bin/pip" install -r "$BACKEND/requirements.txt"

echo "==> 3/4 檢查 db.ini"
if [[ -f "$DB_INI" ]]; then
  echo "    $DB_INI 已存在，不覆蓋（要修改請 nano $DB_INI 後 sudo systemctl restart clinic）"
else
  if [[ -z "${DB_HOST:-}" ]]; then
    read -r -p "    RDS 端點（例：clinic-db.xxxx.us-east-1.rds.amazonaws.com）：" DB_HOST
  fi
  if [[ -z "${DB_USER:-}" ]]; then
    read -r -p "    RDS 主要使用者名稱 [admin]：" DB_USER
    DB_USER=${DB_USER:-admin}
  fi
  if [[ -z "${DB_PASSWORD:-}" ]]; then
    read -r -s -p "    RDS 主要密碼（輸入時不會顯示）：" DB_PASSWORD
    echo
  fi
  JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  # 用 Python 逐行替換，保留 db.ini.example 的註解；密碼含特殊字元也不會被 shell/sed 弄壞
  DB_HOST="$DB_HOST" DB_PORT="${DB_PORT:-3306}" DB_USER="$DB_USER" DB_PASSWORD="$DB_PASSWORD" \
  DB_NAME="${DB_NAME:-clinic}" JWT_SECRET="$JWT_SECRET" PROXY_HOPS="${PROXY_HOPS:-1}" \
  python3 - "$BACKEND/db.ini.example" "$DB_INI" <<'PY'
import os, re, sys
src, dst = sys.argv[1], sys.argv[2]
values = {
    "mysql": {"host": os.environ["DB_HOST"], "port": os.environ["DB_PORT"], "user": os.environ["DB_USER"],
              "password": os.environ["DB_PASSWORD"], "database": os.environ["DB_NAME"]},
    "app": {"jwt_secret": os.environ["JWT_SECRET"], "fake_now": "", "proxy_hops": os.environ["PROXY_HOPS"]},
}
section, out = None, []
for line in open(src, encoding="utf-8").read().splitlines():
    m = re.match(r"\s*\[(\w+)\]", line)
    if m:
        section = m.group(1)
    else:
        m = re.match(r"\s*(\w+)\s*=", line)
        if m and section in values and m.group(1) in values[section]:
            v = values[section][m.group(1)]
            line = f"{m.group(1)} = {v}" if v else f"{m.group(1)} ="
    out.append(line)
open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
PY
  chown "$APP_USER:$APP_USER" "$DB_INI"
  chmod 600 "$DB_INI"
  echo "    已建立 $DB_INI（jwt_secret 已隨機產生，fake_now 留空）"
fi

echo "==> 4/4 安裝 nginx 設定與 systemd 服務"
if [[ -f "$ORIGIN_CONF" && -z "${ORIGIN_SECRET:-}" ]]; then
  echo "    $ORIGIN_CONF 已存在，沿用原本的密鑰"
else
  if [[ -z "${ORIGIN_SECRET:-}" ]]; then
    read -r -s -p "    API Gateway 共用密鑰 X-Origin-Verify（輸入時不會顯示）：" ORIGIN_SECRET
    echo
  fi
  if [[ ! "$ORIGIN_SECRET" =~ ^[A-Za-z0-9]{32,}$ ]]; then
    echo "    密鑰需為 32 字元以上的英數字" >&2
    exit 1
  fi
  umask 027
  # 密鑰較長，map 的 hash bucket 要放大，否則 nginx -t 會失敗
  printf 'map_hash_bucket_size 128;\nmap $http_x_origin_verify $clinic_origin_ok {\n    default 0;\n    "%s" 1;\n}\n' "$ORIGIN_SECRET" > "$ORIGIN_CONF"
  chgrp www-data "$ORIGIN_CONF"
  umask 022
  echo "    已建立 $ORIGIN_CONF"
fi
install -m 644 "$DEPLOY_DIR/nginx.conf" "$NGINX_SITE"
ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/clinic
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable nginx
systemctl reload nginx || systemctl restart nginx

install -m 644 "$DEPLOY_DIR/clinic.service" "$UNIT"
systemctl daemon-reload
systemctl enable clinic
systemctl restart clinic

echo "==> 檢查服務"
ok=0
for _ in $(seq 1 10); do
  if curl -fsS http://127.0.0.1/api/health; then ok=1; echo; break; fi
  sleep 1
done
if [[ $ok -eq 1 ]]; then
  echo "完成：nginx → gunicorn 正常。下一步：bash $DEPLOY_DIR/init_db.sh check 測試資料庫連線"
else
  echo "health 檢查失敗，請看：sudo journalctl -u clinic -n 50 --no-pager" >&2
  exit 1
fi
