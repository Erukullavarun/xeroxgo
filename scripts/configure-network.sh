#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Standalone Offline Network Configuration Script
# Configures static IP (192.168.50.10), hostapd Access Point, and dnsmasq DHCP
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Configuring Standalone Local Wi-Fi Network..."
echo "=================================================="

BASE_DIR="/opt/xeroxgo"
if [[ ! -d "${BASE_DIR}" ]]; then
    BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

# 1. Unblock radio
rfkill unblock wlan || true

# 2. Configure Static IP on wlan0 (192.168.50.10)
echo "Configuring static IP 192.168.50.10 on wlan0..."
cat << 'EOF' > /etc/network/interfaces.d/wlan0
allow-hotplug wlan0
iface wlan0 inet static
    address 192.168.50.10
    netmask 255.255.255.0
EOF

ifconfig wlan0 192.168.50.10 netmask 255.255.255.0 up 2>/dev/null || true

# 3. Deploy hostapd configuration
echo "Configuring hostapd access point..."
cp "${BASE_DIR}/local-server/network/hostapd.conf" /etc/hostapd/hostapd.conf
sed -i 's|#DAEMON_CONF=""|DAEMON_CONF="/etc/hostapd/hostapd.conf"|g' /etc/default/hostapd 2>/dev/null || true
systemctl unmask hostapd 2>/dev/null || true
systemctl enable hostapd
systemctl restart hostapd || {
    echo "[NOTE] hostapd will start when physical wireless adapter is present."
}

# 4. Deploy dnsmasq DHCP & Captive Portal DNS
echo "Configuring dnsmasq DHCP & DNS..."
cp "${BASE_DIR}/local-server/network/dnsmasq.conf" /etc/dnsmasq.d/xeroxgo.conf
systemctl enable dnsmasq
systemctl restart dnsmasq

echo "[OK] Offline Wi-Fi network setup complete."
