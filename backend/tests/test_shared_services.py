"""W0 共用服務與測試輔助的基本檢查。"""
from decimal import Decimal

from conftest import login_as


def test_make_appt_and_sched(app, make_appt, sched):
    sid = sched(doctor_id=2, day=1, period="evening")
    appt = make_appt("in_consultation", schedule_id=sid, patient_id=2)
    with app.app_context():
        from db import fetch_one
        a = fetch_one("SELECT * FROM appointments WHERE appt_id = %s", (appt,))
    assert a["status"] == "in_consultation" and a["queue_no"] == 1
    assert a["called_at"] is not None and a["completed_at"] is None


def test_payments_and_notify(app, client, make_appt):
    appt = make_appt("completed", patient_id=2)
    with app.app_context():
        from db import execute, fetch_one, transaction
        from services.notifications import notify_patient
        from services.payments import calc_amount, create_unpaid, payment_status, recalc_if_unpaid
        with transaction():
            rid = execute("INSERT INTO medical_records (appt_id, diagnosis) VALUES (%s, '感冒')", (appt,)).lastrowid
            execute("INSERT INTO prescriptions VALUES (%s, 1, '一天三次', 3, 6.00)", (rid,))
            pid = create_unpaid(appt)
        assert calc_amount(appt) == {"registration_fee": Decimal("150.00"), "drug_fee": Decimal("18.00"),
                                     "amount": Decimal("168.00")}
        execute("UPDATE prescriptions SET days = 5 WHERE record_id = %s", (rid,))
        recalc_if_unpaid(appt)
        assert fetch_one("SELECT amount FROM payments WHERE payment_id = %s", (pid,))["amount"] == Decimal("180.00")
        assert payment_status(appt) == "unpaid"
        notify_patient(2, "測試通知")
        n = fetch_one("SELECT COUNT(*) AS n FROM notifications WHERE user_id = 7")["n"]
    assert n == 1
    assert login_as(client, "admin")["Authorization"].startswith("Bearer ")
