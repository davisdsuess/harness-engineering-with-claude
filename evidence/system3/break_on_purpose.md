# System 3: breaking the config on purpose

Each case runs on a throwaway copy; the real config is untouched.

## Baseline

```
$ python -m ecommerce_team_config .
OK
# exit 0
```

## Case: remove `context: fork` from the skill

```
FAIL (1 problems):
  - /deploy-check frontmatter missing context: fork
# exit 1
```

## Case: add `Write` and bare `Bash` to the skill's allowed-tools

```
FAIL (1 problems):
  - /deploy-check allowed-tools includes write-capable entries: ['Write', 'Bash']
# exit 1
```

## Case: point a CLAUDE.md @-import at a file that does not exist

```
FAIL (1 problems):
  - CLAUDE.md has dangling @-import targets: ['.claude/standards/security.md']
# exit 1
```
