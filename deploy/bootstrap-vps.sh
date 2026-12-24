#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:-/opt/redvpn-mvp}"

sudo apt-get update
sudo apt-get install -y wireguard wireguard-tools postgresql postgresql-contrib curl

sudo mkdir -p "$TARGET_DIR"
sudo rsync -a --delete ./redvpn-mvp/ "$TARGET_DIR/"

cd "$TARGET_DIR/api"
npm ci --omit=dev || npm install --omit=dev

echo "Bootstrap done. Next:"
echo "1. Copy $TARGET_DIR/api/.env.example to .env and set real values"
echo "2. Apply schema: sudo -u postgres psql -d redvpn -f $TARGET_DIR/api/schema.sql"
echo "3. Install service: sudo cp $TARGET_DIR/deploy/redvpn-api.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now redvpn-api"
