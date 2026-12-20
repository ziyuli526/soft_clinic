"""叫號併發與順序（spec 6.6 call_next 的門診列鎖、6.5 no_show 補報到依號碼優先）。"""
from concurrent.futures import ThreadPoolExecutor

from conftest import login_as, today_at


def _statuses(app, sid):
    from db import fetch_all
    with app.app_context():
        return {r["queue_no"]: r["status"] for r in fetch_all(
            "SELECT queue_no, status FROM appointments WHERE schedule_id = %s", (sid,))}


def test_concurrent_call_next(app, client, make_appt, sched, set_now):
    set_now(today_at(14, 10))
    sid = sched(1, 0, "afternoon")
    for pid in (1, 2, 3, 1):
        make_appt("checked_in", schedule_id=sid, patient_id=pid)
    h = login_as(client, "doctor")

    def call(_):
        r = app.test_client().post(f"/api/staff/queue/{sid}/next", headers=h)
        return r.status_code, r.json

    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(call, range(6)))
    ok = [body for code, body in results if code == 200]
    errors = [body["code"] for code, body in results if code != 200]
    assert len(ok) == 1 and ok[0]["queue_no"] == 1
    assert errors == ["CONSULTATION_IN_PROGRESS"] * 5
    st = _statuses(app, sid)
    assert st == {1: "in_consultation", 2: "checked_in", 3: "checked_in", 4: "checked_in"}


def test_calls_follow_queue_no(app, client, make_appt, sched, set_now):
    set_now(today_at(18, 10))
    sid = sched(2, 0, "evening")
    # 報到順序與號碼不同：仍依號碼叫
    ids = {n: make_appt("checked_in", schedule_id=sid, patient_id=1, queue_no=n) for n in (3, 1, 2)}
    h = login_as(client, "doctor2")
    for n in (1, 2, 3):
        r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
        assert r.status_code == 200 and r.json["appt_id"] == ids[n] and r.json["current_no"] == n
        assert client.put(f"/api/staff/appointments/{ids[n]}/complete", headers=h).status_code == 200
    assert client.post(f"/api/staff/queue/{sid}/next", headers=h).json["code"] == "QUEUE_EMPTY"


def test_no_show_recheck_in_takes_priority(app, client, make_appt, sched, set_now):
    set_now(today_at(9, 30))
    sid = sched(3, 0, "morning")
    a1 = make_appt("no_show", schedule_id=sid, patient_id=1)
    a2 = make_appt("checked_in", schedule_id=sid, patient_id=2)
    a3 = make_appt("checked_in", schedule_id=sid, patient_id=3)
    h = login_as(client, "doctor3")

    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.json["appt_id"] == a2 and r.json["current_no"] == 2
    assert client.put(f"/api/staff/appointments/{a2}/complete", headers=h).status_code == 200

    # 1 號過號補報到（櫃檯 check-in 端點由 B2 負責，這裡直接呼叫同一個狀態轉換）
    with app.app_context():
        from services.appointments import transition
        transition(a1, "check_in")

    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.json["appt_id"] == a1 and r.json["queue_no"] == 1 and r.json["current_no"] == 1
    assert client.put(f"/api/staff/appointments/{a1}/complete", headers=h).status_code == 200
    r = client.post(f"/api/staff/queue/{sid}/next", headers=h)
    assert r.json["appt_id"] == a3 and r.json["current_no"] == 3
