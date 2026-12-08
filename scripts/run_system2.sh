#!/usr/bin/env bash
# Task 3: run the context strategy (needs API key), then re-run the tests.
#
#   python -m retail_context.run --all
#   -> runs/<run_id>/{context.md, budget.json, case_facts_call.json, eval.jsonl, eval_control.jsonl}
#
# Afterwards the suite is re-run: its last two tests read the run's output, so it goes
# from "28 passed, 2 skipped" to "30 passed". That second log is System 2's test evidence.
#
# Usage: scripts/run_system2.sh [--model ID]
source "$(dirname "$0")/common.sh"

sys=system2
MODEL_ARGS=()
[[ "${1:-}" == "--model" ]] && MODEL_ARGS=(--model "$2")

require_work "$sys"
require_api_key
W="$WORK/$sys"
E="$EVIDENCE/$sys"
PY="$W/.venv/bin/python"
mkdir -p "$E"
cd "$W"

# Keep the pre-run test log (28 passed, 2 skipped) for the record.
[[ -f "$E/pytest.log" ]] && grep -q "skipped" "$E/pytest.log" && mv "$E/pytest.log" "$E/pytest_before_run.log"

log "$sys: python -m retail_context.run --all ${MODEL_ARGS[*]:-}  (live API calls)"
set +e
{
  evidence_header "$sys" "python -m retail_context.run --all ${MODEL_ARGS[*]:-}"
  echo "\$ python -m retail_context.run --all ${MODEL_ARGS[*]:-}"
  echo
  "$PY" -m retail_context.run --all ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"} 2>&1
  rc=$?
  echo
  echo "# exit code: $rc"
} | scrub | tee "$E/run.log"
set -e
grep -q '^# exit code: 0' "$E/run.log" || die "run failed, see evidence/$sys/run.log"

run_id="$(sed -n 's/^run_id: \([^ ]*\).*/\1/p' "$E/run.log" | head -1)"
[[ -d "runs/$run_id" ]] || die "run dir runs/$run_id not found"
rm -rf "$E/run" && mkdir -p "$E/run"
cp -R "runs/$run_id/." "$E/run/"
echo "$run_id" > "$E/run/RUN_ID"

log "$sys: re-running pytest now that run artifacts exist (expect 30 passed)"
"$REPO_ROOT/scripts/test_all.sh" system2

log "$sys: done -> evidence/$sys/"
