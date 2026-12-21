# soft_clinic

診所線上掛號與候診系統（SE 第 6 組）。

線上測試：https://ts9s7ggpgk.execute-api.us-east-1.amazonaws.com/ （AWS Learner Lab 未啟動時無法連線）

## 測試帳號

密碼皆為 `Passw0rd!`。

| 角色 | 帳號 |
|---|---|
| 管理員 | `admin@example.com` |
| 櫃檯 | `counter01@example.com` |
| 醫師 | `doctor01@example.com`～`doctor04@example.com` |
| 病患 | `patient01@example.com`～`patient10@example.com` |

## 開發環境

| 項目 | 版本 |
|---|---|
| Python | 3.10 以上（Flask 3、PyMySQL、bcrypt、PyJWT，見 `backend/requirements.txt`） |
| MariaDB | 10.11 |
| Node.js | 20 LTS 以上（React 18、TypeScript、Vite、antd 5） |

| 設定 | 位置 |
|---|---|
| 資料庫連線 | `backend/db.ini`（由 `backend/db.ini.example` 複製）的 `[mysql]` 段：host、port、user、password、database |
| 前端 API 位址 | `frontend/.env`（由 `frontend/.env.example` 複製）的 `VITE_API_BASE_URL`，預設 `/api`；程式在 `frontend/src/services/api.ts` |

| 資料夾 | 內容 |
|---|---|
| `frontend/` | React 18、TypeScript、Vite、antd 5 |
| `backend/` | REST API（Flask 3、PyMySQL、bcrypt、PyJWT），全部掛在 `/api` 底下 |
| `db/` | `schema.sql` 建表、`seed.sql` 初始資料、`demo.sql` 展示資料（資料庫的唯一來源） |
| `docs/spec.md` | 規格：畫面、資料表、API、錯誤代碼、狀態轉換 |
| `deploy/` | AWS 部署腳本與步驟（API Gateway → EC2 → RDS），見 `deploy/README.md` |
| `03_database_dump.sql` | 一鍵匯入的還原檔，由 `backend/scripts/export_dump.py` 從 `db/` 產生，請勿手動修改 |

## 後端

```bash
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # macOS／Linux：.venv/bin/pip
cp db.ini.example db.ini                              # 依自己的資料庫修改；db.ini 不進版控
.venv/Scripts/python scripts/reset_db.py              # 建立資料庫並載入 seed
.venv/Scripts/python scripts/load_demo.py             # （選用）改載入展示資料
.venv/Scripts/python scripts/export_dump.py           # 改了 db/ 之後重新產生 03_database_dump.sql
.venv/Scripts/python app.py                           # http://127.0.0.1:5000/api
```

測試（使用獨立的測試資料庫 `clinic_test` 與固定資料 `tests/fixture.sql`，不影響開發資料）：

```bash
.venv/Scripts/python -m pytest -q
```

## 前端

先照上一節啟動後端（port 5000），再：

```bash
cd frontend
npm install
npm run dev                                           # http://localhost:5173
```

開發時 `vite.config.ts` 把 `/api` 轉給 `http://127.0.0.1:5000`，不需要另外設定 `.env`。後端放在其他網址時，在 `frontend/.env` 設定 `VITE_API_BASE_URL` 後重新 build。

## 部署

正式環境為 API Gateway（HTTPS）→ EC2（nginx、gunicorn）→ RDS（MariaDB），一個指令建立全部資源，步驟見 `deploy/README.md`。

## 團隊分工

| 成員 | 角色 | 負責內容 | 比例 |
|---|---|---|---|
| 朱奕諾 | 整合 | 需求與規格（`docs/spec.md`）、前後端整合與 code review、AWS 部署 | 25% |
| 黎子瑜 | 後端 | REST API、JWT 與角色權限、掛號／報到／叫號的交易與狀態轉換、API 文件 | 25% |
| 李欣員 | 資料庫 | ERD、資料表與索引設計（PK、FK、級聯規則、3NF）、初始與展示資料、資料庫匯出檔 | 25% |
| 李沅霆 | 前端 | 病患／櫃檯／醫師／管理員各畫面、手機版面、叫號看板、期末簡報 | 25% |
