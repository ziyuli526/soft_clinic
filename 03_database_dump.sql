-- =============================================================================
-- 03_database_dump.sql — 診所線上掛號與候診系統（第 6 組）資料庫還原腳本
-- -----------------------------------------------------------------------------
-- 由 backend/scripts/export_dump.py 從 db/schema.sql、db/seed.sql、db/demo.sql 產生，請勿手動修改。
--
-- 內容：完整結構（12 張資料表、主鍵、外鍵、唯一鍵與索引、CHECK 約束，utf8mb4 / utf8mb4_unicode_ci）
--       ＋ 展示資料（INSERT INTO）。
-- 環境：MariaDB 10.6 以上（以 MariaDB 10.11 實測）
--
-- 匯入方式（擇一）：
--   命令列   mysql -u root -p < 03_database_dump.sql
--   phpMyAdmin / HeidiSQL：直接匯入／執行本檔（會自動建立並切換到 clinic 資料庫）
--
-- 本檔可重複執行：會先刪除 clinic 資料庫內這 12 張表再重建，不影響其他資料庫。
-- 日期一律以「匯入當天」推算（過去 14 天歷史 ＋ 今天起 7 天排班），任何一天匯入都能直接演示。
--
-- 測試帳號（密碼皆為 Passw0rd!，以 bcrypt 雜湊儲存）
--   管理員  admin@example.com
--   櫃檯  counter01@example.com
--   醫師  doctor01@example.com ～ doctor04@example.com
--   病患  patient01@example.com ～ patient10@example.com
-- =============================================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';

CREATE DATABASE IF NOT EXISTS `clinic` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `clinic`;

-- 刪除舊表 ---------------------------------------------------------------------
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `prescriptions`;
DROP TABLE IF EXISTS `medicines`;
DROP TABLE IF EXISTS `medical_records`;
DROP TABLE IF EXISTS `payments`;
DROP TABLE IF EXISTS `appointments`;
DROP TABLE IF EXISTS `patient_profiles`;
DROP TABLE IF EXISTS `queue_status`;
DROP TABLE IF EXISTS `schedules`;
DROP TABLE IF EXISTS `doctors`;
DROP TABLE IF EXISTS `departments`;
DROP TABLE IF EXISTS `users`;

