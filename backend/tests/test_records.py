"""看診紀錄與處方（spec 4.6、6.4、6.7；契約補充第 9、10 項）。"""
from decimal import Decimal

from conftest import login_as, today_at

RX = [{"medicine_id": 1, "dosage": "一天三次，飯後", "days": 3},   # 6 元
      {"medicine_id": 2, "dosage": "胃痛時", "days": 2}]          # 4 元


def _q(app, sql, args=()):
    from db import fetch_all
    with app.app_context():
        return fetch_all(sql, args)


def _exec(app, sql, args=()):
    from db import execute
    with app.app_context():
        execute(sql, args)


def _amount(app, appt):
    return _q(app, "SELECT amount FROM payments WHERE appt_id = %s", (appt,))[0]["amount"]


def test_create_record(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    appt = make_appt("in_consultation", schedule_id=sched(1, 1, "afternoon"), patient_id=1)
    r = client.post("/api/staff/records", headers=h, json={
        "appt_id": appt, "diagnosis": "急性腸胃炎", "notes": "多喝水", "prescriptions": RX})
    assert r.status_code == 201, r.json
    body = r.json
    assert body["appt_id"] == appt and body["diagnosis"] == "急性腸胃炎" and body["notes"] == "多喝水"
    pres = {p["medicine_id"]: p for p in body["prescriptions"]}
    assert pres[1] == {"medicine_id": 1, "name": "普拿疼 500mg", "dosage": "一天三次，飯後", "days": 3,
                       "unit_price": "6.00"}
    assert pres[2]["unit_price"] == "4.00"

    # 同一掛號再建 → RECORD_EXISTS
    r = client.post("/api/staff/records", headers=h, json={"appt_id": appt, "diagnosis": "再一次"})
    assert r.status_code == 409 and r.json["code"] == "RECORD_EXISTS"


def test_create_record_on_completed_recalcs_unpaid(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    appt = make_appt("in_consultation", schedule_id=sched(1, 1, "afternoon"), patient_id=2)
    assert client.put(f"/api/staff/appointments/{appt}/complete", headers=h).status_code == 200
    assert _amount(app, appt) == Decimal("150.00")
    r = client.post("/api/staff/records", headers=h, json={"appt_id": appt, "diagnosis": "感冒", "prescriptions": RX})
    assert r.status_code == 201
    assert _amount(app, appt) == Decimal("176.00")  # 150 + 6×3 + 4×2


def test_create_record_errors(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    sid = sched(1, 2, "afternoon")
    appt = make_appt("in_consultation", schedule_id=sid, patient_id=1)

    def post(body, headers=h):
        return client.post("/api/staff/records", headers=headers, json=body)

    # 狀態不對
    for status in ("booked", "checked_in", "no_show", "cancelled"):
        other = make_appt(status, schedule_id=sid, patient_id=2)
        r = post({"appt_id": other, "diagnosis": "x"})
        assert r.status_code == 409 and r.json["code"] == "INVALID_STATUS", status
    # 不是自己的門診、角色不符、掛號不存在
    assert post({"appt_id": appt, "diagnosis": "x"}, login_as(client, "doctor2")).json["code"] == "FORBIDDEN"
    assert post({"appt_id": appt, "diagnosis": "x"}, login_as(client, "counter")).json["code"] == "FORBIDDEN"
    assert post({"appt_id": 999999, "diagnosis": "x"}).json["code"] == "NOT_FOUND"

    # 處方驗證（契約補充第 10 項）
    bad_bodies = [
        {"appt_id": appt},                                                        # 缺診斷
        {"appt_id": appt, "diagnosis": "  "},
        {"diagnosis": "x"},                                                       # 缺掛號
        {"appt_id": appt, "diagnosis": "x", "prescriptions": "普拿疼"},
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [RX[0], {**RX[0], "dosage": "另一種"}]},  # 重複藥品
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [{**RX[0], "days": 0}]},
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [{**RX[0], "days": -1}]},
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [{"medicine_id": 1, "days": 3}]},  # 缺用法
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [{**RX[0], "medicine_id": 999}]},  # 不存在
        {"appt_id": appt, "diagnosis": "x", "prescriptions": [{**RX[0], "medicine_id": 5}]},    # 停用
    ]
    _exec(app, "UPDATE medicines SET is_active = 0 WHERE medicine_id = 5")
    try:
        for body in bad_bodies:
            r = post(body)
            assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", body
    finally:
        _exec(app, "UPDATE medicines SET is_active = 1 WHERE medicine_id = 5")
    # 驗證失敗時整筆回滾，不會留下看診紀錄
    assert not _q(app, "SELECT 1 FROM medical_records WHERE appt_id = %s", (appt,))
    # 沒有處方也可以建立
    r = post({"appt_id": appt, "diagnosis": "追蹤"})
    assert r.status_code == 201 and r.json["prescriptions"] == [] and r.json["notes"] is None


