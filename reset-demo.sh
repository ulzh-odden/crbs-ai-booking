#!/usr/bin/env bash
# =====================================================================
# CRBS 比赛版 · 重置演示数据（删除 data/ 下的 H2 文件库）
# 用法：./reset-demo.sh [端口]   默认先尝试停止 8080 上的演示实例
# 说明：也可直接运行 ./start-demo.sh（每次启动本就会清空 data/ 并重建种子）。
# =====================================================================
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

DEMO_PORT="${1:-8080}"
echo "[1/2] 停止 ${DEMO_PORT} 端口上的 CRBS 进程（若在运行）..."
if [ -x ./stop.sh ]; then
  ./stop.sh "$DEMO_PORT" >/dev/null 2>&1 || true
else
  echo "      未找到 stop.sh，跳过停止步骤。"
fi

echo "[2/2] 删除演示数据目录 data/ ..."
if [ -d data ]; then
  rm -rf data
  echo "[OK] 已删除 data/。"
else
  echo "[OK] data/ 不存在，无需清理。"
fi
echo "下次运行 ./start-demo.sh 会自动按种子重建演示数据（6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 预约）。"
exit 0
