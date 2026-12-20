"""資料存取層：讀設定、取得連線、交易包裝、查詢小工具。

用法（在路由或 services 裡）：
    row  = fetch_one("SELECT * FROM users WHERE user_id = %s", (uid,))
    rows = fetch_all("SELECT ...", args)
    cur  = execute("UPDATE ...", args)      # cur.rowcount、cur.lastrowid
    with transaction():                     # 區塊內的 fetch/execute 都在同一個交易
        ...

規則：SQL 一律用 %s 參數，不可以用字串拼接使用者輸入。
"""
import configparser
import contextlib
import os
from pathlib import Path

import pymysql
from flask import current_app, g

BASE_DIR = Path(__file__).resolve().parent


def load_config(path=None):
    path = path or os.environ.get("CLINIC_CONFIG") or BASE_DIR / "db.ini"
    cp = configparser.ConfigParser(interpolation=None)  # 密碼可含 %
    if not cp.read(path, encoding="utf-8"):
        raise RuntimeError(f"找不到設定檔 {path}：請把 db.ini.example 複製成 db.ini")
    return cp


def connect(cfg, database=True, **kw):
    m = cfg["mysql"]
    return pymysql.connect(
        host=m.get("host", "127.0.0.1"),
        port=m.getint("port", 3306),
        user=m["user"],
        password=m.get("password", ""),
        database=m["database"] if database else None,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        init_command="SET time_zone = '+08:00'",
        # 資料庫卡住時不要讓 worker 無限等待
        connect_timeout=5,
        read_timeout=30,
        write_timeout=30,
        **kw,
    )


def get_conn():
    """每個請求共用一條連線，請求結束時關閉（見 app.py teardown）。"""
    if "db" not in g:
        g.db = connect(current_app.config["CFG"])
    return g.db


def close_conn(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


@contextlib.contextmanager
def transaction():
    conn = get_conn()
    conn.begin()
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def fetch_one(sql, args=()):
    with get_conn().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def fetch_all(sql, args=()):
    with get_conn().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def execute(sql, args=()):
    cur = get_conn().cursor()
    cur.execute(sql, args)
    cur.close()
    return cur


def in_clause(values):
    """產生 IN (%s, %s, ...) 的佔位字串，搭配 tuple(values) 當參數。"""
    return "(" + ", ".join(["%s"] * len(values)) + ")"
