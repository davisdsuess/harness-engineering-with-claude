# System 4: fork path, two competing hypotheses

Base: `data/hot_state.json` after the shift-C run. Forks: `data/forks/<hypothesis_id>/`.

| hypothesis | statement | fork hot_state sha (after edit) | bytes | scratchpad lines |
|---|---|---|---:|---:|
| `H1-night-shift-process` | The capacitor-bank-C-7 cluster is a shift-C (night) process problem: staffing, handling, or test procedure on that shift. | `21ca50296a5208cc` | 1012 | 2 |
| `H2-component-intrinsic` | The capacitor-bank-C-7 cluster is intrinsic to the component/lot: it fails regardless of shift, and the shift-C concentration is incidental. | `a659e14ec3a7ee3c` | 1012 | 2 |

| checkpoint | base hot_state sha | main scratchpad lines |
|---|---|---:|
| before forking | `110086f286fa379d` | 1 |
| after both forks wrote | `110086f286fa379d` | 1 |
| after merge_findings | `110086f286fa379d` | 5 |

## Isolation checks

- [x] fork copies start byte-identical to base hot state
- [x] base hot_state.json unchanged while forks mutate their copies
- [x] main scratchpad untouched until merge
- [x] no cross-contamination between fork scratchpads
- [x] merge appends every fork entry to main scratchpad
- [x] every forked hot state stays under the byte budget
