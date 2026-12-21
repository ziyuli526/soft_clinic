"""櫃檯端：掛號名單、現場掛號、報到、取消、未到診、病患查詢與建檔、收費。"""
import pytest

from conftest import login_as, today_at


@pytest.fixture
def counter(client):
    return login_as(client, "counter")


@pytest.fixture
def doctor(client):
    return login_as(client, "doctor")  # doctor_id = 1


def status_of(app, appt_id):
    from db import fetch_one
    with app.app_context():
        return fetch_one("SELECT status FROM appointments WHERE appt_id = %s", (appt_id,))["status"]


def make_payment(app, make_appt, schedule_id, patient_id=1):
    from services.payments import create_unpaid
    appt_id = make_appt("completed", schedule_id=schedule_id, patient_id=patient_id)
    with app.app_context():
        return appt_id, create_unpaid(appt_id)


# ---------------------------------------------------------------------------
# GET /staff/appointments
# ---------------------------------------------------------------------------

def test_list_defaults_to_today(client, counter):
    r = client.get("/api/staff/appointments", headers=counter)
    assert r.status_code == 200, r.json
    data = r.json["data"]
    today = today_at(0).date().isoformat()
    assert r.json["total"] >= 3
    assert all(a["schedule"]["schedule_date"] == today for a in data)
    first = data[0]
    assert first["queue_no"] == 1 and first["status"] == "booked" and first["source"] == "online"
    assert first["patient"] == {"patient_id": 1, "name": "王小明", "phone": "0912345678"}
    assert first["schedule"]["doctor"]["name"] == "林家豪"
    assert first["checked_in_at"] is None


def test_list_filters_and_paging(client, counter, sched, make_appt):
    sid = sched(2, 1, "afternoon")
    make_appt("booked", schedule_id=sid, patient_id=1)
    make_appt("cancelled", schedule_id=sid, patient_id=2)
    make_appt("booked", schedule_id=sid, patient_id=3)

    r = client.get("/api/staff/appointments", query_string={"schedule_id": sid}, headers=counter).json
    assert r["total"] == 3 and [a["queue_no"] for a in r["data"]] == [1, 2, 3]

    r = client.get("/api/staff/appointments", query_string={"schedule_id": sid, "status": "booked"},
                   headers=counter).json
    assert r["total"] == 2

    r = client.get("/api/staff/appointments", query_string={"schedule_id": sid, "per_page": 2, "page": 2},
                   headers=counter).json
    assert r["total"] == 3 and [a["queue_no"] for a in r["data"]] == [3]

    tomorrow = today_at(0).date().fromordinal(today_at(0).date().toordinal() + 1).isoformat()
    r = client.get("/api/staff/appointments", query_string={"date": tomorrow}, headers=counter).json
    assert r["total"] == 3

    r = client.get("/api/staff/appointments", query_string={"status": "bad"}, headers=counter)
    assert r.json["code"] == "VALIDATION_ERROR"


def test_list_doctor_scope(client, doctor, sched, make_appt):
    sid_other = sched(2, 0, "evening")
    make_appt("booked", schedule_id=sid_other, patient_id=1)

    # 不帶 schedule_id：只看到自己的門診
    r = client.get("/api/staff/appointments", headers=doctor).json
    assert r["total"] >= 3 and all(a["schedule"]["doctor"]["name"] == "林家豪" for a in r["data"])

    r = client.get("/api/staff/appointments", query_string={"schedule_id": sid_other}, headers=doctor)
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"

    r = client.get("/api/staff/appointments", query_string={"schedule_id": 999999}, headers=doctor)
    assert r.json["code"] == "NOT_FOUND"

    r = client.get("/api/staff/appointments", query_string={"schedule_id": sched(1, 0, "morning")},
                   headers=doctor)
    assert r.status_code == 200 and r.json["total"] >= 3


def test_list_forbidden_roles(client):
    for role in ("patient", "admin"):
        r = client.get("/api/staff/appointments", headers=login_as(client, role))
        assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------------------
# POST /staff/appointments
# ---------------------------------------------------------------------------

