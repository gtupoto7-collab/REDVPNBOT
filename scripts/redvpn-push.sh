#!/usr/bin/env bash
set -euo pipefail
OS="${1:-windows}"
NODE_NAME="${2:-box-1}"
node cli/redvpn-cli.js gen "$OS" "$NODE_NAME"
git add cli/ desktop/ scripts/
git commit -m "REDVPNBOT: ${OS} ${NODE_NAME}" || true
git push -u origin main
