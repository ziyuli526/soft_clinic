# 規格（由專案計劃書擷取）

> repo 裡的規格以這份為準。改 API 或資料表時，先改這份並發 PR，再改程式。
> 章節編號沿用計劃書：3.1 畫面、3.2 後端模組、4 資料表、5.1 關聯、6 API。
> 與計劃書不同之處記在文末「實作調整」。ERD 圖：[ERD.png](ERD.png)，原始檔 `db/clinic_registration.architect`。

## 3.1 前端需求

前端分成病患端與後台兩套版型。病患端是手機直向的 RWD 網頁，以逐步操作完成掛號，底部導覽切換首頁、我的掛號與候診進度。櫃檯、醫師、管理員共用桌面後台版型：左側導覽列，上方顯示登入者，中間是工作區。登入後依回應的 role 導向對應介面。




### 畫面清單


| **角色** | **畫面** | **內容與操作** | **使用的 API** |
|----|----|----|----|
| 共通 | 登入 | email、密碼；登入後依 role 導向對應介面 | POST /auth/login |
|  | 修改密碼 | 舊密碼、新密碼；病患在個人資料頁，後台在上方登入者選單 | PUT /auth/password |
|  | 候診室叫號看板 | 公開頁面 /board，給候診室大螢幕使用：今天未結束各診的目前號碼與候診人數，每 5 秒更新；有新叫號時醒目提示，按「開啟語音叫號」後以瀏覽器語音念出號碼與診間 | GET /queue/today、GET /health |
| 病患 | 註冊 | 姓名、email、密碼、電話、身分證號、生日、性別；成功後導向登入頁 | POST /auth/register |
|  | 首頁 | 問候、功能卡片（門診掛號、我的掛號、候診進度）、最近一筆掛號 | GET /auth/me、GET /appointments |
|  | 門診查詢 | 依科別、醫師、日期篩選，列出門診時段與剩餘名額 | GET /departments、GET /doctors、GET /schedules |
|  | 掛號確認 | 顯示門診與本人資料，送出掛號 | GET /profile、POST /appointments |
|  | 掛號結果 | 顯示號碼與門診資訊，可前往候診進度 | POST /appointments 的回應 |
|  | 候診進度 | 目前叫號、本人號碼、前方人數、預估候診時間；每 15 秒重新查詢 | GET /appointments/{id} |
|  | 我的掛號 | 掛號紀錄與狀態；已預約的掛號可取消 | GET /appointments、PUT /appointments/{id}/cancel |
|  | 就診紀錄 | 診斷、醫囑與處方 | GET /records\[/{id}\] |
|  | 通知 | 通知列表、標記已讀 | GET /notifications、PUT /notifications/{id}/read |
|  | 個人資料 | 基本資料、修改密碼 | GET / PUT /profile、PUT /auth/password |
| 櫃檯 | 櫃檯首頁 | 今日各診的掛號、已報到人數與合計；開啟叫號看板（另開分頁） | GET /staff/schedules?date= |
|  | 掛號名單 | 依門診、日期、狀態查詢；代為取消 | GET /staff/appointments、PUT /staff/appointments/{id}/cancel |
|  | 現場掛號 | 以身分證號、電話、姓名查詢病患，查無則現場建檔；選門診後送出 | GET / POST /staff/patients、GET /schedules、POST /staff/appointments |
|  | 報到管理 | 當日掛號清單；報到、過號補報到、標記未到診 | GET /staff/appointments、PUT /staff/appointments/{id}/check-in、PUT /staff/appointments/{id}/no-show |
|  | 收費管理 | 待繳清單、應收金額；選擇付款方式後收費 | GET / PUT /staff/payments |
| 醫師 | 醫師首頁 | 今日門診、候診人數、目前叫號 | GET /staff/my-schedules、GET /queue/{schedule_id} |
|  | 候診與叫號 | 候診名單；叫下一號、標記未到診 | GET /staff/appointments、POST /staff/queue/{schedule_id}/next、PUT /staff/appointments/{id}/no-show |
|  | 看診處理 | 目前病患（叫號即進入看診中）；標記看診完成 | PUT /staff/appointments/{id}/complete |
|  | 看診紀錄與處方 | 診斷、醫囑、處方明細；查詢病患過往病歷 | POST / PUT /staff/records、GET /staff/records?patient_id=、GET /staff/medicines |
| 管理員 | 管理員首頁 | 今日掛號量、各科掛號量 | GET /staff/dashboard?from=&to=（皆為今天） |
|  | 統計報表 | 依期間檢視掛號量、取消率、線上與現場比例、平均候診時間 | GET /staff/dashboard |
|  | 科別與醫師管理 | 科別、醫師的新增與修改；新增醫師時一併建立帳號；科別仍有醫師時不能刪除 | GET /departments、POST / PUT / DELETE /staff/departments、GET / POST / PUT /staff/doctors |
|  | 門診排班管理 | 建立排班、調整名額、停診；從未被掛號的排班才能刪除 | GET / POST / PUT / DELETE /staff/schedules |
|  | 帳號管理 | 帳號列表；建立櫃檯與管理員帳號、調整角色、停用 | GET / POST / PUT /staff/users |
|  | 藥品管理 | 藥品主檔的新增、修改與停用 | GET / POST / PUT /staff/medicines |

### 互動規範

- 狀態標籤使用 4.2 的中文名稱（已預約、已報到、看診中、看診完成、已取消、未到診；待繳、已繳），所有角色畫面同一樣式，並以文字標示，不只用顏色區分。

- 登入後把權杖存在前端，每次呼叫 API 時放進 Authorization 標頭；導覽選單依 role 顯示。

- 錯誤訊息依回應的 code 對應中文提示（見 6.2）：UNAUTHORIZED 導回登入頁，INVALID_CREDENTIALS 顯示帳號或密碼錯誤，ACCOUNT_DISABLED 顯示帳號已停用。

- 請求送出期間停用主要按鈕；查詢時顯示載入中，沒有資料時顯示空狀態。

- 取消掛號、停診、標記未到診、標記看診完成前顯示確認視窗。

- 候診進度與候診名單每 15 秒自動重新查詢。

- 支援 Chrome、Edge 最新版；病患端在手機寬度（約 400px）可正常操作；後台表格在窄螢幕可水平捲動。

## 3.2 後端模組

後端分成四層，對應圖 7-1：app.py 是單一入口，把請求交給 routes/ 的六組路由；路由先經過認證授權，再呼叫 services/ 的業務邏輯，最後由 db.py 存取資料庫。櫃檯、醫師、管理員的端點都以 /staff 開頭。

| **層** | **檔案** | **元件** | **職責** |
|----|----|----|----|
| 入口 | app.py | create_app()、api_error() | 建立 Flask 應用、註冊路由；統一回傳 {code, message}；未捕捉的例外轉為 500，資料庫唯一約束衝突轉為對應的 409 |
| 路由 | routes/ | auth、public、patient、counter、doctor、admin | 解析參數與 page_params()（預設每頁 20 筆），呼叫下層，組出 JSON 回應 |
| 認證授權 | auth.py | issue_token() / decode_token() | 簽發與驗證權杖（HS256，只含 user_id 與到期時間） |
|  |  | require_auth() | 驗證權杖，每次從資料庫重讀角色與 is_active；停用帳號回 403 ACCOUNT_DISABLED |
|  |  | require_role()、assert_owner() | 角色授權；擁有權檢查鏈見 6.4 |
| 業務邏輯 | services/ | APPT_TRANSITIONS、transition() | 狀態轉換表（見 6.5），以條件式 UPDATE 執行轉換 |
|  |  | book_appointment() | 線上與現場掛號共用；在交易內鎖定門診後檢查並給號（見 6.6） |
|  |  | call_next() | 叫下一號，更新 called_at 與 queue_status（見 6.6） |
|  |  | close_schedule()、update_schedule() | 停診時批次取消掛號；修改排班時檢查名額與鎖定欄位 |
|  |  | remaining_quota()、calc_payment() | 剩餘名額 = quota − 未取消掛號數；應收金額 = 掛號費 + 處方藥費 |
| 資料存取 | db.py | load_config()、get_conn()、transaction() | 讀取 db.ini；每條連線設定 utf8mb4 與台灣時區；交易包裝，成功 commit、失敗 rollback |

