# RESTful API 接口規格書

診所線上掛號與候診系統｜第 6 組｜


## 目錄

1. 通則
2. 端點總覽
3. 狀態碼與錯誤格式
4. 帳號與登入
5. 公開查詢
6. 病患
7. 櫃檯
8. 醫師
9. 管理員
10. 系統

## 1. 通則

| 項目 | 規定 |
|---|---|
| 正式環境 | `https://ts9s7ggpgk.execute-api.us-east-1.amazonaws.com/api` |
| 本機開發 | `http://127.0.0.1:5000/api` |
| 資料格式 | 請求與回應皆為 JSON，編碼 UTF-8 |
| 日期與時間 | 日期 `YYYY-MM-DD`，時間 `YYYY-MM-DD HH:MM:SS`，皆為台灣時間 |
| 金額 | 以字串回傳兩位小數，例如 `"150.00"` |
| 列表回應 | `{"data": [...], "total": 總筆數}` |

下文的端點都省略 `/api` 前綴。

### 1.1 請求標頭

| 標頭 | 使用時機 | 內容 |
|---|---|---|
| `Authorization` | 需要登入的端點 | `Bearer <token>` |
| `Content-Type` | 有請求內容的 POST、PUT | `application/json` |

```http
POST /api/appointments HTTP/1.1
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: application/json

{
  "schedule_id": 11
}
```

權杖由登入端點取得，格式為 JWT（HS256），有效 7 天。登出時由前端刪除權杖。修改密碼或帳號停用後，舊權杖立即無法使用。

### 1.2 REST 設計原則

- **網址表示資源，HTTP 方法表示動作。** 刪除科別是 `DELETE /staff/departments/5`，不使用 `/deleteDepartment?id=5`。
- **單筆資源以路徑指定**，例如 `/appointments/12`；篩選條件放在查詢參數，例如 `/schedules?date=2026-12-22`。
- **狀態轉換使用 PUT**，例如 `PUT /staff/appointments/12/check-in`。每個轉換都有前置狀態檢查，不符合時回傳 409。
- **叫號使用 POST**，因為每次呼叫都會叫到不同的病患。
- **後台端點以 `/staff` 開頭**，再依角色檢查權限。

| 方法 | 用途 | 成功狀態碼 |
|---|---|---|
| GET | 查詢 | 200 |
| POST | 新增資源 | 201（登入與叫號為 200） |
| PUT | 修改或轉換狀態 | 200 |
| DELETE | 刪除 | 200 |

### 1.3 權限

| 標示 | 說明 |
|---|---|
| 公開 | 不需要登入 |
| 登入 | 任何已登入的角色 |
| 病患、櫃檯、醫師、管理員 | 只限該角色，其他角色回傳 403 |

除了角色，後端也會檢查資料範圍：病患只能存取自己的資料，醫師只能操作自己的門診。需要登入的端點都可能回傳 `UNAUTHORIZED`、`ACCOUNT_DISABLED`，限定角色的端點都可能回傳 `FORBIDDEN`，各端點不再重複列出。

## 2. 端點總覽

**帳號與登入**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 1 | POST | `/auth/register` | 公開 | 病患註冊 |
| 2 | POST | `/auth/login` | 公開 | 登入並取得權杖 |
| 3 | GET | `/auth/me` | 登入 | 取得目前登入者的資料 |
| 4 | PUT | `/auth/password` | 登入 | 修改自己的密碼 |

**公開查詢**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 5 | GET | `/departments` | 公開 | 科別列表 |
| 6 | GET | `/doctors` | 公開 | 在職醫師列表 |
| 7 | GET | `/schedules` | 公開 | 查詢開放中、尚未結束的門診與剩餘名額 |
| 8 | GET | `/queue/today` | 公開 | 叫號看板：今天尚未結束各診的目前叫號，不含病患資料 |
| 9 | GET | `/queue/{schedule_id}` | 公開 | 某一診的目前叫號與候診人數 |

**病患**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 10 | POST | `/appointments` | 病患 | 線上掛號，由後端給號 |
| 11 | GET | `/appointments` | 病患 | 自己的掛號紀錄，由新到舊 |
| 12 | GET | `/appointments/{id}` | 病患 | 單筆掛號與候診進度 |
| 13 | PUT | `/appointments/{id}/cancel` | 病患 | 取消自己的掛號 |
| 14 | GET | `/profile` | 病患 | 查詢自己的基本資料 |
| 15 | PUT | `/profile` | 病患 | 修改基本資料，只更新有傳入的欄位 |
| 16 | GET | `/records` | 病患 | 自己的就診紀錄與處方，由新到舊 |
| 17 | GET | `/records/{id}` | 病患 | 單筆就診紀錄 |
| 18 | GET | `/notifications` | 登入 | 自己的通知，最多 50 筆 |
| 19 | PUT | `/notifications/{id}/read` | 登入 | 將通知標記為已讀 |

**櫃檯**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 20 | GET | `/staff/patients` | 櫃檯 | 查詢病患，最多 20 筆 |
| 21 | POST | `/staff/patients` | 櫃檯 | 現場建檔 |
| 22 | GET | `/staff/appointments` | 櫃檯、醫師 | 掛號名單 |
| 23 | POST | `/staff/appointments` | 櫃檯 | 現場掛號，規則與線上掛號相同 |
| 24 | PUT | `/staff/appointments/{id}/check-in` | 櫃檯 | 報到 |
| 25 | PUT | `/staff/appointments/{id}/cancel` | 櫃檯 | 代為取消 |
| 26 | PUT | `/staff/appointments/{id}/no-show` | 櫃檯、醫師 | 標記未到診 |
| 27 | GET | `/staff/payments` | 櫃檯 | 繳費清單 |
| 28 | PUT | `/staff/payments/{id}` | 櫃檯 | 收費 |

**醫師**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 29 | GET | `/staff/my-schedules` | 醫師 | 自己的門診與人數統計 |
| 30 | POST | `/staff/queue/{schedule_id}/next` | 醫師 | 叫下一號：取已報到中號碼最小者，並通知候診第 3 位 |
| 31 | POST | `/staff/records` | 醫師 | 建立看診紀錄與處方 |
| 32 | PUT | `/staff/records/{id}` | 醫師 | 修改看診紀錄 |
| 33 | GET | `/staff/records` | 醫師 | 查詢病患過往病歷 |
| 34 | PUT | `/staff/appointments/{id}/complete` | 醫師 | 標記看診完成，並在同一交易建立待繳紀錄 |

