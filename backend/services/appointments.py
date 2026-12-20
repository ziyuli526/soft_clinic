"""掛號的業務邏輯：狀態轉換表、給號（計劃書 6.5、6.6）。

狀態轉換一律呼叫 transition()，不要自己寫 UPDATE appointments SET status = ...
"""
import clock
from db import execute, fetch_one, in_clause, transaction
from errors import ApiError

# 動作 → (允許的舊狀態, 新狀態, 要寫入 clock.now() 的時間欄位)
# 「誰可以執行」在路由層用 require_role 檢查；例如 booked → no_show 只有櫃檯能做。
APPT_TRANSITIONS = {
    "cancel": ({"booked"}, "cancelled", "cancelled_at"),
    "check_in": ({"booked", "no_show"}, "checked_in", "checked_in_at"),
    "call": ({"checked_in"}, "in_consultation", "called_at"),
    "complete": ({"in_consultation"}, "completed", "completed_at"),
    "no_show": ({"booked", "checked_in", "in_consultation"}, "no_show", None),
}

ACTIVE_STATUSES = ("booked", "checked_in", "in_consultation", "completed", "no_show")  # 未取消


def transition(appt_id, action, allowed=None):
    """條件式 UPDATE；影響 0 筆就回 INVALID_STATUS。allowed 可再縮小允許的舊狀態。"""
    old, new, ts_col = APPT_TRANSITIONS[action]
    old = sorted(allowed & old if allowed else old)
    sets, args = "status = %s", [new]
    if ts_col:
        sets += f", {ts_col} = %s"
        args.append(clock.now())
    cur = execute(
        f"UPDATE appointments SET {sets} WHERE appt_id = %s AND status IN {in_clause(old)}",
        (*args, appt_id, *old),
    )
    if cur.rowcount == 0:
        raise ApiError("INVALID_STATUS")


def book_appointment(patient_id, schedule_id, source):
    """線上與現場掛號共用。步驟照計劃書 6.6，第 1 步之前不得有任何查詢。"""
    with transaction():
        s = fetch_one(
            "SELECT schedule_id, schedule_date, session_period, quota, is_active "
            "FROM schedules WHERE schedule_id = %s FOR UPDATE",
            (schedule_id,),
        )
        if not s:
            raise ApiError("NOT_FOUND", "門診不存在")
        if not s["is_active"] or clock.is_ended(s):
            raise ApiError("SCHEDULE_CLOSED")
        dup = fetch_one(
            "SELECT 1 FROM appointments WHERE schedule_id = %s AND patient_id = %s AND status <> 'cancelled'",
            (schedule_id, patient_id),
        )
        if dup:
            raise ApiError("DUPLICATE_BOOKING")
        row = fetch_one(
            "SELECT SUM(status <> 'cancelled') AS booked, COALESCE(MAX(queue_no), 0) AS max_no "
            "FROM appointments WHERE schedule_id = %s",
            (schedule_id,),
        )
        if int(row["booked"] or 0) >= s["quota"]:
            raise ApiError("SCHEDULE_FULL")
        queue_no = int(row["max_no"]) + 1
        created_at = clock.now()
        cur = execute(
            "INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source, created_at) "
            "VALUES (%s, %s, %s, 'booked', %s, %s)",
            (patient_id, schedule_id, queue_no, source, created_at),
        )
    return {
        "appt_id": cur.lastrowid,
        "schedule_id": schedule_id,
        "queue_no": queue_no,
        "status": "booked",
        "created_at": created_at,
    }


def get_appointment(appt_id):
    """單筆掛號加上門診資訊；查不到回 NOT_FOUND。擁有權檢查由呼叫端做。"""
    a = fetch_one(
        "SELECT a.*, s.schedule_date, s.session_period, s.doctor_id, s.is_active "
        "FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
        "WHERE a.appt_id = %s",
        (appt_id,),
    )
    if not a:
        raise ApiError("NOT_FOUND", "掛號不存在")
    return a
