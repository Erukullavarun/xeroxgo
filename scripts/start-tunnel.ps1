while ($true) {
    Write-Host "Starting Cloudflare Quick Tunnel on port 8000..."
    cloudflared tunnel --url http://127.0.0.1:8000
    Start-Sleep -Seconds 3
}
