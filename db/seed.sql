-- 初始資料：帳號、科別、醫師、今天起 7 天的排班、藥品、幾筆今天的掛號。
-- 所有帳號密碼都是 Passw0rd!（bcrypt 雜湊）
-- 日期一律以 CURDATE() 推算，任何一天重建都能直接演示。
-- 測試使用 backend/tests/fixture.sql，與本檔分開。

SET NAMES utf8mb4;
SET time_zone = '+08:00';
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
