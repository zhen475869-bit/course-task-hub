# 一键把 report.docx 转成 report.pdf（保真，不重新生成内容）
# 用法：在本脚本所在目录打开 PowerShell，运行  .\build_pdf_from_docx.ps1
# 前提：本机已安装 Microsoft Word（Word COM）。
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$docx = Join-Path $root "report.docx"
$pdf  = Join-Path $root "report.pdf"

if (-not (Test-Path $docx)) { Write-Host "找不到 report.docx，请先生成 Word 版。" -ForegroundColor Red; exit 1 }
if (Test-Path $pdf) { Remove-Item $pdf -Force }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docx, $false, $true)
    $doc.SaveAs2($pdf, 17)   # 17 = wdFormatPDF
    $doc.Close($false)
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}

if (Test-Path $pdf) {
    Write-Host "已生成 report.pdf（来自 report.docx，保真转换）" -ForegroundColor Green
} else {
    Write-Host "转换失败，请确认已安装 Word。" -ForegroundColor Red
}
