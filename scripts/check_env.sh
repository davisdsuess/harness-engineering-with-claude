#!/usr/bin/env bash
# "Verify Your Setup" from the project page: Python version per venv, API key / base URL
# visibility, and which model each system will use. Never prints the key itself.
source "$(dirname "$0")/common.sh"

echo "Host python : $("$PYTHON" --version 2>&1)"
for sys in "${SYSTEMS[@]}"; do
  if [[ -x "$WORK/$sys/.venv/bin/python" ]]; then
    echo "$sys venv  : $("$WORK/$sys/.venv/bin/python" -c 'import sys; print(sys.version.split()[0])')"
  else
    echo "$sys venv  : (not set up, run: make setup)"
  fi
done

key="${ANTHROPIC_API_KEY:-}"
if [[ -z "$key" ]]; then
  echo "API key     : NOT SET (systems 1, 2 and 'make system4-live' need it; see .env.example)"
else
  kind="Anthropic key"; [[ "$key" == voc-* ]] && kind="Vocareum (Udacity) key"
  echo "API key     : set ($kind, ${#key} chars)"
fi
echo "Base URL    : ${ANTHROPIC_BASE_URL:-(default api.anthropic.com)}"
if [[ "$key" == voc-* && -z "${ANTHROPIC_BASE_URL:-}" ]]; then
  warn "voc- key without ANTHROPIC_BASE_URL -> every call will fail with 401"
  exit 1
fi
model="${CLAUDE_MODEL:-${ANTHROPIC_MODEL:-}}"
echo "Model       : ${model:-defaults (S1/S2: claude-haiku-4-5-20251001, S4 live: claude-sonnet-4-6 (S4_LIVE_MODEL))}"