**管理員**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 35 | POST | `/staff/departments` | 管理員 | 新增科別 |
| 36 | PUT | `/staff/departments/{id}` | 管理員 | 修改科別，只更新有傳入的欄位 |
| 37 | DELETE | `/staff/departments/{id}` | 管理員 | 刪除科別 |
| 38 | GET | `/staff/doctors` | 管理員 | 醫師列表，含停用帳號 |
| 39 | POST | `/staff/doctors` | 管理員 | 新增醫師，同時建立醫師登入帳號 |
| 40 | PUT | `/staff/doctors/{id}` | 管理員 | 修改醫師資料或停用帳號 |
| 41 | GET | `/staff/schedules` | 管理員、櫃檯 | 排班列表，含已結束與停診的門診及掛號人數 |
| 42 | POST | `/staff/schedules` | 管理員 | 新增門診 |
| 43 | PUT | `/staff/schedules/{id}` | 管理員 | 修改門診 |
| 44 | DELETE | `/staff/schedules/{id}` | 管理員 | 刪除從未被掛號的門診 |
| 45 | GET | `/staff/users` | 管理員 | 帳號列表 |
| 46 | POST | `/staff/users` | 管理員 | 建立櫃檯或管理員帳號 |
| 47 | PUT | `/staff/users/{id}` | 管理員 | 修改姓名、角色或停用帳號 |
| 48 | GET | `/staff/medicines` | 管理員、醫師 | 藥品列表，預設只列使用中的藥品 |
| 49 | POST | `/staff/medicines` | 管理員 | 新增藥品 |
| 50 | PUT | `/staff/medicines/{id}` | 管理員 | 修改或停用藥品 |
| 51 | GET | `/staff/dashboard` | 管理員 | 統計報表 |

**系統**

| # | 方法 | 端點 | 權限 | 說明 |
|---|---|---|---|---|
| 52 | GET | `/health` | 公開 | 檢查服務與資料庫是否正常，並提供後端目前時間 |

## 3. 狀態碼與錯誤格式

成功時回傳 200 或 201。錯誤一律使用相同格式，前端以 `code` 判斷錯誤類型：

```json
{
  "code": "錯誤代碼",
  "message": "中文說明"
}
```

### 400 Bad Request：欄位缺漏或格式錯誤

```http
POST /api/auth/login HTTP/1.1
Content-Type: application/json

{"email": "patient01", "password": "Passw0rd!"}
```

```json
{
  "code": "VALIDATION_ERROR",
  "message": "email 格式錯誤"
}
```

### 401 Unauthorized：未帶權杖、權杖無效或過期

```http
GET /api/appointments HTTP/1.1
```

```json
{
  "code": "UNAUTHORIZED",
  "message": "請先登入"
}
```

### 401 Unauthorized：帳號或密碼錯誤

```http
POST /api/auth/login HTTP/1.1
Content-Type: application/json

{"email": "patient01@example.com", "password": "wrong-password"}
```

```json
{
  "code": "INVALID_CREDENTIALS",
  "message": "帳號或密碼錯誤"
}
```

### 403 Forbidden：已登入，但角色或資料範圍不符

```http
GET /api/staff/users HTTP/1.1
Authorization: Bearer <病患的 token>
```

```json
{
  "code": "FORBIDDEN",
  "message": "沒有權限執行此操作"
}
```

### 404 Not Found：資源不存在

```http
GET /api/appointments/99999 HTTP/1.1
Authorization: Bearer <病患的 token>
```

```json
{
  "code": "NOT_FOUND",
  "message": "掛號不存在"
}
```

### 405 Method Not Allowed：端點不支援此方法

```http
DELETE /api/departments HTTP/1.1
```

```json
{
  "code": "METHOD_NOT_ALLOWED",
  "message": "不支援此操作"
}
```

### 409 Conflict：違反業務規則，例如重複掛號

```http
POST /api/appointments HTTP/1.1
Authorization: Bearer <病患的 token>
Content-Type: application/json

{"schedule_id": 11}
```

```json
{
  "code": "DUPLICATE_BOOKING",
  "message": "您已掛過此門診"
}
```

### 429 Too Many Requests：失敗次數過多，暫時鎖定

```http
POST /api/auth/login HTTP/1.1
Content-Type: application/json

{"email": "patient05@example.com", "password": "Passw0rd!"}
```

```json
{
  "code": "TOO_MANY_ATTEMPTS",
  "message": "嘗試次數過多，請稍後再試"
}
```

### 500 Internal Server Error：伺服器內部錯誤

交易會全部還原，回應不包含內部錯誤細節。

```json
{
  "code": "SERVER_ERROR",
  "message": "伺服器發生錯誤"
}
```

### 錯誤代碼一覽

| 狀態碼 | code | 使用時機 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 欄位缺漏、格式錯誤、數值超出範圍、代碼不在可用值內 |
| 401 | `UNAUTHORIZED` | 未帶權杖、權杖無效或過期 |
| 401 | `INVALID_CREDENTIALS` | 登入帳號或密碼錯誤，或帳號沒有設定密碼 |
| 403 | `FORBIDDEN` | 角色不符、存取不屬於自己的資料，或管理員修改自己的角色與停用狀態 |
| 403 | `ACCOUNT_DISABLED` | 帳號已被管理員停用 |
| 404 | `NOT_FOUND` | 資源不存在 |
| 405 | `METHOD_NOT_ALLOWED` | 端點不支援此 HTTP 方法 |
| 409 | `EMAIL_EXISTS` | email 已被使用 |
| 409 | `ID_NUMBER_EXISTS` | 身分證號已綁定其他帳號，或與建檔資料的生日不符 |
| 409 | `SCHEDULE_FULL` | 門診名額已滿 |
| 409 | `SCHEDULE_CLOSED` | 門診已停診或已結束 |
| 409 | `SCHEDULE_NOT_ENDED` | 門診尚未結束，不能把未報到的掛號標記為未到診 |
| 409 | `NOT_TODAY` | 報到或叫號的門診不是今天 |
| 409 | `CANCEL_DEADLINE_PASSED` | 病患自行取消已超過期限（門診日前一天 23:59） |
| 409 | `DUPLICATE_BOOKING` | 同一病患在同一門診已有未取消的掛號 |
| 409 | `INVALID_STATUS` | 掛號或繳費目前的狀態不允許此操作 |
| 409 | `CONSULTATION_IN_PROGRESS` | 醫師尚有看診中的病患，不能叫下一號 |
| 409 | `QUEUE_EMPTY` | 已報到的候診名單為空，無號可叫 |
| 409 | `SCHEDULE_CONFLICT` | 同一醫師同一天同一時段重複排班 |
| 409 | `QUOTA_BELOW_BOOKED` | 修改後的名額小於未取消的掛號數 |
| 409 | `SCHEDULE_LOCKED` | 門診已有未取消的掛號，不能修改醫師、日期或時段 |
| 409 | `IN_USE` | 仍有關聯資料，不能刪除（例如門診有過掛號，請改為停診；科別仍有醫師） |
| 409 | `RECORD_EXISTS` | 此掛號已有看診紀錄，請改用 PUT 修改 |
| 409 | `ALREADY_PAID` | 已繳費，不能再收費或修改處方 |
| 429 | `TOO_MANY_ATTEMPTS` | 登入、綁定現場建檔資料或輸入舊密碼失敗次數過多，暫時鎖定 |
| 500 | `SERVER_ERROR` | 伺服器內部錯誤；交易全部回滾 |

