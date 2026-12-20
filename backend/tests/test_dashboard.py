"""B5：統計報表（契約補充第 16 項）。"""
from datetime import timedelta

from conftest import login_as, today_at


def day(n=0):
    return (today_at(0).date() + timedelta(days=n)).isoformat()


def get(client, frm, to, role="admin"):
    return client.get("/api/staff/dashboard", query_string={"from": frm, "to": to}, headers=login_as(client, role))


def set_wait(app, appt_id, checked_in, called):
    from db import execute
    with app.app_context():
        execute("UPDATE appointments SET checked_in_at = %s, called_at = %s WHERE appt_id = %s",
                (checked_in, called, appt_id))


def test_seed_today(client):
    # seed：今天家醫科早診 3 筆 booked（2 online、1 counter）
    r = get(client, day(0), day(0))
    assert r.status_code == 200
    assert r.json == {
        "total": 3, "cancel_rate": 0, "online_ratio": 0.6667, "avg_wait_minutes": 0,
        "by_department": [{"dept_id": 1, "name": "家醫科", "count": 3},
                          {"dept_id": 2, "name": "內科", "count": 0},
                          {"dept_id": 3, "name": "小兒科", "count": 0}],
        "daily": [{"date": day(0), "count": 3}],
    }


def test_known_data(client, app, sched, make_appt):
    s1 = sched(1, 2, "morning")    # 家醫科
    s2 = sched(2, 3, "afternoon")  # 內科
    make_appt("booked", schedule_id=s1, patient_id=1, source="online")
    make_appt("checked_in", schedule_id=s1, patient_id=2, source="counter")
    make_appt("cancelled", schedule_id=s1, patient_id=3, source="online")
    a = make_appt("completed", schedule_id=s2, patient_id=1, source="online")
    b = make_appt("no_show", schedule_id=s2, patient_id=2, source="counter")
    base = today_at(8, 0)
    set_wait(app, a, base, base + timedelta(minutes=10))
    set_wait(app, b, base, base + timedelta(minutes=25))

    r = get(client, day(1), day(4))
    assert r.status_code == 200, r.json
    d = r.json
    assert d["total"] == 5
    assert d["cancel_rate"] == 0.2           # 1 / 5
    assert d["online_ratio"] == 0.5          # 未取消 4 筆中線上 2 筆
    assert d["avg_wait_minutes"] == 17.5     # (10 + 25) / 2；checked_in 未叫號不算
    assert [x["count"] for x in d["by_department"]] == [3, 2, 0]
    assert d["daily"] == [{"date": day(1), "count": 0}, {"date": day(2), "count": 3},
                          {"date": day(3), "count": 2}, {"date": day(4), "count": 0}]
    assert all(isinstance(d[k], (int, float)) for k in ("cancel_rate", "online_ratio", "avg_wait_minutes"))

    # 期間含今天：seed 3 筆一起算
    d = get(client, day(0), day(3)).json
    assert d["total"] == 8 and d["online_ratio"] == round(4 / 7, 4)


def test_empty_range(client):
    d = get(client, day(30), day(31)).json
    assert d["total"] == 0 and d["cancel_rate"] == 0 and d["online_ratio"] == 0 and d["avg_wait_minutes"] == 0
    assert [x["count"] for x in d["by_department"]] == [0, 0, 0]
    assert d["daily"] == [{"date": day(30), "count": 0}, {"date": day(31), "count": 0}]


def test_dashboard_errors(client):
    h = login_as(client, "admin")
    for q in ({"from": day(0)}, {"to": day(0)}, {}, {"from": day(2), "to": day(1)},
              {"from": "2026-13-01", "to": day(0)}, {"from": day(0), "to": day(366)}):
        r = client.get("/api/staff/dashboard", query_string=q, headers=h)
        assert r.status_code == 400 and r.json["code"] == "VALIDATION_ERROR", q
    assert get(client, day(0), day(365)).status_code == 200  # 366 天
    assert get(client, day(0), day(0), role="counter").json["code"] == "FORBIDDEN"
