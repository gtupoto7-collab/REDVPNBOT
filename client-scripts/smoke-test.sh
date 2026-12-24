#!/usr/bin/env bash
set -euo pipefail

echo "=== Public IP ==="
curl -sS --max-time 8 https://api.ipify.org || true
echo ""

echo "=== WireGuard Interface ==="
wg show || true

echo "=== DNS Check ==="
getent ahosts example.com | head -n 3 || true

echo "=== IPv6 Leak Check ==="
curl -6 -sS --max-time 5 https://api64.ipify.org || echo "No IPv6 leak (OK)"
