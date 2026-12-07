#!/usr/bin/env bash
# Starts WORLDVIEW on http://127.0.0.1:8000 (this computer only).
# For AI answers/explainers:  export ANTHROPIC_API_KEY=...   (or put it in a file called .env next to this script)
set -e
cd "$(dirname "$0")"
if [ -f .env ]; then set -a; . ./.env; set +a; fi
if [ ! -x .venv/bin/python ]; then
  echo "First run: setting things up (about a minute)…"
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
PORT="${PORT:-8000}"
if lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Something is already running on port $PORT, opening it."
  open "http://127.0.0.1:$PORT" 2>/dev/null || true
  exit 0
fi
( sleep 4; open "http://127.0.0.1:$PORT" 2>/dev/null || true ) &
echo "WORLDVIEW is running at http://127.0.0.1:$PORT  (close this window to stop it)"
PORT="$PORT" exec .venv/bin/python serve.py
