#!/bin/sh
# =====================================================================
# CRBS 比赛版 · 演示容器入口
# ---------------------------------------------------------------------
# 行为：
#   1) demo profile（默认）：每次启动先删除 H2 数据文件，再由 spring.sql.init
#      执行 db/h2/schema.sql + data.sql 重建种子（6 用户 / 5 开放+1 下线场地 /
#      8 时段 / 8 条有效预约 + 1 条逻辑删除）→ 与「每次启动重置演示数据」一致；
#      同时避免在受限沙箱/只读挂载场景下 H2 打开已存在数据文件时的只读问题。
#   2) mysql profile：不动数据目录，直接连接 DB_URL/DB_USERNAME/DB_PASSWORD 指定的 MySQL。
#   3) 通过 exec 启动 java，保证 SIGTERM 能直达 JVM（平台停服可优雅关闭）。
# =====================================================================
set -eu

DB_PATH="${DEMO_DB_PATH:-/app/data/crbs}"
DATA_DIR="$(dirname "$DB_PATH")"
mkdir -p "$DATA_DIR" 2>/dev/null || true

case "${SPRING_PROFILES_ACTIVE:-demo}" in
  *demo*)
    rm -f "${DB_PATH}.mv.db" "${DB_PATH}.trace.db" "${DB_PATH}.lock.db" 2>/dev/null || true
    echo "[entrypoint] demo profile: reset H2 data at ${DB_PATH} (seed: 6 users / 5+1 rooms / 8 slots / 8 reservations)"
    ;;
  *)
    echo "[entrypoint] profile=${SPRING_PROFILES_ACTIVE}: keep data dir ${DATA_DIR} (external/MySQL mode)"
    ;;
esac

exec java ${JAVA_OPTS:-} -jar /app/app.jar "$@"
