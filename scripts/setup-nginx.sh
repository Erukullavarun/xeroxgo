#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Nginx Setup Script
# Deploys web server and captive portal configuration
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Setting up Nginx & Captive Portal..."
echo "=================================================="

CONF_SRC="/opt/xeroxgo/local-server/nginx/xeroxgo.conf"
CONF_DEST="/etc/nginx/sites-available/xeroxgo.conf"

if [[ ! -f "${CONF_SRC}" ]]; then
    # Relative fallback if executed from scripts directory
    CONF_SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/local-server/nginx/xeroxgo.conf"
fi

cp "${CONF_SRC}" "${CONF_DEST}"

# Enable site
mkdir -p /etc/nginx/sites-enabled
rm -f /etc/nginx/sites-enabled/default
ln -sf "${CONF_DEST}" /etc/nginx/sites-enabled/xeroxgo.conf

# Test syntax
nginx -t

# Enable and reload
systemctl enable nginx
systemctl restart nginx

echo "[OK] Nginx configured and running. Web portal active on Port 80."
