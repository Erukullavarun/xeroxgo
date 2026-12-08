$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
Set-Location "C:\Users\chint\.gemini\antigravity\scratch\xeroxgo\frontend"
& "C:\Program Files\nodejs\npm.cmd" run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
