"""通知：GET /notifications、PUT /notifications/{id}/read（契約補充第 3 項）。"""
from datetime import timedelta

import pytest

from conftest import login_as, today_at

PATIENT_USER = 6   # patient01
PATIENT2_USER = 7  # patient02
COUNTER_USER = 2


@pytest.fixture
def notify(app):
    """在指定時間造一則通知，回傳 notif_id。"""
    def _notify(user_id, message, at=None):
        from db import fetch_one
        from services.notifications import notify as _n
        original = app.config["FAKE_NOW"]
        if at is not None:
            app.config["FAKE_NOW"] = at
        try:
            with app.app_context():
                _n(user_id, message)
                return fetch_one("SELECT LAST_INSERT_ID() AS id")["id"]
        finally:
            app.config["FAKE_NOW"] = original
    return _notify


def test_list_notifications_newest_first(client, patient, notify):
    base = today_at(8, 0)
    a = notify(PATIENT_USER, "舊通知", base)
    b = notify(PATIENT_USER, "新通知", base + timedelta(minutes=5))
    notify(PATIENT2_USER, "別人的通知", base + timedelta(minutes=10))

    r = client.get("/api/notifications", headers=patient)
    assert r.status_code == 200, r.json
    ids = [n["notif_id"] for n in r.json["data"]]
    assert ids[:2] == [b, a]
    assert all(n["message"] != "別人的通知" for n in r.json["data"])
    first = r.json["data"][0]
    assert set(first) == {"notif_id", "message", "is_read", "created_at"}
    assert first["is_read"] is False and first["message"] == "新通知"
    assert r.json["total"] == 2 and r.json["unread"] == 2


def test_mark_read(client, patient, notify):
    nid = notify(PATIENT_USER, "快輪到您了")
    before = client.get("/api/notifications", headers=patient).json["unread"]

    r = client.put(f"/api/notifications/{nid}/read", headers=patient)
    assert r.status_code == 200, r.json
    assert r.json == {"notif_id": nid, "is_read": True}

    data = client.get("/api/notifications", headers=patient).json
    assert data["unread"] == before - 1
    assert next(n for n in data["data"] if n["notif_id"] == nid)["is_read"] is True
    # 重複標記仍成功
    assert client.put(f"/api/notifications/{nid}/read", headers=patient).status_code == 200


def test_mark_read_others_forbidden(client, patient, notify):
    nid = notify(PATIENT2_USER, "陳小華的通知")
    r = client.put(f"/api/notifications/{nid}/read", headers=patient)
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"
    # 本人看到的仍是未讀
    h2 = login_as(client, "patient2")
    n = next(x for x in client.get("/api/notifications", headers=h2).json["data"] if x["notif_id"] == nid)
    assert n["is_read"] is False


def test_mark_read_not_found(client, patient):
    r = client.put("/api/notifications/999999/read", headers=patient)
    assert r.status_code == 404 and r.json["code"] == "NOT_FOUND"


def test_requires_login(client):
    assert client.get("/api/notifications").json["code"] == "UNAUTHORIZED"
    assert client.put("/api/notifications/1/read").json["code"] == "UNAUTHORIZED"


def test_staff_roles_can_use(client, notify):
    nid = notify(COUNTER_USER, "櫃檯通知")
    h = login_as(client, "counter")
    r = client.get("/api/notifications", headers=h)
    assert r.status_code == 200 and [n["notif_id"] for n in r.json["data"]] == [nid]
    assert client.put(f"/api/notifications/{nid}/read", headers=h).json["is_read"] is True
    for role in ("doctor", "admin"):
        r = client.get("/api/notifications", headers=login_as(client, role))
        assert r.status_code == 200 and r.json == {"data": [], "total": 0, "unread": 0}


def test_limit_50(client, notify):
    base = today_at(23, 0)  # 晚於本檔其他通知，才能確認最新的排最前
    for i in range(55):
        notify(PATIENT2_USER, f"通知 {i}", base + timedelta(seconds=i))
    r = client.get("/api/notifications", headers=login_as(client, "patient2"))
    assert len(r.json["data"]) == 50
    assert r.json["data"][0]["message"] == "通知 54"
    assert r.json["total"] >= 55 and r.json["unread"] >= 55
