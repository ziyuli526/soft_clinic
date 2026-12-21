# 部署到 AWS Academy Learner Lab

全部在 **us-east-1** 操作。Learner Lab 不允許 CloudFront，對外 HTTPS 入口改用 API Gateway HTTP API。

```
瀏覽器 ──HTTPS──▶ API Gateway HTTP API（xxxx.execute-api.us-east-1.amazonaws.com，節流 50 req/s、突發 100）
                    轉發時加上 X-Origin-Verify（共用密鑰）與 X-Client-IP（使用者 IP）
                 ──HTTP:80──▶ EC2（Elastic IP）nginx
                                ├─ /api/*  ─▶ gunicorn 127.0.0.1:8000 ─▶ RDS MariaDB 10.11 :3306（不對外）
                                └─ 其他    ─▶ /opt/clinic/frontend（前端 dist，前端路由回 index.html）
```

- 前端與 API 在同一個網域，前端呼叫相對路徑 `/api`，不需要 CORS。
- nginx 只接受帶正確 `X-Origin-Verify` 的請求，直接連 EC2 的 IP 一律 403，所以 HTTPS 與節流無法被繞過。
- RDS 安全群組只允許 EC2 的安全群組連 3306；EC2 的 SSH 只開給管理者 IP。

## 檔案

| 檔案 | 在哪裡執行 | 用途 |
|---|---|---|
| `deploy_backend.sh` | 自己電腦（Git Bash） | 打包 `backend/ db/ deploy/` 上傳到 EC2 `/opt/clinic`，保留 `db.ini`，重啟服務 |
| `setup_ec2.sh` | EC2（sudo，第一次） | 安裝套件與 venv、建立 `db.ini`（隨機 jwt_secret）、寫入共用密鑰、安裝 nginx 與 systemd 服務 |
| `init_db.sh` | EC2 | `check` 測連線；`reset` 重建資料庫（schema＋seed）；`demo` 再載入展示資料並檢查 |
| `deploy_frontend.sh` | 自己電腦 | `npm run build` 後上傳到 EC2 `/opt/clinic/frontend` |
| `create_apigw.sh` | 自己電腦（AWS CLI） | 建立或更新 API Gateway，印出 https 網址 |
| `nginx.conf`、`clinic.service` | 由 setup 安裝 | nginx 設定、gunicorn 的 systemd unit |

## 準備

- Learner Lab **Start Lab**，把 **AWS Details → AWS CLI** 的內容貼到 `~/.aws/credentials`（每次 Start Lab 都要重貼）。
- 自己電腦要有 Git Bash、Node.js 20+、AWS CLI v2。
- 產生兩個密鑰並自己保存（不要進版控）：RDS 密碼、API Gateway 共用密鑰（32 字元以上英數字）：
  ```bash
  python -c "import secrets;print(secrets.token_hex(24))"
  ```

## 步驟

以下指令在專案根目錄的 Git Bash 執行，`export AWS_REGION=us-east-1 MSYS_NO_PATHCONV=1`。

**1. 金鑰對與安全群組**

```bash
aws ec2 create-key-pair --key-name clinic-deploy --query KeyMaterial --output text > ~/.ssh/clinic-deploy.pem
chmod 400 ~/.ssh/clinic-deploy.pem
VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId" --output text)
EC2SG=$(aws ec2 create-security-group --group-name clinic-ec2-sg --description "clinic api server" --vpc-id $VPC --query GroupId --output text)
RDSSG=$(aws ec2 create-security-group --group-name clinic-rds-sg --description "clinic database" --vpc-id $VPC --query GroupId --output text)
aws ec2 authorize-security-group-ingress --group-id $EC2SG --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --group-id $EC2SG --protocol tcp --port 22 --cidr $(curl -s https://checkip.amazonaws.com)/32
aws ec2 authorize-security-group-ingress --group-id $RDSSG --protocol tcp --port 3306 --source-group $EC2SG
```

port 80 開給所有來源是因為 API Gateway 沒有固定 IP；未帶共用密鑰的請求由 nginx 擋下。

**2. RDS（約 10 分鐘）**

```bash
aws rds create-db-parameter-group --db-parameter-group-name clinic-mariadb1011 \
  --db-parameter-group-family mariadb10.11 --description "clinic utf8mb4"
aws rds modify-db-parameter-group --db-parameter-group-name clinic-mariadb1011 --parameters \
  "ParameterName=character_set_server,ParameterValue=utf8mb4,ApplyMethod=immediate" \
  "ParameterName=collation_server,ParameterValue=utf8mb4_unicode_ci,ApplyMethod=immediate" \
  "ParameterName=time_zone,ParameterValue=Asia/Taipei,ApplyMethod=immediate"
aws rds create-db-instance --db-instance-identifier clinic-db --engine mariadb --engine-version 10.11 \
  --db-instance-class db.t3.micro --allocated-storage 20 --storage-type gp3 \
  --master-username admin --master-user-password '<RDS 密碼>' --vpc-security-group-ids $RDSSG \
  --db-parameter-group-name clinic-mariadb1011 --no-publicly-accessible --backup-retention-period 1
```

