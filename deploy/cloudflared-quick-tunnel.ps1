# =====================================================================
# CRBS 比赛版 · cloudflared 临时公网隧道（无需云服务器 / 无需账号）
# ---------------------------------------------------------------------
# 场景：本机已启动 demo（start-demo.bat，默认 8080）或本机 MySQL 模式
#       （start-local.bat，后端 8080 / 前端 8081），需要「临时」给评审/答辩
#       一个公网 HTTPS 地址时使用。临时地址形如 https://xxx-yyy.trycloudflare.com。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File deploy\cloudflared-quick-tunnel.ps1
#   powershell -ExecutionPolicy Bypass -File deploy\cloudflared-quick-tunnel.ps1 -Port 8090
#   powershell -ExecutionPolicy Bypass -File deploy\cloudflared-quick-tunnel.ps1 -Port 8080 -QrOut deploy\tunnel-qr.png
#
# 说明：
#   1) 隧道 URL 每次启动随机变化、随进程退出失效；本机需保持开机且勿休眠；
#   2) 适合评审/录屏期间的临时外网访问；长久稳定访问请用 Railway/Sealos/Zeabur；
#   3) 本机演示用 8080 即可（单 jar 同源）；若后端在 8090 请 -Port 8090；
#      若用 8081 分离前端，前端页面会请求 localhost:8080（隧道只能映射一个端口，
#      因此推荐单 jar 同源演示：start-demo.bat → 隧道只映射 8080/8090）。
#   4) 首次使用需安装 cloudflared（免费、无需账号）：
#        winget install --id Cloudflare.cloudflared
#      或从 https://github.com/cloudflare/cloudflared/releases 下载 cloudflared-windows-amd64.exe
#      改名为 cloudflared.exe 放到 PATH，或设置环境变量 CLOUDFLARED_PATH。
# =====================================================================
param(
    [int]$Port = 8080,
    [string]$LocalHost = "localhost",
    [string]$QrOut = "",
    [switch]$SkipCheck,
    [switch]$NoQr
)

$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws = Resolve-Path (Join-Path $root '..')
$tmp = Join-Path $ws '.tmp'
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TMP = $tmp
$env:TEMP = $tmp

