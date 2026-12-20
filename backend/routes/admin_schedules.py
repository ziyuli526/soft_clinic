"""排班、停診與統計報表（spec 6.3、6.6、6.7；契約補充第 14–16 項）。負責：B5。

  GET    /staff/schedules            counter、admin：排班列表含 booked_count、checked_in_count
  POST   /staff/schedules            admin；重複排班回 SCHEDULE_CONFLICT
  PUT    /staff/schedules/<id>       admin；邏輯在 services/schedules.py
  DELETE /staff/schedules/<id>       admin；門診有過任何掛號就回 IN_USE
  GET    /staff/dashboard?from=&to=  admin 統計報表
"""
from datetime import timedelta

from flask import Blueprint, request

import clock
from auth import require_role
from db import fetch_all, fetch_one
from errors import bad
from services.formatters import listing
from services.schedules import (PERIODS, create_schedule, delete_schedule, list_schedules,
                                update_schedule)
from validate import json_body, one_of, opt_date, opt_int, req_date, req_int

bp = Blueprint("admin_schedules", __name__)

MAX_RANGE_DAYS = 366


@bp.get("/staff/schedules")
@require_role("counter", "admin")
def schedules():
    """date 查單日；或 from、to 查一段期間（與 date 擇一）；都不帶時查今天起 7 天。"""
    q = request.args
    doctor_id = opt_int(q, "doctor_id", "doctor_id", 1)
    day = opt_date(q, "date", "日期")
    start, end = opt_date(q, "from", "起始日期"), opt_date(q, "to", "結束日期")
    if day and (start or end):
        raise bad("date 與 from、to 只能擇一")
    if day:
        start = end = day
    else:
        start = start or clock.today()
        end = end or start + timedelta(days=6)
        if start > end:
            raise bad("起始日期不能晚於結束日期")
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise bad(f"查詢期間最長 {MAX_RANGE_DAYS} 天")
    return listing(list_schedules(start, end, doctor_id))


@bp.post("/staff/schedules")
@require_role("admin")
def create():
    d = json_body()
    doctor_id = req_int(d, "doctor_id", "醫師", 1)
    schedule_date = req_date(d, "schedule_date", "看診日期")
    period = d.get("session_period")
    if period is None:
        raise bad("時段為必填")
    one_of(period, PERIODS, "時段")
    quota = req_int(d, "quota", "名額", 1)
    if quota > 65535:
        raise bad("名額超出範圍")
    return create_schedule(doctor_id, schedule_date, period, quota), 201


@bp.put("/staff/schedules/<int:schedule_id>")
@require_role("admin")
def update(schedule_id):
    d = json_body()
    data = {}
    if "quota" in d:
        data["quota"] = req_int(d, "quota", "名額", 1)
        if data["quota"] > 65535:
            raise bad("名額超出範圍")
    if "doctor_id" in d:
        data["doctor_id"] = req_int(d, "doctor_id", "醫師", 1)
    if "schedule_date" in d:
        data["schedule_date"] = req_date(d, "schedule_date", "看診日期")
    if "session_period" in d:
        if d["session_period"] is None:
            raise bad("時段不能為空")
        data["session_period"] = one_of(d["session_period"], PERIODS, "時段")
    if "is_active" in d:
        v = d["is_active"]
        if v not in (0, 1) or isinstance(v, float):  # True/False 也接受
            raise bad("is_active 只能是 0 或 1")
        data["is_active"] = int(v)
    return update_schedule(schedule_id, data)


@bp.delete("/staff/schedules/<int:schedule_id>")
@require_role("admin")
def delete(schedule_id):
    return delete_schedule(schedule_id)


@bp.get("/staff/dashboard")
@require_role("admin")
def dashboard():
    """契約補充第 16 項。期間以門診日期 schedule_date 計算。"""
    start = req_date(request.args, "from", "起始日期")
    end = req_date(request.args, "to", "結束日期")
    if start > end:
        raise bad("起始日期不能晚於結束日期")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise bad(f"查詢期間最長 {MAX_RANGE_DAYS} 天")

    base = ("FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
            "JOIN doctors doc ON doc.doctor_id = s.doctor_id "
            "WHERE s.schedule_date BETWEEN %s AND %s")
    r = fetch_one(
        "SELECT COUNT(*) AS total, "
        "  COALESCE(SUM(a.status = 'cancelled'), 0) AS cancelled, "
        "  COALESCE(SUM(a.status <> 'cancelled'), 0) AS active, "
        "  COALESCE(SUM(a.status <> 'cancelled' AND a.source = 'online'), 0) AS online, "
        "  AVG(CASE WHEN a.called_at IS NOT NULL AND a.checked_in_at IS NOT NULL "
        "      THEN TIMESTAMPDIFF(SECOND, a.checked_in_at, a.called_at) END) AS avg_wait_sec "
        + base,
        (start, end),
    )
    total, cancelled, active, online = (int(r[k]) for k in ("total", "cancelled", "active", "online"))

    dept_counts = {
        x["dept_id"]: int(x["n"])
        for x in fetch_all(
            f"SELECT doc.dept_id, COUNT(*) AS n {base} GROUP BY doc.dept_id",
            (start, end),
        )
    }
    depts = fetch_all("SELECT dept_id, name FROM departments ORDER BY dept_id")

    day_counts = {
        x["d"]: int(x["n"])
        for x in fetch_all(f"SELECT s.schedule_date AS d, COUNT(*) AS n {base} GROUP BY s.schedule_date",
                           (start, end))
    }
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]

    return {
        "total": total,
        "cancel_rate": round(cancelled / total, 4) if total else 0,
        "online_ratio": round(online / active, 4) if active else 0,
        "avg_wait_minutes": round(float(r["avg_wait_sec"]) / 60, 1) if r["avg_wait_sec"] is not None else 0,
        "by_department": [{"dept_id": d["dept_id"], "name": d["name"], "count": dept_counts.get(d["dept_id"], 0)}
                          for d in depts],
        "daily": [{"date": d, "count": day_counts.get(d, 0)} for d in days],
    }
