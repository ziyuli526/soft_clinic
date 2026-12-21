#!/usr/bin/env bash
# 一個指令完成 AWS 部署（在自己電腦的 Git Bash 執行，需要 AWS CLI、Node.js）：
#
#   bash deploy/provision.sh
#
# 依序建立（已存在的資源會沿用，可重複執行）：
#   金鑰對 clinic-deploy → 安全群組 clinic-ec2-sg／clinic-rds-sg → RDS 參數群組與 clinic-db
#   → EC2 clinic-api＋Elastic IP → 上傳後端並執行 setup_ec2.sh → 第一次時載入展示資料
#   → 上傳前端 → API Gateway。最後印出 https 網址。
#
# 密鑰（RDS 密碼、API Gateway 共用密鑰）第一次自動產生，存在 ~/.clinic-aws/<帳號>.env，不進版控。
# SSH 金鑰存在 ~/.ssh/clinic-deploy.pem。
set -euo pipefail

export AWS_REGION="${AWS_REGION:-us-east-1}"
export MSYS_NO_PATHCONV=1
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PEM="$HOME/.ssh/clinic-deploy.pem"
SSH_OPTS=(-i "$PEM" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10)

step() { echo; echo "==> $*"; }
aws_q() { aws "$@" --output text; }

step "AWS 帳號"
ACCOUNT=$(aws_q sts get-caller-identity --query Account)
echo "    $ACCOUNT（$AWS_REGION）"

SECRETS="$HOME/.clinic-aws/$ACCOUNT.env"
if [[ ! -f "$SECRETS" ]]; then
  mkdir -p "$(dirname "$SECRETS")"
  gen() { python -c "import secrets,string;a=string.ascii_letters+string.digits;print(''.join(secrets.choice(a) for _ in range($1)))"; }
  printf 'RDS_PASSWORD=%s\nORIGIN_SECRET=%s\n' "$(gen 24)" "$(gen 48)" > "$SECRETS"
  chmod 600 "$SECRETS"
  echo "    已產生密鑰：$SECRETS"
fi
# shellcheck disable=SC1090
source "$SECRETS"

step "金鑰對 clinic-deploy"
if ! aws ec2 describe-key-pairs --key-names clinic-deploy >/dev/null 2>&1; then
  mkdir -p "$HOME/.ssh"
  aws_q ec2 create-key-pair --key-name clinic-deploy --query KeyMaterial > "$PEM"
  chmod 400 "$PEM"
  echo "    已建立：$PEM"
elif [[ ! -f "$PEM" ]]; then
  echo "    AWS 上已有 clinic-deploy，但本機沒有 $PEM：刪除金鑰對（aws ec2 delete-key-pair --key-name clinic-deploy）後重跑" >&2
  exit 1
fi

step "安全群組"
VPC=$(aws_q ec2 describe-vpcs --filters Name=isDefault,Values=true --query "Vpcs[0].VpcId")
sg_id() {   # $1 名稱  $2 說明
  local id
  id=$(aws_q ec2 describe-security-groups --filters Name=group-name,Values="$1" Name=vpc-id,Values="$VPC" --query "SecurityGroups[0].GroupId")
  if [[ "$id" == "None" ]]; then
    id=$(aws_q ec2 create-security-group --group-name "$1" --description "$2" --vpc-id "$VPC" --query GroupId)
  fi
  echo "$id"
}
allow() { aws ec2 authorize-security-group-ingress "$@" >/dev/null 2>&1 || true; }   # 規則已存在時忽略
EC2SG=$(sg_id clinic-ec2-sg "clinic api server")
RDSSG=$(sg_id clinic-rds-sg "clinic database")
MYIP=$(curl -s https://checkip.amazonaws.com)
allow --group-id "$EC2SG" --protocol tcp --port 80 --cidr 0.0.0.0/0     # 未帶共用密鑰的請求由 nginx 擋下
allow --group-id "$EC2SG" --protocol tcp --port 22 --cidr "$MYIP/32"
allow --group-id "$RDSSG" --protocol tcp --port 3306 --source-group "$EC2SG"
echo "    $EC2SG（80 對外、22 只給 $MYIP）、$RDSSG（3306 只給 EC2）"

step "RDS clinic-db"
if ! aws rds describe-db-parameter-groups --db-parameter-group-name clinic-mariadb1011 >/dev/null 2>&1; then
  aws rds create-db-parameter-group --db-parameter-group-name clinic-mariadb1011 \
    --db-parameter-group-family mariadb10.11 --description "clinic utf8mb4" >/dev/null
  aws rds modify-db-parameter-group --db-parameter-group-name clinic-mariadb1011 --parameters \
    "ParameterName=character_set_server,ParameterValue=utf8mb4,ApplyMethod=immediate" \
    "ParameterName=collation_server,ParameterValue=utf8mb4_unicode_ci,ApplyMethod=immediate" \
    "ParameterName=time_zone,ParameterValue=Asia/Taipei,ApplyMethod=immediate" >/dev/null
fi
STATUS=$(aws_q rds describe-db-instances --db-instance-identifier clinic-db --query "DBInstances[0].DBInstanceStatus" 2>/dev/null || echo missing)
if [[ "$STATUS" == "missing" ]]; then
  aws rds create-db-instance --db-instance-identifier clinic-db --engine mariadb --engine-version 10.11 \
    --db-instance-class db.t3.micro --allocated-storage 20 --storage-type gp3 \
    --master-username admin --master-user-password "$RDS_PASSWORD" --vpc-security-group-ids "$RDSSG" \
    --db-parameter-group-name clinic-mariadb1011 --no-publicly-accessible --backup-retention-period 1 >/dev/null
  echo "    建立中（約 10 分鐘，下面先建 EC2）"
elif [[ "$STATUS" == "stopped" ]]; then
  aws rds start-db-instance --db-instance-identifier clinic-db >/dev/null
  echo "    啟動中"
else
  echo "    $STATUS"
fi

step "EC2 clinic-api"
IID=$(aws_q ec2 describe-instances --filters Name=tag:Name,Values=clinic-api \
  Name=instance-state-name,Values=pending,running,stopping,stopped --query "Reservations[0].Instances[0].InstanceId")
if [[ "$IID" == "None" ]]; then
  AMI=$(aws_q ssm get-parameter --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query Parameter.Value)
  IID=$(aws_q ec2 run-instances --image-id "$AMI" --instance-type t3.small --key-name clinic-deploy \
    --security-group-ids "$EC2SG" --iam-instance-profile Name=LabInstanceProfile \
    --block-device-mappings "DeviceName=/dev/sda1,Ebs={VolumeSize=16,VolumeType=gp3}" \
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=clinic-api}]" --query "Instances[0].InstanceId")
  echo "    已建立 $IID"
