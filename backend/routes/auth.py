"""/auth：註冊、登入、目前使用者、修改密碼（計劃書 6.3、6.7）。"""
from flask import Blueprint, g

import clock
from auth import check_password, hash_password, issue_token, require_auth
from db import execute, fetch_one, transaction
from ratelimit import BIND_ID, BIND_IP, LOGIN_EMAIL, LOGIN_IP, PASSWORD_USER, client_ip, clear, guard, record_failure
from errors import ApiError, bad
from validate import email, id_number as validate_id_number, json_body, one_of, opt_date, opt_str, req_str

bp = Blueprint("auth", __name__)

GENDERS = ("male", "female", "other", "unspecified")
MAX_PASSWORD_BYTES = 72  # bcrypt 只處理前 72 bytes，超過的新版 bcrypt 會直接丟錯


def _password(d, key, label="密碼"):
    pw = req_str(d, key, label, max_len=MAX_PASSWORD_BYTES)
    if len(pw.encode()) > MAX_PASSWORD_BYTES:
        raise bad(f"{label}最多 {MAX_PASSWORD_BYTES} bytes")
    if len(pw) < 8:
        raise bad(f"{label}至少 8 碼")
    return pw


def _password_matches(pw, pw_hash):
    """比對密碼；超過 72 bytes 的密碼不可能是合法密碼，直接視為不符（避免 bcrypt 丟錯變成 500）。"""
    return len(pw.encode()) <= MAX_PASSWORD_BYTES and check_password(pw, pw_hash)


@bp.post("/auth/register")
def register():
    d = json_body()
    name = req_str(d, "name", "姓名", 100)
    mail = email(d)
    pw_hash = hash_password(_password(d, "password"))
    phone = opt_str(d, "phone", "電話", 20)
    id_number = validate_id_number(d, required=False)
    birthday = opt_date(d, "birthday", "生日")
    gender = one_of(opt_str(d, "gender", "性別"), GENDERS, "性別")
    if id_number and not birthday:
        raise bad("填寫身分證號時生日為必填")

    with transaction():
        if fetch_one("SELECT 1 FROM users WHERE email = %s", (mail,)):
            raise ApiError("EMAIL_EXISTS")

        if id_number:
            existing = fetch_one(
                "SELECT p.patient_id, p.user_id, p.birthday, u.email FROM patient_profiles p "
                "JOIN users u ON u.user_id = p.user_id WHERE p.id_number = %s FOR UPDATE",
                (id_number,),
            )
            if existing:
                # 櫃檯現場建檔過：尚未綁定 email 且生日相符才綁定（計劃書 4.6）。
                # 失敗次數節流：同一身分證號、同一 IP 猜錯太多次就鎖定，擋暴力猜生日（6.9）。
                ip = client_ip()
                guard(BIND_ID, id_number)
                guard(BIND_IP, ip)
                if existing["email"] is not None or existing["birthday"] != birthday:
                    record_failure(BIND_ID, id_number)
                    record_failure(BIND_IP, ip)
                    raise ApiError("ID_NUMBER_EXISTS")
                execute(
                    "UPDATE users SET name = %s, email = %s, password_hash = %s, phone = COALESCE(%s, phone) "
                    "WHERE user_id = %s",
                    (name, mail, pw_hash, phone, existing["user_id"]),
                )
                if gender:
                    execute("UPDATE patient_profiles SET gender = %s WHERE patient_id = %s",
                            (gender, existing["patient_id"]))
                return {"user_id": existing["user_id"], "patient_id": existing["patient_id"]}, 201

        cur = execute(
            "INSERT INTO users (name, email, password_hash, role, phone, created_at) "
            "VALUES (%s, %s, %s, 'patient', %s, %s)",
            (name, mail, pw_hash, phone, clock.now()),
        )
        user_id = cur.lastrowid
        cur = execute(
            "INSERT INTO patient_profiles (user_id, id_number, birthday, gender) VALUES (%s, %s, %s, %s)",
            (user_id, id_number, birthday, gender),
        )
        return {"user_id": user_id, "patient_id": cur.lastrowid}, 201


@bp.post("/auth/login")
def login():
    d = json_body()
    mail = email(d)
    pw = req_str(d, "password", "密碼", 1000)
    ip = client_ip()
    # 鎖定期間一律 429，連正確密碼也不放行，攻擊者無法在鎖定中分辨猜中與否（6.9）
    guard(LOGIN_EMAIL, mail)
    guard(LOGIN_IP, ip)
    user = fetch_one(
        "SELECT user_id, name, role, password_hash, is_active FROM users WHERE email = %s", (mail,)
    )
    # 帳號不存在時 _password_matches 仍會跑一次 bcrypt，回應時間與密碼錯誤相同
    if not _password_matches(pw, user["password_hash"] if user else None) or not user:
        record_failure(LOGIN_EMAIL, mail)
        record_failure(LOGIN_IP, ip)
        raise ApiError("INVALID_CREDENTIALS")
    clear(LOGIN_EMAIL, mail)
    if not user["is_active"]:
        raise ApiError("ACCOUNT_DISABLED")
    return {
        "token": issue_token(user["user_id"], user["password_hash"]),
        "role": user["role"],
        "user": {"user_id": user["user_id"], "name": user["name"]},
    }


@bp.get("/auth/me")
@require_auth
def me():
    u = g.user
    out = {k: u[k] for k in ("user_id", "name", "email", "role", "phone")}
    patient = fetch_one("SELECT patient_id FROM patient_profiles WHERE user_id = %s", (u["user_id"],)) \
        if u["role"] == "patient" else None
    doctor = fetch_one(
        "SELECT doc.doctor_id, doc.title, dep.dept_id, dep.name AS dept_name FROM doctors doc "
        "JOIN departments dep ON dep.dept_id = doc.dept_id WHERE doc.user_id = %s",
        (u["user_id"],),
    ) if u["role"] == "doctor" else None
    out["patient_id"] = patient["patient_id"] if patient else None
    out["doctor"] = {
        "doctor_id": doctor["doctor_id"], "title": doctor["title"],
        "department": {"dept_id": doctor["dept_id"], "name": doctor["dept_name"]},
    } if doctor else None
    return out


@bp.put("/auth/password")
@require_auth
def change_password():
    d = json_body()
    old = req_str(d, "old_password", "舊密碼", 1000)
    new = _password(d, "new_password", "新密碼")
    uid = g.user["user_id"]
    guard(PASSWORD_USER, uid)
    row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (uid,))
    if not _password_matches(old, row["password_hash"]):
        record_failure(PASSWORD_USER, uid)
        raise ApiError("INVALID_CREDENTIALS", "舊密碼錯誤")
    clear(PASSWORD_USER, uid)
    new_hash = hash_password(new)
    execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, uid))
    # 改密碼後先前發出的權杖全部失效（含其他裝置），回傳新權杖讓目前這個畫面繼續使用
    return {"message": "密碼已更新", "token": issue_token(uid, new_hash)}
