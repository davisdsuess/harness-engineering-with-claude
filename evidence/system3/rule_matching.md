# System 3: which path-scoped rules load for which file

Computed with the project's own matcher (`ecommerce_team_config.rules.matching_rules`, gitignore-style globs).

| file | rules loaded |
|---|---|
| `src/components/Cart/Cart.tsx` | `react` |
| `src/components/Cart/Cart.test.tsx` | `react`, `tests` |
| `src/api/orders/refund.ts` | `api` |
| `src/api/orders/handler.test.ts` | `api`, `tests` |
| `src/db/orders.ts` | (none, only CLAUDE.md + standards) |
| `src/services/payment.ts` | (none, only CLAUDE.md + standards) |
| `src/services/payment.test.ts` | `tests` |

Note the test rows: `tests.md` fires in `src/components/`, `src/api/` **and** `src/services/`.
A directory-level `CLAUDE.md` could only cover one directory each; the glob `**/*.test.ts(x)` follows the convention wherever it appears.
