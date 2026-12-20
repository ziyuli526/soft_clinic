"""醫師端（role = doctor）。負責：B3。規格見 docs/spec.md 6.3–6.7；契約補充第 8、9 項。

  GET  /staff/my-schedules                  自己的門診（date 或 from、to；預設今天起 7 天）
  POST /staff/queue/<schedule_id>/next      叫號：services/queue.py 的 call_next()，步驟照 6.6
  PUT  /staff/appointments/<id>/complete    transition(id, "complete")，同一交易建立 unpaid 繳費
（看診紀錄端點在 routes/records.py）
"""
from datetime import timedelta

from flask import Blueprint, request

import clock
from auth import current_doctor_id, require_role
from db import fetch_all, fetch_one, transaction
from errors import ApiError, bad
from services.appointments import get_appointment, transition
from services.formatters import listing
from services.payments import create_unpaid
from services.queue import call_next
from validate import opt_date

bp = Blueprint("doctor", __name__)

MAX_RANGE_DAYS = 366


@bp.get("/staff/my-schedules")
@require_role("doctor")
def my_schedules():
    """契約補充第 8、21 項：date 查單日；或 from、to 查一段期間（與 date 擇一）；都不帶時查今天起 7 天。"""
    q = request.args
    day = opt_date(q, "date", "日期")
    date_from, date_to = opt_date(q, "from", "起始日期"), opt_date(q, "to", "結束日期")
    if day and (date_from or date_to):
        raise bad("date 與 from、to 只能擇一")
    if day:
        date_from = date_to = day
    else:
        date_from = date_from or clock.today()
        date_to = date_to or date_from + timedelta(days=6)
        if date_from > date_to:
            raise bad("起始日期不能晚於結束日期")
        if (date_to - date_from).days + 1 > MAX_RANGE_DAYS:
            raise bad(f"查詢期間最長 {MAX_RANGE_DAYS} 天")
    rows = fetch_all(
        "SELECT s.schedule_id, s.schedule_date, s.session_period, s.quota, s.is_active, "
        "dep.dept_id, dep.name AS dept_name, q.current_no, "
        "(SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
        " AND a.status <> 'cancelled') AS booked_count, "
        "(SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
        " AND a.checked_in_at IS NOT NULL AND a.status <> 'cancelled') AS checked_in_count, "
        "(SELECT COUNT(*) FROM appointments a WHERE a.schedule_id = s.schedule_id "
        " AND a.status = 'checked_in') AS waiting "
        "FROM schedules s JOIN doctors doc ON doc.doctor_id = s.doctor_id "
        "JOIN departments dep ON dep.dept_id = doc.dept_id "
        "LEFT JOIN queue_status q ON q.schedule_id = s.schedule_id "
        "WHERE s.doctor_id = %s AND s.schedule_date BETWEEN %s AND %s "
        f"ORDER BY s.schedule_date, {clock.session_order()}",
        (current_doctor_id(), date_from, date_to),
    )
    return listing([
        {"schedule_id": r["schedule_id"], "schedule_date": r["schedule_date"],
         "session_period": r["session_period"], "quota": r["quota"], "is_active": r["is_active"],
         "is_ended": clock.is_ended(r),
         "booked_count": r["booked_count"], "checked_in_count": r["checked_in_count"],
         "waiting": r["waiting"], "current_no": r["current_no"],
         "department": {"dept_id": r["dept_id"], "name": r["dept_name"]}}
        for r in rows
    ])


@bp.post("/staff/queue/<int:schedule_id>/next")
@require_role("doctor")
def queue_next(schedule_id):
    return call_next(schedule_id, current_doctor_id())


@bp.put("/staff/appointments/<int:appt_id>/complete")
@require_role("doctor")
def complete(appt_id):
    a = get_appointment(appt_id)
    if a["doctor_id"] != current_doctor_id():
        raise ApiError("FORBIDDEN")
    with transaction():
        transition(appt_id, "complete")
        create_unpaid(appt_id)
    return fetch_one("SELECT appt_id, status, completed_at FROM appointments WHERE appt_id = %s", (appt_id,))
