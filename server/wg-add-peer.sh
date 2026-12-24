#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-wg0}"
CLIENT_NAME="${2:-client1}"
CLIENT_IP="${3:-10.66.0.2/32}"

umask 077
PRIV_KEY=$(wg genkey)
PUB_KEY=$(printf "%s" "$PRIV_KEY" | wg pubkey)
SERVER_PUB_KEY=$(wg show "$IFACE" public-key)
SERVER_ENDPOINT="${REDVPN_ENDPOINT:-YOUR_VPS_IP:51820}"

wg set "$IFACE" peer "$PUB_KEY" allowed-ips "$CLIENT_IP"

cat <<CONF
[Interface]
PrivateKey = ${PRIV_KEY}
Address = ${CLIENT_IP}
DNS = 1.1.1.1, 9.9.9.9

[Peer]
PublicKey = ${SERVER_PUB_KEY}
Endpoint = ${SERVER_ENDPOINT}
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
CONF
