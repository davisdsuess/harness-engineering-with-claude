#!/usr/bin/env bash
# Task 2: run the stop_reason-driven claims intake agent over all 8 fixtures (needs API key).
#
#   python -m claims_intake.run --all
#   -> runs/<timestamp>/{summary.md, traces/*.jsonl, queues/*.jsonl, escalations.jsonl}
#
# The whole run directory is copied to evidence/system1/<label>/ (default label: run),
# the console output to evidence/system1/<label>/run.log.
#
# Usage: scripts/run_system1.sh [--model ID] [--label NAME] [--fixture NAME ...]
#   --model    any model id your key accepts (default: CLAUDE_MODEL / ANTHROPIC_MODEL / Haiku 4.5)
#   --label    evidence sub-folder name, e.g. "model-sonnet" for a comparison run
#   --fixture  run single fixtures instead of --all; a name found in experiments/system1/
#              is copied into the work dir first (used by the break-it-on-purpose runs)
source "$(dirname "$0")/common.sh"

sys=system1
MODEL_ARGS=()
LABEL="run"
FIXTURES=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --model) MODEL_ARGS=(--model "$2"); shift 2 ;;
    --label) LABEL="$2"; shift 2 ;;
    --fixture) FIXTURES+=("$2"); shift 2 ;;
    *) die "unknown argument: $1" ;;
  esac
done

require_work "$sys"
require_api_key
W="$WORK/$sys"
E="$EVIDENCE/$sys/$LABEL"
PY="$W/.venv/bin/python"
cd "$W"

if [[ ${#FIXTURES[@]} -eq 0 ]]; then
  SEL_ARGS=(--all)
  sel_desc="--all"
else
  # run.py takes one --fixture per invocation; we run each into its own runs/<ts>/ and
  # merge the results below. Experiment fixtures are copied in from experiments/system1/.
  for fx in "${FIXTURES[@]}"; do
    if [[ -f "$REPO_ROOT/experiments/system1/$fx.json" ]]; then
      cp "$REPO_ROOT/experiments/system1/$fx.json" "fixtures/claims/$fx.json"
    fi
  done
  sel_desc="--fixture ${FIXTURES[*]}"
fi

rm -rf "$E" && mkdir -p "$E"
log "$sys: python -m claims_intake.run $sel_desc ${MODEL_ARGS[*]:-}  (live API calls)"

run_once() {
  local -a args=("$@")
  local out rc
  set +e
  out="$("$PY" -m claims_intake.run "${args[@]}" ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"} 2>&1)"
  rc=$?
  set -e
  printf '%s\n# exit code: %s\n\n' "$out" "$rc" | scrub >> "$E/run.log"
  printf '%s\n' "$out" | sed -n 's/^run_dir: //p' | tail -1
}

{
  evidence_header "$sys" "python -m claims_intake.run $sel_desc ${MODEL_ARGS[*]:-}"
  echo "\$ python -m claims_intake.run $sel_desc ${MODEL_ARGS[*]:-}"
  echo
} > "$E/run.log"

if [[ ${#FIXTURES[@]} -eq 0 ]]; then
  run_dir="$(run_once --all)"
  [[ -n "$run_dir" && -d "$run_dir" ]] || die "no run_dir found, see evidence/$sys/$LABEL/run.log"
  cp -R "$run_dir/." "$E/"
  echo "$(basename "$run_dir")" > "$E/RUN_ID"
else
  for fx in "${FIXTURES[@]}"; do
    run_dir="$(run_once --fixture "$fx")"
    [[ -n "$run_dir" && -d "$run_dir" ]] || die "no run_dir for $fx, see evidence/$sys/$LABEL/run.log"
    mkdir -p "$E/$fx"
    cp -R "$run_dir/." "$E/$fx/"
    sleep 1   # run dirs are named by second; keep them distinct
  done
fi

sed -n '/^# Run summary/,$p' "$E/summary.md" 2>/dev/null || true
grep -E 'outcome=|total estimated cost' "$E/run.log" || true
log "$sys: done -> evidence/$sys/$LABEL/"
