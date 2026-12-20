"""資安回歸測試（計劃書 6.9）：把實際打穿過的攻擊寫成測試，修補後必須擋下。

- 現場建檔資料被冒領：只知道身分證號，暴力猜生日 → 失敗 5 次後鎖定
- 登入暴力破解、撞庫 → 依 email、IP 鎖定；鎖定期間正確密碼也回 429
- 改密碼後外洩的舊權杖仍可用 → 權杖帶密碼版本，改密碼即失效
- 登入時間差可推斷 email 是否註冊 → 帳號不存在也跑一次 bcrypt
"""
from datetime import date, timedelta

import bcrypt
import jwt
import pytest

import auth
from app import create_app
from conftest import TEST_DB, login


def code(r):
    return (r.get_json(silent=True) or {}).get("code")


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def fresh_app(app):
    """獨立的 app（節流計數從零開始），共用已重建的測試資料庫；proxy_hops = 1 以 X-Forwarded-For 模擬不同使用者 IP。"""
    a = create_app(mysql={"database": TEST_DB}, app={"proxy_hops": 1})
    a.config["TESTING"] = True
    a.config["FAKE_NOW"] = app.config["FAKE_NOW"]
    return a


def _walkin(client, counter_headers, id_number, birthday):
    r = client.post("/api/staff/patients", headers=counter_headers,
                    json={"name": "現場病患", "id_number": id_number, "birthday": birthday, "phone": "0911000000"})
    assert r.status_code == 201, r.json
    return r.json


def _bind(client, id_number, birthday, email, ip="203.0.113.10"):
    return client.post("/api/auth/register", headers={"X-Forwarded-For": ip}, json={
        "name": "攻擊者", "email": email, "password": "Passw0rd!", "id_number": id_number, "birthday": birthday})


def test_bind_bruteforce_locked_by_id_number(fresh_app):
    c = fresh_app.test_client()
    _walkin(c, login(c, "counter@clinic.test"), "E123450001", "1960-03-03")
    start = date(1960, 1, 1)
    # 不同 IP 輪流猜（模擬分散攻擊）：同一身分證號 5 次失敗後鎖定
    for i in range(5):
        r = _bind(c, "E123450001", (start + timedelta(days=i)).isoformat(), f"a{i}@evil.test", ip=f"198.51.100.{i + 1}")
        assert code(r) == "ID_NUMBER_EXISTS"
    # 鎖定後即使生日猜對也不綁定
    r = _bind(c, "E123450001", "1960-03-03", "a9@evil.test", ip="198.51.100.99")
    assert r.status_code == 429 and code(r) == "TOO_MANY_ATTEMPTS"
    assert c.post("/api/auth/login", json={"email": "a9@evil.test", "password": "Passw0rd!"}).status_code == 401
    # 其他身分證號不受影響：本人可以正常綁定
    _walkin(c, login(c, "counter@clinic.test"), "E123450002", "1970-07-07")
    assert _bind(c, "E123450002", "1970-07-07", "owner@example.test").status_code == 201


def test_bind_bruteforce_locked_by_ip(fresh_app):
    c = fresh_app.test_client()
    h = login(c, "counter@clinic.test")
    ids = [f"F1234500{i:02d}" for i in range(21)]
    for n in ids:
        _walkin(c, h, n, "1980-01-01")
    # 同一 IP 對不同身分證號各猜一次：第 21 次被 IP 上限擋下
    for n in ids[:20]:
        assert code(_bind(c, n, "1999-09-09", f"{n}@evil.test", ip="192.0.2.7")) == "ID_NUMBER_EXISTS"
    assert code(_bind(c, ids[20], "1980-01-01", "late@evil.test", ip="192.0.2.7")) == "TOO_MANY_ATTEMPTS"
    # 換個 IP 的正常使用者不受影響
    assert _bind(c, ids[20], "1980-01-01", "real@example.test", ip="192.0.2.8").status_code == 201


def test_login_locked_per_email_even_with_correct_password(fresh_app):
    c = fresh_app.test_client()
    for i in range(10):
        r = c.post("/api/auth/login", headers={"X-Forwarded-For": f"198.51.100.{i + 1}"},
                   json={"email": "doctor2@clinic.test", "password": f"guess-{i}xx"})
        assert code(r) == "INVALID_CREDENTIALS"
    r = c.post("/api/auth/login", json={"email": "doctor2@clinic.test", "password": "Passw0rd!"})
    assert r.status_code == 429 and code(r) == "TOO_MANY_ATTEMPTS" and "token" not in r.json
    # 其他帳號照常登入
    assert c.post("/api/auth/login", json={"email": "doctor3@clinic.test", "password": "Passw0rd!"}).status_code == 200


def test_login_success_resets_email_counter(fresh_app):
    c = fresh_app.test_client()
    for _ in range(9):
        c.post("/api/auth/login", json={"email": "counter@clinic.test", "password": "wrong-pass"})
    assert c.post("/api/auth/login", json={"email": "counter@clinic.test", "password": "Passw0rd!"}).status_code == 200
    for _ in range(9):
        assert code(c.post("/api/auth/login", json={"email": "counter@clinic.test", "password": "wrong-pass"})) \
            == "INVALID_CREDENTIALS"


