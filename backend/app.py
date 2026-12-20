"""單一入口：建立 Flask 應用、註冊路由、統一錯誤格式（計劃書 3.2）。

本機執行：  .venv/Scripts/python app.py      → http://localhost:5000/api（環境變數 PORT 可改埠號）
正式環境：  gunicorn -w 2 -b 127.0.0.1:8000 "app:create_app()"
"""
import logging
from datetime import date, datetime
from decimal import Decimal

import pymysql
from flask import Flask, jsonify
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import clock
from db import close_conn, fetch_one, load_config
from errors import ERRORS, UNIQUE_KEYS, ApiError

log = logging.getLogger("clinic")


class JSONProvider(DefaultJSONProvider):
    """日期 YYYY-MM-DD、時間 YYYY-MM-DD HH:MM:SS、金額字串兩位小數（計劃書 6.1）。"""
    ensure_ascii = False
    sort_keys = False

    @staticmethod
    def default(o):
        if isinstance(o, datetime):
            return o.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(o, date):
            return o.isoformat()
        if isinstance(o, Decimal):
            return f"{o:.2f}"
        return DefaultJSONProvider.default(o)


def api_error(code, message=None, status=None):
    s, default = ERRORS[code]
    return jsonify(code=code, message=message or default), status or s


def create_app(config_path=None, **overrides):
    app = Flask(__name__)
    app.json = JSONProvider(app)
    cfg = load_config(config_path)
    for section, values in overrides.items():  # 測試用：create_app(mysql={"database": "clinic_test"})
        for k, v in values.items():
            cfg[section][k] = str(v)
    app.config["CFG"] = cfg
    # 經反向代理時還原使用者 IP（失敗次數節流用）：CloudFront → nginx → gunicorn 為 2 層
    hops = cfg["app"].getint("proxy_hops", 0)
    if hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops)
    secret = cfg["app"].get("jwt_secret", "")
    if secret.startswith("dev-secret") or len(secret) < 32:
        log.warning("jwt_secret 仍是範本值或太短：正式環境必須換成隨機長字串，否則權杖可被偽造")
    app.config["FAKE_NOW"] = clock.parse_fake_now(cfg["app"].get("fake_now"))
    if app.config["FAKE_NOW"]:
        log.warning("fake_now 啟用：系統時間固定為 %s", app.config["FAKE_NOW"])

    from routes import admin, admin_schedules, auth, counter, doctor, notifications, patient, public, records
    for module in (auth, public, patient, notifications, records, counter, doctor, admin, admin_schedules):
        app.register_blueprint(module.bp, url_prefix="/api")

    app.teardown_appcontext(close_conn)

    @app.errorhandler(ApiError)
    def _api(e):
        return api_error(e.code, e.message)

    @app.errorhandler(pymysql.err.IntegrityError)
    def _integrity(e):
        errno, msg = e.args[0], str(e.args[1]) if len(e.args) > 1 else ""
        if errno == 1062:  # 唯一約束衝突
            for key, code in UNIQUE_KEYS.items():
                if key in msg:
                    return api_error(code)
        if errno == 1451:  # 外鍵 RESTRICT：仍有子資料
            return api_error("IN_USE")
        if errno == 4025:  # CHECK 約束
            return api_error("VALIDATION_ERROR", "資料不符合資料庫約束")
        log.exception("IntegrityError")
        return api_error("SERVER_ERROR")

    @app.errorhandler(HTTPException)
    def _http(e):
        if e.code == 404:
            return api_error("NOT_FOUND")
        if e.code == 405:
            return api_error("METHOD_NOT_ALLOWED")
        return api_error("VALIDATION_ERROR", e.description, e.code)

    @app.errorhandler(Exception)
    def _unhandled(e):
        log.exception("未捕捉的例外")
        return api_error("SERVER_ERROR")

    @app.get("/api/health")
    def health():
        """負載平衡器與前端對時用；資料庫連不上回 503，讓監控看得到。"""
        try:
            fetch_one("SELECT 1")
        except pymysql.err.MySQLError:
            log.exception("health：資料庫無法連線")
            return api_error("SERVER_ERROR", "資料庫無法連線", 503)
        return {"status": "ok", "now": clock.now()}

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    import os
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)
