"""索引效能量測：在獨立資料庫灌入大量資料，對高頻查詢比較「建立索引前後」的 EXPLAIN 與執行時間。

    .venv/Scripts/python scripts/explain_bench.py                 使用 clinic_perf 資料庫（會整個重建）
    .venv/Scripts/python scripts/explain_bench.py clinic_perf2    指定資料庫名稱

流程：
  1. 重建資料庫並載入 schema / seed / demo，再灌入大量病患、排班、掛號、繳費與通知。
  2. 每個案例先刪掉該查詢使用的索引（以及依賴它的外鍵），執行 EXPLAIN 並量測執行時間。
  3. 用 db/schema.sql 中相同定義的 CREATE INDEX 建回索引，再量一次。
結果輸出到終端機，並寫入 docs/perf/explain_results.md。
"""
import random
import statistics
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from db import connect, load_config  # noqa: E402
from scripts.load_demo import load  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "perf" / "explain_results.md"

PATIENTS = 30_000
DAYS = 1_000             # 往前推的天數；每位醫師每天三診
APPTS_PER_SCHEDULE = 20
NOTIFICATIONS = 120_000
BATCH = 5_000
RUNS = 30                # 每個查詢量測次數，取中位數

PW = "$2b$10$2th01YW1HxHWODBteg5mFep3dSz6uyNrOOkFns0jr/yN9TJ.jzDUy"  # Passw0rd!


def insert_many(cur, sql, rows):
    for i in range(0, len(rows), BATCH):
        cur.executemany(sql, rows[i:i + BATCH])


def bulk_load(conn):
    rnd = random.Random(20261221)
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(user_id), 0) AS u FROM users")
        base_user = cur.fetchone()["u"]
        cur.execute("SELECT COALESCE(MAX(patient_id), 0) AS p FROM patient_profiles")
        base_patient = cur.fetchone()["p"]
        cur.execute("SELECT doctor_id FROM doctors ORDER BY doctor_id")
        doctors = [r["doctor_id"] for r in cur.fetchall()]
        cur.execute("SELECT MIN(schedule_date) AS d FROM schedules")
        first_day = cur.fetchone()["d"] or date.today()

        users, profiles = [], []
        for i in range(1, PATIENTS + 1):
            users.append((base_user + i, f"壓測病患{i:05d}", f"bench{i:05d}@bench.test", PW,
                          "patient", f"09{i:08d}"))
            profiles.append((base_patient + i, base_user + i, f"Z{i:09d}",
                             date(1950, 1, 1) + timedelta(days=rnd.randrange(25_000)),
                             rnd.choice(("male", "female"))))
        insert_many(cur, "INSERT INTO users (user_id, name, email, password_hash, role, phone) "
                         "VALUES (%s, %s, %s, %s, %s, %s)", users)
        insert_many(cur, "INSERT INTO patient_profiles (patient_id, user_id, id_number, birthday, gender) "
                         "VALUES (%s, %s, %s, %s, %s)", profiles)
        patient_ids = [p[0] for p in profiles]
        patient_users = [u[0] for u in users]

        schedules = []
        for d in range(1, DAYS + 1):
            day = first_day - timedelta(days=d)
            for doc in doctors:
                for period in ("morning", "afternoon", "evening"):
                    schedules.append((doc, day, period))
        insert_many(cur, "INSERT INTO schedules (doctor_id, schedule_date, session_period, quota) "
                         "VALUES (%s, %s, %s, 30)", schedules)
        cur.execute("SELECT schedule_id, schedule_date FROM schedules WHERE schedule_date < %s", (first_day,))
        sched_rows = cur.fetchall()

        appts = []
        for s in sched_rows:
            start = datetime.combine(s["schedule_date"], datetime.min.time()) + timedelta(hours=9)
            for q in range(1, APPTS_PER_SCHEDULE + 1):
                created = start - timedelta(days=rnd.randrange(1, 7), minutes=rnd.randrange(600))
                roll = rnd.random()
                if roll < 0.08:
                    appts.append((rnd.choice(patient_ids), s["schedule_id"], q, "cancelled", created,
                                  None, None, None, created + timedelta(hours=2)))
                elif roll < 0.13:
                    appts.append((rnd.choice(patient_ids), s["schedule_id"], q, "no_show", created,
                                  None, None, None, None))
                else:
                    t = start + timedelta(minutes=5 * q)
                    appts.append((rnd.choice(patient_ids), s["schedule_id"], q, "completed", created,
                                  t, t + timedelta(minutes=10), t + timedelta(minutes=15), None))
        insert_many(cur, "INSERT INTO appointments (patient_id, schedule_id, queue_no, status, created_at, "
                         "checked_in_at, called_at, completed_at, cancelled_at) "
                         "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", appts)

        cur.execute("SELECT a.appt_id, a.completed_at FROM appointments a "
                    "LEFT JOIN payments p ON p.appt_id = a.appt_id "
                    "WHERE a.status = 'completed' AND p.payment_id IS NULL")
        payments = []
        for r in cur.fetchall():
            if rnd.random() < 0.01:
                payments.append((r["appt_id"], 150 + rnd.randrange(0, 400, 10), None, "unpaid", None))
            else:
                payments.append((r["appt_id"], 150 + rnd.randrange(0, 400, 10),
                                 rnd.choice(("cash", "card")), "paid", r["completed_at"]))
        insert_many(cur, "INSERT INTO payments (appt_id, amount, method, status, paid_at) "
                         "VALUES (%s, %s, %s, %s, %s)", payments)

        notifs = []
        now = datetime.now()
        for _ in range(NOTIFICATIONS):
            notifs.append((rnd.choice(patient_users), "門診異動通知：您預約的門診時間已調整，請留意。",
                           int(rnd.random() < 0.7), now - timedelta(minutes=rnd.randrange(1_440_000))))
        insert_many(cur, "INSERT INTO notifications (user_id, message, is_read, created_at) "
                         "VALUES (%s, %s, %s, %s)", notifs)

        for t in ("users", "patient_profiles", "schedules", "appointments", "payments", "notifications"):
            cur.execute(f"ANALYZE TABLE {t}")
            cur.fetchall()
    conn.commit()


