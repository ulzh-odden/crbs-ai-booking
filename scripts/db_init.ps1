# =====================================================================
# 实验十三 · 数据库初始化
#   01 建库建表（实验三最终 DDL）→ 02 灌入真实 BCrypt + 相对日期测试数据
# 用法：powershell -ExecutionPolicy Bypass -File scripts\db_init.ps1
# 凭据：root / 070323lzhgd（本机 MySQL 8.0，端口 3306）
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws   = Resolve-Path (Join-Path $root '..')

$tmp = Join-Path $ws '.tmp'
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TMP = $tmp
$env:TEMP = $tmp

$mysql = 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe'
if (-not (Test-Path $mysql)) { throw "mysql.exe not found: $mysql" }

$env:MYSQL_PWD = '070323lzhgd'

# 说明：mysql 客户端对含中文的 SOURCE 路径支持不稳，先复制到 ASCII 临时路径再执行
foreach ($f in @('01_schema.sql', '02_seed.sql')) {
    $src = Join-Path $root "sql\$f"
    $dst = Join-Path $tmp ("exp13_" + $f)
    Copy-Item $src $dst -Force
    $path = $dst.Replace('\', '/')
    Write-Host "==> $f"
    & $mysql -u root -h 127.0.0.1 --default-character-set=utf8mb4 --execute="SOURCE $path"
    if ($LASTEXITCODE -ne 0) { throw "failed: $f (exit $LASTEXITCODE)" }
}
Write-Host "==> campus_booking initialized" -ForegroundColor Green
