# 索引與 EXPLAIN 效能量測結果

- 量測時間：2026-12-21 19:03
- 資料庫：MariaDB 10.11.10-MariaDB，資料庫 `clinic_perf`（由 `backend/scripts/explain_bench.py` 產生）
- 執行時間：每個查詢連續執行 30 次取中位數（毫秒）
- 實際讀取列數：執行一次查詢前後 `SHOW SESSION STATUS LIKE 'Handler_read%'` 的差值，即儲存引擎實際讀取的列數
- type / rows：EXPLAIN 第一列（驅動表）的值；rows 是最佳化器的估計值

## 資料量

| 資料表 | 筆數 |
|---|---:|
| users | 30,018 |
| patient_profiles | 30,013 |
| schedules | 9,177 |
| appointments | 180,654 |
| payments | 156,965 |
| notifications | 120,011 |

## 總表

| # | 查詢 | 索引 | type 前 → 後 | rows 前 → 後 | 實際讀取列數 前 → 後 | 時間 (ms) 前 → 後 |
|---|---|---|---|---|---|---|
| 1 | 登入：以 Email 查使用者 | `uq_users_email` | ALL → const | 29,800 → 1 | 30,019 → 1 | 5.29 → 0.21 |
| 2 | 櫃檯：以電話搜尋病患 | `idx_users_phone` | index → ref | 20 → 1 | 60,027 → 6 | 27.90 → 0.22 |
| 3 | 病患：我的掛號紀錄 | `idx_appointments_patient` | index → ref | 179,938 → 53 | 180,655 → 54 | 52.91 → 0.45 |
| 4 | 通知：最新通知列表 | `idx_notifications_user_read_created` | ALL → ref | 119,364 → 14 | 120,026 → 29 | 13.12 → 0.27 |
| 5 | 門診查詢：指定日期的排班 | `idx_schedules_date_session` | ALL → ref | 9,328 → 9 | 9,178 → 10 | 1.46 → 0.20 |
| 6 | 櫃檯收費：未繳費清單 | `idx_payments_status` | ALL → ref | 156,899 → 1,566 | 156,966 → 1,567 | 31.69 → 9.08 |

## 各查詢明細

### 1. 登入：以 Email 查使用者

對應 API：POST /api/auth/login（routes/auth.py）

```sql
SELECT user_id, name, role, password_hash, is_active FROM users WHERE email = 'bench15000@bench.test';
```

建立索引前（已執行）：

```sql
ALTER TABLE users DROP INDEX uq_users_email;
```

```text
EXPLAIN SELECT user_id, name, role, password_hash, is_active FROM users WHERE email = 'bench15000@bench.test';
+----+-------------+-------+------+---------------+------+---------+------+-------+-------------+
| id | select_type | table | type | possible_keys | key  | key_len | ref  | rows  | Extra       |
+----+-------------+-------+------+---------------+------+---------+------+-------+-------------+
| 1  | SIMPLE      | users | ALL  | NULL          | NULL | NULL    | NULL | 29800 | Using where |
+----+-------------+-------+------+---------------+------+---------+------+-------+-------------+
```

建立索引：

```sql
CREATE UNIQUE INDEX uq_users_email ON users (email);
```

```text
EXPLAIN SELECT user_id, name, role, password_hash, is_active FROM users WHERE email = 'bench15000@bench.test';
+----+-------------+-------+-------+----------------+----------------+---------+-------+------+-------+
| id | select_type | table | type  | possible_keys  | key            | key_len | ref   | rows | Extra |
+----+-------------+-------+-------+----------------+----------------+---------+-------+------+-------+
| 1  | SIMPLE      | users | const | uq_users_email | uq_users_email | 767     | const | 1    |       |
+----+-------------+-------+-------+----------------+----------------+---------+-------+------+-------+
```

執行時間中位數：5.29 ms → 0.21 ms；實際讀取列數（Handler_read_*）：30,019 → 1

### 2. 櫃檯：以電話搜尋病患

對應 API：GET /api/staff/patients?phone=（routes/counter.py）

```sql
SELECT p.patient_id, p.user_id, u.name, u.phone, p.id_number, p.birthday FROM patient_profiles p JOIN users u ON u.user_id = p.user_id WHERE u.phone = '0900015000' ORDER BY p.patient_id LIMIT 20;
```

建立索引前（已執行）：

```sql
ALTER TABLE users DROP INDEX idx_users_phone;
```

```text
EXPLAIN SELECT p.patient_id, p.user_id, u.name, u.phone, p.id_number, p.birthday FROM patient_profiles p JOIN users u ON u.user_id = p.user_id WHERE u.phone = '0900015000' ORDER BY p.patient_id LIMIT 20;
+----+-------------+-------+--------+--------------------------+---------+---------+-----------------------+------+-------------+
| id | select_type | table | type   | possible_keys            | key     | key_len | ref                   | rows | Extra       |
+----+-------------+-------+--------+--------------------------+---------+---------+-----------------------+------+-------------+
| 1  | SIMPLE      | p     | index  | uq_patient_profiles_user | PRIMARY | 4       | NULL                  | 20   |             |
| 1  | SIMPLE      | u     | eq_ref | PRIMARY                  | PRIMARY | 4       | clinic_perf.p.user_id | 1    | Using where |
+----+-------------+-------+--------+--------------------------+---------+---------+-----------------------+------+-------------+
```

