# Word COM: open docx, update all fields (TOC / SEQ / PAGE / ...), save in place. ASCII only.
# -List file: one Windows docx path per line. Prints "ok<TAB>pages=N<TAB>tocs=N<TAB>path" or "error=msg<TAB>path".
param([string]$List)
$ErrorActionPreference = 'Stop'
$w = $null
try {
  $w = New-Object -ComObject Word.Application
  $w.Visible = $false; $w.DisplayAlerts = 0
  foreach ($line in Get-Content -LiteralPath $List -Encoding UTF8) {
    $f = $line.Trim()
    if (-not $f) { continue }
    $d = $null
    try {
      $d = $w.Documents.Open($f, $false, $false)
      $d.Fields.Update() | Out-Null
      foreach ($t in $d.TablesOfContents) { $t.Update() }
      foreach ($t in $d.TablesOfFigures) { $t.Update() }
      foreach ($s in $d.Sections) {
        foreach ($h in $s.Headers) { $h.Range.Fields.Update() | Out-Null }
        foreach ($h in $s.Footers) { $h.Range.Fields.Update() | Out-Null }
      }
      $d.Repaginate()
      $d.Fields.Update() | Out-Null
      foreach ($t in $d.TablesOfContents) { $t.Update() }
      foreach ($t in $d.TablesOfFigures) { $t.Update() }
      $d.Save()
      "ok`tpages=" + $d.ComputeStatistics(2) + "`ttocs=" + ($d.TablesOfContents.Count + $d.TablesOfFigures.Count) + "`t" + $f
    } catch { "error=" + $_.Exception.Message.Trim() + "`t" + $f }
    finally { if ($d) { $d.Close(0) } }
  }
} finally { if ($w) { $w.Quit() } }
