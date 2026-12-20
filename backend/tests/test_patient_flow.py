"""範本流程：註冊 → 登入 → 查門診 → 掛號 → 候診進度 → 取消。"""
from conftest import login, login_as, today_at


def first_schedule(client, **params):
    r = client.get("/api/schedules", query_string=params)
    assert r.status_code == 200
    return r.json["data"][0]


def test_register_and_login(client):
    r = client.post("/api/auth/register", json={
        "name": "測試病患", "email": "new@example.com", "password": "Passw0rd!",
        "id_number": "D123456789", "birthday": "2000-01-01",
    })
    assert r.status_code == 201, r.json
    h = login(client, "new@example.com")
    assert client.get("/api/auth/me", headers=h).json["role"] == "patient"


def test_register_duplicate_email(client):
    r = client.post("/api/auth/register", json={
        "name": "重複", "email": "patient01@example.com", "password": "Passw0rd!"})
    assert r.status_code == 409 and r.json["code"] == "EMAIL_EXISTS"


def test_register_binds_walk_in_patient(client):
    # 李大同是櫃檯現場建檔（沒有 email）；生日不符不能綁定，相符才綁定
    body = {"name": "李大同", "email": "lee@example.com", "password": "Passw0rd!", "id_number": "C123456789"}
    r = client.post("/api/auth/register", json={**body, "birthday": "1950-01-01"})
    assert r.json["code"] == "ID_NUMBER_EXISTS"
    r = client.post("/api/auth/register", json={**body, "birthday": "1950-02-20"})
    assert r.status_code == 201 and r.json["patient_id"] == 3


def test_register_rejects_bad_id_number(client):
    for idn in ("12345", "A12345678", "AB23456789", "A1234567890"):
        r = client.post("/api/auth/register", json={
            "name": "格式", "email": "fmt@example.com", "password": "Passw0rd!",
            "id_number": idn, "birthday": "2000-01-01"})
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", idn
    # 小寫會轉大寫
    r = client.post("/api/auth/register", json={
        "name": "格式", "email": "fmt@example.com", "password": "Passw0rd!",
        "id_number": "h123456789", "birthday": "2000-01-01"})
    assert r.status_code == 201, r.json


def test_password_over_72_bytes(client):
    long_pw = "密" * 30  # 30 個中文字 = 90 bytes（UTF-8），但只有 30 字
    r = client.post("/api/auth/register", json={
        "name": "長密碼", "email": "longpw@example.com", "password": long_pw})
    assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"
    assert "72 bytes" in r.json["message"]
    r = client.post("/api/auth/login", json={"email": "patient01@example.com", "password": long_pw})
    assert r.status_code == 401 and r.json["code"] == "INVALID_CREDENTIALS"
    h = login(client, "patient01@example.com")
    r = client.put("/api/auth/password", headers=h, json={"old_password": long_pw, "new_password": "Passw0rd!2"})
    assert r.status_code == 401 and r.json["code"] == "INVALID_CREDENTIALS"
    r = client.put("/api/auth/password", headers=h, json={"old_password": "Passw0rd!", "new_password": long_pw})
    assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"
    # 管理員建立帳號走同一個檢查
    r = client.post("/api/staff/users", headers=login_as(client, "admin"), json={
        "name": "長密碼", "email": "longpw2@example.com", "password": long_pw, "role": "counter"})
    assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR"


def test_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "patient01@example.com", "password": "nope1234"})
    assert r.status_code == 401 and r.json["code"] == "INVALID_CREDENTIALS"


def test_requires_login_and_role(client):
    assert client.get("/api/appointments").json["code"] == "UNAUTHORIZED"
    h = login(client, "counter@clinic.test")
    assert client.get("/api/appointments", headers=h).json["code"] == "FORBIDDEN"


def test_schedules_hide_ended_sessions(client, set_now):
    set_now(today_at(13, 0))  # 早診已結束
    today = today_at(0).date().isoformat()
    periods = {s["session_period"] for s in client.get("/api/schedules", query_string={"date": today}).json["data"]}
    assert periods == {"afternoon", "evening"}


def test_book_view_cancel(client, patient):
    s = first_schedule(client, dept_id=2)  # 內科：種子資料沒有掛號
    r = client.post("/api/appointments", json={"schedule_id": s["schedule_id"]}, headers=patient)
    assert r.status_code == 201, r.json
    appt = r.json
    assert appt["queue_no"] == 1 and appt["status"] == "booked"

    # 重複掛號
    r = client.post("/api/appointments", json={"schedule_id": s["schedule_id"]}, headers=patient)
    assert r.json["code"] == "DUPLICATE_BOOKING"

    # 剩餘名額少 1
    assert first_schedule(client, dept_id=2)["remaining"] == s["remaining"] - 1

    detail = client.get(f"/api/appointments/{appt['appt_id']}", headers=patient).json
    assert detail["ahead"] == 0 and detail["schedule"]["department"]["name"] == "內科"

    # 其他病患不能看
    other = login(client, "patient02@example.com")
    assert client.get(f"/api/appointments/{appt['appt_id']}", headers=other).json["code"] == "FORBIDDEN"

    # 今天的門診：已超過取消期限
    r = client.put(f"/api/appointments/{appt['appt_id']}/cancel", headers=patient)
    assert r.json["code"] == "CANCEL_DEADLINE_PASSED"


def test_cancel_future_and_rebook(client, patient):
    tomorrow = today_at(0).date().fromordinal(today_at(0).date().toordinal() + 1).isoformat()
    s = first_schedule(client, dept_id=3, date=tomorrow)
    appt = client.post("/api/appointments", json={"schedule_id": s["schedule_id"]}, headers=patient).json
    r = client.put(f"/api/appointments/{appt['appt_id']}/cancel", headers=patient)
    assert r.status_code == 200 and r.json["status"] == "cancelled"
    # 取消後可重掛，號碼往後給
    again = client.post("/api/appointments", json={"schedule_id": s["schedule_id"]}, headers=patient).json
    assert again["queue_no"] == appt["queue_no"] + 1


def test_queue_ahead_counts(client):
    # 種子資料：家醫科今天早診已有 1、2、3 號；patient02 是 2 號，前面 1 人
    h = login(client, "patient02@example.com")
    mine = [a for a in client.get("/api/appointments", headers=h).json["data"] if a["queue_no"] == 2][0]
    assert client.get(f"/api/appointments/{mine['appt_id']}", headers=h).json["ahead"] == 1
    q = client.get(f"/api/queue/{mine['schedule']['schedule_id']}").json
    assert q == {"schedule_id": mine["schedule"]["schedule_id"], "current_no": None, "waiting": 0}


def test_schedule_full(client, app):
    # 把一個門診名額改成 1，第二個人掛就滿
    with app.app_context():
        from db import execute, fetch_one
        sid = fetch_one("SELECT schedule_id FROM schedules WHERE doctor_id = 3 ORDER BY schedule_id DESC LIMIT 1")["schedule_id"]
        execute("UPDATE schedules SET quota = 1 WHERE schedule_id = %s", (sid,))
    a, b = login(client, "patient01@example.com"), login(client, "patient02@example.com")
    assert client.post("/api/appointments", json={"schedule_id": sid}, headers=a).status_code == 201
    assert client.post("/api/appointments", json={"schedule_id": sid}, headers=b).json["code"] == "SCHEDULE_FULL"


def test_error_format(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json["code"] == "NOT_FOUND"
    r = client.post("/api/appointments", data="x", headers=login(client, "patient01@example.com"))
    assert r.json["code"] == "VALIDATION_ERROR"
