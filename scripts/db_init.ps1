# =====================================================================
# CRBS 比赛版 · MySQL 数据库初始化（本地 MySQL 模式）
#   01 建库建表（sql/01_schema.sql）→ 02 灌入 BCrypt + 相对日期测试数据（sql/02_seed.sql）
# 用法：powershell -ExecutionPolicy Bypass -File scripts\db_init.ps1
# 凭据：不再硬编码！从环境变量或工程根目录 .env 读取：
#       DB_URL（默认本地 campus_booking，需为 localhost:3306 或可连通的 MySQL）、
#       DB_USERNAME（默认 root）、DB_PASSWORD（必填，无默认值）
#       模板见 .env.example；本地把 .env.example 复制为 .env 并填写即可。
# 说明：sql/01_schema.sql 固定建库 campus_booking（本地开发口径）；
#       云数据库请用控制台/客户端导入 sql/01_schema.sql + sql/02_seed.sql。
# =====================================================================
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$ws   = Resolve-Path (Join-Path $root '..')

$tmp = Join-Path $ws '.tmp'
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TMP = $tmp
$env:TEMP = $tmp

# 读取 .env（不覆盖已有环境变量）
. (Join-Path $PSScriptRoot 'load_env.ps1')

if (-not $env:DB_PASSWORD) {
    Write-Host "[错误] 未设置 DB_PASSWORD（MySQL 口令）。" -ForegroundColor Red
    Write-Host "       请复制 .env.example 为 .env 并填写 DB_PASSWORD（或直接设置环境变量）。" -ForegroundColor Yellow
    Write-Host "       提示：仅本地 MySQL 模式需要；演示模式请用 start-demo.bat / start-demo.sh（H2，无需 MySQL）。" -ForegroundColor Yellow
    exit 1
}
$dbUser = if ($env:DB_USERNAME) { $env:DB_USERNAME } else { 'root' }
$dbHost = '127.0.0.1'
$dbPort = '3306'
$dbUrl = if ($env:DB_URL) { $env:DB_URL } else { 'jdbc:mysql://localhost:3306/campus_booking' }
if ($dbUrl -match 'jdbc:mysql://([^/:?]+)(?::(\d+))?/([^?]+)') {
    $dbHost = $Matches[1]
    if ($Matches[2]) { $dbPort = $Matches[2] }
}

$mysqlCandidates = @()
if ($env:MYSQL_BIN) { $mysqlCandidates += $env:MYSQL_BIN }
$mysqlCandidates += 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe'
$mysqlCandidates += 'C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe'
$mysqlCandidates += 'C:\Program Files\MySQL\MySQL Server 8.1\bin\mysql.exe'
$mysql = $mysqlCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $mysql) {
    $cmd = Get-Command mysql -ErrorAction SilentlyContinue
    if ($cmd) { $mysql = $cmd.Source }
}
if (-not $mysql) {
    Write-Host "[错误] 未找到 mysql 客户端。请安装 MySQL 8 或设置环境变量 MYSQL_BIN 指向 mysql.exe。" -ForegroundColor Red
    exit 1
}

$env:MYSQL_PWD = $env:DB_PASSWORD

try {
    # 说明：mysql 客户端对含中文的 SOURCE 路径支持不稳，先复制到 ASCII 临时路径再执行
    foreach ($f in @('01_schema.sql', '02_seed.sql')) {
        $src = Join-Path $root "sql\$f"
        $dst = Join-Path $ws (".tmp\crbs_" + $f)
        Copy-Item $src $dst -Force
        $path = $dst.Replace('\', '/')
        Write-Host "==> $f  ($dbUser@${dbHost}:${dbPort})"
        & $mysql -u $dbUser -h $dbHost -P $dbPort --default-character-set=utf8mb4 --execute="SOURCE $path"
        if ($LASTEXITCODE -ne 0) { throw "failed: $f (exit $LASTEXITCODE)" }
    }
    Write-Host "==> campus_booking initialized（种子基线：6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 有效预约）" -ForegroundColor Green
}
finally {
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
}
