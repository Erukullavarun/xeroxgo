#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Systemd Services Configuration Script
# Enables automatic startup on Raspberry Pi boot without laptop or monitor
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Configuring Systemd Services..."
echo "=================================================="

BASE_DIR="/opt/xeroxgo"
if [[ ! -d "${BASE_DIR}" ]]; then
    BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

SERVICE_SRC="${BASE_DIR}/local-server/systemd/xeroxgo-backend.service"
SERVICE_DEST="/etc/systemd/system/xeroxgo-backend.service"

cp "${SERVICE_SRC}" "${SERVICE_DEST}"

systemctl daemon-reload
systemctl enable xeroxgo-backend.service
systemctl restart xeroxgo-backend.service

echo "[OK] xeroxgo-backend.service enabled and started."
systemctl status xeroxgo-backend.service --no-pager || true