建立索引：

```sql
CREATE INDEX idx_users_phone ON users (phone);
```

```text
EXPLAIN SELECT p.patient_id, p.user_id, u.name, u.phone, p.id_number, p.birthday FROM patient_profiles p JOIN users u ON u.user_id = p.user_id WHERE u.phone = '0900015000' ORDER BY p.patient_id LIMIT 20;
+----+-------------+-------+--------+--------------------------+--------------------------+---------+-----------------------+------+--------------------------------------------------------+
| id | select_type | table | type   | possible_keys            | key                      | key_len | ref                   | rows | Extra                                                  |
+----+-------------+-------+--------+--------------------------+--------------------------+---------+-----------------------+------+--------------------------------------------------------+
| 1  | SIMPLE      | u     | ref    | PRIMARY,idx_users_phone  | idx_users_phone          | 83      | const                 | 1    | Using index condition; Using temporary; Using filesort |
| 1  | SIMPLE      | p     | eq_ref | uq_patient_profiles_user | uq_patient_profiles_user | 4       | clinic_perf.u.user_id | 1    |                                                        |
+----+-------------+-------+--------+--------------------------+--------------------------+---------+-----------------------+------+--------------------------------------------------------+
```

執行時間中位數：27.90 ms → 0.22 ms；實際讀取列數（Handler_read_*）：60,027 → 6

### 3. 病患：我的掛號紀錄

對應 API：GET /api/appointments（routes/patient.py）

```sql
SELECT appt_id, schedule_id, queue_no, status FROM appointments WHERE patient_id = 6 ORDER BY appt_id DESC;
```

建立索引前（已執行）：

```sql
ALTER TABLE appointments DROP FOREIGN KEY fk_appointments_patient;
ALTER TABLE appointments DROP INDEX idx_appointments_patient;
```

```text
EXPLAIN SELECT appt_id, schedule_id, queue_no, status FROM appointments WHERE patient_id = 6 ORDER BY appt_id DESC;
+----+-------------+--------------+-------+---------------+---------+---------+------+--------+-------------+
| id | select_type | table        | type  | possible_keys | key     | key_len | ref  | rows   | Extra       |
+----+-------------+--------------+-------+---------------+---------+---------+------+--------+-------------+
| 1  | SIMPLE      | appointments | index | NULL          | PRIMARY | 4       | NULL | 179938 | Using where |
+----+-------------+--------------+-------+---------------+---------+---------+------+--------+-------------+
```

建立索引：

```sql
CREATE INDEX idx_appointments_patient ON appointments (patient_id);
ALTER TABLE appointments ADD CONSTRAINT fk_appointments_patient FOREIGN KEY (patient_id) REFERENCES patient_profiles (patient_id) ON DELETE RESTRICT ON UPDATE RESTRICT;
```

```text
EXPLAIN SELECT appt_id, schedule_id, queue_no, status FROM appointments WHERE patient_id = 6 ORDER BY appt_id DESC;
+----+-------------+--------------+------+--------------------------+--------------------------+---------+-------+------+-------------+
| id | select_type | table        | type | possible_keys            | key                      | key_len | ref   | rows | Extra       |
+----+-------------+--------------+------+--------------------------+--------------------------+---------+-------+------+-------------+
| 1  | SIMPLE      | appointments | ref  | idx_appointments_patient | idx_appointments_patient | 4       | const | 53   | Using where |
+----+-------------+--------------+------+--------------------------+--------------------------+---------+-------+------+-------------+
```

執行時間中位數：52.91 ms → 0.45 ms；實際讀取列數（Handler_read_*）：180,655 → 54

### 4. 通知：最新通知列表

對應 API：GET /api/notifications（routes/notifications.py）

```sql
SELECT notif_id, message, is_read, created_at FROM notifications WHERE user_id = 3991 ORDER BY created_at DESC, notif_id DESC LIMIT 20;
```

建立索引前（已執行）：

```sql
ALTER TABLE notifications DROP FOREIGN KEY fk_notifications_user;
ALTER TABLE notifications DROP INDEX idx_notifications_user_read_created;
```

```text
EXPLAIN SELECT notif_id, message, is_read, created_at FROM notifications WHERE user_id = 3991 ORDER BY created_at DESC, notif_id DESC LIMIT 20;
+----+-------------+---------------+------+---------------+------+---------+------+--------+-----------------------------+
| id | select_type | table         | type | possible_keys | key  | key_len | ref  | rows   | Extra                       |
+----+-------------+---------------+------+---------------+------+---------+------+--------+-----------------------------+
| 1  | SIMPLE      | notifications | ALL  | NULL          | NULL | NULL    | NULL | 119364 | Using where; Using filesort |
+----+-------------+---------------+------+---------------+------+---------+------+--------+-----------------------------+
```

