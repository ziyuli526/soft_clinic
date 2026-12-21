#!/usr/bin/env bash
# 在 EC2 上執行（以 ubuntu 身分即可，不需要 sudo）：初始化或檢查 RDS 上的資料庫。
#
#   bash /opt/clinic/deploy/init_db.sh check   只測試連線，顯示版本、字元集、時區、今天日期（不改資料）
#   bash /opt/clinic/deploy/init_db.sh reset   刪除並重建資料庫：schema.sql + seed.sql（測試帳號、7 天排班）
#   bash /opt/clinic/deploy/init_db.sh demo    reset 後再載入 demo.sql（展示資料），並做一致性檢查
#
# reset / demo 會清空 db.ini 指定的資料庫，執行前要輸入 yes 確認。
# 連線設定取自正式 db.ini（CLINIC_CONFIG），與 gunicorn 用的是同一份。
set -euo pipefail

# ---- 設定 -------------------------------------------------------------
APP_DIR=/opt/clinic
BACKEND="$APP_DIR/backend"
PY="$APP_DIR/venv/bin/python"
export CLINIC_CONFIG="${CLINIC_CONFIG:-$BACKEND/db.ini}"
# -----------------------------------------------------------------------

MODE="${1:-}"
case "$MODE" in
  check|reset|demo) ;;
  *) echo "用法：bash $0 check|reset|demo" >&2; exit 2 ;;
esac

if [[ ! -r "$CLINIC_CONFIG" ]]; then
  echo "讀不到 $CLINIC_CONFIG（不存在或權限不足）。先執行 sudo bash $APP_DIR/deploy/setup_ec2.sh" >&2
  exit 1
fi
cd "$BACKEND"

if [[ "$MODE" == "check" ]]; then
  "$PY" - <<'PY'
from db import connect, load_config
cfg = load_config()
m = cfg["mysql"]
print(f"連線 {m.get('user')}@{m.get('host')}:{m.get('port', '3306')} ...")
conn = connect(cfg, database=False)
with conn.cursor() as cur:
    cur.execute("SELECT VERSION() AS v, @@character_set_server AS cs, @@collation_server AS co, "
                "@@session.time_zone AS tz, @@global.time_zone AS gtz, NOW() AS now, CURDATE() AS today")
    r = cur.fetchone()
    print(f"版本：{r['v']}")
    print(f"伺服器字元集：{r['cs']} / {r['co']}（建議 utf8mb4 / utf8mb4_unicode_ci；資料庫本身由 reset 以 utf8mb4 建立）")
    print(f"時區：本連線 {r['tz']}（應為 +08:00），伺服器預設 {r['gtz']}")
    print(f"資料庫時間：{r['now']}，今天：{r['today']}（應為台灣日期）")
    cur.execute("SHOW DATABASES LIKE %s", (m["database"],))
    exists = cur.fetchone() is not None
    print(f"資料庫 {m['database']}：{'已存在' if exists else '尚未建立（請執行 reset 或 demo）'}")
    if exists:
        conn.select_db(m["database"])
        cur.execute("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = %s", (m["database"],))
        print(f"資料表數：{cur.fetchone()['n']}")
conn.close()
print("連線正常")
PY
  exit 0
fi

DB_NAME="$("$PY" -c 'from db import load_config; print(load_config()["mysql"]["database"])')"
echo "即將【刪除並重建】資料庫 $DB_NAME（設定檔 $CLINIC_CONFIG），所有資料會消失。"
read -r -p "確定請輸入 yes：" answer
if [[ "$answer" != "yes" ]]; then
  echo "已取消"
  exit 1
fi

if [[ "$MODE" == "reset" ]]; then
  "$PY" scripts/reset_db.py
else
  "$PY" scripts/load_demo.py --check
fi
echo "完成。可用 curl -s http://127.0.0.1/api/health 與瀏覽器登入確認。"
