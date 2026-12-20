"""門診列鎖（spec 6.6）：掛號、叫號的交易必須先用 FOR UPDATE 鎖住門診列。

多執行緒搶名額的測試不一定能撞出競態，所以這裡直接驗證「有沒有拿鎖」：
另一條連線先對門診列加共享鎖（LOCK IN SHARE MODE），再送出請求。
- 有 FOR UPDATE：請求要拿排他鎖，會卡住，直到共享鎖放開才完成。
- 少了 FOR UPDATE：一般 SELECT 與外鍵檢查都和共享鎖相容，請求會直接完成，測試失敗。
"""
import threading

from conftest import login, login_as, today_at
from db import connect

WAIT = 1.0  # 秒：請求在這段時間內完成，就代表沒有等鎖


def _waits_for_schedule_lock(app, sid, send):
    conn = connect(app.config["CFG"])
    done, result = threading.Event(), {}

    def run():
        result["r"] = send()
        done.set()

    try:
        conn.begin()
        conn.cursor().execute("SELECT 1 FROM schedules WHERE schedule_id = %s LOCK IN SHARE MODE", (sid,))
        t = threading.Thread(target=run)
        t.start()
        blocked = not done.wait(WAIT)
    finally:
        conn.rollback()
        conn.close()
    t.join(30)
    return blocked, result.get("r")


def test_booking_locks_schedule_row(app, client, sched, set_now):
    set_now(today_at(8, 30))
    sid = sched(2, 2, "morning")
    h = login(client, "patient01@example.com")
    blocked, r = _waits_for_schedule_lock(
        app, sid, lambda: app.test_client().post("/api/appointments", json={"schedule_id": sid}, headers=h))
    assert blocked, "掛號沒有先鎖門診列（FOR UPDATE）"
    assert r.status_code == 201, r.json


def test_call_next_locks_schedule_row(app, client, sched, make_appt, set_now):
    set_now(today_at(14, 10))
    sid = sched(3, 0, "afternoon")
    make_appt("checked_in", schedule_id=sid, patient_id=1)
    h = login_as(client, "doctor3")
    blocked, r = _waits_for_schedule_lock(
        app, sid, lambda: app.test_client().post(f"/api/staff/queue/{sid}/next", headers=h))
    assert blocked, "叫號沒有先鎖門診列（FOR UPDATE）"
    assert r.status_code == 200, r.json
