"""載入展示資料：重建資料庫後依序執行 db/schema.sql、db/seed.sql、db/demo.sql。

    .venv/Scripts/python scripts/load_demo.py                  重建 db.ini 指定的資料庫並載入展示資料
    .venv/Scripts/python scripts/load_demo.py clinic_demo      指定資料庫名稱
    .venv/Scripts/python scripts/load_demo.py --check          載入後檢查資料一致性（也可只檢查：--check-only）

展示資料的日期以「今天」推算（今天各診有看診中、候診中、待繳等狀態，以及過去 14 天的統計資料）。
晚上展示當日門診時，可在 db.ini 設定 fake_now = 10:00，讓後端時間停在早診進行中。
"""
import sys
from decimal import Decimal
from pathlib import Path

from pymysql.constants import CLIENT

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import connect, load_config  # noqa: E402
from scripts.reset_db import DB_DIR, reset, run_file  # noqa: E402

STATUSES = ("booked", "checked_in", "in_consultation", "completed", "cancelled", "no_show")


def load(cfg, database=None):
    name = reset(cfg, database)
    conn = connect(cfg, database=False, client_flag=CLIENT.MULTI_STATEMENTS)
    try:
        conn.select_db(name)
        run_file(conn, DB_DIR / "demo.sql")
    finally:
        conn.close()
    return name


