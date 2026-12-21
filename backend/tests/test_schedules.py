"""B5：排班列表、新增、修改、停診、刪除。"""
from datetime import timedelta

from conftest import login_as, today_at


def day(n=0):
    return (today_at(0).date() + timedelta(days=n)).isoformat()


def appt_rows(app, schedule_id):
    from db import fetch_all
    with app.app_context():
        return {r["appt_id"]: r for r in fetch_all(
            "SELECT appt_id, status, cancelled_at FROM appointments WHERE schedule_id = %s", (schedule_id,))}


def notif_count(app, user_id):
    from db import fetch_one
    with app.app_context():
        return fetch_one("SELECT COUNT(*) AS n FROM notifications WHERE user_id = %s", (user_id,))["n"]


# ---------------------------------------------------------------- GET 列表

def test_list_default_week(client):
    r = client.get("/api/staff/schedules", headers=login_as(client, "counter"))
    assert r.status_code == 200
    data = r.json["data"]
    assert r.json["total"] == 63  # seed：3 位醫師 × 7 天 × 3 診
    # 依日期、時段、醫師排序
    keys = [(s["schedule_date"], ["morning", "afternoon", "evening"].index(s["session_period"]),
             s["doctor"]["doctor_id"]) for s in data]
    assert keys == sorted(keys)
    first = data[0]
    assert first["schedule_date"] == day(0) and first["session_period"] == "morning"
    assert first["doctor"] == {"doctor_id": 1, "name": first["doctor"]["name"], "title": "主治醫師"}
    assert first["department"]["dept_id"] == 1
    assert first["booked_count"] == 3 and first["checked_in_count"] == 0 and first["is_active"] == 1
    assert first["remaining"] == 27 and first["waiting"] == 0 and first["current_no"] is None


def test_list_filters_and_ended(client, set_now):
    set_now(today_at(22, 0))  # 今天各診都已結束，仍要列出
    h = login_as(client, "admin")
    r = client.get("/api/staff/schedules", query_string={"date": day(0), "doctor_id": 2}, headers=h)
    assert [s["session_period"] for s in r.json["data"]] == ["morning", "afternoon", "evening"]
    r = client.get("/api/staff/schedules", query_string={"from": day(1), "to": day(2)}, headers=h)
    assert r.json["total"] == 18
    assert {s["schedule_date"] for s in r.json["data"]} == {day(1), day(2)}


def test_list_errors(client):
    h = login_as(client, "admin")
    r = client.get("/api/staff/schedules", query_string={"date": day(0), "from": day(0)}, headers=h)
    assert r.json["code"] == "VALIDATION_ERROR"
    r = client.get("/api/staff/schedules", query_string={"from": day(3), "to": day(1)}, headers=h)
    assert r.json["code"] == "VALIDATION_ERROR"
    r = client.get("/api/staff/schedules", query_string={"date": "2026/01/01"}, headers=h)
    assert r.json["code"] == "VALIDATION_ERROR"
    for role in ("patient", "doctor"):
        r = client.get("/api/staff/schedules", headers=login_as(client, role))
        assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"
    assert client.get("/api/staff/schedules").json["code"] == "UNAUTHORIZED"


# ---------------------------------------------------------------- POST 新增

def test_create_schedule(client):
    h = login_as(client, "admin")
    body = {"doctor_id": 3, "schedule_date": day(10), "session_period": "evening", "quota": 5}
    r = client.post("/api/staff/schedules", json=body, headers=h)
    assert r.status_code == 201, r.json
    s = r.json
    assert s["schedule_date"] == day(10) and s["session_period"] == "evening" and s["quota"] == 5
    assert s["is_active"] == 1 and s["booked_count"] == 0 and s["checked_in_count"] == 0
    assert s["doctor"]["doctor_id"] == 3 and s["department"] == {"dept_id": 3, "name": "小兒科"}
    # 重複排班
    r = client.post("/api/staff/schedules", json=body, headers=h)
    assert r.status_code == 409 and r.json["code"] == "SCHEDULE_CONFLICT"
    # 日期是今天不算過去；但 seed 今天已有此診
    r = client.post("/api/staff/schedules", json={**body, "schedule_date": day(0), "doctor_id": 1}, headers=h)
    assert r.json["code"] == "SCHEDULE_CONFLICT"
    r = client.post("/api/staff/schedules", json={**body, "schedule_date": day(8), "doctor_id": 1}, headers=h)
    assert r.status_code == 201


