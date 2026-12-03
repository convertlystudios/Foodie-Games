#!/bin/sh
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  PY=""
  for c in python3.15 python3.14 python3.13 python3.12 python3.11 python3.10; do
    if command -v "$c" >/dev/null 2>&1; then PY="$c"; break; fi
  done
  [ -n "$PY" ] || { echo "Please install Python 3.15 from python.org"; exit 1; }
  "$PY" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