# 4. 資料庫資料表

資料庫名稱為 clinic，共 12 張資料表。

## 4.1 資料表總覽

| **\#** | **資料表** | **中文名稱** | **用途** |
|----|----|----|----|
| 1 | users | 帳號 | 所有角色共用的登入帳號；角色以 role 區分。 |
| 2 | departments | 科別 | 診所開設的科別。 |
| 3 | doctors | 醫師 | 醫師的專業資料，與 users 一對一。 |
| 4 | schedules | 門診時段 | 某醫師某天某時段的一診；同醫師同日同時段不可重複。 |
| 5 | queue_status | 叫號狀態 | 每診目前叫到幾號，與 schedules 一對一；是叫號結果的快取，由叫號時建立或更新。 |
| 6 | patient_profiles | 病患資料 | 病患的基本資料，與 users 一對一。 |
| 7 | appointments | 掛號 | 一筆掛號；status 只記看診進度，付款另記於 payments。 |
| 8 | payments | 繳費 | 每筆掛號至多一筆繳費紀錄。 |
| 9 | medical_records | 看診紀錄 | 每筆掛號至多一筆看診紀錄。 |
| 10 | medicines | 藥品 | 藥品主檔。 |
| 11 | prescriptions | 處方明細 | 看診紀錄與藥品的多對多中介表；同一張處方同一種藥只列一次。 |
| 12 | notifications | 通知 | 系統發給使用者的通知，例如快輪到你了。 |

## 4.2 欄位值定義

下列欄位以 VARCHAR 儲存代碼，可用的值以本表為準；資料庫以 CHECK 約束限制（見 4.5），後端寫入前也會先檢查。

| **欄位** | **可用值** |
|----|----|
| users.role | patient 病患、counter 櫃檯、doctor 醫師、admin 管理員 |
| patient_profiles.gender | male 男、female 女、other 其他、unspecified 不透露 |
| schedules.session_period | morning 早診 09:00–12:00、afternoon 午診 14:00–17:00、evening 晚診 18:00–21:00；過了結束時間即為門診已結束 |
| appointments.status | booked 已預約、checked_in 已報到、in_consultation 看診中、completed 看診完成、cancelled 已取消、no_show 未到診 |
| appointments.source | online 線上掛號、counter 現場掛號 |
| payments.status | unpaid 待繳、paid 已繳 |
| payments.method | cash 現金、card 信用卡、mobile 行動支付 |

## 4.3 各資料表欄位

### 4.3.1 users（帳號）

所有角色共用的登入帳號；角色以 role 區分。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| user_id | INT UNSIGNED | PK | 否 | 自動遞增 | 帳號編號 |
| name | VARCHAR(100) |  | 否 |  | 姓名 |
| email | VARCHAR(191) | UQ | 是 | NULL | 登入帳號；現場建檔的病患可不填 |
| password_hash | VARCHAR(255) |  | 是 | NULL | bcrypt 雜湊；NULL 表示此帳號不能登入（現場建檔） |
| role | VARCHAR(20) |  | 否 | 'patient' | patient / counter / doctor / admin |
| phone | VARCHAR(20) | IDX | 是 | NULL | 聯絡電話 |
| is_active | TINYINT UNSIGNED |  | 否 | 1 | 1 啟用、0 停用 |
| created_at | DATETIME |  | 否 | CURRENT_TIMESTAMP | 建立時間 |

### 4.3.2 departments（科別）

診所開設的科別。

| **欄位**    | **型別**     | **鍵** | **可空** | **預設** | **說明** |
|-------------|--------------|--------|----------|----------|----------|
| dept_id     | INT UNSIGNED | PK     | 否       | 自動遞增 | 科別編號 |
| name        | VARCHAR(100) | UQ     | 否       |          | 科別名稱 |
| description | TEXT         |        | 是       | NULL     | 科別介紹 |

### 4.3.3 doctors（醫師）

醫師的專業資料，與 users 一對一。

| **欄位**  | **型別**     | **鍵**  | **可空** | **預設** | **說明**              |
|-----------|--------------|---------|----------|----------|-----------------------|
| doctor_id | INT UNSIGNED | PK      | 否       | 自動遞增 | 醫師編號              |
| user_id   | INT UNSIGNED | FK, UQ  | 否       |          | → users.user_id       |
| dept_id   | INT UNSIGNED | FK, IDX | 否       |          | → departments.dept_id |
| title     | VARCHAR(100) |         | 是       | NULL     | 職稱，例如主治醫師    |

### 4.3.4 schedules（門診時段）

某醫師某天某時段的一診；同醫師同日同時段不可重複。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| schedule_id | INT UNSIGNED | PK | 否 | 自動遞增 | 門診編號 |
| doctor_id | INT UNSIGNED | FK | 否 |  | → doctors.doctor_id |
| schedule_date | DATE |  | 否 |  | 看診日期 |
| session_period | VARCHAR(20) |  | 否 |  | morning / afternoon / evening |
| quota | SMALLINT UNSIGNED |  | 否 |  | 名額上限 |
| is_active | TINYINT UNSIGNED |  | 否 | 1 | 0 表示停診 |

### 4.3.5 queue_status（叫號狀態）

每診目前叫到幾號，與 schedules 一對一；是叫號結果的快取，由叫號時建立或更新。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| schedule_id | INT UNSIGNED | PK, FK | 否 |  | → schedules.schedule_id |
| current_no | INT UNSIGNED |  | 是 | NULL | 目前號碼；尚未開診為 NULL |
| updated_at | DATETIME |  | 否 | CURRENT_TIMESTAMP ON UPDATE | 最後叫號時間 |

### 4.3.6 patient_profiles（病患資料）

病患的基本資料，與 users 一對一。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| patient_id | INT UNSIGNED | PK | 否 | 自動遞增 | 病患資料編號 |
| user_id | INT UNSIGNED | FK, UQ | 否 |  | → users.user_id |
| id_number | VARCHAR(20) | UQ | 是 | NULL | 身分證號；櫃檯查詢與帳號綁定用 |
| birthday | DATE |  | 是 | NULL | 生日 |
| gender | VARCHAR(20) |  | 是 | NULL | male / female / other / unspecified |
| emergency_contact | VARCHAR(100) |  | 是 | NULL | 緊急聯絡人 |
| emergency_phone | VARCHAR(20) |  | 是 | NULL | 緊急聯絡電話 |

### 4.3.7 appointments（掛號）