## 4. 帳號與登入

### 1. POST /auth/register

病患註冊。身分證號已由櫃檯建檔且尚未綁定時，生日相符就綁定到既有資料。

- **權限**：公開

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 姓名，最多 100 字 |
| `email` | 字串 | 是 | 登入帳號，不可重複 |
| `password` | 字串 | 是 | 8 碼以上，最多 72 bytes |
| `phone` | 字串 | 否 | 聯絡電話 |
| `id_number` | 字串 | 否 | 1 個英文字母加 9 個數字 |
| `birthday` | 日期 | 否 | 有填身分證號時必填 |
| `gender` | 字串 | 否 | `male`、`female`、`other`、`unspecified` |

**請求範例**

```http
POST /api/auth/register HTTP/1.1
Content-Type: application/json

{
  "name": "林小芳",
  "email": "lin@example.com",
  "password": "Clinic2026",
  "phone": "0912888999",
  "id_number": "A223456789",
  "birthday": "1996-08-15",
  "gender": "female"
}
```

**回應 201 Created**

```json
{
  "user_id": 21,
  "patient_id": 15
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`EMAIL_EXISTS`、`ID_NUMBER_EXISTS`、`TOO_MANY_ATTEMPTS`

### 2. POST /auth/login

登入並取得權杖。前端依 `role` 導向對應畫面。

- **權限**：公開

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `email` | 字串 | 是 | 登入帳號 |
| `password` | 字串 | 是 | 密碼 |

**請求範例**

```http
POST /api/auth/login HTTP/1.1
Content-Type: application/json

