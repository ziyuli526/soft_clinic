"""叫號（spec 6.6 call_next）。負責：B3。

步驟：
  1. with transaction(): 第一個查詢 SELECT ... FROM schedules WHERE schedule_id = %s FOR UPDATE
  2. 不是自己的門診 → FORBIDDEN；不是今天 → NOT_TODAY
  3. 已有 in_consultation → CONSULTATION_IN_PROGRESS
  4. checked_in 中 queue_no 最小者；沒有 → QUEUE_EMPTY
  5. transition(appt_id, "call")；INSERT INTO queue_status ... ON DUPLICATE KEY UPDATE（updated_at 用 clock.now()）
  6. notify_patient() 通知候診第 3 位（號碼大於 current_no、狀態 booked 或 checked_in 的第 3 筆）
"""
import math
from datetime import datetime

import clock
from db import execute, fetch_all, fetch_one, in_clause, transaction
from errors import ApiError
from services.appointments import transition
from services.notifications import notify_patient

PERIOD_NAMES = {"morning": "早診", "afternoon": "午診", "evening": "晚診"}

NOTIFY_POSITION = 3  # 通知候診順序第幾位


def call_next(schedule_id, doctor_id):
    """叫下一號，回傳 {appt_id, queue_no, current_no, patient: {name}}。"""
    with transaction():
        s = fetch_one(
            "SELECT schedule_id, doctor_id, schedule_date, session_period "
            "FROM schedules WHERE schedule_id = %s FOR UPDATE",
            (schedule_id,),
        )
        if not s:
            raise ApiError("NOT_FOUND", "門診不存在")
        if s["doctor_id"] != doctor_id:
            raise ApiError("FORBIDDEN")
        if s["schedule_date"] != clock.today():
            raise ApiError("NOT_TODAY")
        busy = fetch_one(
            "SELECT 1 FROM appointments WHERE schedule_id = %s AND status = 'in_consultation' LIMIT 1",
            (schedule_id,),
        )
        if busy:
            raise ApiError("CONSULTATION_IN_PROGRESS")
        nxt = fetch_one(
            "SELECT a.appt_id, a.queue_no, u.name AS patient_name FROM appointments a "
            "JOIN patient_profiles pp ON pp.patient_id = a.patient_id "
            "JOIN users u ON u.user_id = pp.user_id "
            "WHERE a.schedule_id = %s AND a.status = 'checked_in' ORDER BY a.queue_no LIMIT 1",
            (schedule_id,),
        )
        if not nxt:
            raise ApiError("QUEUE_EMPTY")
        transition(nxt["appt_id"], "call")
        current_no = nxt["queue_no"]
        now = clock.now()
        execute(
            "INSERT INTO queue_status (schedule_id, current_no, updated_at) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE current_no = VALUES(current_no), updated_at = VALUES(updated_at)",
            (schedule_id, current_no, now),
        )
        _notify_upcoming(s, current_no)
    return {"appt_id": nxt["appt_id"], "queue_no": current_no, "current_no": current_no,
            "patient": {"name": nxt["patient_name"]}}


def _notify_upcoming(s, current_no):
    """通知候診順序第 3 位的病患「快輪到您了」。"""
    row = fetch_one(
        "SELECT a.patient_id, a.queue_no, dep.name AS dept_name FROM appointments a "
        "JOIN schedules s ON s.schedule_id = a.schedule_id "
        "JOIN doctors doc ON doc.doctor_id = s.doctor_id "
        "JOIN departments dep ON dep.dept_id = doc.dept_id "
        "WHERE a.schedule_id = %s AND a.queue_no > %s AND a.status IN ('booked', 'checked_in') "
        "ORDER BY a.queue_no LIMIT 1 OFFSET %s",
        (s["schedule_id"], current_no, NOTIFY_POSITION - 1),
    )
    if not row:
        return
    notify_patient(
        row["patient_id"],
        f"快輪到您了：{s['schedule_date'].isoformat()} {row['dept_name']}{PERIOD_NAMES[s['session_period']]}"
        f"目前叫到 {current_no} 號，您的號碼是 {row['queue_no']} 號，請留意叫號。",
    )


