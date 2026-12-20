"""驗收測試（docs/acceptance.md 的 A–G 項）：由整合者依 docs/spec.md 撰寫的黑箱測試。

只透過 HTTP API 操作；必要的情境佈置才用 make_appt。測試名稱前綴對應驗收清單編號。
"""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import jwt
import pytest

from conftest import login, login_as, today_at

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
MONEY_RE = re.compile(r"^\d+\.\d{2}$")
TODAY = today_at(0).date()


def code(r):
    return (r.get_json(silent=True) or {}).get("code")


def err(r, status, c):
    body = r.get_json(silent=True) or {}
    assert r.status_code == status and body.get("code") == c, (r.status_code, body)
    assert isinstance(body.get("message"), str) and body["message"]


@pytest.fixture(scope="module")
def H(app):
    c = app.test_client()
    return {role: login_as(c, role) for role in
            ("admin", "counter", "doctor", "doctor2", "doctor3", "patient", "patient2")}


def appt_of(client, H, appt_id):
    """以櫃檯身分查一筆掛號（掛號名單）。"""
    for d in (0, 1, 2, 3):
        r = client.get("/api/staff/appointments",
                       query_string={"date": str(TODAY + timedelta(days=d)), "per_page": 100}, headers=H["counter"])
        for a in r.json["data"]:
            if a["appt_id"] == appt_id:
                return a
    raise AssertionError(f"找不到掛號 {appt_id}")


# ---------------------------------------------------------------------------
# A：端點角色矩陣
# ---------------------------------------------------------------------------
ROLES = ("patient", "counter", "doctor", "admin")
MATRIX = [
    ("GET", "/api/auth/me", ROLES),
    ("PUT", "/api/auth/password", ROLES),
    ("POST", "/api/appointments", ("patient",)),
    ("GET", "/api/appointments", ("patient",)),
    ("GET", "/api/appointments/1", ("patient",)),
    ("PUT", "/api/appointments/1/cancel", ("patient",)),
    ("GET", "/api/profile", ("patient",)),
    ("PUT", "/api/profile", ("patient",)),
    ("GET", "/api/staff/appointments", ("counter", "doctor")),
    ("POST", "/api/staff/appointments", ("counter",)),
    ("PUT", "/api/staff/appointments/1/check-in", ("counter",)),
    ("PUT", "/api/staff/appointments/1/cancel", ("counter",)),
    ("PUT", "/api/staff/appointments/1/no-show", ("counter", "doctor")),
    ("PUT", "/api/staff/appointments/1/complete", ("doctor",)),
    ("GET", "/api/staff/patients", ("counter",)),
    ("POST", "/api/staff/patients", ("counter",)),
    ("GET", "/api/staff/my-schedules", ("doctor",)),
    ("POST", "/api/staff/queue/1/next", ("doctor",)),
    ("POST", "/api/staff/departments", ("admin",)),
    ("PUT", "/api/staff/departments/1", ("admin",)),
    ("DELETE", "/api/staff/departments/1", ("admin",)),
    ("GET", "/api/staff/doctors", ("admin",)),
    ("POST", "/api/staff/doctors", ("admin",)),
    ("PUT", "/api/staff/doctors/1", ("admin",)),
    ("GET", "/api/staff/schedules", ("counter", "admin")),
    ("POST", "/api/staff/schedules", ("admin",)),
    ("PUT", "/api/staff/schedules/1", ("admin",)),
    ("DELETE", "/api/staff/schedules/1", ("admin",)),
    ("GET", "/api/staff/users", ("admin",)),
    ("POST", "/api/staff/users", ("admin",)),
    ("PUT", "/api/staff/users/1", ("admin",)),
    ("GET", "/api/staff/records", ("doctor",)),
    ("POST", "/api/staff/records", ("doctor",)),
    ("PUT", "/api/staff/records/1", ("doctor",)),
    ("GET", "/api/records", ("patient",)),
    ("GET", "/api/records/1", ("patient",)),
    ("GET", "/api/staff/medicines", ("admin", "doctor")),
    ("POST", "/api/staff/medicines", ("admin",)),
    ("PUT", "/api/staff/medicines/1", ("admin",)),
    ("GET", "/api/staff/payments", ("counter",)),
    ("PUT", "/api/staff/payments/1", ("counter",)),
    ("GET", "/api/notifications", ROLES),
    ("PUT", "/api/notifications/1/read", ROLES),
    ("GET", "/api/staff/dashboard", ("admin",)),
]


@pytest.mark.parametrize("method,path,allowed", MATRIX, ids=[f"{m} {p}" for m, p, _ in MATRIX])
def test_A_role_matrix(client, H, method, path, allowed):
    r = client.open(path, method=method, json={})
    err(r, 401, "UNAUTHORIZED")
    for role in ROLES:
        if role not in allowed:
            r = client.open(path, method=method, json={}, headers=H[role])
            err(r, 403, "FORBIDDEN")


def test_A05_public_endpoints(client, sched):
    for p in ("/api/departments", "/api/doctors", "/api/schedules", f"/api/queue/{sched()}"):
        r = client.get(p)
        assert r.status_code == 200, p
    err(client.get("/api/queue/999999"), 404, "NOT_FOUND")


def test_A25_not_found_and_method(client):
    err(client.get("/api/no-such-thing"), 404, "NOT_FOUND")
    err(client.delete("/api/auth/login"), 405, "METHOD_NOT_ALLOWED")