一筆掛號；status 只記看診進度，付款另記於 payments。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| appt_id | INT UNSIGNED | PK | 否 | 自動遞增 | 掛號編號 |
| patient_id | INT UNSIGNED | FK, IDX | 否 |  | → patient_profiles.patient_id |
| schedule_id | INT UNSIGNED | FK | 否 |  | → schedules.schedule_id |
| queue_no | INT UNSIGNED |  | 否 |  | 看診號碼；同一診內唯一 |
| status | VARCHAR(20) |  | 否 | 'booked' | 見 4.2 掛號狀態 |
| source | VARCHAR(20) |  | 否 | 'online' | online 線上、counter 現場 |
| created_at | DATETIME |  | 否 | CURRENT_TIMESTAMP | 掛號時間 |
| checked_in_at | DATETIME |  | 是 | NULL | 報到時間 |
| called_at | DATETIME |  | 是 | NULL | 叫號時間 |
| completed_at | DATETIME |  | 是 | NULL | 看診完成時間 |
| cancelled_at | DATETIME |  | 是 | NULL | 取消時間 |

### 4.3.8 payments（繳費）

每筆掛號至多一筆繳費紀錄。

| **欄位**   | **型別**      | **鍵** | **可空** | **預設** | **說明**               |
|------------|---------------|--------|----------|----------|------------------------|
| payment_id | INT UNSIGNED  | PK     | 否       | 自動遞增 | 繳費編號               |
| appt_id    | INT UNSIGNED  | FK, UQ | 否       |          | → appointments.appt_id |
| amount     | DECIMAL(10,2) |        | 否       |          | 應收金額               |
| method     | VARCHAR(20)   |        | 是       | NULL     | cash / card / mobile   |
| status     | VARCHAR(20)   | IDX    | 否       | 'unpaid' | unpaid / paid          |
| paid_at    | DATETIME      |        | 是       | NULL     | 收費時間               |

### 4.3.9 medical_records（看診紀錄）

每筆掛號至多一筆看診紀錄。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| record_id | INT UNSIGNED | PK | 否 | 自動遞增 | 紀錄編號 |
| appt_id | INT UNSIGNED | FK, UQ | 否 |  | → appointments.appt_id |
| diagnosis | TEXT |  | 否 |  | 診斷 |
| notes | TEXT |  | 是 | NULL | 醫囑與備註 |
| created_at | DATETIME |  | 否 | CURRENT_TIMESTAMP | 建立時間 |
| updated_at | DATETIME |  | 否 | CURRENT_TIMESTAMP ON UPDATE | 最後修改時間 |

### 4.3.10 medicines（藥品）

藥品主檔。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| medicine_id | INT UNSIGNED | PK | 否 | 自動遞增 | 藥品編號 |
| name | VARCHAR(150) | UQ | 否 |  | 藥品名稱 |
| unit | VARCHAR(20) |  | 否 |  | 單位，例如錠、包 |
| price | DECIMAL(10,2) |  | 否 | 0.00 | 每日劑量單價 |
| is_active | TINYINT UNSIGNED |  | 否 | 1 | 1 使用中、0 停用（停用後不能再開立） |

### 4.3.11 prescriptions（處方明細）

看診紀錄與藥品的多對多中介表；同一張處方同一種藥只列一次。

| **欄位** | **型別** | **鍵** | **可空** | **預設** | **說明** |
|----|----|----|----|----|----|
| record_id | INT UNSIGNED | PK, FK | 否 |  | → medical_records.record_id |
| medicine_id | INT UNSIGNED | PK, FK, IDX | 否 |  | → medicines.medicine_id |
| dosage | VARCHAR(255) |  | 否 |  | 用法用量 |
| days | SMALLINT UNSIGNED |  | 否 |  | 天數 |
| unit_price | DECIMAL(10,2) |  | 否 |  | 開立當下的每日劑量單價，供計費與對帳 |

### 4.3.12 notifications（通知）

系統發給使用者的通知，例如快輪到你了。

| **欄位**   | **型別**         | **鍵** | **可空** | **預設**          | **說明**        |
|------------|------------------|--------|----------|-------------------|-----------------|
| notif_id   | INT UNSIGNED     | PK     | 否       | 自動遞增          | 通知編號        |
| user_id    | INT UNSIGNED     | FK     | 否       |                   | → users.user_id |
| message    | TEXT             |        | 否       |                   | 通知內容        |
| is_read    | TINYINT UNSIGNED |        | 否       | 0                 | 0 未讀、1 已讀  |
| created_at | DATETIME         |        | 否       | CURRENT_TIMESTAMP | 建立時間        |

## 4.4 鍵與索引

所有外鍵統一以 fk\_\<子表\>\_\<欄位\> 命名，刪除與更新規則一律 RESTRICT：有子資料的父資料不能刪除。下表列出主鍵以外的唯一鍵與索引，共 18 個。

| **名稱** | **資料表（欄位）** | **類型** | **目的** |
|----|----|----|----|
| uq_users_email | users (email) | UNIQUE | email 不可重複；可為 NULL，供沒有 email 的現場病患 |
| idx_users_phone | users (phone) | INDEX | 櫃檯以電話查詢病患 |
| uq_departments_name | departments (name) | UNIQUE | 科別名稱不可重複 |
| uq_doctors_user | doctors (user_id) | UNIQUE | 一個帳號最多對應一位醫師 |
| idx_doctors_dept | doctors (dept_id) | INDEX | 依科別查醫師 |
| uq_schedules_doctor_date_session | schedules (doctor_id, schedule_date, session_period) | UNIQUE | 同一醫師同日同時段不可重複排班（SCHEDULE_CONFLICT） |
| idx_schedules_date_session | schedules (schedule_date, session_period) | INDEX | 依日期查門診 |
| uq_patient_profiles_user | patient_profiles (user_id) | UNIQUE | 一個帳號最多一份病患資料 |
| uq_patient_profiles_id_number | patient_profiles (id_number) | UNIQUE | 同一身分證號只能建檔一次 |
| uq_appointments_schedule_queue | appointments (schedule_id, queue_no) | UNIQUE | 同一診內號碼不可重複 |
| idx_appointments_schedule_status | appointments (schedule_id, status, queue_no) | INDEX | 候診名單與叫號查詢 |
| idx_appointments_patient | appointments (patient_id) | INDEX | 病患查自己的掛號、檢查重複掛號 |
| uq_payments_appt | payments (appt_id) | UNIQUE | 每筆掛號至多一筆繳費 |
| idx_payments_status | payments (status) | INDEX | 櫃檯的待繳清單 |
| uq_medical_records_appt | medical_records (appt_id) | UNIQUE | 每筆掛號至多一筆看診紀錄（RECORD_EXISTS） |
| uq_medicines_name | medicines (name) | UNIQUE | 藥品名稱不可重複 |
| idx_prescriptions_medicine | prescriptions (medicine_id) | INDEX | 依藥品查處方、外鍵查詢 |
| idx_notifications_user_read_created | notifications (user_id, is_read, created_at) | INDEX | 查詢未讀通知 |

## 4.5 CHECK 約束

SQL Power Architect 不產生 CHECK 約束，建表 SQL 產出後再以 ALTER TABLE … ADD CONSTRAINT 補上。

| **名稱** | **資料表** | **條件** |
|----|----|----|
| chk_users_role | users | role IN ('patient','counter','doctor','admin') |
| chk_patient_profiles_gender | patient_profiles | gender IS NULL OR gender IN ('male','female','other','unspecified') |
| chk_schedules_session | schedules | session_period IN ('morning','afternoon','evening') |
| chk_schedules_quota | schedules | quota \> 0 |
| chk_appointments_status | appointments | status IN ('booked','checked_in','in_consultation','completed','cancelled','no_show') |
| chk_appointments_source | appointments | source IN ('online','counter') |
| chk_payments_status | payments | status IN ('unpaid','paid') |
| chk_payments_paid | payments | status = 'unpaid' OR (paid_at IS NOT NULL AND method IS NOT NULL) |
| chk_payments_amount | payments | amount \>= 0 |
| chk_medicines_price | medicines | price \>= 0 |
| chk_prescriptions_days | prescriptions | days \> 0 AND unit_price \>= 0 |

