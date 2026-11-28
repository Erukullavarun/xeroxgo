import subprocess
import sys
from pathlib import Path

pdf_path = Path(r"C:\Users\chint\.gemini\antigravity\scratch\xeroxgo\storage\previews\order_preview_080d763f92bf46e28c7a1d02b1015d28.pdf")
printer_name = "HP6C17E2 (HP Smart Tank 580-590 series)"

ps_script = f"""
$p = Get-Item "{pdf_path}"
$s = New-Object -ComObject Shell.Application
$f = $s.Namespace($p.DirectoryName)
$i = $f.ParseName($p.Name)
$verbs = $i.Verbs() | ForEach-Object {{ $_.Name }}
Write-Host "VERBS:" ($verbs -join ", ")
"""

res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
print("STDOUT:", res.stdout)
print("STDERR:", res.stderr)
