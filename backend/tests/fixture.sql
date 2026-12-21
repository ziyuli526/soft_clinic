-- 測試用固定資料（tests/conftest.py 每個測試檔開始前載入）：測試帳號、科別、醫師、今天起 7 天的排班、藥品、幾筆今天的掛號。
-- 所有帳號密碼都是 Passw0rd!
-- 日期一律以 CURDATE() 推算，任何一天重建都能直接演示。

SET NAMES utf8mb4;
SET time_zone = '+08:00';
SET @pw = '$2b$10$2th01YW1HxHWODBteg5mFep3dSz6uyNrOOkFns0jr/yN9TJ.jzDUy';

-- 帳號 ---------------------------------------------------------------
INSERT INTO users (user_id, name, email, password_hash, role, phone) VALUES
  (1, '系統管理員', 'admin@clinic.test',   @pw, 'admin',   NULL),
  (2, '櫃檯小美',   'counter@clinic.test', @pw, 'counter', NULL),
  (3, '林家豪',     'doctor1@clinic.test', @pw, 'doctor',  NULL),
  (4, '陳怡君',     'doctor2@clinic.test', @pw, 'doctor',  NULL),
  (5, '張志明',     'doctor3@clinic.test', @pw, 'doctor',  NULL),
  (6, '王小明',     'patient01@example.com', @pw, 'patient', '0912345678'),
  (7, '陳小華',     'patient02@example.com', @pw, 'patient', '0923456789'),
  (8, '李大同',     NULL, NULL, 'patient', '0934567890');   -- 現場建檔、尚未綁定帳號

-- 科別與醫師 -----------------------------------------------------------
INSERT INTO departments (dept_id, name, description) VALUES
  (1, '家醫科', '一般疾病、慢性病追蹤、健康檢查'),
  (2, '內科',   '腸胃、心臟、呼吸道等內科疾病'),
  (3, '小兒科', '兒童常見疾病與預防接種');

INSERT INTO doctors (doctor_id, user_id, dept_id, title) VALUES
  (1, 3, 1, '主治醫師'),
  (2, 4, 2, '主治醫師'),
  (3, 5, 3, '主治醫師');

-- 病患資料 -------------------------------------------------------------
INSERT INTO patient_profiles (patient_id, user_id, id_number, birthday, gender) VALUES
  (1, 6, 'A123456789', '1990-05-01', 'male'),
  (2, 7, 'B223456789', '1995-08-15', 'female'),
  (3, 8, 'C123456789', '1950-02-20', 'male');

-- 排班：每位醫師今天起 7 天，早午晚三診，每診 30 名 ------------------------
INSERT INTO schedules (doctor_id, schedule_date, session_period, quota)
SELECT d.doctor_id, CURDATE() + INTERVAL n.n DAY, p.period, 30
FROM doctors d
CROSS JOIN (SELECT 0 AS n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3
            UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6) n
CROSS JOIN (SELECT 'morning' AS period UNION ALL SELECT 'afternoon' UNION ALL SELECT 'evening') p
ORDER BY CURDATE() + INTERVAL n.n DAY, d.doctor_id, FIELD(p.period, 'morning', 'afternoon', 'evening');

-- 藥品（price 為每日劑量單價） ---------------------------------------------
INSERT INTO medicines (name, unit, price) VALUES
  ('普拿疼 500mg',       '錠', 6.00),
  ('胃乳片',             '錠', 4.00),
  ('止咳糖漿',           '瓶', 35.00),
  ('抗組織胺 10mg',      '錠', 8.00),
  ('阿莫西林 500mg',     '粒', 12.00);

-- 今天家醫科早診的掛號：演示「門診結束後標記未到診」與候診名單用 ------------
INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source)
SELECT x.patient_id, s.schedule_id, x.queue_no, 'booked', x.source
FROM schedules s
JOIN (SELECT 1 AS patient_id, 1 AS queue_no, 'online' AS source
      UNION ALL SELECT 2, 2, 'online'
      UNION ALL SELECT 3, 3, 'counter') x
WHERE s.doctor_id = 1 AND s.schedule_date = CURDATE() AND s.session_period = 'morning';