def pick_values(conn):
    """挑選實際存在、具代表性的查詢參數。"""
    with conn.cursor() as cur:
        cur.execute("SELECT patient_id FROM appointments GROUP BY patient_id ORDER BY COUNT(*) DESC LIMIT 1")
        patient = cur.fetchone()["patient_id"]
        cur.execute("SELECT user_id FROM notifications GROUP BY user_id ORDER BY COUNT(*) DESC LIMIT 1")
        notif_user = cur.fetchone()["user_id"]
        cur.execute("SELECT MIN(schedule_date) AS d FROM schedules WHERE schedule_date >= CURDATE() - INTERVAL 30 DAY")
        day = cur.fetchone()["d"]
    return {"patient": patient, "notif_user": notif_user, "day": day.isoformat()}


def cases(v):
    return [
        {
            "title": "登入：以 Email 查使用者",
            "api": "POST /api/auth/login（routes/auth.py）",
            "table": "users",
            "drop": ["ALTER TABLE users DROP INDEX uq_users_email"],
            "create": ["CREATE UNIQUE INDEX uq_users_email ON users (email)"],
            "sql": "SELECT user_id, name, role, password_hash, is_active FROM users "
                   "WHERE email = 'bench15000@bench.test'",
        },
        {
            "title": "櫃檯：以電話搜尋病患",
            "api": "GET /api/staff/patients?phone=（routes/counter.py）",
            "table": "users",
            "drop": ["ALTER TABLE users DROP INDEX idx_users_phone"],
            "create": ["CREATE INDEX idx_users_phone ON users (phone)"],
            "sql": "SELECT p.patient_id, p.user_id, u.name, u.phone, p.id_number, p.birthday "
                   "FROM patient_profiles p JOIN users u ON u.user_id = p.user_id "
                   "WHERE u.phone = '0900015000' ORDER BY p.patient_id LIMIT 20",
        },
        {
            "title": "病患：我的掛號紀錄",
            "api": "GET /api/appointments（routes/patient.py）",
            "table": "appointments",
            "drop": ["ALTER TABLE appointments DROP FOREIGN KEY fk_appointments_patient",
                     "ALTER TABLE appointments DROP INDEX idx_appointments_patient"],
            "create": ["CREATE INDEX idx_appointments_patient ON appointments (patient_id)",
                       "ALTER TABLE appointments ADD CONSTRAINT fk_appointments_patient FOREIGN KEY (patient_id) "
                       "REFERENCES patient_profiles (patient_id) ON DELETE RESTRICT ON UPDATE RESTRICT"],
            "sql": "SELECT appt_id, schedule_id, queue_no, status FROM appointments "
                   f"WHERE patient_id = {v['patient']} ORDER BY appt_id DESC",
        },
        {
            "title": "通知：最新通知列表",
            "api": "GET /api/notifications（routes/notifications.py）",
            "table": "notifications",
            "drop": ["ALTER TABLE notifications DROP FOREIGN KEY fk_notifications_user",
                     "ALTER TABLE notifications DROP INDEX idx_notifications_user_read_created"],
            "create": ["CREATE INDEX idx_notifications_user_read_created ON notifications (user_id, is_read, created_at)",
                       "ALTER TABLE notifications ADD CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) "
                       "REFERENCES users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT"],
            "sql": "SELECT notif_id, message, is_read, created_at FROM notifications "
                   f"WHERE user_id = {v['notif_user']} ORDER BY created_at DESC, notif_id DESC LIMIT 20",
        },
        {
            "title": "門診查詢：指定日期的排班",
            "api": "GET /api/schedules?date=（services/schedules.py）",
            "table": "schedules",
            "drop": ["ALTER TABLE schedules DROP INDEX idx_schedules_date_session"],
            "create": ["CREATE INDEX idx_schedules_date_session ON schedules (schedule_date, session_period)"],
            "sql": "SELECT schedule_id, doctor_id, session_period, quota FROM schedules "
                   f"WHERE schedule_date = '{v['day']}' AND is_active = 1",
        },
        {
            "title": "櫃檯收費：未繳費清單",
            "api": "GET /api/staff/payments?status=unpaid（routes/counter.py）",
            "table": "payments",
            "drop": ["ALTER TABLE payments DROP INDEX idx_payments_status"],
            "create": ["CREATE INDEX idx_payments_status ON payments (status)"],
            "sql": "SELECT payment_id, appt_id, amount FROM payments WHERE status = 'unpaid'",
        },
    ]