**3. EC2 與 Elastic IP**

```bash
AMI=$(aws ssm get-parameter --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query Parameter.Value --output text)
IID=$(aws ec2 run-instances --image-id $AMI --instance-type t3.small --key-name clinic-deploy \
  --security-group-ids $EC2SG --iam-instance-profile Name=LabInstanceProfile \
  --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=16,VolumeType=gp3}" \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=clinic-api}]" --query "Instances[0].InstanceId" --output text)
aws ec2 wait instance-running --instance-ids $IID
ALLOC=$(aws ec2 allocate-address --domain vpc --query AllocationId --output text)
aws ec2 associate-address --instance-id $IID --allocation-id $ALLOC
aws ec2 describe-instances --instance-ids $IID --query "Reservations[0].Instances[0].[PublicIpAddress,PublicDnsName]" --output text
```

記下 Elastic IP（`<EIP>`）與公有 DNS（`<EC2 DNS>`）。

**4. 後端**

```bash
bash deploy/deploy_backend.sh <EIP> ~/.ssh/clinic-deploy.pem
ssh -i ~/.ssh/clinic-deploy.pem ubuntu@<EIP>
sudo bash /opt/clinic/deploy/setup_ec2.sh        # 依序輸入 RDS 端點、帳號、密碼、共用密鑰
bash /opt/clinic/deploy/init_db.sh check         # 確認版本、utf8mb4、時區 +08:00、今天是台灣日期
bash /opt/clinic/deploy/init_db.sh demo          # 建立資料庫並載入展示資料（輸入 yes）
```

`setup_ec2.sh` 最後的 health 檢查會連資料庫，第一次執行時資料庫還沒建立會回 503，跑完 `init_db.sh demo` 後 `curl -s http://127.0.0.1/api/health` 應為 `{"status":"ok",...}`。

**5. 前端與 API Gateway**

```bash
bash deploy/deploy_frontend.sh <EIP> ~/.ssh/clinic-deploy.pem
bash deploy/create_apigw.sh <EC2 DNS> '<共用密鑰>'      # 印出 https://xxxx.execute-api.us-east-1.amazonaws.com/
```

**6. 驗證**

```bash
U=https://xxxx.execute-api.us-east-1.amazonaws.com
curl -s $U/api/health                                   # {"status":"ok",...}
curl -s -X POST $U/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"Passw0rd!"}'   # 回傳 token
curl -s -o /dev/null -w '%{http_code}\n' http://<EIP>/api/health   # 403：繞過 API Gateway 直連被擋
```

瀏覽器開 `$U/`，用 README 的展示帳號登入，在子頁面按 F5 應正常顯示。

## 之後更新

- 後端：`bash deploy/deploy_backend.sh <EIP> ~/.ssh/clinic-deploy.pem`
- 前端：`bash deploy/deploy_frontend.sh <EIP> ~/.ssh/clinic-deploy.pem`
- 展示日期：seed 的排班是建立當天起 7 天，超過就在 EC2 上重跑 `init_db.sh demo`。

## 重新 Start Lab 後

1. EC2 `clinic-api`、RDS `clinic-db` 若停止就啟動（`aws ec2 start-instances`、`aws rds start-db-instance`）；Elastic IP 綁定不會消失，API Gateway 不用改。
2. 自己的 IP 變了的話，更新 `clinic-ec2-sg` 的 SSH 規則。
3. `curl -s $U/api/health` 確認。

## 疑難排解

| 症狀 | 檢查 |
|---|---|
| API Gateway 回 `{"message":"Internal Server Error"}` 或 503 | API Gateway 連不到 EC2：EC2 停止、安全群組沒開 80、`create_apigw.sh` 填的不是目前的 EC2 DNS |
| 回 403 的 nginx 頁面 | 共用密鑰不一致：重跑 `create_apigw.sh`，或在 EC2 上 `sudo ORIGIN_SECRET=<密鑰> bash /opt/clinic/deploy/setup_ec2.sh` |
| `/api/health` 回 503 `SERVICE_UNAVAILABLE` | 連不到資料庫：RDS 停止、`db.ini` 密碼錯；`bash /opt/clinic/deploy/init_db.sh check` |
| 回 500 | `sudo journalctl -u clinic -n 100` 看 Python 例外 |
| `ExpiredToken`（AWS CLI） | Learner Lab token 過期，重貼 `~/.aws/credentials` |
| `setup_ec2.sh` 報 `$'\r': command not found` | 腳本是 CRLF；`deploy/.gitattributes` 已強制 LF，或在 EC2 `sed -i 's/\r$//' /opt/clinic/deploy/*.sh` |

## 刪除全部資源

依序：API Gateway（`aws apigatewayv2 delete-api`）→ EC2 terminate → release Elastic IP（沒 release 會繼續收費）→ RDS 刪除（不建 final snapshot）→ 參數群組 → `clinic-rds-sg` → `clinic-ec2-sg` → 金鑰對。
