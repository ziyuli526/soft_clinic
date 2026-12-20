"""把 SQL 查出的平面欄位組成 API 規格的巢狀 JSON（計劃書 6.7）。

SQL 用別名帶出關聯欄位，例如 u.name AS doctor_name、d.name AS dept_name，
再交給這裡組成 {"doctor": {...}, "department": {...}}，各端點格式才會一致。
"""


def schedule_brief(r):
    """{schedule_id, schedule_date, session_period, doctor: {name}, department: {name}}"""
    return {
        "schedule_id": r["schedule_id"],
        "schedule_date": r["schedule_date"],
        "session_period": r["session_period"],
        "doctor": {"name": r["doctor_name"]},
        "department": {"name": r["dept_name"]},
    }


# 搭配 schedule_brief 使用的 JOIN 與欄位
SCHEDULE_BRIEF_JOIN = (
    "JOIN schedules s ON s.schedule_id = a.schedule_id "
    "JOIN doctors doc ON doc.doctor_id = s.doctor_id "
    "JOIN users du ON du.user_id = doc.user_id "
    "JOIN departments dep ON dep.dept_id = doc.dept_id"
)
SCHEDULE_BRIEF_COLS = "s.schedule_id, s.schedule_date, s.session_period, du.name AS doctor_name, dep.name AS dept_name"


def listing(rows, total=None):
    """列表回應 {data, total}。"""
    return {"data": rows, "total": len(rows) if total is None else total}
