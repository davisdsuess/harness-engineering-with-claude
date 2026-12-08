#!/usr/bin/env bash
# Task 6/7 packaging: system1/ .. system4/ and the brief at the TOP LEVEL of one zip,
# no wrapper folder, as the submission instructions require.
source "$(dirname "$0")/common.sh"

BRIEF="$REPO_ROOT/reflection-brief.md"
OUT="$REPO_ROOT/dist/submission.zip"

for sys in "${SYSTEMS[@]}"; do
  [[ -f "$EVIDENCE/$sys/pytest.log" ]] || die "missing evidence/$sys/pytest.log (run: make test)"
done
[[ -f "$EVIDENCE/system1/run/summary.md" ]] || die "missing System 1 run (run: make system1)"
[[ -f "$EVIDENCE/system2/run/budget.json" ]] || die "missing System 2 run (run: make system2)"
grep -q "skipped" "$EVIDENCE/system2/pytest.log" && die "System 2 test log still shows skips; run: make system2"
grep -q "⟦" "$BRIEF" && warn "reflection-brief.md still contains ⟦placeholders⟧ (run: make brief, then proofread)"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
for sys in "${SYSTEMS[@]}"; do
  cp -R "$EVIDENCE/$sys" "$STAGE/$sys"
done
cp "$BRIEF" "$STAGE/reflection-brief.md"
[[ -f "$EVIDENCE/METRICS.md" ]] && cp "$EVIDENCE/METRICS.md" "$STAGE/METRICS.md"

mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
(cd "$STAGE" && zip -qr -X "$OUT" . -x '.*' -x '*/.*')
log "wrote ${OUT#"$REPO_ROOT"/}"
unzip -l "$OUT" | awk 'NR>3 && $4 !~ /\/$/ {print "  " $4}' | grep -E '^  [^/]+$|^  system[1-4]/[^/]+$' | head -40
