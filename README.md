# soft_clinic

診所線上掛號與候診系統（SE 第 6 組）。

線上測試：https://ts9s7ggpgk.execute-api.us-east-1.amazonaws.com/ （帳號見下方「展示帳號」；AWS Learner Lab 未啟動時無法連線）

| 資料夾 | 內容 |
|---|---|
| `frontend/` | React 18、TypeScript、Vite、antd 5 |
| `backend/` | REST API（Flask 3、PyMySQL、bcrypt、PyJWT），全部掛在 `/api` 底下 |
| `db/` | `schema.sql` 建表、`seed.sql` 初始資料、`demo.sql` 展示資料（資料庫的唯一來源） |
| `docs/spec.md` | 規格：畫面、資料表、API、錯誤代碼、狀態轉換 |
| `deploy/` | AWS 部署腳本與步驟（API Gateway → EC2 → RDS），見 `deploy/README.md` |
| `03_database_dump.sql` | 一鍵匯入的還原檔，由 `backend/scripts/export_dump.py` 從 `db/` 產生，請勿手動修改 |

## 後端

需要 Python 3.10 以上、MariaDB 10.11。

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

展示帳號密碼皆為 `Passw0rd!`：管理員 `admin@example.com`、櫃檯 `counter01@example.com`、醫師 `doctor01@example.com`～`doctor04@example.com`、病患 `patient01@example.com`～`patient10@example.com`。

## 前端

需要 Node.js 20 以上。先照上一節啟動後端（port 5000），再：

```bash
cd frontend
npm install
npm run dev                                           # http://localhost:5173
```

開發時 `vite.config.ts` 把 `/api` 轉給 `http://127.0.0.1:5000`，不需要另外設定 `.env`。
