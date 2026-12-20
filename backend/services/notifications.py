"""通知（契約補充第 4 項）：只在叫號通知候診第 3 位、停診通知受影響病患時發送。

呼叫端若在 with transaction(): 內呼叫，通知會和業務資料一起提交或回滾。
"""
import clock
from db import execute, fetch_one


def notify(user_id, message):
    execute(
        "INSERT INTO notifications (user_id, message, is_read, created_at) VALUES (%s, %s, 0, %s)",
        (user_id, message, clock.now()),
    )


def notify_patient(patient_id, message):
    row = fetch_one("SELECT user_id FROM patient_profiles WHERE patient_id = %s", (patient_id,))
    if row:
        notify(row["user_id"], message)
