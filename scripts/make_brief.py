#!/usr/bin/env python3
"""Collect every number the reflection brief cites, straight from evidence/, then render it.

Outputs
  evidence/metrics.json      machine-readable, one key per cited number
  evidence/METRICS.md        human-readable overview (what each number is, where it came from)
  reflection-brief.md        brief/reflection-brief.tmpl.md with {{key}} placeholders filled

A placeholder whose evidence does not exist yet renders as  ⟦pending: <hint>⟧  so it is
obvious what still has to run. Standard library only; run with any Python 3.10+.

Usage: python3 scripts/make_brief.py [--check]
  --check  exit 1 if any placeholder is still pending (used by `make package`)
"""

from __future__ import annotations

import json
import os
import platform
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "evidence"
TEMPLATE = ROOT / "brief" / "reflection-brief.tmpl.md"
OUT_BRIEF = ROOT / "reflection-brief.md"

# Reuse the reference implementation's own cost table (stdlib-only module).
sys.path.insert(0, str(ROOT / "work" / "system1"))
try:
    from claims_intake.pricing import estimate_cost_usd  # type: ignore
except Exception:  # work/ not set up: fall back to Haiku 4.5 list price
    def estimate_cost_usd(model: str, i: int, o: int) -> float:  # type: ignore
        return i / 1e6 * 1.0 + o / 1e6 * 5.0

README_SAMPLE_S1 = {"routed": 7, "escalated": 1, "cost": 0.05, "model": "Haiku 4.5"}
README_SAMPLE_S2 = {"baseline": 47144, "assembled": 20350, "pct": 56.83, "active": 19538, "case_facts": 149}


# --------------------------------------------------------------------------- helpers
def env_file_value(key: str) -> str | None:
    """Read one non-secret setting from .env (the scripts source it; plain `python` does not)."""
    env = ROOT / ".env"
    if not env.exists():
        return None
    for ln in env.read_text(encoding="utf-8").splitlines():
        if ln.startswith(f"{key}="):
            return ln.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None


def read(p: Path) -> str | None:
    return p.read_text(encoding="utf-8") if p.exists() else None


def jsonl(p: Path) -> list[dict[str, Any]]:
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]


def fmt_usd(x: float) -> str:
    return f"${x:.4f}"


def pytest_counts(p: Path) -> dict[str, Any]:
    text = read(p)
    if not text:
        return {}
    line = ""
    for ln in text.splitlines():
        if re.match(r"^=+ .*(passed|failed|error)", ln):
            line = ln.strip("= ").strip()
    out: dict[str, Any] = {"line": line}
    for kind in ("passed", "skipped", "failed", "error"):
        m = re.search(rf"(\d+) {kind}", line)
        out[kind] = int(m.group(1)) if m else 0
    m = re.search(r"^# Python\s*:\s*(\S+)", text, re.M)
    out["python"] = m.group(1) if m else "?"
    return out


