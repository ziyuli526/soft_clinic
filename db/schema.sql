-- 診所線上掛號與候診系統：建表 SQL（MariaDB 10.6 以上）
-- 欄位與約束以計劃書第 4 章為準；改這個檔案時要同步更新 docs/spec.md 與 ERD。
-- 執行：python backend/scripts/reset_db.py（會先刪除再重建資料庫）

SET NAMES utf8mb4;
SET time_zone = '+08:00';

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