def test_walk_in_booking(client, counter, sched):
    sid = sched(3, 2, "morning")
    r = client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 3}, headers=counter)
    assert r.status_code == 201, r.json
    assert r.json["queue_no"] == 1 and r.json["status"] == "booked" and r.json["schedule_id"] == sid

    listed = client.get("/api/staff/appointments", query_string={"schedule_id": sid}, headers=counter).json
    assert listed["data"][0]["source"] == "counter"

    r = client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 3}, headers=counter)
    assert r.json["code"] == "DUPLICATE_BOOKING"

    r = client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 999999}, headers=counter)
    assert r.status_code == 404 and r.json["code"] == "NOT_FOUND"

    r = client.post("/api/staff/appointments", json={"schedule_id": 999999, "patient_id": 1}, headers=counter)
    assert r.json["code"] == "NOT_FOUND"

    r = client.post("/api/staff/appointments", json={"schedule_id": sid}, headers=counter)
    assert r.json["code"] == "VALIDATION_ERROR"

    r = client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 1},
                    headers=login_as(client, "doctor"))
    assert r.json["code"] == "FORBIDDEN"


def test_walk_in_closed_and_full(client, counter, sched, set_now, app):
    set_now(today_at(13, 0))  # 早診已結束
    r = client.post("/api/staff/appointments", json={"schedule_id": sched(3, 0, "morning"), "patient_id": 1},
                    headers=counter)
    assert r.json["code"] == "SCHEDULE_CLOSED"

    sid = sched(3, 3, "evening")
    with app.app_context():
        from db import execute
        execute("UPDATE schedules SET quota = 1 WHERE schedule_id = %s", (sid,))
    assert client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 1},
                       headers=counter).status_code == 201
    r = client.post("/api/staff/appointments", json={"schedule_id": sid, "patient_id": 2}, headers=counter)
    assert r.json["code"] == "SCHEDULE_FULL"


# ---------------------------------------------------------------------------
# PUT /staff/appointments/<id>/check-in
# ---------------------------------------------------------------------------

def test_check_in_and_late_check_in(client, counter, sched, make_appt):
    sid = sched(2, 0, "afternoon")
    a = make_appt("booked", schedule_id=sid, patient_id=1)
    r = client.put(f"/api/staff/appointments/{a}/check-in", headers=counter)
    assert r.status_code == 200, r.json
    assert r.json["status"] == "checked_in" and r.json["checked_in_at"]

    # 已報到不能再報到
    assert client.put(f"/api/staff/appointments/{a}/check-in", headers=counter).json["code"] == "INVALID_STATUS"

    # 未到診補報到，保留原號
    b = make_appt("no_show", schedule_id=sid, patient_id=2)
    r = client.put(f"/api/staff/appointments/{b}/check-in", headers=counter)
    assert r.status_code == 200 and r.json["status"] == "checked_in"

    c = make_appt("cancelled", schedule_id=sid, patient_id=3)
    assert client.put(f"/api/staff/appointments/{c}/check-in", headers=counter).json["code"] == "INVALID_STATUS"


def test_check_in_errors(client, counter, sched, make_appt, set_now, app):
    a = make_appt("booked", schedule_id=sched(2, 1, "morning"), patient_id=2)
    r = client.put(f"/api/staff/appointments/{a}/check-in", headers=counter)
    assert r.status_code == 409 and r.json["code"] == "NOT_TODAY"

    b = make_appt("booked", schedule_id=sched(3, 0, "morning"), patient_id=2)
    set_now(today_at(12, 0))  # 早診剛結束
    assert client.put(f"/api/staff/appointments/{b}/check-in", headers=counter).json["code"] == "SCHEDULE_CLOSED"

    sid = sched(3, 0, "evening")
    c = make_appt("booked", schedule_id=sid, patient_id=2)
    with app.app_context():
        from db import execute
        execute("UPDATE schedules SET is_active = 0 WHERE schedule_id = %s", (sid,))
    assert client.put(f"/api/staff/appointments/{c}/check-in", headers=counter).json["code"] == "SCHEDULE_CLOSED"

    assert client.put("/api/staff/appointments/999999/check-in", headers=counter).json["code"] == "NOT_FOUND"
    r = client.put(f"/api/staff/appointments/{a}/check-in", headers=login_as(client, "doctor"))
    assert r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------------------
