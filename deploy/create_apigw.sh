#!/usr/bin/env bash
# 在自己的電腦（Git Bash＋AWS CLI）執行：建立 API Gateway HTTP API，作為系統對外的 HTTPS 入口。
#
#   bash deploy/create_apigw.sh <EC2 公有 DNS> <ORIGIN_SECRET>
#
#   <EC2 公有 DNS>   例：ec2-3-222-111-10.compute-1.amazonaws.com（綁 Elastic IP 後的 DNS）
#   <ORIGIN_SECRET> 與 setup_ec2.sh 相同的共用密鑰（32 字元以上英數字）
#
# 建立的內容：
#   - HTTP API「clinic」，路由 ANY / 與 ANY /{proxy+}，以 HTTP_PROXY 轉到 http://<EC2>/
#   - 轉發時覆寫兩個標頭：X-Origin-Verify = 密鑰、X-Client-IP = 使用者 IP（$context.identity.sourceIp）
#   - $default stage 自動部署，節流：每秒 50 個請求、突發 100
# 已有同名 API 時只更新整合目標與標頭（可重複執行）。完成後印出 https 網址。
set -euo pipefail

EC2_DNS="${1:?用法：bash $0 <EC2 公有 DNS> <ORIGIN_SECRET>}"
SECRET="${2:?用法：bash $0 <EC2 公有 DNS> <ORIGIN_SECRET>}"
NAME=clinic
export AWS_REGION="${AWS_REGION:-us-east-1}"
export MSYS_NO_PATHCONV=1   # Git Bash 不要把 /{proxy} 這類參數轉成 Windows 路徑

PARAMS="{\"overwrite:header.X-Origin-Verify\":\"$SECRET\",\"overwrite:header.X-Client-IP\":\"\$context.identity.sourceIp\"}"

API_ID=$(aws apigatewayv2 get-apis --query "Items[?Name=='$NAME'].ApiId | [0]" --output text)
if [[ "$API_ID" == "None" ]]; then
  API_ID=$(aws apigatewayv2 create-api --name "$NAME" --protocol-type HTTP --query ApiId --output text)
  echo "==> 已建立 API $API_ID"
fi

upsert_route() {   # $1 路由  $2 轉發網址
  local key="$1" uri="$2" integ route
  route=$(aws apigatewayv2 get-routes --api-id "$API_ID" --query "Items[?RouteKey=='$key'].[RouteId,Target] | [0]" --output text)
  if [[ "$route" == "None" ]]; then
    integ=$(aws apigatewayv2 create-integration --api-id "$API_ID" --integration-type HTTP_PROXY \
      --integration-method ANY --integration-uri "$uri" --payload-format-version 1.0 \
      --request-parameters "$PARAMS" --query IntegrationId --output text)
    aws apigatewayv2 create-route --api-id "$API_ID" --route-key "$key" --target "integrations/$integ" >/dev/null
    echo "==> 已建立路由 $key → $uri"
  else
    integ="${route##*integrations/}"
    aws apigatewayv2 update-integration --api-id "$API_ID" --integration-id "$integ" \
      --integration-uri "$uri" --request-parameters "$PARAMS" >/dev/null
    echo "==> 已更新路由 $key → $uri"
  fi
}
upsert_route 'ANY /' "http://$EC2_DNS/"
upsert_route 'ANY /{proxy+}' "http://$EC2_DNS/{proxy}"

if aws apigatewayv2 get-stage --api-id "$API_ID" --stage-name '$default' >/dev/null 2>&1; then
  aws apigatewayv2 update-stage --api-id "$API_ID" --stage-name '$default' \
    --default-route-settings ThrottlingBurstLimit=100,ThrottlingRateLimit=50 >/dev/null
else
  aws apigatewayv2 create-stage --api-id "$API_ID" --stage-name '$default' --auto-deploy \
    --default-route-settings ThrottlingBurstLimit=100,ThrottlingRateLimit=50 >/dev/null
fi

URL=$(aws apigatewayv2 get-api --api-id "$API_ID" --query ApiEndpoint --output text)
echo "完成：$URL/"
