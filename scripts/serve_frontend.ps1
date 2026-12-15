# =====================================================================
# 实验十三 · 启动前端静态服务器（端口 8081）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\serve_frontend.ps1
# 前端与后端分离部署，跨域由后端 CORS 放行 http://localhost:8081
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws   = Resolve-Path (Join-Path $root '..')

$python = Join-Path $ws '.venvs\ds\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'F:\dsh-tools\.venvs\ds\Scripts\python.exe' }
if (-not (Test-Path $python)) { $python = 'python' }

$web = Join-Path $root 'booking-frontend'
Write-Host "==> Frontend: http://localhost:8081  (root: $web)" -ForegroundColor Cyan
& $python -m http.server 8081 --directory $web