# ------------------------------------------------------------------------ System 1
def parse_s1_run(d: Path) -> dict[str, Any] | None:
    summary = read(d / "summary.md")
    if not summary:
        return None
    model = re.search(r"Model: `([^`]+)`", summary).group(1)  # type: ignore[union-attr]
    total = float(re.search(r"Estimated total cost: \*\*\$([0-9.]+)", summary).group(1))  # type: ignore[union-attr]
    rows: list[dict[str, Any]] = []
    header: list[str] = []
    for ln in summary.splitlines():
        if ln.startswith("| claim_id"):
            header = [c.strip() for c in ln.strip("|").split("|")]
        elif header and ln.startswith("| ") and not ln.startswith("| ---"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            rows.append(dict(zip(header, cells)))
    claims: dict[str, dict[str, Any]] = {}
    for r in rows:
        cid = r["claim_id"]
        trace = jsonl(d / "traces" / f"{cid}.jsonl")
        tools = [[c["name"] for c in t.get("tool_calls", [])] for t in trace]
        claims[cid] = {
            **r,
            "turns": int(r["turns"]),
            "input_tokens": int(r["input_tokens"]),
            "output_tokens": int(r["output_tokens"]),
            "est_cost_usd": float(r["est_cost_usd"]),
            "clarifications_asked": int(r["clarifications_asked"]),
            "stop_seq": [t["stop_reason"] for t in trace],
            "tools_per_turn": tools,
            "input_per_turn": [t["input_tokens"] for t in trace],
        }
    escalations = jsonl(d / "escalations.jsonl")
    backstop = [e["claim_id"] for e in escalations if "deterministic backstop" in str(e.get("reason", ""))]
    outcomes = [c["outcome"] for c in claims.values()]
    return {
        "dir": str(d.relative_to(ROOT)),
        "run_id": (read(d / "RUN_ID") or d.name).strip(),
        "model": model,
        "total_cost": total,
        "claims": claims,
        "routed": outcomes.count("routed"),
        "escalated": outcomes.count("escalated"),
        "n": len(claims),
        "backstop": backstop,
        "escalation_reasons": {e["claim_id"]: e.get("reason", "") for e in escalations},
    }


def stop_seq_str(seq: list[str]) -> str:
    return " → ".join(f"`{s}`" for s in seq)


def tool_turns_str(c: dict[str, Any]) -> str:
    parts = []
    for i, (stop, tools) in enumerate(zip(c["stop_seq"], c["tools_per_turn"]), 1):
        parts.append(f"t{i} {stop}" + (f" [{', '.join(tools)}]" if tools else ""))
    return "; ".join(parts)


def s1_metrics(m: dict[str, Any]) -> None:
    run = parse_s1_run(EV / "system1" / "run")
    if not run:
        return
    claims = run["claims"]
    feat_id = "claim_03_water_damage" if "claim_03_water_damage" in claims else next(iter(claims))
    feat = claims[feat_id]
    longest = max(claims.values(), key=lambda c: c["turns"])
    cap = 5
    truncated = [cid for cid, c in claims.items() if c["turns"] > cap]
    clar_claims = [cid for cid, c in claims.items() if c["clarifications_asked"] > 0]
    expected = {}
    for fx in (ROOT / "work/system1/fixtures/claims").glob("claim_*.json"):
        j = json.loads(fx.read_text())
        expected[j["claim_id"]] = j
    mismatches = [cid for cid, c in claims.items() if cid in expected and c["outcome"] != expected[cid]["expected_outcome"]]
    type_mismatch = [
        cid for cid, c in claims.items()
        if cid in expected and c["outcome"] == "routed" and expected[cid].get("expected_type") and c["claim_type"] != expected[cid]["expected_type"]
    ]
    sev_mismatch = [
        cid for cid, c in claims.items()
        if cid in expected and c["outcome"] == "routed" and expected[cid].get("expected_severity") and c["severity"] != expected[cid]["expected_severity"]
    ]
    feat_clar_turn = next((i for i, t in enumerate(feat["tools_per_turn"], 1) if "request_clarification" in t), None)

    s1 = {
        "run_id": run["run_id"],
        "model": run["model"],
        "n": run["n"],
        "routed": run["routed"],
        "escalated": run["escalated"],
        "total_cost": fmt_usd(run["total_cost"]),
        "featured": {
            "claim": feat_id,
            "stop_seq": stop_seq_str(feat["stop_seq"]),
            "turns": feat["turns"],
            "tool_turns": tool_turns_str(feat),
            "outcome": feat["outcome"],
            "outcome_phrase": (
                f"was routed as `{feat['claim_type']}`/`{feat['severity']}`" if feat["outcome"] == "routed" else
                ("was escalated by the deterministic backstop" if feat_id in run["backstop"] else f"ended `{feat['outcome']}`")
            ),
            "claim_type": feat["claim_type"],
            "severity": feat["severity"],
            "input_tokens": feat["input_tokens"],
            "output_tokens": feat["output_tokens"],
            "cost": fmt_usd(feat["est_cost_usd"]),
            "first_input": feat["input_per_turn"][0] if feat["input_per_turn"] else 0,
            "last_input": feat["input_per_turn"][-1] if feat["input_per_turn"] else 0,
            "input_share": f"{feat['input_tokens'] / max(1, feat['input_tokens'] + feat['output_tokens']):.0%}",
            "clarification_sentence": (
                f"The model called `request_clarification` at turn {feat_clar_turn} before `classify_claim`: dynamic decomposition, not a fixed chain."
                if feat_clar_turn else
                "In my run the model did not ask a clarifying question here; it committed from the opening facts."
            ),
        },
        "claim07_sentence": (
            (f"went to `{claims['claim_07_tree_falls_on_car']['claim_type']}`. The prompt's `auto` definition explicitly includes "
             "\"a tree falling on a parked car owned by the policyholder\"."
             if claims["claim_07_tree_falls_on_car"]["outcome"] == "routed" else
             "never reached a classification in run " f"`{run['run_id']}`" ": the model stopped before `classify_claim` and the "
             "backstop escalated it, so the descriptions never got the chance to decide it.")
            if "claim_07_tree_falls_on_car" in claims else ""
        ),
        "longest": {"claim": max(claims, key=lambda k: claims[k]["turns"]), "turns": longest["turns"]},
        "cap": cap,
        "cap_truncated": len(truncated),
        "cap_truncated_list": ", ".join(f"`{c}`" for c in truncated) or "none",
        "clarified": ", ".join(f"`{c}`" for c in clar_claims) or "none",
        "clarified_n": len(clar_claims),
        "backstop_n": len(run["backstop"]),
        "backstop_list": ", ".join(f"`{c}`" for c in run["backstop"]) or "none",
        "routed_match": sum(
            1 for cid, c in claims.items()
            if c["outcome"] == "routed" and cid in expected
            and c["claim_type"] == expected[cid].get("expected_type") and c["severity"] == expected[cid].get("expected_severity")
        ),
        "model_escalated_n": run["escalated"] - len(run["backstop"]),
        "backstop_sentence": (
            "The deterministic backstop never fired: every claim reached a terminal tool on its own."
            if not run["backstop"] else
            f"The deterministic backstop fired for {', '.join(run['backstop'])}: the model ended its turn without a terminal tool and code escalated it."
        ),
        "escalated_list": ", ".join(f"`{c}`" for c, v in claims.items() if v["outcome"] == "escalated") or "none",
        "vs_readme": (
            f"the README sample expects {README_SAMPLE_S1['routed']} routed / {README_SAMPLE_S1['escalated']} escalated at ≈ ${README_SAMPLE_S1['cost']:.2f} on {README_SAMPLE_S1['model']}; "
            f"my run produced {run['routed']} routed / {run['escalated']} escalated at {fmt_usd(run['total_cost'])} on `{run['model']}`"
        ),
        "mismatch_sentence": (
            "Every claim landed on its fixture's expected outcome"
            + ("" if not (type_mismatch or sev_mismatch) else
               f", but the model picked a different type/severity than the fixture for {', '.join(f'`{c}`' for c in sorted(set(type_mismatch + sev_mismatch)))}")
            + "."
            if not mismatches else
            f"{', '.join(f'`{c}`' for c in mismatches)} ended differently than "
            + ("its fixture expects" if len(mismatches) == 1 else "their fixtures expect") + " (see `summary.md`)."
        ),
        "c": {
            cid: {
                "outcome": c["outcome"], "claim_type": c["claim_type"], "severity": c["severity"],
                "turns": c["turns"], "cost": fmt_usd(c["est_cost_usd"]), "clarifications": c["clarifications_asked"],
                "stop_seq": stop_seq_str(c["stop_seq"]),
            }
            for cid, c in claims.items()
        },
        "table": "\n".join(
            f"| {cid} | {c['outcome']} | {c['claim_type']} | {c['severity']} | {c['turns']} | {c['clarifications_asked']} | {c['input_tokens']} | {c['output_tokens']} | {fmt_usd(c['est_cost_usd'])} |"
            for cid, c in claims.items()
        ),
    }
    m["s1"] = s1
    m.setdefault("_spend", []).append(("System 1", run["total_cost"]))
    m.setdefault("_models", set()).add(run["model"])

    # ---- extras
    comp = parse_s1_run(EV / "system1" / "model-compare")
    if comp:
        avg = lambda r: sum(c["turns"] for c in r["claims"].values()) / max(1, r["n"])  # noqa: E731
        diffs = [cid for cid in comp["claims"] if cid in claims and (comp["claims"][cid]["outcome"], comp["claims"][cid]["claim_type"]) != (claims[cid]["outcome"], claims[cid]["claim_type"])]
        m["s1"]["compare"] = {
            "model": comp["model"],
            "run_id": comp["run_id"],
            "routed": comp["routed"],
            "escalated": comp["escalated"],
            "avg_turns": f"{avg(comp):.1f}",
            "base_avg_turns": f"{avg(run):.1f}",
            "total_cost": fmt_usd(comp["total_cost"]),
            "diff_claims": ", ".join(f"`{c}`" for c in diffs) or "none",
            "clarified_n": sum(1 for c in comp["claims"].values() if c["clarifications_asked"] > 0),
            "backstop_n": len(comp["backstop"]),
            "model_escalated_n": comp["escalated"] - len(comp["backstop"]),
        }
        m["_spend"].append(("System 1 model comparison", comp["total_cost"]))
        m["_models"].add(comp["model"])

    bop = EV / "system1" / "break-on-purpose"
    if bop.exists():
        out = {}
        for sub in sorted(p for p in bop.iterdir() if p.is_dir()):
            r = parse_s1_run(sub)
            if not r:
                continue
            c = next(iter(r["claims"].values()))
            lookups = sum(t.count("lookup_policy") for t in c["tools_per_turn"])
            out[sub.name] = {
                "outcome": c["outcome"],
                "turns": c["turns"],
                "clarifications": c["clarifications_asked"],
                "lookup_calls": lookups,
                "tool_turns": tool_turns_str(c),
                "reason": r["escalation_reasons"].get(sub.name, ""),
                "cost": fmt_usd(r["total_cost"]),
                "by": "the deterministic backstop" if sub.name in r["backstop"] else "the model itself",
            }
            if sub.name == "xtra_02_unknown_policy":
                if c["outcome"] == "escalated" and sub.name in r["backstop"]:
                    verdict = ("It did not retry blindly, but it did not call `escalate_to_human` either: it ended its turn "
                               "and the backstop in `run.py` escalated the claim.")
                elif c["outcome"] == "escalated":
                    verdict = "It escalated by itself instead of routing a claim against a policy that does not exist."
                else:
                    verdict = ("It still routed the claim although the policy does not exist. The structured error stopped blind "
                               "retries, but nothing in code blocks routing without a valid policy, a gap I would close with a guard "
                               "in `_t_route_to_adjuster`.")
                out[sub.name]["verdict"] = verdict
            m["_spend"].append((f"System 1 {sub.name}", r["total_cost"]))
        if out:
            m["s1"]["bop"] = out

    # ---- across all System 1 runs (main + comparison + hard claims)
    all_runs = [x for x in (run, comp) if x]
    if bop.exists():
        all_runs += [x for x in (parse_s1_run(p) for p in sorted(bop.iterdir()) if p.is_dir()) if x]
    claim_runs = [(cid, x["model"], c) for x in all_runs for cid, c in x["claims"].items()]
    esc_total = sum(1 for _, _, c in claim_runs if c["outcome"] == "escalated")
    bs_total = sum(len(x["backstop"]) for x in all_runs)
    worst = max(claim_runs, key=lambda t: t[2]["turns"])
    m["s1"]["all"] = {
        "claim_runs": len(claim_runs),
        "escalations": esc_total,
        "backstop": bs_total,
        "model_escalations": esc_total - bs_total,
        "min_turns": min(c["turns"] for _, _, c in claim_runs),
        "max_turns": worst[2]["turns"],
        "max_claim": worst[0],
        "max_model": worst[1],
        "cap_truncated": sum(1 for _, _, c in claim_runs if c["turns"] > cap),
        "max_tokens_stops": sum(1 for _, _, c in claim_runs if "max_tokens" in c["stop_seq"]),
    }

    diag = read(EV / "system1" / "diagnostics" / "final_text.md")
    if diag:
        blocks = re.split(r"^## `([^`]+)`", diag, flags=re.M)
        dd = {}
        for name, body in zip(blocks[1::2], blocks[2::2]):
            outcome = re.search(r"outcome: \*\*(\w+)\*\*", body)
            quote = " ".join(ln[2:] for ln in body.splitlines() if ln.startswith("> ") and "?" in ln)
            dd[name] = {
                "outcome": outcome.group(1) if outcome else "?",
                "backstop": "deterministic backstop" in body,
                "question": quote.strip("* ")[:220],
            }
        m["s1"]["diag"] = dd
        if "claim_07_tree_falls_on_car" in dd and "claim_07_tree_falls_on_car" in claims:
            a, b = claims["claim_07_tree_falls_on_car"]["outcome"], dd["claim_07_tree_falls_on_car"]["outcome"]
            m["s1"]["variance_sentence"] = (
                f"The same fixture is not even stable on the same model: `claim_07_tree_falls_on_car` ended `{a}` in run "
                f"`{run['run_id']}` and `{b}` when re-run for `system1/diagnostics/final_text.md`."
                if a != b else
                f"Re-running `claim_07_tree_falls_on_car` for `system1/diagnostics/final_text.md` reproduced `{a}`."
            )


# ------------------------------------------------------------------------ System 2
def s2_metrics(m: dict[str, Any]) -> None:
    d = EV / "system2" / "run"
    budget_raw = read(d / "budget.json")
    if not budget_raw:
        return
    b = json.loads(budget_raw)
    sec = b["per_section_tokens"]
    ev = jsonl(d / "eval.jsonl")
    ctl = jsonl(d / "eval_control.jsonl")
    cf_call = json.loads(read(d / "case_facts_call.json") or "{}")
    model = cf_call.get("model", "?")
    full_by_q = {r["question_id"]: r for r in ev}
    regressed = [r["question_id"] for r in ctl if not r["passed"]]
    held = [r["question_id"] for r in ctl if r["passed"]]
    failed_full = [r["question_id"] for r in ev if not r["passed"]]

    def ans(r: dict[str, Any]) -> str:
        return r["model_answer"].replace("\n", " ").replace("|", "/")[:140]

    control_rows = "\n   ".join(
        f"| {r['question_id']} | {'PASS' if full_by_q.get(r['question_id'], {}).get('passed') else 'FAIL'} | {'PASS' if r['passed'] else 'FAIL'} | {ans(r)} |"
        for r in ctl
    )
    if regressed and held:
        control_sentence = (
            f"{', '.join(regressed)} regressed without the block while {', '.join(held)} still passed: "
            f"the summaries happened to keep {'/'.join(held)}'s answer, so for {'/'.join(held)} the block is a cheaper second path, "
            f"for {'/'.join(regressed)} it is the only one."
        )
    elif regressed:
        control_sentence = f"Both control questions ({', '.join(regressed)}) regressed without the block: neither the summaries nor the active verbatim carry those exact tokens."
    else:
        control_sentence = "Neither control question regressed in my run, so this run does NOT meet the ≥1-regression criterion; re-run before submitting."

    tokens_s2 = 0
    out_s2 = 0
    for r in [*ev, *ctl]:
        tokens_s2 += r.get("input_tokens", 0)
        out_s2 += r.get("output_tokens", 0)
    for v in b.get("compression_api", {}).values():
        tokens_s2 += v["input_tokens"]
        out_s2 += v["output_tokens"]
    tokens_s2 += cf_call.get("input_tokens", 0)
    out_s2 += cf_call.get("output_tokens", 0)
    spend = estimate_cost_usd(model, tokens_s2, out_s2)

    comp = b.get("compression_api", {})
    s2 = {
        "run_id": (read(d / "RUN_ID") or "?").strip(),
        "model": model,
        "methodology": b["token_counter_methodology"],
        "baseline": b["baseline_tokens"],
        "assembled": b["assembled_tokens"],
        "pct": b["reduction_pct"],
        "case_facts": sec.get("case_facts"),
        "refund": sec.get("resolved_refund"),
        "subscription": sec.get("resolved_subscription"),
        "active": sec.get("active"),
        "active_share": f"{sec.get('active', 0) / max(1, b['assembled_tokens']):.0%}",
        "refund_in": comp.get("refund", {}).get("input_tokens", "?"),
        "subscription_in": comp.get("subscription", {}).get("input_tokens", "?"),
        "saved": b["baseline_tokens"] - b["assembled_tokens"],
        "eval_passed": sum(r["passed"] for r in ev),
        "eval_n": len(ev),
        "eval_failed": ", ".join(failed_full) or "none",
        "control_regressed": ", ".join(regressed) or "none",
        "control_held": ", ".join(held) or "none",
        "control_sentence": control_sentence,
        "control_rows": control_rows,
        "eval_rows": "\n".join(f"| {r['question_id']} | {'PASS' if r['passed'] else 'FAIL'} | `{r['expected_fragment']}` | {ans(r)} |" for r in ev),
        "q6_full_answer": ans(full_by_q["Q6"]) if "Q6" in full_by_q else "?",
        "q5_answer": ans(full_by_q["Q5"]) if "Q5" in full_by_q else "?",
        "q5_caveat": (
            "One caveat about the scoring: Q5 counts as passed because the answer contains `prorated`, but it opens with "
            "\"yes\", although the subscription summary says the refunds were only \"initiated and queued\" (5–7 business "
            "days). Substring grading cannot tell a right answer from a wrong one that uses the right word."
            if "Q5" in full_by_q and full_by_q["Q5"]["passed"] and re.search(r"\byes\b", full_by_q["Q5"]["model_answer"], re.I)
            and not re.search(r"not yet|hasn't|has not", full_by_q["Q5"]["model_answer"], re.I) else ""
        ),
        "cf_input_tokens": cf_call.get("input_tokens", "?"),
        "spend": fmt_usd(spend),
        "vs_readme": (
            f"README sample run: {README_SAMPLE_S2['baseline']} → {README_SAMPLE_S2['assembled']} tokens ({README_SAMPLE_S2['pct']}%, heuristic counter)"
        ),
    }
    m["s2"] = s2
    m.setdefault("_spend", []).append(("System 2", spend))
    m.setdefault("_models", set()).add(model)

    pos_tokens = [r for f in sorted((EV / "system2" / "experiments").glob("eval_*.jsonl")) for r in jsonl(f)]
    if pos_tokens:
        m["_spend"].append(("System 2 position experiment", estimate_cost_usd(
            model, sum(r.get("input_tokens", 0) for r in pos_tokens), sum(r.get("output_tokens", 0) for r in pos_tokens))))
    pos = read(EV / "system2" / "experiments" / "position_experiment.md")
    if pos:
        rows = {ln.split("|")[1].strip(): ln.split("|")[-2].strip() for ln in pos.splitlines() if re.match(r"^\| (full|middle|stripped) ", ln)}
        m["s2"]["position"] = {k: v for k, v in rows.items()}


# ------------------------------------------------------------------------ System 3
def s3_metrics(m: dict[str, Any]) -> None:
    v = read(EV / "system3" / "validator.log")
    if not v:
        return
    struct = read(EV / "system3" / "claude_structure.md") or ""
    bop = read(EV / "system3" / "break_on_purpose.md") or ""
    m["s3"] = {
        "validator": "OK" if re.search(r"^OK$", v, re.M) else "FAIL",
        "exit": re.search(r"# exit code: (\d+)", v).group(1),  # type: ignore[union-attr]
        "imports": len(re.findall(r"^- @", struct, re.M)),
        "rules": len(re.findall(r"^### `\.claude/rules/", struct, re.M)),
        "breaks_caught": len(re.findall(r"^# exit 1$", bop, re.M)),
    }


# ------------------------------------------------------------------------ System 4
def s4_metrics(m: dict[str, Any]) -> None:
    run = read(EV / "system4" / "shift_run.log")
    if not run:
        return
    size = read(EV / "system4" / "hot_state_size.txt") or ""
    sql = read(EV / "system4" / "sql_slice.md") or ""
    fork = read(EV / "system4" / "fork_demo.md") or ""
    pitfall = read(EV / "system4" / "pitfall_no_since.log") or ""
    hot_bytes = int(re.search(r"hot_state.json: (\d+) bytes", size).group(1))  # type: ignore[union-attr]
    total = int(re.search(r"Warm-tier total .*?\*\*(\d+)\*\*", sql).group(1))  # type: ignore[union-attr]
    sl = int(re.search(r"shift C: (\d+) new defects", run).group(1))  # type: ignore[union-attr]
    plan = re.search(r"(SEARCH defects USING INDEX \S+ \([^)]*\))", sql)
    fork_hot = re.findall(r"\| `(H\d[^`]*)` \| .*? \| `([0-9a-f]+)` \| (\d+) \|", fork)
    base_sha = re.findall(r"\| (before forking|after both forks wrote|after merge_findings) \| `([0-9a-f]+)` \| (\d+) \|", fork)
    checks_ok = fork.count("- [x]")
    checks_all = checks_ok + fork.count("- [ ]")
    m["s4"] = {
        "slice": sl,
        "total": total,
        "slice_pct": f"{sl / total:.1%}",
        "plan": plan.group(1) if plan else "?",
        "hot_bytes": hot_bytes,
        "hot_pct": f"{hot_bytes / 5120:.0%}",
        "hot_tokens": round(hot_bytes / 3.8),
        "summary": re.search(r"new defects\n(.+)", run).group(1).strip(),  # type: ignore[union-attr]
        "fork_bytes": fork_hot[0][2] if fork_hot else "?",
        "base_sha": base_sha[0][1] if base_sha else "?",
        "pad_before": base_sha[0][2] if base_sha else "?",
        "pad_after_fork": base_sha[1][2] if len(base_sha) > 1 else "?",
        "pad_after_merge": base_sha[2][2] if len(base_sha) > 2 else "?",
        "fork_checks": f"{checks_ok}/{checks_all}",
        "pitfall_count": (re.search(r"shift C: (\d+) new defects", pitfall).group(1) if pitfall else "?"),  # type: ignore[union-attr]
    }
    live = read(EV / "system4" / "live" / "shift_run.log")
    if live:
        lsize = read(EV / "system4" / "live" / "hot_state_size.txt") or ""
        lb = re.search(r"(\d+) bytes", lsize)
        lsum = re.search(r"new defects\n(.+)", live)
        lmodel = re.search(r"model: ([^)]+)\)", live)
        m["s4"]["live"] = {
            "bytes": lb.group(1) if lb else "?",
            "summary": lsum.group(1).strip()[:220] if lsum else "?",
            "model": lmodel.group(1) if lmodel else "?",
        }
        m.setdefault("_models", set()).add(m["s4"]["live"]["model"])
        hs = read(EV / "system4" / "live" / "hot_state.json")
        if hs:
            j = json.loads(hs)
            m["s4"]["live"]["alerts"] = len(j.get("active_alerts", []))
            m["s4"]["live"]["thresholds"] = len(j.get("threshold_statuses", {}))
        dg = read(EV / "system4" / "live" / "diagnose.md")
        if dg:
            rows = re.findall(r"^\| (\d+)[^|]*\| `(\w+)` \| (\d+) \| (yes|no) \|", dg, re.M)
            if rows:
                m["s4"]["live"]["diag_stop"] = rows[0][1]
                m["s4"]["live"]["diag_json"] = rows[0][3]
                m["s4"]["live"]["diag_retry_tokens"] = rows[-1][0]
                m["s4"]["live"]["diag_retry_stop"] = rows[-1][1]
                m["s4"]["live"]["diag_retry_json"] = rows[-1][3]


# ------------------------------------------------------------------------- render
def flatten(d: dict[str, Any], prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = str(v)
    return out


HINTS = {
    "s1": "make system1 (needs API key)",
    "s2": "make system2 (needs API key)",
    "s3": "make system3",
    "s4": "make system4",
    "tests": "make test",
}


def hint_for(key: str) -> str:
    if key.startswith("s1.compare") or key.startswith("s1.bop") or key.startswith("s2.position") or key.startswith("s4.live"):
        return "make experiments (needs API key)"
    return HINTS.get(key.split(".")[0], "make run")


def render(template: str, values: dict[str, str]) -> tuple[str, list[str]]:
    missing: list[str] = []

    def sub(mo: re.Match[str]) -> str:
        key = mo.group(1).strip()
        if key in values:
            return values[key]
        missing.append(key)
        return f"⟦pending: {hint_for(key)}⟧"

    # Optional blocks: {{#if key}} ... {{/if}} render only when key exists.
    def block(mo: re.Match[str]) -> str:
        return mo.group(2) if mo.group(1).strip() in values else ""

    template = re.sub(r"\{\{#if ([^}]+)\}\}(.*?)\{\{/if\}\}", block, template, flags=re.S)
    return re.sub(r"\{\{([^}#/][^}]*)\}\}", sub, template), missing


def main() -> int:
    m: dict[str, Any] = {}
    tests = {sys_: pytest_counts(EV / sys_ / "pytest.log") for sys_ in ("system1", "system2", "system3", "system4")}
    m["tests"] = {k: {"passed": v.get("passed", "?"), "skipped": v.get("skipped", 0), "line": v.get("line", "?")} for k, v in tests.items() if v}
    s1_metrics(m)
    s2_metrics(m)
    s3_metrics(m)
    s4_metrics(m)

    pythons = sorted({v.get("python", "?") for v in tests.values() if v})
    spend = m.pop("_spend", [])
    models = sorted(m.pop("_models", set()))
    m["env"] = {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": ", ".join(pythons),
        "models": ", ".join(f"`{x}`" for x in models) if models else "none yet (only offline systems have run)",
        "spend": (
            f"≈ {fmt_usd(sum(c for _, c in spend))} estimated from token counts ("
            + ", ".join(f"{n} {fmt_usd(c)}" for n, c in spend) + "). Not metered by the runners: the live System 4 shift and the two diagnostic scripts (a few cents). System 3 and the offline System 4 run cost $0"
            if spend else "$0 so far (System 3 and the offline System 4 run need no API)"
        ),
        "author": os.environ.get("BRIEF_AUTHOR") or env_file_value("BRIEF_AUTHOR") or "⟦your name⟧",
        "date": __import__("datetime").date.today().isoformat(),
    }

    EV.mkdir(exist_ok=True)
    (EV / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")

    values = flatten(m)
    brief, missing = render(TEMPLATE.read_text(encoding="utf-8"), values)
    OUT_BRIEF.write_text(brief, encoding="utf-8")

    lines = ["# Metrics cited in the reflection brief", "",
             "Generated by `scripts/make_brief.py` from the files in `evidence/`. Do not edit by hand.", "",
             "| key | value |", "|---|---|"]
    for k, v in values.items():
        if "\n" in v or k.endswith(("table", "rows")):
            continue
        lines.append(f"| `{k}` | {v.replace('|', '/')} |")
    if missing:
        lines += ["", "## Still pending", "", *sorted({f"- `{k}` ({hint_for(k)})" for k in missing})]
    (EV / "METRICS.md").write_text("\n".join(lines) + "\n")

    pending = sorted({hint_for(k) for k in missing})
    print(f"wrote reflection-brief.md, evidence/metrics.json, evidence/METRICS.md")
    print(f"placeholders filled: {len(values)} keys; pending: {len(missing)}" + (f" -> run: {', '.join(pending)}" if pending else ""))
    if "--check" in sys.argv and missing:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
