"""看診紀錄與處方（spec 4.6、6.7 POST/PUT /staff/records；契約補充第 9、10 項）。負責：B3。

- 處方驗證：重複藥品、停用或不存在的藥品、days <= 0 → VALIDATION_ERROR
- 寫入 prescriptions 時 unit_price 取 medicines.price（開立當下的單價）
- 已 paid → ALREADY_PAID；寫入後 recalc_if_unpaid() 重算待繳金額
- list_records()：GET /records 與 GET /staff/records 共用的列表格式
"""
import clock
from db import execute, fetch_all, fetch_one, in_clause, transaction
from errors import ApiError, bad
from services.appointments import get_appointment
from services.formatters import SCHEDULE_BRIEF_COLS, SCHEDULE_BRIEF_JOIN, schedule_brief
from services.payments import recalc_if_unpaid
from validate import opt_str, req_int, req_str

RECORDABLE_STATUSES = ("in_consultation", "completed")
MAX_DAYS = 65535  # prescriptions.days 為 SMALLINT UNSIGNED


# ---------------------------------------------------------------------------
# 請求檢查
# ---------------------------------------------------------------------------
def parse_prescriptions(value):
    """檢查處方格式，回傳 [{medicine_id, dosage, days}]。藥品是否存在、停用在寫入時再查。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise bad("處方必須是陣列")
    items, seen = [], set()
    for i, p in enumerate(value, 1):
        if not isinstance(p, dict):
            raise bad(f"第 {i} 項處方格式錯誤")
        medicine_id = req_int(p, "medicine_id", f"第 {i} 項處方的藥品", 1)
        dosage = req_str(p, "dosage", f"第 {i} 項處方的用法用量", max_len=255)
        days = req_int(p, "days", f"第 {i} 項處方的天數", 1)
        if days > MAX_DAYS:
            raise bad(f"第 {i} 項處方的天數過大")
        if medicine_id in seen:
            raise bad("同一張處方不能重複開立同一種藥品")
        seen.add(medicine_id)
        items.append({"medicine_id": medicine_id, "dosage": dosage, "days": days})
    return items


def _write_prescriptions(record_id, items):
    """unit_price 由後端帶入 medicines.price；不存在或已停用的藥品回 VALIDATION_ERROR。"""
    if not items:
        return
    ids = [p["medicine_id"] for p in items]
    meds = {
        m["medicine_id"]: m
        for m in fetch_all(
            f"SELECT medicine_id, price, is_active FROM medicines WHERE medicine_id IN {in_clause(ids)}",
            ids,
        )
    }
    for mid in ids:
        if mid not in meds:
            raise bad(f"藥品 {mid} 不存在")
        if not meds[mid]["is_active"]:
            raise bad(f"藥品 {mid} 已停用，不能開立")
    for p in items:
        execute(
            "INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price) "
            "VALUES (%s, %s, %s, %s, %s)",
            (record_id, p["medicine_id"], p["dosage"], p["days"], meds[p["medicine_id"]]["price"]),
        )


def _locked_payment_status(appt_id):
    """鎖住繳費列再讀狀態，避免與櫃檯收費同時進行時處方改到已繳的帳。"""
    row = fetch_one("SELECT status FROM payments WHERE appt_id = %s FOR UPDATE", (appt_id,))
    return row["status"] if row else None


# ---------------------------------------------------------------------------
# 寫入
# ---------------------------------------------------------------------------
def create_record(doctor_id, data):
    appt_id = req_int(data, "appt_id", "掛號", 1)
    diagnosis = req_str(data, "diagnosis", "診斷", max_len=65535)
    notes = opt_str(data, "notes", "醫囑", max_len=65535)
    items = parse_prescriptions(data.get("prescriptions"))
    with transaction():
        a = get_appointment(appt_id)
        if a["doctor_id"] != doctor_id:
            raise ApiError("FORBIDDEN")
        if a["status"] not in RECORDABLE_STATUSES:
            raise ApiError("INVALID_STATUS")
        if fetch_one("SELECT 1 FROM medical_records WHERE appt_id = %s", (appt_id,)):
            raise ApiError("RECORD_EXISTS")
        if items and _locked_payment_status(appt_id) == "paid":
            raise ApiError("ALREADY_PAID")
        now = clock.now()
        record_id = execute(
            "INSERT INTO medical_records (appt_id, diagnosis, notes, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (appt_id, diagnosis, notes, now, now),
        ).lastrowid
        _write_prescriptions(record_id, items)
        recalc_if_unpaid(appt_id)
    return record_detail(record_id)


def update_record(doctor_id, record_id, data):
    sets, args = [], []
    if "diagnosis" in data:
        sets.append("diagnosis = %s")
        args.append(req_str(data, "diagnosis", "診斷", max_len=65535))
    if "notes" in data:
        sets.append("notes = %s")
        args.append(opt_str(data, "notes", "醫囑", max_len=65535))
    replace = data.get("prescriptions") is not None
    items = parse_prescriptions(data.get("prescriptions"))
    with transaction():
        r = fetch_one(
            "SELECT mr.record_id, mr.appt_id, s.doctor_id FROM medical_records mr "
            "JOIN appointments a ON a.appt_id = mr.appt_id "
            "JOIN schedules s ON s.schedule_id = a.schedule_id "
            "WHERE mr.record_id = %s",
            (record_id,),
        )
        if not r:
            raise ApiError("NOT_FOUND", "看診紀錄不存在")
        if r["doctor_id"] != doctor_id:
            raise ApiError("FORBIDDEN")
        if _locked_payment_status(r["appt_id"]) == "paid":
            raise ApiError("ALREADY_PAID")
        sets.append("updated_at = %s")
        args.append(clock.now())
        execute(f"UPDATE medical_records SET {', '.join(sets)} WHERE record_id = %s", (*args, record_id))
        if replace:
            execute("DELETE FROM prescriptions WHERE record_id = %s", (record_id,))
            _write_prescriptions(record_id, items)
        recalc_if_unpaid(r["appt_id"])
    return record_detail(record_id)


# ---------------------------------------------------------------------------
# 回應格式
# ---------------------------------------------------------------------------
def _prescriptions_of(record_ids):
    """{record_id: [處方列]}"""
    if not record_ids:
        return {}
    rows = fetch_all(
        "SELECT pr.record_id, pr.medicine_id, m.name, pr.dosage, pr.days, pr.unit_price "
        "FROM prescriptions pr JOIN medicines m ON m.medicine_id = pr.medicine_id "
        f"WHERE pr.record_id IN {in_clause(record_ids)} ORDER BY pr.record_id, m.name",
        record_ids,
    )
    out = {rid: [] for rid in record_ids}
    for p in rows:
        out[p["record_id"]].append(p)
    return out


def record_detail(record_id):
    """POST / PUT /staff/records 的回應：{record_id, appt_id, diagnosis, notes, prescriptions: [...]}"""
    r = fetch_one(
        "SELECT record_id, appt_id, diagnosis, notes FROM medical_records WHERE record_id = %s", (record_id,))
    pres = _prescriptions_of([record_id])[record_id]
    return {**r, "prescriptions": [
        {"medicine_id": p["medicine_id"], "name": p["name"], "dosage": p["dosage"],
         "days": p["days"], "unit_price": p["unit_price"]}
        for p in pres
    ]}


def list_records(where, args):
    """GET /records 與 GET /staff/records 共用。where 是以 a.、mr. 開頭的條件（用 %s 參數）。

    回傳 [{record_id, appt_id, diagnosis, notes, created_at, schedule: {...}, prescriptions: [{name, dosage, days}]}]
    """
    rows = fetch_all(
        f"SELECT mr.record_id, mr.appt_id, mr.diagnosis, mr.notes, mr.created_at, {SCHEDULE_BRIEF_COLS} "
        f"FROM medical_records mr JOIN appointments a ON a.appt_id = mr.appt_id {SCHEDULE_BRIEF_JOIN} "
        f"WHERE {where} ORDER BY s.schedule_date DESC, {clock.session_order()} DESC, mr.record_id DESC",
        args,
    )
    pres = _prescriptions_of([r["record_id"] for r in rows])
    return [
        {"record_id": r["record_id"], "appt_id": r["appt_id"], "diagnosis": r["diagnosis"],
         "notes": r["notes"], "created_at": r["created_at"], "schedule": schedule_brief(r),
         "prescriptions": [{"medicine_id": p["medicine_id"], "name": p["name"], "dosage": p["dosage"],
                            "days": p["days"], "unit_price": p["unit_price"]}
                           for p in pres[r["record_id"]]]}
        for r in rows
    ]
