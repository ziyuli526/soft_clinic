"""醫師端：自己的門診、叫號、看診完成（spec 6.6 call_next、6.7；契約補充第 8、9 項）。"""
from datetime import timedelta
from decimal import Decimal

from conftest import login_as, today_at


def _q(app, sql, args=()):
    from db import fetch_all
    with app.app_context():
        return fetch_all(sql, args)


# ---------------------------------------------------------------------------
# GET /staff/my-schedules
# ---------------------------------------------------------------------------
def test_my_schedules_default_week(client, make_appt, sched):
    h = login_as(client, "doctor")
    make_appt("checked_in", schedule_id=sched(1, 0, "afternoon"), patient_id=1)
    make_appt("cancelled", schedule_id=sched(1, 0, "afternoon"), patient_id=2)
    r = client.get("/api/staff/my-schedules", headers=h)
    assert r.status_code == 200, r.json
    data = r.json["data"]
    assert r.json["total"] == 21  # 7 天 × 早午晚
    today = today_at(0).date()
    assert data[0]["schedule_date"] == today.isoformat() and data[0]["session_period"] == "morning"
    assert [d["session_period"] for d in data[:3]] == ["morning", "afternoon", "evening"]
    assert data[-1]["schedule_date"] == (today + timedelta(days=6)).isoformat()
    morning = data[0]
    assert morning["booked_count"] == 3 and morning["checked_in_count"] == 0
    assert morning["waiting"] == 0 and morning["current_no"] is None
    assert morning["department"] == {"dept_id": 1, "name": "家醫科"}
    assert morning["quota"] == 30 and morning["is_active"] == 1
    afternoon = data[1]
    assert afternoon["booked_count"] == 1 and afternoon["checked_in_count"] == 1 and afternoon["waiting"] == 1