{
  "email": "patient01@example.com",
  "password": "Passw0rd!"
}
```

**回應 200 OK**

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "role": "patient",
  "user": {
    "user_id": 7,
    "name": "王小明"
  }
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`INVALID_CREDENTIALS`、`ACCOUNT_DISABLED`、`TOO_MANY_ATTEMPTS`

### 3. GET /auth/me

取得目前登入者的資料。`patient_id` 只有病患有值，`doctor` 只有醫師有值。

- **權限**：登入

**請求範例**

```http
GET /api/auth/me HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "user_id": 7,
  "name": "王小明",
  "email": "patient01@example.com",
  "role": "patient",
  "phone": "0912345678",
  "patient_id": 1,
  "doctor": null
}
```

**可能的錯誤**：`UNAUTHORIZED`、`ACCOUNT_DISABLED`

### 4. PUT /auth/password

修改自己的密碼。成功後舊權杖全部失效，改用回傳的新權杖。

- **權限**：登入

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `old_password` | 字串 | 是 | 目前的密碼 |
| `new_password` | 字串 | 是 | 8 碼以上，最多 72 bytes |

**請求範例**

```http
PUT /api/auth/password HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "old_password": "Passw0rd!",
  "new_password": "NewPass2026"
}
```

**回應 200 OK**

```json
{
  "message": "密碼已更新",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`UNAUTHORIZED`、`INVALID_CREDENTIALS`、`TOO_MANY_ATTEMPTS`

## 5. 公開查詢

### 5. GET /departments

科別列表。

- **權限**：公開

**請求範例**

```http
GET /api/departments HTTP/1.1
```

**回應 200 OK**

```json
{
  "data": [
    {
      "dept_id": 1,
      "name": "家醫科",
      "description": "一般疾病、慢性病追蹤、健康檢查與轉診諮詢"
    },
    {
      "dept_id": 2,
      "name": "內科",
      "description": "腸胃、心臟、新陳代謝等內科疾病"
    }
  ],
  "total": 4
}
```

> 範例只列出前 2 筆。

### 6. GET /doctors

在職醫師列表。

- **權限**：公開

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `dept_id` | 整數 | 否 | 只列出該科別 |

**請求範例**

```http
GET /api/doctors?dept_id=4 HTTP/1.1
```

**回應 200 OK**

```json
{
  "data": [
    {
      "doctor_id": 4,
      "name": "陳雅婷",
      "title": "院長",
      "department": {
        "dept_id": 4,
        "name": "耳鼻喉科"
      }
    }
  ],
  "total": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`

### 7. GET /schedules

查詢開放中、尚未結束的門診與剩餘名額。

- **權限**：公開

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `date` | 日期 | 否 | 指定日期；不填為今天起 7 天 |
| `dept_id` | 整數 | 否 | 科別 |
| `doctor_id` | 整數 | 否 | 醫師 |

**請求範例**

```http
GET /api/schedules?date=2026-12-22&dept_id=4 HTTP/1.1
```

**回應 200 OK**

```json
{
  "data": [
    {
      "schedule_id": 10,
      "schedule_date": "2026-12-22",
      "session_period": "morning",
      "quota": 30,
      "remaining": 26,
      "doctor": {
        "doctor_id": 4,
        "name": "陳雅婷",
        "title": "院長"
      },
      "department": {
        "dept_id": 4,
        "name": "耳鼻喉科"
      }
    }
  ],
  "total": 3
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 8. GET /queue/today

叫號看板：今天尚未結束各診的目前叫號，不含病患資料。

- **權限**：公開

**請求範例**

```http
GET /api/queue/today HTTP/1.1
```

**回應 200 OK**

```json
{
  "data": [
    {
      "schedule_id": 1,
      "session_period": "morning",
      "department": {
        "name": "家醫科"
      },
      "doctor": {
        "name": "張志明"
      },
      "current_no": 4,
      "called_at": "2026-12-22 09:30:00",
      "waiting": 2
    }
  ],
  "total": 12
}
```

> 範例只列出前 1 筆。

### 9. GET /queue/{schedule_id}

某一診的目前叫號與候診人數。

- **權限**：公開

**請求範例**

```http
GET /api/queue/1 HTTP/1.1
```

**回應 200 OK**

```json
{
  "schedule_id": 1,
  "current_no": 4,
  "waiting": 2
}
```

**可能的錯誤**：`NOT_FOUND`

## 6. 病患

### 10. POST /appointments

線上掛號，由後端給號。病患身分取自權杖，不需要傳入。

- **權限**：病患

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `schedule_id` | 整數 | 是 | 門診編號 |

**請求範例**

```http
POST /api/appointments HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "schedule_id": 11
}
```

**回應 201 Created**

```json
{
  "appt_id": 1024,
  "schedule_id": 11,
  "queue_no": 1,
  "status": "booked",
  "created_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`、`SCHEDULE_CLOSED`、`SCHEDULE_FULL`、`DUPLICATE_BOOKING`

### 11. GET /appointments

自己的掛號紀錄，由新到舊。

- **權限**：病患

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `status` | 字串 | 否 | `booked`、`checked_in`、`in_consultation`、`completed`、`cancelled`、`no_show` |

**請求範例**

```http
GET /api/appointments?status=booked HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "appt_id": 760,
      "queue_no": 1,
      "status": "booked",
      "source": "online",
      "created_at": "2026-12-20 20:05:00",
      "current_no": null,
      "schedule": {
        "schedule_id": 13,
        "schedule_date": "2026-12-23",
        "session_period": "morning",
        "doctor": {
          "name": "張志明"
        },
        "department": {
          "name": "家醫科"
        }
      }
    }
  ],
  "total": 3
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 12. GET /appointments/{id}

單筆掛號與候診進度。`ahead` 為前方人數，`estimated_wait_minutes` 為預估等候分鐘數，無法估算時為 `null`。

- **權限**：病患

**請求範例**

```http
GET /api/appointments/1024 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1024,
  "queue_no": 1,
  "status": "booked",
  "source": "online",
  "created_at": "2026-12-22 10:00:00",
  "current_no": null,
  "ahead": 0,
  "estimated_wait_minutes": 240,
  "estimated_call_at": "2026-12-22 14:00:00",
  "schedule": {
    "schedule_id": 11,
    "schedule_date": "2026-12-22",
    "session_period": "afternoon",
    "doctor": {
      "name": "陳雅婷"
    },
    "department": {
      "name": "耳鼻喉科"
    }
  }
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`

### 13. PUT /appointments/{id}/cancel

取消自己的掛號。限已預約，且須在門診日前一天 23:59 前。

- **權限**：病患

**請求範例**

```http
PUT /api/appointments/1025/cancel HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1025,
  "status": "cancelled",
  "cancelled_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`、`INVALID_STATUS`、`CANCEL_DEADLINE_PASSED`

### 14. GET /profile

查詢自己的基本資料。

- **權限**：病患

**請求範例**

```http
GET /api/profile HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "user_id": 7,
  "patient_id": 1,
  "name": "王小明",
  "email": "patient01@example.com",
  "phone": "0912345678",
  "id_number": "A123456789",
  "birthday": "1995-04-12",
  "gender": "male",
  "emergency_contact": "王大明",
  "emergency_phone": "0912000111"
}
```

### 15. PUT /profile

修改基本資料，只更新有傳入的欄位。email、身分證號、生日不能修改。

- **權限**：病患

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 否 | 姓名 |
| `phone` | 字串 | 否 | 電話 |
| `gender` | 字串 | 否 | `male`、`female`、`other`、`unspecified` |
| `emergency_contact` | 字串 | 否 | 緊急聯絡人 |
| `emergency_phone` | 字串 | 否 | 緊急聯絡電話 |

**請求範例**

```http
PUT /api/profile HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "phone": "0912345678",
  "emergency_contact": "王大明"
}
```

**回應 200 OK**

```json
{
  "user_id": 7,
  "patient_id": 1,
  "name": "王小明",
  "email": "patient01@example.com",
  "phone": "0912345678",
  "id_number": "A123456789",
  "birthday": "1995-04-12",
  "gender": "male",
  "emergency_contact": "王大明",
  "emergency_phone": "0912000111"
}
```

選填欄位傳空字串或 `null` 表示清除。

**可能的錯誤**：`VALIDATION_ERROR`

### 16. GET /records

自己的就診紀錄與處方，由新到舊。

- **權限**：病患

**請求範例**

```http
GET /api/records HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "record_id": 586,
      "appt_id": 729,
      "diagnosis": "腸胃型感冒",
      "notes": "飲食清淡，避免辛辣油炸",
      "created_at": "2026-12-22 09:10:00",
      "schedule": {
        "schedule_id": 1,
        "schedule_date": "2026-12-22",
        "session_period": "morning",
        "doctor": {
          "name": "張志明"
        },
        "department": {
          "name": "家醫科"
        }
      },
      "prescriptions": [
        {
          "medicine_id": 6,
          "name": "止瀉錠",
          "dosage": "腹瀉時服用一錠，每日最多三次",
          "days": 4,
          "unit_price": "5.00"
        },
        {
          "medicine_id": 3,
          "name": "胃乳片",
          "dosage": "每日三次，每次一錠，飯前",
          "days": 4,
          "unit_price": "4.50"
        }
      ]
    }
  ],
  "total": 47
}
```

> 範例只列出前 1 筆。

### 17. GET /records/{id}

單筆就診紀錄。

- **權限**：病患

**請求範例**

```http
GET /api/records/586 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "record_id": 586,
  "appt_id": 729,
  "diagnosis": "腸胃型感冒",
  "notes": "飲食清淡，避免辛辣油炸",
  "created_at": "2026-12-22 09:10:00",
  "schedule": {
    "schedule_id": 1,
    "schedule_date": "2026-12-22",
    "session_period": "morning",
    "doctor": {
      "name": "張志明"
    },
    "department": {
      "name": "家醫科"
    }
  },
  "prescriptions": [
    {
      "medicine_id": 6,
      "name": "止瀉錠",
      "dosage": "腹瀉時服用一錠，每日最多三次",
      "days": 4,
      "unit_price": "5.00"
    },
    {
      "medicine_id": 3,
      "name": "胃乳片",
      "dosage": "每日三次，每次一錠，飯前",
      "days": 4,
      "unit_price": "4.50"
    }
  ]
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`

### 18. GET /notifications

自己的通知，最多 50 筆。`unread` 為未讀總數。

- **權限**：登入

**請求範例**

```http
GET /api/notifications HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "notif_id": 1,
      "message": "您掛號的 2026-12-25 晚診 內科 李淑芬 醫師門診（1 號）因故停診，掛號已取消，造成不便敬請見諒。",
      "is_read": false,
      "created_at": "2026-12-21 16:00:00"
    }
  ],
  "total": 2,
  "unread": 1
}
```

> 範例只列出前 1 筆。

### 19. PUT /notifications/{id}/read

將通知標記為已讀。

- **權限**：登入

**請求範例**

```http
PUT /api/notifications/1/read HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "notif_id": 1,
  "is_read": true
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`

## 7. 櫃檯

### 20. GET /staff/patients

查詢病患，最多 20 筆。三個條件至少填一個。

- **權限**：櫃檯

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `id_number` | 字串 | 否 | 身分證號，完全相符 |
| `phone` | 字串 | 否 | 電話，完全相符 |
| `name` | 字串 | 否 | 姓名，比對開頭 |

**請求範例**

```http
GET /api/staff/patients?phone=0912345678 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "patient_id": 1,
      "user_id": 7,
      "name": "王小明",
      "phone": "0912345678",
      "id_number": "A123456789",
      "birthday": "1995-04-12"
    }
  ],
  "total": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`

### 21. POST /staff/patients

現場建檔。建立的病患沒有 email 與密碼，之後可自行註冊綁定。

- **權限**：櫃檯

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 姓名 |
| `id_number` | 字串 | 是 | 身分證號 |
| `birthday` | 日期 | 是 | 生日 |
| `phone` | 字串 | 否 | 電話 |
| `gender` | 字串 | 否 | `male`、`female`、`other`、`unspecified` |

**請求範例**

```http
POST /api/staff/patients HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "陳阿好",
  "id_number": "F223456788",
  "birthday": "1950-02-03",
  "phone": "0977123456",
  "gender": "female"
}
```

**回應 201 Created**

```json
{
  "patient_id": 16,
  "user_id": 22,
  "name": "陳阿好",
  "phone": "0977123456",
  "id_number": "F223456788"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`ID_NUMBER_EXISTS`

### 22. GET /staff/appointments

掛號名單。不指定門診與日期時查今天；醫師只能看自己的門診。

- **權限**：櫃檯、醫師

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `schedule_id` | 整數 | 否 | 門診 |
| `date` | 日期 | 否 | 看診日期 |
| `status` | 字串 | 否 | `booked`、`checked_in`、`in_consultation`、`completed`、`cancelled`、`no_show` |
| `page` | 整數 | 否 | 頁碼，預設 1 |
| `per_page` | 整數 | 否 | 每頁筆數，預設 20，最多 100 |

**請求範例**

```http
GET /api/staff/appointments?schedule_id=11 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "appt_id": 1024,
      "queue_no": 1,
      "status": "booked",
      "source": "online",
      "checked_in_at": null,
      "patient": {
        "patient_id": 1,
        "name": "王小明",
        "phone": "0912345678"
      },
      "schedule": {
        "schedule_id": 11,
        "schedule_date": "2026-12-22",
        "session_period": "afternoon",
        "doctor": {
          "name": "陳雅婷"
        },
        "department": {
          "name": "耳鼻喉科"
        }
      }
    }
  ],
  "total": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`FORBIDDEN`、`NOT_FOUND`

