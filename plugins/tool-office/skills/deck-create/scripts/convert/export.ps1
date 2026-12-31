<#
export.ps1 — pptx→PNG 備援轉圖（PowerPoint COM）
用途：soffice/LibreOffice 對 pptx 轉圖回報 "source file could not be loaded" 時的正式備援鏈。
用法：powershell.exe -ExecutionPolicy Bypass -File export.ps1 -InputPath "<pptx 絕對路徑>" -OutDir "<輸出資料夾>" [-Width 1920] [-Height 1080]

坑（260909 deck-p1 P1 v3 實戰固化）：
- 路徑一律以參數傳入，不可在腳本內寫死中文路徑字串——PowerShell 對命令列參數中文編碼在部分主機仍會亂碼，
  呼叫端應確保傳入的 -InputPath/-OutDir 已是正確編碼的絕對路徑（如由 WSL bash 呼叫，先用 wslpath -w 轉成 Windows 路徑）。
- 需要本機已安裝桌面版 Microsoft PowerPoint（COM 物件 Application 才存在）；純 Office 365 網頁版不適用。
- 匯出後 PowerPoint 能開檔本身即可視為「真 PowerPoint 能開」驗收的旁證（COM 開檔失敗會在此腳本直接拋例外）。
#>

param(
    [Parameter(Mandatory=$true)][string]$InputPath,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [int]$Width = 1920,
    [int]$Height = 1080
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $InputPath)) {
    Write-Error "InputPath not found: $InputPath"
    exit 1
}
if (-not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
}

$resolvedInput = (Resolve-Path $InputPath).Path
$resolvedOutDir = (Resolve-Path $OutDir).Path

$ppt = New-Object -ComObject PowerPoint.Application
try {
    # msoFalse=0 避免視窗跳出；WithWindow:=msoFalse 部分版本不支援轉圖，改用 Visible=False fallback
    $pres = $ppt.Presentations.Open($resolvedInput, [Type]::Missing, [Type]::Missing, $false)
    try {
        $count = $pres.Slides.Count
        for ($i = 1; $i -le $count; $i++) {
            $outFile = Join-Path $resolvedOutDir ("slide{0:D3}.png" -f $i)
            $pres.Slides.Item($i).Export($outFile, "PNG", $Width, $Height)
            Write-Output "wrote $outFile"
        }
    } finally {
        $pres.Close()
    }
} finally {
    $ppt.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($ppt) | Out-Null
}

Write-Output "done: $count slides exported to $resolvedOutDir"
