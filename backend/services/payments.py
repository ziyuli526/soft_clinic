"""收費金額（spec 4.6、6.6「收費」；契約補充第 9 項）。

金額 = 掛號費（db.ini [app] registration_fee）+ Σ(unit_price × days)。
看診完成時呼叫 create_unpaid()；醫師之後開立或修改處方時呼叫 recalc_if_unpaid()。
這兩個函式都要在呼叫端的 with transaction(): 裡執行。
"""
from decimal import Decimal

from flask import current_app

from db import execute, fetch_one

# 列表查詢用：以 a.appt_id 算出藥費，例如
#   SELECT p.*, {DRUG_FEE_SQL} AS drug_fee FROM payments p JOIN appointments a ON ...
DRUG_FEE_SQL = (
    "(SELECT COALESCE(SUM(pr.unit_price * pr.days), 0) FROM medical_records mr "
    "JOIN prescriptions pr ON pr.record_id = mr.record_id WHERE mr.appt_id = a.appt_id)"
)


def registration_fee():
    return Decimal(current_app.config["CFG"]["app"].get("registration_fee", "150")).quantize(Decimal("0.01"))


def drug_fee(appt_id):
    row = fetch_one(
        "SELECT COALESCE(SUM(pr.unit_price * pr.days), 0) AS fee FROM medical_records mr "
        "JOIN prescriptions pr ON pr.record_id = mr.record_id WHERE mr.appt_id = %s",
        (appt_id,),
    )
    return Decimal(row["fee"]).quantize(Decimal("0.01"))


def calc_amount(appt_id):
    """回傳 {registration_fee, drug_fee, amount}，皆為 Decimal。"""
    reg, drug = registration_fee(), drug_fee(appt_id)
    return {"registration_fee": reg, "drug_fee": drug, "amount": reg + drug}


def split_amount(amount, drug):
    """列表顯示用：已存的 amount 扣掉藥費就是當時的掛號費，避免掛號費設定改過後對不上。"""
    drug = Decimal(drug).quantize(Decimal("0.01"))
    return {"registration_fee": Decimal(amount) - drug, "drug_fee": drug}


def create_unpaid(appt_id):
    """看診完成時建立 unpaid 繳費；回傳 payment_id。"""
    cur = execute(
        "INSERT INTO payments (appt_id, amount, status) VALUES (%s, %s, 'unpaid')",
        (appt_id, calc_amount(appt_id)["amount"]),
    )
    return cur.lastrowid


def payment_status(appt_id):
    """None（尚未建立）、'unpaid' 或 'paid'。修改處方前用來判斷 ALREADY_PAID。"""
    row = fetch_one("SELECT status FROM payments WHERE appt_id = %s", (appt_id,))
    return row["status"] if row else None


def recalc_if_unpaid(appt_id):
    """處方變動後重算；尚未建立或已繳費時不動。"""
    execute(
        "UPDATE payments SET amount = %s WHERE appt_id = %s AND status = 'unpaid'",
        (calc_amount(appt_id)["amount"], appt_id),
    )
