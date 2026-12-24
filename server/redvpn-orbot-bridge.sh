#!/usr/bin/env bash
set -euo pipefail

# Postoyanen IP v REDVPN mrezata (ili loopback/LAN), koito klientite pisat v Orbot
BIND_IP="${REDVPN_ORBOT_BIND_IP:-10.66.0.1}"
SOCKS_PORT="${REDVPN_ORBOT_SOCKS_PORT:-19050}"
HTTP_PORT="${REDVPN_ORBOT_HTTP_PORT:-18118}"

# Kude e realniyat Orbot / Tor proxy (lokalno ili na drug vuzel)
TARGET_SOCKS="${REDVPN_ORBOT_TARGET_SOCKS:-127.0.0.1:9050}"
TARGET_HTTP="${REDVPN_ORBOT_TARGET_HTTP:-127.0.0.1:8118}"

if ! command -v socat >/dev/null 2>&1; then
  echo "Installing socat..."
  sudo apt-get update && sudo apt-get install -y socat
fi

pkill -f "socat.*TCP-LISTEN:${SOCKS_PORT},bind=${BIND_IP}" 2>/dev/null || true
pkill -f "socat.*TCP-LISTEN:${HTTP_PORT},bind=${BIND_IP}" 2>/dev/null || true

nohup socat "TCP-LISTEN:${SOCKS_PORT},bind=${BIND_IP},fork,reuseaddr" "TCP:${TARGET_SOCKS}" \
  > /tmp/redvpn-orbot-socks.log 2>&1 < /dev/null &

nohup socat "TCP-LISTEN:${HTTP_PORT},bind=${BIND_IP},fork,reuseaddr" "TCP:${TARGET_HTTP}" \
  > /tmp/redvpn-orbot-http.log 2>&1 < /dev/null &

sleep 0.5
echo "REDVPN -> Orbot bridge ACTIVE:"
echo "  SOCKS5: ${BIND_IP}:${SOCKS_PORT} -> ${TARGET_SOCKS}"
echo "  HTTP:   ${BIND_IP}:${HTTP_PORT} -> ${TARGET_HTTP}"
