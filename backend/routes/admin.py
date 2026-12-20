"""管理員端：科別、醫師、帳號、藥品（role = admin）。負責：B4。

規格見 docs/spec.md 6.3–6.7；契約補充第 11–13 項。
（排班與統計報表在 routes/admin_schedules.py）
"""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, request

import clock
from auth import hash_password, require_role
from db import execute, fetch_all, fetch_one, transaction
from errors import ApiError, bad
from routes.auth import _password
from services.formatters import listing
from validate import email, json_body, one_of, opt_int, opt_str, page_params, req_int, req_str

bp = Blueprint("admin", __name__)

ROLES = ("patient", "counter", "doctor", "admin")
STAFF_ROLES = ("counter", "admin")


def _opt_flag(d, key, label):
    """is_active 之類的開關：接受 true/false 或 1/0；沒帶回 None。"""
    if key not in d or d[key] is None:
        return None
    v = d[key]
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, int) and v in (0, 1):
        return v
    raise bad(f"{label}只能是 0 或 1")


def _update(table, key_col, key, fields):
    """fields 為 {欄位: 值}，欄位名稱一律由程式寫死，不來自輸入。"""
    if fields:
        sets = ", ".join(f"{c} = %s" for c in fields)
        execute(f"UPDATE {table} SET {sets} WHERE {key_col} = %s", [*fields.values(), key])


# ---------------------------------------------------------------------------
# 科別
# ---------------------------------------------------------------------------
def _dept(dept_id):
    row = fetch_one("SELECT dept_id, name, description FROM departments WHERE dept_id = %s", (dept_id,))
    if not row:
        raise ApiError("NOT_FOUND", "科別不存在")
    return row


def _check_dept_name(name, exclude_id=None):
    row = fetch_one("SELECT dept_id FROM departments WHERE name = %s", (name,))
    if row and row["dept_id"] != exclude_id:
        raise bad("科別名稱已存在")


@bp.post("/staff/departments")
@require_role("admin")
def create_department():
    d = json_body()
    name = req_str(d, "name", "科別名稱", 100)
    description = opt_str(d, "description", "科別介紹", 2000)
    with transaction():
        _check_dept_name(name)
        cur = execute("INSERT INTO departments (name, description) VALUES (%s, %s)", (name, description))
    return {"dept_id": cur.lastrowid, "name": name, "description": description}, 201


@bp.put("/staff/departments/<int:dept_id>")
@require_role("admin")
def update_department(dept_id):
    d = json_body()
    fields = {}
    if "name" in d:
        fields["name"] = req_str(d, "name", "科別名稱", 100)
    if "description" in d:
        fields["description"] = opt_str(d, "description", "科別介紹", 2000)
    with transaction():
        _dept(dept_id)
        if "name" in fields:
            _check_dept_name(fields["name"], dept_id)
        _update("departments", "dept_id", dept_id, fields)
    return _dept(dept_id)


@bp.delete("/staff/departments/<int:dept_id>")
@require_role("admin")
def delete_department(dept_id):
    with transaction():
        _dept(dept_id)
        if fetch_one("SELECT 1 FROM doctors WHERE dept_id = %s LIMIT 1", (dept_id,)):
            raise ApiError("IN_USE", "科別仍有醫師，不能刪除")
        execute("DELETE FROM departments WHERE dept_id = %s", (dept_id,))
    return {"message": "科別已刪除"}


# ---------------------------------------------------------------------------
# 醫師
# ---------------------------------------------------------------------------
DOCTOR_SQL = (
    "SELECT doc.doctor_id, doc.user_id, u.name, u.email, doc.title, u.is_active, "
    "  dep.dept_id, dep.name AS dept_name "
    "FROM doctors doc JOIN users u ON u.user_id = doc.user_id "
    "JOIN departments dep ON dep.dept_id = doc.dept_id"
)


def _doctor_dict(r):
    return {"doctor_id": r["doctor_id"], "user_id": r["user_id"], "name": r["name"], "email": r["email"],
            "title": r["title"], "is_active": r["is_active"],
            "department": {"dept_id": r["dept_id"], "name": r["dept_name"]}}


