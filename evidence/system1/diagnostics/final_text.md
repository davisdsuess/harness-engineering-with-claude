# System 1 diagnostic: what the model said when it ended without a terminal tool

Model: `claude-haiku-4-5-20251001`. Each fixture re-run once through `claims_intake.run._run_one` (unmodified).

## `claim_01_kitchen_fire`

- turns: 2, outcome: **escalated** (deterministic backstop)
- terminal tool called by the model: **no**
- clarifications via tool: 0
- ends with a question to the claimant in plain text: **yes**

Final assistant text:

> Great! I've confirmed your policy is active with $250,000 in coverage and a $500 deductible. Your homeowners policy includes property damage coverage, which applies here.
>
> Now, to assess the severity of your claim, I need to get a rough estimate of the damage. Can you give me an approximate dollar amount for the repairs needed to the charred cabinets and smoke-damaged walls and ceiling?

## `claim_06_low_confidence_escalation`

- turns: 3, outcome: **escalated** (deterministic backstop)
- terminal tool called by the model: **no**
- clarifications via tool: 0
- ends with a question to the claimant in plain text: **yes**

Final assistant text:

> Now, I have a critical question to help me route this properly:
>
> **Is anyone injured, or are you aware of any injuries to yourself, a household member, or a third party (such as your neighbor)?**
>
> This matters because if debris damaged your neighbor's property or caused injury to them, that could involve a liability component alongside the property damage to your own home and car.

## `claim_07_tree_falls_on_car`

- turns: 2, outcome: **escalated** (deterministic backstop)
- terminal tool called by the model: **no**
- clarifications via tool: 0
- ends with a question to the claimant in plain text: **yes**

Final assistant text:

> Good news — your policy POL-1005 is active and covers both property damage and auto claims. I have the key facts on file. Now I need to gather one more piece of information to route this correctly:
>
> **Can you give me an estimate of the total repair cost for the hood and windshield damage to your car?** This will help me assess severity and get your claim to the right adjuster.