## 4.6 由後端維護的規則

下列規則由後端在交易內檢查：

- **重複掛號**：同一病患在同一門診已有未取消的掛號就拒絕（DUPLICATE_BOOKING）；取消後可重新掛號。

- **名額與給號**：鎖定門診後，未取消的掛號數達到 quota 就拒絕（SCHEDULE_FULL）；否則取 MAX(queue_no) + 1。詳細步驟見 6.6。

- **修改排班**：quota 不能小於未取消的掛號數（QUOTA_BELOW_BOOKED）；已有未取消掛號的門診，不能改醫師、日期或時段（SCHEDULE_LOCKED）；門診只要有過任何掛號就不能刪除（IN_USE），只能停診。

- **停診**：把 is_active 改為 0 時，同一交易內把該診 booked、checked_in 的掛號改為 cancelled，並通知受影響的病患。

- **queue_status 是快取**：current_no 等於該診最近一次叫號的 queue_no；第一次叫號時以 INSERT … ON DUPLICATE KEY UPDATE 建立。

- **收費金額**：藥費 = Σ(unit_price × days)，medicines.price 定義為每日劑量單價，開立時複製到 prescriptions.unit_price。payments 仍為 unpaid 時修改處方，會重算金額；已繳費後就不能再修改處方（ALREADY_PAID）。

- **看診紀錄**：只有 in_consultation 或 completed 的掛號可以建立看診紀錄，其他狀態回 INVALID_STATUS；每筆掛號最多一筆。

- **停用藥品**：is_active = 0 的藥品不能開立，回 VALIDATION_ERROR。

- **現場建檔與帳號綁定**：櫃檯建檔時 email 與 password_hash 可為 NULL（不能登入），身分證號與生日必填。之後病患用同一身分證號註冊時，若該筆尚未綁定 email，且填寫的生日與建檔資料相符，就綁定到既有帳號；生日不符回 ID_NUMBER_EXISTS。

## 4.7 初始資料與連線設定

- 初始資料 SQL 建立第一個 admin 帳號（密碼以 bcrypt 雜湊寫入）、科別與示範醫師、未來一週的排班；演示當天排早、午、晚三診，涵蓋演示時段。

- 每條資料庫連線建立後執行 SET NAMES utf8mb4 與 SET time_zone = '+08:00'。

- RDS 參數群組設定 time_zone = Asia/Taipei、character_set_server = utf8mb4。

- medical_records.updated_at、queue_status.updated_at 設為 DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP，修改時自動更新。

## 5.1 關聯說明

| **父表** | **子表** | **基數** | **外鍵名稱** | **說明** |
|----|----|----|----|----|
| departments | doctors | 1 : 0..N | fk_doctors_dept | 一個科別有多位醫師 |
| users | doctors | 1 : 0..1 | fk_doctors_user | 醫師帳號對應一筆醫師資料 |
| doctors | schedules | 1 : 0..N | fk_schedules_doctor | 一位醫師有多個門診時段 |
| schedules | queue_status | 1 : 0..1 | fk_queue_status_schedule | 每診至多一筆叫號狀態，第一次叫號時建立 |
| schedules | appointments | 1 : 0..N | fk_appointments_schedule | 一個門診有多筆掛號 |
| users | patient_profiles | 1 : 0..1 | fk_patient_profiles_user | 病患帳號對應一份基本資料 |
| patient_profiles | appointments | 1 : 0..N | fk_appointments_patient | 一位病患可有多筆掛號；只有病患（有 patient_profiles）才能掛號 |
| users | notifications | 1 : 0..N | fk_notifications_user | 一個帳號可收到多則通知 |
| appointments | payments | 1 : 0..1 | fk_payments_appt | 每筆掛號至多一筆繳費 |
| appointments | medical_records | 1 : 0..1 | fk_medical_records_appt | 每筆掛號至多一筆看診紀錄 |
| medical_records | prescriptions | 1 : 0..N | fk_prescriptions_record | 一筆看診紀錄可開多項藥品 |
| medicines | prescriptions | 1 : 0..N | fk_prescriptions_medicine | 一種藥品可出現在多張處方 |

prescriptions 是 medical_records 與 medicines 的多對多中介表，以 (record_id, medicine_id) 為複合主鍵；同一張處方的同一種藥只列一次，用法寫在 dosage。

# 6. API 規格書

API 以資源名稱為路徑；無前綴的端點給病患與公開查詢，/staff/ 前綴的端點給後台，再依角色與資料範圍限制。

## 6.1 通則

| **項目** | **規定** |
|----|----|
| Base URL | 正式環境 https://\<API Gateway 網域\>/api；本機開發 http://localhost:5000/api |
| 資料格式 | 請求與回應一律為 JSON（Content-Type: application/json; charset=utf-8） |
| 認證方式 | 登入後取得權杖，之後需登入的請求都在標頭加上 Authorization: Bearer \<token\>。權杖只含 user_id 與到期時間，有效 7 天；登出時由前端刪除權杖。 |
| HTTP 方法 | GET 查詢；POST 新增資源，或每次呼叫結果都不同的動作（叫號）；PUT 修改資源或狀態轉換；DELETE 刪除。 |
| 身分來源 | 病患的 patient_id 一律由權杖推得，不採用前端傳入的值；金額一律由後端計算。 |
| 角色值 | patient（病患）、counter（櫃檯）、doctor（醫師）、admin（管理員） |
| 時間格式 | 日期 YYYY-MM-DD；時間 YYYY-MM-DD HH:MM:SS，台灣時間（連線設定 time_zone = '+08:00'） |
| 金額格式 | 以字串回傳兩位小數，例如 "150.00" |
| 列表回應 | {"data": \[...\], "total": n}；後台列表可帶 page、per_page 分頁 |
| 錯誤回應 | {"code": "錯誤代碼", "message": "中文說明"}；前端以 code 判斷，不比對中文訊息 |

## 6.2 HTTP 狀態碼與錯誤代碼

| **狀態碼** | **code** | **使用時機** |
|----|----|----|
| 200 / 201 | — | 成功；201 用於新增資源 |
| 400 | VALIDATION_ERROR | 欄位缺漏、格式錯誤、數值超出範圍、代碼不在 4.2 的可用值內 |
| 401 | UNAUTHORIZED | 未帶權杖、權杖無效或過期 |
| 401 | INVALID_CREDENTIALS | 登入帳號或密碼錯誤，或帳號沒有設定密碼 |
| 403 | FORBIDDEN | 角色不符、存取不屬於自己的資料（見 6.4），或管理員修改自己的角色與停用狀態 |
| 403 | ACCOUNT_DISABLED | 帳號已被管理員停用 |
| 404 | NOT_FOUND | 資源不存在 |
| 405 | METHOD_NOT_ALLOWED | 端點不支援此 HTTP 方法 |
| 409 | EMAIL_EXISTS | email 已被使用 |
| 409 | ID_NUMBER_EXISTS | 身分證號已綁定其他帳號，或與建檔資料的生日不符 |
| 409 | SCHEDULE_FULL | 門診名額已滿 |
| 409 | SCHEDULE_CLOSED | 門診已停診或已結束 |
| 409 | SCHEDULE_NOT_ENDED | 門診尚未結束，不能把未報到的掛號標記為未到診 |
| 409 | NOT_TODAY | 報到或叫號的門診不是今天 |
| 409 | CANCEL_DEADLINE_PASSED | 病患自行取消已超過期限（門診日前一天 23:59） |
| 409 | DUPLICATE_BOOKING | 同一病患在同一門診已有未取消的掛號 |
| 409 | INVALID_STATUS | 掛號或繳費目前的狀態不允許此操作（見 6.5） |
| 409 | CONSULTATION_IN_PROGRESS | 醫師尚有看診中的病患，不能叫下一號 |
| 409 | QUEUE_EMPTY | 已報到的候診名單為空，無號可叫 |
| 409 | SCHEDULE_CONFLICT | 同一醫師同一天同一時段重複排班 |
| 409 | QUOTA_BELOW_BOOKED | 修改後的名額小於未取消的掛號數 |
| 409 | SCHEDULE_LOCKED | 門診已有未取消的掛號，不能修改醫師、日期或時段 |
| 409 | IN_USE | 仍有關聯資料，不能刪除（例如門診有過掛號，請改為停診；科別仍有醫師） |
| 409 | RECORD_EXISTS | 此掛號已有看診紀錄，請改用 PUT 修改 |
| 409 | ALREADY_PAID | 已繳費，不能再收費或修改處方 |
| 429 | TOO_MANY_ATTEMPTS | 登入、綁定現場建檔資料或輸入舊密碼失敗次數過多，暫時鎖定（見 6.9） |
| 500 | SERVER_ERROR | 伺服器內部錯誤；交易全部回滾 |

