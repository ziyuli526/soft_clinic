"""預估候診時間（6.7.1 #29）與候診室叫號看板 GET /queue/today（6.7.1 #30）。"""
from datetime import timedelta

from conftest import login, login_as, today_at


def _history(app, make_appt, schedule_id, minutes_list, patient_id=2):
    """醫師的看診歷史：每筆 completed，叫號到完成的分鐘數依 minutes_list，時間都在今天 08:00 以前。"""
    from db import execute
    base = today_at(6, 0)
    for i, m in enumerate(minutes_list):
        appt_id = make_appt(status="completed", schedule_id=schedule_id, patient_id=patient_id)
        called = base + timedelta(minutes=i)
        with app.app_context():
            execute("UPDATE appointments SET called_at = %s, completed_at = %s WHERE appt_id = %s",
                    (called, called + timedelta(minutes=m), appt_id))


def test_estimate_wait(app, client, set_now, sched, make_appt):
    target = sched(2, 0, "afternoon")
    history = sched(2, 6, "evening")
    h = login(client, "patient01@example.com")
    make_appt(status="checked_in", schedule_id=target, patient_id=2)  # 1 號
    make_appt(status="booked", schedule_id=target, patient_id=3)      # 2 號
    mine = make_appt(status="booked", schedule_id=target, patient_id=1)  # 3 號，前方 2 人

    set_now(today_at(15, 0))
    # 樣本不足 5 筆：不估
    _history(app, make_appt, history, [10, 10, 10, 10])
    r = client.get(f"/api/appointments/{mine}", headers=h).json
    assert r["ahead"] == 2 and r["estimated_wait_minutes"] is None

    # 第 5 筆後：平均 10 分鐘 × 前方 2 人 = 20；異常值（0 分、300 分）不列入
    _history(app, make_appt, history, [10, 0, 300])
    r = client.get(f"/api/appointments/{mine}", headers=h).json
    assert r["estimated_wait_minutes"] == 20
    assert r["estimated_call_at"] == today_at(15, 20).strftime("%Y-%m-%d %H:%M:%S")

    # 平均 11 分鐘：22 → 進位到 25
    _history(app, make_appt, history, [16])  # 樣本 10,10,10,10,10,16 → 平均 11
    assert client.get(f"/api/appointments/{mine}", headers=h).json["estimated_wait_minutes"] == 25

    # 門診還沒開始（13:30，14:00 開診）：加上 30 分鐘
    set_now(today_at(13, 30))
    r = client.get(f"/api/appointments/{mine}", headers=h).json
    assert r["estimated_wait_minutes"] == 55
    assert r["estimated_call_at"] == today_at(14, 25).strftime("%Y-%m-%d %H:%M:%S")

    # 門診結束後不估
    set_now(today_at(17, 0))
    assert client.get(f"/api/appointments/{mine}", headers=h).json["estimated_wait_minutes"] is None


def test_estimate_not_applicable(app, client, set_now, sched, make_appt):
    h = login(client, "patient01@example.com")
    set_now(today_at(15, 0))
    tomorrow = make_appt(status="booked", schedule_id=sched(2, 1, "afternoon"), patient_id=1)
    done = make_appt(status="completed", schedule_id=sched(2, 0, "evening"), patient_id=1)
    for appt_id in (tomorrow, done):
        r = client.get(f"/api/appointments/{appt_id}", headers=h).json
        assert r["estimated_wait_minutes"] is None and r["estimated_call_at"] is None


def test_board_lists_open_sessions_without_patient_data(app, client, set_now, sched, make_appt):
    set_now(today_at(13, 0))  # 早診已結束
    r = client.get("/api/queue/today")  # 公開，不帶權杖
    assert r.status_code == 200
    rows = r.json["data"]
    assert r.json["total"] == len(rows) > 0
    assert {x["session_period"] for x in rows} == {"afternoon", "evening"}
    for x in rows:
        assert set(x) == {"schedule_id", "session_period", "department", "doctor", "current_no", "called_at",
                          "waiting"}
        assert set(x["department"]) == {"name"} and set(x["doctor"]) == {"name"}
    # 午診依科別排在晚診前面
    assert [x["session_period"] for x in rows] == sorted((x["session_period"] for x in rows),
                                                         key=["afternoon", "evening"].index)


def test_board_reflects_call_next(app, client, set_now, sched, make_appt):
    s = sched(3, 0, "afternoon")
    set_now(today_at(14, 5))
    make_appt(status="checked_in", schedule_id=s, patient_id=1)
    make_appt(status="checked_in", schedule_id=s, patient_id=2)
    row = next(x for x in client.get("/api/queue/today").json["data"] if x["schedule_id"] == s)
    assert row["current_no"] is None and row["called_at"] is None and row["waiting"] == 2

    r = client.post(f"/api/staff/queue/{s}/next", headers=login_as(client, "doctor3"))
    assert r.status_code == 200, r.json
    row = next(x for x in client.get("/api/queue/today").json["data"] if x["schedule_id"] == s)
    assert row["current_no"] == r.json["queue_no"] and row["waiting"] == 1
    assert row["called_at"] == today_at(14, 5).strftime("%Y-%m-%d %H:%M:%S")


def test_board_excludes_stopped_and_after_hours(app, client, set_now, sched):
    set_now(today_at(13, 0))
    s = sched(1, 0, "evening")
    client.put(f"/api/staff/schedules/{s}", json={"is_active": 0}, headers=login_as(client, "admin"))
    ids = {x["schedule_id"] for x in client.get("/api/queue/today").json["data"]}
    assert s not in ids
    set_now(today_at(21, 30))
    assert client.get("/api/queue/today").json == {"data": [], "total": 0}