# PUT /staff/appointments/<id>/cancel
# ---------------------------------------------------------------------------

def test_counter_cancel(client, counter, sched, make_appt, set_now):
    # 今天的門診：病患已超過取消期限，但櫃檯可以代為取消
    a = make_appt("booked", schedule_id=sched(1, 0, "afternoon"), patient_id=1)
    r = client.put(f"/api/staff/appointments/{a}/cancel", headers=counter)
    assert r.status_code == 200, r.json
    assert r.json["status"] == "cancelled" and r.json["cancelled_at"]

    assert client.put(f"/api/staff/appointments/{a}/cancel", headers=counter).json["code"] == "INVALID_STATUS"

    b = make_appt("checked_in", schedule_id=sched(1, 0, "afternoon"), patient_id=2)
    assert client.put(f"/api/staff/appointments/{b}/cancel", headers=counter).json["code"] == "INVALID_STATUS"

    c = make_appt("booked", schedule_id=sched(1, 0, "afternoon"), patient_id=3)
    set_now(today_at(17, 0))  # 午診已結束
    r = client.put(f"/api/staff/appointments/{c}/cancel", headers=counter)
    assert r.status_code == 409 and r.json["code"] == "SCHEDULE_CLOSED"

    assert client.put("/api/staff/appointments/999999/cancel", headers=counter).json["code"] == "NOT_FOUND"
    r = client.put(f"/api/staff/appointments/{c}/cancel", headers=login_as(client, "patient"))
    assert r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------------------
# PUT /staff/appointments/<id>/no-show
# ---------------------------------------------------------------------------

def test_counter_no_show(client, counter, sched, make_appt, set_now, app):
    sid = sched(2, 0, "evening")
    booked = make_appt("booked", schedule_id=sid, patient_id=1)
    checked = make_appt("checked_in", schedule_id=sid, patient_id=2)
    in_consult = make_appt("in_consultation", schedule_id=sid, patient_id=3)

    # 門診未結束：booked 不能標記
    r = client.put(f"/api/staff/appointments/{booked}/no-show", headers=counter)
    assert r.status_code == 409 and r.json["code"] == "SCHEDULE_NOT_ENDED"

    # checked_in 隨時可以
    r = client.put(f"/api/staff/appointments/{checked}/no-show", headers=counter)
    assert r.status_code == 200 and r.json == {"appt_id": checked, "status": "no_show"}

    # 看診中只有醫師能標記
    r = client.put(f"/api/staff/appointments/{in_consult}/no-show", headers=counter)
    assert r.json["code"] == "INVALID_STATUS"

    set_now(today_at(21, 0))  # 晚診結束
    r = client.put(f"/api/staff/appointments/{booked}/no-show", headers=counter)
    assert r.status_code == 200 and r.json["status"] == "no_show"
    assert status_of(app, in_consult) == "in_consultation"

    assert client.put("/api/staff/appointments/999999/no-show", headers=counter).json["code"] == "NOT_FOUND"


def test_doctor_no_show(client, doctor, sched, make_appt):
    sid = sched(1, 0, "evening")
    booked = make_appt("booked", schedule_id=sid, patient_id=1)
    checked = make_appt("checked_in", schedule_id=sid, patient_id=2)
    in_consult = make_appt("in_consultation", schedule_id=sid, patient_id=3)

    assert client.put(f"/api/staff/appointments/{checked}/no-show", headers=doctor).json["status"] == "no_show"
    r = client.put(f"/api/staff/appointments/{in_consult}/no-show", headers=doctor)
    assert r.status_code == 200 and r.json["status"] == "no_show"

    # 醫師不能把未報到的標記為未到診
    assert client.put(f"/api/staff/appointments/{booked}/no-show", headers=doctor).json["code"] == "INVALID_STATUS"

    # 別的醫師的門診
    other = make_appt("checked_in", schedule_id=sched(2, 0, "afternoon"), patient_id=3)
    r = client.put(f"/api/staff/appointments/{other}/no-show", headers=doctor)
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------------------
# GET / POST /staff/patients
# ---------------------------------------------------------------------------

