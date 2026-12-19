-- =============================================================================
-- 03_database_dump.sql — 診所線上掛號與候診系統（第 6 組）資料庫還原腳本
-- -----------------------------------------------------------------------------
-- 內容：完整結構（12 張資料表、主鍵、12 條外鍵、唯一鍵與索引、11 個 CHECK 約束，
--       utf8mb4 / utf8mb4_unicode_ci）＋ 初始測試資料（INSERT INTO）。
-- 環境：MariaDB 10.6 以上（以 MariaDB 10.11 實測：全新環境匯入、重複匯入皆無錯誤）
--
-- 匯入方式（擇一）：
--   命令列   mysql -u root -p < 03_database_dump.sql
--   phpMyAdmin / HeidiSQL：直接匯入／執行本檔（會自動建立並切換到 clinic 資料庫）
--
-- 本檔可重複執行：會先刪除 clinic 資料庫內這 12 張表再重建，不影響其他資料庫。
--
-- ★ 排班與掛號資料以「匯入當天」為基準產生（過去 7 天歷史 ＋ 今天起 7 天），
--   任何一天匯入，系統都立刻有今天的門診可以掛號、報到、叫號。
--
-- 測試帳號（密碼皆為 Passw0rd!）
--   管理員  admin@example.com
--   櫃檯    counter01@example.com
--   醫師    doctor01@example.com ～ doctor04@example.com（家醫科、內科、小兒科、耳鼻喉科）
--   病患    patient01@example.com ～ patient03@example.com
--   現場建檔病患（無帳號，可示範註冊綁定）：黃秀蘭 E223456783、生日 1948-03-15
--
-- 匯入後資料量：帳號 10、科別 4、醫師 4、藥品 8、門診 82、掛號約 91、看診紀錄與繳費約 50
-- 產生日期：2026-12-19
-- =============================================================================

SET NAMES utf8mb4;
SET time_zone = '+08:00';

CREATE DATABASE IF NOT EXISTS `clinic` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `clinic`;

-- -----------------------------------------------------------------------------
-- 刪除舊表（子表在前、父表在後，不需要關閉外鍵檢查）
-- -----------------------------------------------------------------------------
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

-- -----------------------------------------------------------------------------
-- 建立資料表（父表在前、子表在後，依外鍵相依順序；外鍵一律 ON DELETE / ON UPDATE RESTRICT）
-- -----------------------------------------------------------------------------

