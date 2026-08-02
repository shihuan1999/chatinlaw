#!/usr/bin/env bash
# 法智 — 法律知识助手 一键启动脚本
set -e

cd "$(dirname "$0")"

# 1) 选择 Python（优先 3.11/3.12/3.13）
if command -v python3.11 >/dev/null 2>&1; then PY=python3.11
elif command -v python3.12 >/dev/null 2>&1; then PY=python3.12
elif command -v python3.13 >/dev/null 2>&1; then PY=python3.13
else PY=python3; fi

# 2) 虚拟环境
if [ ! -d ".venv" ]; then
  echo "▸ 创建虚拟环境 ($PY)…"
  "$PY" -m venv .venv
fi
source .venv/bin/activate

# 3) 依赖
echo "▸ 校验依赖…"
pip install -q -r requirements.txt

# 4) 启动
echo "▸ 启动法智…"
exec python app.py