### 23. POST /staff/appointments

現場掛號，規則與線上掛號相同。

- **權限**：櫃檯

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `schedule_id` | 整數 | 是 | 門診 |
| `patient_id` | 整數 | 是 | 病患 |

**請求範例**

```http
POST /api/staff/appointments HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "schedule_id": 11,
  "patient_id": 16
}
```

**回應 201 Created**

```json
{
  "appt_id": 1026,
  "schedule_id": 11,
  "queue_no": 2,
  "status": "booked",
  "created_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`、`SCHEDULE_CLOSED`、`SCHEDULE_FULL`、`DUPLICATE_BOOKING`

### 24. PUT /staff/appointments/{id}/check-in

報到。未到診的病患也可以補報到，保留原號碼。限當日門診。

- **權限**：櫃檯

**請求範例**

```http
PUT /api/staff/appointments/1024/check-in HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1024,
  "status": "checked_in",
  "checked_in_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`NOT_FOUND`、`NOT_TODAY`、`SCHEDULE_CLOSED`、`INVALID_STATUS`

### 25. PUT /staff/appointments/{id}/cancel

代為取消。不受病患的取消期限限制，但門診結束後不能取消。

- **權限**：櫃檯

**請求範例**

```http
PUT /api/staff/appointments/1027/cancel HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1027,
  "status": "cancelled",
  "cancelled_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`NOT_FOUND`、`SCHEDULE_CLOSED`、`INVALID_STATUS`

### 26. PUT /staff/appointments/{id}/no-show

標記未到診。櫃檯要等門診結束，才能標記尚未報到的病患。

- **權限**：櫃檯、醫師

**請求範例**

```http
PUT /api/staff/appointments/1026/no-show HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1026,
  "status": "no_show"
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`、`INVALID_STATUS`、`SCHEDULE_NOT_ENDED`

### 27. GET /staff/payments

繳費清單。應收金額為掛號費加藥費，由後端計算。

- **權限**：櫃檯

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `status` | 字串 | 否 | `unpaid`（預設）、`paid` |
| `date` | 日期 | 否 | 看診日期 |
| `page` | 整數 | 否 | 頁碼，預設 1 |
| `per_page` | 整數 | 否 | 每頁筆數，預設 20，最多 100 |

**請求範例**

