#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Local Database & Configuration Restore Script
# Restores database and configuration from backup archive
# ==============================================================================

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: sudo bash restore.sh <path_to_backup.tar.gz>"
    exit 1
fi

BACKUP_ARCHIVE="$1"
if [[ ! -f "${BACKUP_ARCHIVE}" ]]; then
    echo "[ERROR] Backup file not found: ${BACKUP_ARCHIVE}"
    exit 1
fi

BASE_DIR="/opt/xeroxgo"
if [[ ! -d "${BASE_DIR}" ]]; then
    BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

echo "Restoring from ${BACKUP_ARCHIVE}..."

# Stop backend service during restore
systemctl stop xeroxgo-backend.service 2>/dev/null || true

# Extract temporary database
TEMP_RESTORE_DIR="/tmp/xg_restore_temp"
mkdir -p "${TEMP_RESTORE_DIR}"
tar -xzf "${BACKUP_ARCHIVE}" -C "${TEMP_RESTORE_DIR}"

if [[ -f "${TEMP_RESTORE_DIR}/xeroxgo_backup_temp.db" ]]; then
    cp "${TEMP_RESTORE_DIR}/xeroxgo_backup_temp.db" "${BASE_DIR}/backend/xeroxgo.db"
    rm -f "${BASE_DIR}/backend/xeroxgo.db-wal" "${BASE_DIR}/backend/xeroxgo.db-shm"
    chown xeroxgo:xeroxgo "${BASE_DIR}/backend/xeroxgo.db"
    echo "[OK] Database restored successfully."
fi

rm -rf "${TEMP_RESTORE_DIR}"

# Restart service
systemctl start xeroxgo-backend.service 2>/dev/null || true
echo "[OK] Restore completed."