建立索引：

```sql
CREATE INDEX idx_notifications_user_read_created ON notifications (user_id, is_read, created_at);
ALTER TABLE notifications ADD CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE RESTRICT ON UPDATE RESTRICT;
```

```text
EXPLAIN SELECT notif_id, message, is_read, created_at FROM notifications WHERE user_id = 3991 ORDER BY created_at DESC, notif_id DESC LIMIT 20;
+----+-------------+---------------+------+-------------------------------------+-------------------------------------+---------+-------+------+-----------------------------+
| id | select_type | table         | type | possible_keys                       | key                                 | key_len | ref   | rows | Extra                       |
+----+-------------+---------------+------+-------------------------------------+-------------------------------------+---------+-------+------+-----------------------------+
| 1  | SIMPLE      | notifications | ref  | idx_notifications_user_read_created | idx_notifications_user_read_created | 4       | const | 14   | Using where; Using filesort |
+----+-------------+---------------+------+-------------------------------------+-------------------------------------+---------+-------+------+-----------------------------+
```

執行時間中位數：13.12 ms → 0.27 ms；實際讀取列數（Handler_read_*）：120,026 → 29

### 5. 門診查詢：指定日期的排班

對應 API：GET /api/schedules?date=（services/schedules.py）

```sql
SELECT schedule_id, doctor_id, session_period, quota FROM schedules WHERE schedule_date = '2026-11-21' AND is_active = 1;
```

建立索引前（已執行）：

```sql
ALTER TABLE schedules DROP INDEX idx_schedules_date_session;
```

```text
EXPLAIN SELECT schedule_id, doctor_id, session_period, quota FROM schedules WHERE schedule_date = '2026-11-21' AND is_active = 1;
+----+-------------+-----------+------+---------------+------+---------+------+------+-------------+
| id | select_type | table     | type | possible_keys | key  | key_len | ref  | rows | Extra       |
+----+-------------+-----------+------+---------------+------+---------+------+------+-------------+
| 1  | SIMPLE      | schedules | ALL  | NULL          | NULL | NULL    | NULL | 9328 | Using where |
+----+-------------+-----------+------+---------------+------+---------+------+------+-------------+
```

建立索引：

```sql
CREATE INDEX idx_schedules_date_session ON schedules (schedule_date, session_period);
```

```text
EXPLAIN SELECT schedule_id, doctor_id, session_period, quota FROM schedules WHERE schedule_date = '2026-11-21' AND is_active = 1;
+----+-------------+-----------+------+----------------------------+----------------------------+---------+-------+------+-------------+
| id | select_type | table     | type | possible_keys              | key                        | key_len | ref   | rows | Extra       |
+----+-------------+-----------+------+----------------------------+----------------------------+---------+-------+------+-------------+
| 1  | SIMPLE      | schedules | ref  | idx_schedules_date_session | idx_schedules_date_session | 3       | const | 9    | Using where |
+----+-------------+-----------+------+----------------------------+----------------------------+---------+-------+------+-------------+
```

執行時間中位數：1.46 ms → 0.20 ms；實際讀取列數（Handler_read_*）：9,178 → 10

### 6. 櫃檯收費：未繳費清單

對應 API：GET /api/staff/payments?status=unpaid（routes/counter.py）

```sql
SELECT payment_id, appt_id, amount FROM payments WHERE status = 'unpaid';
```

建立索引前（已執行）：

```sql
ALTER TABLE payments DROP INDEX idx_payments_status;
```

```text
EXPLAIN SELECT payment_id, appt_id, amount FROM payments WHERE status = 'unpaid';
+----+-------------+----------+------+---------------+------+---------+------+--------+-------------+
| id | select_type | table    | type | possible_keys | key  | key_len | ref  | rows   | Extra       |
+----+-------------+----------+------+---------------+------+---------+------+--------+-------------+
| 1  | SIMPLE      | payments | ALL  | NULL          | NULL | NULL    | NULL | 156899 | Using where |
+----+-------------+----------+------+---------------+------+---------+------+--------+-------------+
```

建立索引：

```sql
CREATE INDEX idx_payments_status ON payments (status);
```

```text
EXPLAIN SELECT payment_id, appt_id, amount FROM payments WHERE status = 'unpaid';
+----+-------------+----------+------+---------------------+---------------------+---------+-------+------+-----------------------+
| id | select_type | table    | type | possible_keys       | key                 | key_len | ref   | rows | Extra                 |
+----+-------------+----------+------+---------------------+---------------------+---------+-------+------+-----------------------+
| 1  | SIMPLE      | payments | ref  | idx_payments_status | idx_payments_status | 82      | const | 1566 | Using index condition |
+----+-------------+----------+------+---------------------+---------------------+---------+-------+------+-----------------------+
```

執行時間中位數：31.69 ms → 9.08 ms；實際讀取列數（Handler_read_*）：156,966 → 1,567