# ---------------------------------------------------------------------------
# 預估候診時間（6.7.1 #29）
# ---------------------------------------------------------------------------
ESTIMATE_SAMPLES = 30        # 取醫師最近幾筆看診
ESTIMATE_MIN_SAMPLES = 5     # 樣本不足就不估
CONSULT_MINUTES_RANGE = (1, 60)  # 叫號到看診完成超出此範圍視為異常（忘了按完成等），不列入平均


def avg_consult_minutes(doctor_id):
    """醫師最近 30 筆看診的平均時間（分鐘，叫號 → 看診完成）；樣本不足回 None。"""
    lo, hi = CONSULT_MINUTES_RANGE
    rows = fetch_all(
        "SELECT TIMESTAMPDIFF(SECOND, a.called_at, a.completed_at) AS sec FROM appointments a "
        "JOIN schedules s ON s.schedule_id = a.schedule_id "
        "WHERE s.doctor_id = %s AND a.status = 'completed' AND a.called_at IS NOT NULL "
        "AND a.completed_at IS NOT NULL AND a.completed_at <= %s "
        "AND TIMESTAMPDIFF(SECOND, a.called_at, a.completed_at) BETWEEN %s AND %s "
        "ORDER BY a.completed_at DESC LIMIT %s",
        (doctor_id, clock.now(), lo * 60, hi * 60, ESTIMATE_SAMPLES),
    )
    if len(rows) < ESTIMATE_MIN_SAMPLES:
        return None
    return sum(r["sec"] for r in rows) / len(rows) / 60


def estimate_wait_minutes(schedule, status, ahead):
    """今天、未結束門診中尚未看診的掛號：預估還要等幾分鐘（無條件進位到 5 分鐘）。不適用或樣本不足回 None。

    schedule 需有 doctor_id、schedule_date、session_period。
    """
    if status not in ("booked", "checked_in") or schedule["schedule_date"] != clock.today() or clock.is_ended(schedule):
        return None
    avg = avg_consult_minutes(schedule["doctor_id"])
    if avg is None:
        return None
    now = clock.now()
    start = datetime.combine(schedule["schedule_date"], clock.SESSIONS[schedule["session_period"]][0])
    before_start = max((start - now).total_seconds() / 60, 0)
    minutes = before_start + ahead * avg
    return int(math.ceil(minutes / 5) * 5)


# ---------------------------------------------------------------------------
# 候診室叫號看板（GET /queue/today）
# ---------------------------------------------------------------------------
def today_board():
    """今天開放中、尚未結束的門診：目前叫號、候診人數、最後叫號時間。不含任何病患資料。"""
    periods = clock.open_periods_today()
    if not periods:
        return []
    rows = fetch_all(
        "SELECT s.schedule_id, s.session_period, du.name AS doctor_name, dep.name AS dept_name, "
        "  q.current_no, q.updated_at AS called_at, "
        "  (SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
        "   AND a.status = 'checked_in') AS waiting "
        "FROM schedules s JOIN doctors doc ON doc.doctor_id = s.doctor_id "
        "JOIN users du ON du.user_id = doc.user_id JOIN departments dep ON dep.dept_id = doc.dept_id "
        "LEFT JOIN queue_status q ON q.schedule_id = s.schedule_id "
        f"WHERE s.is_active = 1 AND s.schedule_date = %s AND s.session_period IN {in_clause(periods)} "
        f"ORDER BY {clock.session_order()}, dep.dept_id, doc.doctor_id",
        (clock.today(), *periods),
    )
    return [{"schedule_id": r["schedule_id"], "session_period": r["session_period"],
             "department": {"name": r["dept_name"]}, "doctor": {"name": r["doctor_name"]},
             "current_no": r["current_no"], "called_at": r["called_at"] if r["current_no"] else None,
             "waiting": r["waiting"]}
            for r in rows]
