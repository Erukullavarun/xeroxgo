$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
while ($true) {
    Write-Host "Starting localtunnel on https://xeroxgo-hp585-live.loca.lt -> port 8000"
    & "C:\Program Files\nodejs\npx.cmd" -y localtunnel --port 8000 --subdomain xeroxgo-hp585-live
    Start-Sleep -Seconds 3
}
