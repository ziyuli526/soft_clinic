"""認證授權（計劃書 3.2、6.4、6.9）。

路由上這樣用：
    @bp.get("/appointments")
    @require_role("patient")
    def list_my_appointments():
        pid = current_patient_id()
        ...
g.user 是目前登入者（users 整列，每次請求從資料庫重讀，停用立即生效）。
權杖帶密碼版本 pwv，改密碼後舊權杖一律 UNAUTHORIZED。
"""
import hashlib
import hmac
import time
from functools import wraps

import bcrypt
import jwt
from flask import current_app, g, request

from db import fetch_one
from errors import ApiError


def hash_password(pw):
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(10)).decode()


# 帳號不存在或沒有密碼時，拿這個雜湊跑一次 bcrypt，讓回應時間與「帳號存在但密碼錯」一致，
# 避免由時間差推斷哪些 email 已註冊（計劃書 6.9）。
_DUMMY_HASH = bcrypt.hashpw(b"clinic-dummy-password", bcrypt.gensalt(10))


def check_password(pw, hashed):
    if not hashed:
        bcrypt.checkpw(pw.encode(), _DUMMY_HASH)
        return False
    return bcrypt.checkpw(pw.encode(), hashed.encode())


def _secret():
    return current_app.config["CFG"]["app"]["jwt_secret"]


def password_version(password_hash):
    """權杖裡的密碼版本：密碼雜湊的 HMAC 前 16 碼。改密碼後雜湊改變，舊權杖隨之失效。"""
    return hmac.new(_secret().encode(), (password_hash or "").encode(), hashlib.sha256).hexdigest()[:16]


def issue_token(user_id, password_hash):
    days = current_app.config["CFG"]["app"].getint("token_days", 7)
    payload = {"user_id": user_id, "pwv": password_version(password_hash), "exp": int(time.time()) + days * 86400}
    return jwt.encode(payload, _secret(), algorithm="HS256")


def decode_token(token):
    try:
        claims = jwt.decode(token, _secret(), algorithms=["HS256"], options={"require": ["exp"]})
        return int(claims["user_id"]), str(claims["pwv"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise ApiError("UNAUTHORIZED")


def _load_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError("UNAUTHORIZED")
    user_id, pwv = decode_token(header[7:])
    user = fetch_one(
        "SELECT user_id, name, email, role, phone, is_active, password_hash FROM users WHERE user_id = %s",
        (user_id,),
    )
    if not user or not hmac.compare_digest(pwv, password_version(user.pop("password_hash"))):
        raise ApiError("UNAUTHORIZED")
    if not user["is_active"]:
        raise ApiError("ACCOUNT_DISABLED")
    g.user = user


def require_auth(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        _load_user()
        return fn(*a, **kw)
    return wrapper


def require_role(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            _load_user()
            if g.user["role"] not in roles:
                raise ApiError("FORBIDDEN")
            return fn(*a, **kw)
        return wrapper
    return deco


def current_patient_id():
    """病患的 patient_id 一律由權杖推得，不採用前端傳入的值。"""
    if "patient_id" not in g:
        row = fetch_one("SELECT patient_id FROM patient_profiles WHERE user_id = %s", (g.user["user_id"],))
        if not row:
            raise ApiError("FORBIDDEN")
        g.patient_id = row["patient_id"]
    return g.patient_id


def current_doctor_id():
    if "doctor_id" not in g:
        row = fetch_one("SELECT doctor_id FROM doctors WHERE user_id = %s", (g.user["user_id"],))
        if not row:
            raise ApiError("FORBIDDEN")
        g.doctor_id = row["doctor_id"]
    return g.doctor_id
