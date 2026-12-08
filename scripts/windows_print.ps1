param(
    [Parameter(Mandatory=$true)][string]$PrinterName,
    [string]$PdfPath = "",
    [string]$PagesDir = "",
    [int]$Copies = 1,
    [string]$ColorMode = "monochrome",
    [string]$Orientation = "portrait",
    [string]$PaperSize = "A4"
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Drawing

$pd = New-Object System.Drawing.Printing.PrintDocument
$pd.PrinterSettings.PrinterName = $PrinterName
if (-not $pd.PrinterSettings.IsValid) {
    Write-Error "Windows printer '$PrinterName' is not valid or not installed."
    exit 1
}

$pd.DocumentName = "XeroxGo-PrintJob"
$pd.PrinterSettings.Copies = [int16]([Math]::Max(1, [Math]::Min($Copies, 3)))
$pd.DefaultPageSettings.Color = ($ColorMode -eq "color")
if ($Orientation -eq "landscape") {
    $pd.DefaultPageSettings.Landscape = $true
} elseif ($Orientation -eq "portrait") {
    $pd.DefaultPageSettings.Landscape = $false
}

# Match PaperSize if supported by driver
$targetPaper = switch ($PaperSize.ToUpper()) {
    "A4" { "A4" }
    "LETTER" { "Letter" }
    "LEGAL" { "Legal" }
    "A6" { "A6" }
    "B5" { "B5" }
    default { "A4" }
}
foreach ($ps in $pd.PrinterSettings.PaperSizes) {
    if ($ps.PaperName -like "*$targetPaper*") {
        $pd.DefaultPageSettings.PaperSize = $ps
        break
    }
}

# Collect pre-rendered PNG pages (300 DPI)
if ($PagesDir -and (Test-Path $PagesDir)) {
    $pageFiles = Get-ChildItem -Path $PagesDir -Filter "page_*.png" | Sort-Object Name
    if ($pageFiles.Count -eq 0) {
        Write-Error "No rendered page images found in $PagesDir"
        exit 1
    }

    $script:pageIndex = 0
    $script:filesList = $pageFiles

    $printPageHandler = {
        param($sender, $ev)
        $imgPath = $script:filesList[$script:pageIndex].FullName
        $img = [System.Drawing.Image]::FromFile($imgPath)
        try {
            $bounds = $ev.PageBounds
            # Fit proportionally within PageBounds preserving aspect ratio
            $ratioX = $bounds.Width / $img.Width
            $ratioY = $bounds.Height / $img.Height
            $ratio = [Math]::Min($ratioX, $ratioY)
            $drawW = [int]($img.Width * $ratio)
            $drawH = [int]($img.Height * $ratio)
            $drawX = $bounds.Left + [int](($bounds.Width - $drawW) / 2)
            $drawY = $bounds.Top + [int](($bounds.Height - $drawH) / 2)
            $ev.Graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $ev.Graphics.DrawImage($img, $drawX, $drawY, $drawW, $drawH)
        } finally {
            $img.Dispose()
        }

        $script:pageIndex++
        $ev.HasMorePages = ($script:pageIndex -lt $script:filesList.Count)
    }

    $pd.add_PrintPage($printPageHandler)
    try {
        $pd.Print()
        Write-Host "Dispatched $($pageFiles.Count) page(s) to Windows spooler for '$PrinterName' (Copies=$Copies, Color=$ColorMode)."
        exit 0
    } catch {
        Write-Error "Windows PrintDocument failed: $_"
        exit 1
    } finally {
        $pd.Dispose()
    }
}

# Fallback if PdfPath passed directly without PagesDir
if (-not $PdfPath -or -not (Test-Path $PdfPath)) {
    Write-Error "Neither valid PagesDir nor PdfPath was provided."
    exit 1
}

$edgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if (Test-Path $edgePath) {
    Write-Error "PagesDir image rendering is required for reliable Windows PDF printing."
    exit 1
}

Write-Error "Unable to print without rendered page images."
exit 1
