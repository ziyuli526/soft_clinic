"""測試共用設定：每個測試檔開始前把測試資料庫重建成初始資料。

測試資料庫與開發資料庫分開（預設 clinic_test；環境變數 CLINIC_TEST_DB 可改名，
多人或多個 agent 同時跑測試時各用一個），跑測試不會動到你手上的資料。
時間固定在「今天 08:30」（早診開始前），需要其他時間時用 set_now()。

常用輔助：
    login(client, email) / login_as(client, "doctor")    取得 Authorization 標頭
    sched(doctor_id=1, day=0, period="morning")          找 seed 的排班 schedule_id
    make_appt(status="checked_in", schedule_id=..., patient_id=...)   直接用 SQL 造掛號
"""
import os
from pathlib import Path
from datetime import datetime, time, timedelta

import pytest

from app import create_app
from clock import TW
from db import load_config
from scripts.reset_db import reset

TEST_DB = os.environ.get("CLINIC_TEST_DB", "clinic_test")
# 測試用固定資料，與 db/seed.sql（展示與部署用）分開，改展示資料不會影響測試
FIXTURE = Path(__file__).with_name("fixture.sql")


def today_at(hh, mm=0):
    return datetime.combine(datetime.now(TW).date(), time(hh, mm))


@pytest.fixture(scope="module")
def app():
    reset(load_config(), TEST_DB, seed=FIXTURE)
    app = create_app(mysql={"database": TEST_DB})
    app.config["TESTING"] = True
    app.config["FAKE_NOW"] = today_at(8, 30)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def set_now(app):
    original = app.config["FAKE_NOW"]

    def _set(dt):
        app.config["FAKE_NOW"] = dt
    yield _set
    app.config["FAKE_NOW"] = original


def login(client, email, password="Passw0rd!"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.json
    return {"Authorization": f"Bearer {r.json['token']}"}


@pytest.fixture
def patient(client):
    return login(client, "patient01@example.com")


ROLE_EMAIL = {
    "admin": "admin@clinic.test",
    "counter": "counter@clinic.test",
    "doctor": "doctor1@clinic.test",   # 家醫科，doctor_id = 1
    "doctor2": "doctor2@clinic.test",  # 內科，doctor_id = 2
    "doctor3": "doctor3@clinic.test",  # 小兒科，doctor_id = 3
    "patient": "patient01@example.com",  # patient_id = 1
    "patient2": "patient02@example.com",  # patient_id = 2
}


def login_as(client, role):
    return login(client, ROLE_EMAIL[role])


@pytest.fixture
def sched(app):
    """seed 排班的 schedule_id：sched(doctor_id, day=今天起第幾天, period)。"""
    def _find(doctor_id=1, day=0, period="morning"):
        from db import fetch_one
        with app.app_context():
            d = today_at(0).date() + timedelta(days=day)
            row = fetch_one(
                "SELECT schedule_id FROM schedules WHERE doctor_id = %s AND schedule_date = %s AND session_period = %s",
                (doctor_id, d, period),
            )
        return row["schedule_id"]
    return _find


# 各狀態要一併寫入的時間欄位
_STATUS_TIMES = {
    "booked": (),
    "checked_in": ("checked_in_at",),
    "in_consultation": ("checked_in_at", "called_at"),
    "completed": ("checked_in_at", "called_at", "completed_at"),
    "cancelled": ("cancelled_at",),
    "no_show": (),
}


@pytest.fixture
def make_appt(app):
    """直接用 SQL 新增一筆指定狀態的掛號，回傳 appt_id。號碼自動接在該診最後一號之後。

    不檢查名額與重複掛號，只用來佈置測試情境；要測掛號規則本身請呼叫 API。
    """
    def _make(status="booked", schedule_id=None, patient_id=1, source="online", queue_no=None):
        from db import execute, fetch_one
        with app.app_context():
            if schedule_id is None:
                schedule_id = fetch_one(
                    "SELECT schedule_id FROM schedules WHERE doctor_id = 1 AND schedule_date = %s "
                    "AND session_period = 'morning'", (today_at(0).date(),))["schedule_id"]
            if queue_no is None:
                queue_no = int(fetch_one(
                    "SELECT COALESCE(MAX(queue_no), 0) AS n FROM appointments WHERE schedule_id = %s",
                    (schedule_id,))["n"]) + 1
            cols = ["patient_id", "schedule_id", "queue_no", "status", "source", "created_at"]
            vals = [patient_id, schedule_id, queue_no, status, source, app.config["FAKE_NOW"]]
            for c in _STATUS_TIMES[status]:
                cols.append(c)
                vals.append(app.config["FAKE_NOW"])
            cur = execute(
                f"INSERT INTO appointments ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})", vals)
            return cur.lastrowid
    return _make