def check(cfg, database=None):
    """檢查展示資料是否符合規格的資料規則；回傳問題清單（空清單表示通過）。"""
    name = database or cfg["mysql"]["database"]
    fee = Decimal(cfg["app"].get("registration_fee", "150"))
    conn = connect(cfg, database=False)
    conn.select_db(name)
    problems = []

    def rows(sql, args=None):
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    try:
        # 今天每種狀態、兩種來源都有
        today = {r["status"] for r in rows(
            "SELECT DISTINCT a.status FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
            "WHERE s.schedule_date = CURDATE()")}
        problems += [f"今天沒有 {st} 的掛號" for st in STATUSES if st not in today]
        sources = {r["source"] for r in rows("SELECT DISTINCT source FROM appointments")}
        problems += [f"沒有 {src} 來源的掛號" for src in ("online", "counter") if src not in sources]
        # 沒有帳號（無法登入）的病患不會有線上掛號
        for r in rows("SELECT a.appt_id FROM appointments a JOIN patient_profiles p ON p.patient_id = a.patient_id "
                      "JOIN users u ON u.user_id = p.user_id WHERE a.source = 'online' AND u.password_hash IS NULL"):
            problems.append(f"掛號 {r['appt_id']} 是線上掛號，但病患沒有帳號")
        # 掛號不早於病患建檔；號碼依掛號時間遞增；取消不早於掛號
        for r in rows("SELECT a.appt_id FROM appointments a JOIN patient_profiles p ON p.patient_id = a.patient_id "
                      "JOIN users u ON u.user_id = p.user_id WHERE a.created_at < u.created_at"):
            problems.append(f"掛號 {r['appt_id']} 早於病患建檔")
        for r in rows("SELECT DISTINCT a.schedule_id FROM appointments a JOIN appointments b "
                      "ON b.schedule_id = a.schedule_id AND a.queue_no < b.queue_no AND a.created_at > b.created_at"):
            problems.append(f"門診 {r['schedule_id']} 的號碼順序與掛號時間不符")
        problems += [f"掛號 {r['appt_id']} 取消早於掛號"
                     for r in rows("SELECT appt_id FROM appointments WHERE cancelled_at < created_at")]
        # 小兒科只看未滿 18 歲；兒童只看小兒科或耳鼻喉科
        for r in rows("SELECT a.appt_id, d.dept_id, TIMESTAMPDIFF(YEAR, p.birthday, s.schedule_date) AS age "
                      "FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
                      "JOIN doctors d ON d.doctor_id = s.doctor_id JOIN patient_profiles p ON p.patient_id = a.patient_id "
                      "WHERE (d.dept_id = 3) <> (TIMESTAMPDIFF(YEAR, p.birthday, s.schedule_date) < 18) AND d.dept_id <> 4"):
            problems.append(f"掛號 {r['appt_id']}：{r['age']} 歲病患掛科別 {r['dept_id']}")
        # 降血壓藥只開給高血壓
        for r in rows("SELECT r.record_id FROM prescriptions pr JOIN medical_records r ON r.record_id = pr.record_id "
                      "WHERE pr.medicine_id = 7 AND r.diagnosis <> '高血壓追蹤'"):
            problems.append(f"看診紀錄 {r['record_id']} 不是高血壓卻開降血壓藥")

        # 看診中每診最多 1 筆，且 queue_status 等於看診中的號碼
        for r in rows("SELECT a.schedule_id, COUNT(*) AS n, MAX(a.queue_no) AS q, qs.current_no "
                      "FROM appointments a LEFT JOIN queue_status qs ON qs.schedule_id = a.schedule_id "
                      "WHERE a.status = 'in_consultation' GROUP BY a.schedule_id, qs.current_no"):
            if r["n"] > 1:
                problems.append(f"門診 {r['schedule_id']} 有 {r['n']} 筆看診中")
            if r["current_no"] != r["q"]:
                problems.append(f"門診 {r['schedule_id']} current_no={r['current_no']}，看診中為 {r['q']} 號")
        # queue_status 等於最近一次叫號
        for r in rows("SELECT qs.schedule_id, qs.current_no, "
                      "(SELECT a.queue_no FROM appointments a WHERE a.schedule_id = qs.schedule_id "
                      " AND a.called_at IS NOT NULL ORDER BY a.called_at DESC LIMIT 1) AS last_no "
                      "FROM queue_status qs"):
            if r["current_no"] != r["last_no"]:
                problems.append(f"門診 {r['schedule_id']} current_no 與最近叫號不符")

        # 時間欄位與狀態一致
        bad = rows("SELECT appt_id FROM appointments WHERE "
                   "(status = 'completed' AND (checked_in_at IS NULL OR called_at IS NULL OR completed_at IS NULL)) "
                   "OR (status = 'in_consultation' AND (checked_in_at IS NULL OR called_at IS NULL OR completed_at IS NOT NULL)) "
                   "OR (status = 'checked_in' AND (checked_in_at IS NULL OR called_at IS NOT NULL)) "
                   "OR (status = 'booked' AND (checked_in_at IS NOT NULL OR cancelled_at IS NOT NULL)) "
                   "OR (status = 'cancelled' AND cancelled_at IS NULL) "
                   "OR (status <> 'cancelled' AND cancelled_at IS NOT NULL) "
                   "OR called_at < checked_in_at OR completed_at < called_at OR created_at > COALESCE(checked_in_at, created_at)")
        problems += [f"掛號 {r['appt_id']} 的時間欄位與狀態不一致" for r in bad]

        # 同一病患同一門診不能有兩筆未取消掛號
        for r in rows("SELECT schedule_id, patient_id FROM appointments WHERE status <> 'cancelled' "
                      "GROUP BY schedule_id, patient_id HAVING COUNT(*) > 1"):
            problems.append(f"病患 {r['patient_id']} 在門診 {r['schedule_id']} 重複掛號")
        # 停診的門診不能有未取消的掛號；名額不能超過
        for r in rows("SELECT a.appt_id FROM appointments a JOIN schedules s ON s.schedule_id = a.schedule_id "
                      "WHERE s.is_active = 0 AND a.status <> 'cancelled'"):
            problems.append(f"停診門診的掛號 {r['appt_id']} 未取消")
        for r in rows("SELECT s.schedule_id FROM schedules s JOIN appointments a ON a.schedule_id = s.schedule_id "
                      "AND a.status <> 'cancelled' GROUP BY s.schedule_id, s.quota HAVING COUNT(*) > s.quota"):
            problems.append(f"門診 {r['schedule_id']} 超過名額")

        # 看診完成者都有看診紀錄與繳費；其他狀態沒有繳費
        for r in rows("SELECT a.appt_id FROM appointments a LEFT JOIN payments p ON p.appt_id = a.appt_id "
                      "LEFT JOIN medical_records m ON m.appt_id = a.appt_id "
                      "WHERE a.status = 'completed' AND (p.payment_id IS NULL OR m.record_id IS NULL)"):
            problems.append(f"看診完成的掛號 {r['appt_id']} 缺看診紀錄或繳費")
        for r in rows("SELECT p.payment_id FROM payments p JOIN appointments a ON a.appt_id = p.appt_id "
                      "WHERE a.status <> 'completed'"):
            problems.append(f"繳費 {r['payment_id']} 對應的掛號不是看診完成")

        # 金額 = 掛號費 + Σ unit_price × days；unit_price = 藥品單價
        for r in rows("SELECT p.payment_id, p.amount, COALESCE((SELECT SUM(pr.unit_price * pr.days) "
                      " FROM medical_records m JOIN prescriptions pr ON pr.record_id = m.record_id "
                      " WHERE m.appt_id = p.appt_id), 0) AS drug FROM payments p"):
            if Decimal(r["amount"]) != fee + Decimal(r["drug"]):
                problems.append(f"繳費 {r['payment_id']} 金額 {r['amount']} ≠ {fee} + {r['drug']}")
        for r in rows("SELECT pr.record_id, pr.medicine_id FROM prescriptions pr "
                      "JOIN medicines m ON m.medicine_id = pr.medicine_id WHERE pr.unit_price <> m.price"):
            problems.append(f"處方 {r['record_id']}/{r['medicine_id']} 單價與藥品主檔不符")
        pays = {r["status"] for r in rows("SELECT DISTINCT status FROM payments")}
        problems += [f"沒有 {st} 的繳費" for st in ("unpaid", "paid") if st not in pays]

        # 通知有已讀與未讀；過去有歷史資料
        reads = {int(r["is_read"]) for r in rows("SELECT DISTINCT is_read FROM notifications")}
        if reads != {0, 1}:
            problems.append("通知沒有同時包含已讀與未讀")
        days = rows("SELECT COUNT(DISTINCT s.schedule_date) AS n FROM appointments a "
                    "JOIN schedules s ON s.schedule_id = a.schedule_id WHERE s.schedule_date < CURDATE()")[0]["n"]
        if days < 14:
            problems.append(f"過去只有 {days} 天有掛號")
    finally:
        conn.close()
    return problems


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cfg = load_config()
    db_name = args[0] if args else None
    if "--check-only" not in sys.argv:
        print(f"資料庫 {load(cfg, db_name)} 已重建並載入展示資料")
    if "--check" in sys.argv or "--check-only" in sys.argv:
        found = check(cfg, db_name)
        for p in found:
            print("問題：", p)
        print("檢查通過" if not found else f"共 {len(found)} 個問題")
        sys.exit(1 if found else 0)
