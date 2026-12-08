#!/usr/bin/env bash
# The rubric's "stand out" suggestions that need the API. Run after `make run`.
#
#   1. System 1 on a second model          -> evidence/system1/model-compare/
#   2. System 1 fed deliberately hard claims -> evidence/system1/break-on-purpose/
#   3. System 2 case-facts position experiment -> evidence/system2/experiments/
#   4. System 4 live shift against the API -> evidence/system4/live/
#   5. System 1 diagnostic: the model's final text when it ends without a terminal tool
#                                          -> evidence/system1/diagnostics/final_text.md
#   6. System 4 diagnostic: stop_reason + JSON block of the live reply
#                                          -> evidence/system4/live/diagnose.md
#
# The offline stand-out items (System 3 breakage, System 4 fork path and recovery table)
# already run as part of `make run`.
#
# COMPARE_MODEL overrides the comparison model (default claude-sonnet-4-6). With the
# Udacity key, `echo $ANTHROPIC_MODELS` in the Vocareum terminal lists accepted ids.
source "$(dirname "$0")/common.sh"
require_api_key

COMPARE_MODEL="${COMPARE_MODEL:-claude-sonnet-4-6}"

log "experiment 1/6: System 1 on $COMPARE_MODEL"
"$REPO_ROOT/scripts/run_system1.sh" --model "$COMPARE_MODEL" --label model-compare

log "experiment 2/6: System 1 on two deliberately hard claims"
"$REPO_ROOT/scripts/run_system1.sh" --label break-on-purpose \
  --fixture xtra_01_three_incidents_one_call --fixture xtra_02_unknown_policy

log "experiment 3/6: System 2 case-facts position"
run_dir="$WORK/system2/runs/$(cat "$EVIDENCE/system2/run/RUN_ID")"
(cd "$WORK/system2" && .venv/bin/python "$REPO_ROOT/scripts/system2_extras.py" position \
  --run-dir "$run_dir" --out "$EVIDENCE/system2/experiments")

log "experiment 4/6: System 4 live shift"
"$REPO_ROOT/scripts/run_system4.sh" --live

log "experiment 5/6: System 1 final-text diagnostic"
(cd "$WORK/system1" && .venv/bin/python "$REPO_ROOT/scripts/system1_extras.py" final-text \
  --fixture claim_01_kitchen_fire --fixture claim_06_low_confidence_escalation \
  --fixture claim_07_tree_falls_on_car \
  --out "$EVIDENCE/system1/diagnostics/final_text.md" | scrub > /dev/null)

log "experiment 6/6: System 4 live-reply diagnostic"
(cd "$WORK/system4" && CLAUDE_MODEL="${S4_LIVE_MODEL:-${CLAUDE_MODEL:-claude-sonnet-4-6}}" \
  .venv/bin/python "$REPO_ROOT/scripts/system4_extras.py" live-diagnose \
  --out "$EVIDENCE/system4/live/diagnose.md" > /dev/null)

log "experiments done. Next: make brief"
