"""重建資料庫：刪除後重新執行 db/schema.sql 與初始資料（預設 db/seed.sql）。

    .venv/Scripts/python scripts/reset_db.py            重建 db.ini 指定的資料庫
    .venv/Scripts/python scripts/reset_db.py clinic_test
"""
import sys
from pathlib import Path

import pymysql
from pymysql.constants import CLIENT

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import connect, load_config  # noqa: E402

DB_DIR = Path(__file__).resolve().parents[2] / "db"


def run_file(conn, path):
    with conn.cursor() as cur:
        cur.execute(path.read_text(encoding="utf-8"))
        while cur.nextset():
            pass


def reset(cfg, database=None, seed=None):
    name = database or cfg["mysql"]["database"]
    conn = connect(cfg, database=False, client_flag=CLIENT.MULTI_STATEMENTS)
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{name}`")
            cur.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.select_db(name)
        run_file(conn, DB_DIR / "schema.sql")
        run_file(conn, seed or DB_DIR / "seed.sql")
    finally:
        conn.close()
    return name


if __name__ == "__main__":
    name = reset(load_config(), sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"資料庫 {name} 已重建")
