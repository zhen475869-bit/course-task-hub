[CmdletBinding()]
param(
    [string]$RepositoryName = "course-task-hub",
    [ValidateSet("public", "private")]
    [string]$Visibility = "public"
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "未检测到 git。请先安装 Git，再重新运行本脚本。"
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "未检测到 GitHub CLI。请先执行：winget install --id GitHub.cli" -ForegroundColor Yellow
    exit 1
}

& gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "尚未登录 GitHub。请由作者本人先执行 gh auth login，完成授权后再重试。" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path -LiteralPath ".git" -PathType Container)) {
    throw "当前目录不是 Git 仓库。请先完成 git init 和初始提交。"
}

$currentBranch = (& git branch --show-current).Trim()
if (-not $currentBranch) {
    throw "当前仓库没有可推送分支或提交。"
}

$origin = & git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0 -and $origin) {
    Write-Host "检测到 origin：$origin"
    & git push -u origin $currentBranch
    if ($LASTEXITCODE -ne 0) { throw "推送失败，请检查远程权限与网络。" }
    Write-Host "推送完成。请继续到 https://share.streamlit.io/ 选择 src/app.py 部署。" -ForegroundColor Green
    exit 0
}

Write-Host "将创建 GitHub 仓库 $RepositoryName（$Visibility）并推送当前分支 $currentBranch。"
& gh repo create $RepositoryName "--$Visibility" --source=. --remote=origin --push
if ($LASTEXITCODE -ne 0) { throw "GitHub 仓库创建或首次推送失败。" }

Write-Host "仓库创建并推送完成。请继续到 https://share.streamlit.io/ 选择 src/app.py 部署。" -ForegroundColor Green
