"""公開查詢：科別、醫師、門診、叫號（不需登入）。"""
from datetime import timedelta

from flask import Blueprint, request

import clock
from db import fetch_all, fetch_one, in_clause
from errors import ApiError
from services.formatters import listing
from services.queue import today_board
from validate import opt_date, opt_int

bp = Blueprint("public", __name__)


@bp.get("/departments")
def departments():
    rows = fetch_all("SELECT dept_id, name, description FROM departments ORDER BY dept_id")
    return listing(rows)


@bp.get("/doctors")
def doctors():
    dept_id = opt_int(request.args, "dept_id", "dept_id")
    sql = (
        "SELECT doc.doctor_id, u.name, doc.title, dep.dept_id, dep.name AS dept_name "
        "FROM doctors doc JOIN users u ON u.user_id = doc.user_id "
        "JOIN departments dep ON dep.dept_id = doc.dept_id WHERE u.is_active = 1"
    )
    args = []
    if dept_id:
        sql += " AND doc.dept_id = %s"
        args.append(dept_id)
    rows = fetch_all(sql + " ORDER BY doc.doctor_id", args)
    return listing([
        {"doctor_id": r["doctor_id"], "name": r["name"], "title": r["title"],
         "department": {"dept_id": r["dept_id"], "name": r["dept_name"]}}
        for r in rows
    ])


@bp.get("/schedules")
def schedules():
    """開放中、未結束的門診與剩餘名額。date 不給時查今天起 7 天。"""
    q = request.args
    dept_id = opt_int(q, "dept_id", "dept_id")
    doctor_id = opt_int(q, "doctor_id", "doctor_id")
    day = opt_date(q, "date", "日期")
    today = clock.today()
    start, end = (day, day) if day else (today, today + timedelta(days=6))

    where = ["s.is_active = 1", "s.schedule_date BETWEEN %s AND %s"]
    args = [start, end]
    # 今天已結束的時段不列出
    open_today = clock.open_periods_today()
    if open_today:
        where.append(f"(s.schedule_date > %s OR s.session_period IN {in_clause(open_today)})")
        args += [today, *open_today]
    else:
        where.append("s.schedule_date > %s")
        args.append(today)
    if dept_id:
        where.append("doc.dept_id = %s")
        args.append(dept_id)
    if doctor_id:
        where.append("s.doctor_id = %s")
        args.append(doctor_id)

    rows = fetch_all(
        "SELECT s.schedule_id, s.schedule_date, s.session_period, s.quota, "
        "  s.quota - (SELECT COUNT(*) FROM appointments a "
        "             WHERE a.schedule_id = s.schedule_id AND a.status <> 'cancelled') AS remaining, "
        "  doc.doctor_id, u.name AS doctor_name, doc.title, dep.dept_id, dep.name AS dept_name "
        "FROM schedules s JOIN doctors doc ON doc.doctor_id = s.doctor_id "
        "JOIN users u ON u.user_id = doc.user_id JOIN departments dep ON dep.dept_id = doc.dept_id "
        f"WHERE {' AND '.join(where)} "
        f"ORDER BY s.schedule_date, {clock.session_order()}, dep.dept_id, doc.doctor_id",
        args,
    )
    return listing([
        {"schedule_id": r["schedule_id"], "schedule_date": r["schedule_date"],
         "session_period": r["session_period"], "quota": r["quota"], "remaining": max(r["remaining"], 0),
         "doctor": {"doctor_id": r["doctor_id"], "name": r["doctor_name"], "title": r["title"]},
         "department": {"dept_id": r["dept_id"], "name": r["dept_name"]}}
        for r in rows
    ])


@bp.get("/queue/today")
def queue_today():
    """候診室叫號看板：今天未結束門診的目前叫號（6.7.1 #30）。"""
    return listing(today_board())


@bp.get("/queue/<int:schedule_id>")
def queue(schedule_id):
    s = fetch_one("SELECT schedule_id FROM schedules WHERE schedule_id = %s", (schedule_id,))
    if not s:
        raise ApiError("NOT_FOUND", "門診不存在")
    q = fetch_one("SELECT current_no FROM queue_status WHERE schedule_id = %s", (schedule_id,))
    waiting = fetch_one(
        "SELECT COUNT(*) AS n FROM appointments WHERE schedule_id = %s AND status = 'checked_in'",
        (schedule_id,),
    )["n"]
    return {"schedule_id": schedule_id, "current_no": q["current_no"] if q else None, "waiting": waiting}
