Add-Type -AssemblyName System.Drawing

$pd = New-Object System.Drawing.Printing.PrintDocument
$pd.PrinterSettings.PrinterName = "HP6C17E2 (HP Smart Tank 580-590 series)"

Write-Host "Printer Name:" $pd.PrinterSettings.PrinterName
Write-Host "IsValid:" $pd.PrinterSettings.IsValid
Write-Host "CanDuplex:" $pd.PrinterSettings.CanDuplex
Write-Host "PaperSizes Count:" $pd.PrinterSettings.PaperSizes.Count
Write-Host "Default PageSettings PaperSize:" $pd.DefaultPageSettings.PaperSize.PaperName
Write-Host "Supports Color:" $pd.PrinterSettings.SupportsColor
