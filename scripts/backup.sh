#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Local Database & Configuration Backup Script
# Creates consistent SQLite WAL backups
# ==============================================================================

set -euo pipefail

BASE_DIR="/opt/xeroxgo"
if [[ ! -d "${BASE_DIR}" ]]; then
    BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi

BACKUP_DIR="${BASE_DIR}/local-server/backup"
mkdir -p "${BACKUP_DIR}"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/xeroxgo_backup_${TIMESTAMP}.tar.gz"

echo "Creating safe backup of XeroxGo database and configuration..."

# Use sqlite3 .backup for WAL consistency
DB_FILE="${BASE_DIR}/backend/xeroxgo.db"
TEMP_SQLITE="/tmp/xeroxgo_backup_temp.db"

if [[ -f "${DB_FILE}" ]]; then
    sqlite3 "${DB_FILE}" ".backup '${TEMP_SQLITE}'"
    tar -czf "${BACKUP_FILE}" \
        -C "/tmp" "xeroxgo_backup_temp.db" \
        -C "${BASE_DIR}" ".env" 2>/dev/null || tar -czf "${BACKUP_FILE}" -C "/tmp" "xeroxgo_backup_temp.db"
    rm -f "${TEMP_SQLITE}"
    echo "[OK] Backup created: ${BACKUP_FILE}"
else
    echo "[WARN] Database file not found at ${DB_FILE}"
fi