def test_search_patients(client, counter):
    r = client.get("/api/staff/patients", query_string={"id_number": "a123456789"}, headers=counter)
    assert r.status_code == 200
    assert r.json["data"] == [{"patient_id": 1, "user_id": 6, "name": "王小明", "phone": "0912345678",
                               "id_number": "A123456789", "birthday": "1990-05-01"}]

    r = client.get("/api/staff/patients", query_string={"phone": "0934567890"}, headers=counter).json
    assert [p["patient_id"] for p in r["data"]] == [3]

    # 電話須完全比對
    assert client.get("/api/staff/patients", query_string={"phone": "0934"}, headers=counter).json["total"] == 0

    # 姓名前綴比對
    r = client.get("/api/staff/patients", query_string={"name": "陳"}, headers=counter).json
    assert [p["name"] for p in r["data"]] == ["陳小華"]
    assert client.get("/api/staff/patients", query_string={"name": "小華"}, headers=counter).json["total"] == 0
    assert client.get("/api/staff/patients", query_string={"name": "%"}, headers=counter).json["total"] == 0

    r = client.get("/api/staff/patients", headers=counter)
    assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"

    r = client.get("/api/staff/patients", query_string={"name": "王"}, headers=login_as(client, "doctor"))
    assert r.json["code"] == "FORBIDDEN"


def test_search_patients_limit(client, counter):
    for i in range(22):
        r = client.post("/api/staff/patients", headers=counter, json={
            "name": f"測試{i:02d}", "id_number": f"E1000000{i:02d}", "birthday": "2000-01-01"})
        assert r.status_code == 201, r.json
    r = client.get("/api/staff/patients", query_string={"name": "測試"}, headers=counter).json
    assert len(r["data"]) == 20 and r["total"] == 20


def test_create_patient(client, counter, app):
    r = client.post("/api/staff/patients", headers=counter, json={
        "name": "黃阿嬤", "id_number": "f223456789", "birthday": "1940-03-03",
        "phone": "0955000111", "gender": "female"})
    assert r.status_code == 201, r.json
    p = r.json
    assert p["id_number"] == "F223456789" and p["name"] == "黃阿嬤" and p["phone"] == "0955000111"

    with app.app_context():
        from db import fetch_one
        u = fetch_one("SELECT email, password_hash, role FROM users WHERE user_id = %s", (p["user_id"],))
        assert u == {"email": None, "password_hash": None, "role": "patient"}
        prof = fetch_one("SELECT user_id, gender FROM patient_profiles WHERE patient_id = %s", (p["patient_id"],))
        assert prof == {"user_id": p["user_id"], "gender": "female"}

    # 建檔後可以直接現場掛號
    r = client.get("/api/staff/patients", query_string={"id_number": "F223456789"}, headers=counter).json
    assert r["data"][0]["patient_id"] == p["patient_id"]


def test_create_patient_errors(client, counter, app):
    from db import fetch_one
    with app.app_context():
        users_before = fetch_one("SELECT COUNT(*) AS n FROM users")["n"]
    r = client.post("/api/staff/patients", headers=counter, json={
        "name": "重複", "id_number": "A123456789", "birthday": "1990-05-01"})
    assert r.status_code == 409 and r.json["code"] == "ID_NUMBER_EXISTS"
    with app.app_context():
        assert fetch_one("SELECT COUNT(*) AS n FROM users")["n"] == users_before

    bad_bodies = [
        {"id_number": "G123456789", "birthday": "2000-01-01"},                 # 缺姓名
        {"name": "x", "birthday": "2000-01-01"},                                # 缺身分證號
        {"name": "x", "id_number": "G123456789"},                               # 缺生日
        {"name": "x", "id_number": "G12345", "birthday": "2000-01-01"},         # 身分證號格式
        {"name": "x", "id_number": "G123456789", "birthday": "2000/01/01"},     # 生日格式
        {"name": "x", "id_number": "G123456789", "birthday": "2000-01-01", "gender": "x"},
    ]
    for body in bad_bodies:
        r = client.post("/api/staff/patients", headers=counter, json=body)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", body

    r = client.post("/api/staff/patients", headers=login_as(client, "admin"), json={
        "name": "x", "id_number": "G123456789", "birthday": "2000-01-01"})
    assert r.json["code"] == "FORBIDDEN"


