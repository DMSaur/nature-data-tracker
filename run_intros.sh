#!/bin/bash
# 全量生成资源中文介绍：每轮取一批资料的下一组资源并生成，直到没有待写的资源。
# 用法：bash run_intros.sh [每轮项数，默认 1500]
cd "$(dirname "$0")" || exit 1
PY="$HOME/.pyenv/versions/3.11.0/bin/python3"
STEP="${1:-1500}"
WORKERS="${WORKERS:-6}"   # 并发路数；每轮开始时读取，改动后下一轮生效
LOG="logs/intros-$(date +%Y-%m-%d).log"
for round in $(seq 1 60); do
  echo "==== 第 $round 轮 $(date '+%F %T') ====" >> "$LOG"
  OUT=$("$PY" -W ignore fetch.py intros --run --limit "$STEP" --workers "$WORKERS" 2>&1 | tee -a "$LOG")
  echo "$OUT" | grep -q "，0 项待写" && break
  echo "$OUT" | grep -q "余额不足\|密钥\|Traceback" && { echo "接口或程序出错，停止" | tee -a "$LOG"; exit 1; }
done
echo "==== 全部结束 $(date '+%F %T') ====" | tee -a "$LOG"