else
  aws ec2 start-instances --instance-ids "$IID" >/dev/null 2>&1 || true
fi
aws ec2 wait instance-running --instance-ids "$IID"
if [[ $(aws_q ec2 describe-addresses --filters Name=instance-id,Values="$IID" --query "length(Addresses)") == 0 ]]; then
  ALLOC=$(aws_q ec2 allocate-address --domain vpc --query AllocationId)
  aws ec2 associate-address --instance-id "$IID" --allocation-id "$ALLOC" >/dev/null
fi
read -r EIP EC2_DNS <<<"$(aws_q ec2 describe-instances --instance-ids "$IID" \
  --query "Reservations[0].Instances[0].[PublicIpAddress,PublicDnsName]")"
echo "    $IID  $EIP  $EC2_DNS"
for _ in $(seq 1 30); do ssh "${SSH_OPTS[@]}" "ubuntu@$EIP" true 2>/dev/null && break; sleep 5; done

step "等待 RDS"
aws rds wait db-instance-available --db-instance-identifier clinic-db
DB_HOST=$(aws_q rds describe-db-instances --db-instance-identifier clinic-db --query "DBInstances[0].Endpoint.Address")
echo "    $DB_HOST"

step "後端"
bash "$DEPLOY_DIR/deploy_backend.sh" "$EIP" "$PEM" || true   # 第一次部署時 health 還不會過，由下面的 setup 處理
ssh "${SSH_OPTS[@]}" "ubuntu@$EIP" bash -s <<REMOTE
set -e
sudo DB_HOST='$DB_HOST' DB_USER=admin DB_PASSWORD='$RDS_PASSWORD' ORIGIN_SECRET='$ORIGIN_SECRET' \
  bash /opt/clinic/deploy/setup_ec2.sh >/tmp/clinic-setup.log 2>&1 || true
if bash /opt/clinic/deploy/init_db.sh check | grep -q '尚未建立'; then
  echo yes | bash /opt/clinic/deploy/init_db.sh demo | tail -2
else
  echo "    資料庫已存在，不重建（要重建：bash /opt/clinic/deploy/init_db.sh demo）"
fi
curl -fsS http://127.0.0.1/api/health && echo
REMOTE

step "前端"
bash "$DEPLOY_DIR/deploy_frontend.sh" "$EIP" "$PEM" | tail -1

step "API Gateway"
bash "$DEPLOY_DIR/create_apigw.sh" "$EC2_DNS" "$ORIGIN_SECRET" | tail -1
URL=$(aws_q apigatewayv2 get-apis --query "Items[?Name=='clinic'].ApiEndpoint | [0]")

step "驗證"
sleep 2
echo "    $URL/api/health → $(curl -s "$URL/api/health")"
echo "    直連 http://$EIP/api/health → $(curl -s -m 8 -o /dev/null -w '%{http_code}' "http://$EIP/api/health")（應為 403）"
echo
echo "完成：$URL/"
