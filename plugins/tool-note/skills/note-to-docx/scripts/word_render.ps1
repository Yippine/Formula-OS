# Word COM: docx -> PDF (batch). ASCII only (PowerShell 5 reads BOM-less files as ANSI).
# -List file: one line per job "<in.docx>TAB<out.pdf>" (Windows paths). Prints "pages=N<TAB>out" or "error=msg<TAB>in".
param([string]$List)
$ErrorActionPreference = 'Stop'
$w = $null
try {
  $w = New-Object -ComObject Word.Application
  $w.Visible = $false; $w.DisplayAlerts = 0
  foreach ($line in Get-Content -LiteralPath $List -Encoding UTF8) {
    if (-not $line.Trim()) { continue }
    $p = $line -split "`t"
    $d = $null
    try {
      $d = $w.Documents.Open($p[0], $false, $true)
      $d.ExportAsFixedFormat($p[1], 17)
      "pages=" + $d.ComputeStatistics(2) + "`t" + $p[1]
    } catch { "error=" + $_.Exception.Message.Trim() + "`t" + $p[0] }
    finally { if ($d) { $d.Close(0) } }
  }
} finally { if ($w) { $w.Quit() } }