```http
GET /api/staff/payments?status=unpaid HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "payment_id": 562,
      "appt_id": 700,
      "queue_no": 3,
      "patient": {
        "name": "劉怡婷"
      },
      "schedule": {
        "schedule_date": "2026-12-21",
        "session_period": "morning",
        "department": {
          "name": "家醫科"
        }
      },
      "registration_fee": "150.00",
      "drug_fee": "90.00",
      "amount": "240.00",
      "status": "unpaid",
      "method": null,
      "paid_at": null
    }
  ],
  "total": 10
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 28. PUT /staff/payments/{id}

收費。只需要傳付款方式，不接受前端傳入金額。

- **權限**：櫃檯

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `method` | 字串 | 是 | `cash`、`card`、`mobile` |

**請求範例**

```http
PUT /api/staff/payments/1024 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "method": "cash"
}
```

**回應 200 OK**

```json
{
  "payment_id": 1024,
  "status": "paid",
  "method": "cash",
  "paid_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`、`ALREADY_PAID`

## 8. 醫師

### 29. GET /staff/my-schedules

自己的門診與人數統計。

- **權限**：醫師

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `date` | 日期 | 否 | 單日，與 from、to 擇一 |
| `from` | 日期 | 否 | 起始日，預設今天 |
| `to` | 日期 | 否 | 結束日，預設起始日後 6 天 |

**請求範例**

```http
GET /api/staff/my-schedules?date=2026-12-22 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "schedule_id": 10,
      "schedule_date": "2026-12-22",
      "session_period": "morning",
      "quota": 30,
      "is_active": 1,
      "is_ended": false,
      "booked_count": 4,
      "checked_in_count": 3,
      "waiting": 1,
      "current_no": 2,
      "department": {
        "dept_id": 4,
        "name": "耳鼻喉科"
      }
    }
  ],
  "total": 3
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 30. POST /staff/queue/{schedule_id}/next

叫下一號：取已報到中號碼最小者，並通知候診第 3 位。每次呼叫結果不同，因此使用 POST。

- **權限**：醫師

**請求範例**

```http
POST /api/staff/queue/11/next HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1024,
  "queue_no": 1,
  "current_no": 1,
  "patient": {
    "name": "王小明"
  }
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`、`NOT_TODAY`、`CONSULTATION_IN_PROGRESS`、`QUEUE_EMPTY`

### 31. POST /staff/records

建立看診紀錄與處方。藥品單價由後端帶入，不接受前端傳入。

- **權限**：醫師

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `appt_id` | 整數 | 是 | 掛號，須為看診中或看診完成 |
| `diagnosis` | 字串 | 是 | 診斷 |
| `notes` | 字串 | 否 | 醫囑 |
| `prescriptions` | 陣列 | 否 | 每筆含 `medicine_id`、`dosage`、`days` |

**請求範例**

```http
POST /api/staff/records HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "appt_id": 1024,
  "diagnosis": "急性上呼吸道感染",
  "notes": "多喝水、多休息",
  "prescriptions": [
    {
      "medicine_id": 1,
      "dosage": "每日三次，每次一錠，飯後",
      "days": 3
    }
  ]
}
```

**回應 201 Created**

```json
{
  "record_id": 1024,
  "appt_id": 1024,
  "diagnosis": "急性上呼吸道感染",
  "notes": "多喝水、多休息",
  "prescriptions": [
    {
      "medicine_id": 1,
      "name": "普拿疼 500mg",
      "dosage": "每日三次，每次一錠，飯後",
      "days": 3,
      "unit_price": "6.00"
    }
  ]
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`FORBIDDEN`、`NOT_FOUND`、`INVALID_STATUS`、`RECORD_EXISTS`、`ALREADY_PAID`

### 32. PUT /staff/records/{id}

修改看診紀錄。`prescriptions` 會整份取代；繳費後不能修改。

- **權限**：醫師

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `diagnosis` | 字串 | 否 | 診斷 |
| `notes` | 字串 | 否 | 醫囑 |
| `prescriptions` | 陣列 | 否 | 整份處方 |

**請求範例**

```http
PUT /api/staff/records/1024 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "notes": "多喝水、多休息，三天後未改善請回診"
}
```

**回應 200 OK**

```json
{
  "record_id": 1024,
  "appt_id": 1024,
  "diagnosis": "急性上呼吸道感染",
  "notes": "多喝水、多休息，三天後未改善請回診",
  "prescriptions": [
    {
      "medicine_id": 1,
      "name": "普拿疼 500mg",
      "dosage": "每日三次，每次一錠，飯後",
      "days": 3,
      "unit_price": "6.00"
    }
  ]
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`FORBIDDEN`、`NOT_FOUND`、`ALREADY_PAID`

### 33. GET /staff/records

查詢病患過往病歷。限曾在自己門診掛號的病患。

- **權限**：醫師

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `patient_id` | 整數 | 是 | 病患 |

**請求範例**

```http
GET /api/staff/records?patient_id=1 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "record_id": 1024,
      "appt_id": 1024,
      "diagnosis": "急性上呼吸道感染",
      "notes": "多喝水、多休息，三天後未改善請回診",
      "created_at": "2026-12-22 10:00:00",
      "schedule": {
        "schedule_id": 11,
        "schedule_date": "2026-12-22",
        "session_period": "afternoon",
        "doctor": {
          "name": "陳雅婷"
        },
        "department": {
          "name": "耳鼻喉科"
        }
      },
      "prescriptions": [
        {
          "medicine_id": 1,
          "name": "普拿疼 500mg",
          "dosage": "每日三次，每次一錠，飯後",
          "days": 3,
          "unit_price": "6.00"
        }
      ]
    }
  ],
  "total": 48
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`、`FORBIDDEN`

### 34. PUT /staff/appointments/{id}/complete

標記看診完成，並在同一交易建立待繳紀錄。

- **權限**：醫師

**請求範例**

```http
PUT /api/staff/appointments/1024/complete HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "appt_id": 1024,
  "status": "completed",
  "completed_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`FORBIDDEN`、`NOT_FOUND`、`INVALID_STATUS`

## 9. 管理員

### 35. POST /staff/departments

新增科別。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 科別名稱，不可重複 |
| `description` | 字串 | 否 | 科別介紹 |

**請求範例**

```http
POST /api/staff/departments HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "皮膚科",
  "description": "濕疹、痘痘、皮膚過敏"
}
```

**回應 201 Created**

