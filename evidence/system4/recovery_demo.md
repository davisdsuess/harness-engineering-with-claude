# System 4: crash-recovery decision (`shift_monitor/recovery.py::decide`)

`STALE_RESUME_THRESHOLD_MINUTES = 30` (~1/16 of an 8-hour shift). Reference time: `2026-04-30T23:00:00+00:00`.

| case | steps in manifest | age of last step | decision | why |
|---|---:|---:|---|---|
| no-manifest | 0 | - | **fresh** | nothing to resume from |
| crashed-10min-ago | 2 | 10 min | **resume** | inside the window |
| crashed-30min-ago | 2 | 30 min | **resume** | exactly on the threshold (<=) |
| crashed-31min-ago | 2 | 31 min | **fresh** | one minute past |
| crashed-3h-ago | 2 | 180 min | **fresh** | previous shift's working set |
| completed-run | 3 | 1 min | **fresh** | last step is 'complete' |
