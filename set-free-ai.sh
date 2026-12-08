#!/usr/bin/env bash
# Turns on WORLDVIEW's AI using a FREE-tier provider (no Anthropic key needed).
# The key is typed into a hidden prompt, checked, stored in .env (owner-only), and the server restarts.
set -e
cd "$(dirname "$0")"

echo
echo "WORLDVIEW free AI setup"
echo "  1) Groq        (free key: https://console.groq.com/keys)"
echo "  2) Google Gemini (free key: https://aistudio.google.com/apikey)"
echo "  3) OpenRouter  (free key: https://openrouter.ai/keys, uses :free models)"
printf "Choose 1, 2 or 3: "
read -r C
case "$C" in
  1) P=groq;       BASE=https://api.groq.com/openai/v1;                          MODEL=llama-3.3-70b-versatile ;;
  2) P=gemini;     BASE=https://generativelanguage.googleapis.com/v1beta/openai; MODEL=gemini-2.0-flash ;;
  3) P=openrouter; BASE=https://openrouter.ai/api/v1;                            MODEL=meta-llama/llama-3.3-70b-instruct:free ;;
  *) echo "No valid choice. Nothing changed."; exit 1 ;;
esac

printf "Paste your key (it will not show as you type), then press Return: "
read -rs KEY; echo
KEY="$(printf '%s' "$KEY" | tr -d '[:space:]')"
[ -n "$KEY" ] || { echo "No key entered. Nothing changed."; exit 1; }

echo "Checking the key…"
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/models" -H "Authorization: Bearer $KEY" || echo 000)
if [ "$CODE" != "200" ]; then
  echo "The provider did not accept that key (HTTP $CODE). Nothing was saved."
  exit 1
fi

umask 077
touch .env
grep -v '^WORLDVIEW_LLM_' .env > .env.tmp || true
{ cat .env.tmp
  printf 'WORLDVIEW_LLM_PROVIDER=%s\nWORLDVIEW_LLM_API_KEY=%s\nWORLDVIEW_LLM_MODEL=%s\n' "$P" "$KEY" "$MODEL"; } > .env
rm -f .env.tmp; chmod 600 .env
echo "Saved to $(pwd)/.env (model: $MODEL)"

if launchctl print "gui/$(id -u)/com.worldview.server" >/dev/null 2>&1; then
  launchctl kickstart -k "gui/$(id -u)/com.worldview.server"; echo "Restarting WORLDVIEW…"; sleep 6
fi
if curl -s http://127.0.0.1:8000/api/meta | grep -q '"ai_available":true'; then
  echo "Done. AI is ON. Open http://127.0.0.1:8000 and try 'Ask AI'."
else
  echo "Saved, but the server doesn't show AI as on yet. Restart it, or run ./run.sh."
fi
