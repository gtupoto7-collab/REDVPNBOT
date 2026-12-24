#!/usr/bin/env bash
set -euo pipefail

API_URL="${REDVPN_API_URL:-http://127.0.0.1:4010}"
TOKEN="${REDVPN_ADMIN_TOKEN:-change-me-in-prod}"
TEST_EMAIL="${1:-pilot@redsoftwareteam.bg}"
TEST_PUBKEY="${2:-$(wg genkey | wg pubkey)}"

echo "1. Health check..."
curl -fsS "$API_URL/health" && echo ""

echo "2. Register device..."
CREATED_JSON=$(curl -fsS -X POST "$API_URL/api/devices" \
  -H "Content-Type: application/json" \
  -H "x-admin-token: $TOKEN" \
  -d "{\"email\":\"$TEST_EMAIL\",\"deviceName\":\"test-node-1\",\"wgPublicKey\":\"$TEST_PUBKEY\",\"region\":\"eu-central\"}")
echo "$CREATED_JSON"

DEV_ID=$(printf "%s" "$CREATED_JSON" | node -e "const d = JSON.parse(require('fs').readFileSync(0,'utf8')); console.log(d.device?.id ?? '');")

echo "3. List devices..."
curl -fsS "$API_URL/api/devices" -H "x-admin-token: $TOKEN" && echo ""

if [ -n "$DEV_ID" ]; then
  echo "4. Revoke device #$DEV_ID..."
  curl -fsS -X POST "$API_URL/api/devices/$DEV_ID/revoke" -H "x-admin-token: $TOKEN" && echo ""
fi
