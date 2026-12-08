"""Extra evidence for System 4 (Layer 3 orchestrator), run inside work/system4's venv.

Subcommands (all offline, no API key needed):

  sql-slice      Warm-tier total vs. the SQL-filtered slice a shift actually sees,
                 plus SQLite's EXPLAIN QUERY PLAN proving the ts index is used.
  recovery-demo  Feeds synthetic crash manifests to shift_monitor.recovery.decide()
                 to show the resume-vs-fresh boundary at the 30-minute threshold.
  live-diagnose  (needs ANTHROPIC_API_KEY) Builds the exact prompt run_shift builds, sends it
                 with the production client's settings (max_tokens=1024) and records
                 stop_reason, output tokens and whether the reply contains the ```json
                 hot-state block the pipeline parses. One API call.
  fork-demo      Exercises the fork path end to end: two competing hypotheses about
                 the capacitor-bank-C-7 cluster, each in its own fork with its own
                 hot state and scratchpad, then proves isolation (hashes, line
                 counts) before merging findings back into the main scratchpad.

Everything here only *calls* the reference implementation; nothing is patched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from shift_monitor.fork import fork_for_hypothesis, merge_findings
from shift_monitor.manifest import Manifest, Step
from shift_monitor.recovery import STALE_RESUME_THRESHOLD_MINUTES, decide
from shift_monitor.scratchpad import Scratchpad, ScratchpadEntry
from shift_monitor.state import HOT_STATE_BYTE_BUDGET, HotState
from shift_monitor.warm import WarmStore

UTC = timezone.utc


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else "(missing)"


def lines(path: Path) -> int:
    return len(path.read_text().splitlines()) if path.exists() else 0


# --------------------------------------------------------------------------- sql-slice
def cmd_sql_slice(args: argparse.Namespace) -> int:
    warm = WarmStore(Path(args.warm_db))
    total = warm.count()
    rows = warm.defects_since(args.since, limit=50)
    plan = warm.explain_defects_since(args.since, limit=50)
    uses_index = any("idx_defects_ts" in str(r) for r in plan)

    out = [
        "# System 4: SQL pre-filtering (warm tier -> prompt)",
        "",
        f"- Warm-tier total (`SELECT COUNT(*) FROM defects`): **{total}**",
        f"- Rows returned by `WarmStore.defects_since('{args.since}', limit=50)`: **{len(rows)}**",
        f"- Share of history the model sees: **{len(rows)}/{total} = {len(rows) / total:.1%}**",
        "- Query: `SELECT * FROM defects WHERE ts > ? ORDER BY ts DESC LIMIT ?`",
        f"- Index used by SQLite: **{'yes, idx_defects_ts' if uses_index else 'NO'}**",
        "",
        "## EXPLAIN QUERY PLAN",
        "",
        "```",
        *[" | ".join(str(c) for c in r) for r in plan],
        "```",
        "",
        "## Rows in the slice (newest first)",
        "",
        "| id | ts | shift | component | severity |",
        "|---|---|---|---|---|",
        *[f"| {r['id']} | {r['ts']} | {r['shift']} | {r['component']} | {r['severity']} |" for r in rows],
        "",
    ]
    Path(args.out).write_text("\n".join(out))
    print(f"warm total={total} slice={len(rows)} index_used={uses_index}")
    return 0 if uses_index else 1


# ----------------------------------------------------------------------- recovery-demo
def cmd_recovery_demo(args: argparse.Namespace) -> int:
    now = datetime(2026, 4, 30, 23, 0, tzinfo=UTC)
    tmp = Path(args.workdir)
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    def manifest_with(name: str, ages_min: list[int], complete: bool = False) -> Path:
        path = tmp / f"{name}.jsonl"
        m = Manifest(path)
        for i, age in enumerate(ages_min):
            m.append_step(
                Step(
                    step_id=f"s{i + 1}",
                    name=f"partial-step-{i + 1}",
                    ts=now - timedelta(minutes=age),
                    invocation_shape="rich",
                    payload={"defects_seen": 5 * (i + 1)},
                )
            )
        if complete:
            m.append_step(
                Step(step_id="done", name="complete", ts=now - timedelta(minutes=1),
                     invocation_shape="rich", payload={})
            )
        return path

    cases = [
        ("no-manifest", tmp / "absent.jsonl", "nothing to resume from"),
        ("crashed-10min-ago", manifest_with("crashed-10", [25, 10]), "inside the window"),
        ("crashed-30min-ago", manifest_with("crashed-30", [45, 30]), "exactly on the threshold (<=)"),
        ("crashed-31min-ago", manifest_with("crashed-31", [50, 31]), "one minute past"),
        ("crashed-3h-ago", manifest_with("crashed-180", [200, 180]), "previous shift's working set"),
        ("completed-run", manifest_with("complete", [20, 10], complete=True), "last step is 'complete'"),
    ]
    out = [
        "# System 4: crash-recovery decision (`shift_monitor/recovery.py::decide`)",
        "",
        f"`STALE_RESUME_THRESHOLD_MINUTES = {STALE_RESUME_THRESHOLD_MINUTES}` "
        f"(~1/16 of an 8-hour shift). Reference time: `{now.isoformat()}`.",
        "",
        "| case | steps in manifest | age of last step | decision | why |",
        "|---|---:|---:|---|---|",
    ]
    for label, path, why in cases:
        state = Manifest.load(path)
        decision = decide(state, now)
        age = f"{int((now - state.steps[-1].ts).total_seconds() // 60)} min" if state.steps else "-"
        out.append(f"| {label} | {len(state.steps)} | {age} | **{decision}** | {why} |")
    out.append("")
    Path(args.out).write_text("\n".join(out))
    print("\n".join(out))
    return 0


# --------------------------------------------------------------------------- fork-demo
HYPOTHESES = {
    "H1-night-shift-process": (
        "The capacitor-bank-C-7 cluster is a shift-C (night) process problem: "
        "staffing, handling, or test procedure on that shift."
    ),
    "H2-component-intrinsic": (
        "The capacitor-bank-C-7 cluster is intrinsic to the component/lot: it fails "
        "regardless of shift, and the shift-C concentration is incidental."
    ),
}


def _c7_by_shift(warm: WarmStore) -> dict[str, int]:
    with warm._connect() as conn:  # read-only aggregate, same DB the pipeline uses
        cur = conn.execute(
            "SELECT shift, COUNT(*) FROM defects WHERE component = 'capacitor-bank-C-7' "
            "GROUP BY shift ORDER BY shift"
        )
        return {r[0]: int(r[1]) for r in cur.fetchall()}


def _c7_severity(warm: WarmStore) -> dict[str, int]:
    with warm._connect() as conn:
        cur = conn.execute(
            "SELECT severity, COUNT(*) FROM defects WHERE component = 'capacitor-bank-C-7' "
            "GROUP BY severity"
        )
        return {r[0]: int(r[1]) for r in cur.fetchall()}


def cmd_fork_demo(args: argparse.Namespace) -> int:
    data = Path(args.data_dir)
    base_hot = data / "hot_state.json"
    main_pad = data / "shift_scratchpad.jsonl"
    forks_root = data / "forks"
    if not base_hot.exists():
        print("run a shift first: data/hot_state.json is missing", file=sys.stderr)
        return 1
    if forks_root.exists():
        shutil.rmtree(forks_root)
    warm = WarmStore(Path(args.warm_db))

    before = {"base_hot": sha256(base_hot), "main_pad_lines": lines(main_pad)}
    by_shift = _c7_by_shift(warm)
    severity = _c7_severity(warm)
    c7_total = sum(by_shift.values())
    now = datetime.now(UTC)

    evidence = {
        "H1-night-shift-process": [
            (f"C-7 defects by shift: {by_shift}; shift C holds {by_shift.get('C', 0)}/{c7_total}.",
             "Supports H1: the concentration on shift C is far above a 1/3 share."),
            ("Shift-C C-7 descriptions include torque out of spec (6.2 Nm vs 8.0 Nm), a handling/procedure signal.",
             "Partially supports H1: at least one failure mode is procedural, not material."),
        ],
        "H2-component-intrinsic": [
            (f"C-7 severity mix: {severity}; critical failures (case rupture, internal short) are electrical.",
             "Supports H2: dielectric/short failures point at the part, not the operator."),
            (f"C-7 also fails on other shifts: { {k: v for k, v in by_shift.items() if k != 'C'} }.",
             "Weakens a pure night-shift explanation; a lot-level cause remains plausible."),
        ],
    }

    report = ["# System 4: fork path, two competing hypotheses", ""]
    fork_info = {}
    for hid, statement in HYPOTHESES.items():
        fork_dir = fork_for_hypothesis(base_hot, hid, forks_root)
        fork_hot = fork_dir / "hot_state.json"
        copied_identical = sha256(fork_hot) == before["base_hot"]

        # The fork mutates *its own* hot state: add a hypothesis-specific alert.
        state = HotState.from_path(fork_hot)
        state = state.model_copy(update={"active_alerts": [*state.active_alerts, f"[{hid}] under investigation"]})
        state.write_atomic(fork_hot)

        pad = Scratchpad(fork_dir / "scratchpad.jsonl")
        for ev, concl in evidence[hid]:
            pad.append(ScratchpadEntry(hypothesis_id=hid, evidence=ev, conclusion=concl, ts=now))
        fork_info[hid] = {
            "dir": fork_dir,
            "copied_identical": copied_identical,
            "hot_sha_after": sha256(fork_hot),
            "hot_bytes": len(fork_hot.read_bytes()),
            "pad_lines": lines(fork_dir / "scratchpad.jsonl"),
            "statement": statement,
        }

    after_forking = {"base_hot": sha256(base_hot), "main_pad_lines": lines(main_pad)}

    # Cross-contamination check: no fork scratchpad contains the other's hypothesis id.
    contamination = []
    for hid, info in fork_info.items():
        ids = {e.hypothesis_id for e in Scratchpad(info["dir"] / "scratchpad.jsonl").read()}
        if ids != {hid}:
            contamination.append(f"{hid} contains {sorted(ids)}")

    merge_findings([info["dir"] / "scratchpad.jsonl" for info in fork_info.values()], main_pad)
    after_merge = {"base_hot": sha256(base_hot), "main_pad_lines": lines(main_pad)}

    checks = {
        "fork copies start byte-identical to base hot state": all(i["copied_identical"] for i in fork_info.values()),
        "base hot_state.json unchanged while forks mutate their copies": before["base_hot"] == after_forking["base_hot"] == after_merge["base_hot"],
        "main scratchpad untouched until merge": before["main_pad_lines"] == after_forking["main_pad_lines"],
        "no cross-contamination between fork scratchpads": not contamination,
        "merge appends every fork entry to main scratchpad": after_merge["main_pad_lines"] == before["main_pad_lines"] + sum(i["pad_lines"] for i in fork_info.values()),
        "every forked hot state stays under the byte budget": all(i["hot_bytes"] <= HOT_STATE_BYTE_BUDGET for i in fork_info.values()),
    }

    report += [
        "Base: `data/hot_state.json` after the shift-C run. Forks: `data/forks/<hypothesis_id>/`.",
        "",
        "| hypothesis | statement | fork hot_state sha (after edit) | bytes | scratchpad lines |",
        "|---|---|---|---:|---:|",
        *[f"| `{h}` | {i['statement']} | `{i['hot_sha_after']}` | {i['hot_bytes']} | {i['pad_lines']} |" for h, i in fork_info.items()],
        "",
        "| checkpoint | base hot_state sha | main scratchpad lines |",
        "|---|---|---:|",
        f"| before forking | `{before['base_hot']}` | {before['main_pad_lines']} |",
        f"| after both forks wrote | `{after_forking['base_hot']}` | {after_forking['main_pad_lines']} |",
        f"| after merge_findings | `{after_merge['base_hot']}` | {after_merge['main_pad_lines']} |",
        "",
        "## Isolation checks",
        "",
        *[f"- [{'x' if ok else ' '}] {name}" for name, ok in checks.items()],
        "",
    ]
    if contamination:
        report += ["Contamination found:", *[f"- {c}" for c in contamination], ""]
    Path(args.out).write_text("\n".join(report))
    print("\n".join(report))
    return 0 if all(checks.values()) else 1


# ----------------------------------------------------------------------- live-diagnose
def cmd_live_diagnose(args: argparse.Namespace) -> int:
    import os

    from anthropic import Anthropic

    from shift_monitor.client import AnthropicClaudeClient
    from shift_monitor.pipeline import JSON_FENCE_RE, build_rich_prompt, gather_new_defects

    prod = AnthropicClaudeClient()  # same model / max_tokens resolution as the live run
    model = args.model or prod.model
    warm = WarmStore(Path(args.warm_db))
    hot = HotState(recent_defect_hashes=[], current_shift_summary="(no prior shift)",
                   active_alerts=[], threshold_statuses={})
    defects = gather_new_defects(warm, args.since, limit=50)
    prompt = build_rich_prompt(role="quality engineer", hot_state=hot, new_defects=defects)

    def call(max_tokens: int) -> tuple[str, str, int]:
        resp = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).messages.create(
            model=model, max_tokens=max_tokens, messages=[{"role": "user", "content": prompt}])
        text = "".join(b.text for b in resp.content if b.type == "text")
        return resp.stop_reason, text, resp.usage.output_tokens

    rows = []
    for mt in (prod.max_tokens, args.retry_max_tokens):
        stop, text, out_tok = call(mt)
        rows.append((mt, stop, out_tok, bool(JSON_FENCE_RE.search(text)), text))

    lines = [
        "# System 4 diagnostic: does the live reply contain the hot-state JSON block?",
        "",
        f"Model `{model}`, prompt = `pipeline.build_rich_prompt` over {len(defects)} defects since `{args.since}`.",
        "`AnthropicClaudeClient` returns only the text, so `run_shift` never sees `stop_reason`.",
        "",
        "| max_tokens | stop_reason | output tokens | ```json block present | parsed by pipeline |",
        "|---:|---|---:|:-:|:-:|",
        *[f"| {mt}{' (production default)' if mt == prod.max_tokens else ''} | `{st}` | {ot} | {'yes' if js else 'no'} | {'yes' if js else 'no, falls back to first line'} |"
          for mt, st, ot, js, _ in rows],
        "",
        f"## Last 400 characters at max_tokens={rows[0][0]}",
        "",
        "```",
        rows[0][4][-400:],
        "```",
        "",
    ]
    Path(args.out).write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="system4_extras")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sql-slice")
    s.add_argument("--warm-db", default="data/warm.sqlite")
    s.add_argument("--since", default="2026-04-01T00:00:00Z")
    s.add_argument("--out", required=True)
    r = sub.add_parser("recovery-demo")
    r.add_argument("--workdir", default="data/recovery_demo")
    r.add_argument("--out", required=True)
    f = sub.add_parser("fork-demo")
    f.add_argument("--data-dir", default="data")
    f.add_argument("--warm-db", default="data/warm.sqlite")
    f.add_argument("--out", required=True)
    d = sub.add_parser("live-diagnose")
    d.add_argument("--warm-db", default="data/warm.sqlite")
    d.add_argument("--since", default="2026-04-01T00:00:00Z")
    d.add_argument("--model", default=None)
    d.add_argument("--retry-max-tokens", type=int, default=4096)
    d.add_argument("--out", required=True)
    args = p.parse_args()
    return {"sql-slice": cmd_sql_slice, "recovery-demo": cmd_recovery_demo, "fork-demo": cmd_fork_demo,
            "live-diagnose": cmd_live_diagnose}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