def test_create_schedule_errors(client):
    h = login_as(client, "admin")
    ok = {"doctor_id": 2, "schedule_date": day(9), "session_period": "morning", "quota": 10}
    bad_bodies = [
        {**ok, "quota": 0},
        {**ok, "quota": "x"},
        {**ok, "session_period": "night"},
        {k: v for k, v in ok.items() if k != "session_period"},
        {**ok, "schedule_date": day(-1)},
        {**ok, "schedule_date": "明天"},
        {**ok, "doctor_id": 999},
    ]
    for b in bad_bodies:
        r = client.post("/api/staff/schedules", json=b, headers=h)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", b
    r = client.post("/api/staff/schedules", json=ok, headers=login_as(client, "counter"))
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------- PUT 修改

def test_update_quota_and_lock(client, sched):
    h = login_as(client, "admin")
    sid = sched(1, 0, "morning")  # seed 已有 3 筆 booked
    r = client.put(f"/api/staff/schedules/{sid}", json={"quota": 2}, headers=h)
    assert r.status_code == 409 and r.json["code"] == "QUOTA_BELOW_BOOKED"
    r = client.put(f"/api/staff/schedules/{sid}", json={"quota": 3}, headers=h)
    assert r.status_code == 200 and r.json["quota"] == 3 and r.json["booked_count"] == 3

    for change in ({"doctor_id": 2}, {"schedule_date": day(1)}, {"session_period": "evening"}):
        r = client.put(f"/api/staff/schedules/{sid}", json=change, headers=h)
        assert r.json["code"] == "SCHEDULE_LOCKED", change
    # 值沒變不算修改
    r = client.put(f"/api/staff/schedules/{sid}", json={
        "doctor_id": 1, "schedule_date": day(0), "session_period": "morning", "quota": 30}, headers=h)
    assert r.status_code == 200 and r.json["quota"] == 30


def test_update_empty_schedule(client, sched):
    h = login_as(client, "admin")
    created = client.post("/api/staff/schedules", json={
        "doctor_id": 2, "schedule_date": day(12), "session_period": "morning", "quota": 8}, headers=h).json
    sid = created["schedule_id"]
    r = client.put(f"/api/staff/schedules/{sid}", json={
        "doctor_id": 3, "schedule_date": day(13), "session_period": "afternoon"}, headers=h)
    assert r.status_code == 200, r.json
    assert r.json["doctor"]["doctor_id"] == 3 and r.json["schedule_date"] == day(13)
    assert r.json["session_period"] == "afternoon"
    # 改成和既有排班重複
    r = client.put(f"/api/staff/schedules/{sid}", json={"doctor_id": 1, "schedule_date": day(1),
                                                         "session_period": "morning"}, headers=h)
    assert r.json["code"] == "SCHEDULE_CONFLICT"
    for b in ({"quota": 0}, {"is_active": 2}, {"is_active": "0"}, {"session_period": "noon"},
              {"doctor_id": 999}, {"schedule_date": day(-2)}):
        r = client.put(f"/api/staff/schedules/{sid}", json=b, headers=h)
        assert r.json["code"] == "VALIDATION_ERROR", b
    assert client.put("/api/staff/schedules/99999", json={"quota": 3}, headers=h).json["code"] == "NOT_FOUND"
    r = client.put(f"/api/staff/schedules/{sid}", json={"quota": 3}, headers=login_as(client, "counter"))
    assert r.json["code"] == "FORBIDDEN"


