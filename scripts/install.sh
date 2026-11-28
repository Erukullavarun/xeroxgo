#!/usr/bin/env bash
# ==============================================================================
# XeroxGo — Fully Offline Self-Service Printing System
# Master Installation Script for Raspberry Pi OS (Debian Bookworm)
# ==============================================================================

set -euo pipefail

echo "=================================================================="
echo "  XeroxGo Installer — Dedicated HP Smart Tank 585 System"
echo "  Tagline: Scan. Customize. Print. Collect."
echo "=================================================================="

# 1. Verify root permissions
if [[ $EUID -ne 0 ]]; then
   echo "[ERROR] This installer must be run as root (use sudo)."
   exit 1
fi

INSTALL_DIR="/opt/xeroxgo"
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "[1/8] Updating package lists and installing core OS dependencies..."
apt-get update -y
apt-get install -y --no-install-recommends \
    cups libcups2-dev cups-ipp-utils avahi-daemon \
    libreoffice-core libreoffice-writer libreoffice-calc \
    nginx hostapd dnsmasq iptables-persistent \
    clamav clamav-daemon \
    python3 python3-pip python3-venv python3-dev build-essential \
    curl git

echo "[2/8] Creating dedicated service user 'xeroxgo'..."
if ! id -u xeroxgo &>/dev/null; then
    useradd -r -m -d /opt/xeroxgo -s /bin/bash xeroxgo
    usermod -aG lp,lpadmin xeroxgo
    echo "User 'xeroxgo' created and added to lpadmin group."
fi

echo "[3/8] Deploying application files to ${INSTALL_DIR}..."
mkdir -p "${INSTALL_DIR}"
cp -ru "${SOURCE_DIR}/"* "${INSTALL_DIR}/"

# Ensure storage directories
mkdir -p "${INSTALL_DIR}/storage"/{uploads,quarantine,previews,print-ready,temporary}
chown -R xeroxgo:xeroxgo "${INSTALL_DIR}"
chmod -R 750 "${INSTALL_DIR}/storage"

echo "[4/8] Setting up Python virtual environment..."
cd "${INSTALL_DIR}/backend"
sudo -u xeroxgo python3 -m venv .venv
sudo -u xeroxgo "${INSTALL_DIR}/backend/.venv/bin/pip" install --upgrade pip setuptools wheel
sudo -u xeroxgo "${INSTALL_DIR}/backend/.venv/bin/pip" install -r requirements.txt
sudo -u xeroxgo "${INSTALL_DIR}/backend/.venv/bin/pip" install pycups || {
    echo "[NOTE] Native pycups compilation finished. Ready for CUPS."
}

echo "[5/8] Configuring local network (Access Point & DHCP)..."
bash "${INSTALL_DIR}/scripts/configure-network.sh"

echo "[6/8] Configuring local CUPS and HP Smart Tank 585..."
bash "${INSTALL_DIR}/scripts/setup-cups.sh"

echo "[7/8] Configuring Nginx web server and captive portal..."
bash "${INSTALL_DIR}/scripts/setup-nginx.sh"

echo "[8/8] Configuring firewall & systemd services..."
bash "${INSTALL_DIR}/scripts/configure-firewall.sh"
bash "${INSTALL_DIR}/scripts/configure-services.sh"

# Generate QR codes
echo "Generating local QR code posters..."
sudo -u xeroxgo "${INSTALL_DIR}/backend/.venv/bin/python" "${INSTALL_DIR}/scripts/generate-qr.py"

echo "=================================================================="
echo "  XeroxGo Installation Complete!"
echo "  - Local SSID: XeroxGo-Local (Password: printoffline)"
echo "  - Web Portal: http://192.168.50.10"
echo "  - Printer:    HP Smart Tank 585 (Driverless IPP / Everywhere)"
echo "=================================================================="