def test_login_spraying_locked_per_ip(fresh_app):
    c = fresh_app.test_client()
    ip = {"X-Forwarded-For": "203.0.113.66"}
    for i in range(30):  # 一組常見密碼試 30 個 email（多數不存在）
        r = c.post("/api/auth/login", headers=ip, json={"email": f"victim{i}@example.com", "password": "Password1"})
        assert code(r) == "INVALID_CREDENTIALS"
    r = c.post("/api/auth/login", headers=ip, json={"email": "patient02@example.com", "password": "Passw0rd!"})
    assert code(r) == "TOO_MANY_ATTEMPTS"
    other = c.post("/api/auth/login", headers={"X-Forwarded-For": "203.0.113.67"},
                   json={"email": "patient02@example.com", "password": "Passw0rd!"})
    assert other.status_code == 200


def test_no_ip_throttle_without_proxy_config(app, client):
    """沒設 proxy_hops 時看到的都是 127.0.0.1：不做 IP 節流，避免所有使用者被一起鎖住。"""
    for i in range(35):
        client.post("/api/auth/login", json={"email": f"nobody{i}@example.com", "password": "wrong-pass"})
    assert client.post("/api/auth/login", json={"email": "admin@clinic.test", "password": "Passw0rd!"}).status_code == 200


def test_password_change_revokes_old_tokens(fresh_app):
    c = fresh_app.test_client()
    c.post("/api/staff/users", headers=login(c, "admin@clinic.test"),
           json={"name": "換密碼", "email": "pwchange@clinic.test", "password": "Passw0rd!", "role": "counter"})
    stolen = c.post("/api/auth/login", json={"email": "pwchange@clinic.test", "password": "Passw0rd!"}).json["token"]
    other_device = c.post("/api/auth/login",
                          json={"email": "pwchange@clinic.test", "password": "Passw0rd!"}).json["token"]
    r = c.put("/api/auth/password", headers=bearer(other_device),
              json={"old_password": "Passw0rd!", "new_password": "N3wPassw0rd!"})
    assert r.status_code == 200 and r.json["token"]
    assert code(c.get("/api/auth/me", headers=bearer(stolen))) == "UNAUTHORIZED"
    assert code(c.get("/api/auth/me", headers=bearer(other_device))) == "UNAUTHORIZED"
    assert c.get("/api/auth/me", headers=bearer(r.json["token"])).status_code == 200
    assert c.post("/api/auth/login", json={"email": "pwchange@clinic.test", "password": "N3wPassw0rd!"}).status_code == 200


def test_token_without_password_version_rejected(fresh_app):
    """修補前格式（只有 user_id、exp）的權杖、或 pwv 不符的權杖一律無效。"""
    c = fresh_app.test_client()
    secret = fresh_app.config["CFG"]["app"]["jwt_secret"]
    import time
    legacy = jwt.encode({"user_id": 1, "exp": int(time.time()) + 600}, secret, algorithm="HS256")
    assert code(c.get("/api/auth/me", headers=bearer(legacy))) == "UNAUTHORIZED"
    wrong = jwt.encode({"user_id": 1, "pwv": "0" * 16, "exp": int(time.time()) + 600}, secret, algorithm="HS256")
    assert code(c.get("/api/auth/me", headers=bearer(wrong))) == "UNAUTHORIZED"
    no_exp = jwt.encode({"user_id": 1, "pwv": "0" * 16}, secret, algorithm="HS256")
    assert code(c.get("/api/auth/me", headers=bearer(no_exp))) == "UNAUTHORIZED"


def test_old_password_guessing_locked(fresh_app):
    c = fresh_app.test_client()
    h = login(c, "doctor1@clinic.test")
    for i in range(5):
        r = c.put("/api/auth/password", headers=h, json={"old_password": f"wrong-{i}xxx", "new_password": "N3wPassw0rd!"})
        assert code(r) == "INVALID_CREDENTIALS"
    r = c.put("/api/auth/password", headers=h, json={"old_password": "Passw0rd!", "new_password": "N3wPassw0rd!"})
    assert code(r) == "TOO_MANY_ATTEMPTS"
    assert c.get("/api/auth/me", headers=h).status_code == 200  # 密碼沒被改，原權杖仍有效


def test_login_runs_bcrypt_for_unknown_email(fresh_app, monkeypatch):
    """帳號不存在、或現場建檔沒有密碼時，也要跑一次 bcrypt，回應時間才不會洩漏帳號是否存在。"""
    calls = []
    real = bcrypt.checkpw
    monkeypatch.setattr(auth.bcrypt, "checkpw", lambda pw, h: calls.append(1) or real(pw, h))
    c = fresh_app.test_client()
    for email in ("nobody-here@example.com", "patient01@example.com"):
        calls.clear()
        assert code(c.post("/api/auth/login", json={"email": email, "password": "wrong-pass"})) == "INVALID_CREDENTIALS"
        assert len(calls) == 1, email