# ---------------------------------------------------------------------------
# GET / PUT /staff/payments
# ---------------------------------------------------------------------------

def test_payments_list_and_pay(client, counter, sched, make_appt, app):
    sid = sched(3, 0, "afternoon")
    appt_id, pay_id = make_payment(app, make_appt, sid, patient_id=2)
    # 加一筆處方：藥費 6 × 3 = 18
    with app.app_context():
        from db import execute
        rec = execute("INSERT INTO medical_records (appt_id, diagnosis) VALUES (%s, '感冒')", (appt_id,)).lastrowid
        execute("INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price) "
                "VALUES (%s, 1, '一天三次', 3, 6.00)", (rec,))
        execute("UPDATE payments SET amount = 168.00 WHERE payment_id = %s", (pay_id,))

    r = client.get("/api/staff/payments", headers=counter)
    assert r.status_code == 200, r.json
    mine = [p for p in r.json["data"] if p["payment_id"] == pay_id][0]
    assert mine == {
        "payment_id": pay_id, "appt_id": appt_id, "queue_no": 1, "patient": {"name": "陳小華"},
        "schedule": {"schedule_date": today_at(0).date().isoformat(), "session_period": "afternoon",
                     "department": {"name": "小兒科"}},
        "registration_fee": "150.00", "drug_fee": "18.00", "amount": "168.00",
        "status": "unpaid", "method": None, "paid_at": None,
    }

    tomorrow = today_at(0).date().fromordinal(today_at(0).date().toordinal() + 1).isoformat()
    assert client.get("/api/staff/payments", query_string={"date": tomorrow}, headers=counter).json["total"] == 0

    r = client.put(f"/api/staff/payments/{pay_id}", json={"method": "card"}, headers=counter)
    assert r.status_code == 200, r.json
    assert r.json["status"] == "paid" and r.json["method"] == "card"
    assert r.json["paid_at"] == today_at(8, 30).strftime("%Y-%m-%d %H:%M:%S")

    # 已繳費
    r = client.put(f"/api/staff/payments/{pay_id}", json={"method": "cash"}, headers=counter)
    assert r.status_code == 409 and r.json["code"] == "ALREADY_PAID"

    # 預設只列 unpaid；status=paid 才看得到
    assert pay_id not in [p["payment_id"] for p in client.get("/api/staff/payments", headers=counter).json["data"]]
    paid = client.get("/api/staff/payments", query_string={"status": "paid"}, headers=counter).json["data"]
    assert [p for p in paid if p["payment_id"] == pay_id][0]["method"] == "card"


def test_payment_errors(client, counter, sched, make_appt, app):
    _, pay_id = make_payment(app, make_appt, sched(3, 0, "evening"), patient_id=1)
    for body in ({}, {"method": "bitcoin"}):
        r = client.put(f"/api/staff/payments/{pay_id}", json=body, headers=counter)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"

    r = client.put("/api/staff/payments/999999", json={"method": "cash"}, headers=counter)
    assert r.status_code == 404 and r.json["code"] == "NOT_FOUND"

    r = client.get("/api/staff/payments", query_string={"status": "x"}, headers=counter)
    assert r.json["code"] == "VALIDATION_ERROR"

    for role in ("doctor", "patient", "admin"):
        h = login_as(client, role)
        assert client.get("/api/staff/payments", headers=h).json["code"] == "FORBIDDEN"
        r = client.put(f"/api/staff/payments/{pay_id}", json={"method": "cash"}, headers=h)
        assert r.json["code"] == "FORBIDDEN"
