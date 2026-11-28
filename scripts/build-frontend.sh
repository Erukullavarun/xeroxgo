#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Frontend Build Script
# Compiles React TypeScript SPA into static production bundle
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Building XeroxGo Frontend..."
echo "=================================================="

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONTEND_DIR="${BASE_DIR}/frontend"

cd "${FRONTEND_DIR}"

if [[ ! -d "node_modules" ]]; then
    echo "Installing frontend dependencies..."
    npm ci || npm install
fi

echo "Compiling TypeScript and building Vite production bundle..."
npm run build

echo "[OK] Frontend build succeeded. Static assets ready in frontend/dist/"
ls -lh dist/
