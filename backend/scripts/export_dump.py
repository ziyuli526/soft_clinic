"""產生 03_database_dump.sql：把 db/schema.sql、db/seed.sql、db/demo.sql 合成一個可一鍵匯入的還原檔。

    .venv/Scripts/python scripts/export_dump.py

改了 db/ 底下任何一個檔案後重新執行，還原檔就會跟著更新。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.reset_db import DB_DIR  # noqa: E402

OUT = DB_DIR.parent / "03_database_dump.sql"

# 子表在前、父表在後，不需要關閉外鍵檢查
TABLES = ["notifications", "prescriptions", "medicines", "medical_records", "payments", "appointments",
          "patient_profiles", "queue_status", "schedules", "doctors", "departments", "users"]

HEADER = """-- =============================================================================
-- 03_database_dump.sql — 診所線上掛號與候診系統（第 6 組）資料庫還原腳本
-- -----------------------------------------------------------------------------
-- 由 backend/scripts/export_dump.py 從 db/schema.sql、db/seed.sql、db/demo.sql 產生，請勿手動修改。
--
-- 內容：完整結構（12 張資料表、主鍵、外鍵、唯一鍵與索引、CHECK 約束，utf8mb4 / utf8mb4_unicode_ci）
--       ＋ 展示資料（INSERT INTO）。
-- 環境：MariaDB 10.6 以上（以 MariaDB 10.11 實測）
--
-- 匯入方式（擇一）：
--   命令列   mysql -u root -p < 03_database_dump.sql
--   phpMyAdmin / HeidiSQL：直接匯入／執行本檔（會自動建立並切換到 clinic 資料庫）
--
-- 本檔可重複執行：會先刪除 clinic 資料庫內這 12 張表再重建，不影響其他資料庫。
-- 日期一律以「匯入當天」推算（過去 14 天歷史 ＋ 今天起 7 天排班），任何一天匯入都能直接演示。
--
-- 測試帳號（密碼皆為 Passw0rd!，以 bcrypt 雜湊儲存）
{accounts}
-- =============================================================================
"""


def strip_header(sql):
    """去掉各檔案開頭的註解與 SET NAMES / time_zone，統一由還原檔開頭設定。"""
    lines = sql.replace("\r\n", "\n").split("\n")
    while lines and (lines[0].startswith("--") or not lines[0].strip()):
        lines.pop(0)
    body = "\n".join(lines)
    return re.sub(r"^SET (NAMES utf8mb4|time_zone = '\+08:00');\n", "", body, flags=re.M).strip()


def accounts(seed, demo):
    emails = re.findall(r"'([\w.]+@example\.com)'", seed + demo)
    roles = [("管理員", "admin"), ("櫃檯", "counter"), ("醫師", "doctor"), ("病患", "patient")]
    out = []
    for label, key in roles:
        found = [e for e in emails if e.startswith(key)]
        text = found[0] if len(found) == 1 else f"{found[0]} ～ {found[-1]}"
        out.append(f"--   {label}  {text}")
    return "\n".join(out)


def main():
    schema, seed, demo = ((DB_DIR / f).read_text(encoding="utf-8") for f in ("schema.sql", "seed.sql", "demo.sql"))
    parts = [
        HEADER.format(accounts=accounts(seed, demo)),
        "SET NAMES utf8mb4;\nSET time_zone = '+08:00';\n",
        "CREATE DATABASE IF NOT EXISTS `clinic` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\nUSE `clinic`;\n",
        "-- 刪除舊表 ---------------------------------------------------------------------\n"
        + "\n".join(f"DROP TABLE IF EXISTS `{t}`;" for t in TABLES) + "\n",
        "-- 建立資料表（db/schema.sql）--------------------------------------------------\n" + strip_header(schema) + "\n",
        "-- 初始資料（db/seed.sql）-------------------------------------------------------\n" + strip_header(seed) + "\n",
        "-- 展示資料（db/demo.sql）-------------------------------------------------------\n" + strip_header(demo) + "\n",
    ]
    OUT.write_text("\n".join(parts), encoding="utf-8", newline="\n")
    print(f"已產生 {OUT}")


if __name__ == "__main__":
    main()