def table_text(rows, cols):
    """輸出成 mysql 用戶端的表格樣式。"""
    cells = [[("NULL" if r[c] is None else str(r[c])) for c in cols] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(cols)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    out = [line, "| " + " | ".join(c.ljust(w) for c, w in zip(cols, widths)) + " |", line]
    out += ["| " + " | ".join(x.ljust(w) for x, w in zip(row, widths)) + " |" for row in cells]
    out.append(line)
    return "\n".join(out)


EXPLAIN_COLS = ["id", "select_type", "table", "type", "possible_keys", "key", "key_len", "ref", "rows", "Extra"]


def handler_reads(cur):
    cur.execute("SHOW SESSION STATUS LIKE 'Handler_read%%'")
    return sum(int(r["Value"]) for r in cur.fetchall())


def measure(conn, sql):
    with conn.cursor() as cur:
        cur.execute("EXPLAIN " + sql)
        plan = cur.fetchall()
        start = handler_reads(cur)
        cur.execute(sql)
        cur.fetchall()
        reads = handler_reads(cur) - start
        times = []
        for _ in range(RUNS):
            t = time.perf_counter()
            cur.execute(sql)
            cur.fetchall()
            times.append((time.perf_counter() - t) * 1000)
    return {"plan": plan, "reads": reads, "ms": statistics.median(times)}


def run(conn, case):
    with conn.cursor() as cur:
        for s in case["drop"]:
            cur.execute(s)
    before = measure(conn, case["sql"])
    with conn.cursor() as cur:
        for s in case["create"]:
            cur.execute(s)
    after = measure(conn, case["sql"])
    return before, after


def main():
    cfg = load_config()
    name = load(cfg, sys.argv[1] if len(sys.argv) > 1 else "clinic_perf")
    conn = connect(cfg, database=False)
    conn.select_db(name)
    try:
        t = time.perf_counter()
        bulk_load(conn)
        print(f"資料庫 {name} 已灌入壓測資料（{time.perf_counter() - t:.0f} 秒）")
        with conn.cursor() as cur:
            counts = {}
            for tb in ("users", "patient_profiles", "schedules", "appointments", "payments", "notifications"):
                cur.execute(f"SELECT COUNT(*) AS n FROM {tb}")
                counts[tb] = cur.fetchone()["n"]
            cur.execute("SELECT VERSION() AS v")
            version = cur.fetchone()["v"]
        values = pick_values(conn)

        md = ["# 索引與 EXPLAIN 效能量測結果", "",
              f"- 量測時間：{datetime.now():%Y-%m-%d %H:%M}",
              f"- 資料庫：MariaDB {version}，資料庫 `{name}`（由 `backend/scripts/explain_bench.py` 產生）",
              f"- 執行時間：每個查詢連續執行 {RUNS} 次取中位數（毫秒）",
              "- 實際讀取列數：執行一次查詢前後 `SHOW SESSION STATUS LIKE 'Handler_read%'` 的差值，"
              "即儲存引擎實際讀取的列數",
              "- type / rows：EXPLAIN 第一列（驅動表）的值；rows 是最佳化器的估計值", "",
              "## 資料量", "", "| 資料表 | 筆數 |", "|---|---:|"]
        md += [f"| {tb} | {n:,} |" for tb, n in counts.items()]
        summary = ["", "## 總表", "",
                   "| # | 查詢 | 索引 | type 前 → 後 | rows 前 → 後 | 實際讀取列數 前 → 後 | 時間 (ms) 前 → 後 |",
                   "|---|---|---|---|---|---|---|"]
        detail = []
        for i, case in enumerate(cases(values), 1):
            before, after = run(conn, case)
            b, a = before["plan"][0], after["plan"][0]   # 驅動表（第一個被讀取的資料表）
            index = case["create"][0].split(" ON ")[0].split()[-1]
            summary.append(
                f"| {i} | {case['title']} | `{index}` | {b['type']} → {a['type']} | "
                f"{int(b['rows']):,} → {int(a['rows']):,} | {before['reads']:,} → {after['reads']:,} | "
                f"{before['ms']:.2f} → {after['ms']:.2f} |")
            detail += [f"### {i}. {case['title']}", "", f"對應 API：{case['api']}", "",
                       "```sql", case["sql"] + ";", "```", "",
                       "建立索引前（已執行）：", "", "```sql", *[s + ";" for s in case["drop"]], "```", "",
                       "```text", "EXPLAIN " + case["sql"] + ";", table_text(before["plan"], EXPLAIN_COLS), "```", "",
                       "建立索引：", "", "```sql", *[s + ";" for s in case["create"]], "```", "",
                       "```text", "EXPLAIN " + case["sql"] + ";", table_text(after["plan"], EXPLAIN_COLS), "```", "",
                       f"執行時間中位數：{before['ms']:.2f} ms → {after['ms']:.2f} ms；"
                       f"實際讀取列數（Handler_read_*）：{before['reads']:,} → {after['reads']:,}", ""]
            print(f"\n== {i}. {case['title']}  ({before['ms']:.2f} ms -> {after['ms']:.2f} ms)")
            print("before\n" + table_text(before["plan"], EXPLAIN_COLS))
            print("after\n" + table_text(after["plan"], EXPLAIN_COLS))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(md + summary + ["", "## 各查詢明細", ""] + detail), encoding="utf-8")
        print(f"\n結果已寫入 {OUT}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
