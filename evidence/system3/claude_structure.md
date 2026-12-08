# System 3: `.claude/` structure and frontmatter

## Files

```
CLAUDE.md
.claude/commands/review.md
.claude/rules/api.md
.claude/rules/react.md
.claude/rules/tests.md
.claude/skills/deploy-check/SKILL.md
.claude/standards/api.md
.claude/standards/database.md
.claude/standards/frontend.md
.claude/standards/testing.md
```

## CLAUDE.md: modular standards via @-imports

```markdown
- @.claude/standards/frontend.md
- @.claude/standards/api.md
- @.claude/standards/database.md
- @.claude/standards/testing.md
```

Dangling import targets: none

## Path-scoped rules (glob frontmatter)

### `.claude/rules/api.md`

```yaml
---
description: Conventions for Node.js API handlers
paths:
  - "src/api/**/*"
---
```

### `.claude/rules/react.md`

```yaml
---
description: Conventions for React components and pages
paths:
  - "src/components/**/*"
  - "src/pages/**/*"
---
```

### `.claude/rules/tests.md`

```yaml
---
description: Conventions for test files (co-located *.test.ts and *.test.tsx)
paths:
  - "**/*.test.tsx"
  - "**/*.test.ts"
---
```

## Project-scoped slash command: `/review`

```yaml
---
description: Run the e-commerce team's PR review checklist against a pull request or local diff
argument-hint: <pr-number | "HEAD~1..HEAD" | path/to/file>
allowed-tools:
  - Read
  - Grep
  - Glob
  - Bash(git diff:*)
  - Bash(git log:*)
  - Bash(git show:*)
  - Bash(git status:*)
  - Bash(gh pr diff:*)
  - Bash(gh pr view:*)
  - Bash(gh pr checks:*)
---
```

Write-capable entries in allowed-tools: none

## Forked skill: `/deploy-check`

```yaml
---
name: deploy-check
description: Run read-only pre-deployment validation in a forked sub-agent and report a single pass/fail summary back to the main session
context: fork
argument-hint: "[target-branch] (defaults to main)"
allowed-tools:
  - Read
  - Grep
  - Glob
  - Bash(git status:*)
  - Bash(git diff:*)
  - Bash(git log:*)
  - Bash(git rev-parse:*)
  - Bash(git ls-files:*)
  - Bash(gh pr view:*)
  - Bash(gh pr checks:*)
---
```

- `context`: **fork**
- allowed-tools (10 entries), write-capable: **none**