資料庫唯一約束衝突時，後端轉為對應的 409，例如 uq_users_email 衝突回 EMAIL_EXISTS、uq_schedules_doctor_date_session 衝突回 SCHEDULE_CONFLICT。

## 6.3 端點

| **方法** | **端點** | **權限** | **說明** |
|----|----|----|----|
| POST | /auth/register | 公開 | 病患註冊並建立 patient_profiles；身分證號已建檔且未綁定時，改為綁定既有帳號 |
| POST | /auth/login | 公開 | 登入，回傳權杖與角色 |
| GET | /auth/me | 登入 | 取得自己的帳號資料 |
| PUT | /auth/password | 登入 | 修改密碼（需舊密碼） |
| GET | /departments | 公開 | 科別列表 |
| GET | /doctors | 公開 | 醫師列表（可依科別篩選） |
| GET | /schedules | 公開 | 查開放中、未結束的門診與剩餘名額 |
| GET | /queue/today | 公開 | 今天未結束各診的目前叫號（叫號看板） |
| GET | /queue/{schedule_id} | 公開 | 某診目前叫號與候診人數 |
| POST | /appointments | patient | 線上掛號，後端給號 |
| GET | /appointments | patient | 自己的掛號紀錄 |
| GET | /appointments/{id} | patient | 單筆掛號詳情、目前叫號與前方人數 |
| PUT | /appointments/{id}/cancel | patient | 取消掛號（限 booked，門診日前一天 23:59 前） |
| GET / PUT | /profile | patient | 查詢／修改基本資料（含姓名、電話；email 與身分證號不能自行修改） |
| GET | /staff/appointments | counter、doctor | 掛號名單（依門診、日期、狀態篩選；醫師限自己的門診） |
| POST | /staff/appointments | counter | 現場掛號（source = counter） |
| PUT | /staff/appointments/{id}/check-in | counter | 報到；未到診者補報到（限當日門診） |
| PUT | /staff/appointments/{id}/cancel | counter | 代為取消（電話或現場），不受取消期限限制 |
| PUT | /staff/appointments/{id}/no-show | counter、doctor | 標記未到診 |
| PUT | /staff/appointments/{id}/complete | doctor | 標記看診完成 |
| GET / POST | /staff/patients | counter | 依身分證號、電話、姓名查詢病患；現場建檔（email、密碼可省略） |
| GET | /staff/my-schedules | doctor | 自己的門診時段 |
| POST | /staff/queue/{schedule_id}/next | doctor | 叫下一號（限自己的當日門診） |
| POST / PUT / DELETE | /staff/departments\[/{id}\] | admin | 科別維護 |
| GET / POST / PUT | /staff/doctors\[/{id}\] | admin | 醫師資料維護；新增醫師時一併建立 doctor 帳號 |
| GET | /staff/schedules | counter、admin | 排班列表（依日期、醫師篩選），含已結束與停診的門診，以及各診掛號、報到人數 |
| POST / PUT / DELETE | /staff/schedules\[/{id}\] | admin | 排班維護；PUT is_active = 0 即停診 |
| GET / POST / PUT | /staff/users\[/{id}\] | admin | 帳號列表；建立 counter／admin 帳號；調整角色（限 counter、admin）與停用 |
| GET | /staff/records?patient_id= | doctor | 病患過往病歷（限曾在自己門診掛號的病患） |
| POST / PUT | /staff/records\[/{id}\] | doctor | 看診紀錄與處方 |
| GET | /records\[/{id}\] | patient | 自己的就診紀錄與處方 |
| GET / POST / PUT | /staff/medicines\[/{id}\] | admin（讀取含 doctor） | 藥品主檔；以 is_active 停用 |
| GET / PUT | /staff/payments\[/{id}\] | counter | 待繳清單／收費 |
| GET / PUT | /notifications\[/{id}/read\] | 登入 | 通知列表、標記已讀 |
| GET | /staff/dashboard | admin | 統計報表：掛號量、取消率、線上與現場比例、平均候診時間 |

## 6.4 權限與資料範圍

角色檢查之外，每個端點還要檢查資料是否屬於呼叫者。檢查不通過一律回 403 FORBIDDEN。

| **角色** | **可存取的資料** | **檢查方式** |
|----|----|----|
| patient | 自己的帳號、病患資料、掛號、就診紀錄 | 由權杖的 user_id 查出自己的 patient_id；掛號比對 appointments.patient_id；就診紀錄沿 record → appointment → patient_id 比對；通知比對 notifications.user_id（所有角色相同） |
| doctor | 自己門診的掛號、候診名單與看診紀錄；藥品主檔（唯讀） | 門診比對 schedules.doctor_id = 自己的 doctor_id；掛號沿 appointment → schedule → doctor；看診紀錄沿 record → appointment → schedule → doctor；查過往病歷時，該病患須曾在自己的門診掛號（已取消的掛號不算） |
| counter | 所有門診的排班、掛號名單、病患資料、繳費 | 不能存取看診紀錄與處方 |
| admin | 科別、醫師、排班、帳號、藥品、統計 | 不能存取看診紀錄內容；不能修改自己的角色或停用自己 |

## 6.5 掛號狀態轉換




每個角色只能推進自己負責的那一步；不在下表中的轉換一律回 409 INVALID_STATUS。所有轉換都寫成 UPDATE appointments SET status = 新狀態 … WHERE appt_id = ? AND status IN (允許的舊狀態)，影響 0 筆就回 INVALID_STATUS。