function Find-Cloudflared {
    $candidates = @()
    if ($env:CLOUDFLARED_PATH) { $candidates += $env:CLOUDFLARED_PATH }
    $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    $candidates += (Join-Path $PSScriptRoot 'bin\cloudflared.exe')
    $candidates += (Join-Path $env:ProgramFiles 'cloudflared\cloudflared.exe')
    $candidates += (Join-Path ${env:ProgramFiles(x86)} 'cloudflared\cloudflared.exe')
    $candidates += (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\cloudflared.exe')
    $candidates += 'C:\cloudflared\cloudflared.exe'
    foreach ($c in $candidates) {
        if ($c -and (Test-Path $c)) { return $c }
    }
    return $null
}

$cf = Find-Cloudflared
if (-not $cf) {
    Write-Host "[错误] 未找到 cloudflared。" -ForegroundColor Red
    Write-Host "       安装方式（任选其一，免费且无需 Cloudflare 账号）：" -ForegroundColor Yellow
    Write-Host "         1) winget install --id Cloudflare.cloudflared" -ForegroundColor Yellow
    Write-Host "         2) 下载 https://github.com/cloudflare/cloudflared/releases 的 cloudflared-windows-amd64.exe，" -ForegroundColor Yellow
    Write-Host "            改名为 cloudflared.exe 放到 PATH，或设置环境变量 CLOUDFLARED_PATH 指向它" -ForegroundColor Yellow
    Write-Host "       安装后重新运行本脚本即可。" -ForegroundColor Yellow
    exit 1
}

$localUrl = "http://${LocalHost}:${Port}"
Write-Host "==> 本机地址：$localUrl" -ForegroundColor Cyan
Write-Host "==> cloudflared：$cf"

# 本地服务预检：未启动时给出明确提示（避免隧道指向一个 502 的空端口）
if (-not $SkipCheck) {
    $ok = $false
    try {
        $resp = Invoke-WebRequest -Uri "$localUrl/api/stats" -UseBasicParsing -TimeoutSec 4
        $ok = ($resp.StatusCode -eq 200)
    } catch { $ok = $false }
    if (-not $ok) {
        Write-Host "[错误] 本机 $localUrl 无响应（/api/stats 访问失败）。" -ForegroundColor Red
        Write-Host "       请先启动演示服务：双击 start-demo.bat（或 start-demo.bat $Port）；" -ForegroundColor Yellow
        Write-Host "       若是本地 MySQL 模式请先运行 start-local.bat（后端 8080）。" -ForegroundColor Yellow
        Write-Host "       如确认服务已在运行，可加 -SkipCheck 跳过预检。" -ForegroundColor Yellow
        exit 1
    }
    Write-Host "==> 本机服务正常（/api/stats 200）" -ForegroundColor Green
}

Write-Host ""
Write-Host "==> 正在建立临时隧道（Ctrl+C 结束；隧道地址随机、每次不同）..." -ForegroundColor Cyan
Write-Host "    提示：请保持本窗口打开；窗口关闭后公网地址立即失效。" -ForegroundColor Yellow
Write-Host ""

$urlFile = Join-Path $tmp 'last-tunnel-url.txt'
$found = $false
& $cf tunnel --url $localUrl --no-autoupdate 2>&1 | ForEach-Object {
    $line = [string]$_
    Write-Host $line
    if (-not $found -and $line -match 'https://[a-z0-9-]+\.trycloudflare\.com') {
        $found = $true
        $url = $Matches[0]
        Set-Content -Path $urlFile -Value $url -Encoding ASCII
        Write-Host ""
        Write-Host "======================================================================" -ForegroundColor Green
        Write-Host " 临时公网地址：$url" -ForegroundColor Green
        Write-Host " 演示首页    ：$url/" -ForegroundColor Green
        Write-Host " 智能助手    ：$url/ai-assistant.html" -ForegroundColor Green
        Write-Host " 先自检      ：$url/api/stats（应返回 JSON，code=0）" -ForegroundColor Green
        Write-Host " 地址已写入  ：$urlFile" -ForegroundColor Green
        Write-Host " 二维码      ：python deploy\make_qr.py --url `"$url`" --out deploy\tunnel-qr.png" -ForegroundColor Green
        Write-Host " 提醒        ：临时地址随本窗口关闭而失效；评审/录屏期间请勿关闭本窗口或休眠。" -ForegroundColor Yellow
        Write-Host "======================================================================" -ForegroundColor Green
        Write-Host ""
        if ($QrOut -and -not $NoQr) {
            $py = $null
            $cands = @($env:PYTHON_BIN, (Join-Path $ws '.venvs\ds\Scripts\python.exe'), 'python', 'python3') | Where-Object { $_ }
            foreach ($c in $cands) {
                try {
                    $cmdPy = Get-Command $c -ErrorAction SilentlyContinue
                    if ($cmdPy) { $py = $cmdPy.Source; break }
                    if (Test-Path $c) { $py = $c; break }
                } catch { }
            }
            if ($py) {
                try {
                    $qrAbs = if ([System.IO.Path]::IsPathRooted($QrOut)) { $QrOut } else { Join-Path $root $QrOut }
                    & $py (Join-Path $PSScriptRoot 'make_qr.py') --url $url --out $qrAbs
                } catch {
                    Write-Host "[警告] 二维码生成失败：$($_.Exception.Message)；可手动执行 make_qr.py。" -ForegroundColor Yellow
                }
            } else {
                Write-Host "[警告] 未找到 python，跳过二维码生成；可手动执行 deploy/make_qr.py。" -ForegroundColor Yellow
            }
        }
    }
}
if (-not $found) {
    Write-Host ""
    Write-Host "[警告] 未在 cloudflared 输出中解析到 trycloudflare.com 地址；请检查上方输出（网络/防火墙/cloudflared 版本）。" -ForegroundColor Yellow
}
