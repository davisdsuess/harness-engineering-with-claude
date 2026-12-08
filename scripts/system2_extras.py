"""Extra experiments for System 2 (context strategy), run inside work/system2's venv.

  position   "Lost in the middle" check. Takes the assembled context.md of a finished
             run and evaluates all six questions against three layouts:
               full      the reference layout (case facts at the top boundary)
               middle    case facts moved between the two resolved summaries
               stripped  case facts removed entirely (all 6 questions, not just Q1/Q6)
             Needs ANTHROPIC_API_KEY; 18 short eval calls on the default model.

Only the reference implementation's own evaluate/tokens functions are used.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from retail_context import evaluate, tokens

SECTION_RE = re.compile(r"^# ", re.MULTILINE)


def split_sections(md: str) -> list[str]:
    starts = [m.start() for m in SECTION_RE.finditer(md)]
    return [md[s:e].strip() + "\n" for s, e in zip(starts, [*starts[1:], len(md)])]


def layout_middle(md: str) -> str:
    secs = split_sections(md)
    facts = [s for s in secs if s.startswith("# Case Facts")]
    rest = [s for s in secs if not s.startswith("# Case Facts")]
    # rest = [refund, subscription, active]; put facts between the two resolved blocks.
    return "\n".join([rest[0], *facts, *rest[1:]])


def cmd_position(run_dir: Path, questions_path: Path, out_dir: Path) -> int:
    md = (run_dir / "context.md").read_text()
    questions = json.loads(questions_path.read_text())["questions"]
    layouts = {
        "full": md,
        "middle": layout_middle(md),
        "stripped": evaluate.strip_case_facts(md),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    table: dict[str, dict[str, bool]] = {}
    sizes: dict[str, int] = {}
    for name, ctx in layouts.items():
        (out_dir / f"context_{name}.md").write_text(ctx)
        sizes[name] = tokens.count(ctx)
        results = evaluate.run_questions(questions, ctx)
        evaluate.write_jsonl(results, out_dir / f"eval_{name}.jsonl")
        table[name] = {r.question_id: r.passed for r in results}
        print(f"{name:9s} {sum(table[name].values())}/{len(results)}")

    qids = [q["id"] for q in questions]
    lines = [
        "# System 2 experiment: where the case-facts block sits",
        "",
        f"Source context: `{run_dir.name}/context.md`. Token counter: {tokens.methodology()}.",
        "",
        "| layout | tokens | " + " | ".join(qids) + " | passed |",
        "|---|---:|" + "|".join([":-:"] * len(qids)) + "|---:|",
    ]
    for name in layouts:
        marks = " | ".join("✅" if table[name][q] else "❌" for q in qids)
        lines.append(f"| {name} | {sizes[name]} | {marks} | {sum(table[name].values())}/{len(qids)} |")
    lines += [
        "",
        "- **full**: the reference layout (case facts at the top boundary).",
        "- **middle**: case facts moved between the two resolved summaries (the low-attention zone).",
        "- **stripped**: case facts removed; all six questions asked, not only the Q1/Q6 control pair.",
        "",
    ]
    (out_dir / "position_experiment.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="system2_extras")
    p.add_argument("cmd", choices=["position"])
    p.add_argument("--run-dir", required=True)
    p.add_argument("--questions", default="data/eval_questions.json")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    return cmd_position(Path(a.run_dir), Path(a.questions), Path(a.out))


if __name__ == "__main__":
    raise SystemExit(main())
