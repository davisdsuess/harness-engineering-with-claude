# System 2 experiment: where the case-facts block sits

Source context: `20261208-153547/context.md`. Token counter: Anthropic messages.count_tokens endpoint (model-authoritative).

| layout | tokens | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | passed |
|---|---:|:-:|:-:|:-:|:-:|:-:|:-:|---:|
| full | 16936 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| middle | 16936 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| stripped | 16738 | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | 5/6 |

- **full**: the reference layout (case facts at the top boundary).
- **middle**: case facts moved between the two resolved summaries (the low-attention zone).
- **stripped**: case facts removed; all six questions asked, not only the Q1/Q6 control pair.
