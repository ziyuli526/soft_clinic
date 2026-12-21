"""櫃檯端（role = counter；部分端點醫師也能用）。規格見 docs/spec.md 6.3–6.7；契約補充第 5–7 項。

  GET  /staff/appointments                  掛號名單；counter 看全部，doctor 限自己的門診（6.4）
  POST /staff/appointments                  現場掛號（source = counter）
  PUT  /staff/appointments/<id>/check-in    報到、未到診補報到；限當日、門診未結束
  PUT  /staff/appointments/<id>/cancel      代為取消；門診結束後回 SCHEDULE_CLOSED
  PUT  /staff/appointments/<id>/no-show     標記未到診
  GET  /staff/patients                      依身分證號、電話、姓名查詢病患
  POST /staff/patients                      現場建檔（email、密碼為 NULL）
  GET  /staff/payments                      待繳清單
  PUT  /staff/payments/<id>                 收費
（GET /staff/schedules 在 routes/admin_schedules.py）
"""

from flask import Blueprint, g, request

import clock
from auth import current_doctor_id, require_role
from db import execute, fetch_all, fetch_one, transaction
from errors import ApiError, bad
from services.appointments import book_appointment, get_appointment, transition
from services.formatters import SCHEDULE_BRIEF_COLS, SCHEDULE_BRIEF_JOIN, listing, schedule_brief
from services.payments import DRUG_FEE_SQL, split_amount
from validate import id_number as validate_id_number
from validate import json_body, one_of, opt_date, opt_int, opt_str, page_params, req_date, req_int, req_str

bp = Blueprint("counter", __name__)

STATUSES = ("booked", "checked_in", "in_consultation", "completed", "cancelled", "no_show")
GENDERS = ("male", "female", "other", "unspecified")
PAYMENT_STATUSES = ("unpaid", "paid")
PAYMENT_METHODS = ("cash", "card", "mobile")
PATIENT_SEARCH_LIMIT = 20


# ---------------------------------------------------------------------------
# 掛號名單、現場掛號、報到、取消、未到診
# ---------------------------------------------------------------------------

@bp.get("/staff/appointments")
@require_role("counter", "doctor")
def list_appointments():
    schedule_id = opt_int(request.args, "schedule_id", "門診", 1)
    day = opt_date(request.args, "date", "日期")
    status = one_of(request.args.get("status") or None, STATUSES, "狀態")
    limit, offset = page_params()

    is_doctor = g.user["role"] == "doctor"
    if schedule_id is not None and is_doctor:
        s = fetch_one("SELECT doctor_id FROM schedules WHERE schedule_id = %s", (schedule_id,))
        if not s:
            raise ApiError("NOT_FOUND", "門診不存在")
        if s["doctor_id"] != current_doctor_id():
            raise ApiError("FORBIDDEN")
    if schedule_id is None and day is None:
        day = clock.today()  # 契約補充第 5 項：不帶 schedule_id 時預設查今天

    where, args = [], []
    if schedule_id is not None:
        where.append("a.schedule_id = %s")
        args.append(schedule_id)
    if day is not None:
        where.append("s.schedule_date = %s")
        args.append(day)
    if status:
        where.append("a.status = %s")
        args.append(status)
    if is_doctor:
        where.append("s.doctor_id = %s")
        args.append(current_doctor_id())
    cond = " WHERE " + " AND ".join(where) if where else ""

    total = fetch_one(
        f"SELECT COUNT(*) AS n FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id{cond}",
        args,
    )["n"]
    rows = fetch_all(
        f"SELECT a.appt_id, a.queue_no, a.status, a.source, a.checked_in_at, "
        f"a.patient_id, pu.name AS patient_name, pu.phone AS patient_phone, {SCHEDULE_BRIEF_COLS} "
        f"FROM appointments a {SCHEDULE_BRIEF_JOIN} "
        "JOIN patient_profiles pp ON pp.patient_id = a.patient_id "
        "JOIN users pu ON pu.user_id = pp.user_id"
        f"{cond} ORDER BY s.schedule_date, {clock.session_order()}, s.schedule_id, a.queue_no "
        "LIMIT %s OFFSET %s",
        (*args, limit, offset),
    )
    return listing([
        {"appt_id": r["appt_id"], "queue_no": r["queue_no"], "status": r["status"], "source": r["source"],
         "checked_in_at": r["checked_in_at"],
         "patient": {"patient_id": r["patient_id"], "name": r["patient_name"], "phone": r["patient_phone"]},
         "schedule": schedule_brief(r)}
        for r in rows
    ], total)


