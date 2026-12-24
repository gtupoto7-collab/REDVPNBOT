#!/usr/bin/env bash
set -euo pipefail

IFACE="${1:-wg0}"
DB_URL="${DATABASE_URL:?Set DATABASE_URL}"

ACTIVE_PEERS=$(psql "$DB_URL" -At -c "
  SELECT wg_public_key || '|' || host(assigned_ip) || '/32'
  FROM vpn_devices
  WHERE revoked = FALSE
")

REVOKED_KEYS=$(psql "$DB_URL" -At -c "
  SELECT wg_public_key
  FROM vpn_devices
  WHERE revoked = TRUE
")

for key in $REVOKED_KEYS; do
  if wg show "$IFACE" peers | grep -qx "$key"; then
    wg set "$IFACE" peer "$key" remove
    echo "Removed revoked peer: $key"
  fi
done

while IFS='|' read -r pubkey allowed_ip; do
  [ -z "$pubkey" ] && continue
  wg set "$IFACE" peer "$pubkey" allowed-ips "$allowed_ip"
done <<< "$ACTIVE_PEERS"

wg show "$IFACE" latest-handshakes
