param(
    [Parameter(Mandatory=$true)][string]$PdfPath,
    [Parameter(Mandatory=$true)][string]$PrinterName
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $PdfPath)) {
    Write-Error "PDF file not found: $PdfPath"
    exit 1
}

Write-Host "Printing '$PdfPath' to printer '$PrinterName'..."

# Method 1: Headless Microsoft Edge (Most reliable silent PDF printing on Windows 10/11)
$edgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (Test-Path $edgePath) {
    $tempDir = Join-Path $env:TEMP ("edge_print_" + [System.Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
    try {
        $argList = @(
            "--headless",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--user-data-dir=$tempDir",
            "--print-to-printer",
            "--printer-name=$PrinterName",
            $PdfPath
        )
        $p = Start-Process -FilePath $edgePath -ArgumentList $argList -WindowStyle Hidden -PassThru
        $finished = $p.WaitForExit(20000)
        if (-not $finished) {
            Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
        }
        Write-Host "Dispatched print job via Microsoft Edge headless spooler."
        Remove-Item -Recurse -Force $tempDir -ErrorAction SilentlyContinue
        exit 0
    } catch {
        Write-Warning "Edge printing failed: $_"
        Remove-Item -Recurse -Force $tempDir -ErrorAction SilentlyContinue
    }
}

# Method 2: Fallback to Shell PrintTo verb
try {
    $proc = Start-Process -FilePath $PdfPath -Verb PrintTo -ArgumentList "`"$PrinterName`"" -WindowStyle Hidden -PassThru
    if ($proc) {
        $proc.WaitForExit(15000)
        Write-Host "Dispatched print job via shell PrintTo verb."
        exit 0
    }
} catch {
    Write-Error "All Windows print methods failed: $_"
    exit 1
}