@bp.post("/staff/appointments")
@require_role("counter")
def create_appointment():
    d = json_body()
    schedule_id = req_int(d, "schedule_id", "門診", 1)
    patient_id = req_int(d, "patient_id", "病患", 1)
    if not fetch_one("SELECT 1 FROM patient_profiles WHERE patient_id = %s", (patient_id,)):
        raise ApiError("NOT_FOUND", "病患不存在")
    return book_appointment(patient_id, schedule_id, "counter"), 201


@bp.put("/staff/appointments/<int:appt_id>/check-in")
@require_role("counter")
def check_in(appt_id):
    a = get_appointment(appt_id)
    if a["schedule_date"] != clock.today():
        raise ApiError("NOT_TODAY")
    if not a["is_active"] or clock.is_ended(a):
        raise ApiError("SCHEDULE_CLOSED")
    transition(appt_id, "check_in")  # booked 或 no_show（補報到，保留原號）
    return fetch_one("SELECT appt_id, status, checked_in_at FROM appointments WHERE appt_id = %s", (appt_id,))


@bp.put("/staff/appointments/<int:appt_id>/cancel")
@require_role("counter")
def cancel_appointment(appt_id):
    a = get_appointment(appt_id)
    if clock.is_ended(a):
        raise ApiError("SCHEDULE_CLOSED")
    transition(appt_id, "cancel")  # 只有 booked 能取消；櫃檯不受取消期限限制
    return fetch_one("SELECT appt_id, status, cancelled_at FROM appointments WHERE appt_id = %s", (appt_id,))


@bp.put("/staff/appointments/<int:appt_id>/no-show")
@require_role("counter", "doctor")
def mark_no_show(appt_id):
    a = get_appointment(appt_id)
    if g.user["role"] == "doctor":
        if a["doctor_id"] != current_doctor_id():
            raise ApiError("FORBIDDEN")
        allowed = {"checked_in", "in_consultation"}
    else:
        ended = clock.is_ended(a)
        if a["status"] == "booked" and not ended:
            raise ApiError("SCHEDULE_NOT_ENDED")
        allowed = {"checked_in", "booked"} if ended else {"checked_in"}
    transition(appt_id, "no_show", allowed=allowed)
    return fetch_one("SELECT appt_id, status FROM appointments WHERE appt_id = %s", (appt_id,))


# ---------------------------------------------------------------------------
# 病患查詢與現場建檔
# ---------------------------------------------------------------------------

def _like_prefix(s):
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@bp.get("/staff/patients")
@require_role("counter")
def search_patients():
    id_number = opt_str(request.args, "id_number", "身分證號", 20)
    phone = opt_str(request.args, "phone", "電話", 20)
    name = opt_str(request.args, "name", "姓名", 100)
    if not (id_number or phone or name):
        raise bad("請至少輸入身分證號、電話、姓名其中一項")

    where, args = [], []
    if id_number:
        where.append("p.id_number = %s")
        args.append(id_number.upper())
    if phone:
        where.append("u.phone = %s")
        args.append(phone)
    if name:
        where.append("u.name LIKE %s")
        args.append(_like_prefix(name))
    rows = fetch_all(
        "SELECT p.patient_id, p.user_id, u.name, u.phone, p.id_number, p.birthday "
        "FROM patient_profiles p JOIN users u ON u.user_id = p.user_id "
        f"WHERE {' AND '.join(where)} ORDER BY p.patient_id LIMIT %s",
        (*args, PATIENT_SEARCH_LIMIT),
    )
    return listing(rows)


