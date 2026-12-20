"""管理員主檔與帳號：科別、醫師、帳號、藥品。"""
from conftest import login, login_as


def code(r):
    return r.json.get("code")


# ---------------------------------------------------------------- 科別
def test_department_crud(client):
    h = login_as(client, "admin")
    r = client.post("/api/staff/departments", json={"name": "皮膚科", "description": "皮膚疾病"}, headers=h)
    assert r.status_code == 201, r.json
    dept = r.json
    assert dept["name"] == "皮膚科" and dept["description"] == "皮膚疾病"

    r = client.put(f"/api/staff/departments/{dept['dept_id']}", json={"name": "皮膚專科"}, headers=h)
    assert r.status_code == 200 and r.json["name"] == "皮膚專科" and r.json["description"] == "皮膚疾病"

    r = client.delete(f"/api/staff/departments/{dept['dept_id']}", headers=h)
    assert r.status_code == 200
    names = [x["name"] for x in client.get("/api/departments").json["data"]]
    assert "皮膚專科" not in names


def test_department_errors(client):
    h = login_as(client, "admin")
    assert code(client.post("/api/staff/departments", json={"name": "家醫科"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.post("/api/staff/departments", json={}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.put("/api/staff/departments/2", json={"name": "家醫科"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.put("/api/staff/departments/999", json={"name": "x"}, headers=h)) == "NOT_FOUND"
    assert code(client.delete("/api/staff/departments/999", headers=h)) == "NOT_FOUND"
    r = client.delete("/api/staff/departments/1", headers=h)  # 家醫科仍有醫師
    assert r.status_code == 409 and code(r) == "IN_USE"
    # 名稱不變（改成自己原本的名字）不算重複
    assert client.put("/api/staff/departments/2", json={"name": "內科"}, headers=h).status_code == 200


def test_department_forbidden(client):
    for role in ("counter", "doctor", "patient"):
        h = login_as(client, role)
        assert code(client.post("/api/staff/departments", json={"name": "牙科"}, headers=h)) == "FORBIDDEN"
        assert code(client.put("/api/staff/departments/1", json={"name": "牙科"}, headers=h)) == "FORBIDDEN"
        assert code(client.delete("/api/staff/departments/3", headers=h)) == "FORBIDDEN"


# ---------------------------------------------------------------- 醫師
def test_list_doctors(client):
    h = login_as(client, "admin")
    r = client.get("/api/staff/doctors", headers=h)
    assert r.status_code == 200 and r.json["total"] == 3
    d = r.json["data"][0]
    assert d == {"doctor_id": 1, "user_id": 3, "name": "林家豪", "email": "doctor1@clinic.test",
                 "title": "主治醫師", "is_active": 1, "department": {"dept_id": 1, "name": "家醫科"}}
    r = client.get("/api/staff/doctors", query_string={"dept_id": 2}, headers=h)
    assert [x["doctor_id"] for x in r.json["data"]] == [2]


def test_create_doctor_and_login(client):
    h = login_as(client, "admin")
    body = {"name": "吳醫師", "email": "Doctor9@Clinic.test", "password": "Passw0rd!", "dept_id": 2}
    r = client.post("/api/staff/doctors", json=body, headers=h)
    assert r.status_code == 201, r.json
    doc = r.json
    assert doc["email"] == "doctor9@clinic.test" and doc["title"] is None and doc["is_active"] == 1
    assert doc["department"] == {"dept_id": 2, "name": "內科"}

    dh = login(client, "doctor9@clinic.test")
    assert client.get("/api/auth/me", headers=dh).json["role"] == "doctor"

    # 科別有醫師後就不能刪
    r = client.post("/api/staff/departments", json={"name": "眼科"}, headers=h)
    eye = r.json["dept_id"]
    client.put(f"/api/staff/doctors/{doc['doctor_id']}", json={"dept_id": eye}, headers=h)
    assert code(client.delete(f"/api/staff/departments/{eye}", headers=h)) == "IN_USE"


def test_create_doctor_errors(client):
    h = login_as(client, "admin")
    base = {"name": "某醫師", "email": "x@clinic.test", "password": "Passw0rd!", "dept_id": 1}
    r = client.post("/api/staff/doctors", json={**base, "email": "doctor1@clinic.test"}, headers=h)
    assert r.status_code == 409 and code(r) == "EMAIL_EXISTS"
    assert code(client.post("/api/staff/doctors", json={**base, "dept_id": 999}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.post("/api/staff/doctors", json={**base, "password": "short"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.post("/api/staff/doctors", json={**base, "email": "bad"}, headers=h)) == "VALIDATION_ERROR"
    # 失敗時不會留下帳號
    assert client.get("/api/staff/users", query_string={"q": "x@clinic"}, headers=h).json["total"] == 0
    for role in ("counter", "doctor"):
        assert code(client.post("/api/staff/doctors", json=base, headers=login_as(client, role))) == "FORBIDDEN"
        assert code(client.get("/api/staff/doctors", headers=login_as(client, role))) == "FORBIDDEN"


def test_update_doctor(client):
    h = login_as(client, "admin")
    r = client.put("/api/staff/doctors/3", json={"name": "張志明二", "title": "院長", "dept_id": 1}, headers=h)
    assert r.status_code == 200, r.json
    assert r.json["name"] == "張志明二" and r.json["title"] == "院長" and r.json["department"]["dept_id"] == 1

    r = client.put("/api/staff/doctors/3", json={"is_active": 0}, headers=h)
    assert r.json["is_active"] == 0
    r = client.post("/api/auth/login", json={"email": "doctor3@clinic.test", "password": "Passw0rd!"})
    assert r.status_code == 403 and code(r) == "ACCOUNT_DISABLED"
    assert 3 not in [x["doctor_id"] for x in client.get("/api/doctors").json["data"]]
    client.put("/api/staff/doctors/3", json={"is_active": True, "dept_id": 3}, headers=h)
    login(client, "doctor3@clinic.test")

    assert code(client.put("/api/staff/doctors/999", json={"name": "x"}, headers=h)) == "NOT_FOUND"
    assert code(client.put("/api/staff/doctors/3", json={"dept_id": 999}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.put("/api/staff/doctors/3", json={"is_active": 2}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.put("/api/staff/doctors/3", json={"name": ""}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.put("/api/staff/doctors/3", json={"name": "x"}, headers=login_as(client, "counter"))) == "FORBIDDEN"


# ---------------------------------------------------------------- 帳號
def test_list_users(client):
    h = login_as(client, "admin")
    r = client.get("/api/staff/users", headers=h)
    assert r.status_code == 200 and r.json["total"] >= 8
    u = r.json["data"][0]
    assert set(u) == {"user_id", "name", "email", "role", "phone", "is_active", "created_at"}

    r = client.get("/api/staff/users", query_string={"role": "patient"}, headers=h)
    assert all(x["role"] == "patient" for x in r.json["data"]) and r.json["total"] >= 3

    r = client.get("/api/staff/users", query_string={"q": "doctor2"}, headers=h)
    assert [x["email"] for x in r.json["data"]] == ["doctor2@clinic.test"]
    r = client.get("/api/staff/users", query_string={"q": "小美"}, headers=h)
    assert [x["user_id"] for x in r.json["data"]] == [2]

    r = client.get("/api/staff/users", query_string={"per_page": 2, "page": 2}, headers=h)
    assert [x["user_id"] for x in r.json["data"]] == [3, 4] and r.json["total"] >= 8

    assert code(client.get("/api/staff/users", query_string={"role": "boss"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.get("/api/staff/users", headers=login_as(client, "counter"))) == "FORBIDDEN"


def test_create_user(client):
    h = login_as(client, "admin")
    r = client.post("/api/staff/users", json={
        "name": "櫃檯阿明", "email": "counter2@clinic.test", "password": "Passw0rd!", "role": "counter"}, headers=h)
    assert r.status_code == 201, r.json
    assert r.json["role"] == "counter" and r.json["is_active"] == 1 and r.json["created_at"]
    login(client, "counter2@clinic.test")

    base = {"name": "某人", "email": "y@clinic.test", "password": "Passw0rd!", "role": "admin"}
    assert code(client.post("/api/staff/users", json={**base, "role": "doctor"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.post("/api/staff/users", json={**base, "role": "patient"}, headers=h)) == "VALIDATION_ERROR"
    assert code(client.post("/api/staff/users", json={**base, "role": None}, headers=h)) == "VALIDATION_ERROR"
    r = client.post("/api/staff/users", json={**base, "email": "COUNTER2@clinic.test"}, headers=h)
    assert r.status_code == 409 and code(r) == "EMAIL_EXISTS"
    assert code(client.post("/api/staff/users", json=base, headers=login_as(client, "doctor"))) == "FORBIDDEN"


def test_update_user(client):
    h = login_as(client, "admin")
    uid = client.post("/api/staff/users", json={
        "name": "臨時", "email": "temp@clinic.test", "password": "Passw0rd!", "role": "counter"}, headers=h).json["user_id"]

    r = client.put(f"/api/staff/users/{uid}", json={"name": "臨時管理員", "role": "admin"}, headers=h)
    assert r.status_code == 200 and r.json["name"] == "臨時管理員" and r.json["role"] == "admin"

    r = client.put(f"/api/staff/users/{uid}", json={"is_active": 0}, headers=h)
    assert r.json["is_active"] == 0
    r = client.post("/api/auth/login", json={"email": "temp@clinic.test", "password": "Passw0rd!"})
    assert code(r) == "ACCOUNT_DISABLED"

    # 可以停用任何角色（病患），但病患／醫師不能改角色
    r = client.put("/api/staff/users/7", json={"is_active": 0}, headers=h)
    assert r.status_code == 200 and r.json["is_active"] == 0
    assert code(client.post("/api/auth/login",
                            json={"email": "patient02@example.com", "password": "Passw0rd!"})) == "ACCOUNT_DISABLED"
    client.put("/api/staff/users/7", json={"is_active": 1}, headers=h)
    assert code(client.put("/api/staff/users/6", json={"role": "admin"}, headers=h)) == "FORBIDDEN"
    assert code(client.put("/api/staff/users/3", json={"role": "counter"}, headers=h)) == "FORBIDDEN"
    assert code(client.put("/api/staff/users/2", json={"role": "doctor"}, headers=h)) == "VALIDATION_ERROR"

    # 不能改自己的角色或停用自己；改自己的名字可以
    assert code(client.put("/api/staff/users/1", json={"role": "counter"}, headers=h)) == "FORBIDDEN"
    assert code(client.put("/api/staff/users/1", json={"is_active": 0}, headers=h)) == "FORBIDDEN"
    assert client.put("/api/staff/users/1", json={"name": "管理員"}, headers=h).status_code == 200

    assert code(client.put("/api/staff/users/999", json={"name": "x"}, headers=h)) == "NOT_FOUND"
    assert code(client.put("/api/staff/users/2", json={"name": "x"}, headers=login_as(client, "counter"))) == "FORBIDDEN"


# ---------------------------------------------------------------- 藥品
def test_medicines(client):
    h = login_as(client, "admin")
    r = client.post("/api/staff/medicines", json={"name": "維他命C", "unit": "錠", "price": 2.5}, headers=h)
    assert r.status_code == 201, r.json
    med = r.json
    assert med["price"] == "2.50" and med["is_active"] == 1

    r = client.put(f"/api/staff/medicines/{med['medicine_id']}", json={"price": "3", "is_active": 0}, headers=h)
    assert r.status_code == 200 and r.json["price"] == "3.00" and r.json["is_active"] == 0

    ids = [m["medicine_id"] for m in client.get("/api/staff/medicines", headers=h).json["data"]]
    assert med["medicine_id"] not in ids and len(ids) == 5
    r = client.get("/api/staff/medicines", query_string={"include_inactive": 1}, headers=h)
    assert med["medicine_id"] in [m["medicine_id"] for m in r.json["data"]]
    assert set(r.json["data"][0]) == {"medicine_id", "name", "unit", "price", "is_active"}

    # 醫師可讀，但只看得到使用中的藥品，也不能新增或修改
    dh = login_as(client, "doctor")
    r = client.get("/api/staff/medicines", query_string={"include_inactive": 1}, headers=dh)
    assert r.status_code == 200 and med["medicine_id"] not in [m["medicine_id"] for m in r.json["data"]]
    assert code(client.post("/api/staff/medicines", json={"name": "a", "unit": "錠", "price": 1}, headers=dh)) == "FORBIDDEN"
    assert code(client.put("/api/staff/medicines/1", json={"price": 1}, headers=dh)) == "FORBIDDEN"
    assert code(client.get("/api/staff/medicines", headers=login_as(client, "counter"))) == "FORBIDDEN"


def test_medicine_errors(client):
    h = login_as(client, "admin")
    base = {"name": "新藥", "unit": "錠", "price": 1}
    for bad_body in ({**base, "name": "胃乳片"}, {**base, "price": -1}, {**base, "price": 1.234},
                     {**base, "price": "abc"}, {**base, "price": None}, {**base, "unit": ""}):
        assert code(client.post("/api/staff/medicines", json=bad_body, headers=h)) == "VALIDATION_ERROR", bad_body
    assert code(client.put("/api/staff/medicines/1", json={"name": "胃乳片"}, headers=h)) == "VALIDATION_ERROR"
    assert client.put("/api/staff/medicines/2", json={"name": "胃乳片"}, headers=h).status_code == 200
    assert code(client.put("/api/staff/medicines/999", json={"price": 1}, headers=h)) == "NOT_FOUND"
    r = client.post("/api/staff/medicines", json={**base, "price": 0}, headers=h)
    assert r.status_code == 201 and r.json["price"] == "0.00"
