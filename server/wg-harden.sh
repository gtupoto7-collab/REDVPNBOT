#!/usr/bin/env bash
set -euo pipefail

WG_IFACE="${1:-wg0}"
WG_PORT="${2:-51820}"

sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow "${WG_PORT}/udp"
sudo ufw --force enable

# Блокирай IPv6 течове, ако не рутираш пълноценно IPv6 през wg0
sudo sysctl -w net.ipv6.conf.all.disable_ipv6=1 >/dev/null
sudo sysctl -w net.ipv6.conf.default.disable_ipv6=1 >/dev/null

# Базов forward контрол за интерфейса
sudo iptables -C FORWARD -i "$WG_IFACE" -j ACCEPT 2>/dev/null || sudo iptables -A FORWARD -i "$WG_IFACE" -j ACCEPT
sudo iptables -C FORWARD -o "$WG_IFACE" -j ACCEPT 2>/dev/null || sudo iptables -A FORWARD -o "$WG_IFACE" -j ACCEPT
