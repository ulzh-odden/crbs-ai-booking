# =====================================================================
# CRBS 比赛版 · 启动 SpringBoot 后端（默认 MySQL profile，端口 8080）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\run_backend.ps1
# 凭据：从环境变量或工程根目录 .env 读取（模板 .env.example）：
#       DB_PASSWORD、APP_TOKEN_SECRET 必填；DB_URL/DB_USERNAME 可选（默认本地 MySQL）。
#       也可直接运行 jar：java -jar booking-backend\target\booking-backend-1.0.0.jar
# 提示：无 MySQL 时改用根目录 start-demo.bat（H2 演示模式，无需任何数据库凭据）。
# 说明：Maven 本地仓库指向工作区 .m2repo（沙箱只允许写工作区），
#       镜像走 aliyun，配置在工作区根目录 .mvn-settings.xml（存在时才带 -s）。
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws   = Resolve-Path (Join-Path $root '..')
$env:JAVA_HOME = if ($env:JAVA_HOME) { $env:JAVA_HOME } elseif (Test-Path 'E:\20970') { 'E:\20970' } else { $env:JAVA_HOME }
$env:TMP  = Join-Path $ws '.tmp'
$env:TEMP = $env:TMP
New-Item -ItemType Directory -Force -Path $env:TMP | Out-Null

. (Join-Path $PSScriptRoot 'load_env.ps1')

$missing = @()
if (-not $env:DB_PASSWORD) { $missing += 'DB_PASSWORD' }
if (-not $env:APP_TOKEN_SECRET) { $missing += 'APP_TOKEN_SECRET' }
if ($missing.Count -gt 0) {
    Write-Host ("[错误] 缺少环境变量：" + ($missing -join ', ')) -ForegroundColor Red
    Write-Host "       请复制 .env.example 为 .env 并填写（或直接设置环境变量后再运行）。" -ForegroundColor Yellow
    Write-Host "       提示：没有 MySQL 时可直接运行根目录 start-demo.bat（H2 演示模式，无需这些变量）。" -ForegroundColor Yellow
    exit 1
}

$mvn = (Get-Command mvn).Source
$pom = Join-Path $root 'booking-backend\pom.xml'
$settings = Join-Path $ws '.mvn-settings.xml'

$port = if ($env:PORT) { $env:PORT } else { '8080' }
Write-Host "==> Spring Boot backend (MySQL profile) on http://localhost:$port" -ForegroundColor Cyan
if (Test-Path $settings) {
    & $mvn -B -s $settings -f $pom spring-boot:run
} else {
    & $mvn -B -f $pom spring-boot:run
}