def _doctor(doctor_id):
    r = fetch_one(DOCTOR_SQL + " WHERE doc.doctor_id = %s", (doctor_id,))
    if not r:
        raise ApiError("NOT_FOUND", "醫師不存在")
    return r


def _req_dept_id(d):
    dept_id = req_int(d, "dept_id", "科別", 1)
    if not fetch_one("SELECT 1 FROM departments WHERE dept_id = %s", (dept_id,)):
        raise bad("科別不存在")
    return dept_id


@bp.get("/staff/doctors")
@require_role("admin")
def list_doctors():
    dept_id = opt_int(request.args, "dept_id", "dept_id")
    sql, args = DOCTOR_SQL, []
    if dept_id:
        sql += " WHERE doc.dept_id = %s"
        args.append(dept_id)
    rows = fetch_all(sql + " ORDER BY doc.doctor_id", args)
    return listing([_doctor_dict(r) for r in rows])


@bp.post("/staff/doctors")
@require_role("admin")
def create_doctor():
    d = json_body()
    name = req_str(d, "name", "姓名", 100)
    mail = email(d)
    pw_hash = hash_password(_password(d, "password"))
    title = opt_str(d, "title", "職稱", 100)
    with transaction():
        dept_id = _req_dept_id(d)
        if fetch_one("SELECT 1 FROM users WHERE email = %s", (mail,)):
            raise ApiError("EMAIL_EXISTS")
        cur = execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (%s, %s, %s, 'doctor', %s)",
            (name, mail, pw_hash, clock.now()),
        )
        cur = execute("INSERT INTO doctors (user_id, dept_id, title) VALUES (%s, %s, %s)",
                      (cur.lastrowid, dept_id, title))
        doctor_id = cur.lastrowid
    return _doctor_dict(_doctor(doctor_id)), 201


@bp.put("/staff/doctors/<int:doctor_id>")
@require_role("admin")
def update_doctor(doctor_id):
    d = json_body()
    user_fields, doc_fields = {}, {}
    if "name" in d:
        user_fields["name"] = req_str(d, "name", "姓名", 100)
    is_active = _opt_flag(d, "is_active", "is_active")
    if is_active is not None:
        user_fields["is_active"] = is_active
    if "title" in d:
        doc_fields["title"] = opt_str(d, "title", "職稱", 100)
    with transaction():
        doc = _doctor(doctor_id)
        if "dept_id" in d:
            doc_fields["dept_id"] = _req_dept_id(d)
        _update("users", "user_id", doc["user_id"], user_fields)
        _update("doctors", "doctor_id", doctor_id, doc_fields)
    return _doctor_dict(_doctor(doctor_id))


# ---------------------------------------------------------------------------
# 帳號
# ---------------------------------------------------------------------------
USER_COLS = "user_id, name, email, role, phone, is_active, created_at"


def _user(user_id):
    row = fetch_one(f"SELECT {USER_COLS} FROM users WHERE user_id = %s", (user_id,))
    if not row:
        raise ApiError("NOT_FOUND", "帳號不存在")
    return row


@bp.get("/staff/users")
@require_role("admin")
def list_users():
    role = one_of(request.args.get("role") or None, ROLES, "角色")
    q = (request.args.get("q") or "").strip()
    limit, offset = page_params()
    where, args = [], []
    if role:
        where.append("role = %s")
        args.append(role)
    if q:
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where.append("(name LIKE %s OR email LIKE %s)")
        args += [pattern, pattern]
    cond = f" WHERE {' AND '.join(where)}" if where else ""
    total = fetch_one(f"SELECT COUNT(*) AS n FROM users{cond}", args)["n"]
    rows = fetch_all(f"SELECT {USER_COLS} FROM users{cond} ORDER BY user_id LIMIT %s OFFSET %s",
                     [*args, limit, offset])
    return listing(rows, total)


@bp.post("/staff/users")
@require_role("admin")
def create_user():
    d = json_body()
    name = req_str(d, "name", "姓名", 100)
    mail = email(d)
    pw_hash = hash_password(_password(d, "password"))
    role = req_str(d, "role", "角色", 20)
    one_of(role, STAFF_ROLES, "角色")
    with transaction():
        if fetch_one("SELECT 1 FROM users WHERE email = %s", (mail,)):
            raise ApiError("EMAIL_EXISTS")
        cur = execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (%s, %s, %s, %s, %s)",
            (name, mail, pw_hash, role, clock.now()),
        )
        user_id = cur.lastrowid
    return _user(user_id), 201


