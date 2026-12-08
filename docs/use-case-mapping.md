# Mapping the four systems to a new use case

*Covers the rubric's stand-out suggestions "Map a system to a new use case" and "Personalize it".*

## The scenario: first notice of loss at a German property insurer

A property insurer (household contents and residential buildings, *Hausrat* and *Wohngebäude*) receives claim notifications (*Schadenmeldungen*) through a web form, email and phone transcripts. Today a clerk reads each one, asks follow-up questions, assigns a claim type, and hands it to the right claims team or to a senior adjuster. The goal: an agent does the intake. Humans keep every decision that pays out money.

## Which systems I would reuse, and why

| Need | Reuse | Why this system |
|---|---|---|
| Intake conversation → classify → hand off | **System 1** almost as-is | The loop, the terminal-tool pattern, the clarification tool and the escalation summary are exactly this job. The domain lives only in the prompt and the tool enums, so the harness stays the same. |
| Long, multi-issue email threads with the customer | **System 2** | A notification often turns into weeks of email: photos, invoices, a second incident. Resolved sub-issues can be summarized. The open one, and a facts block with policy number, date of loss and amounts, must survive verbatim. |
| Team conventions for the developers building it | **System 3** | Path-scoped rules for `tools/` (must return structured errors, no PII in logs) and `prompts/` (German, formal *Sie*), a `/review` command that checks GDPR-relevant changes, and a forked read-only `/release-check` skill. |
| Nightly portfolio monitoring (fraud patterns, storm events) | **System 4** | A fresh session per night over a SQL slice of the day's claims. Hot state holds open alerts ("storm event, PLZ 50xxx"), the warm tier holds all claims, the cold tier holds monthly rollups for the actuaries. Forks test competing hypotheses, e.g. "storm cluster" vs "fraud ring". |

## What would change in System 1

**Tools**

| Today | In this scenario | Why |
|---|---|---|
| `lookup_policy(policy_id)` | `lookup_contract(contract_no)` against the policy admin system, read-only | contract status, covered perils (*versicherte Gefahren*: Feuer, Leitungswasser, Sturm/Hagel, Einbruchdiebstahl), sum insured, deductible |
| 4 claim types | perils as the enum: `fire`, `tap_water`, `storm_hail`, `burglary`, `natural_hazards`, `glass`, `liability` | the coverage question in German property insurance is decided per peril, not per "property vs theft" |
| `request_clarification` | the same, plus a `request_document` tool (photo, invoice, police report reference) | most clarifications here are missing documents, not missing facts |
| `route_to_adjuster(queue)` | `create_claim_draft(...)`, which writes a **draft** into the claims system, never a released claim | side effects stay reversible. A human releases it. |
| `escalate_to_human` | unchanged, plus mandatory reasons for **coverage doubts** (*Deckungszweifel*) and **suspected fraud** | both must never be decided by the model |

**Deterministic guards I would add in code** (the lesson from brief Q15/Q20):

- No `create_claim_draft` without a successful `lookup_contract` in the same session. My `xtra_02_unknown_policy` experiment shows why the prompt alone is not enough.
- A peril not covered by the contract → hard escalation in the tool itself, not a prompt instruction.
- Amount above a threshold (e.g. € 10,000), or any personal injury → forced escalation.
- PII redaction before anything goes to the trace files. Traces are kept for audit, but bank details (IBAN) must never be stored in them.

**Context and state**

- The facts block from System 2 becomes the claim's master record: contract number, date of loss, peril, location, estimated amount, open documents. It is the only thing carried across sessions when the customer writes again days later.
- Budget: the same `Budget` object, but with a wall-clock limit per *conversation turn*, because a phone transcript arrives in pieces.

## What would stay exactly the same

- `loop.py`: the `stop_reason`-driven loop needs no change at all. That is the point of keeping the domain out of the harness.
- The anti-pattern tests, the backstop test, and the "exactly one terminal action" guard.
- System 4's tiered state and recovery logic. Only the schema of the rows changes.