def test_my_schedules_range_and_errors(client):
    h = login_as(client, "doctor2")
    d = (today_at(0).date() + timedelta(days=2)).isoformat()
    r = client.get("/api/staff/my-schedules", query_string={"from": d, "to": d}, headers=h)
    assert r.json["total"] == 3 and all(s["schedule_date"] == d for s in r.json["data"])
    assert r.json["data"][0]["department"]["name"] == "內科"
    r = client.get("/api/staff/my-schedules", query_string={"from": d, "to": today_at(0).date().isoformat()},
                   headers=h)
    assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"
    r = client.get("/api/staff/my-schedules", query_string={"from": "2026/01/01"}, headers=h)
    assert r.json["code"] == "VALIDATION_ERROR"
    assert client.get("/api/staff/my-schedules", headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"


def test_my_schedules_date_param(client):
    h = login_as(client, "doctor2")
    today = today_at(0).date()
    d = (today + timedelta(days=3)).isoformat()
    r = client.get("/api/staff/my-schedules", query_string={"date": d}, headers=h)
    assert r.status_code == 200 and r.json["total"] == 3
    assert all(s["schedule_date"] == d for s in r.json["data"])
    # 只帶 from：to = from + 6 天
    r = client.get("/api/staff/my-schedules", query_string={"from": d}, headers=h)
    dates = {s["schedule_date"] for s in r.json["data"]}
    assert min(dates) == d and max(dates) <= (today + timedelta(days=9)).isoformat()
    bad_queries = [
        {"date": d, "from": d},
        {"date": d, "to": d},
        {"date": "2026/01/01"},
        {"from": today.isoformat(), "to": (today + timedelta(days=366)).isoformat()},  # 367 天
    ]
    for qs in bad_queries:
        r = client.get("/api/staff/my-schedules", query_string=qs, headers=h)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", qs
    r = client.get("/api/staff/my-schedules",
                   query_string={"from": today.isoformat(), "to": (today + timedelta(days=365)).isoformat()},
                   headers=h)
    assert r.status_code == 200


# ---------------------------------------------------------------------------
# POST /staff/queue/<schedule_id>/next
# ---------------------------------------------------------------------------
def test_call_next_errors_and_success(app, client, make_appt, sched, set_now):
    set_now(today_at(18, 10))
    h = login_as(client, "doctor")
    sid = sched(1, 0, "evening")

    assert client.post("/api/staff/queue/999999/next", headers=h).json["code"] == "NOT_FOUND"
    assert client.post(f"/api/staff/queue/{sid}/next", headers=login_as(client, "doctor2")).json["code"] == "FORBIDDEN"
    assert client.post(f"/api/staff/queue/{sid}/next", headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"
    r = client.post(f"/api/staff/queue/{sched(1, 1, 'evening')}/next", headers=h)
    assert r.status_code == 409 and r.json["code"] == "NOT_TODAY"

    make_appt("booked", schedule_id=sid, patient_id=1)  # 1 號未報到，不能叫
    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.status_code == 409 and r.json["code"] == "QUEUE_EMPTY"

    a2 = make_appt("checked_in", schedule_id=sid, patient_id=2)
    make_appt("checked_in", schedule_id=sid, patient_id=3)
    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.status_code == 200, r.json
    assert r.json == {"appt_id": a2, "queue_no": 2, "current_no": 2, "patient": {"name": "陳小華"}}
    a = _q(app, "SELECT status, called_at FROM appointments WHERE appt_id = %s", (a2,))[0]
    assert a["status"] == "in_consultation" and a["called_at"] == today_at(18, 10)
    q = _q(app, "SELECT current_no, updated_at FROM queue_status WHERE schedule_id = %s", (sid,))[0]
    assert q == {"current_no": 2, "updated_at": today_at(18, 10)}

    # 公開叫號查詢同步
    assert client.get(f"/api/queue/{sid}").json == {"schedule_id": sid, "current_no": 2, "waiting": 1}

    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.status_code == 409 and r.json["code"] == "CONSULTATION_IN_PROGRESS"

    # 看診完成後再叫：ON DUPLICATE KEY UPDATE 更新 current_no 與 updated_at
    assert client.put(f"/api/staff/appointments/{a2}/complete", headers=h).status_code == 200
    set_now(today_at(18, 30))
    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.json["queue_no"] == 3 and r.json["patient"]["name"] == "李大同"
    q = _q(app, "SELECT current_no, updated_at FROM queue_status WHERE schedule_id = %s", (sid,))[0]
    assert q == {"current_no": 3, "updated_at": today_at(18, 30)}


def test_call_next_notifies_third_in_line(app, client, make_appt, sched, set_now):
    set_now(today_at(14, 10))
    sid = sched(2, 0, "afternoon")
    h = login_as(client, "doctor2")
    make_appt("checked_in", schedule_id=sid, patient_id=1)   # 1 號：這次叫到
    make_appt("booked", schedule_id=sid, patient_id=1)       # 2 號：第 1 位
    make_appt("cancelled", schedule_id=sid, patient_id=2)    # 3 號：已取消，不算
    make_appt("checked_in", schedule_id=sid, patient_id=3)   # 4 號：第 2 位
    make_appt("booked", schedule_id=sid, patient_id=2)       # 5 號：第 3 位 → 通知陳小華（user 7）
    before = {u: len(_q(app, "SELECT 1 FROM notifications WHERE user_id = %s", (u,))) for u in (6, 7, 8)}

    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.status_code == 200 and r.json["queue_no"] == 1
    notes = _q(app, "SELECT message, is_read, created_at FROM notifications WHERE user_id = 7 ORDER BY notif_id")
    assert len(notes) == before[7] + 1
    msg = notes[-1]
    assert "快輪到您了" in msg["message"] and "5 號" in msg["message"] and "內科" in msg["message"]
    assert msg["is_read"] == 0 and msg["created_at"] == today_at(14, 10)
    assert len(_q(app, "SELECT 1 FROM notifications WHERE user_id = 6")) == before[6]
    assert len(_q(app, "SELECT 1 FROM notifications WHERE user_id = 8")) == before[8]


def test_call_next_no_notification_when_fewer_than_three(app, client, make_appt, sched, set_now):
    set_now(today_at(9, 10))
    sid = sched(3, 0, "morning")
    make_appt("checked_in", schedule_id=sid, patient_id=1)
    make_appt("booked", schedule_id=sid, patient_id=2)
    make_appt("checked_in", schedule_id=sid, patient_id=3)
    before = len(_q(app, "SELECT 1 FROM notifications"))
    r = client.post(f"/api/staff/queue/{sid}/next", headers=login_as(client, "doctor3"))
    assert r.status_code == 200
    assert len(_q(app, "SELECT 1 FROM notifications")) == before


# ---------------------------------------------------------------------------
# PUT /staff/appointments/<id>/complete
# ---------------------------------------------------------------------------
def test_complete_creates_unpaid_payment(app, client, make_appt, sched, set_now):
    set_now(today_at(10, 0))
    h = login_as(client, "doctor")
    appt = make_appt("in_consultation", schedule_id=sched(1, 1, "morning"), patient_id=1)

    assert client.put(f"/api/staff/appointments/{appt}/complete",
                      headers=login_as(client, "doctor2")).json["code"] == "FORBIDDEN"
    assert client.put(f"/api/staff/appointments/{appt}/complete",
                      headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"
    assert client.put("/api/staff/appointments/999999/complete", headers=h).json["code"] == "NOT_FOUND"

    # 先開處方：普拿疼 6 元 × 3 天 + 止咳糖漿 35 元 × 2 天 = 88
    r = client.post("/api/staff/records", headers=h, json={
        "appt_id": appt, "diagnosis": "感冒",
        "prescriptions": [{"medicine_id": 1, "dosage": "一天三次", "days": 3},
                          {"medicine_id": 3, "dosage": "睡前", "days": 2}]})
    assert r.status_code == 201, r.json

    r = client.put(f"/api/staff/appointments/{appt}/complete", headers=h)
    assert r.status_code == 200, r.json
    assert r.json == {"appt_id": appt, "status": "completed", "completed_at": "%s" % today_at(10, 0)}
    p = _q(app, "SELECT amount, status, method, paid_at FROM payments WHERE appt_id = %s", (appt,))
    assert p == [{"amount": Decimal("238.00"), "status": "unpaid", "method": None, "paid_at": None}]

    r = client.put(f"/api/staff/appointments/{appt}/complete", headers=h)
    assert r.status_code == 409 and r.json["code"] == "INVALID_STATUS"
    assert len(_q(app, "SELECT 1 FROM payments WHERE appt_id = %s", (appt,))) == 1


def test_complete_requires_in_consultation(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    for status in ("booked", "checked_in", "no_show", "cancelled"):
        appt = make_appt(status, schedule_id=sched(1, 2, "morning"), patient_id=2)
        r = client.put(f"/api/staff/appointments/{appt}/complete", headers=h)
        assert r.status_code == 409 and r.json["code"] == "INVALID_STATUS", status
        assert not _q(app, "SELECT 1 FROM payments WHERE appt_id = %s", (appt,))
    # 沒有處方：金額只有掛號費
    appt = make_appt("in_consultation", schedule_id=sched(1, 2, "morning"), patient_id=1)
    assert client.put(f"/api/staff/appointments/{appt}/complete", headers=h).status_code == 200
    assert _q(app, "SELECT amount FROM payments WHERE appt_id = %s", (appt,))[0]["amount"] == Decimal("150.00")
