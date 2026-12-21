# 部署到 AWS Academy Learner Lab

```
瀏覽器 ──HTTPS──▶ API Gateway（節流 50 req/s）──HTTP──▶ EC2 nginx ─┬─ /api ─▶ gunicorn ─▶ RDS MariaDB（不對外）
                  帶共用密鑰 X-Origin-Verify                        └─ 其他 ─▶ 前端靜態檔
```

- Learner Lab 不允許 CloudFront，HTTPS 入口用 API Gateway；前端與 API 同網域，不需要 CORS。
- nginx 只接受帶正確共用密鑰的請求，直連 EC2 一律 403。RDS 只允許 EC2 連線，SSH 只開給部署者 IP。

## 部署（一個指令）

需要 Git Bash、Node.js 20+、AWS CLI v2。

1. Learner Lab **Start Lab**，把 **AWS Details → AWS CLI** 的內容貼到 `~/.aws/credentials`。
2. 在專案根目錄執行：

   ```bash
   bash deploy/provision.sh
   ```

   約 15 分鐘（多數時間在等 RDS 建立），最後印出 `https://xxxx.execute-api.us-east-1.amazonaws.com/`。

已存在的資源會沿用，所以之後**更新程式、重新 Start Lab 後啟動停止的 EC2／RDS，也都是重跑同一個指令**；資料庫已存在時不會重建。

密鑰（RDS 密碼、共用密鑰）自動產生並存在 `~/.clinic-aws/<帳號>.env`，SSH 金鑰在 `~/.ssh/clinic-deploy.pem`，都不進版控。

## 常用操作

| 要做的事 | 指令 |
|---|---|
| 只更新後端 | `bash deploy/deploy_backend.sh <EIP> ~/.ssh/clinic-deploy.pem` |
| 只更新前端 | `bash deploy/deploy_frontend.sh <EIP> ~/.ssh/clinic-deploy.pem` |
| 重建展示資料（排班只到建立日起 7 天） | `ssh -i ~/.ssh/clinic-deploy.pem ubuntu@<EIP> 'echo yes \| bash /opt/clinic/deploy/init_db.sh demo'` |
| 看後端日誌 | `ssh -i ~/.ssh/clinic-deploy.pem ubuntu@<EIP> 'sudo journalctl -u clinic -n 100'` |

## 其他檔案

`setup_ec2.sh`（EC2 初始設定）、`init_db.sh`（資料庫檢查與重建）、`create_apigw.sh`（API Gateway）、`nginx.conf`、`clinic.service` 都由 `provision.sh` 呼叫或安裝，不需要個別執行。

## 疑難排解

| 症狀 | 檢查 |
|---|---|
| 網址回 `Internal Server Error` 或 503 | EC2 停止或安全群組沒開 80：重跑 `provision.sh` |
| `/api/health` 回 `SERVICE_UNAVAILABLE` | RDS 停止或 `db.ini` 錯：`ssh ... 'bash /opt/clinic/deploy/init_db.sh check'` |
| 回 500 | 看後端日誌中的 Python 例外 |
| SSH timeout | 自己的 IP 變了：重跑 `provision.sh` 會加上目前 IP |
| `ExpiredToken` | Learner Lab token 過期，重貼 `~/.aws/credentials` |

## 刪除全部資源

API Gateway → EC2 terminate → release Elastic IP（沒 release 會繼續收費）→ RDS（不建 final snapshot）→ 參數群組 `clinic-mariadb1011` → `clinic-rds-sg` → `clinic-ec2-sg` → 金鑰對 `clinic-deploy`。
