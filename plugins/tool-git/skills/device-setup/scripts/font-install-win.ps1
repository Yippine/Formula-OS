param([string]$ZipPath)
$fontDir = "$env:LOCALAPPDATA\Microsoft\Windows\Fonts"
$regPath = "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
New-Item -ItemType Directory -Force -Path $fontDir | Out-Null

$tempDir = "$env:TEMP\JBM_Install"
New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
Expand-Archive -Path $ZipPath -DestinationPath $tempDir -Force

Get-ChildItem $tempDir -Include *.ttf -Recurse | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $fontDir $_.Name) -Force
    Set-ItemProperty -Path $regPath -Name $_.BaseName -Value $_.Name -Type String
    Write-Host "Installed: $($_.Name)"
}
Remove-Item $tempDir -Recurse -Force
Write-Host "Done: JetBrains Mono -> $fontDir"
