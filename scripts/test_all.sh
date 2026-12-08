#!/usr/bin/env bash
# Task 1, part 2 (and the "Tests pass" check): run each system's own pytest suite inside
# its own venv and save the full verbose log to evidence/<system>/pytest.log.
#
# Usage: scripts/test_all.sh [system1 system2 ...] [--log-name NAME]
#   --log-name  file name inside evidence/<system>/ (default: pytest.log)
source "$(dirname "$0")/common.sh"

LOG_NAME="pytest.log"
TARGETS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --log-name) LOG_NAME="$2"; shift 2 ;;
    system[1-4]) TARGETS+=("$1"); shift ;;
    *) die "unknown argument: $1" ;;
  esac
done
[[ ${#TARGETS[@]} -gt 0 ]] || TARGETS=("${SYSTEMS[@]}")

overall=0
summary=()
for sys in "${TARGETS[@]}"; do
  require_work "$sys"
  out="$EVIDENCE/$sys/$LOG_NAME"
  mkdir -p "$(dirname "$out")"
  log "$sys: pytest tests/ -v  ->  evidence/$sys/$LOG_NAME"
  set +e
  {
    evidence_header "$sys" "pytest tests/ -v (expected: $(system_expected_tests "$sys") tests)"
    echo "\$ cd work/$sys && source .venv/bin/activate && pytest tests/ -v"
    echo
    # -o addopts=-ra: some projects set addopts=-q, which would cancel out -v.
    (cd "$WORK/$sys" && .venv/bin/python -m pytest tests/ -v -o addopts=-ra -p no:cacheprovider 2>&1) > "$out.raw"
    rc=$?
    scrub < "$out.raw"; rm -f "$out.raw"
    echo
    echo "# exit code: $rc"
  } > "$out"
  set -e
  result_line="$(grep -E '^=+ .*(passed|failed|error).* in [0-9.]+s' "$out" | tail -1 | sed -E 's/^=+ //; s/ =+$//')"
  code="$(grep -E '^# exit code:' "$out" | awk '{print $4}')"
  [[ "$code" == "0" ]] || overall=1
  summary+=("$sys  expected $(system_expected_tests "$sys")  ->  ${result_line:-no result line}  (exit $code)")
done

echo
for line in "${summary[@]}"; do echo "  $line"; done
exit $overall
