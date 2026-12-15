#!/usr/bin/env bash
# =====================================================================
# CRBS 比赛版 · 停止本机 CRBS 服务
# 用法：./stop.sh [端口...]      默认停止 8080（后端/演示）与 8081（前端）
# 示例：./stop.sh 8090            停止跑在 8090 的演示实例
# 说明：同时清理 start-local.sh 写入的 .crbs-*.pid 进程。
# =====================================================================
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

kill_pid() {
  local pid="$1"
  [ -z "$pid" ] && return 0
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    sleep 1
    kill -9 "$pid" 2>/dev/null || true
    return 1
  fi
  return 0
}

FOUND=0

# 1) PID 文件（start-local.sh）
for f in .crbs-backend.pid .crbs-frontend.pid; do
  if [ -f "$f" ]; then
    pid="$(cat "$f" 2>/dev/null || true)"
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      echo "[停止] $f -> PID $pid"
      kill_pid "$pid" || true
      FOUND=1
    fi
    rm -f "$f"
  fi
done

# 2) 按端口查监听进程
PORTS="${*:-8080 8081}"
for p in $PORTS; do
  pids=""
  if command -v lsof >/dev/null 2>&1; then
    pids="$(lsof -ti "tcp:$p" -sTCP:LISTEN 2>/dev/null || true)"
  fi
  if [ -z "$pids" ] && command -v fuser >/dev/null 2>&1; then
    pids="$(fuser "${p}/tcp" 2>/dev/null || true)"
  fi
  if [ -n "$pids" ]; then
    for pid in $pids; do
      echo "[停止] 端口 $p -> PID $pid"
      kill_pid "$pid" || true
      FOUND=1
    done
  fi
done

if [ "$FOUND" = "0" ]; then
  echo "未发现监听 $PORTS 的 CRBS 进程（可能已经停止）。"
else
  echo "[OK] 已发送停止信号。"
fi
exit 0
