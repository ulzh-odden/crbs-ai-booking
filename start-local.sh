#!/usr/bin/env bash
# =====================================================================
# CRBS 比赛版 · 本地开发模式（MySQL + 后端 8080 + 前端 8081）
# 用法：./start-local.sh
# 前置：复制 .env.example 为 .env，填写 DB_PASSWORD 与 APP_TOKEN_SECRET；
#       本机 MySQL 8 已启动（默认 localhost:3306，数据库 campus_booking 会被重建）。
# 说明：先导入 sql/01_schema.sql + 02_seed.sql 重置种子，再后台启动后端与前端，
#       日志写入 logs/，PID 写入 .crbs-*.pid；用 ./stop.sh 停止。
#       没有 MySQL 时请改用 ./start-demo.sh（H2 演示模式）。
# =====================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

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
    if [ -z "$(eval "printf '%s' \"\${$key:-}\"")" ]; then
      export "$key=$val"
    fi
  done < .env
}
load_env

if [ -z "${DB_PASSWORD:-}" ]; then
  echo "[错误] 未设置 DB_PASSWORD（MySQL 口令）。" >&2
  echo "       请复制 .env.example 为 .env 并填写 DB_PASSWORD / APP_TOKEN_SECRET。" >&2
  echo "       没有 MySQL 时请改用 ./start-demo.sh（H2 演示模式，无需 MySQL）。" >&2
  exit 1
fi
if [ -z "${APP_TOKEN_SECRET:-}" ]; then
  echo "[错误] 未设置 APP_TOKEN_SECRET（登录 token 签名密钥）。" >&2
  echo "       请在 .env 中填写（可用 openssl rand -hex 32 生成）。" >&2
  exit 1
fi
export SPRING_PROFILES_ACTIVE="${SPRING_PROFILES_ACTIVE:-mysql}"

# ---- MySQL 连接参数（从 DB_URL 解析 host/port，默认 127.0.0.1:3306） ----
DB_URL="${DB_URL:-jdbc:mysql://localhost:3306/campus_booking}"
DB_USERNAME="${DB_USERNAME:-root}"
DB_HOST="$(printf '%s' "$DB_URL" | sed -n 's#^jdbc:mysql://\([^/:?]*\).*#\1#p')"
DB_PORT="$(printf '%s' "$DB_URL" | sed -n 's#^jdbc:mysql://[^/:?]*:\([0-9]*\).*#\1#p')"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"

MYSQL_BIN="${MYSQL_BIN:-mysql}"
if ! command -v "$MYSQL_BIN" >/dev/null 2>&1; then
  echo "[错误] 未找到 mysql 客户端（$MYSQL_BIN）。请安装 MySQL 8 客户端或设置 MYSQL_BIN。" >&2
  exit 1
fi

echo "[1/4] 初始化 MySQL 数据库（sql/01_schema.sql + sql/02_seed.sql）..."
MYSQL_PWD="$DB_PASSWORD" "$MYSQL_BIN" -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USERNAME" \
  --default-character-set=utf8mb4 < sql/01_schema.sql
MYSQL_PWD="$DB_PASSWORD" "$MYSQL_BIN" -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USERNAME" \
  --default-character-set=utf8mb4 < sql/02_seed.sql
unset MYSQL_PWD

# ---- jar ----
JAR="booking-backend/target/booking-backend-1.0.0.jar"
if [ ! -f "$JAR" ]; then
  echo "      未找到 jar，开始构建（首次需下载依赖）..."
  if [ -f "../.mvn-settings.xml" ]; then
    mvn -B -s "../.mvn-settings.xml" -f booking-backend/pom.xml clean package -DskipTests
  else
    mvn -B -f booking-backend/pom.xml clean package -DskipTests
  fi
fi

mkdir -p logs .tmp

echo "[2/4] 启动后端（MySQL profile，http://localhost:8080）..."
nohup java -jar "$JAR" > logs/backend.log 2>&1 &
echo $! > .crbs-backend.pid

echo "[3/4] 启动前端静态服务（http://localhost:8081）..."
PY="${PYTHON_BIN:-}"
if [ -z "$PY" ]; then
  for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
  done
fi
if [ -z "$PY" ]; then
  echo "[错误] 未找到 python3/python，无法启动前端静态服务；可手动执行：python -m http.server 8081 --directory booking-frontend" >&2
  exit 1
fi
nohup "$PY" -m http.server 8081 --directory booking-frontend > logs/frontend.log 2>&1 &
echo $! > .crbs-frontend.pid

echo "[4/4] 等待后端就绪..."
READY=0
for i in $(seq 1 40); do
  if curl -fsS -o /dev/null "http://localhost:8080/api/stats" 2>/dev/null; then READY=1; break; fi
  sleep 1
done
if [ "$READY" = "1" ]; then
  echo "      后端已就绪（日志：logs/backend.log）"
else
  echo "      后端尚未就绪（可能仍在启动，请查看 logs/backend.log）"
fi

echo
echo "  前端页面：http://localhost:8081/index.html"
echo "  后端接口：http://localhost:8080/api/stats"
echo "  演示账号：admin / 123456（管理员）  student01~student05 / 123456（学生）"
echo "  停止服务：./stop.sh"
echo
exit 0
