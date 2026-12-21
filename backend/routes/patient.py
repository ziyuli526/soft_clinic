"""病患端：掛號、候診進度、取消（範本），以及個人資料。

★ 這個檔案是範本：新端點照這裡的寫法——
  1. @require_role 擋角色  2. 參數用 validate.py 檢查  3. 擁有權檢查（6.4）
  4. 業務邏輯放 services/  5. 回傳 dict，格式照 docs/spec.md 6.7
"""
from datetime import timedelta

from flask import Blueprint, g, request

import clock
from auth import current_patient_id, require_role
from db import execute, fetch_all, fetch_one, transaction
from errors import ApiError
from services.appointments import book_appointment, get_appointment, transition
from services.formatters import SCHEDULE_BRIEF_COLS, SCHEDULE_BRIEF_JOIN, listing, schedule_brief
from services.queue import estimate_wait_minutes
from validate import json_body, one_of, opt_str, req_int, req_str

bp = Blueprint("patient", __name__)

STATUSES = ("booked", "checked_in", "in_consultation", "completed", "cancelled", "no_show")


def _my_appointment(appt_id):
    a = get_appointment(appt_id)
    if a["patient_id"] != current_patient_id():
        raise ApiError("FORBIDDEN")
    return a


@bp.post("/appointments")
@require_role("patient")
def create_appointment():
    d = json_body()
    schedule_id = req_int(d, "schedule_id", "門診", 1)
    return book_appointment(current_patient_id(), schedule_id, "online"), 201


@bp.get("/appointments")
@require_role("patient")
def list_appointments():
    status = one_of(request.args.get("status") or None, STATUSES, "狀態")
    sql = (
        f"SELECT a.appt_id, a.queue_no, a.status, a.source, a.created_at, q.current_no, {SCHEDULE_BRIEF_COLS} "
        f"FROM appointments a {SCHEDULE_BRIEF_JOIN} "
        "LEFT JOIN queue_status q ON q.schedule_id = a.schedule_id "
        "WHERE a.patient_id = %s"
    )
    args = [current_patient_id()]
    if status:
        sql += " AND a.status = %s"
        args.append(status)
    rows = fetch_all(sql + f" ORDER BY s.schedule_date DESC, {clock.session_order()} DESC", args)
    return listing([
        {"appt_id": r["appt_id"], "queue_no": r["queue_no"], "status": r["status"],
         "source": r["source"], "created_at": r["created_at"],
         "current_no": r["current_no"], "schedule": schedule_brief(r)}
        for r in rows
    ])


@bp.get("/appointments/<int:appt_id>")
@require_role("patient")
def appointment_detail(appt_id):
    _my_appointment(appt_id)
    r = fetch_one(
        f"SELECT a.appt_id, a.queue_no, a.status, a.source, a.created_at, q.current_no, s.doctor_id, {SCHEDULE_BRIEF_COLS} "
        f"FROM appointments a {SCHEDULE_BRIEF_JOIN} "
        "LEFT JOIN queue_status q ON q.schedule_id = a.schedule_id WHERE a.appt_id = %s",
        (appt_id,),
    )
    ahead = fetch_one(
        "SELECT COUNT(*) AS n FROM appointments "
        "WHERE schedule_id = %s AND queue_no < %s AND status IN ('booked', 'checked_in')",
        (r["schedule_id"], r["queue_no"]),
    )["n"]
    return {"appt_id": r["appt_id"], "queue_no": r["queue_no"], "status": r["status"],
            "source": r["source"], "created_at": r["created_at"],
            "current_no": r["current_no"], "ahead": ahead,
            **_estimate(r, ahead),
            "schedule": schedule_brief(r)}


def _estimate(r, ahead):
    """預估候診（6.7.1 #29）：estimated_wait_minutes 與換算成時刻的 estimated_call_at。"""
    minutes = estimate_wait_minutes(r, r["status"], ahead)
    call_at = None
    if minutes is not None:
        call_at = (clock.now() + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
    return {"estimated_wait_minutes": minutes, "estimated_call_at": call_at}


@bp.put("/appointments/<int:appt_id>/cancel")
@require_role("patient")
def cancel_appointment(appt_id):
    a = _my_appointment(appt_id)
    if a["status"] != "booked":
        raise ApiError("INVALID_STATUS")
    if clock.today() >= a["schedule_date"]:  # 期限：門診日前一天 23:59
        raise ApiError("CANCEL_DEADLINE_PASSED")
    transition(appt_id, "cancel")
    row = fetch_one("SELECT appt_id, status, cancelled_at FROM appointments WHERE appt_id = %s", (appt_id,))
    return row


# ---------------------------------------------------------------------------
# 個人資料（spec 6.3；契約補充第 1、2 項）
# 就診紀錄在 routes/records.py，通知在 routes/notifications.py
# ---------------------------------------------------------------------------
GENDERS = ("male", "female", "other", "unspecified")

# 可修改的選填欄位 → (資料表, 顯示名稱, 最大長度)。email、身分證號、生日不能改，請求帶了也忽略
PROFILE_FIELDS = {
    "phone": ("users", "電話", 20),
    "emergency_contact": ("patient_profiles", "緊急聯絡人", 100),
    "emergency_phone": ("patient_profiles", "緊急聯絡電話", 20),
}


def _profile(patient_id):
    return fetch_one(
        "SELECT u.user_id, p.patient_id, u.name, u.email, u.phone, p.id_number, p.birthday, p.gender, "
        "p.emergency_contact, p.emergency_phone "
        "FROM patient_profiles p JOIN users u ON u.user_id = p.user_id WHERE p.patient_id = %s",
        (patient_id,),
    )


@bp.get("/profile")
@require_role("patient")
def get_profile():
    return _profile(current_patient_id())


@bp.put("/profile")
@require_role("patient")
def update_profile():
    """只更新請求有帶的欄位；選填欄位帶空字串或 null 表示清除。"""
    d = json_body()
    pid = current_patient_id()
    changes = {"users": {}, "patient_profiles": {}}
    if "name" in d:
        changes["users"]["name"] = req_str(d, "name", "姓名", 100)
    for key, (table, label, max_len) in PROFILE_FIELDS.items():
        if key in d:
            changes[table][key] = opt_str(d, key, label, max_len)
    if "gender" in d:
        changes["patient_profiles"]["gender"] = one_of(opt_str(d, "gender", "性別"), GENDERS, "性別")

    # 欄位名稱只來自上面的白名單，值一律用 %s 參數
    with transaction():
        if changes["users"]:
            cols = changes["users"]
            execute(f"UPDATE users SET {', '.join(f'{c} = %s' for c in cols)} WHERE user_id = %s",
                    (*cols.values(), g.user["user_id"]))
        if changes["patient_profiles"]:
            cols = changes["patient_profiles"]
            execute(f"UPDATE patient_profiles SET {', '.join(f'{c} = %s' for c in cols)} WHERE patient_id = %s",
                    (*cols.values(), pid))
    return _profile(pid)
