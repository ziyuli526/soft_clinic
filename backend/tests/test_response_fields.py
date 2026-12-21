"""前端畫面用到的回應欄位：/auth/me 的 patient_id、doctor，排班的 remaining、waiting、current_no，
掛號的 source、created_at，繳費的 queue_no。"""
from datetime import timedelta

from conftest import login_as, today_at


def test_me_role_fields(client):
    patient = client.get("/api/auth/me", headers=login_as(client, "patient")).json
    assert patient["patient_id"] == 1 and patient["doctor"] is None

    doctor = client.get("/api/auth/me", headers=login_as(client, "doctor2")).json
    assert doctor["patient_id"] is None
    assert doctor["doctor"] == {"doctor_id": 2, "title": "主治醫師", "department": {"dept_id": 2, "name": "內科"}}

    counter = client.get("/api/auth/me", headers=login_as(client, "counter")).json
    assert counter["patient_id"] is None and counter["doctor"] is None


def test_staff_schedule_counts(client, sched, make_appt, set_now):
    set_now(today_at(14, 30))
    sid = sched(3, 0, "afternoon")
    first = make_appt("checked_in", schedule_id=sid, patient_id=1)
    make_appt("checked_in", schedule_id=sid, patient_id=2)
    make_appt("booked", schedule_id=sid, patient_id=3)
    make_appt("cancelled", schedule_id=sid, patient_id=3)
    called = client.post(f"/api/staff/queue/{sid}/next", headers=login_as(client, "doctor3"))
    assert called.status_code == 200 and called.json["appt_id"] == first

    rows = client.get(f"/api/staff/schedules?date={today_at(0).date()}", headers=login_as(client, "counter")).json["data"]
    row = next(r for r in rows if r["schedule_id"] == sid)
    assert row["booked_count"] == 3 and row["remaining"] == row["quota"] - 3
    assert row["waiting"] == 1 and row["current_no"] == called.json["queue_no"]
    assert row["doctor"]["title"] == "主治醫師"


def test_remaining_never_negative(app, client, sched, make_appt, set_now):
    from db import execute
    set_now(today_at(8, 0))
    sid = sched(2, 3, "evening")
    make_appt("booked", schedule_id=sid, patient_id=1)
    make_appt("booked", schedule_id=sid, patient_id=2)
    with app.app_context():
        execute("UPDATE schedules SET quota = 1 WHERE schedule_id = %s", (sid,))
    day = today_at(0).date() + timedelta(days=3)
    r = client.get(f"/api/staff/schedules?date={day}", headers=login_as(client, "admin")).json["data"]
    assert next(x for x in r if x["schedule_id"] == sid)["remaining"] == 0


def test_appointment_source_and_created_at(client, sched, set_now):
    set_now(today_at(9, 0))
    sid = sched(2, 4, "morning")
    headers = login_as(client, "patient2")
    appt = client.post("/api/appointments", json={"schedule_id": sid}, headers=headers).json
    listed = next(a for a in client.get("/api/appointments", headers=headers).json["data"] if a["appt_id"] == appt["appt_id"])
    detail = client.get(f"/api/appointments/{appt['appt_id']}", headers=headers).json
    for a in (listed, detail):
        assert a["source"] == "online" and a["created_at"] == appt["created_at"]


def test_payment_queue_no(client, make_appt, set_now):
    set_now(today_at(10, 0))
    appt_id = make_appt("in_consultation")
    done = client.put(f"/api/staff/appointments/{appt_id}/complete", headers=login_as(client, "doctor"))
    assert done.status_code == 200
    listed = client.get(f"/api/staff/appointments?date={today_at(0).date()}", headers=login_as(client, "counter")).json["data"]
    queue_no = next(a["queue_no"] for a in listed if a["appt_id"] == appt_id)
    rows = client.get("/api/staff/payments", headers=login_as(client, "counter")).json["data"]
    assert next(p for p in rows if p["appt_id"] == appt_id)["queue_no"] == queue_no
