#!/usr/bin/env bash
# Task 4: validate the Claude Code config. No API key needed.
#
#   python -m ecommerce_team_config .   -> expect OK, exit 0
#   + the .claude/ structure (glob frontmatter, /review, skill context: fork + allowed-tools)
#   + extras: rule-matching simulation, three deliberate breakages the validator catches
source "$(dirname "$0")/common.sh"

sys=system3
require_work "$sys"
W="$WORK/$sys"
E="$EVIDENCE/$sys"
PY="$W/.venv/bin/python"
mkdir -p "$E"
cd "$W"

log "$sys: python -m ecommerce_team_config ."
set +e
{
  evidence_header "$sys" "configuration validator"
  echo "\$ python -m ecommerce_team_config ."
  "$PY" -m ecommerce_team_config . 2>&1
  rc=$?
  echo "# exit code: $rc"
} > "$E/validator.log"
set -e
grep -q '^# exit code: 0' "$E/validator.log" || die "validator failed, see evidence/$sys/validator.log"

log "$sys: capturing .claude/ structure"
"$PY" "$REPO_ROOT/scripts/system3_extras.py" structure --out "$E/claude_structure.md" > /dev/null

log "$sys: rule-matching simulation"
"$PY" "$REPO_ROOT/scripts/system3_extras.py" rule-match --out "$E/rule_matching.md" > /dev/null

log "$sys: breaking the config on purpose"
"$PY" "$REPO_ROOT/scripts/system3_extras.py" break --out "$E/break_on_purpose.md" > /dev/null

log "$sys: done -> evidence/$sys/"