-- 資料表 `users`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `user_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '帳號編號',
  `name` varchar(100) NOT NULL COMMENT '姓名',
  `email` varchar(191) DEFAULT NULL COMMENT '登入帳號；現場建檔的病患可不填',
  `password_hash` varchar(255) DEFAULT NULL COMMENT 'bcrypt 雜湊；NULL 表示不能登入',
  `role` varchar(20) NOT NULL DEFAULT 'patient' COMMENT 'patient / counter / doctor / admin',
  `phone` varchar(20) DEFAULT NULL COMMENT '聯絡電話',
  `is_active` tinyint(3) unsigned NOT NULL DEFAULT 1 COMMENT '1 啟用、0 停用',
  `created_at` datetime NOT NULL DEFAULT current_timestamp() COMMENT '建立時間',
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `idx_users_phone` (`phone`),
  CONSTRAINT `chk_users_role` CHECK (`role` in ('patient','counter','doctor','admin'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='帳號';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `departments`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `departments` (
  `dept_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '科別編號',
  `name` varchar(100) NOT NULL COMMENT '科別名稱',
  `description` text DEFAULT NULL COMMENT '科別介紹',
  PRIMARY KEY (`dept_id`),
  UNIQUE KEY `uq_departments_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='科別';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `doctors`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `doctors` (
  `doctor_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '醫師編號',
  `user_id` int(10) unsigned NOT NULL COMMENT '→ users.user_id',
  `dept_id` int(10) unsigned NOT NULL COMMENT '→ departments.dept_id',
  `title` varchar(100) DEFAULT NULL COMMENT '職稱',
  PRIMARY KEY (`doctor_id`),
  UNIQUE KEY `uq_doctors_user` (`user_id`),
  KEY `idx_doctors_dept` (`dept_id`),
  CONSTRAINT `fk_doctors_dept` FOREIGN KEY (`dept_id`) REFERENCES `departments` (`dept_id`),
  CONSTRAINT `fk_doctors_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='醫師';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `schedules`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `schedules` (
  `schedule_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '門診編號',
  `doctor_id` int(10) unsigned NOT NULL COMMENT '→ doctors.doctor_id',
  `schedule_date` date NOT NULL COMMENT '看診日期',
  `session_period` varchar(20) NOT NULL COMMENT 'morning / afternoon / evening',
  `quota` smallint(5) unsigned NOT NULL COMMENT '名額上限',
  `is_active` tinyint(3) unsigned NOT NULL DEFAULT 1 COMMENT '0 表示停診',
  PRIMARY KEY (`schedule_id`),
  UNIQUE KEY `uq_schedules_doctor_date_session` (`doctor_id`,`schedule_date`,`session_period`),
  KEY `idx_schedules_date_session` (`schedule_date`,`session_period`),
  CONSTRAINT `fk_schedules_doctor` FOREIGN KEY (`doctor_id`) REFERENCES `doctors` (`doctor_id`),
  CONSTRAINT `chk_schedules_session` CHECK (`session_period` in ('morning','afternoon','evening')),
  CONSTRAINT `chk_schedules_quota` CHECK (`quota` > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='門診時段';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `queue_status`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `queue_status` (
  `schedule_id` int(10) unsigned NOT NULL COMMENT '→ schedules.schedule_id',
  `current_no` int(10) unsigned DEFAULT NULL COMMENT '目前號碼；尚未開診為 NULL',
  `updated_at` datetime NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp() COMMENT '最後叫號時間',
  PRIMARY KEY (`schedule_id`),
  CONSTRAINT `fk_queue_status_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`schedule_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='叫號狀態';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `patient_profiles`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `patient_profiles` (
  `patient_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '病患資料編號',
  `user_id` int(10) unsigned NOT NULL COMMENT '→ users.user_id',
  `id_number` varchar(20) DEFAULT NULL COMMENT '身分證號',
  `birthday` date DEFAULT NULL COMMENT '生日',
  `gender` varchar(20) DEFAULT NULL COMMENT 'male / female / other / unspecified',
  `emergency_contact` varchar(100) DEFAULT NULL COMMENT '緊急聯絡人',
  `emergency_phone` varchar(20) DEFAULT NULL COMMENT '緊急聯絡電話',
  PRIMARY KEY (`patient_id`),
  UNIQUE KEY `uq_patient_profiles_user` (`user_id`),
  UNIQUE KEY `uq_patient_profiles_id_number` (`id_number`),
  CONSTRAINT `fk_patient_profiles_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`),
  CONSTRAINT `chk_patient_profiles_gender` CHECK (`gender` is null or `gender` in ('male','female','other','unspecified'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='病患資料';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `appointments`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `appointments` (
  `appt_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '掛號編號',
  `patient_id` int(10) unsigned NOT NULL COMMENT '→ patient_profiles.patient_id',
  `schedule_id` int(10) unsigned NOT NULL COMMENT '→ schedules.schedule_id',
  `queue_no` int(10) unsigned NOT NULL COMMENT '看診號碼；同一診內唯一',
  `status` varchar(20) NOT NULL DEFAULT 'booked' COMMENT '見 4.2 掛號狀態',
  `source` varchar(20) NOT NULL DEFAULT 'online' COMMENT 'online 線上、counter 現場',
  `created_at` datetime NOT NULL DEFAULT current_timestamp() COMMENT '掛號時間',
  `checked_in_at` datetime DEFAULT NULL COMMENT '報到時間',
  `called_at` datetime DEFAULT NULL COMMENT '叫號時間',
  `completed_at` datetime DEFAULT NULL COMMENT '看診完成時間',
  `cancelled_at` datetime DEFAULT NULL COMMENT '取消時間',
  PRIMARY KEY (`appt_id`),
  UNIQUE KEY `uq_appointments_schedule_queue` (`schedule_id`,`queue_no`),
  KEY `idx_appointments_schedule_status` (`schedule_id`,`status`,`queue_no`),
  KEY `idx_appointments_patient` (`patient_id`),
  CONSTRAINT `fk_appointments_patient` FOREIGN KEY (`patient_id`) REFERENCES `patient_profiles` (`patient_id`),
  CONSTRAINT `fk_appointments_schedule` FOREIGN KEY (`schedule_id`) REFERENCES `schedules` (`schedule_id`),
  CONSTRAINT `chk_appointments_status` CHECK (`status` in ('booked','checked_in','in_consultation','completed','cancelled','no_show')),
  CONSTRAINT `chk_appointments_source` CHECK (`source` in ('online','counter'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='掛號';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `payments`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `payments` (
  `payment_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '繳費編號',
  `appt_id` int(10) unsigned NOT NULL COMMENT '→ appointments.appt_id',
  `amount` decimal(10,2) NOT NULL COMMENT '應收金額',
  `method` varchar(20) DEFAULT NULL COMMENT 'cash / card / mobile',
  `status` varchar(20) NOT NULL DEFAULT 'unpaid' COMMENT 'unpaid / paid',
  `paid_at` datetime DEFAULT NULL COMMENT '收費時間',
  PRIMARY KEY (`payment_id`),
  UNIQUE KEY `uq_payments_appt` (`appt_id`),
  KEY `idx_payments_status` (`status`),
  CONSTRAINT `fk_payments_appt` FOREIGN KEY (`appt_id`) REFERENCES `appointments` (`appt_id`),
  CONSTRAINT `chk_payments_status` CHECK (`status` in ('unpaid','paid')),
  CONSTRAINT `chk_payments_paid` CHECK (`status` = 'unpaid' or `paid_at` is not null and `method` is not null),
  CONSTRAINT `chk_payments_amount` CHECK (`amount` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='繳費';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `medical_records`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `medical_records` (
  `record_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '紀錄編號',
  `appt_id` int(10) unsigned NOT NULL COMMENT '→ appointments.appt_id',
  `diagnosis` text NOT NULL COMMENT '診斷',
  `notes` text DEFAULT NULL COMMENT '醫囑與備註',
  `created_at` datetime NOT NULL DEFAULT current_timestamp() COMMENT '建立時間',
  `updated_at` datetime NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp() COMMENT '最後修改時間',
  PRIMARY KEY (`record_id`),
  UNIQUE KEY `uq_medical_records_appt` (`appt_id`),
  CONSTRAINT `fk_medical_records_appt` FOREIGN KEY (`appt_id`) REFERENCES `appointments` (`appt_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='看診紀錄';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `medicines`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `medicines` (
  `medicine_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '藥品編號',
  `name` varchar(150) NOT NULL COMMENT '藥品名稱',
  `unit` varchar(20) NOT NULL COMMENT '單位，例如錠、包',
  `price` decimal(10,2) NOT NULL DEFAULT 0.00 COMMENT '每日劑量單價',
  `is_active` tinyint(3) unsigned NOT NULL DEFAULT 1 COMMENT '1 使用中、0 停用',
  PRIMARY KEY (`medicine_id`),
  UNIQUE KEY `uq_medicines_name` (`name`),
  CONSTRAINT `chk_medicines_price` CHECK (`price` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='藥品';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `prescriptions`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `prescriptions` (
  `record_id` int(10) unsigned NOT NULL COMMENT '→ medical_records.record_id',
  `medicine_id` int(10) unsigned NOT NULL COMMENT '→ medicines.medicine_id',
  `dosage` varchar(255) NOT NULL COMMENT '用法用量',
  `days` smallint(5) unsigned NOT NULL COMMENT '天數',
  `unit_price` decimal(10,2) NOT NULL COMMENT '開立當下的每日劑量單價',
  PRIMARY KEY (`record_id`,`medicine_id`),
  KEY `idx_prescriptions_medicine` (`medicine_id`),
  CONSTRAINT `fk_prescriptions_medicine` FOREIGN KEY (`medicine_id`) REFERENCES `medicines` (`medicine_id`),
  CONSTRAINT `fk_prescriptions_record` FOREIGN KEY (`record_id`) REFERENCES `medical_records` (`record_id`),
  CONSTRAINT `chk_prescriptions_days` CHECK (`days` > 0 and `unit_price` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='處方明細';
/*!40101 SET character_set_client = @saved_cs_client */;

-- 資料表 `notifications`
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `notifications` (
  `notif_id` int(10) unsigned NOT NULL AUTO_INCREMENT COMMENT '通知編號',
  `user_id` int(10) unsigned NOT NULL COMMENT '→ users.user_id',
  `message` text NOT NULL COMMENT '通知內容',
  `is_read` tinyint(3) unsigned NOT NULL DEFAULT 0 COMMENT '0 未讀、1 已讀',
  `created_at` datetime NOT NULL DEFAULT current_timestamp() COMMENT '建立時間',
  PRIMARY KEY (`notif_id`),
  KEY `idx_notifications_user_read_created` (`user_id`,`is_read`,`created_at`),
  CONSTRAINT `fk_notifications_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='通知';
/*!40101 SET character_set_client = @saved_cs_client */;

-- =============================================================================
-- 初始測試資料（依外鍵相依順序新增；外鍵檢查全程開啟）
-- =============================================================================
SET @pw    = '$2b$12$2T9ff10jnIbWSlQOFIqJee/F.UV.Y.kG6Y9tfJdknsCkwsAu7E5gy';
SET @today = CURDATE();

-- 帳號 ---------------------------------------------------------------------------
INSERT INTO users (user_id, name, email, password_hash, role, phone) VALUES
  (1,  '系統管理員', 'admin@example.com',     @pw, 'admin',   '02-2345-0001'),
  (2,  '林美華',     'counter01@example.com', @pw, 'counter', '02-2345-0002'),
  (3,  '張志明',     'doctor01@example.com',  @pw, 'doctor',  '0911-000-001'),
  (4,  '李淑芬',     'doctor02@example.com',  @pw, 'doctor',  '0911-000-002'),
  (5,  '王建宏',     'doctor03@example.com',  @pw, 'doctor',  '0911-000-003'),
  (6,  '陳雅婷',     'doctor04@example.com',  @pw, 'doctor',  '0911-000-004'),
  (7,  '王小明',     'patient01@example.com', @pw, 'patient', '0912-345-678'),
  (8,  '陳小華',     'patient02@example.com', @pw, 'patient', '0922-111-222'),
  (9,  '林大同',     'patient03@example.com', @pw, 'patient', '0933-333-444'),
  -- 現場建檔、尚未註冊的病患：email 與密碼為 NULL，不能登入
  (10, '黃秀蘭',     NULL,                    NULL, 'patient', '0955-666-777');

INSERT INTO patient_profiles (patient_id, user_id, id_number, birthday, gender, emergency_contact, emergency_phone) VALUES
  (1, 7,  'A123456789', '1995-04-12', 'male',   '王大明', '0912-000-111'),
  (2, 8,  'B223456781', '1988-09-30', 'female', NULL,     NULL),
  (3, 9,  'C123456782', '1972-01-05', 'male',   '林小美', '0933-000-222'),
  (4, 10, 'E223456783', '1948-03-15', 'female', NULL,     NULL);

-- 科別與醫師 -------------------------------------------------------------------------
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

-- 藥品（price 為每日劑量單價）----------------------------------------------------------
INSERT INTO medicines (medicine_id, name, unit, price, is_active) VALUES
  (1, '普拿疼 500mg',        '錠', 6.00,  1),
  (2, '安眠鎮咳糖漿',        'ml', 12.00, 1),
  (3, '胃乳片',              '錠', 4.50,  1),
  (4, '抗組織胺 Cetirizine', '錠', 8.00,  1),
  (5, '阿莫西林 Amoxicillin', '粒', 15.00, 1),
  (6, '止瀉錠',              '錠', 5.00,  1),
  (7, '降血壓 Amlodipine',   '錠', 10.00, 1),
  (8, '舊版感冒藥水（停用）', 'ml', 9.00,  0);

-- 排班 ---------------------------------------------------------------------------
-- 天數 -7..-1：每位醫師早診（歷史資料）
-- 天數 0（今天）：每位醫師早、午、晚三診（演示用）
-- 天數 1..6：每位醫師固定的時段
INSERT INTO schedules (doctor_id, schedule_date, session_period, quota)
SELECT d.doctor_id, DATE_ADD(@today, INTERVAL n.n DAY), s.p,
       CASE WHEN n.n = 0 THEN 30 ELSE 20 END
FROM doctors d
CROSS JOIN (SELECT -7 n UNION ALL SELECT -6 UNION ALL SELECT -5 UNION ALL SELECT -4
            UNION ALL SELECT -3 UNION ALL SELECT -2 UNION ALL SELECT -1 UNION ALL SELECT 0
            UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
            UNION ALL SELECT 5 UNION ALL SELECT 6) n
CROSS JOIN (SELECT 'morning' p, 1 o UNION ALL SELECT 'afternoon', 2 UNION ALL SELECT 'evening', 3) s
WHERE (n.n < 0 AND s.p = 'morning')
   OR  n.n = 0
   OR (n.n > 0 AND (   (d.doctor_id = 1 AND s.p IN ('morning','evening'))
                    OR (d.doctor_id = 2 AND s.p IN ('morning','afternoon'))
                    OR (d.doctor_id = 3 AND s.p IN ('afternoon','evening'))
                    OR (d.doctor_id = 4 AND s.p = 'morning')))
ORDER BY n.n, d.doctor_id, s.o;

-- 歷史掛號（過去 7 天）：每診 3 位病患，狀態依日期輪替成 已完成 / 已取消 / 未到診 ----------
INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source,
                          created_at, checked_in_at, called_at, completed_at, cancelled_at)
SELECT p.pid, sc.schedule_id, p.pid,
       CASE MOD(DATEDIFF(sc.schedule_date, @today) + 7 + p.pid, 5)
            WHEN 0 THEN 'cancelled' WHEN 1 THEN 'no_show' ELSE 'completed' END,
       IF(p.pid = 3, 'counter', 'online'),
       TIMESTAMP(DATE_SUB(sc.schedule_date, INTERVAL 1 DAY), '20:00:00'),
       IF(MOD(DATEDIFF(sc.schedule_date, @today) + 7 + p.pid, 5) >= 2,
          TIMESTAMP(sc.schedule_date, '09:00:00') + INTERVAL (p.pid * 5) MINUTE, NULL),
       IF(MOD(DATEDIFF(sc.schedule_date, @today) + 7 + p.pid, 5) >= 2,
          TIMESTAMP(sc.schedule_date, '09:00:00') + INTERVAL (p.pid * 5 + 8 + p.pid * 6) MINUTE, NULL),
       IF(MOD(DATEDIFF(sc.schedule_date, @today) + 7 + p.pid, 5) >= 2,
          TIMESTAMP(sc.schedule_date, '09:00:00') + INTERVAL (p.pid * 5 + 18 + p.pid * 6) MINUTE, NULL),
       IF(MOD(DATEDIFF(sc.schedule_date, @today) + 7 + p.pid, 5) = 0,
          TIMESTAMP(DATE_SUB(sc.schedule_date, INTERVAL 1 DAY), '21:30:00'), NULL)
FROM schedules sc
CROSS JOIN (SELECT 1 pid UNION ALL SELECT 2 UNION ALL SELECT 3) p
WHERE sc.schedule_date < @today
ORDER BY sc.schedule_id, p.pid;

-- 歷史看診紀錄與處方 -----------------------------------------------------------------
INSERT INTO medical_records (appt_id, diagnosis, notes, created_at, updated_at)
SELECT a.appt_id,
       ELT(1 + MOD(a.appt_id, 4), '上呼吸道感染', '急性腸胃炎', '過敏性鼻炎', '高血壓追蹤'),
       '多喝水、多休息，症狀未改善請回診',
       a.completed_at, a.completed_at
FROM appointments a
WHERE a.status = 'completed';

INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price)
SELECT r.record_id, m.medicine_id, '一天三次，飯後服用', 3, m.price
FROM medical_records r
JOIN medicines m ON m.medicine_id = 1 + MOD(r.record_id, 7);

INSERT INTO prescriptions (record_id, medicine_id, dosage, days, unit_price)
SELECT r.record_id, m.medicine_id, '睡前一次', 5, m.price
FROM medical_records r
JOIN medicines m ON m.medicine_id = 1 + MOD(r.record_id + 3, 7)
WHERE MOD(r.record_id, 2) = 0;

-- 歷史繳費：掛號費 150 + Σ(unit_price × days)，全部已繳 ---------------------------------
INSERT INTO payments (appt_id, amount, method, status, paid_at)
SELECT r.appt_id,
       150 + COALESCE((SELECT SUM(p.unit_price * p.days) FROM prescriptions p WHERE p.record_id = r.record_id), 0),
       ELT(1 + MOD(r.appt_id, 3), 'cash', 'card', 'mobile'),
       'paid',
       a.completed_at + INTERVAL 5 MINUTE
FROM medical_records r
JOIN appointments a ON a.appt_id = r.appt_id;

-- 過去門診的叫號狀態快取 --------------------------------------------------------------
INSERT INTO queue_status (schedule_id, current_no, updated_at)
SELECT schedule_id, MAX(queue_no), MAX(called_at)
FROM appointments
WHERE called_at IS NOT NULL
GROUP BY schedule_id;

-- 今天的示範掛號：張志明醫師（家醫科）今天三診，各已有 陳小華、林大同 兩位預約 ----------------
INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source, created_at)
SELECT p.pid - 1, sc.schedule_id, p.pid - 2, 'booked', IF(p.pid = 3, 'counter', 'online'),
       TIMESTAMP(DATE_SUB(@today, INTERVAL 1 DAY), '19:00:00')
FROM schedules sc
CROSS JOIN (SELECT 3 pid UNION ALL SELECT 4) p
WHERE sc.schedule_date = @today AND sc.doctor_id = 1
ORDER BY sc.schedule_id, p.pid;

-- 王小明明天有一筆內科早診的預約（可示範自行取消）------------------------------------------
INSERT INTO appointments (patient_id, schedule_id, queue_no, status, source, created_at)
SELECT 1, sc.schedule_id, 1, 'booked', 'online', NOW()
FROM schedules sc
WHERE sc.schedule_date = DATE_ADD(@today, INTERVAL 1 DAY) AND sc.doctor_id = 2 AND sc.session_period = 'morning';

INSERT INTO notifications (user_id, message) VALUES
  (7, '歡迎使用診所線上掛號系統！掛號後可在「候診進度」查看目前叫號。');
