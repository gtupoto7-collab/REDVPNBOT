#!/usr/bin/env bash
set -euo pipefail
API="${REDVPN_API_URL:-http://127.0.0.1:4010}"
TOK="${REDVPN_ADMIN_TOKEN:-dev-local-token-change-me}"

curl -fsS "${API}/api/pro/manifest" | head -c 400 && echo ""
CODE=$(curl -fsS -X POST "${API}/api/pair/issue" \
  -H "Content-Type: application/json" \
  -H "x-admin-token: ${TOK}" \
  -d '{"email":"pilot@redsoftwareteam.bg","deviceName":"s24-orbot","region":"bg-sofia"}' | node -e "const d=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(d.code||'')")
echo "Issued: ${CODE}"
curl -fsS -X POST "${API}/api/pair/redeem" \
  -H "Content-Type: application/json" \
  -d "{\"code\":\"${CODE}\"}" | head -c 400 && echo ""
