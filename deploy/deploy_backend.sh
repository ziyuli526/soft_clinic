#!/usr/bin/env bash
# 在自己的電腦（Windows 的 Git Bash，或 macOS／Linux 終端機）執行：把後端程式碼上傳到 EC2。
#
#   bash deploy/deploy_backend.sh <EC2 主機> [pem 路徑]
#   例：bash deploy/deploy_backend.sh 3.222.111.10 ~/.ssh/labsuser.pem
#
#   <EC2 主機>  Elastic IP 或 EC2 公有 DNS（使用者固定是 ubuntu）
#   [pem 路徑]  Learner Lab 下載的 labsuser.pem，預設 ~/.ssh/labsuser.pem
#
# 做的事：
#   1. 用 tar 打包 backend/、db/、deploy/（排除 .venv、__pycache__、db.ini 等），scp 到 EC2 的 /tmp
#   2. 在 EC2 上解壓到 /opt/clinic（舊的 backend/、db/、deploy/ 整個換掉，但保留 backend/db.ini）
#   3. 若 EC2 已經跑過 setup_ec2.sh：pip install、重啟 clinic 服務、curl /api/health 驗證
#      若還沒：提示登入後執行 sudo bash /opt/clinic/deploy/setup_ec2.sh
set -euo pipefail

# ---- 設定 -------------------------------------------------------------
HOST="${1:-}"
PEM="${2:-$HOME/.ssh/labsuser.pem}"
SSH_USER=ubuntu
REMOTE_DIR=/opt/clinic
REMOTE_TGZ=/tmp/clinic-backend.tgz
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_TGZ="${TMPDIR:-/tmp}/clinic-backend.tgz"
SSH_OPTS=(-i "$PEM" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15)
# -----------------------------------------------------------------------

if [[ -z "$HOST" ]]; then
  echo "用法：bash $0 <EC2 主機> [pem 路徑]" >&2
  exit 2
fi
if [[ ! -f "$PEM" ]]; then
  echo "找不到金鑰 $PEM（從 Learner Lab 的 AWS Details → Download PEM 下載）" >&2
  exit 1
fi
chmod 400 "$PEM" 2>/dev/null || true

echo "==> 打包 backend/ db/ deploy/"
cd "$REPO_ROOT"
tar -czf "$LOCAL_TGZ" \
  --exclude='.venv' --exclude='venv' --exclude='__pycache__' --exclude='*.pyc' \
  --exclude='.pytest_cache' --exclude='backend/db.ini' --exclude='backend/db.*.ini' \
  --exclude='*.pem' --exclude='.env' \
  backend db deploy
ls -l "$LOCAL_TGZ"

echo "==> 上傳到 $SSH_USER@$HOST"
scp "${SSH_OPTS[@]}" "$LOCAL_TGZ" "$SSH_USER@$HOST:$REMOTE_TGZ"

echo "==> 在 EC2 上解壓並重啟"
# 遠端腳本用單引號 heredoc，變數由參數傳入
ssh "${SSH_OPTS[@]}" "$SSH_USER@$HOST" bash -s -- "$REMOTE_DIR" "$REMOTE_TGZ" <<'REMOTE'
set -euo pipefail
APP_DIR="$1"; TGZ="$2"; KEEP="$APP_DIR/.db.ini.keep"

sudo mkdir -p "$APP_DIR"
sudo chown ubuntu:ubuntu "$APP_DIR"
cd "$APP_DIR"

# 上次中途失敗留下的 db.ini 備份，先放回去
if [[ -f "$KEEP" && ! -f backend/db.ini ]]; then mkdir -p backend; mv "$KEEP" backend/db.ini; fi
if [[ -f backend/db.ini ]]; then mv backend/db.ini "$KEEP"; fi

rm -rf backend db deploy
tar -xzf "$TGZ"
# Windows（core.autocrlf=true）打包時可能帶 CRLF，Linux 上的腳本與設定一律轉成 LF
find deploy -type f -exec sed -i 's/\r$//' {} +

if [[ -f "$KEEP" ]]; then mv "$KEEP" backend/db.ini; chmod 600 backend/db.ini; fi
# 舊版 db.ini 沒有 proxy_hops：補上 1（API Gateway → nginx），登入失敗節流才看得到使用者 IP
if [[ -f backend/db.ini ]] && ! grep -q '^proxy_hops' backend/db.ini; then
  sed -i '/^\[app\]/a proxy_hops = 1' backend/db.ini
fi
rm -f "$TGZ"

if [[ ! -x venv/bin/python || ! -f /etc/systemd/system/clinic.service ]]; then
  echo
  echo "第一次部署：請登入 EC2 執行初始設定："
  echo "  sudo bash $APP_DIR/deploy/setup_ec2.sh"
  exit 0
fi

venv/bin/pip install -q -r backend/requirements.txt
# deploy/ 裡的 nginx 或 systemd 設定有改時同步更新
if ! cmp -s deploy/clinic.service /etc/systemd/system/clinic.service; then
  sudo install -m 644 deploy/clinic.service /etc/systemd/system/clinic.service
  sudo systemctl daemon-reload
fi
if ! cmp -s deploy/nginx.conf /etc/nginx/sites-available/clinic; then
  sudo install -m 644 deploy/nginx.conf /etc/nginx/sites-available/clinic
  sudo nginx -t && sudo systemctl reload nginx
fi
sudo systemctl restart clinic

for _ in $(seq 1 10); do
  if curl -fsS http://127.0.0.1/api/health; then echo; echo "部署完成"; exit 0; fi
  sleep 1
done
echo "health 檢查失敗，最近的日誌：" >&2
sudo journalctl -u clinic -n 40 --no-pager >&2
exit 1
REMOTE