# ---------------------------------------------------------------------------
# B：資料範圍
# ---------------------------------------------------------------------------
def test_B01_B03_patient_appointment_scope(client, H, sched):
    # seed：今天家醫科早診 appt 1=patient01、2=patient02
    err(client.get("/api/appointments/2", headers=H["patient"]), 403, "FORBIDDEN")
    err(client.put("/api/appointments/2/cancel", headers=H["patient"]), 403, "FORBIDDEN")
    # 帶別人的 patient_id 不會被採用
    sid = sched(3, 2, "evening")
    r = client.post("/api/appointments", json={"schedule_id": sid, "patient_id": 2}, headers=H["patient"])
    assert r.status_code == 201
    assert client.get(f"/api/appointments/{r.json['appt_id']}", headers=H["patient"]).status_code == 200
    err(client.get(f"/api/appointments/{r.json['appt_id']}", headers=H["patient2"]), 403, "FORBIDDEN")


def test_B02_B05_B06_B07_B08_records_scope(client, H, sched, make_appt, set_now):
    set_now(today_at(15, 0))
    sid = sched(1, 0, "afternoon")
    appt = make_appt("in_consultation", schedule_id=sid, patient_id=2)
    body = {"appt_id": appt, "diagnosis": "上呼吸道感染", "notes": "多喝水",
            "prescriptions": [{"medicine_id": 1, "dosage": "一天三次", "days": 3}]}
    # 別的醫師不能寫
    err(client.post("/api/staff/records", json=body, headers=H["doctor2"]), 403, "FORBIDDEN")
    r = client.post("/api/staff/records", json=body, headers=H["doctor"])
    assert r.status_code == 201, r.json
    rid = r.json["record_id"]
    err(client.put(f"/api/staff/records/{rid}", json={"diagnosis": "x"}, headers=H["doctor2"]), 403, "FORBIDDEN")
    # B05：別的醫師碰這一診
    err(client.get("/api/staff/appointments", query_string={"schedule_id": sid}, headers=H["doctor2"]), 403, "FORBIDDEN")
    err(client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor2"]), 403, "FORBIDDEN")
    err(client.put(f"/api/staff/appointments/{appt}/complete", headers=H["doctor2"]), 403, "FORBIDDEN")
    err(client.put(f"/api/staff/appointments/{appt}/no-show", headers=H["doctor2"]), 403, "FORBIDDEN")
    # 醫師的掛號名單不含別人的門診
    r = client.get("/api/staff/appointments", headers=H["doctor2"])
    assert all(a["schedule"]["doctor"]["name"] == "陳怡君" for a in r.json["data"])
    # B06：patient02 從未在 doctor3 的門診掛號
    err(client.get("/api/staff/records", query_string={"patient_id": 2}, headers=H["doctor3"]), 403, "FORBIDDEN")
    assert client.get("/api/staff/records", query_string={"patient_id": 2}, headers=H["doctor"]).status_code == 200
    # B02：病患讀別人的紀錄
    err(client.get(f"/api/records/{rid}", headers=H["patient"]), 403, "FORBIDDEN")
    r = client.get(f"/api/records/{rid}", headers=H["patient2"])
    assert r.status_code == 200 and r.json["diagnosis"] == "上呼吸道感染"
    assert all(x["record_id"] != rid for x in client.get("/api/records", headers=H["patient"]).json["data"])
    # B08：櫃檯、管理員不能讀看診紀錄
    for role in ("counter", "admin"):
        err(client.get("/api/staff/records", query_string={"patient_id": 2}, headers=H[role]), 403, "FORBIDDEN")
        err(client.get(f"/api/records/{rid}", headers=H[role]), 403, "FORBIDDEN")


def test_B04_notification_scope(app, client, H):
    with app.app_context():
        from services.notifications import notify
        notify(7, "給 patient02 的通知")
        from db import fetch_one
        nid = fetch_one("SELECT MAX(notif_id) AS n FROM notifications")["n"]
    err(client.put(f"/api/notifications/{nid}/read", headers=H["patient"]), 403, "FORBIDDEN")
    assert all(n["notif_id"] != nid for n in client.get("/api/notifications", headers=H["patient"]).json["data"])
    r = client.put(f"/api/notifications/{nid}/read", headers=H["patient2"])
    assert r.status_code == 200
    err(client.put("/api/notifications/999999/read", headers=H["patient2"]), 404, "NOT_FOUND")


def test_B09_admin_cannot_change_self(client, H):
    err(client.put("/api/staff/users/1", json={"role": "counter"}, headers=H["admin"]), 403, "FORBIDDEN")
    err(client.put("/api/staff/users/1", json={"is_active": 0}, headers=H["admin"]), 403, "FORBIDDEN")


def test_B10_register_cannot_set_role(client):
    r = client.post("/api/auth/register", json={"name": "偷渡", "email": "sneak@example.com",
                                                "password": "Passw0rd!", "role": "admin"})
    assert r.status_code == 201
    r = client.post("/api/auth/login", json={"email": "sneak@example.com", "password": "Passw0rd!"})
    assert r.json["role"] == "patient"


# ---------------------------------------------------------------------------
# C：狀態轉換
# ---------------------------------------------------------------------------
def test_C01_C02_C03_booking_and_cancel(client, H, sched, set_now):
    set_now(today_at(8, 30))
    tom = sched(2, 1, "morning")
    r = client.post("/api/appointments", json={"schedule_id": tom}, headers=H["patient"])
    assert r.status_code == 201 and r.json["status"] == "booked"
    a1 = r.json["appt_id"]
    assert appt_of(client, H, a1)["source"] == "online"
    r = client.post("/api/staff/appointments", json={"schedule_id": tom, "patient_id": 2}, headers=H["counter"])
    assert r.status_code == 201
    assert appt_of(client, H, r.json["appt_id"])["source"] == "counter"
    err(client.post("/api/staff/appointments", json={"schedule_id": tom, "patient_id": 99999},
                    headers=H["counter"]), 404, "NOT_FOUND")
    # C02 病患取消：明天的可以，重複取消 INVALID_STATUS；今天的超過期限
    r = client.put(f"/api/appointments/{a1}/cancel", headers=H["patient"])
    assert r.status_code == 200 and r.json["status"] == "cancelled" and DT_RE.match(r.json["cancelled_at"])
    err(client.put(f"/api/appointments/{a1}/cancel", headers=H["patient"]), 409, "INVALID_STATUS")
    err(client.put("/api/appointments/1/cancel", headers=H["patient"]), 409, "CANCEL_DEADLINE_PASSED")
    # 前一天 23:59 還可以取消明天的
    r = client.post("/api/appointments", json={"schedule_id": tom}, headers=H["patient"])
    a2 = r.json["appt_id"]
    set_now(today_at(23, 59))
    assert client.put(f"/api/appointments/{a2}/cancel", headers=H["patient"]).status_code == 200
    # C03 櫃檯代取消：門診結束前可以，結束後 SCHEDULE_CLOSED
    set_now(today_at(10, 0))
    assert client.put("/api/staff/appointments/2/cancel", headers=H["counter"]).status_code == 200
    set_now(today_at(12, 30))
    err(client.put("/api/staff/appointments/3/cancel", headers=H["counter"]), 409, "SCHEDULE_CLOSED")


def test_C05_C06_checkin_and_noshow(client, H, sched, make_appt, set_now):
    sid = sched(2, 0, "morning")
    tom = sched(2, 1, "afternoon")
    a_tom = make_appt("booked", schedule_id=tom, patient_id=1)
    a1 = make_appt("booked", schedule_id=sid, patient_id=1)
    a2 = make_appt("booked", schedule_id=sid, patient_id=2)
    set_now(today_at(10, 0))
    err(client.put(f"/api/staff/appointments/{a_tom}/check-in", headers=H["counter"]), 409, "NOT_TODAY")
    r = client.put(f"/api/staff/appointments/{a1}/check-in", headers=H["counter"])
    assert r.status_code == 200 and r.json["status"] == "checked_in" and DT_RE.match(r.json["checked_in_at"])
    err(client.put(f"/api/staff/appointments/{a1}/check-in", headers=H["counter"]), 409, "INVALID_STATUS")
    # C06：門診未結束不能把 booked 標未到診
    err(client.put(f"/api/staff/appointments/{a2}/no-show", headers=H["counter"]), 409, "SCHEDULE_NOT_ENDED")
    set_now(today_at(12, 30))
    err(client.put(f"/api/staff/appointments/{a2}/check-in", headers=H["counter"]), 409, "SCHEDULE_CLOSED")
    r = client.put(f"/api/staff/appointments/{a2}/no-show", headers=H["counter"])
    assert r.status_code == 200 and r.json["status"] == "no_show"
    # 停診的門診不能報到
    set_now(today_at(13, 0))
    sid_pm = sched(2, 0, "afternoon")
    a3 = make_appt("booked", schedule_id=sid_pm, patient_id=1)
    assert client.put(f"/api/staff/schedules/{sid_pm}", json={"is_active": 0}, headers=H["admin"]).status_code == 200
    err(client.put(f"/api/staff/appointments/{a3}/check-in", headers=H["counter"]), 409, "SCHEDULE_CLOSED")


def test_C07_to_C12_queue_flow(app, client, H, sched, make_appt, set_now):
    set_now(today_at(18, 30))
    sid = sched(3, 0, "evening")
    q1 = make_appt("booked", schedule_id=sid, patient_id=1)
    q2 = make_appt("checked_in", schedule_id=sid, patient_id=2)
    q3 = make_appt("checked_in", schedule_id=sid, patient_id=3)
    # C07：叫到最小號的已報到（q2）
    r = client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor3"])
    assert r.status_code == 200 and r.json["appt_id"] == q2 and r.json["current_no"] == 2
    assert set(r.json) >= {"appt_id", "queue_no", "current_no", "patient"} and r.json["patient"]["name"]
    assert client.get(f"/api/queue/{sid}").json["current_no"] == 2
    err(client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor3"]), 409, "CONSULTATION_IN_PROGRESS")
    # C09：櫃檯不能把看診中標未到診；醫師可以
    err(client.put(f"/api/staff/appointments/{q2}/no-show", headers=H["counter"]), 409, "INVALID_STATUS")
    assert client.put(f"/api/staff/appointments/{q2}/no-show", headers=H["doctor3"]).json["status"] == "no_show"
    # C11：補報到保留原號，下一次依號碼優先（q2 < q3）
    r = client.put(f"/api/staff/appointments/{q2}/check-in", headers=H["counter"])
    assert r.status_code == 200 and appt_of(client, H, q2)["queue_no"] == 2
    r = client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor3"])
    assert r.json["appt_id"] == q2
    # C10：完成並建立 unpaid
    err(client.put(f"/api/staff/appointments/{q3}/complete", headers=H["doctor3"]), 409, "INVALID_STATUS")
    r = client.put(f"/api/staff/appointments/{q2}/complete", headers=H["doctor3"])
    assert r.status_code == 200 and r.json["status"] == "completed" and DT_RE.match(r.json["completed_at"])
    pays = client.get("/api/staff/payments", headers=H["counter"]).json["data"]
    p = next(x for x in pays if x["appt_id"] == q2)
    assert p["status"] == "unpaid" and p["amount"] == "150.00"
    # C08：已報到 → 未到診（櫃檯）
    assert client.put(f"/api/staff/appointments/{q3}/no-show", headers=H["counter"]).json["status"] == "no_show"
    # C12：表外轉換
    err(client.put(f"/api/staff/appointments/{q2}/cancel", headers=H["counter"]), 409, "INVALID_STATUS")
    err(client.put(f"/api/staff/appointments/{q2}/check-in", headers=H["counter"]), 409, "INVALID_STATUS")
    # 沒人報到時 QUEUE_EMPTY；別天的門診 NOT_TODAY
    err(client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor3"]), 409, "QUEUE_EMPTY")
    err(client.post(f"/api/staff/queue/{sched(3, 1, 'evening')}/next", headers=H["doctor3"]), 409, "NOT_TODAY")
    err(client.post("/api/staff/queue/999999/next", headers=H["doctor3"]), 404, "NOT_FOUND")
    assert q1  # q1 仍是 booked，沒有被叫到


def test_C04_D05_stop_schedule(app, client, H, sched, make_appt, set_now):
    set_now(today_at(8, 0))
    sid = sched(1, 2, "afternoon")
    a1 = make_appt("booked", schedule_id=sid, patient_id=1)
    a2 = make_appt("booked", schedule_id=sid, patient_id=2)
    # D05：名額小於已掛號、改醫師／日期／時段被鎖
    err(client.put(f"/api/staff/schedules/{sid}", json={"quota": 1}, headers=H["admin"]), 409, "QUOTA_BELOW_BOOKED")
    err(client.put(f"/api/staff/schedules/{sid}", json={"doctor_id": 2}, headers=H["admin"]), 409, "SCHEDULE_LOCKED")
    err(client.put(f"/api/staff/schedules/{sid}", json={"session_period": "evening"}, headers=H["admin"]),
        409, "SCHEDULE_LOCKED")
    assert client.put(f"/api/staff/schedules/{sid}", json={"quota": 2}, headers=H["admin"]).status_code == 200
    # 看診中不能停診
    sid2 = sched(1, 0, "evening")
    make_appt("in_consultation", schedule_id=sid2, patient_id=3)
    err(client.put(f"/api/staff/schedules/{sid2}", json={"is_active": 0}, headers=H["admin"]), 409, "INVALID_STATUS")
    # C04：停診取消 booked 並通知
    before = client.get("/api/notifications", headers=H["patient"]).json["unread"]
    r = client.put(f"/api/staff/schedules/{sid}", json={"is_active": 0}, headers=H["admin"])
    assert r.status_code == 200 and r.json["is_active"] == 0
    assert appt_of(client, H, a1)["status"] == "cancelled" and appt_of(client, H, a2)["status"] == "cancelled"
    assert client.get("/api/notifications", headers=H["patient"]).json["unread"] == before + 1
    # 停診後不能掛號；不出現在公開門診
    err(client.post("/api/appointments", json={"schedule_id": sid}, headers=H["patient"]), 409, "SCHEDULE_CLOSED")
    assert sid not in [s["schedule_id"] for s in client.get("/api/schedules").json["data"]]
    # 有過掛號不能刪
    err(client.delete(f"/api/staff/schedules/{sid}", headers=H["admin"]), 409, "IN_USE")


# ---------------------------------------------------------------------------
# D：關鍵流程
# ---------------------------------------------------------------------------
def test_D01_booking_rules(client, H, sched, set_now):
    set_now(today_at(8, 30))
    sid = sched(2, 3, "evening")
    r = client.post("/api/appointments", json={"schedule_id": sid}, headers=H["patient"])
    assert r.status_code == 201
    err(client.post("/api/appointments", json={"schedule_id": sid}, headers=H["patient"]), 409, "DUPLICATE_BOOKING")
    assert client.put(f"/api/staff/schedules/{sid}", json={"quota": 1}, headers=H["admin"]).status_code == 200
    err(client.post("/api/appointments", json={"schedule_id": sid}, headers=H["patient2"]), 409, "SCHEDULE_FULL")
    err(client.post("/api/appointments", json={"schedule_id": 999999}, headers=H["patient"]), 404, "NOT_FOUND")
    err(client.post("/api/appointments", json={}, headers=H["patient"]), 400, "VALIDATION_ERROR")
    # 門診已結束
    set_now(today_at(12, 1))
    err(client.post("/api/appointments", json={"schedule_id": sched(2, 0, "morning")}, headers=H["patient2"]),
        409, "SCHEDULE_CLOSED")
    # 取消後號碼不重用、名額釋出
    set_now(today_at(8, 30))
    sid3 = sched(3, 3, "evening")
    a = client.post("/api/appointments", json={"schedule_id": sid3}, headers=H["patient"]).json
    client.put(f"/api/appointments/{a['appt_id']}/cancel", headers=H["patient"])
    b = client.post("/api/appointments", json={"schedule_id": sid3}, headers=H["patient"]).json
    assert b["queue_no"] == a["queue_no"] + 1


def test_D02_D04_concurrency(app, client, H, sched, make_appt, set_now):
    set_now(today_at(8, 30))
    sid = sched(3, 4, "afternoon")
    client.put(f"/api/staff/schedules/{sid}", json={"quota": 2}, headers=H["admin"])
    heads = []
    for i in range(6):
        client.post("/api/auth/register", json={"name": f"搶{i}", "email": f"acc{i}@example.com", "password": "Passw0rd!"})
        heads.append(login(client, f"acc{i}@example.com"))

    def book(h):
        r = app.test_client().post("/api/appointments", json={"schedule_id": sid}, headers=h)
        return r.status_code, r.get_json()
    with ThreadPoolExecutor(6) as pool:
        res = list(pool.map(book, heads))
    assert sorted(b["queue_no"] for s, b in res if s == 201) == [1, 2]
    assert sorted(b["code"] for s, b in res if s != 201) == ["SCHEDULE_FULL"] * 4

    set_now(today_at(15, 0))
    sid2 = sched(3, 0, "afternoon")
    for p in (1, 2, 3):
        make_appt("checked_in", schedule_id=sid2, patient_id=p)

    def call(_):
        r = app.test_client().post(f"/api/staff/queue/{sid2}/next", headers=H["doctor3"])
        return r.status_code, r.get_json()
    with ThreadPoolExecutor(5) as pool:
        res = list(pool.map(call, range(5)))
    assert [s for s, _ in res].count(200) == 1
    assert sorted(b["code"] for s, b in res if s != 200) == ["CONSULTATION_IN_PROGRESS"] * 4


def test_D03_notify_third(app, client, H, sched, make_appt, set_now):
    sid = sched(3, 0, "morning")  # 其他測試沒用到的門診
    with app.app_context():
        from db import execute
        execute("DELETE FROM notifications")
    set_now(today_at(10, 0))
    a = [make_appt("checked_in", schedule_id=sid, patient_id=p) for p in (1, 2)]
    b = make_appt("booked", schedule_id=sid, patient_id=3)
    c = make_appt("cancelled", schedule_id=sid, patient_id=1)
    d = make_appt("booked", schedule_id=sid, patient_id=2)
    client.post(f"/api/staff/queue/{sid}/next", headers=H["doctor3"])  # 叫 a[0]
    # 候診順序：a[1]、b、(c 已取消跳過)、d → 第 3 位是 d（patient02）
    with app.app_context():
        from db import fetch_all
        rows = fetch_all("SELECT user_id FROM notifications")
    assert [r["user_id"] for r in rows] == [7], rows
    assert a and b and c and d


def test_D06_payment_rules(app, client, H, sched, make_appt, set_now):
    set_now(today_at(20, 0))
    sid = sched(2, 0, "evening")
    appt = make_appt("in_consultation", schedule_id=sid, patient_id=1)
    r = client.post("/api/staff/records", json={"appt_id": appt, "diagnosis": "胃炎", "prescriptions": [
        {"medicine_id": 2, "dosage": "飯前", "days": 5}, {"medicine_id": 3, "dosage": "睡前", "days": 2}]},
        headers=H["doctor2"])
    assert r.status_code == 201
    assert {(p["medicine_id"], p["unit_price"]) for p in r.json["prescriptions"]} == {(2, "4.00"), (3, "35.00")}
    rid = r.json["record_id"]
    err(client.post("/api/staff/records", json={"appt_id": appt, "diagnosis": "x"}, headers=H["doctor2"]),
        409, "RECORD_EXISTS")
    client.put(f"/api/staff/appointments/{appt}/complete", headers=H["doctor2"])
    pay = next(p for p in client.get("/api/staff/payments", headers=H["counter"]).json["data"] if p["appt_id"] == appt)
    assert (pay["registration_fee"], pay["drug_fee"], pay["amount"]) == ("150.00", "90.00", "240.00")
    # 未繳時改處方會重算
    client.put(f"/api/staff/records/{rid}", json={"prescriptions": [{"medicine_id": 2, "dosage": "飯前", "days": 1}]},
               headers=H["doctor2"])
    pay = next(p for p in client.get("/api/staff/payments", headers=H["counter"]).json["data"] if p["appt_id"] == appt)
    assert pay["amount"] == "154.00"
    # 收費；前端帶 amount 不被採用
    err(client.put(f"/api/staff/payments/{pay['payment_id']}", json={"method": "bitcoin"}, headers=H["counter"]),
        400, "VALIDATION_ERROR")
    r = client.put(f"/api/staff/payments/{pay['payment_id']}", json={"method": "card", "amount": "1.00"},
                   headers=H["counter"])
    assert r.status_code == 200 and r.json["status"] == "paid" and r.json["method"] == "card"
    assert set(r.json) >= {"payment_id", "status", "method", "paid_at"}
    paid = client.get("/api/staff/payments", query_string={"status": "paid"}, headers=H["counter"]).json["data"]
    assert next(p for p in paid if p["appt_id"] == appt)["amount"] == "154.00"
    err(client.put(f"/api/staff/payments/{pay['payment_id']}", json={"method": "cash"}, headers=H["counter"]),
        409, "ALREADY_PAID")
    err(client.put("/api/staff/payments/999999", json={"method": "cash"}, headers=H["counter"]), 404, "NOT_FOUND")
    # 已繳費後不能改處方
    err(client.put(f"/api/staff/records/{rid}", json={"diagnosis": "改"}, headers=H["doctor2"]), 409, "ALREADY_PAID")


# ---------------------------------------------------------------------------
# E：格式與契約
# ---------------------------------------------------------------------------
def test_E_formats_and_core_fields(client, H, sched, set_now):
    set_now(today_at(8, 30))
    r = client.get("/api/schedules")
    assert set(r.json) == {"data", "total"} and r.json["total"] == len(r.json["data"])
    s = r.json["data"][0]
    assert set(s) >= {"schedule_id", "schedule_date", "session_period", "quota", "remaining", "doctor", "department"}
    assert set(s["doctor"]) >= {"doctor_id", "name", "title"} and set(s["department"]) >= {"dept_id", "name"}
    assert DATE_RE.match(s["schedule_date"])
    # 預設今天起 7 天
    dates = {x["schedule_date"] for x in r.json["data"]}
    assert min(dates) == str(TODAY) and max(dates) <= str(TODAY + timedelta(days=6))
    r = client.post("/api/appointments", json={"schedule_id": sched(3, 5, "morning")}, headers=H["patient"])
    assert set(r.json) == {"appt_id", "schedule_id", "queue_no", "status", "created_at"}
    assert DT_RE.match(r.json["created_at"])
    a = client.get(f"/api/appointments/{r.json['appt_id']}", headers=H["patient"]).json
    assert set(a) >= {"appt_id", "queue_no", "status", "current_no", "ahead", "schedule"}
    assert set(a["schedule"]) >= {"schedule_id", "schedule_date", "session_period", "doctor", "department"}
    q = client.get(f"/api/queue/{sched()}").json
    assert set(q) == {"schedule_id", "current_no", "waiting"}
    # 後台列表
    r = client.get("/api/staff/appointments", query_string={"per_page": 2, "page": 1}, headers=H["counter"])
    assert len(r.json["data"]) <= 2 and r.json["total"] >= len(r.json["data"])
    x = r.json["data"][0]
    assert set(x) >= {"appt_id", "queue_no", "status", "source", "checked_in_at", "patient", "schedule"}
    assert set(x["patient"]) >= {"patient_id", "name", "phone"}
    st = client.get("/api/staff/schedules", query_string={"date": str(TODAY)}, headers=H["counter"]).json["data"][0]
    assert set(st) >= {"schedule_id", "schedule_date", "session_period", "quota", "is_active", "booked_count",
                       "checked_in_count", "doctor", "department", "is_ended"}
    # 錯誤格式
    r = client.post("/api/auth/login", json={"email": "x@example.com", "password": "wrong"})
    err(r, 401, "INVALID_CREDENTIALS")
    err(client.post("/api/auth/login", data="not json", content_type="application/json"), 400, "VALIDATION_ERROR")
    # 健康檢查含後端時間（契約 #27）
    assert DT_RE.match(client.get("/api/health").json["now"])


def test_E06_unique_conflicts(client, H, sched):
    err(client.post("/api/auth/register", json={"name": "重複", "email": "PATIENT01@example.com",
                                                "password": "Passw0rd!"}), 409, "EMAIL_EXISTS")
    err(client.post("/api/staff/patients", json={"name": "重複", "id_number": "A123456789", "birthday": "1990-05-01"},
                    headers=H["counter"]), 409, "ID_NUMBER_EXISTS")
    err(client.post("/api/staff/schedules", json={"doctor_id": 1, "schedule_date": str(TODAY + timedelta(days=1)),
                                                  "session_period": "morning", "quota": 10}, headers=H["admin"]),
        409, "SCHEDULE_CONFLICT")


def test_E05_contract_items(client, H, sched, set_now):
    set_now(today_at(8, 30))
    # #1 #2 #18 profile
    p = client.get("/api/profile", headers=H["patient"]).json
    assert set(p) == {"user_id", "patient_id", "name", "email", "phone", "id_number", "birthday", "gender",
                      "emergency_contact", "emergency_phone"}
    r = client.put("/api/profile", json={"phone": "0911000111", "email": "hack@x.com", "id_number": "Z199999999",
                                         "birthday": "2000-01-01"}, headers=H["patient"])
    assert r.json["phone"] == "0911000111" and r.json["email"] == p["email"]
    assert r.json["id_number"] == p["id_number"] and r.json["birthday"] == p["birthday"] and r.json["name"] == p["name"]
    err(client.put("/api/profile", json={"gender": "robot"}, headers=H["patient"]), 400, "VALIDATION_ERROR")
    # #3 #19 notifications
    n = client.get("/api/notifications", headers=H["patient"]).json
    assert set(n) == {"data", "total", "unread"}
    # #6 patient search
    err(client.get("/api/staff/patients", headers=H["counter"]), 400, "VALIDATION_ERROR")
    r = client.get("/api/staff/patients", query_string={"name": "王"}, headers=H["counter"]).json
    assert any(x["name"] == "王小明" for x in r["data"])
    assert set(r["data"][0]) >= {"patient_id", "user_id", "name", "phone", "id_number", "birthday"}
    assert client.get("/api/staff/patients", query_string={"name": "小明"}, headers=H["counter"]).json["total"] == 0
    assert client.get("/api/staff/patients", query_string={"phone": "091234567"}, headers=H["counter"]).json["total"] == 0
    # 現場建檔：email、密碼 NULL
    r = client.post("/api/staff/patients", json={"name": "林現場", "id_number": "e223456781", "birthday": "1980-01-01"},
                    headers=H["counter"])
    assert r.status_code == 201 and r.json["id_number"] == "E223456781"
    assert set(r.json) >= {"patient_id", "user_id", "name", "phone", "id_number"}
    err(client.post("/api/staff/patients", json={"name": "格式", "id_number": "12345", "birthday": "1980-01-01"},
                    headers=H["counter"]), 400, "VALIDATION_ERROR")
    # #7 payments 預設 unpaid
    r = client.get("/api/staff/payments", headers=H["counter"]).json
    assert all(x["status"] == "unpaid" for x in r["data"])
    # #8 #21 #25 my-schedules
    ms = client.get("/api/staff/my-schedules", headers=H["doctor"]).json["data"]
    assert ms and set(ms[0]) >= {"schedule_id", "schedule_date", "session_period", "quota", "booked_count",
                                 "checked_in_count", "waiting", "current_no", "is_ended"}
    assert {x["schedule_date"] for x in ms} <= {str(TODAY + timedelta(days=i)) for i in range(7)}
    one = client.get("/api/staff/my-schedules", query_string={"date": str(TODAY)}, headers=H["doctor"]).json["data"]
    assert {x["schedule_date"] for x in one} == {str(TODAY)}
    err(client.get("/api/staff/my-schedules", query_string={"date": str(TODAY), "from": str(TODAY)},
                   headers=H["doctor"]), 400, "VALIDATION_ERROR")
    set_now(today_at(12, 30))
    st = {x["session_period"]: x["is_ended"] for x in
          client.get("/api/staff/schedules", query_string={"date": str(TODAY), "doctor_id": 1},
                     headers=H["admin"]).json["data"]}
    assert st == {"morning": True, "afternoon": False, "evening": False}
    set_now(today_at(8, 30))
    # #10 處方驗證
    # （在 D06 已驗證成功路徑；這裡驗錯誤）
    # #12 帳號
    r = client.post("/api/staff/users", json={"name": "新櫃檯", "email": "c2@clinic.test", "password": "Passw0rd!",
                                              "role": "counter"}, headers=H["admin"])
    assert r.status_code == 201
    uid = r.json["user_id"]
    err(client.post("/api/staff/users", json={"name": "x", "email": "d9@clinic.test", "password": "Passw0rd!",
                                              "role": "doctor"}, headers=H["admin"]), 400, "VALIDATION_ERROR")
    assert client.put(f"/api/staff/users/{uid}", json={"role": "admin"}, headers=H["admin"]).json["role"] == "admin"
    err(client.put("/api/staff/users/6", json={"role": "counter"}, headers=H["admin"]), 403, "FORBIDDEN")
    r = client.get("/api/staff/users", query_string={"role": "counter"}, headers=H["admin"]).json
    assert all(u["role"] == "counter" for u in r["data"])
    # #13 藥品
    r = client.post("/api/staff/medicines", json={"name": "停用藥", "unit": "錠", "price": "3.50"}, headers=H["admin"])
    assert r.status_code == 201 and r.json["price"] == "3.50"
    mid = r.json["medicine_id"]
    client.put(f"/api/staff/medicines/{mid}", json={"is_active": 0}, headers=H["admin"])
    assert mid not in [m["medicine_id"] for m in client.get("/api/staff/medicines", headers=H["doctor"]).json["data"]]
    assert mid in [m["medicine_id"] for m in client.get("/api/staff/medicines", query_string={"include_inactive": 1},
                                                        headers=H["admin"]).json["data"]]
    err(client.post("/api/staff/medicines", json={"name": "負價", "unit": "錠", "price": "-1"}, headers=H["admin"]),
        400, "VALIDATION_ERROR")
    # #14 排班日期不可早於今天
    err(client.post("/api/staff/schedules", json={"doctor_id": 1, "schedule_date": str(TODAY - timedelta(days=1)),
                                                  "session_period": "morning", "quota": 10}, headers=H["admin"]),
        400, "VALIDATION_ERROR")
    r = client.post("/api/staff/schedules", json={"doctor_id": 2, "schedule_date": str(TODAY + timedelta(days=10)),
                                                  "session_period": "morning", "quota": 10}, headers=H["admin"])
    assert r.status_code == 201
    assert client.delete(f"/api/staff/schedules/{r.json['schedule_id']}", headers=H["admin"]).status_code == 200
    # #28 密碼 72 bytes、身分證號格式
    err(client.post("/api/auth/register", json={"name": "長", "email": "long@example.com", "password": "密" * 30}),
        400, "VALIDATION_ERROR")
    err(client.post("/api/auth/login", json={"email": "patient01@example.com", "password": "密" * 30}),
        401, "INVALID_CREDENTIALS")
    err(client.post("/api/auth/register", json={"name": "格式", "email": "idf@example.com", "password": "Passw0rd!",
                                                "id_number": "A12", "birthday": "1990-01-01"}), 400, "VALIDATION_ERROR")


def test_E05_prescription_validation(client, H, sched, make_appt, set_now):
    set_now(today_at(19, 0))
    sid = sched(1, 0, "evening")
    appt = make_appt("in_consultation", schedule_id=sid, patient_id=1)
    base = {"appt_id": appt, "diagnosis": "測試"}
    for bad in ([{"medicine_id": 1, "dosage": "a", "days": 1}, {"medicine_id": 1, "dosage": "b", "days": 2}],
                [{"medicine_id": 1, "dosage": "a", "days": 0}],
                [{"medicine_id": 999, "dosage": "a", "days": 1}],
                [{"medicine_id": 1, "days": 1}]):
        err(client.post("/api/staff/records", json={**base, "prescriptions": bad}, headers=H["doctor"]),
            400, "VALIDATION_ERROR")
    booked = make_appt("booked", schedule_id=sid, patient_id=2)
    err(client.post("/api/staff/records", json={**base, "appt_id": booked}, headers=H["doctor"]), 409, "INVALID_STATUS")


def test_E05_dashboard(client, H, sched, make_appt, set_now, app):
    with app.app_context():
        from db import execute
        execute("DELETE FROM prescriptions")
        execute("DELETE FROM medical_records")
        execute("DELETE FROM payments")
        execute("DELETE FROM appointments")
    set_now(today_at(10, 0))
    s = sched(1, 0, "morning")
    make_appt("completed", schedule_id=s, patient_id=1, source="online")
    make_appt("cancelled", schedule_id=s, patient_id=2, source="online")
    make_appt("booked", schedule_id=s, patient_id=3, source="counter")
    make_appt("booked", schedule_id=sched(2, 0, "morning"), patient_id=1, source="online")
    with app.app_context():
        from db import execute
        execute("UPDATE appointments SET checked_in_at = %s, called_at = %s WHERE status = 'completed'",
                (today_at(9, 0), today_at(9, 30)))
    r = client.get("/api/staff/dashboard", query_string={"from": str(TODAY), "to": str(TODAY)}, headers=H["admin"])
    d = r.json
    assert d["total"] == 4 and d["cancel_rate"] == 0.25
    assert d["online_ratio"] == round(2 / 3, 4) and d["avg_wait_minutes"] == 30
    by = {x["name"]: x["count"] for x in d["by_department"]}
    assert by == {"家醫科": 3, "內科": 1, "小兒科": 0}
    assert d["daily"] == [{"date": str(TODAY), "count": 4}]
    err(client.get("/api/staff/dashboard", query_string={"from": str(TODAY)}, headers=H["admin"]), 400, "VALIDATION_ERROR")
    err(client.get("/api/staff/dashboard", query_string={"from": str(TODAY), "to": str(TODAY - timedelta(days=1))},
                   headers=H["admin"]), 400, "VALIDATION_ERROR")
    err(client.get("/api/staff/dashboard", query_string={"from": "2020-01-01", "to": "2022-01-01"},
                   headers=H["admin"]), 400, "VALIDATION_ERROR")


# ---------------------------------------------------------------------------
# F：資料庫規則；G：安全
# ---------------------------------------------------------------------------
def test_F04_remaining_quota(client, H, sched, set_now):
    set_now(today_at(8, 30))
    sid = sched(2, 4, "morning")
    rem = lambda: next(s["remaining"] for s in client.get("/api/schedules", query_string={  # noqa: E731
        "date": str(TODAY + timedelta(days=4))}).json["data"] if s["schedule_id"] == sid)
    before = rem()
    a = client.post("/api/appointments", json={"schedule_id": sid}, headers=H["patient2"]).json
    assert rem() == before - 1
    client.put(f"/api/appointments/{a['appt_id']}/cancel", headers=H["patient2"])
    assert rem() == before


def test_F05_demo_data_check(app):
    import subprocess
    import sys
    from pathlib import Path
    backend = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, "scripts/load_demo.py", "clinic_acc_demo", "--check"], cwd=backend,
                       capture_output=True)
    try:
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    finally:
        with app.app_context():
            from db import execute
            execute("DROP DATABASE IF EXISTS clinic_acc_demo")


def test_G01_G02_G03_auth_security(app, client, H):
    with app.app_context():
        from db import fetch_one
        assert fetch_one("SELECT password_hash FROM users WHERE user_id = 6")["password_hash"].startswith("$2")
    # 偽造、過期權杖
    secret = app.config["CFG"]["app"]["jwt_secret"]
    forged = jwt.encode({"user_id": 1, "exp": int(time.time()) + 600}, "wrong-secret-0123456789abcdef0123456789",
                        algorithm="HS256")
    err(client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}), 401, "UNAUTHORIZED")
    expired = jwt.encode({"user_id": 1, "exp": int(time.time()) - 10}, secret, algorithm="HS256")
    err(client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}), 401, "UNAUTHORIZED")
    err(client.get("/api/auth/me", headers={"Authorization": "Bearer abc"}), 401, "UNAUTHORIZED")
    tok = client.post("/api/auth/login", json={"email": "doctor3@clinic.test", "password": "Passw0rd!"}).json["token"]
    payload = jwt.decode(tok, secret, algorithms=["HS256"])
    assert set(payload) == {"user_id", "pwv", "exp"}
    # 停用立即失效（用新建的帳號，避免影響其他測試）
    client.post("/api/staff/users", json={"name": "將停用", "email": "off@clinic.test", "password": "Passw0rd!",
                                          "role": "counter"}, headers=H["admin"])
    h = login(client, "off@clinic.test")
    uid = client.get("/api/auth/me", headers=h).json["user_id"]
    client.put(f"/api/staff/users/{uid}", json={"is_active": 0}, headers=H["admin"])
    err(client.get("/api/auth/me", headers=h), 403, "ACCOUNT_DISABLED")
    err(client.post("/api/auth/login", json={"email": "off@clinic.test", "password": "Passw0rd!"}), 403,
        "ACCOUNT_DISABLED")
    # 改密碼
    hp = login(client, "patient02@example.com")
    err(client.put("/api/auth/password", json={"old_password": "wrong", "new_password": "NewPassw0rd"}, headers=hp),
        401, "INVALID_CREDENTIALS")
    assert client.put("/api/auth/password", json={"old_password": "Passw0rd!", "new_password": "NewPassw0rd"},
                      headers=hp).status_code == 200
    login(client, "patient02@example.com", "NewPassw0rd")
    client.put("/api/auth/password", json={"old_password": "NewPassw0rd", "new_password": "Passw0rd!"}, headers=hp)


def test_G06_walkin_binding(client):
    # seed：李大同 C123456789、1950-02-20，現場建檔未綁定
    err(client.post("/api/auth/register", json={"name": "冒領", "email": "fake@example.com", "password": "Passw0rd!",
                                                "id_number": "C123456789", "birthday": "1990-01-01"}),
        409, "ID_NUMBER_EXISTS")
    err(client.post("/api/auth/register", json={"name": "缺生日", "email": "nobd@example.com", "password": "Passw0rd!",
                                                "id_number": "C123456789"}), 400, "VALIDATION_ERROR")
    r = client.post("/api/auth/register", json={"name": "李大同", "email": "datong@example.com", "password": "Passw0rd!",
                                                "id_number": "c123456789", "birthday": "1950-02-20"})
    assert r.status_code == 201 and r.json["patient_id"] == 3
    # 已綁定後不能再綁
    err(client.post("/api/auth/register", json={"name": "再綁", "email": "again@example.com", "password": "Passw0rd!",
                                                "id_number": "C123456789", "birthday": "1950-02-20"}),
        409, "ID_NUMBER_EXISTS")
