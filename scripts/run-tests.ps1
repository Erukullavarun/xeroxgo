# ==============================================================================
# XeroxGo Automated Test Suite Runner (PowerShell / Windows)
# ==============================================================================

$ErrorActionPreference = "Stop"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  Running XeroxGo Automated Test Suite (Windows)  " -ForegroundColor Cyan
Write-Host "  Scan. Customize. Print. Collect.                " -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BaseDir = Split-Path -Parent $ScriptDir
$PythonExe = Join-Path $BaseDir "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

$env:DISABLE_SQLALCHEMY_CEXT = "1"

Write-Host "`n--- [1/5] Running Database Schema & WAL Verification ---" -ForegroundColor Yellow
& $PythonExe (Join-Path $BaseDir "backend\tests\test_db_init.py")

Write-Host "`n--- [2/5] Running CUPS Service & HP Smart Tank 585 Tests ---" -ForegroundColor Yellow
& $PythonExe (Join-Path $BaseDir "backend\tests\test_cups_service.py")

Write-Host "`n--- [3/5] Running Document Conversion & Security Tests ---" -ForegroundColor Yellow
& $PythonExe (Join-Path $BaseDir "backend\tests\test_conversion_service.py")

Write-Host "`n--- [4/5] Running 6-Image Collage & Sizing Tests ---" -ForegroundColor Yellow
& $PythonExe (Join-Path $BaseDir "backend\tests\test_collage_service.py")

Write-Host "`n--- [5/5] Running API Endpoints End-to-End Tests ---" -ForegroundColor Yellow
& $PythonExe (Join-Path $BaseDir "backend\tests\test_api_endpoints.py")

Write-Host "`n==================================================" -ForegroundColor Green
Write-Host "  [SUCCESS] All XeroxGo automated tests passed!   " -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Green
