#!/usr/bin/env bash
# ==============================================================================
# XeroxGo Automated Test Suite Runner
# Runs all unit and integration tests for backend, printer, and PDF services
# ==============================================================================

set -euo pipefail

echo "=================================================="
echo "  Running XeroxGo Automated Test Suite..."
echo "  Scan. Customize. Print. Collect."
echo "=================================================="

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${BASE_DIR}/backend/.venv/bin/python"

if [[ ! -f "${PYTHON}" ]]; then
    PYTHON="python3"
fi

export DISABLE_SQLALCHEMY_CEXT=1

echo "\n--- [1/4] Running CUPS Service & HP Smart Tank 585 Tests ---"
"${PYTHON}" "${BASE_DIR}/backend/tests/test_cups_service.py"

echo "\n--- [2/4] Running Document Conversion & Security Tests ---"
"${PYTHON}" "${BASE_DIR}/backend/tests/test_conversion_service.py"

echo "\n--- [3/4] Running 6-Image Collage & Sizing Tests ---"
"${PYTHON}" "${BASE_DIR}/backend/tests/test_collage_service.py"

echo "\n--- [4/4] Running API Endpoints End-to-End Tests ---"
"${PYTHON}" "${BASE_DIR}/backend/tests/test_api_endpoints.py"

echo "\n=================================================="
echo "  [SUCCESS] All XeroxGo automated tests passed!"
echo "=================================================="