def test_stop_and_reopen(client, app, sched, make_appt):
    h = login_as(client, "admin")
    sid = sched(2, 1, "morning")
    booked = make_appt("booked", schedule_id=sid, patient_id=1)
    checked = make_appt("checked_in", schedule_id=sid, patient_id=2, source="counter")
    in_con = make_appt("in_consultation", schedule_id=sid, patient_id=3)
    done_before = notif_count(app, 6), notif_count(app, 7)

    # 有人看診中不能停診，整個交易不變
    r = client.put(f"/api/staff/schedules/{sid}", json={"is_active": 0}, headers=h)
    assert r.status_code == 409 and r.json["code"] == "INVALID_STATUS"
    rows = appt_rows(app, sid)
    assert rows[booked]["status"] == "booked" and rows[checked]["status"] == "checked_in"

    with app.app_context():
        from db import execute
        execute("UPDATE appointments SET status = 'completed' WHERE appt_id = %s", (in_con,))

    r = client.put(f"/api/staff/schedules/{sid}", json={"is_active": 0}, headers=h)
    assert r.status_code == 200, r.json
    assert r.json["is_active"] == 0 and r.json["booked_count"] == 1  # 只剩 completed
    rows = appt_rows(app, sid)
    assert rows[booked]["status"] == "cancelled" and rows[booked]["cancelled_at"] is not None
    assert rows[checked]["status"] == "cancelled" and rows[checked]["cancelled_at"] is not None
    assert rows[in_con]["status"] == "completed" and rows[in_con]["cancelled_at"] is None

    # 受影響的病患（user 6、7）各收到一則通知，內容含日期、時段、醫師
    assert (notif_count(app, 6), notif_count(app, 7)) == (done_before[0] + 1, done_before[1] + 1)
    with app.app_context():
        from db import fetch_one
        msg = fetch_one("SELECT message FROM notifications WHERE user_id = 6 ORDER BY notif_id DESC LIMIT 1")["message"]
    assert day(1) in msg and "早診" in msg and "醫師" in msg

    # 停診的門診仍列在後台，不出現在公開查詢
    lst = client.get("/api/staff/schedules", query_string={"date": day(1), "doctor_id": 2}, headers=h).json
    assert [s["is_active"] for s in lst["data"] if s["schedule_id"] == sid] == [0]
    pub = client.get("/api/schedules", query_string={"date": day(1), "doctor_id": 2}).json
    assert sid not in [s["schedule_id"] for s in pub["data"]]

    # 重新開診：已取消的不恢復；不再發通知
    r = client.put(f"/api/staff/schedules/{sid}", json={"is_active": 1}, headers=h)
    assert r.status_code == 200 and r.json["is_active"] == 1
    assert appt_rows(app, sid)[booked]["status"] == "cancelled"
    assert notif_count(app, 6) == done_before[0] + 1


def test_stop_with_quota_change(client, app, sched, make_appt):
    """停診時一併改名額：檢查以停診前的未取消數為準。"""
    h = login_as(client, "admin")
    sid = sched(3, 2, "evening")
    make_appt("booked", schedule_id=sid, patient_id=1)
    make_appt("booked", schedule_id=sid, patient_id=2)
    r = client.put(f"/api/staff/schedules/{sid}", json={"is_active": 0, "quota": 1}, headers=h)
    assert r.json["code"] == "QUOTA_BELOW_BOOKED"
    assert all(a["status"] == "booked" for a in appt_rows(app, sid).values())


# ---------------------------------------------------------------- DELETE

def test_delete_schedule(client, app, sched, make_appt):
    h = login_as(client, "admin")
    sid = client.post("/api/staff/schedules", json={
        "doctor_id": 1, "schedule_date": day(20), "session_period": "afternoon", "quota": 4}, headers=h).json["schedule_id"]
    assert client.delete(f"/api/staff/schedules/{sid}", headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"
    r = client.delete(f"/api/staff/schedules/{sid}", headers=h)
    assert r.status_code == 200 and r.json == {"schedule_id": sid}
    assert client.delete(f"/api/staff/schedules/{sid}", headers=h).json["code"] == "NOT_FOUND"

    # 有掛號（即使全部已取消）就不能刪
    r = client.delete(f"/api/staff/schedules/{sched(1, 0, 'morning')}", headers=h)
    assert r.status_code == 409 and r.json["code"] == "IN_USE"
    sid2 = sched(1, 3, "afternoon")
    make_appt("cancelled", schedule_id=sid2, patient_id=2)
    assert client.delete(f"/api/staff/schedules/{sid2}", headers=h).json["code"] == "IN_USE"
