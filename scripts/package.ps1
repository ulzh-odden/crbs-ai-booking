# =====================================================================
# 实验十三 · 打包提交用代码压缩包
# 用法：powershell -ExecutionPolicy Bypass -File scripts\package.ps1
# 产物：实验十三-核心功能编码与联调.zip（项目根目录）
# 排除：.git、target、node_modules、.tmp、日志、上一次的 zip
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws = Resolve-Path (Join-Path $root '..')
$zipName = '实验十三-核心功能编码与联调.zip'
$zipPath = Join-Path $root $zipName

$stage = Join-Path $ws '.tmp\package-stage'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path $stage | Out-Null

Write-Host "==> 复制工程到暂存目录（排除构建产物与历史）" -ForegroundColor Cyan
$excludeDirs = @('.git', 'target', 'node_modules', '.tmp')
robocopy $root $stage /E /XD $excludeDirs /XF *.zip *.log /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy 失败，退出码 $LASTEXITCODE" }

# 报告有"最终版"时，以最终版覆盖标准文件名（避免工作区被预览进程占用的旧文件进入压缩包）
$final = Join-Path $stage '实验十三-核心功能编码与联调-实验报告(最终版).docx'
$canonical = Join-Path $stage '实验十三-核心功能编码与联调-实验报告.docx'
if (Test-Path $final) {
    Copy-Item $final $canonical -Force
    Remove-Item $final -Force
    Write-Host "==> 压缩包内使用实验报告最终版（覆盖旧版）" -ForegroundColor Yellow
}

if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Write-Host "==> 压缩" -ForegroundColor Cyan
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zipPath -CompressionLevel Optimal

$size = [math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Write-Host "==> 完成：$zipPath（$size MB）" -ForegroundColor Green
Remove-Item $stage -Recurse -Force
