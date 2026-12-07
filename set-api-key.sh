#!/usr/bin/env bash
# Saves your Anthropic API key for WORLDVIEW (AI answers, explainers, Junior helper).
# The key is typed into a hidden prompt, checked with Anthropic, stored in .env (owner-only), and the server restarts.
set -e
cd "$(dirname "$0")"

echo
echo "WORLDVIEW AI setup"
echo "Get a key at https://console.anthropic.com/settings/keys  (it starts with sk-ant-)"
echo
printf "Paste your API key (it will not show as you type), then press Return: "
read -rs KEY
echo
KEY="$(printf '%s' "$KEY" | tr -d '[:space:]')"
if [ -z "$KEY" ]; then echo "No key entered. Nothing changed."; exit 1; fi

echo "Checking the key with Anthropic…"
CODE=$(curl -s -o /dev/null -w "%{http_code}" https://api.anthropic.com/v1/models \
  -H "x-api-key: $KEY" -H "anthropic-version: 2023-06-01" || echo 000)
if [ "$CODE" != "200" ]; then
  echo "Anthropic did not accept that key (HTTP $CODE). Nothing was saved."
  echo "Check that you copied the whole key, and that your account has credit."
  exit 1
fi

umask 077
printf 'ANTHROPIC_API_KEY=%s\n' "$KEY" > .env
chmod 600 .env
echo "Key accepted and saved to $(pwd)/.env"

if launchctl print "gui/$(id -u)/com.worldview.server" >/dev/null 2>&1; then
  launchctl kickstart -k "gui/$(id -u)/com.worldview.server"
  echo "Restarting WORLDVIEW…"
  sleep 6
fi
if curl -s http://127.0.0.1:8000/api/meta | grep -q '"ai_available":true'; then
  echo "Done. AI is ON. Open http://127.0.0.1:8000 and try 'Ask AI'."
else
  echo "Saved, but the server doesn't show AI as on yet. Restart it, or run ./run.sh."
fi
