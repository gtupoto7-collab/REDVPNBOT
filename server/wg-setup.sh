#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-wg0}"
WG_IP="${2:-10.66.0.1/24}"
WG_PORT="${3:-51820}"
WAN_IFACE="${4:-$(ip route show default | awk '/default/ {print $5; exit}')}"

mkdir -p /etc/wireguard
umask 077

if [ ! -f "/etc/wireguard/${IFACE}_private.key" ]; then
  wg genkey | tee "/etc/wireguard/${IFACE}_private.key" | wg pubkey > "/etc/wireguard/${IFACE}_public.key"
fi

PRIV_KEY=$(cat "/etc/wireguard/${IFACE}_private.key")

cat <<CONF > "/etc/wireguard/${IFACE}.conf"
[Interface]
Address = ${WG_IP}
ListenPort = ${WG_PORT}
PrivateKey = ${PRIV_KEY}
SaveConfig = false

PostUp = sysctl -w net.ipv4.ip_forward=1 >/dev/null; iptables -t nat -A POSTROUTING -s 10.66.0.0/24 -o ${WAN_IFACE} -j MASQUERADE; iptables -A FORWARD -i ${IFACE} -j ACCEPT; iptables -A FORWARD -o ${IFACE} -j ACCEPT
PostDown = iptables -t nat -D POSTROUTING -s 10.66.0.0/24 -o ${WAN_IFACE} -j MASQUERADE; iptables -D FORWARD -i ${IFACE} -j ACCEPT; iptables -D FORWARD -o ${IFACE} -j ACCEPT
CONF

systemctl enable --now "wg-quick@${IFACE}"
wg show "${IFACE}"
