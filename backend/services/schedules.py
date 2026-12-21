"""排班維護與停診（spec 6.6 update_schedule；契約補充第 14、15 項）。負責：B5。

- list_schedules()：後台排班列表與單筆格式（GET/POST/PUT 共用）
- update_schedule()：修改排班、停診與重新開診
- delete_schedule()：只有從未有過掛號的門診可以刪除
"""
import clock
from db import execute, fetch_all, fetch_one, in_clause, transaction
from errors import ApiError, bad
from services.notifications import notify_patient

PERIODS = ("morning", "afternoon", "evening")
PERIOD_LABELS = {"morning": "早診", "afternoon": "午診", "evening": "晚診"}

_LIST_SQL = (
    "SELECT s.schedule_id, s.schedule_date, s.session_period, s.quota, s.is_active, "
    "  (SELECT COUNT(*) FROM appointments a "
    "   WHERE a.schedule_id = s.schedule_id AND a.status <> 'cancelled') AS booked_count, "
    "  (SELECT COUNT(*) FROM appointments a "
    "   WHERE a.schedule_id = s.schedule_id AND a.checked_in_at IS NOT NULL AND a.status <> 'cancelled') AS checked_in_count, "
    "  (SELECT COUNT(*) FROM appointments a "
    "   WHERE a.schedule_id = s.schedule_id AND a.status = 'checked_in') AS waiting, "
    "  q.current_no, doc.doctor_id, doc.title, u.name AS doctor_name, dep.dept_id, dep.name AS dept_name "
    "FROM schedules s JOIN doctors doc ON doc.doctor_id = s.doctor_id "
    "JOIN users u ON u.user_id = doc.user_id JOIN departments dep ON dep.dept_id = doc.dept_id "
    "LEFT JOIN queue_status q ON q.schedule_id = s.schedule_id "
)


def _format(r):
    """6.7 GET /staff/schedules 的單筆格式。"""
    return {
        "schedule_id": r["schedule_id"], "schedule_date": r["schedule_date"],
        "session_period": r["session_period"], "quota": r["quota"],
        "remaining": max(r["quota"] - int(r["booked_count"]), 0), "is_active": r["is_active"],
        "is_ended": clock.is_ended(r),
        "booked_count": int(r["booked_count"]), "checked_in_count": int(r["checked_in_count"]),
        "waiting": int(r["waiting"]), "current_no": r["current_no"],
        "doctor": {"doctor_id": r["doctor_id"], "name": r["doctor_name"], "title": r["title"]},
        "department": {"dept_id": r["dept_id"], "name": r["dept_name"]},
    }


def list_schedules(start, end, doctor_id=None):
    """含已結束與停診的門診；依日期、時段、醫師排序。"""
    sql = _LIST_SQL + "WHERE s.schedule_date BETWEEN %s AND %s"
    args = [start, end]
    if doctor_id:
        sql += " AND s.doctor_id = %s"
        args.append(doctor_id)
    rows = fetch_all(sql + f" ORDER BY s.schedule_date, {clock.session_order()}, doc.doctor_id", args)
    return [_format(r) for r in rows]


def get_schedule(schedule_id):
    r = fetch_one(_LIST_SQL + "WHERE s.schedule_id = %s", (schedule_id,))
    if not r:
        raise ApiError("NOT_FOUND", "門診不存在")
    return _format(r)


def check_doctor(doctor_id):
    if not fetch_one("SELECT 1 FROM doctors WHERE doctor_id = %s", (doctor_id,)):
        raise bad("醫師不存在")


def create_schedule(doctor_id, schedule_date, session_period, quota):
    """契約補充第 14 項。重複排班由唯一約束 uq_schedules_doctor_date_session 轉成 SCHEDULE_CONFLICT。"""
    if schedule_date < clock.today():
        raise bad("看診日期不能早於今天")
    check_doctor(doctor_id)
    cur = execute(
        "INSERT INTO schedules (doctor_id, schedule_date, session_period, quota, is_active) "
        "VALUES (%s, %s, %s, %s, 1)",
        (doctor_id, schedule_date, session_period, quota),
    )
    return get_schedule(cur.lastrowid)


