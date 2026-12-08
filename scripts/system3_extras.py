"""Extra evidence for System 3 (Claude Code config), run inside work/system3's venv.

  structure   Writes a Markdown report of the .claude/ tree: CLAUDE.md @-imports,
              each rule's glob frontmatter, the /review command and the
              /deploy-check skill frontmatter (context: fork, allowed-tools).
  rule-match  Simulates which path-scoped rules Claude Code would load for a set
              of real files in the repo (uses the project's own matcher).
  break       Copies the config to a temp dir, breaks it three ways and shows the
              validator catching each one (deterministic enforcement in action).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ecommerce_team_config.frontmatter import parse_frontmatter
from ecommerce_team_config.imports import unresolved_imports
from ecommerce_team_config.rules import load_rules, matching_rules
from ecommerce_team_config.tool_allowlist import write_capable_tools


def _frontmatter_block(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return "(no frontmatter)"
    end = text.index("\n---", 4)
    return text[: end + 4]


def cmd_structure(root: Path, out: Path) -> int:
    claude_md = root / "CLAUDE.md"
    imports = [ln.strip() for ln in claude_md.read_text().splitlines() if ln.strip().startswith("- @")]
    tree = sorted(str(p.relative_to(root)) for p in (root / ".claude").rglob("*") if p.is_file())
    rules = load_rules(root / ".claude" / "rules")
    review = root / ".claude" / "commands" / "review.md"
    skill = root / ".claude" / "skills" / "deploy-check" / "SKILL.md"
    skill_fm, _ = parse_frontmatter(skill)
    review_fm, _ = parse_frontmatter(review)

    lines = [
        "# System 3: `.claude/` structure and frontmatter",
        "",
        "## Files",
        "",
        "```",
        "CLAUDE.md",
        *tree,
        "```",
        "",
        "## CLAUDE.md: modular standards via @-imports",
        "",
        "```markdown",
        *imports,
        "```",
        "",
        f"Dangling import targets: {unresolved_imports(claude_md, repo_root=root) or 'none'}",
        "",
        "## Path-scoped rules (glob frontmatter)",
        "",
    ]
    for r in rules:
        path = root / ".claude" / "rules" / f"{r.name}.md"
        lines += [f"### `.claude/rules/{r.name}.md`", "", "```yaml", _frontmatter_block(path), "```", ""]
    lines += [
        "## Project-scoped slash command: `/review`",
        "",
        "```yaml",
        _frontmatter_block(review),
        "```",
        "",
        f"Write-capable entries in allowed-tools: {write_capable_tools(review_fm.get('allowed-tools', [])) or 'none'}",
        "",
        "## Forked skill: `/deploy-check`",
        "",
        "```yaml",
        _frontmatter_block(skill),
        "```",
        "",
        f"- `context`: **{skill_fm.get('context')}**",
        f"- allowed-tools ({len(skill_fm.get('allowed-tools', []))} entries), write-capable: "
        f"**{write_capable_tools(skill_fm.get('allowed-tools', [])) or 'none'}**",
        "",
    ]
    out.write_text("\n".join(lines))
    print(f"wrote {out}")
    return 0


SAMPLE_FILES = [
    "src/components/Cart/Cart.tsx",
    "src/components/Cart/Cart.test.tsx",
    "src/api/orders/refund.ts",
    "src/api/orders/handler.test.ts",
    "src/db/orders.ts",
    "src/services/payment.ts",
    "src/services/payment.test.ts",
]


def cmd_rule_match(root: Path, out: Path) -> int:
    rules_dir = root / ".claude" / "rules"
    lines = [
        "# System 3: which path-scoped rules load for which file",
        "",
        "Computed with the project's own matcher (`ecommerce_team_config.rules.matching_rules`, gitignore-style globs).",
        "",
        "| file | rules loaded |",
        "|---|---|",
    ]
    for f in SAMPLE_FILES:
        names = [r.name for r in matching_rules(rules_dir, f)]
        lines.append(f"| `{f}` | {', '.join(f'`{n}`' for n in names) or '(none, only CLAUDE.md + standards)'} |")
    lines += [
        "",
        "Note the test rows: `tests.md` fires in `src/components/`, `src/api/` **and** `src/services/`.",
        "A directory-level `CLAUDE.md` could only cover one directory each; the glob `**/*.test.ts(x)` follows the convention wherever it appears.",
        "",
    ]
    out.write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


def _validate(root: Path) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "ecommerce_team_config", str(root)],
        capture_output=True, text=True,
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def cmd_break(root: Path, out: Path) -> int:
    def mutate_skill_fork(d: Path) -> None:
        p = d / ".claude/skills/deploy-check/SKILL.md"
        p.write_text(p.read_text().replace("context: fork\n", ""))

    def mutate_skill_write(d: Path) -> None:
        p = d / ".claude/skills/deploy-check/SKILL.md"
        p.write_text(p.read_text().replace("  - Read\n", "  - Read\n  - Write\n  - Bash\n", 1))

    def mutate_dangling_import(d: Path) -> None:
        p = d / "CLAUDE.md"
        p.write_text(p.read_text().replace("- @.claude/standards/testing.md", "- @.claude/standards/security.md"))

    cases = [
        ("remove `context: fork` from the skill", mutate_skill_fork),
        ("add `Write` and bare `Bash` to the skill's allowed-tools", mutate_skill_write),
        ("point a CLAUDE.md @-import at a file that does not exist", mutate_dangling_import),
    ]
    lines = ["# System 3: breaking the config on purpose", "",
             "Each case runs on a throwaway copy; the real config is untouched.", ""]
    rc0, msg0 = _validate(root)
    lines += ["## Baseline", "", "```", f"$ python -m ecommerce_team_config .", msg0, f"# exit {rc0}", "```", ""]
    all_caught = rc0 == 0
    for title, mutate in cases:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "repo"
            shutil.copytree(root, d, ignore=shutil.ignore_patterns(".venv", "__pycache__", "*.egg-info"))
            mutate(d)
            rc, msg = _validate(d)
        all_caught &= rc != 0
        lines += [f"## Case: {title}", "", "```", msg, f"# exit {rc}", "```", ""]
    out.write_text("\n".join(lines))
    print("\n".join(lines))
    return 0 if all_caught else 1


def main() -> int:
    p = argparse.ArgumentParser(prog="system3_extras")
    p.add_argument("cmd", choices=["structure", "rule-match", "break"])
    p.add_argument("--root", default=".")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    root, out = Path(a.root).resolve(), Path(a.out)
    return {"structure": cmd_structure, "rule-match": cmd_rule_match, "break": cmd_break}[a.cmd](root, out)


if __name__ == "__main__":
    raise SystemExit(main())
