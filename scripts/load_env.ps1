# =====================================================================
# CRBS 比赛版 · 加载工程根目录 .env 到当前进程环境变量（不覆盖已存在的环境变量）
# 用法：在其它脚本里 dot-source 本文件：  . (Join-Path $PSScriptRoot 'load_env.ps1')
# 说明：.env 已被 .gitignore 忽略；仓库中只提供 .env.example 模板。
# =====================================================================
$envFile = Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..')) '.env'
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile -Encoding UTF8) {
        $text = $line.Trim()
        if (-not $text -or $text.StartsWith('#')) { continue }
        $idx = $text.IndexOf('=')
        if ($idx -lt 1) { continue }
        $key = $text.Substring(0, $idx).Trim()
        $val = $text.Substring($idx + 1).Trim()
        if ($val.Length -ge 2 -and (
                ($val.StartsWith('"') -and $val.EndsWith('"')) -or
                ($val.StartsWith("'") -and $val.EndsWith("'")))) {
            $val = $val.Substring(1, $val.Length - 2)
        }
        # 不覆盖调用方已显式设置的环境变量（命令行 > .env）
        if (-not [Environment]::GetEnvironmentVariable($key, 'Process')) {
            Set-Item -Path "Env:$key" -Value $val
        }
    }
}
