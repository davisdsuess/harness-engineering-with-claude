# Harness Engineering with Claude

[![capstone (offline)](https://github.com/davisdsuess/harness-engineering-with-claude/actions/workflows/ci.yml/badge.svg)](https://github.com/davisdsuess/harness-engineering-with-claude/actions/workflows/ci.yml)

This repo holds my capstone for **Udacity's _Harness Engineering with Claude and Claude Code_** (course `cd15315`, part of the *AI Engineering with Claude* Nanodegree).

The course gives you four finished reference systems. Each one shows a different layer of the engineering that sits *around* a Claude model. The capstone asks you to **build, run and verify all four, capture what they produce, and defend their design** in a reflection brief, with every answer citing your own run artifacts.

This repo turns that into one reproducible pipeline:

```bash
git clone --recurse-submodules https://github.com/davisdsuess/harness-engineering-with-claude.git
cd harness-engineering-with-claude
make offline            # everything that needs no API key
cp .env.example .env    # add ANTHROPIC_API_KEY
make run brief          # systems 1+2 against the API, render the brief
```

It also does more than the assignment asks: GitHub Actions CI, a brief that fills itself in from the evidence, deliberate break-it experiments, a fork-path demo, a crash-recovery table, a model comparison and a "lost in the middle" position test. See [Beyond the assignment](#beyond-the-assignment).

## For the reviewer

This repository is my submission.

- **Reflection brief:** [`reflection-brief.md`](reflection-brief.md)
- **Evidence, one folder per system:** [`evidence/system1/`](evidence/system1/) · [`system2/`](evidence/system2/) · [`system3/`](evidence/system3/) · [`system4/`](evidence/system4/). Each has its `pytest.log` (30 / 30 / 35 / 33 passed) and the key run artifacts the brief cites.
- **Every cited number:** [`evidence/METRICS.md`](evidence/METRICS.md)
- **Where each rubric criterion is evidenced:** [table below](#where-each-rubric-criterion-is-evidenced)

---

## Contents

- [Status](#status)
- [Results at a glance](#results-at-a-glance)
- [The four systems](#the-four-systems)
- [How this repo is built](#how-this-repo-is-built)
- [Running it](#running-it)
- [Where each rubric criterion is evidenced](#where-each-rubric-criterion-is-evidenced)
- [Beyond the assignment](#beyond-the-assignment)
- [Findings: what did not behave as documented](#findings-what-did-not-behave-as-documented)
- [Cost](#cost)
- [Troubleshooting](#troubleshooting)
- [License and attribution](#license-and-attribution)

---

## Status

| Step | What | Needs API key | State |
|---|---|:-:|:-:|
| Task 1 | 4 environments + 4 test suites (30 / 30 / 35 / 33) | no | ✅ `evidence/system*/pytest.log` |
| Task 2 | System 1: claims intake agent, 8 fixtures | yes | ✅ `evidence/system1/run/` |
| Task 3 | System 2: context strategy + eval + control | yes | ✅ `evidence/system2/run/` |
| Task 4 | System 3: Claude Code config validator | no | ✅ `evidence/system3/` |
| Task 5 | System 4: orchestrated shift (recorded response) | no | ✅ `evidence/system4/` |
| Task 6 | Evidence, one folder per system | no | ✅ |
| Task 7 | Reflection brief | – | ✅ [`reflection-brief.md`](reflection-brief.md), every number filled from the evidence |
| Extras | model comparison, hard claims, position test, live shift, two diagnostics | yes | ✅ |

> System 2 reports **28 passed, 2 skipped** until it has run once: its last two tests audit the run's own `budget.json`. `make system2` re-runs the suite afterwards and saves the 30-passed log.

## Results at a glance

Numbers from the evidence in this repo (runs of 2026-12-08, Python 3.13, macOS arm64, Udacity/Vocareum endpoint; CI repeats the offline part on Linux with Python 3.10 and 3.12). `evidence/METRICS.md` lists every number the brief cites.

| | Result | Evidence |
|---|---|---|
| Tests | System 1 **30** · System 2 **30** (28 + 2 skipped before its run) · System 3 **35** · System 4 **33**, all passed | `evidence/system*/pytest.log` |
| System 1 | 8/8 claims end routed or escalated: **4 routed** (all with the fixture's expected type and severity), **4 escalated**, $0.128 on Haiku 4.5 | `evidence/system1/run/summary.md` |
| System 1 | **0 of 10** escalations across 18 claim runs were the model's decision. The backstop in `run.py` raised all 10. The model asked the claimant in prose instead of calling `request_clarification` | `escalations.jsonl`, `evidence/system1/diagnostics/final_text.md` |
| System 1 | Sonnet 4.6 behaves the same (4/4 backstop escalations) at 3.5× the cost | `evidence/system1/model-compare/` |
| System 2 | **38,708 → 16,936 tokens (−56.25 %)**, model-authoritative counter. Eval **6/6**. Control without case facts: **Q6 regresses** | `evidence/system2/run/budget.json`, `eval*.jsonl` |
| System 2 | case facts top / middle / stripped: 6/6 · 6/6 · 5/6, so no position effect at ~17k tokens | `evidence/system2/experiments/position_experiment.md` |
| System 3 | validator **`OK`**, exit 0. 3 of 3 deliberate config breakages caught (exit 1) | `evidence/system3/validator.log`, `break_on_purpose.md` |
| System 4 | **17 of 40** defects reach the prompt, via `SEARCH defects USING INDEX idx_defects_ts` | `evidence/system4/sql_slice.md` |
| System 4 | `hot_state.json` = **965 bytes** of a 5,120-byte budget (19 %) | `evidence/system4/hot_state_size.txt` |
| System 4 | fork path: **6 of 6** isolation checks pass. Recovery: 30 min → `resume`, 31 min → `fresh` | `evidence/system4/fork_demo.md`, `recovery_demo.md` |
| System 4 live | Sonnet 4.6's report hits `max_tokens` before the JSON block (even at 4096). The pipeline silently writes a degraded state | `evidence/system4/live/diagnose.md` |

---

## The four systems

All four come from the course repo, unchanged. Each one is the `solution/` of its project's final exercise. This section explains what each does and which design choice it teaches.

```mermaid
flowchart LR
  subgraph L1["Model layer"]
    M["Claude decides:<br/>which tool, which class,<br/>what to summarize"]
  end
  subgraph L2["Harness layer"]
    S1["System 1<br/>stop_reason loop<br/>+ tools + budget"]
    S2["System 2<br/>context assembly<br/>(what the model sees)"]
    S3["System 3<br/>Claude Code config<br/>(rules, command, skill)"]
  end
  subgraph L3["Orchestration layer"]
    S4["System 4<br/>fresh session per shift<br/>tiered state, recovery, forks"]
  end
  S1 --> M
  S2 --> M
  S3 --> M
  S4 --> S1
  S4 -. "many invocations,<br/>across sessions" .-> M
```

### System 1: Insurance Claims Intake Agent (agentic loop)

*Source: `upstream/Build a Claims Intake Agent with a stop_reason-Driven Loop/exercises/03-dynamic-decomposition/solution/`*

An agent processes 8 incoming insurance claims. For each one it looks up the policy, records facts, optionally asks the claimant **one** clarifying question, classifies the claim (property damage / theft / liability / auto), assesses severity, and then **routes** it to an adjuster queue or **escalates** it to a human.

```mermaid
flowchart TD
  A[claimant message] --> B["client.messages.create()"]
  B --> C{"response.stop_reason"}
  C -- "tool_use" --> D["execute every tool_use block<br/>(tools.py, errors as structured JSON)"]
  D --> E[append tool_result blocks] --> B
  C -- "end_turn" --> F[return FinalState]
  C -- "anything else" --> G[raise UnexpectedStopReason]
  F --> H{"terminal tool called?"}
  H -- no --> I["run.py backstop:<br/>escalate in code"]
  H -- yes --> J["queues/&lt;type&gt;.jsonl or escalations.jsonl"]
```

What it teaches:
- **Control flow comes from `stop_reason`, nothing else.** `loop.py::run()` is a bare `while True:`. There is no turn cap and no `if "done" in text`. The only safety net is a token and wall-clock `Budget` that raises instead of truncating. `tests/test_antipatterns.py` enforces all of this by parsing the loop's AST.
- **Dynamic decomposition.** The flooded-basement claim is ambiguous (own plumbing or a neighbor's?). The model notices, asks, and only then commits. No fixed pipeline would contain that step.
- **Tools with guards and structured errors.** Terminal tools refuse a second call and refuse routing before classification. Errors come back as `{"is_error", "error_category", "is_retryable", "message"}` so the model can adapt instead of retrying blindly.
- **Judgment in the prompt, invariants in code.** The 0.6 confidence threshold lives in the prompt. "Every claim ends routed or escalated" lives in code (`run.py::_escalate_without_terminal`).

### System 2: Retail Support Context Strategy (context engineering)

*Source: `upstream/Engineer a Long-Conversation Context Strategy for a Retail Support Copilot/04-assemble-and-locate/solution/`*

A 48-turn support conversation covers three issues: a refund (resolved), a subscription cancellation (resolved) and a payment-method update (still active). The system shrinks it to **under half its tokens** and still answers 6 evaluation questions.

```
# Case Facts                       ← top boundary: 12 structured fields, ~150 tokens
# Resolved: Refund inquiry         ← middle: LLM summary, ~300 tokens
# Resolved: Subscription cancel.   ← middle: LLM summary, ~300 tokens
# Active issue: Payment update     ← bottom boundary: byte-exact verbatim (~96 % of the budget)
```

What it teaches:
- **Summarize what is settled, keep verbatim what is still being decided.** `compressor.py` refuses in code to summarize a non-resolved segment.
- **Position matters ("lost in the middle").** Load-bearing content sits at the two boundaries, compressible narrative in the middle.
- **A facts block that survives compression.** A control run strips it: at least one question must then fail, which proves the block carries information nothing else does.
- **Deterministic pruning.** `pruner.py` keeps 5 of 57 tool-response fields with no LLM call.

### System 3: E-Commerce Team Claude Code Config (configuration as code)

*Source: `upstream/Configure Claude Code for a Multi-Surface Monorepo Team/04-plan-mode-and-explore-decision-doc/solution/`*

A Claude Code setup for a team monorepo (React + Node API + PostgreSQL), with a Python validator that checks it:

| Piece | File | Point |
|---|---|---|
| Project memory | `CLAUDE.md` + 4 `@.claude/standards/*.md` imports | modular, scannable entry point. Separates project scope (in git) from user scope (`~/.claude/`, never shared) |
| Path-scoped rules | `.claude/rules/{api,react,tests}.md` with `paths:` globs | load only for matching files. `**/*.test.ts(x)` follows tests into every directory, which a directory-level CLAUDE.md can't do |
| Slash command | `.claude/commands/review.md` | codified PR review. Read-only `allowed-tools`, interview pattern, must-report vs skip |
| Skill | `.claude/skills/deploy-check/SKILL.md` | `context: fork` keeps verbose output out of the main session. Read-only allowlist means zero blast radius |
| Validator | `python -m ecommerce_team_config .` | turns all of the above from convention into a check that fails |

### System 4: Multi-Shift Quality Monitoring (Layer 3 orchestration)

*Source: `upstream/Build a Multi-Shift Quality Monitoring System with Claude Orchestration/04-fork-scratchpad/solution/`*

A plant-quality monitor that runs **once per 8-hour shift, indefinitely**, each time as a fresh session.

```mermaid
flowchart LR
  W[("warm tier<br/>SQLite, indexed")] -- "defects_since(ts)<br/>17 of 40 rows" --> P[run_shift]
  H["hot_state.json<br/>≤ 5,120 bytes"] --> P
  P -- "rich prompt" --> C[Claude]
  C -- "report + JSON proposal" --> P
  P -- "atomic write<br/>(tmp + fsync + replace)" --> H
  P -- "append + fsync" --> S["shift_scratchpad.jsonl"]
  W -- "monthly rollup" --> K["cold tier<br/>Markdown"]
  M["manifest.jsonl"] --> R{"recovery.decide<br/>≤ 30 min?"}
  R -- yes --> RS[resume]
  R -- no --> FR["fresh + injected summary"]
  H -- "copy" --> F1["forks/H1/"] & F2["forks/H2/"]
  F1 & F2 -- "merge_findings" --> S
```

What it teaches:
- **Push work down.** SQL selects the slice. The model never sees the full history, so prompt size stays bounded however long the system runs.
- **Small state, enforced.** The hot state is schema-validated, capped at 5,120 bytes, and written atomically.
- **Crash recovery as a decision.** Resume a fresh partial (≤ 30 min). Otherwise start fresh with the manifest's findings injected, rather than replaying a stale conversation.
- **Forked investigations.** Competing hypotheses work on copies of the state with their own scratchpads, then merge findings back.

---

## How this repo is built

```
harness-engineering-with-claude/
├── upstream/                 # git submodule: udacity/cd15315 course repo, pinned (never modified)
├── work/                     # (git-ignored) working copies of the 4 solutions, one venv each
├── scripts/
│   ├── common.sh             # paths, .env loading, log headers, path scrubbing
│   ├── setup_all.sh          # Task 1: copy → venv → pip install -e ".[dev]"
│   ├── test_all.sh           # Task 1: pytest per system → evidence/systemN/pytest.log
│   ├── run_system1.sh        # Task 2 (API)
│   ├── run_system2.sh        # Task 3 (API) + re-run tests
│   ├── run_system3.sh        # Task 4 + system3_extras.py (structure, rule matching, breakage)
│   ├── run_system4.sh        # Task 5 + system4_extras.py (SQL slice, recovery, fork demo)
│   ├── experiments.sh        # stand-out extras that need the API
│   ├── system2_extras.py     # "lost in the middle" position experiment
│   ├── make_brief.py         # evidence → metrics.json / METRICS.md → reflection-brief.md
│   ├── check_env.sh          # setup verification (never prints the key)
│   └── package_submission.sh # dist/submission.zip
├── experiments/system1/      # two extra, deliberately hard claim fixtures
├── brief/reflection-brief.tmpl.md   # the brief: my answers, with {{metric}} placeholders
├── reflection-brief.md       # rendered brief (generated, committed)
├── evidence/
│   ├── system1/ … system4/   # one folder per system: test log + key artifacts
│   ├── metrics.json          # every cited number, machine-readable
│   └── METRICS.md            # same, human-readable
├── .github/workflows/ci.yml  # offline pipeline on Python 3.10 and 3.12
├── Makefile
└── .env.example
```

Design decisions:

- **Submodule instead of a copy.** The course material is licensed CC BY-NC-ND 4.0 (no derivatives). Linking the public upstream repo at a pinned commit keeps it verbatim and attributed, and makes every run traceable to an exact commit. Each evidence log names that commit in its header.
- **Work copies instead of running in place.** Runs write `runs/` and `data/` next to the code. `setup_all.sh` rsyncs each `solution/` into `work/systemN/`, so the pinned checkout never gets dirty and `make clean && make setup` always starts from a known state.
- **One venv per system.** System 1 pins `anthropic==0.39.0`, System 2 pins `anthropic==0.69.0`. They cannot share an environment.
- **Every log identifies its system.** Each evidence file starts with a header: system name, source path, upstream commit, Python version, host and UTC time. The rubric asks for this explicitly.
- **A brief that cannot drift from the evidence.** The reviewer cross-checks cited numbers against the artifacts. So the answers are written once in `brief/reflection-brief.tmpl.md` with placeholders such as `{{s2.pct}}`, and `make_brief.py` fills them from the actual files. Anything not yet run renders as `⟦pending: make systemN⟧`, never as a made-up number. A few sentences change with the outcome. For example, if the model routes the unknown-policy claim instead of escalating it, the brief says so and names the missing guard. The prose itself describes the behavior of the 2026-12-08 runs. After a re-run with another model the numbers update automatically, but the sentences need proofreading.
- **No secrets, no local paths in git.** `.env` is ignored. Logs pass through `scrub`, which replaces the repo root and `$HOME`.
- **Offline first.** Everything that can run without the API runs in CI on every push.

---

## Running it

### Prerequisites

- Python **3.10+** (`PYTHON=/path/to/python3.x make setup` to choose one), `git`, `make`, `rsync`, `zip`
- For systems 1 and 2: an Anthropic API key, or the Udacity-provided Vocareum key

### Step by step

```bash
# 0. clone (with the course repo as submodule)
git clone --recurse-submodules https://github.com/davisdsuess/harness-engineering-with-claude.git
cd harness-engineering-with-claude

# 1. environments + tests  (Task 1)
make setup
make test          # → 30 passed / 28 passed, 2 skipped / 35 passed / 33 passed

# 2. the offline systems  (Tasks 4 + 5)
make system3       # validator OK + .claude/ structure + breakage demo
make system4       # shift C, 17/40 defects, 965-byte hot state, fork + recovery demos

# 3. API key
cp .env.example .env
#   ANTHROPIC_API_KEY=...
#   Udacity voc- key? also: ANTHROPIC_BASE_URL=https://claude.vocareum.com
make check-env

# 4. the API systems  (Tasks 2 + 3)
make system1       # 8 claims → evidence/system1/run/{summary.md,traces/,queues/,escalations.jsonl}
make system2       # → evidence/system2/run/{budget.json,eval.jsonl,eval_control.jsonl,...} + 30-passed log

# 5. optional stand-out extras
make experiments   # model comparison, hard claims, position test, live shift

# 6. brief + submission  (Tasks 6 + 7)
make brief         # renders reflection-brief.md from the evidence. Proofread it!
make package       # dist/submission.zip: system1/ … system4/ + reflection-brief.md at top level
```

`make help` lists all targets. `make offline` runs steps 1–2 plus `brief` in one go.

### What each target produces

| Target | Files in `evidence/` |
|---|---|
| `make setup` | `systemN/setup.log` (pip install + `pip freeze`) |
| `make test` | `systemN/pytest.log` |
| `make system1` | `system1/run/summary.md`, `traces/*.jsonl`, `queues/*.jsonl`, `escalations.jsonl`, `run.log`, `RUN_ID` |
| `make system2` | `system2/run/{context.md,budget.json,case_facts_call.json,eval.jsonl,eval_control.jsonl}`, `run.log`, `pytest.log` (30), `pytest_before_run.log` (28+2) |
| `make system3` | `system3/validator.log`, `claude_structure.md`, `rule_matching.md`, `break_on_purpose.md` |
| `make system4` | `system4/shift_run.log`, `hot_state.json`, `hot_state_size.txt`, `shift_scratchpad.jsonl`, `sql_slice.md`, `recovery_demo.md`, `fork_demo.md`, `forks/`, `pitfall_no_since.log`, `seed.log` |
| `make experiments` | `system1/model-compare/`, `system1/break-on-purpose/`, `system2/experiments/`, `system4/live/` |
| `make brief` | `metrics.json`, `METRICS.md`, `../reflection-brief.md` |

---

## Where each rubric criterion is evidenced

| Rubric criterion | Evidence | Brief |
|---|---|---|
| **Agentic loop**: suite passes (30) | `system1/pytest.log` | – |
| claims end routed or escalated | `system1/run/summary.md`, `escalations.jsonl`, `queues/` | Q4, Q15 |
| trace shows `tool_use` … `end_turn` | `system1/run/traces/*.jsonl` | Q1 |
| termination by file + function, one anti-pattern | `loop.py::run()`, `test_antipatterns.py` | Q1, Q2 |
| **Orchestration**: suite passes (33) | `system4/pytest.log` | – |
| SQL-filtered slice, not full history | `system4/shift_run.log`, `sql_slice.md` (17/40, index plan) | Q11 |
| hot state under ~5 KB | `system4/hot_state_size.txt` (965 B) | Q13 |
| resume-vs-fresh + threshold, fork isolation | `system4/recovery_demo.md`, `fork_demo.md` | Q12, Q13 |
| **Context strategy**: suite passes (30) | `system2/pytest.log` | – |
| ≥ 50 % smaller than baseline | `system2/run/budget.json` | Q5 |
| ≥ 5/6 eval questions | `system2/run/eval.jsonl` | Q7 |
| control regresses ≥ 1 | `system2/run/eval_control.jsonl` | Q7 |
| summarized vs verbatim, with own numbers | `budget.json` per-section tokens | Q6 |
| **Claude Code config**: validator OK | `system3/validator.log` | Q10 |
| suite passes (35) | `system3/pytest.log` | – |
| CLAUDE.md with `@` imports | `system3/claude_structure.md` | Q10 |
| glob rules, command, `context: fork` + read-only skill | `system3/claude_structure.md`, `rule_matching.md` | Q8, Q9 |
| **Verification**: all suites, identifiable | headers in every `pytest.log` | Q17 |
| **Synthesis**: three layers in named files | – | Q14 |
| deterministic vs prompt | `system3/break_on_purpose.md`, `system1/run/` | Q15 |
| context in System 2 vs System 4 with numbers | `budget.json`, `hot_state_size.txt`, `sql_slice.md` | Q16 |

---

## Beyond the assignment

The rubric lists five "stand out" suggestions. All five are covered, plus a few extras:

| Suggestion | Implementation | Needs key |
|---|---|:-:|
| Run a system on two models | `make experiments` reruns System 1 on `COMPARE_MODEL` (default `claude-sonnet-4-6`). The brief compares outcomes, average turns and cost | yes |
| Break a system on purpose | **System 1:** two hard fixtures in `experiments/system1/`: three incidents in one call with theft not covered and every clarification unanswered, and an unknown policy id that triggers a structured permanent error. **System 3:** three config breakages, all caught by the validator. **System 2:** "lost in the middle" test moves the case-facts block to the middle | partly |
| Exercise the fork path | `system4_extras.py fork-demo`: two competing hypotheses about the capacitor-bank-C-7 cluster, each in its own fork. Hashes and line counts prove isolation before merge | no |
| Map a system to a new use case | [`docs/use-case-mapping.md`](docs/use-case-mapping.md) | – |
| Personalize it | [`docs/use-case-mapping.md`](docs/use-case-mapping.md): a German property-insurance claims intake (*Schadenmeldung*), with what changes in tools, context and state | – |
| *extra* CI | every push rebuilds all offline evidence on Python 3.10 and 3.12 | no |
| *extra* crash-recovery table | real manifests fed to `recovery.decide()` around the 30-minute boundary | no |
| *extra* rule-matching simulation | which rule loads for which real file, computed with the project's own matcher | no |
| *extra* diagnostics | `system1_extras.py final-text` records what the model said when it stopped without a terminal tool. `system4_extras.py live-diagnose` records `stop_reason` and the JSON block of the live reply | yes |
| *extra* self-filling brief | `make_brief.py` + template; `METRICS.md` as the single source of cited numbers | no |

---

## Findings: what did not behave as documented

Real issues I hit while building the evidence. They are written up in the brief (Q7, Q15, Q17, Q19, Q20).

1. **System 4 without `--since` analyzes nothing.** The capstone README's command has no `--since`, and the default window is "the last 8 hours". The fixtures are from March/April 2026, so the shift sees **0 defects** and still prints a confident summary of 5 capacitor defects (`evidence/system4/pitfall_no_since.log`). The project page's `--since 2026-04-01T00:00:00Z` gives the expected 17.
2. **The recorded response is not grounded in the input.** Even with the correct window, the offline summary cites lot `2026-0430-B` and same-day defects that are not in the 17-row slice. The pipeline writes the model's proposal into the hot state unchecked. A deterministic grounding check before `write_atomic` would catch this (brief Q20).
3. **`pytest -v` prints no test names in System 1.** Its `pyproject.toml` sets `addopts = "-ra -q"`, and `-q` cancels `-v`. `test_all.sh` uses `-o addopts=-ra`, so every log lists all tests by name.
4. **README drift.** The capstone README says System 1 has 29 tests. The suite has 30, including `test_run_backstop.py`. The project page's 30 is correct.
5. **The model never escalates by itself.** Across 18 System 1 claim runs on Haiku 4.5 and Sonnet 4.6, every one of the 10 escalations came from the deterministic backstop. The model gathers facts, then asks the claimant a question *in plain text* and ends its turn, although the prompt says the claimant can only be reached through `request_clarification`. The README sample expects 7 routed / 1 escalated; I got 4 / 4 on both models. The backstop does its job: no claim is lost. But claims that needed one answer, like the kitchen fire, go to a human (brief Q15, Q20).
6. **Truncated replies are accepted silently.** System 4's `AnthropicClaudeClient` discards `stop_reason`. Live, Sonnet 4.6 writes a report longer than `max_tokens=1024` (and longer than 4096), the `json` block never arrives, and `run_shift` writes a hot state with 0 alerts and a meaningless summary line. System 1's loop raises `UnexpectedStopReason` in the same situation, and a test guarantees it (brief Q17).
7. **Substring grading has blind spots.** System 2's Q5 passes because the answer contains "prorated", but the answer says "yes" where the context says the refund is only queued (brief Q7).
8. **A default model was retired.** System 4's default `claude-sonnet-4-5-20250929` returns 404. The live run uses `claude-sonnet-4-6` through `CLAUDE_MODEL`, without code changes.

---

## Cost

Actual spend for every API run in this repo, estimated from the token counts in the artifacts with System 1's own price table:

| Run | Cost |
|---|---:|
| System 1, 8 claims, Haiku 4.5 | $0.128 |
| System 2, build + 8 eval calls, Haiku 4.5 | $0.208 |
| System 1 on Sonnet 4.6 (comparison) | $0.442 |
| System 1, two hard claims | $0.021 |
| System 2 position experiment (18 eval calls) | $0.314 |
| System 4 live shift + diagnostics (not metered) | a few cents |
| System 3, System 4 offline, all tests | $0 |
| **Total** | **≈ $1.15** |

The required part (systems 1 and 2) cost about $0.34. The project page's "about $1–5 total" is the upper bound.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `401` on every call with a `voc-…` key | set `ANTHROPIC_BASE_URL=https://claude.vocareum.com` in `.env`. `make check-env` warns about this |
| a key that worked before starts returning 401 | re-copy it from the Vocareum terminal (`echo $ANTHROPIC_API_KEY`) |
| `model not found` / not allowed | set `CLAUDE_MODEL` in `.env` to an id your key accepts (`echo $ANTHROPIC_MODELS` in the Vocareum terminal) |
| `systemN is not set up yet` | `make setup` |
| System 2 log still shows skips | it needs one run: `make system2` |
| `⟦pending: …⟧` in the brief | run the target named in the marker, then `make brief` |
| wrong Python picked up | `PYTHON=python3.12 make setup` (or `make clean setup` to rebuild venvs) |

---

## License and attribution

- **This repository's own files** (scripts, template, docs, CI): MIT, see [LICENSE](LICENSE).
- **Course material** in `upstream/`: © Udacity, Inc., [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). It is referenced as an unmodified git submodule and not redistributed in modified form. Short excerpts quoted in the brief and evidence are attributed to their files.
- Built with Claude Code.
