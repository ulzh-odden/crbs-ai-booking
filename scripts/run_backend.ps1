# =====================================================================
# 实验十三 · 启动 SpringBoot 后端（端口 8080）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\run_backend.ps1
# 说明：Maven 本地仓库指向工作区 .m2repo（沙箱只允许写工作区），
#       镜像走 aliyun，配置在工作区根目录 .mvn-settings.xml
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws   = Resolve-Path (Join-Path $root '..')
$env:JAVA_HOME = 'E:\20970'
$env:TMP  = Join-Path $ws '.tmp'
$env:TEMP = $env:TMP

$mvn = (Get-Command mvn).Source
$pom = Join-Path $root 'booking-backend\pom.xml'
$settings = Join-Path $ws '.mvn-settings.xml'

Write-Host "==> Spring Boot backend on http://localhost:8080" -ForegroundColor Cyan
& $mvn -B -s $settings -f $pom spring-boot:run
