#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-wg0}"
PUB_KEY="${2:?Usage: $0 <iface> <client_public_key>}"

wg set "$IFACE" peer "$PUB_KEY" remove
echo "Revoked peer: $PUB_KEY on $IFACE"
