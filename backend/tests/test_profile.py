"""個人資料：GET / PUT /profile（契約補充第 1、2 項）。"""
from conftest import login_as

PROFILE_KEYS = {"user_id", "patient_id", "name", "email", "phone", "id_number", "birthday",
                "gender", "emergency_contact", "emergency_phone"}


def test_get_profile(client, patient):
    r = client.get("/api/profile", headers=patient)
    assert r.status_code == 200, r.json
    assert set(r.json) == PROFILE_KEYS
    assert r.json["user_id"] == 6 and r.json["patient_id"] == 1
    assert r.json["name"] == "王小明" and r.json["email"] == "patient01@example.com"
    assert r.json["id_number"] == "A123456789" and r.json["birthday"] == "1990-05-01"
    assert r.json["gender"] == "male" and r.json["emergency_contact"] is None


def test_profile_requires_login_and_patient(client):
    assert client.get("/api/profile").json["code"] == "UNAUTHORIZED"
    assert client.put("/api/profile", json={"name": "x"}).json["code"] == "UNAUTHORIZED"
    h = login_as(client, "counter")
    assert client.get("/api/profile", headers=h).json["code"] == "FORBIDDEN"
    assert client.put("/api/profile", json={"name": "x"}, headers=h).json["code"] == "FORBIDDEN"


def test_update_profile(client):
    h = login_as(client, "patient2")
    r = client.put("/api/profile", headers=h, json={
        "name": " 陳小華二 ", "phone": "0999000111", "gender": "other",
        "emergency_contact": "陳媽媽", "emergency_phone": "0288887777",
    })
    assert r.status_code == 200, r.json
    assert set(r.json) == PROFILE_KEYS
    assert r.json["name"] == "陳小華二" and r.json["phone"] == "0999000111"
    assert r.json["gender"] == "other"
    assert r.json["emergency_contact"] == "陳媽媽" and r.json["emergency_phone"] == "0288887777"
    # 再讀一次確認已寫入
    assert client.get("/api/profile", headers=h).json == r.json


def test_update_profile_partial_and_clear(client):
    h = login_as(client, "patient2")
    client.put("/api/profile", headers=h, json={"emergency_contact": "某人", "phone": "0911111111"})
    r = client.put("/api/profile", headers=h, json={"emergency_contact": "", "gender": None})
    assert r.status_code == 200, r.json
    assert r.json["emergency_contact"] is None and r.json["gender"] is None
    assert r.json["phone"] == "0911111111"  # 沒帶的欄位不變


def test_update_profile_ignores_readonly_fields(client, patient):
    r = client.put("/api/profile", headers=patient, json={
        "email": "hacker@example.com", "id_number": "Z999999999", "birthday": "2000-01-01",
        "patient_id": 2, "user_id": 7, "role": "admin", "phone": "0900000000",
    })
    assert r.status_code == 200, r.json
    assert r.json["email"] == "patient01@example.com"
    assert r.json["id_number"] == "A123456789" and r.json["birthday"] == "1990-05-01"
    assert r.json["user_id"] == 6 and r.json["patient_id"] == 1
    assert r.json["phone"] == "0900000000"
    assert client.get("/api/auth/me", headers=patient).json["role"] == "patient"


def test_update_profile_validation(client, patient):
    bad_bodies = [
        {"gender": "unknown"},
        {"name": ""},
        {"name": None},
        {"name": "x" * 101},
        {"phone": "1" * 21},
        {"emergency_phone": "1" * 21},
        {"emergency_contact": 123},
    ]
    for body in bad_bodies:
        r = client.put("/api/profile", headers=patient, json=body)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", body
    r = client.put("/api/profile", headers=patient, data="not json", content_type="application/json")
    assert r.json["code"] == "VALIDATION_ERROR"
    # 失敗的請求不會改到資料
    assert client.get("/api/profile", headers=patient).json["name"] == "王小明"