| **目前狀態** | **→ 新狀態** | **執行角色** | **觸發端點** | **條件與附帶動作** |
|----|----|----|----|----|
| （新增） | booked | patient、counter | POST /appointments、POST /staff/appointments | 給號、扣名額；記錄 source |
| booked | cancelled | patient | PUT /appointments/{id}/cancel | 門診日前一天 23:59 前；寫入 cancelled_at |
| booked | cancelled | counter | PUT /staff/appointments/{id}/cancel | 門診結束前，結束後回 SCHEDULE_CLOSED；寫入 cancelled_at |
| booked、checked_in | cancelled | admin | PUT /staff/schedules/{id}（停診） | 同一交易批次取消，並通知病患 |
| booked | checked_in | counter | PUT /staff/appointments/{id}/check-in | 限當日門診；寫入 checked_in_at |
| booked | no_show | counter | PUT /staff/appointments/{id}/no-show | 門診結束後仍未報到；門診未結束回 SCHEDULE_NOT_ENDED |
| checked_in | in_consultation | doctor | POST /staff/queue/{schedule_id}/next | 寫入 called_at；更新 queue_status |
| checked_in | no_show | counter、doctor | PUT /staff/appointments/{id}/no-show | 報到後離開 |
| in_consultation | no_show | doctor | PUT /staff/appointments/{id}/no-show | 叫號後未進診間，醫師可再叫下一號 |
| in_consultation | completed | doctor | PUT /staff/appointments/{id}/complete | 寫入 completed_at，並建立 unpaid 繳費紀錄 |
| no_show | checked_in | counter | PUT /staff/appointments/{id}/check-in | 過號補報到，限當日門診未結束；保留原號，下一次叫號依號碼優先 |

## 6.6 關鍵流程

### 掛號交易（book_appointment，線上與現場共用）

> 1\. BEGIN；第一個查詢就是 SELECT … FROM schedules WHERE schedule_id = ? FOR UPDATE。
>
> 2\. 門診停診或已結束 → SCHEDULE_CLOSED。
>
> 3\. 同一病患在此診已有未取消的掛號 → DUPLICATE_BOOKING。
>
> 4\. 未取消的掛號數 ≥ quota → SCHEDULE_FULL。
>
> 5\. queue_no = COALESCE(MAX(queue_no), 0) + 1，INSERT appointments，COMMIT。

第 1 步之前不得執行任何查詢；任何一步失敗就 ROLLBACK。

### 叫號（call_next）

> 1\. BEGIN；SELECT … FROM schedules WHERE schedule_id = ? FOR UPDATE。
>
> 2\. 不是自己的門診 → FORBIDDEN；不是今天 → NOT_TODAY。
>
> 3\. 此診已有 in_consultation → CONSULTATION_IN_PROGRESS。
>
> 4\. 取 status = checked_in 中 queue_no 最小的一筆；沒有 → QUEUE_EMPTY。
>
> 5\. 以條件式 UPDATE 改為 in_consultation 並寫入 called_at；INSERT INTO queue_status … ON DUPLICATE KEY UPDATE current_no = ?。
>
> 6\. 通知候診順序第 3 位的病患（號碼大於 current_no、狀態為 booked 或 checked_in 的第 3 筆）；COMMIT。

### 停診與修改排班（update_schedule）

鎖定門診列後檢查：此診有人看診中就不能停診（INVALID_STATUS）；新 quota 小於未取消掛號數 → QUOTA_BELOW_BOOKED；已有未取消掛號而要改醫師、日期或時段 → SCHEDULE_LOCKED。停診時同一交易把 booked、checked_in 的掛號改為 cancelled。

### 收費

看診完成時建立一筆 unpaid 的 payments，金額 = 掛號費（db.ini 設定）+ Σ(unit_price × days)。醫師在 unpaid 期間修改處方，金額會重算。櫃檯呼叫 PUT /staff/payments/{id} 並帶 method，以條件式 UPDATE 從 unpaid 改為 paid、寫入 paid_at；已是 paid → ALREADY_PAID。

## 6.7 核心端點欄位

核心端點的請求與回應欄位如下（? 表示選填）。

| **端點** | **請求** | **成功回應** | **主要錯誤** |
|----|----|----|----|
| POST /auth/register | name, email, password, phone?, id_number?, birthday?, gender?；填 id_number 時 birthday 必填 | 201 {user_id, patient_id} | VALIDATION_ERROR、EMAIL_EXISTS、ID_NUMBER_EXISTS、TOO_MANY_ATTEMPTS |
| POST /auth/login | email, password | 200 {token, role, user: {user_id, name}} | INVALID_CREDENTIALS、ACCOUNT_DISABLED、TOO_MANY_ATTEMPTS |
| GET /auth/me | — | 200 {user_id, name, email, role, phone, patient_id, doctor}；patient_id 只有病患有值，其他角色為 null；doctor 只有醫師有值 {doctor_id, title, department: {dept_id, name}}，其他角色為 null | UNAUTHORIZED |
| PUT /auth/password | old_password, new_password | 200 {message, token}；先前發出的權杖全部失效，前端改用回傳的 token | VALIDATION_ERROR、INVALID_CREDENTIALS、TOO_MANY_ATTEMPTS |
| GET /schedules | 查詢參數 dept_id?, doctor_id?, date?（預設今天起 7 天） | 200 {data: \[{schedule_id, schedule_date, session_period, quota, remaining, doctor: {doctor_id, name, title}, department: {dept_id, name}}\], total} | VALIDATION_ERROR |
| POST /appointments | schedule_id | 201 {appt_id, schedule_id, queue_no, status, created_at} | SCHEDULE_CLOSED、SCHEDULE_FULL、DUPLICATE_BOOKING |
| GET /appointments | 查詢參數 status? | 200 {data: \[{appt_id, queue_no, status, source, created_at, current_no, schedule: {schedule_id, schedule_date, session_period, doctor: {name}, department: {name}}}\], total} | UNAUTHORIZED |
| GET /appointments/{id} | — | 200 {appt_id, queue_no, status, source, created_at, current_no, ahead, estimated_wait_minutes, estimated_call_at, schedule: {schedule_id, schedule_date, session_period, doctor: {name}, department: {name}}}；ahead = 同診號碼比本人小、狀態為 booked 或 checked_in 的人數 | FORBIDDEN、NOT_FOUND |
| PUT /appointments/{id}/cancel | — | 200 {appt_id, status, cancelled_at} | FORBIDDEN、INVALID_STATUS、CANCEL_DEADLINE_PASSED |
| GET /queue/today | — | 200 {data: [{schedule_id, session_period, department: {name}, doctor: {name}, current_no, called_at, waiting}], total} | — |
| GET /queue/{schedule_id} | — | 200 {schedule_id, current_no, waiting}；waiting = 已報到未叫號人數 | NOT_FOUND |
| GET /staff/patients | 查詢參數 id_number?, phone?, name?（至少一項） | 200 {data: \[{patient_id, user_id, name, phone, id_number, birthday}\], total} | VALIDATION_ERROR |
| POST /staff/patients | name, id_number, birthday, phone?, gender? | 201 {patient_id, user_id, name, phone, id_number} | VALIDATION_ERROR、ID_NUMBER_EXISTS |
| POST /staff/appointments | schedule_id, patient_id | 201 同 POST /appointments | 同 POST /appointments、NOT_FOUND |
| GET /staff/appointments | 查詢參數 schedule_id?, date?, status?, page?, per_page? | 200 {data: \[{appt_id, queue_no, status, source, checked_in_at, patient: {patient_id, name, phone}, schedule: {schedule_id, schedule_date, session_period, doctor: {name}, department: {name}}}\], total} | FORBIDDEN |
| PUT /staff/appointments/{id}/check-in | — | 200 {appt_id, status, checked_in_at} | INVALID_STATUS、NOT_TODAY、SCHEDULE_CLOSED |
| POST /staff/queue/{schedule_id}/next | — | 200 {appt_id, queue_no, current_no, patient: {name}} | FORBIDDEN、NOT_TODAY、CONSULTATION_IN_PROGRESS、QUEUE_EMPTY |
| PUT /staff/appointments/{id}/complete | — | 200 {appt_id, status, completed_at} | FORBIDDEN、INVALID_STATUS |
| PUT /staff/appointments/{id}/no-show | — | 200 {appt_id, status} | FORBIDDEN、INVALID_STATUS、SCHEDULE_NOT_ENDED |
| GET /staff/schedules | 查詢參數 date?, doctor_id? | 200 {data: \[{schedule_id, schedule_date, session_period, quota, remaining, is_active, booked_count, checked_in_count, waiting, current_no, doctor: {doctor_id, name, title}, department: {dept_id, name}}\], total}；booked_count = 未取消掛號數，remaining = max(quota − booked_count, 0)，checked_in_count = 未取消且 checked_in_at 不為 NULL 的掛號數，waiting = 已報到未叫號人數，current_no 同 GET /queue/{schedule_id} | FORBIDDEN |
| POST /staff/records | appt_id, diagnosis, notes?, prescriptions: \[{medicine_id, dosage, days}\] | 201 {record_id, appt_id, diagnosis, notes, prescriptions: \[{medicine_id, name, dosage, days, unit_price}\]}；unit_price 由後端帶入藥品目前單價 | INVALID_STATUS、RECORD_EXISTS、VALIDATION_ERROR、FORBIDDEN |
| PUT /staff/records/{id} | diagnosis?, notes?, prescriptions?（整份取代） | 200 同 POST /staff/records | ALREADY_PAID、VALIDATION_ERROR、FORBIDDEN |
| GET /records、GET /staff/records?patient_id= | — | 200 {data: \[{record_id, appt_id, diagnosis, notes, created_at, schedule: {schedule_date, session_period, doctor: {name}, department: {name}}, prescriptions: \[{name, dosage, days}\]}\], total} | FORBIDDEN |
| GET /staff/payments | 查詢參數 status?, date? | 200 {data: \[{payment_id, appt_id, queue_no, patient: {name}, schedule: {schedule_date, session_period, department: {name}}, registration_fee, drug_fee, amount, status, method, paid_at}\], total}；registration_fee、drug_fee 由後端計算 | FORBIDDEN |
| PUT /staff/payments/{id} | method | 200 {payment_id, status, method, paid_at} | VALIDATION_ERROR、ALREADY_PAID、NOT_FOUND |
| GET /staff/dashboard | 查詢參數 from, to（日期） | 200 {total, cancel_rate, online_ratio, avg_wait_minutes, by_department: \[{dept_id, name, count}\], daily: \[{date, count}\]}；候診時間 = called_at − checked_in_at | VALIDATION_ERROR |

