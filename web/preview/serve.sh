#!/usr/bin/env bash
set -euo pipefail
PORT="${1:-4080}"
echo "REDVPN Preview -> http://127.0.0.1:${PORT}"
python3 -m http.server "$PORT" --directory /mnt/c/Users/gtupo/REDVPN/redvpn-mvp/web/preview
