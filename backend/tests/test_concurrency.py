"""併發掛號：同時搶同一診，名額不會超賣、號碼不會重複（計劃書 6.6 的門診列鎖）。"""
from concurrent.futures import ThreadPoolExecutor

from conftest import login


def test_concurrent_booking(app, client):
    with app.app_context():
        from db import execute, fetch_one
        sid = fetch_one("SELECT schedule_id FROM schedules WHERE doctor_id = 2 ORDER BY schedule_id DESC LIMIT 1")["schedule_id"]
        execute("UPDATE schedules SET quota = 3 WHERE schedule_id = %s", (sid,))
    headers = []
    for i in range(8):
        email = f"race{i}@example.com"
        client.post("/api/auth/register", json={"name": f"併發{i}", "email": email, "password": "Passw0rd!"})
        headers.append(login(client, email))

    def book(h):
        r = app.test_client().post("/api/appointments", json={"schedule_id": sid}, headers=h)
        return r.status_code, r.json

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(book, headers))
    ok = [body["queue_no"] for code, body in results if code == 201]
    full = [body["code"] for code, body in results if code != 201]
    assert sorted(ok) == [1, 2, 3]
    assert full == ["SCHEDULE_FULL"] * 5
