#!/usr/bin/env bash
# ==============================================================================
# XeroxGo CUPS & HP Smart Tank 585 Printer Setup Script
# Configures driverless IPP / AirPrint / IPP Everywhere on Raspberry Pi
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Setting up CUPS for HP Smart Tank 585..."
echo "=================================================="

PRINTER_NAME="HP_Smart_Tank_585"

# 1. Ensure CUPS is active
systemctl enable cups
systemctl restart cups

# 2. Allow remote IPP administration on localhost
cupsctl --remote-admin --remote-any --share-printers

# 3. Discover printer on local network via IPP Everywhere / mDNS
echo "Searching for HP Smart Tank 585 on local subnet..."
DEVICE_URI=""

# Try finding IPP printer via ippfind
if command -v ippfind &>/dev/null; then
    FOUND_URI=$(ippfind -T 5 2>/dev/null | grep -i "585\|smart" | head -n 1 || true)
    if [[ -n "${FOUND_URI}" ]]; then
        DEVICE_URI="${FOUND_URI}"
        echo "Found printer via ippfind: ${DEVICE_URI}"
    fi
fi

# Fallback: Check USB connections
if [[ -z "${DEVICE_URI}" ]]; then
    if lpinfo -v | grep -i "usb://HP" &>/dev/null; then
        DEVICE_URI=$(lpinfo -v | grep -i "usb://HP" | head -n 1 | awk '{print $2}')
        echo "Found HP printer via USB: ${DEVICE_URI}"
    fi
fi

# Fallback: Default IPP URI if offline during initial pre-config
if [[ -z "${DEVICE_URI}" ]]; then
    DEVICE_URI="ipp://192.168.50.10:631/printers/${PRINTER_NAME}"
    echo "[NOTE] No physical printer detected yet. Registering default driverless URI: ${DEVICE_URI}"
fi

# 4. Register printer in CUPS with Driverless IPP Everywhere model
echo "Configuring CUPS queue '${PRINTER_NAME}'..."
lpadmin -x "${PRINTER_NAME}" 2>/dev/null || true
lpadmin -p "${PRINTER_NAME}" \
    -E \
    -v "${DEVICE_URI}" \
    -m everywhere \
    -D "HP Smart Tank 585 All-in-One Printer" \
    -L "XeroxGo Shop Counter" \
    -o PageSize=A4 \
    -o print-color-mode=monochrome \
    -o sides=one-sided \
    -o printer-is-shared=true

# Set as default system printer
lpadmin -d "${PRINTER_NAME}"

# Enable queue and accept jobs
cupsenable "${PRINTER_NAME}"
cupsaccept "${PRINTER_NAME}"

echo "[OK] CUPS printer '${PRINTER_NAME}' successfully configured and set as default."
lpstat -p "${PRINTER_NAME}"
