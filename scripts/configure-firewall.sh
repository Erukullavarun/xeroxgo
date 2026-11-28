#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Local Network Firewall Configuration Script
# Blocks customer access to SSH (22) and CUPS Admin (631); allows HTTP (80)
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Applying Firewall Isolation Rules..."
echo "=================================================="

BASE_DIR="/opt/xeroxgo"
if [[ ! -d "${BASE_DIR}" ]]; then
    BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

RULES_FILE="${BASE_DIR}/local-server/firewall/iptables.rules"

if [[ -f "${RULES_FILE}" ]]; then
    iptables-restore < "${RULES_FILE}"
    echo "[OK] Firewall rules loaded from ${RULES_FILE}"

    # Persist rules across reboot
    if command -v netfilter-persistent &>/dev/null; then
        netfilter-persistent save
    elif [[ -d /etc/iptables ]]; then
        iptables-save > /etc/iptables/rules.v4
    fi
    echo "[OK] Firewall persistence configured."
else
    echo "[WARN] Rules file not found at ${RULES_FILE}"
fi
