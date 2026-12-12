#!/usr/bin/env bash
# SmartTradeX backend (macOS / Linux). First run: creates .venv, installs packages, seeds data, trains the model.
set -e
cd "$(dirname "$0")/backend"
PY=""
for c in python3.12 python3.11 python3; do command -v "$c" >/dev/null 2>&1 && { PY="$c"; break; }; done
if [ -z "$PY" ]; then
  echo "Python 3 is not installed. Install Python 3.11 from https://www.python.org/downloads/macos/ and run again."; exit 1
fi
if [ ! -d .venv ]; then
  echo ">> Creating virtual environment with $PY"; "$PY" -m venv .venv
  . .venv/bin/activate
  echo ">> Installing packages (first run only, a few minutes)"; pip install --upgrade pip -q; pip install -r requirements.txt
else
  . .venv/bin/activate
fi
[ -f .env ] || cp .env.example .env
python seed.py
echo ">> Backend starting: http://localhost:8000/docs"
uvicorn main:app --reload --reload-dir app --port 8000