@bp.put("/staff/users/<int:user_id>")
@require_role("admin")
def update_user(user_id):
    d = json_body()
    fields = {}
    if "name" in d:
        fields["name"] = req_str(d, "name", "姓名", 100)
    if "role" in d:
        fields["role"] = one_of(req_str(d, "role", "角色", 20), STAFF_ROLES, "角色")
    is_active = _opt_flag(d, "is_active", "is_active")
    if is_active is not None:
        fields["is_active"] = is_active
    with transaction():
        target = _user(user_id)
        role_changed = "role" in fields and fields["role"] != target["role"]
        if user_id == g.user["user_id"] and (role_changed or is_active == 0):
            raise ApiError("FORBIDDEN", "不能修改自己的角色或停用自己")
        if role_changed and target["role"] not in STAFF_ROLES:
            raise ApiError("FORBIDDEN", "只能在櫃檯與管理員之間調整角色")
        _update("users", "user_id", user_id, fields)
    return _user(user_id)


# ---------------------------------------------------------------------------
# 藥品
# ---------------------------------------------------------------------------
MEDICINE_COLS = "medicine_id, name, unit, price, is_active"


def _medicine(medicine_id):
    row = fetch_one(f"SELECT {MEDICINE_COLS} FROM medicines WHERE medicine_id = %s", (medicine_id,))
    if not row:
        raise ApiError("NOT_FOUND", "藥品不存在")
    return row


def _price(d):
    v = d.get("price")
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise bad("單價必須是數字")
    try:
        p = Decimal(str(v).strip())
    except InvalidOperation:
        raise bad("單價必須是數字")
    if not p.is_finite() or p < 0:
        raise bad("單價不能小於 0")
    if p.as_tuple().exponent < -2:
        raise bad("單價最多兩位小數")
    if p >= Decimal("100000000"):
        raise bad("單價超出範圍")
    return p


def _check_medicine_name(name, exclude_id=None):
    row = fetch_one("SELECT medicine_id FROM medicines WHERE name = %s", (name,))
    if row and row["medicine_id"] != exclude_id:
        raise bad("藥品名稱已存在")


@bp.get("/staff/medicines")
@require_role("admin", "doctor")
def list_medicines():
    include_inactive = g.user["role"] == "admin" and request.args.get("include_inactive") == "1"
    sql = f"SELECT {MEDICINE_COLS} FROM medicines"
    if not include_inactive:
        sql += " WHERE is_active = 1"
    return listing(fetch_all(sql + " ORDER BY medicine_id"))


@bp.post("/staff/medicines")
@require_role("admin")
def create_medicine():
    d = json_body()
    name = req_str(d, "name", "藥品名稱", 150)
    unit = req_str(d, "unit", "單位", 20)
    price = _price(d)
    is_active = _opt_flag(d, "is_active", "is_active")
    is_active = 1 if is_active is None else is_active
    with transaction():
        _check_medicine_name(name)
        cur = execute("INSERT INTO medicines (name, unit, price, is_active) VALUES (%s, %s, %s, %s)",
                      (name, unit, price, is_active))
        medicine_id = cur.lastrowid
    return _medicine(medicine_id), 201


@bp.put("/staff/medicines/<int:medicine_id>")
@require_role("admin")
def update_medicine(medicine_id):
    d = json_body()
    fields = {}
    if "name" in d:
        fields["name"] = req_str(d, "name", "藥品名稱", 150)
    if "unit" in d:
        fields["unit"] = req_str(d, "unit", "單位", 20)
    if "price" in d:
        fields["price"] = _price(d)
    is_active = _opt_flag(d, "is_active", "is_active")
    if is_active is not None:
        fields["is_active"] = is_active
    with transaction():
        _medicine(medicine_id)
        if "name" in fields:
            _check_medicine_name(fields["name"], medicine_id)
        _update("medicines", "medicine_id", medicine_id, fields)
    return _medicine(medicine_id)