### 6.7.1 契約補充（實作前補定）

上表沒寫到的細節以這裡為準。

| # | 項目 | 決定 |
|---|---|---|
| 1 | GET /profile | 回傳 `{user_id, patient_id, name, email, phone, id_number, birthday, gender, emergency_contact, emergency_phone}` |
| 2 | PUT /profile | 可改 `name, phone, gender, emergency_contact, emergency_phone`；email、身分證號、生日不能改 |
| 3 | GET /notifications | `{data: [{notif_id, message, is_read, created_at}], total, unread}`，新到舊，最多 50 筆 |
| 4 | 通知時機 | 只在兩個時間點發通知：叫號時通知候診第 3 位（「快輪到您了」），停診時通知受影響的病患。都在同一個交易內寫入 |
| 5 | GET /staff/appointments | 不帶 `schedule_id` 時預設查今天；醫師只能看到自己的門診；依 `queue_no` 排序 |
| 6 | 病患查詢 | `id_number`、`phone` 完全比對；`name` 前綴比對；最多 20 筆 |
| 7 | GET /staff/payments | 預設 `status=unpaid`；不帶 `date` 時查全部 |
| 8 | GET /staff/my-schedules | `from`、`to` 預設今天起 7 天；每筆含 `booked_count, checked_in_count, waiting, current_no` |
| 9 | 看診完成 | 同一交易建立 unpaid 繳費：金額 = 掛號費 + 已開處方藥費。完成後才開立或修改處方時，若尚未繳費就重算 |
| 10 | 處方 | 同一張處方出現重複藥品、停用藥品、天數不大於 0，回 VALIDATION_ERROR |
| 11 | 醫師管理 | POST：`name, email, password, dept_id, title?`，一併建立 doctor 帳號。PUT：`name?, dept_id?, title?, is_active?`（停用寫在 `users.is_active`）。GET 含 `email, is_active` |
| 12 | 帳號管理 | GET `?role=&q=` 分頁。POST：`name, email, password, role`，role 限 counter 或 admin。PUT：`name?, role?, is_active?`；role 只能在 counter、admin 之間改；可以停用任何角色，但不能停用或改自己 |
| 13 | 藥品 | GET 預設只列使用中的藥品，admin 可帶 `include_inactive=1`；醫師只能讀 |
| 14 | 排班 POST | `doctor_id, schedule_date, session_period, quota`；日期不可早於今天 |
| 15 | 排班 PUT | 可改 `quota, doctor_id, schedule_date, session_period, is_active`，規則照 6.6。停診後可以重新開診，但已取消的掛號不會恢復 |
| 16 | 統計報表 | `total` = 期間內門診的掛號數（含取消）。`cancel_rate` = 取消數 ÷ total。`online_ratio` = 線上掛號 ÷ 未取消。`avg_wait_minutes` = 已叫號者 `called_at − checked_in_at` 的平均。比率為 0–1 的小數，取 4 位。期間最長 366 天 |
| 17 | 圖表 | 不另裝圖表套件，用 Ant Design 的 Statistic、Table、Progress 呈現 |
| 18 | PUT /profile | 只更新有帶的欄位；選填欄位帶空字串或 null 表示清除 |
| 19 | 通知欄位 | `is_read` 為 JSON 布林；`total`、`unread` 為本人全部通知的數量（不受 50 筆限制） |
| 20 | 後台列表分頁 | GET /staff/appointments、/staff/payments、/staff/users 支援 page、per_page（預設 20），total 為總筆數；其他後台列表一次回全部 |
| 21 | 排班列表期間 | GET /staff/schedules、/staff/my-schedules 可帶 `date`，或 `from`、`to`（只帶 from 時 to = from + 6 天）；都不帶為今天起 7 天。`date` 與 `from`／`to` 同時帶、from 晚於 to、期間超過 366 天，都回 VALIDATION_ERROR |
| 22 | 看診紀錄與繳費 | 已繳費後 PUT /staff/records 一律回 ALREADY_PAID；POST 帶處方時也是 |
| 23 | 統計無資料 | cancel_rate、online_ratio、avg_wait_minutes 回 0；by_department 列出所有科別，daily 列出期間每一天 |
| 24 | 請求欄位指向不存在的資料 | 例如醫師的 dept_id、排班的 doctor_id 不存在，回 VALIDATION_ERROR；路徑上的 id 不存在才回 NOT_FOUND |
| 25 | 門診已結束 | GET /staff/schedules、/staff/my-schedules 每筆多回 `is_ended`（布林，依後端時間判斷），前端不要用瀏覽器時間判斷 |
| 26 | 看診紀錄列表的處方 | GET /records、GET /staff/records 的處方每筆另含 `medicine_id`、`unit_price`，醫師修改既有紀錄時用來對回藥品 |
| 27 | 後端時間 | GET /health 回 `{status, now}`，`now` 為後端現在時間（含 fake_now）。前端的「今天」一律取自這裡（`hooks/useServerToday.ts`），門診是否結束用第 25 項的 `is_ended`，不用瀏覽器時間。資料庫連不上時回 503 SERVER_ERROR |
| 28 | 密碼與身分證號格式 | 密碼 8 碼以上、最多 72 bytes（bcrypt 上限，UTF-8 計算），超過時註冊、改密碼、建立帳號回 VALIDATION_ERROR，登入與舊密碼比對回 INVALID_CREDENTIALS。身分證號為 1 個英文字母加 9 個數字（後端轉大寫），註冊（有填時）與現場建檔共用同一個檢查 |
| 29 | 預估候診時間 | GET /appointments/{id} 的 `estimated_wait_minutes`：醫師最近 30 筆看診（叫號到看診完成，1–60 分鐘以外的不計）的平均分鐘數 × ahead，門診尚未開始時再加上距開診的分鐘數，無條件進位到 5 分鐘；`estimated_call_at` 為後端現在時間加上該分鐘數（取到分）。樣本少於 5 筆、不是今天的門診、門診已結束或狀態不是 booked／checked_in 時兩欄皆為 null，前端不顯示；60 分鐘以內顯示「約 N 分鐘」，超過則顯示預計時刻 |
| 30 | 叫號看板 | GET /queue/today 列出今天開放中、尚未結束的門診，依時段、科別排序；`called_at` 為最後一次叫號時間（queue_status.updated_at，尚未叫號為 null），前端以 current_no 或 called_at 改變判斷有新叫號（同一號過號後重叫也會念）。只含門診與號碼，不含病患資料 |

