#!/usr/bin/env bash
# =====================================================================
# CRBS 比赛版 · 演示模式一键启动（H2 文件库，无需 MySQL / 无需环境变量）
# 用法：./start-demo.sh [端口] [--no-browser]
#      默认端口 8080；端口也可用环境变量 PORT 或 .env 指定
# 行为：jar 不存在时自动 Maven 构建；启动前清空 data/（每次启动重置演示数据）；
#       启动后尝试打开浏览器（--no-browser 或 CRBS_NO_BROWSER=1 可关闭）；Ctrl+C 停止。
# 适用：Linux / macOS / WSL / Git Bash；Windows 原生请用 start-demo.bat。
# 注意：直接 `java -jar ... --spring.profiles.active=demo` 重复启动时请先删除 data/
#       （本脚本已自动处理；原因见 deploy/部署说明.md「常见问题」）。
# =====================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# ---- 读取 .env（可选；安全解析，不 source，避免值中的 & 等字符被 shell 解释） ----
load_env() {
  [ -f .env ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    case "$line" in *=*) ;; *) continue ;; esac
    key="${line%%=*}"
    val="${line#*=}"
    key="$(printf '%s' "$key" | tr -d '[:space:]')"
    [ -z "$key" ] && continue
    case "$val" in
      \"*\") val="${val#\"}"; val="${val%\"}" ;;
      \'*\') val="${val#\'}"; val="${val%\'}" ;;
    esac
    # 不覆盖调用方已显式设置的环境变量（命令行 > .env）
    if [ -z "$(eval "printf '%s' \"\${$key:-}\"")" ]; then
      export "$key=$val"
    fi
  done < .env
}
load_env

PORT_ARG=""
NO_BROWSER="${CRBS_NO_BROWSER:-}"
for arg in "$@"; do
  case "$arg" in
    --no-browser) NO_BROWSER=1 ;;
    *) if [ -z "$PORT_ARG" ]; then PORT_ARG="$arg"; fi ;;
  esac
done
PORT="${PORT_ARG:-${PORT:-8080}}"
export PORT

JAR="booking-backend/target/booking-backend-1.0.0.jar"
if [ ! -f "$JAR" ]; then
  echo "[1/3] 未找到 $JAR，开始构建（首次需下载依赖，约 1-3 分钟）..."
  if ! command -v mvn >/dev/null 2>&1; then
    echo "[错误] 未找到 mvn 命令，无法自动构建。请安装 Maven 3.9+ 后重试。" >&2
    exit 1
  fi
  if [ -f "../.mvn-settings.xml" ]; then
    mvn -B -s "../.mvn-settings.xml" -f booking-backend/pom.xml clean package -DskipTests
  else
    mvn -B -f booking-backend/pom.xml clean package -DskipTests
  fi
else
  echo "[1/3] 已找到 $JAR。"
fi

echo "[2/3] 重置演示数据（删除 data/，启动时按种子重建：6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 预约）..."
rm -rf data
mkdir -p data

export SPRING_PROFILES_ACTIVE=demo
export DEMO_DB_PATH="${DEMO_DB_PATH:-./data/crbs}"

echo "[3/3] 启动 CRBS 演示服务（H2 文件库，无需 MySQL）..."
echo
echo "  访问地址：http://localhost:${PORT}/"
echo "  智能助手：http://localhost:${PORT}/ai-assistant.html"
echo "  演示账号：admin / 123456（管理员）  student01~student05 / 123456（学生）"
echo "  停止服务：Ctrl+C；或在另一终端运行 ./stop.sh ${PORT}"
echo "  演示边界：单用户/有限并发；每次启动自动重置演示数据；详见 deploy/部署说明.md"
echo
if [ -z "$NO_BROWSER" ]; then
  (
    sleep 5
    if command -v xdg-open >/dev/null 2>&1; then xdg-open "http://localhost:${PORT}/" >/dev/null 2>&1 || true
    elif command -v open >/dev/null 2>&1; then open "http://localhost:${PORT}/" >/dev/null 2>&1 || true
    fi
  ) &
fi

exec java -jar "$JAR" --spring.profiles.active=demo --server.port="$PORT"
