"""Diagnostics for System 1, run inside work/system1's venv (needs ANTHROPIC_API_KEY).

  final-text  Re-runs single fixtures through the unmodified `run._run_one` and records
              what the model said in its last (end_turn) message. The run's traces store
              stop_reason and tool calls per turn, but not the assistant's text, so they
              cannot show WHY a claim ended without a terminal tool.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from claims_intake import run as r
from claims_intake.client import default_model, make_client


def cmd_final_text(fixtures: list[str], model: str, out: Path) -> int:
    client = make_client()
    policies = json.loads(r.POLICIES_PATH.read_text())
    lines = [
        "# System 1 diagnostic: what the model said when it ended without a terminal tool",
        "",
        f"Model: `{model}`. Each fixture re-run once through `claims_intake.run._run_one` (unmodified).",
        "",
    ]
    for name in fixtures:
        fx = json.loads((r.FIXTURE_DIR / f"{name}.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            res = r._run_one(client=client, model=model, fixture=fx, policies=policies,
                             run_dir=Path(tmp), max_input_tokens=500_000, max_wall_clock_s=180)
        st = res.state
        text = " ".join(b.text for b in (st.final_content if st else []) if getattr(b, "type", "") == "text")
        backstop = res.session.escalation is not None and "deterministic backstop" in str(res.session.escalation.get("reason", ""))
        lines += [
            f"## `{name}`",
            "",
            f"- turns: {st.turn_count if st else '-'}, outcome: **{res.session.outcome}**"
            f"{' (deterministic backstop)' if backstop else ''}",
            f"- terminal tool called by the model: **{'no' if backstop or not res.session.terminal_called else 'yes'}**",
            f"- clarifications via tool: {len(res.session.clarifications_asked)}",
            f"- ends with a question to the claimant in plain text: **{'yes' if '?' in text else 'no'}**",
            "",
            "Final assistant text:",
            "",
            *[f"> {ln}" if ln.strip() else ">" for ln in text.strip().splitlines()],
            "",
        ]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="system1_extras")
    p.add_argument("cmd", choices=["final-text"])
    p.add_argument("--fixture", action="append", required=True)
    p.add_argument("--model", default=default_model())
    p.add_argument("--out", required=True)
    a = p.parse_args()
    return cmd_final_text(a.fixture, a.model, Path(a.out))


if __name__ == "__main__":
    raise SystemExit(main())
