#!/usr/bin/env bash
# Task 5: run the Layer 3 orchestrator for shift C, offline against the recorded response.
#
#   1. reset data/ (so the evidence is reproducible), seed the warm tier from fixtures
#   2. run-shift --shift C --since 2026-04-01T00:00:00Z --recorded-response ...
#   3. capture: shift output, hot_state.json + byte size, scratchpad, SQL slice vs total
#   4. extras: crash-recovery decision table, fork path with two hypotheses
#
# Usage: scripts/run_system4.sh [--live]
#   --live  additionally run the same shift against the real API (needs ANTHROPIC_API_KEY),
#           in a separate data dir, saved to evidence/system4/live/
source "$(dirname "$0")/common.sh"

LIVE=0
[[ "${1:-}" == "--live" ]] && LIVE=1

sys=system4
require_work "$sys"
W="$WORK/$sys"
E="$EVIDENCE/$sys"
PY="$W/.venv/bin/python"
SINCE="2026-04-01T00:00:00Z"
RECORDED="fixtures/recorded_responses/shift_C_2026-04-30.json"
SEED='import json; from pathlib import Path; from shift_monitor.warm import WarmStore; w=WarmStore(Path("data/warm.sqlite")); w.initialize(); w.insert_many(json.load(open("fixtures/defects.json"))); print("warm rows:", w.count())'

mkdir -p "$E"
cd "$W"

log "$sys: resetting data/ and seeding the warm tier"
rm -rf data
{
  evidence_header "$sys" "seed warm tier from fixtures/defects.json"
  echo "\$ python -c '<seed snippet from the project instructions>'"
  "$PY" -c "$SEED"
} > "$E/seed.log" 2>&1

log "$sys: run-shift --shift C (recorded response, offline)"
set +e
{
  evidence_header "$sys" "run-shift (offline, recorded response)"
  echo "\$ python -m shift_monitor run-shift --shift C --warm-db data/warm.sqlite --since $SINCE --recorded-response $RECORDED"
  echo
  "$PY" -m shift_monitor run-shift --shift C --warm-db data/warm.sqlite \
    --since "$SINCE" --recorded-response "$RECORDED" 2>&1
  rc=$?
  echo
  echo "# exit code: $rc"
} | scrub > "$E/shift_run.log"
set -e
grep -q '^# exit code: 0' "$E/shift_run.log" || die "shift run failed, see evidence/$sys/shift_run.log"

cp data/hot_state.json "$E/hot_state.json"
cp data/shift_scratchpad.jsonl "$E/shift_scratchpad.jsonl"
bytes=$(wc -c < data/hot_state.json | tr -d ' ')
cat > "$E/hot_state_size.txt" <<EOF
data/hot_state.json: $bytes bytes
budget (shift_monitor/state.py HOT_STATE_BYTE_BUDGET): 5120 bytes
headroom: $((5120 - bytes)) bytes ($(( (bytes * 100 + 2560) / 5120 ))% of budget used)
scratchpad lines after run: $(wc -l < data/shift_scratchpad.jsonl | tr -d ' ')
EOF
log "$sys: hot_state.json = $bytes bytes"

log "$sys: SQL slice vs warm-tier total"
"$PY" "$REPO_ROOT/scripts/system4_extras.py" sql-slice --since "$SINCE" --out "$E/sql_slice.md"

log "$sys: crash-recovery decision table"
"$PY" "$REPO_ROOT/scripts/system4_extras.py" recovery-demo --out "$E/recovery_demo.md" > /dev/null

log "$sys: fork path (two hypotheses)"
"$PY" "$REPO_ROOT/scripts/system4_extras.py" fork-demo --out "$E/fork_demo.md" > /dev/null
rm -rf "$E/forks" && cp -R data/forks "$E/forks"
cp data/shift_scratchpad.jsonl "$E/shift_scratchpad_after_merge.jsonl"

log "$sys: pitfall check: the same run WITHOUT --since (as printed in the upstream README)"
T="$(mktemp -d)"
cp data/warm.sqlite "$T/warm.sqlite"
{
  evidence_header "$sys" "pitfall: run-shift without --since (default = 8h ago)"
  echo "\$ python -m shift_monitor run-shift --shift C --warm-db <copy> --recorded-response $RECORDED"
  echo
  "$PY" -m shift_monitor run-shift --shift C --warm-db "$T/warm.sqlite" --hot-state "$T/hot.json" \
    --scratchpad "$T/pad.jsonl" --recorded-response "$RECORDED" 2>&1 | grep -v ' INFO '
  echo
  echo "# The fixtures are dated March/April 2026, so an 8-hour window selects 0 rows,"
  echo "# yet the recorded response still reports 5 capacitor defects: offline mode replays"
  echo "# the same text whatever the prompt contains."
} | scrub > "$E/pitfall_no_since.log"
rm -rf "$T"

if [[ $LIVE -eq 1 ]]; then
  require_api_key
  log "$sys: live run against the API (separate data dir data_live/)"
  rm -rf data_live && mkdir -p data_live && cp data/warm.sqlite data_live/warm.sqlite
  mkdir -p "$E/live"
  # The project's default (claude-sonnet-4-5-20250929) has been retired; pick a current model
  # through the env var the client already reads, without touching the reference code.
  LIVE_MODEL="${S4_LIVE_MODEL:-${CLAUDE_MODEL:-claude-sonnet-4-6}}"
  {
    evidence_header "$sys" "run-shift LIVE (model: $LIVE_MODEL)"
    CLAUDE_MODEL="$LIVE_MODEL" "$PY" -m shift_monitor run-shift --shift C --warm-db data_live/warm.sqlite \
      --hot-state data_live/hot_state.json --scratchpad data_live/shift_scratchpad.jsonl \
      --since "$SINCE" 2>&1
  } 2>&1 | scrub > "$E/live/shift_run.log"
  cp data_live/hot_state.json data_live/shift_scratchpad.jsonl "$E/live/"
  echo "data_live/hot_state.json: $(wc -c < data_live/hot_state.json | tr -d ' ') bytes" > "$E/live/hot_state_size.txt"
fi

log "$sys: done -> evidence/$sys/"