def update_schedule(schedule_id, data):
    """spec 6.6 停診與修改排班。data 只含要改的欄位（已由路由檢查格式）。"""
    with transaction():
        s = fetch_one(
            "SELECT schedule_id, doctor_id, schedule_date, session_period, quota, is_active "
            "FROM schedules WHERE schedule_id = %s FOR UPDATE",
            (schedule_id,),
        )
        if not s:
            raise ApiError("NOT_FOUND", "門診不存在")

        active = int(fetch_one(
            "SELECT COUNT(*) AS n FROM appointments WHERE schedule_id = %s AND status <> 'cancelled'",
            (schedule_id,),
        )["n"])

        # 只有值真的改變才算修改
        changes = {k: v for k, v in data.items() if v != s[k]}

        if "quota" in changes and changes["quota"] < active:
            raise ApiError("QUOTA_BELOW_BOOKED")
        if active and any(k in changes for k in ("doctor_id", "schedule_date", "session_period")):
            raise ApiError("SCHEDULE_LOCKED")
        if "doctor_id" in changes:
            check_doctor(changes["doctor_id"])
        if "schedule_date" in changes and changes["schedule_date"] < clock.today():
            raise bad("看診日期不能早於今天")

        stopping = changes.get("is_active") == 0
        if stopping:
            if clock.is_ended(s):  # 已結束的門診停診會把未到的掛號改成取消、發停診通知，竄改歷史
                raise ApiError("SCHEDULE_CLOSED", "門診已結束，不能停診")
            _stop(s)

        if changes:
            cols = list(changes)
            execute(
                f"UPDATE schedules SET {', '.join(f'{c} = %s' for c in cols)} WHERE schedule_id = %s",
                (*[changes[c] for c in cols], schedule_id),
            )
        # 重新開診（0 → 1）只改 is_active，已取消的掛號不恢復（契約補充第 15 項）
    return get_schedule(schedule_id)


def _stop(s):
    """停診：在 update_schedule 的交易內呼叫，門診列已鎖定。"""
    if fetch_one(
        "SELECT 1 FROM appointments WHERE schedule_id = %s AND status = 'in_consultation'",
        (s["schedule_id"],),
    ):
        raise ApiError("INVALID_STATUS", "此門診有病患看診中，不能停診")

    affected = fetch_all(
        "SELECT appt_id, patient_id, queue_no FROM appointments "
        "WHERE schedule_id = %s AND status IN ('booked', 'checked_in') FOR UPDATE",
        (s["schedule_id"],),
    )
    if not affected:
        return
    ids = [a["appt_id"] for a in affected]
    # spec 6.5 表中「booked、checked_in → cancelled（admin 停診）」那一列：批次條件式 UPDATE。
    # transition("cancel") 只允許 booked（病患、櫃檯取消的規則），所以停診在這裡另寫，
    # 一樣用 WHERE status IN (允許的舊狀態) 的條件式寫法。
    execute(
        f"UPDATE appointments SET status = 'cancelled', cancelled_at = %s "
        f"WHERE appt_id IN {in_clause(ids)} AND status IN ('booked', 'checked_in')",
        (clock.now(), *ids),
    )

    info = fetch_one(
        "SELECT u.name AS doctor_name, dep.name AS dept_name FROM doctors doc "
        "JOIN users u ON u.user_id = doc.user_id JOIN departments dep ON dep.dept_id = doc.dept_id "
        "WHERE doc.doctor_id = %s",
        (s["doctor_id"],),
    )
    when = f"{s['schedule_date'].isoformat()} {PERIOD_LABELS[s['session_period']]}"
    for a in affected:
        notify_patient(
            a["patient_id"],
            f"您掛號的 {when} {info['dept_name']} {info['doctor_name']} 醫師門診（{a['queue_no']} 號）"
            "因故停診，掛號已取消，造成不便敬請見諒。",
        )


def delete_schedule(schedule_id):
    """門診有過任何掛號（含已取消）就不能刪除，只能停診（IN_USE）。"""
    with transaction():
        s = fetch_one("SELECT schedule_id FROM schedules WHERE schedule_id = %s FOR UPDATE", (schedule_id,))
        if not s:
            raise ApiError("NOT_FOUND", "門診不存在")
        if fetch_one("SELECT 1 FROM appointments WHERE schedule_id = %s LIMIT 1", (schedule_id,)):
            raise ApiError("IN_USE", "門診已有過掛號，不能刪除，請改為停診")
        execute("DELETE FROM queue_status WHERE schedule_id = %s", (schedule_id,))
        execute("DELETE FROM schedules WHERE schedule_id = %s", (schedule_id,))
    return {"schedule_id": schedule_id}
