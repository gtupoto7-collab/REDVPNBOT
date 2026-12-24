#!/usr/bin/env bash
set -euo pipefail

API_URL="${REDVPN_API_URL:-http://127.0.0.1:4010}"
ADMIN_TOKEN="${REDVPN_ADMIN_TOKEN:-change-me-in-prod}"
PAIR_CODE="${1:?Usage: $0 <PAIR_CODE>}"
OUT_FILE="${2:-/tmp/redvpn-orbot-bundle.json}"

curl -fsS -X POST "${API_URL}/api/pair/redeem" \
  -H "Content-Type: application/json" \
  -H "x-admin-token: ${ADMIN_TOKEN}" \
  -d "{\"code\":\"${PAIR_CODE}\"}" > "${OUT_FILE}"

echo "Saved binding bundle -> ${OUT_FILE}"
cat "${OUT_FILE}"