## 6.8 請求與回應範例

### 登入

> POST /api/auth/login
>
> { "email": "patient01@example.com", "password": "Passw0rd!" }
>
> 200 OK
>
> { "token": "eyJhbGciOiJIUzI1NiIs...", "role": "patient",
>
> "user": { "user_id": 5, "name": "王小明" } }

### 線上掛號

> POST /api/appointments
>
> Authorization: Bearer \<token\>
>
> { "schedule_id": 12 }
>
> 201 Created
>
> { "appt_id": 87, "schedule_id": 12, "queue_no": 8,
>
> "status": "booked", "created_at": "2026-11-20 09:15:02" }
>
> 409 Conflict（名額已滿）
>
> { "code": "SCHEDULE_FULL", "message": "此門診名額已滿" }

### 醫師叫號

> POST /api/staff/queue/12/next
>
> Authorization: Bearer \<醫師的 token\>
>
> 200 OK
>
> { "appt_id": 83, "queue_no": 6, "current_no": 6,
>
> "patient": { "name": "陳小華" } }

### 查詢叫號

> GET /api/queue/12
>
> 200 OK
>
> { "schedule_id": 12, "current_no": 6, "waiting": 3 }

## 6.9 安全設計

設計原則是不相信前端：身分、角色、金額、病患編號都由後端從權杖與資料庫取得。

| **威脅** | **對策** |
|----|----|
| 冒用他人身分 | HS256 權杖，payload 只有 user_id、pwv（密碼版本）與到期時間；密鑰由 setup_ec2.sh 隨機產生並寫入伺服器上的 db.ini（權限 600），不進版控 |
| 停用或降級後仍能操作 | 角色與 is_active 不寫進權杖，require_auth() 每次從資料庫重讀，立即生效 |
| 存取他人資料（IDOR） | 6.4 的擁有權檢查；病患編號由權杖推得，不採用前端傳入的值 |
| 竄改金額 | 應收金額由後端依掛號費與處方計算，前端只能送付款方式 |
| SQL 注入 | 所有 SQL 一律使用預備陳述式 |
| 密碼外洩 | bcrypt 雜湊；password_hash 為 NULL 的帳號不能登入 |
| 重複送出與併發 | 門診列鎖、條件式 UPDATE、唯一約束三層防護 |
| 權杖被側錄 | 使用者一律經 API Gateway 以 HTTPS 連線（execute-api 網域只提供 HTTPS） |
| 資料庫被直接連線 | RDS 不開放公網；安全群組只允許 API 伺服器的安全群組連 3306 |
| 冒領現場建檔資料 | 綁定既有病患資料須身分證號與生日同時相符；同一身分證號 24 小時內綁定失敗 5 次、同一 IP 失敗 20 次即鎖定，鎖定期間生日正確也回 TOO_MANY_ATTEMPTS |
| 暴力猜密碼、撞庫 | 同一 email 15 分鐘內登入失敗 10 次、同一 IP 失敗 30 次即鎖定；同一帳號舊密碼輸入錯誤 5 次即鎖定修改密碼。鎖定期間正確密碼也回 TOO_MANY_ATTEMPTS。計數存於各 worker 記憶體，使用者 IP 由 API Gateway 以 X-Client-IP 帶入、nginx 轉成 X-Forwarded-For，db.ini 的 proxy_hops 還原（本機 0、正式環境 1），還原不到時不做 IP 節流；API Gateway 另有整體節流（每秒 50、突發 100） |
| 權杖外洩後改密碼仍可用 | 權杖帶 pwv = HMAC(jwt_secret, password_hash) 前 16 碼，require_auth() 每次比對；改密碼後舊權杖一律 UNAUTHORIZED |
| 由回應時間推斷 email 是否註冊 | 帳號不存在或沒有密碼時仍執行一次 bcrypt，回應時間與密碼錯誤相同 |
| 伺服器被入侵、繞過 HTTPS 入口 | API Gateway 轉發時帶共用密鑰 X-Origin-Verify，nginx 不符即回 403，直連 EC2 無法使用；SSH 只開放給管理者 IP |
| 跨網域呼叫（CORS） | 前端與 API 由同一網域提供，前端呼叫相對路徑 /api，不開放跨網域存取，因此不設定 CORS |


# 實作調整

| 日期 | 項目 | 內容 |
|---|---|---|
| 2026-12-05 | 時間 | 後端所有「現在時間」取自 `clock.now()`；`db.ini` 的 `fake_now` 可固定時間供開發測試，正式環境留空 |
| 2026-12-10 | API 細節 | 補上 6.7.1 契約補充（個人資料、通知、後台列表預設值、處方驗證、帳號管理、統計公式等 17 項） |
| 2026-12-10 | 部署（6.9） | Learner Lab 不確定支援 Session Manager、Parameter Store，主要流程改為：SSH 只開放給使用者 IP、jwt_secret 由 setup_ec2.sh 產生後寫入伺服器上的 db.ini（權限 600）、EC2 安全群組先開 80。原規格三項列為 deploy/README.md 的選配步驟 |
| 2026-12-11 | 安全（6.2、6.7、6.9） | 資安測試打穿四項後補強：失敗次數節流（新增 TOO_MANY_ATTEMPTS 429）、權杖加 pwv 使改密碼後舊權杖失效（PUT /auth/password 回傳新 token）、登入不存在帳號也跑 bcrypt；db.ini 新增 proxy_hops。上線後既有權杖需重新登入 |
| 2026-12-17 | 功能（3.1、6.3、6.7、6.7.1 #29、#30） | 新增候診室叫號看板（公開頁面 /board、GET /queue/today、語音叫號）與預估候診時間（GET /appointments/{id} 的 estimated_wait_minutes） |
| 2026-12-17 | 修正（6.4、6.6、6.7.1 #27） | 已結束的門診不能停診（SCHEDULE_CLOSED）；醫師查過往病歷時已取消的掛號不算；GET /health 檢查資料庫 |
| 2026-12-21 | 部署（6.9） | Learner Lab 不允許 CloudFront，對外入口改為 API Gateway HTTP API → EC2 nginx（同時提供前端與 /api）→ RDS；以 X-Origin-Verify 共用密鑰防止直連 EC2，proxy_hops 改為 1。一個指令部署：bash deploy/provision.sh（見 deploy/README.md） |
