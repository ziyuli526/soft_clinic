#!/usr/bin/env bash
# build 前端並上傳到 EC2 的 /opt/clinic/frontend，由 nginx 提供（使用者經 API Gateway 存取）。
#
#   bash deploy/deploy_frontend_ec2.sh <EC2 主機> [pem 路徑]
set -euo pipefail
HOST="${1:?用法：bash $0 <EC2 主機> [pem 路徑]}"
PEM="${2:-$HOME/.ssh/labsuser.pem}"
SSH_OPTS=(-i "$PEM" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15)
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL_TGZ="${TMPDIR:-/tmp}/clinic-frontend.tgz"

cd "$REPO_ROOT/frontend"
[[ -d node_modules ]] || npm ci
npm run build
tar -czf "$LOCAL_TGZ" -C dist .
scp "${SSH_OPTS[@]}" "$LOCAL_TGZ" "ubuntu@$HOST:/tmp/clinic-frontend.tgz"
ssh "${SSH_OPTS[@]}" "ubuntu@$HOST" 'set -e; sudo mkdir -p /opt/clinic/frontend.new; sudo tar -xzf /tmp/clinic-frontend.tgz -C /opt/clinic/frontend.new; sudo rm -rf /opt/clinic/frontend; sudo mv /opt/clinic/frontend.new /opt/clinic/frontend; rm -f /tmp/clinic-frontend.tgz; curl -fsS -o /dev/null -w "index.html %{http_code}\n" http://127.0.0.1/'
echo "完成：前端已更新（網址為 API Gateway 的 https 網址）"
