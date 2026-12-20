"""2026-12-17 全面巡檢修正的回歸測試。"""
from app import create_app
from conftest import TEST_DB, login, login_as, today_at


def test_cannot_stop_ended_schedule(app, client, set_now, sched):
    """已結束的門診停診會把未到的掛號改成取消、發停診通知（竄改歷史），一律擋下。"""
    s = sched(1, 0, "morning")  # seed：今天家醫科早診 3 筆 booked
    set_now(today_at(13, 0))
    admin = login_as(client, "admin")
    r = client.put(f"/api/staff/schedules/{s}", json={"is_active": 0}, headers=admin)
    assert r.status_code == 409 and r.json["code"] == "SCHEDULE_CLOSED"
    appts = client.get(f"/api/staff/appointments?schedule_id={s}", headers=login_as(client, "counter")).json["data"]
    assert {a["status"] for a in appts} == {"booked"}
    notes = client.get("/api/notifications", headers=login(client, "patient01@example.com")).json["data"]
    assert not any("停診" in n["message"] for n in notes)
    # 未結束的門診照常可以停診
    set_now(today_at(8, 30))
    assert client.put(f"/api/staff/schedules/{sched(1, 1, 'morning')}", json={"is_active": 0},
                      headers=admin).status_code == 200


def test_doctor_records_access_ignores_cancelled(app, client, set_now, sched):
    """病患只掛過又取消，醫師不能因此讀到他在其他醫師的病歷。"""
    p2 = login(client, "patient02@example.com")
    b = client.post("/api/appointments", json={"schedule_id": sched(2, 2, "morning")}, headers=p2).json
    client.put(f"/api/appointments/{b['appt_id']}/cancel", headers=p2)
    r = client.get("/api/staff/records?patient_id=2", headers=login_as(client, "doctor2"))
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"
    # 有未取消的掛號就可以
    client.post("/api/appointments", json={"schedule_id": sched(2, 3, "morning")}, headers=p2)
    assert client.get("/api/staff/records?patient_id=2", headers=login_as(client, "doctor2")).status_code == 200


def test_health_reports_database_down(app, client):
    assert client.get("/api/health").status_code == 200
    broken = create_app(mysql={"database": TEST_DB, "port": 1})  # 沒有東西在聽的埠
    r = broken.test_client().get("/api/health")
    assert r.status_code == 503 and r.json["code"] == "SERVER_ERROR"