def test_update_record_recalc_and_already_paid(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    appt = make_appt("in_consultation", schedule_id=sched(1, 3, "morning"), patient_id=1)
    rec = client.post("/api/staff/records", headers=h,
                      json={"appt_id": appt, "diagnosis": "感冒", "notes": "休息", "prescriptions": RX}).json
    rid = rec["record_id"]
    assert client.put(f"/api/staff/appointments/{appt}/complete", headers=h).status_code == 200
    assert _amount(app, appt) == Decimal("176.00")

    # 只改診斷：處方與醫囑不變
    r = client.put(f"/api/staff/records/{rid}", headers=h, json={"diagnosis": "流感"})
    assert r.status_code == 200, r.json
    assert r.json["diagnosis"] == "流感" and r.json["notes"] == "休息" and len(r.json["prescriptions"]) == 2

    # 整份取代處方 → 重算：150 + 40×5 = 350
    _exec(app, "UPDATE medicines SET price = 40 WHERE medicine_id = 3")  # 改價後開立取新價
    try:
        r = client.put(f"/api/staff/records/{rid}", headers=h,
                       json={"prescriptions": [{"medicine_id": 3, "dosage": "睡前一匙", "days": 5}]})
    finally:
        _exec(app, "UPDATE medicines SET price = 35 WHERE medicine_id = 3")
    assert r.status_code == 200
    assert r.json["prescriptions"] == [{"medicine_id": 3, "name": "止咳糖漿", "dosage": "睡前一匙",
                                        "days": 5, "unit_price": "40.00"}]
    assert _amount(app, appt) == Decimal("350.00")

    # 清空處方 → 只剩掛號費
    r = client.put(f"/api/staff/records/{rid}", headers=h, json={"prescriptions": [], "notes": None})
    assert r.json["prescriptions"] == [] and r.json["notes"] is None
    assert _amount(app, appt) == Decimal("150.00")

    # 錯誤
    assert client.put(f"/api/staff/records/{rid}", headers=login_as(client, "doctor2"),
                      json={"diagnosis": "x"}).json["code"] == "FORBIDDEN"
    assert client.put("/api/staff/records/999999", headers=h, json={"diagnosis": "x"}).json["code"] == "NOT_FOUND"
    r = client.put(f"/api/staff/records/{rid}", headers=h, json={"prescriptions": [{**RX[0], "days": 0}]})
    assert r.json["code"] == "VALIDATION_ERROR"
    r = client.put(f"/api/staff/records/{rid}", headers=h, json={"diagnosis": ""})
    assert r.json["code"] == "VALIDATION_ERROR"

    # 已繳費 → ALREADY_PAID，金額不再變動
    _exec(app, "UPDATE payments SET status = 'paid', method = 'cash', paid_at = %s WHERE appt_id = %s", (today_at(11, 0), appt))
    r = client.put(f"/api/staff/records/{rid}", headers=h, json={"prescriptions": RX})
    assert r.status_code == 409 and r.json["code"] == "ALREADY_PAID"
    assert _amount(app, appt) == Decimal("150.00")
    assert not _q(app, "SELECT 1 FROM prescriptions WHERE record_id = %s", (rid,))


def test_create_record_with_prescriptions_after_paid(app, client, make_appt, sched):
    h = login_as(client, "doctor")
    appt = make_appt("in_consultation", schedule_id=sched(1, 3, "evening"), patient_id=2)
    assert client.put(f"/api/staff/appointments/{appt}/complete", headers=h).status_code == 200
    _exec(app, "UPDATE payments SET status = 'paid', method = 'card', paid_at = %s WHERE appt_id = %s", (today_at(11, 0), appt))
    r = client.post("/api/staff/records", headers=h, json={"appt_id": appt, "diagnosis": "x", "prescriptions": RX})
    assert r.status_code == 409 and r.json["code"] == "ALREADY_PAID"
    # 只補診斷、不開藥仍可以；已繳金額不會被重算（例如之後掛號費調整過）
    _exec(app, "UPDATE payments SET amount = 120 WHERE appt_id = %s", (appt,))
    assert client.post("/api/staff/records", headers=h, json={"appt_id": appt, "diagnosis": "x"}).status_code == 201
    assert _amount(app, appt) == Decimal("120.00")


def test_patient_reads_own_records(app, client, make_appt, sched):
    doc = login_as(client, "doctor2")
    appt = make_appt("in_consultation", schedule_id=sched(2, 1, "morning"), patient_id=1)
    rid = client.post("/api/staff/records", headers=doc,
                      json={"appt_id": appt, "diagnosis": "高血壓", "prescriptions": RX[:1]}).json["record_id"]

    me = login_as(client, "patient")
    r = client.get("/api/records", headers=me)
    assert r.status_code == 200
    assert r.json["total"] == len(r.json["data"]) >= 1
    mine = next(x for x in r.json["data"] if x["record_id"] == rid)
    assert mine["appt_id"] == appt and mine["diagnosis"] == "高血壓" and mine["created_at"]
    assert mine["schedule"]["doctor"]["name"] == "陳怡君" and mine["schedule"]["department"]["name"] == "內科"
    assert mine["schedule"]["session_period"] == "morning"
    assert [{k: x[k] for k in ("name", "dosage", "days")} for x in mine["prescriptions"]] == [{"name": "普拿疼 500mg", "dosage": "一天三次，飯後", "days": 3}]

    assert client.get(f"/api/records/{rid}", headers=me).json == mine

    other = login_as(client, "patient2")
    assert all(x["record_id"] != rid for x in client.get("/api/records", headers=other).json["data"])
    r = client.get(f"/api/records/{rid}", headers=other)
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"
    assert client.get("/api/records/999999", headers=me).json["code"] == "NOT_FOUND"
    assert client.get("/api/records", headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"
    assert client.get("/api/records").json["code"] == "UNAUTHORIZED"


def test_doctor_reads_patient_records(app, client, make_appt, sched):
    doc2 = login_as(client, "doctor2")
    appt = make_appt("in_consultation", schedule_id=sched(2, 4, "morning"), patient_id=2)
    rid = client.post("/api/staff/records", headers=doc2, json={"appt_id": appt, "diagnosis": "胃炎"}).json["record_id"]

    r = client.get("/api/staff/records", query_string={"patient_id": 2}, headers=doc2)
    assert r.status_code == 200
    assert any(x["record_id"] == rid for x in r.json["data"])

    # 家醫科：今天早診 seed 已有 patient 2 的掛號 → 可以看（含其他醫師寫的紀錄）
    r = client.get("/api/staff/records", query_string={"patient_id": 2}, headers=login_as(client, "doctor"))
    assert r.status_code == 200 and any(x["record_id"] == rid for x in r.json["data"])

    # 小兒科：病患從未在自己門診掛號 → FORBIDDEN
    doc3 = login_as(client, "doctor3")
    r = client.get("/api/staff/records", query_string={"patient_id": 2}, headers=doc3)
    assert r.status_code == 403 and r.json["code"] == "FORBIDDEN"
    assert client.get("/api/staff/records", query_string={"patient_id": 999999}, headers=doc3).json["code"] == "FORBIDDEN"
    assert client.get("/api/staff/records", headers=doc3).json["code"] == "VALIDATION_ERROR"
    assert client.get("/api/staff/records", query_string={"patient_id": "abc"}, headers=doc3).json["code"] == "VALIDATION_ERROR"
    assert client.get("/api/staff/records", query_string={"patient_id": 2},
                      headers=login_as(client, "counter")).json["code"] == "FORBIDDEN"