-- 建立資料表（db/schema.sql）--------------------------------------------------
CREATE TABLE users (
  user_id        INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  name           VARCHAR(100)      NOT NULL,
  email          VARCHAR(191)      NULL DEFAULT NULL,
  password_hash  VARCHAR(255)      NULL DEFAULT NULL,
  role           VARCHAR(20)       NOT NULL DEFAULT 'patient',
  phone          VARCHAR(20)       NULL DEFAULT NULL,
  is_active      TINYINT UNSIGNED  NOT NULL DEFAULT 1,
  created_at     DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_phone (phone),
  CONSTRAINT chk_users_role CHECK (role IN ('patient','counter','doctor','admin'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE departments (
  dept_id      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  name         VARCHAR(100)  NOT NULL,
  description  TEXT          NULL DEFAULT NULL,
  PRIMARY KEY (dept_id),
  UNIQUE KEY uq_departments_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE doctors (
  doctor_id  INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  user_id    INT UNSIGNED  NOT NULL,
  dept_id    INT UNSIGNED  NOT NULL,
  title      VARCHAR(100)  NULL DEFAULT NULL,
  PRIMARY KEY (doctor_id),
  UNIQUE KEY uq_doctors_user (user_id),
  KEY idx_doctors_dept (dept_id),
  CONSTRAINT fk_doctors_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_doctors_dept FOREIGN KEY (dept_id) REFERENCES departments (dept_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE schedules (
  schedule_id     INT UNSIGNED       NOT NULL AUTO_INCREMENT,
  doctor_id       INT UNSIGNED       NOT NULL,
  schedule_date   DATE               NOT NULL,
  session_period  VARCHAR(20)        NOT NULL,
  quota           SMALLINT UNSIGNED  NOT NULL,
  is_active       TINYINT UNSIGNED   NOT NULL DEFAULT 1,
  PRIMARY KEY (schedule_id),
  UNIQUE KEY uq_schedules_doctor_date_session (doctor_id, schedule_date, session_period),
  KEY idx_schedules_date_session (schedule_date, session_period),
  CONSTRAINT fk_schedules_doctor FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT chk_schedules_session CHECK (session_period IN ('morning','afternoon','evening')),
  CONSTRAINT chk_schedules_quota CHECK (quota > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE queue_status (
  schedule_id  INT UNSIGNED  NOT NULL,
  current_no   INT UNSIGNED  NULL DEFAULT NULL,
  updated_at   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (schedule_id),
  CONSTRAINT fk_queue_status_schedule FOREIGN KEY (schedule_id) REFERENCES schedules (schedule_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE patient_profiles (
  patient_id         INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  user_id            INT UNSIGNED  NOT NULL,
  id_number          VARCHAR(20)   NULL DEFAULT NULL,
  birthday           DATE          NULL DEFAULT NULL,
  gender             VARCHAR(20)   NULL DEFAULT NULL,
  emergency_contact  VARCHAR(100)  NULL DEFAULT NULL,
  emergency_phone    VARCHAR(20)   NULL DEFAULT NULL,
  PRIMARY KEY (patient_id),
  UNIQUE KEY uq_patient_profiles_user (user_id),
  UNIQUE KEY uq_patient_profiles_id_number (id_number),
  CONSTRAINT fk_patient_profiles_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT chk_patient_profiles_gender
    CHECK (gender IS NULL OR gender IN ('male','female','other','unspecified'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE appointments (
  appt_id        INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  patient_id     INT UNSIGNED  NOT NULL,
  schedule_id    INT UNSIGNED  NOT NULL,
  queue_no       INT UNSIGNED  NOT NULL,
  status         VARCHAR(20)   NOT NULL DEFAULT 'booked',
  source         VARCHAR(20)   NOT NULL DEFAULT 'online',
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  checked_in_at  DATETIME      NULL DEFAULT NULL,
  called_at      DATETIME      NULL DEFAULT NULL,
  completed_at   DATETIME      NULL DEFAULT NULL,
  cancelled_at   DATETIME      NULL DEFAULT NULL,
  PRIMARY KEY (appt_id),
  UNIQUE KEY uq_appointments_schedule_queue (schedule_id, queue_no),
  KEY idx_appointments_schedule_status (schedule_id, status, queue_no),
  KEY idx_appointments_patient (patient_id),
  CONSTRAINT fk_appointments_patient FOREIGN KEY (patient_id) REFERENCES patient_profiles (patient_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_appointments_schedule FOREIGN KEY (schedule_id) REFERENCES schedules (schedule_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT chk_appointments_status
    CHECK (status IN ('booked','checked_in','in_consultation','completed','cancelled','no_show')),
  CONSTRAINT chk_appointments_source CHECK (source IN ('online','counter'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE payments (
  payment_id  INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  appt_id     INT UNSIGNED   NOT NULL,
  amount      DECIMAL(10,2)  NOT NULL,
  method      VARCHAR(20)    NULL DEFAULT NULL,
  status      VARCHAR(20)    NOT NULL DEFAULT 'unpaid',
  paid_at     DATETIME       NULL DEFAULT NULL,
  PRIMARY KEY (payment_id),
  UNIQUE KEY uq_payments_appt (appt_id),
  KEY idx_payments_status (status),
  CONSTRAINT fk_payments_appt FOREIGN KEY (appt_id) REFERENCES appointments (appt_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT chk_payments_status CHECK (status IN ('unpaid','paid')),
  CONSTRAINT chk_payments_paid CHECK (status = 'unpaid' OR (paid_at IS NOT NULL AND method IS NOT NULL)),
  CONSTRAINT chk_payments_amount CHECK (amount >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE medical_records (
  record_id   INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  appt_id     INT UNSIGNED  NOT NULL,
  diagnosis   TEXT          NOT NULL,
  notes       TEXT          NULL DEFAULT NULL,
  created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (record_id),
  UNIQUE KEY uq_medical_records_appt (appt_id),
  CONSTRAINT fk_medical_records_appt FOREIGN KEY (appt_id) REFERENCES appointments (appt_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE medicines (
  medicine_id  INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  name         VARCHAR(150)      NOT NULL,
  unit         VARCHAR(20)       NOT NULL,
  price        DECIMAL(10,2)     NOT NULL DEFAULT 0.00,
  is_active    TINYINT UNSIGNED  NOT NULL DEFAULT 1,
  PRIMARY KEY (medicine_id),
  UNIQUE KEY uq_medicines_name (name),
  CONSTRAINT chk_medicines_price CHECK (price >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE prescriptions (
  record_id    INT UNSIGNED       NOT NULL,
  medicine_id  INT UNSIGNED       NOT NULL,
  dosage       VARCHAR(255)       NOT NULL,
  days         SMALLINT UNSIGNED  NOT NULL,
  unit_price   DECIMAL(10,2)      NOT NULL,
  PRIMARY KEY (record_id, medicine_id),
  KEY idx_prescriptions_medicine (medicine_id),
  CONSTRAINT fk_prescriptions_record FOREIGN KEY (record_id) REFERENCES medical_records (record_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_prescriptions_medicine FOREIGN KEY (medicine_id) REFERENCES medicines (medicine_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT chk_prescriptions_days CHECK (days > 0 AND unit_price >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE notifications (
  notif_id    INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  user_id     INT UNSIGNED      NOT NULL,
  message     TEXT              NOT NULL,
  is_read     TINYINT UNSIGNED  NOT NULL DEFAULT 0,
  created_at  DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (notif_id),
  KEY idx_notifications_user_read_created (user_id, is_read, created_at),
  CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 初始資料（db/seed.sql）-------------------------------------------------------
SET @pw = '$2b$10$2th01YW1HxHWODBteg5mFep3dSz6uyNrOOkFns0jr/yN9TJ.jzDUy';

-- 帳號 ---------------------------------------------------------------
INSERT INTO users (user_id, name, email, password_hash, role, phone) VALUES
  (1,  '系統管理員', 'admin@example.com',     @pw,  'admin',   '0223450001'),
  (2,  '林美華',     'counter01@example.com', @pw,  'counter', '0223450002'),
  (3,  '張志明',     'doctor01@example.com',  @pw,  'doctor',  '0911000001'),
  (4,  '李淑芬',     'doctor02@example.com',  @pw,  'doctor',  '0911000002'),
  (5,  '王建宏',     'doctor03@example.com',  @pw,  'doctor',  '0911000003'),
  (6,  '陳雅婷',     'doctor04@example.com',  @pw,  'doctor',  '0911000004'),
  (7,  '王小明',     'patient01@example.com', @pw,  'patient', '0912345678'),
  (8,  '陳小華',     'patient02@example.com', @pw,  'patient', '0922111222'),
  (9,  '林大同',     'patient03@example.com', @pw,  'patient', '0933333444'),
  (10, '黃秀蘭',     NULL,                    NULL, 'patient', '0955666777');   -- 現場建檔、尚未綁定帳號

-- 病患資料（patient_id n 對應 user_id n + 6）----------------------------------
INSERT INTO patient_profiles (patient_id, user_id, id_number, birthday, gender, emergency_contact, emergency_phone) VALUES
  (1, 7,  'A123456789', '1995-04-12', 'male',   '王大明', '0912000111'),
  (2, 8,  'B223456781', '1988-09-30', 'female', NULL,     NULL),
  (3, 9,  'C123456782', '1972-01-05', 'male',   '林小美', '0933000222'),
  (4, 10, 'E223456783', '1948-03-15', 'female', NULL,     NULL);

-- 科別與醫師 -----------------------------------------------------------
INSERT INTO departments (dept_id, name, description) VALUES
  (1, '家醫科',   '一般疾病、慢性病追蹤、健康檢查與轉診諮詢'),
  (2, '內科',     '腸胃、心臟、新陳代謝等內科疾病'),
  (3, '小兒科',   '兒童常見疾病、預防接種與生長評估'),
  (4, '耳鼻喉科', '鼻炎、鼻竇炎、中耳炎、咽喉不適');

INSERT INTO doctors (doctor_id, user_id, dept_id, title) VALUES
  (1, 3, 1, '主治醫師'),
  (2, 4, 2, '主治醫師'),
  (3, 5, 3, '主治醫師'),
  (4, 6, 4, '院長');

-- 排班：每位醫師今天起 7 天，早午晚三診，每診 30 名 ------------------------
INSERT INTO schedules (doctor_id, schedule_date, session_period, quota)
SELECT d.doctor_id, CURDATE() + INTERVAL n.n DAY, p.period, 30
FROM doctors d
CROSS JOIN (SELECT 0 AS n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3
            UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6) n
CROSS JOIN (SELECT 'morning' AS period UNION ALL SELECT 'afternoon' UNION ALL SELECT 'evening') p
ORDER BY CURDATE() + INTERVAL n.n DAY, d.doctor_id, FIELD(p.period, 'morning', 'afternoon', 'evening');

-- 藥品（price 為每日劑量單價；最後一項已停用）---------------------------------
INSERT INTO medicines (medicine_id, name, unit, price, is_active) VALUES
  (1, '普拿疼 500mg',          '錠', 6.00,  1),
  (2, '安眠鎮咳糖漿',          'ml', 12.00, 1),
  (3, '胃乳片',                '錠', 4.50,  1),
  (4, '抗組織胺 Cetirizine',   '錠', 8.00,  1),
  (5, '阿莫西林 Amoxicillin',  '粒', 15.00, 1),
  (6, '止瀉錠',                '錠', 5.00,  1),
  (7, '降血壓 Amlodipine',     '錠', 10.00, 1),
  (8, '舊版感冒藥水（停用）',  'ml', 9.00,  0);

-- 今天家醫科早診的掛號：演示候診名單與「門診結束後標記未到診」 ----------------
INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source)
SELECT x.patient_id, s.schedule_id, x.queue_no, 'booked', x.source
FROM schedules s
JOIN (SELECT 1 AS patient_id, 1 AS queue_no, 'online' AS source
      UNION ALL SELECT 2, 2, 'online'
      UNION ALL SELECT 4, 3, 'counter') x
WHERE s.doctor_id = 1 AND s.schedule_date = CURDATE() AND s.session_period = 'morning';

-- 展示資料（db/demo.sql）-------------------------------------------------------
SET @pw = COALESCE(@pw, '$2b$10$2th01YW1HxHWODBteg5mFep3dSz6uyNrOOkFns0jr/yN9TJ.jzDUy');

-- 1. 額外病患 ---------------------------------------------------------------
-- seed.sql 的帳號（1～10）沒有指定建立時間，改成比所有展示資料都早
UPDATE users SET created_at = TIMESTAMP(CURDATE() - INTERVAL 90 DAY, '09:00') WHERE user_id <= 10;

INSERT INTO users (user_id, name, email, password_hash, role, phone, created_at) VALUES
  (11, '黃美玲', 'patient04@example.com', @pw,  'patient', '0945111222', CURDATE() - INTERVAL 40 DAY),
  (12, '吳建國', 'patient05@example.com', @pw,  'patient', '0956222333', CURDATE() - INTERVAL 38 DAY),
  (13, '劉怡婷', 'patient06@example.com', @pw,  'patient', '0967333444', CURDATE() - INTERVAL 35 DAY),
  (14, '蔡宗翰', 'patient07@example.com', @pw,  'patient', '0978444555', CURDATE() - INTERVAL 33 DAY),
  (15, '鄭雅雯', NULL,                    NULL, 'patient', '0989555666', CURDATE() - INTERVAL 30 DAY),
  (16, '許文彬', NULL,                    NULL, 'patient', '0918666777', CURDATE() - INTERVAL 28 DAY),
  (17, '楊淑芬', 'patient08@example.com', @pw,  'patient', '0929777888', CURDATE() - INTERVAL 25 DAY),
  (18, '周子軒', 'patient09@example.com', @pw,  'patient', '0939888999', CURDATE() - INTERVAL 22 DAY),
  (19, '林小安', 'patient10@example.com', @pw,  'patient', '0910123123', CURDATE() - INTERVAL 20 DAY),
  (20, '陳小宇', NULL,                    NULL, 'patient', '0920456456', CURDATE() - INTERVAL 18 DAY);

INSERT INTO patient_profiles (patient_id, user_id, id_number, birthday, gender, emergency_contact, emergency_phone) VALUES
  (5,  11, 'D223456781', '1982-11-03', 'female', '黃志強', '0945000111'),
  (6,  12, 'E123456782', '1975-04-18', 'male',   NULL,     NULL),
  (7,  13, 'F223456783', '1998-07-27', 'female', '劉媽媽', '0967000222'),
  (8,  14, 'G123456784', '1988-01-09', 'male',   NULL,     NULL),
  (9,  15, 'H223456785', '1966-09-30', 'female', NULL,     NULL),
  (10, 16, 'J123456786', '1958-12-12', 'male',   '許太太', '0918000333'),
  (11, 17, 'K223456787', '1979-06-06', 'female', NULL,     NULL),
  (12, 18, 'L123456788', '2016-03-21', 'male',   '周媽媽', '0939000444'),
  (13, 19, 'M223456789', '2019-10-02', 'female', '林爸爸', '0910000555'),
  (14, 20, 'N123456780', '2020-05-15', 'male',   '陳媽媽', '0920000666');

-- 2. 過去 14 天的排班（週日只有早診）；5 天前家醫科早診停診 -------------------------
INSERT INTO schedules (doctor_id, schedule_date, session_period, quota)
SELECT d.doctor_id, CURDATE() - INTERVAL n.n DAY, p.period, 30
FROM doctors d
CROSS JOIN (SELECT 14 AS n UNION ALL SELECT 13 UNION ALL SELECT 12 UNION ALL SELECT 11 UNION ALL SELECT 10
            UNION ALL SELECT 9 UNION ALL SELECT 8 UNION ALL SELECT 7 UNION ALL SELECT 6 UNION ALL SELECT 5
            UNION ALL SELECT 4 UNION ALL SELECT 3 UNION ALL SELECT 2 UNION ALL SELECT 1) n
CROSS JOIN (SELECT 'morning' AS period UNION ALL SELECT 'afternoon' UNION ALL SELECT 'evening') p
WHERE DAYOFWEEK(CURDATE() - INTERVAL n.n DAY) <> 1 OR p.period = 'morning'
ORDER BY n.n DESC, d.doctor_id, FIELD(p.period, 'morning', 'afternoon', 'evening');

UPDATE schedules SET is_active = 0
WHERE doctor_id = 1 AND schedule_date = CURDATE() - INTERVAL 5 DAY AND session_period = 'morning';

-- 3 天後內科晚診停診（掛號在下面以 cancelled 寫入）
UPDATE schedules SET is_active = 0
WHERE doctor_id = 2 AND schedule_date = CURDATE() + INTERVAL 3 DAY AND session_period = 'evening';

-- 掛號暫存表：先把所有掛號整理成同一格式，最後依時間順序寫入 appointments ---------------
CREATE TEMPORARY TABLE demo_appt (
  schedule_id  INT UNSIGNED NOT NULL,
  queue_no     INT UNSIGNED NOT NULL,
  patient_id   INT UNSIGNED NOT NULL,
  status       VARCHAR(20)  NOT NULL,
  source       VARCHAR(20)  NOT NULL,
  created_at   DATETIME     NOT NULL,
  checked_in_at DATETIME    NULL,
  called_at    DATETIME     NULL,
  completed_at DATETIME     NULL,
  cancelled_at DATETIME     NULL,
  pay_status   VARCHAR(10)  NULL,   -- 看診完成者的繳費狀態
  pay_method   VARCHAR(20)  NULL
);

-- 2-1. 過去 14 天的掛號：以 schedule_id 與序號推算，結果固定 --------------------------
--   每診 2～10 筆（早診多 2 筆）；h 決定狀態與來源：約 12% 取消、7% 未到診、其餘看診完成；約 30% 現場掛號
--   小兒科只看兒童（病患 12～14，每診最多 3 筆），其他科只看成人（病患 1～11）
--   沒有帳號的現場建檔病患（4、9、10、14）只能由櫃檯掛號
--   掛號時間隨號碼遞增（門診前 3 天起，每天 10:15、13:40、16:20、19:50 各一號），取消在掛號後 1～3 小時
--   看診完成者每 12 分鐘叫一號，報到比叫號早 5～44 分鐘，看診 9 分鐘
INSERT INTO demo_appt
SELECT x.schedule_id, x.k + 1, x.patient_id, x.status,
       IF(x.h7 < 3 OR x.patient_id IN (4, 9, 10, 14), 'counter', 'online'),
       x.created,
       IF(x.status = 'completed', x.called - INTERVAL x.wait MINUTE, NULL),
       IF(x.status = 'completed', x.called, NULL),
       IF(x.status = 'completed', x.called + INTERVAL 9 MINUTE, NULL),
       CASE WHEN x.is_active = 0 THEN TIMESTAMP(x.schedule_date - INTERVAL 1 DAY, '21:00')
            WHEN x.status = 'cancelled' THEN x.created + INTERVAL (60 + x.h) MINUTE END,
       IF(x.status = 'completed', IF((x.schedule_id + x.k) % 9 = 0 AND x.schedule_date = CURDATE() - INTERVAL 1 DAY, 'unpaid', 'paid'), NULL),
       IF(x.status = 'completed', ELT(1 + (x.schedule_id + x.k) % 3, 'cash', 'card', 'mobile'), NULL)
FROM (
  SELECT s.schedule_id, s.schedule_date, s.is_active, k.k,
         IF(d.dept_id = 3, 12 + (k.k + s.schedule_id) % 3, 1 + (k.k + s.schedule_id) % 11) AS patient_id,
         (s.schedule_id * 31 + k.k * 17) % 100 AS h,
         ((s.schedule_id * 31 + k.k * 17) * 7) % 10 AS h7,
         5 + ((s.schedule_id * 31 + k.k * 17) * 3) % 40 AS wait,
         TIMESTAMP(s.schedule_date - INTERVAL (3 - FLOOR(k.k / 4)) DAY,
                   ELT(1 + k.k % 4, '10:15', '13:40', '16:20', '19:50'))
           + INTERVAL ((s.schedule_id * 31 + k.k * 17) % 10) MINUTE AS created,
         TIMESTAMP(s.schedule_date, ELT(FIELD(s.session_period, 'morning', 'afternoon', 'evening'), '09:00', '14:00', '18:00'))
           + INTERVAL (k.k * 12) MINUTE AS called,
         CASE WHEN s.is_active = 0 THEN 'cancelled'
              WHEN (s.schedule_id * 31 + k.k * 17) % 100 < 12 THEN 'cancelled'
              WHEN (s.schedule_id * 31 + k.k * 17) % 100 < 19 THEN 'no_show'
              ELSE 'completed' END AS status
  FROM schedules s
  JOIN doctors d ON d.doctor_id = s.doctor_id
  CROSS JOIN (SELECT 0 AS k UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
              UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9) k
  WHERE s.schedule_date < CURDATE()
    AND k.k < 2 + (s.schedule_id * 7 + DAYOFMONTH(s.schedule_date)) % 7 + IF(s.session_period = 'morning', 2, 0)
    AND (d.dept_id <> 3 OR k.k < 3)
) x;

-- 2-2. 今天與未來的掛號 ----------------------------------------------------------
--   欄位：醫師、距今天數、時段、號碼、病患、狀態、來源、
--         掛號時間（門診日前幾天、時刻）、報到、叫號、完成時刻、取消時間（門診日前幾天、時刻）、繳費狀態、付款方式
CREATE TEMPORARY TABLE demo_today (
  doctor_id INT UNSIGNED, d INT, period VARCHAR(20), q INT UNSIGNED, pid INT UNSIGNED,
  status VARCHAR(20), source VARCHAR(20), cr_d INT, cr_t TIME,
  ci TIME NULL, ca TIME NULL, co TIME NULL, cx_d INT NULL, cx_t TIME NULL,
  pay VARCHAR(10) NULL, method VARCHAR(20) NULL
);
INSERT INTO demo_today VALUES
  -- 家醫科 張志明 早診：1、2 號看診完成，3 號叫號未到，4 號看診中，5、6 號候診中，7、9 號已預約，8 號已取消
  (1, 0, 'morning',   1,   1, 'completed',       'online',  3, '20:15', '08:50', '09:02', '09:12', NULL, NULL, 'paid',   'cash'),
  (1, 0, 'morning',   2,   2, 'completed',       'online',  3, '22:40', '08:55', '09:13', '09:24', NULL, NULL, 'unpaid', NULL),
  (1, 0, 'morning',   3,   4, 'no_show',         'counter', 2, '15:00', '08:41', '09:25', NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'morning',   4,   5, 'in_consultation', 'online',  2, '21:05', '09:05', '09:30', NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'morning',   5,   6, 'checked_in',      'online',  1, '08:10', '09:20', NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'morning',   6,   9, 'checked_in',      'counter', 1, '10:00', '09:25', NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'morning',   7,   7, 'booked',          'online',  1, '19:40', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'morning',   8,   8, 'cancelled',       'online',  1, '20:30', NULL,    NULL,    NULL,    1, '22:10', NULL,     NULL),
  (1, 0, 'morning',   9,  10, 'booked',          'counter', 1, '20:50', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  -- 內科 李淑芬 早診：3 號看診中
  (2, 0, 'morning',   1,   7, 'completed',       'online',  3, '09:10', '08:45', '09:03', '09:15', NULL, NULL, 'unpaid', NULL),
  (2, 0, 'morning',   2, 11, 'completed',       'counter', 3, '10:30', '08:58', '09:16', '09:28', NULL, NULL, 'paid',   'card'),
  (2, 0, 'morning',   3,   8, 'in_consultation', 'online',  2, '22:10', '09:10', '09:29', NULL,    NULL, NULL, NULL,     NULL),
  (2, 0, 'morning',   4,   2, 'checked_in',      'online',  1, '07:55', '09:15', NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (2, 0, 'morning',   5,   5, 'cancelled',       'online',  1, '20:30', NULL,    NULL,    NULL,    1, '22:00', NULL,     NULL),
  -- 小兒科 王建宏 早診：沒有看診中，目前叫號停在 2 號
  (3, 0, 'morning',   1, 12, 'completed',       'online',  2, '21:00', '08:52', '09:05', '09:15', NULL, NULL, 'unpaid', NULL),
  (3, 0, 'morning',   2, 13, 'completed',       'counter', 0, '08:55', '08:57', '09:16', '09:27', NULL, NULL, 'paid',   'mobile'),
  (3, 0, 'morning',   3, 14, 'checked_in',      'counter', 0, '09:18', '09:20', NULL,    NULL,    NULL, NULL, NULL,     NULL),
  -- 耳鼻喉科 陳雅婷 早診：2 號看診中
  (4, 0, 'morning',   1,  3, 'completed',       'online',  3, '19:30', '08:48', '09:04', '09:14', NULL, NULL, 'paid',   'card'),
  (4, 0, 'morning',   2,  9, 'in_consultation', 'counter', 2, '10:20', '08:52', '09:15', NULL,    NULL, NULL, NULL,     NULL),
  (4, 0, 'morning',   3, 13, 'checked_in',      'online',  2, '20:40', '09:08', NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (4, 0, 'morning',   4, 10, 'booked',          'counter', 1, '09:30', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  -- 今天午診、晚診：已預約為主
  (1, 0, 'afternoon', 1,   1, 'booked',          'online',  3, '21:30', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'afternoon', 2, 11, 'booked',          'online',  2, '08:15', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'afternoon', 3,   4, 'booked',          'counter', 1, '11:00', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'afternoon', 4,   7, 'cancelled',       'online',  1, '19:00', NULL,    NULL,    NULL,    1, '22:40', NULL,     NULL),
  (2, 0, 'afternoon', 1,   6, 'booked',          'online',  2, '12:05', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (2, 0, 'afternoon', 2,  10, 'booked',          'counter', 1, '15:20', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (3, 0, 'afternoon', 1, 13, 'booked',          'online',  1, '20:20', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'evening',   1,   5, 'booked',          'online',  1, '18:30', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 0, 'evening',   2,   8, 'booked',          'online',  0, '07:45', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (2, 0, 'evening',   1,   9, 'booked',          'counter', 2, '10:10', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  -- 未來幾天
  (1, 1, 'morning',   1,   1, 'booked',          'online',  3, '20:05', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 1, 'morning',   2,   6, 'booked',          'online',  2, '13:30', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (1, 1, 'morning',   3,  10, 'booked',          'counter', 2, '16:40', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (3, 1, 'afternoon', 1, 12, 'booked',          'online',  2, '21:10', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (2, 2, 'afternoon', 1,   2, 'booked',          'online',  3, '19:25', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (2, 2, 'afternoon', 2,   7, 'booked',          'online',  3, '20:50', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  -- 3 天後內科晚診：管理員昨天 16:00 停診，兩筆掛號已取消
  (2, 3, 'evening',   1,   1, 'cancelled',       'online',  5, '19:15', NULL,    NULL,    NULL,    4, '16:00', NULL,     NULL),
  (2, 3, 'evening',   2,   7, 'cancelled',       'online',  5, '21:45', NULL,    NULL,    NULL,    4, '16:00', NULL,     NULL),
  (4, 2, 'morning',   1,  3, 'booked',          'online',  3, '10:15', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL),
  (3, 5, 'morning',   1, 13, 'booked',          'online',  6, '20:00', NULL,    NULL,    NULL,    NULL, NULL, NULL,     NULL);

INSERT INTO demo_appt
SELECT s.schedule_id, t.q, t.pid, t.status, t.source,
       TIMESTAMP(s.schedule_date - INTERVAL t.cr_d DAY, t.cr_t),
       TIMESTAMP(s.schedule_date, t.ci), TIMESTAMP(s.schedule_date, t.ca), TIMESTAMP(s.schedule_date, t.co),
       TIMESTAMP(s.schedule_date - INTERVAL t.cx_d DAY, t.cx_t),
       t.pay, t.method
FROM demo_today t
JOIN schedules s ON s.doctor_id = t.doctor_id AND s.schedule_date = CURDATE() + INTERVAL t.d DAY
                AND s.session_period = t.period;

-- 3. 寫入掛號：seed.sql 今天的 3 筆換成上面的情境 ------------------------------------
DELETE FROM appointments;
ALTER TABLE appointments AUTO_INCREMENT = 1;

INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source, created_at,
                          checked_in_at, called_at, completed_at, cancelled_at)
SELECT d.patient_id, d.schedule_id, d.queue_no, d.status, d.source, d.created_at,
       d.checked_in_at, d.called_at, d.completed_at, d.cancelled_at
FROM demo_appt d JOIN schedules s ON s.schedule_id = d.schedule_id
ORDER BY s.schedule_date, FIELD(s.session_period, 'morning', 'afternoon', 'evening'), s.doctor_id, d.queue_no;

-- 4. 看診紀錄與處方（看診完成者都有） -------------------------------------------------
INSERT INTO medical_records (appt_id, diagnosis, notes, created_at, updated_at)
SELECT a.appt_id,
       CASE doc.dept_id
         WHEN 1 THEN ELT(1 + a.appt_id % 5, '急性上呼吸道感染', '高血壓追蹤', '過敏性鼻炎', '緊張型頭痛', '腸胃型感冒')
         WHEN 2 THEN ELT(1 + a.appt_id % 5, '急性腸胃炎', '胃食道逆流', '支氣管炎', '消化性潰瘍', '高血壓追蹤')
         WHEN 3 THEN ELT(1 + a.appt_id % 5, '急性咽喉炎', '病毒性感冒', '急性中耳炎', '過敏性結膜炎', '腸病毒感染')
         ELSE        ELT(1 + a.appt_id % 5, '過敏性鼻炎', '急性鼻竇炎', '急性中耳炎', '慢性咽喉炎', '急性咽喉炎')
       END,
       ELT(1 + a.appt_id % 4, '多喝水、多休息', '飲食清淡，避免辛辣油炸',
           '三天後未改善請回診', NULL),
       a.completed_at - INTERVAL 2 MINUTE, a.completed_at - INTERVAL 2 MINUTE
FROM appointments a
JOIN schedules s ON s.schedule_id = a.schedule_id
JOIN doctors doc ON doc.doctor_id = s.doctor_id
WHERE a.status = 'completed'
ORDER BY a.appt_id;

-- 處方依診斷開藥（只用啟用中的 1～7 號）；降血壓藥開 28 天，其他 3～7 天，單價照藥品主檔
CREATE TEMPORARY TABLE demo_rx (diagnosis VARCHAR(50), medicine_id INT UNSIGNED);
INSERT INTO demo_rx VALUES
  ('急性上呼吸道感染', 1), ('急性上呼吸道感染', 2), ('高血壓追蹤', 7), ('過敏性鼻炎', 4), ('緊張型頭痛', 1),
  ('腸胃型感冒', 6), ('腸胃型感冒', 3), ('急性腸胃炎', 6), ('急性腸胃炎', 3), ('胃食道逆流', 3),
  ('支氣管炎', 2), ('支氣管炎', 5), ('消化性潰瘍', 3), ('急性咽喉炎', 1), ('急性咽喉炎', 5),
  ('病毒性感冒', 1), ('病毒性感冒', 2), ('急性中耳炎', 5), ('急性中耳炎', 1), ('過敏性結膜炎', 4),
  ('腸病毒感染', 1), ('急性鼻竇炎', 5), ('急性鼻竇炎', 4), ('慢性咽喉炎', 2);

INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price)
SELECT r.record_id, m.medicine_id,
       CASE m.medicine_id
         WHEN 1 THEN '每日三次，每次一錠，飯後'
         WHEN 2 THEN '每日三次，每次 10ml'
         WHEN 3 THEN '每日三次，每次一錠，飯前'
         WHEN 4 THEN '每日一次，每次一錠，睡前'
         WHEN 5 THEN '每日三次，每次一粒，飯後'
         WHEN 6 THEN '腹瀉時服用一錠，每日最多三次'
         ELSE        '每日一次，每次一錠，早餐後'
       END,
       IF(m.medicine_id = 7, 28, 3 + r.record_id % 5), m.price
FROM medical_records r
JOIN demo_rx x ON x.diagnosis = r.diagnosis
JOIN medicines m ON m.medicine_id = x.medicine_id
ORDER BY r.record_id, m.medicine_id;

-- 5. 繳費：金額 = 掛號費 150 + Σ unit_price × days ------------------------------------
INSERT INTO payments (appt_id, amount, method, status, paid_at)
SELECT a.appt_id,
       150 + COALESCE((SELECT SUM(p.unit_price * p.days) FROM medical_records r
                       JOIN prescriptions p ON p.record_id = r.record_id WHERE r.appt_id = a.appt_id), 0),
       IF(d.pay_status = 'paid', d.pay_method, NULL),
       d.pay_status,
       IF(d.pay_status = 'paid', a.completed_at + INTERVAL 6 MINUTE, NULL)
FROM appointments a
JOIN demo_appt d ON d.schedule_id = a.schedule_id AND d.queue_no = a.queue_no
WHERE a.status = 'completed'
ORDER BY a.appt_id;

-- 6. queue_status：各診最近一次叫號的號碼 ----------------------------------------------
INSERT INTO queue_status (schedule_id, current_no, updated_at)
SELECT a.schedule_id, a.queue_no, a.called_at
FROM appointments a
WHERE a.called_at = (SELECT MAX(b.called_at) FROM appointments b WHERE b.schedule_id = a.schedule_id);

-- 7. 通知 -------------------------------------------------------------------
INSERT INTO notifications (user_id, message, is_read, created_at)
SELECT u.user_id, x.message, x.is_read, x.created_at
FROM (
  -- 3 天後內科晚診停診：王小明（1 號）、劉怡婷（2 號），未讀
  SELECT 7 AS user_id, CONCAT('您掛號的 ', DATE_FORMAT(CURDATE() + INTERVAL 3 DAY, '%Y-%m-%d'),
                   ' 晚診 內科 李淑芬 醫師門診（1 號）因故停診，掛號已取消，造成不便敬請見諒。') AS message,
         0 AS is_read, TIMESTAMP(CURDATE() - INTERVAL 1 DAY, '16:00') AS created_at
  UNION ALL
  SELECT 13, CONCAT('您掛號的 ', DATE_FORMAT(CURDATE() + INTERVAL 3 DAY, '%Y-%m-%d'),
                    ' 晚診 內科 李淑芬 醫師門診（2 號）因故停診，掛號已取消，造成不便敬請見諒。'),
         0, TIMESTAMP(CURDATE() - INTERVAL 1 DAY, '16:00')
  UNION ALL
  -- 今天家醫科早診叫號時通知候診第 3 位
  SELECT 11, CONCAT('快輪到您了：', DATE_FORMAT(CURDATE(), '%Y-%m-%d'), ' 家醫科早診目前叫到 1 號，您的號碼是 4 號，請留意叫號。'),
         1, TIMESTAMP(CURDATE(), '09:02')
  UNION ALL
  SELECT 12, CONCAT('快輪到您了：', DATE_FORMAT(CURDATE(), '%Y-%m-%d'), ' 家醫科早診目前叫到 2 號，您的號碼是 5 號，請留意叫號。'),
         0, TIMESTAMP(CURDATE(), '09:13')
  UNION ALL
  SELECT 13, CONCAT('快輪到您了：', DATE_FORMAT(CURDATE(), '%Y-%m-%d'), ' 家醫科早診目前叫到 4 號，您的號碼是 7 號，請留意叫號。'),
         0, TIMESTAMP(CURDATE(), '09:30')
) x
JOIN users u ON u.user_id = x.user_id;

-- 陳小華（病患 2）：最近一次號碼 4 號以後的看診，前 3 號被叫到時發出的叫號通知，已讀
INSERT INTO notifications (user_id, message, is_read, created_at)
SELECT 8, CONCAT('快輪到您了：', DATE_FORMAT(s.schedule_date, '%Y-%m-%d'), ' ', dp.name,
                 ELT(FIELD(s.session_period, 'morning', 'afternoon', 'evening'), '早診', '午診', '晚診'),
                 '目前叫到 ', b.queue_no, ' 號，您的號碼是 ', a.queue_no, ' 號，請留意叫號。'),
       1, b.called_at
FROM appointments a
JOIN appointments b ON b.schedule_id = a.schedule_id AND b.queue_no + 3 = a.queue_no
JOIN schedules s ON s.schedule_id = a.schedule_id
JOIN doctors d ON d.doctor_id = s.doctor_id
JOIN departments dp ON dp.dept_id = d.dept_id
WHERE a.patient_id = 2 AND a.status = 'completed' AND b.called_at IS NOT NULL AND s.schedule_date < CURDATE()
ORDER BY s.schedule_date DESC
LIMIT 1;

-- 5 天前家醫科早診停診：通知當時被取消的病患（可登入者），已讀
INSERT INTO notifications (user_id, message, is_read, created_at)
SELECT pp.user_id,
       CONCAT('您掛號的 ', DATE_FORMAT(s.schedule_date, '%Y-%m-%d'), ' 早診 家醫科 張志明 醫師門診（', a.queue_no,
              ' 號）因故停診，掛號已取消，造成不便敬請見諒。'),
       1, a.cancelled_at
FROM appointments a
JOIN schedules s ON s.schedule_id = a.schedule_id
JOIN patient_profiles pp ON pp.patient_id = a.patient_id
JOIN users u ON u.user_id = pp.user_id AND u.email IS NOT NULL
WHERE s.is_active = 0 AND s.schedule_date < CURDATE()
ORDER BY a.appt_id;

DROP TEMPORARY TABLE demo_rx;
DROP TEMPORARY TABLE demo_today;
DROP TEMPORARY TABLE demo_appt;