```json
{
  "dept_id": 5,
  "name": "皮膚科",
  "description": "濕疹、痘痘、皮膚過敏"
}
```

**可能的錯誤**：`VALIDATION_ERROR`

### 36. PUT /staff/departments/{id}

修改科別，只更新有傳入的欄位。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 否 | 科別名稱 |
| `description` | 字串 | 否 | 科別介紹 |

**請求範例**

```http
PUT /api/staff/departments/5 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "description": "濕疹、青春痘、皮膚過敏與異位性皮膚炎"
}
```

**回應 200 OK**

```json
{
  "dept_id": 5,
  "name": "皮膚科",
  "description": "濕疹、青春痘、皮膚過敏與異位性皮膚炎"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`

### 37. DELETE /staff/departments/{id}

刪除科別。科別仍有醫師時不能刪除。

- **權限**：管理員

**請求範例**

```http
DELETE /api/staff/departments/5 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "message": "科別已刪除"
}
```

**可能的錯誤**：`NOT_FOUND`、`IN_USE`

### 38. GET /staff/doctors

醫師列表，含停用帳號。

- **權限**：管理員

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `dept_id` | 整數 | 否 | 科別 |

**請求範例**

```http
GET /api/staff/doctors HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "doctor_id": 1,
      "user_id": 3,
      "name": "張志明",
      "email": "doctor01@example.com",
      "title": "主治醫師",
      "is_active": 1,
      "department": {
        "dept_id": 1,
        "name": "家醫科"
      }
    }
  ],
  "total": 4
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 39. POST /staff/doctors

新增醫師，同時建立醫師登入帳號。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 姓名 |
| `email` | 字串 | 是 | 登入帳號 |
| `password` | 字串 | 是 | 8 碼以上 |
| `dept_id` | 整數 | 是 | 科別 |
| `title` | 字串 | 否 | 職稱 |

**請求範例**

```http
POST /api/staff/doctors HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "周雅文",
  "email": "doctor05@example.com",
  "password": "Clinic2026",
  "dept_id": 2,
  "title": "主治醫師"
}
```

**回應 201 Created**

```json
{
  "doctor_id": 5,
  "user_id": 23,
  "name": "周雅文",
  "email": "doctor05@example.com",
  "title": "主治醫師",
  "is_active": 1,
  "department": {
    "dept_id": 2,
    "name": "內科"
  }
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`EMAIL_EXISTS`

### 40. PUT /staff/doctors/{id}

修改醫師資料或停用帳號。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 否 | 姓名 |
| `dept_id` | 整數 | 否 | 科別 |
| `title` | 字串 | 否 | 職稱 |
| `is_active` | 0 或 1 | 否 | 0 表示停用 |

**請求範例**

```http
PUT /api/staff/doctors/5 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "主任醫師"
}
```

**回應 200 OK**

```json
{
  "doctor_id": 5,
  "user_id": 23,
  "name": "周雅文",
  "email": "doctor05@example.com",
  "title": "主任醫師",
  "is_active": 1,
  "department": {
    "dept_id": 2,
    "name": "內科"
  }
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`

### 41. GET /staff/schedules

排班列表，含已結束與停診的門診及掛號人數。

- **權限**：管理員、櫃檯

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `date` | 日期 | 否 | 單日，與 from、to 擇一 |
| `from` | 日期 | 否 | 起始日，預設今天 |
| `to` | 日期 | 否 | 結束日，預設起始日後 6 天 |
| `doctor_id` | 整數 | 否 | 醫師 |

**請求範例**

```http
GET /api/staff/schedules?date=2026-12-22&doctor_id=4 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "schedule_id": 10,
      "schedule_date": "2026-12-22",
      "session_period": "morning",
      "quota": 30,
      "remaining": 26,
      "is_active": 1,
      "is_ended": false,
      "booked_count": 4,
      "checked_in_count": 3,
      "waiting": 1,
      "current_no": 2,
      "doctor": {
        "doctor_id": 4,
        "name": "陳雅婷",
        "title": "院長"
      },
      "department": {
        "dept_id": 4,
        "name": "耳鼻喉科"
      }
    }
  ],
  "total": 3
}
```

> 範例只列出前 1 筆。

**可能的錯誤**：`VALIDATION_ERROR`

### 42. POST /staff/schedules

新增門診。同一醫師同一天同一時段只能有一診。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `doctor_id` | 整數 | 是 | 醫師 |
| `schedule_date` | 日期 | 是 | 看診日期，不可早於今天 |
| `session_period` | 字串 | 是 | `morning`、`afternoon`、`evening` |
| `quota` | 整數 | 是 | 名額，1 以上 |

**請求範例**

```http
POST /api/staff/schedules HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "doctor_id": 4,
  "schedule_date": "2027-01-05",
  "session_period": "morning",
  "quota": 25
}
```

**回應 201 Created**

```json
{
  "schedule_id": 383,
  "schedule_date": "2027-01-05",
  "session_period": "morning",
  "quota": 25,
  "remaining": 25,
  "is_active": 1,
  "is_ended": false,
  "booked_count": 0,
  "checked_in_count": 0,
  "waiting": 0,
  "current_no": null,
  "doctor": {
    "doctor_id": 4,
    "name": "陳雅婷",
    "title": "院長"
  },
  "department": {
    "dept_id": 4,
    "name": "耳鼻喉科"
  }
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`SCHEDULE_CONFLICT`

### 43. PUT /staff/schedules/{id}

修改門診。`is_active` 設為 0 即停診：同一交易取消所有已預約、已報到的掛號並通知病患。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `doctor_id` | 整數 | 否 | 醫師 |
| `schedule_date` | 日期 | 否 | 看診日期，不可早於今天 |
| `session_period` | 字串 | 否 | `morning`、`afternoon`、`evening` |
| `quota` | 整數 | 否 | 名額，1 以上 |
| `is_active` | 0 或 1 | 否 | 0 表示停診 |

**請求範例**

```http
PUT /api/staff/schedules/383 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "quota": 30
}
```

**回應 200 OK**

```json
{
  "schedule_id": 383,
  "schedule_date": "2027-01-05",
  "session_period": "morning",
  "quota": 30,
  "remaining": 30,
  "is_active": 1,
  "is_ended": false,
  "booked_count": 0,
  "checked_in_count": 0,
  "waiting": 0,
  "current_no": null,
  "doctor": {
    "doctor_id": 4,
    "name": "陳雅婷",
    "title": "院長"
  },
  "department": {
    "dept_id": 4,
    "name": "耳鼻喉科"
  }
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`、`QUOTA_BELOW_BOOKED`、`SCHEDULE_LOCKED`、`SCHEDULE_CONFLICT`、`SCHEDULE_CLOSED`、`INVALID_STATUS`

### 44. DELETE /staff/schedules/{id}

刪除從未被掛號的門診。有過掛號時只能停診。

- **權限**：管理員

**請求範例**

```http
DELETE /api/staff/schedules/383 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "schedule_id": 383
}
```

**可能的錯誤**：`NOT_FOUND`、`IN_USE`

### 45. GET /staff/users

帳號列表。

- **權限**：管理員

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `role` | 字串 | 否 | `patient`、`counter`、`doctor`、`admin` |
| `q` | 字串 | 否 | 搜尋姓名或 email |
| `page` | 整數 | 否 | 頁碼，預設 1 |
| `per_page` | 整數 | 否 | 每頁筆數，預設 20，最多 100 |

**請求範例**

```http
GET /api/staff/users?role=counter HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "user_id": 2,
      "name": "林美華",
      "email": "counter01@example.com",
      "role": "counter",
      "phone": "0223450002",
      "is_active": 1,
      "created_at": "2026-09-23 09:00:00"
    }
  ],
  "total": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`

### 46. POST /staff/users

建立櫃檯或管理員帳號。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 姓名 |
| `email` | 字串 | 是 | 登入帳號 |
| `password` | 字串 | 是 | 8 碼以上 |
| `role` | 字串 | 是 | `counter`、`admin` |

**請求範例**

```http
POST /api/staff/users HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "吳佩珊",
  "email": "counter02@example.com",
  "password": "Clinic2026",
  "role": "counter"
}
```

**回應 201 Created**

```json
{
  "user_id": 24,
  "name": "吳佩珊",
  "email": "counter02@example.com",
  "role": "counter",
  "phone": null,
  "is_active": 1,
  "created_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`EMAIL_EXISTS`

### 47. PUT /staff/users/{id}

修改姓名、角色或停用帳號。不能修改自己的角色或停用自己。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 否 | 姓名 |
| `role` | 字串 | 否 | 只能在 `counter`、`admin` 之間調整 |
| `is_active` | 0 或 1 | 否 | 0 表示停用 |

**請求範例**

```http
PUT /api/staff/users/24 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "is_active": 0
}
```

**回應 200 OK**

```json
{
  "user_id": 24,
  "name": "吳佩珊",
  "email": "counter02@example.com",
  "role": "counter",
  "phone": null,
  "is_active": 0,
  "created_at": "2026-12-22 10:00:00"
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`FORBIDDEN`、`NOT_FOUND`

### 48. GET /staff/medicines

藥品列表，預設只列使用中的藥品。

- **權限**：管理員、醫師

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `include_inactive` | 1 | 否 | 包含停用藥品，只對管理員有效 |

**請求範例**

```http
GET /api/staff/medicines?include_inactive=1 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "data": [
    {
      "medicine_id": 1,
      "name": "普拿疼 500mg",
      "unit": "錠",
      "price": "6.00",
      "is_active": 1
    },
    {
      "medicine_id": 2,
      "name": "安眠鎮咳糖漿",
      "unit": "ml",
      "price": "12.00",
      "is_active": 1
    }
  ],
  "total": 8
}
```

> 範例只列出前 2 筆。

### 49. POST /staff/medicines

新增藥品。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 是 | 藥品名稱，不可重複 |
| `unit` | 字串 | 是 | 單位 |
| `price` | 數字或字串 | 是 | 每日劑量單價，最多兩位小數 |
| `is_active` | 0 或 1 | 否 | 預設 1 |

**請求範例**

```http
POST /api/staff/medicines HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "name": "維他命 C 500mg",
  "unit": "錠",
  "price": "3.50"
}
```

**回應 201 Created**

```json
{
  "medicine_id": 9,
  "name": "維他命 C 500mg",
  "unit": "錠",
  "price": "3.50",
  "is_active": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`

### 50. PUT /staff/medicines/{id}

修改或停用藥品。已開立處方的單價不受影響。

- **權限**：管理員

**請求欄位**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `name` | 字串 | 否 | 藥品名稱 |
| `unit` | 字串 | 否 | 單位 |
| `price` | 數字或字串 | 否 | 每日劑量單價 |
| `is_active` | 0 或 1 | 否 | 0 表示停用 |

**請求範例**

```http
PUT /api/staff/medicines/9 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "price": "4.00"
}
```

**回應 200 OK**

```json
{
  "medicine_id": 9,
  "name": "維他命 C 500mg",
  "unit": "錠",
  "price": "4.00",
  "is_active": 1
}
```

**可能的錯誤**：`VALIDATION_ERROR`、`NOT_FOUND`

### 51. GET /staff/dashboard

統計報表。`cancel_rate`、`online_ratio` 為 0 到 1 的小數。

- **權限**：管理員

**查詢參數**

| 名稱 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `from` | 日期 | 是 | 起始日 |
| `to` | 日期 | 是 | 結束日，期間最長 366 天 |

**請求範例**

```http
GET /api/staff/dashboard?from=2026-12-16&to=2026-12-22 HTTP/1.1
Authorization: Bearer <token>
```

**回應 200 OK**

```json
{
  "total": 356,
  "cancel_rate": 0.1236,
  "online_ratio": 0.5032,
  "avg_wait_minutes": 24.4,
  "by_department": [
    {
      "dept_id": 1,
      "name": "家醫科",
      "count": 107
    }
  ],
  "daily": [
    {
      "date": "2026-12-16",
      "count": 51
    }
  ]
}
```

`by_department` 與 `daily` 實際會列出所有科別與期間內每一天，範例只列第一筆。

**可能的錯誤**：`VALIDATION_ERROR`

## 10. 系統

### 52. GET /health

檢查服務與資料庫是否正常，並提供後端目前時間。資料庫無法連線時回傳 503 `SERVER_ERROR`。

- **權限**：公開

**請求範例**

```http
GET /api/health HTTP/1.1
```

**回應 200 OK**

```json
{
  "status": "ok",
  "now": "2026-12-22 10:00:00"
}
```