@bp.post("/staff/patients")
@require_role("counter")
def create_patient():
    d = json_body()
    name = req_str(d, "name", "姓名", 100)
    id_number = validate_id_number(d)
    birthday = req_date(d, "birthday", "生日")
    if birthday > clock.today():
        raise bad("生日不能晚於今天")
    phone = opt_str(d, "phone", "電話", 20)
    gender = one_of(opt_str(d, "gender", "性別"), GENDERS, "性別")

    with transaction():
        if fetch_one("SELECT 1 FROM patient_profiles WHERE id_number = %s", (id_number,)):
            raise ApiError("ID_NUMBER_EXISTS")
        cur = execute(
            "INSERT INTO users (name, email, password_hash, role, phone, created_at) "
            "VALUES (%s, NULL, NULL, 'patient', %s, %s)",
            (name, phone, clock.now()),
        )
        user_id = cur.lastrowid
        cur = execute(  # 同時有人建同一身分證號時，唯一約束會轉成 ID_NUMBER_EXISTS 並回滾
            "INSERT INTO patient_profiles (user_id, id_number, birthday, gender) VALUES (%s, %s, %s, %s)",
            (user_id, id_number, birthday, gender),
        )
    return {"patient_id": cur.lastrowid, "user_id": user_id, "name": name, "phone": phone,
            "id_number": id_number}, 201


# ---------------------------------------------------------------------------
# 繳費
# ---------------------------------------------------------------------------

@bp.get("/staff/payments")
@require_role("counter")
def list_payments():
    status = one_of(request.args.get("status") or "unpaid", PAYMENT_STATUSES, "繳費狀態")
    day = opt_date(request.args, "date", "日期")
    limit, offset = page_params()

    where, args = ["p.status = %s"], [status]
    if day is not None:
        where.append("s.schedule_date = %s")
        args.append(day)
    cond = " WHERE " + " AND ".join(where)
    base = (
        "FROM payments p JOIN appointments a ON a.appt_id = p.appt_id "
        "JOIN schedules s ON s.schedule_id = a.schedule_id "
        "JOIN doctors doc ON doc.doctor_id = s.doctor_id "
        "JOIN departments dep ON dep.dept_id = doc.dept_id "
        "JOIN patient_profiles pp ON pp.patient_id = a.patient_id "
        "JOIN users pu ON pu.user_id = pp.user_id"
    )
    total = fetch_one(f"SELECT COUNT(*) AS n {base}{cond}", args)["n"]
    rows = fetch_all(
        "SELECT p.payment_id, p.appt_id, a.queue_no, p.amount, p.status, p.method, p.paid_at, "
        f"pu.name AS patient_name, s.schedule_date, s.session_period, dep.name AS dept_name, "
        f"{DRUG_FEE_SQL} AS drug_fee {base}{cond} "
        f"ORDER BY s.schedule_date, {clock.session_order()}, p.payment_id LIMIT %s OFFSET %s",
        (*args, limit, offset),
    )
    data = []
    for r in rows:
        fee = split_amount(r["amount"], r["drug_fee"])
        data.append({
            "payment_id": r["payment_id"], "appt_id": r["appt_id"], "queue_no": r["queue_no"],
            "patient": {"name": r["patient_name"]},
            "schedule": {"schedule_date": r["schedule_date"], "session_period": r["session_period"],
                         "department": {"name": r["dept_name"]}},
            "registration_fee": fee["registration_fee"], "drug_fee": fee["drug_fee"], "amount": r["amount"],
            "status": r["status"], "method": r["method"], "paid_at": r["paid_at"],
        })
    return listing(data, total)


@bp.put("/staff/payments/<int:payment_id>")
@require_role("counter")
def pay(payment_id):
    d = json_body()
    method = one_of(req_str(d, "method", "付款方式", 20), PAYMENT_METHODS, "付款方式")
    cur = execute(
        "UPDATE payments SET status = 'paid', method = %s, paid_at = %s "
        "WHERE payment_id = %s AND status = 'unpaid'",
        (method, clock.now(), payment_id),
    )
    if cur.rowcount == 0:
        if not fetch_one("SELECT 1 FROM payments WHERE payment_id = %s", (payment_id,)):
            raise ApiError("NOT_FOUND", "繳費紀錄不存在")
        raise ApiError("ALREADY_PAID")
    return fetch_one("SELECT payment_id, status, method, paid_at FROM payments WHERE payment_id = %s", (payment_id,))
