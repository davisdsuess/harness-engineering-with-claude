# System 4: SQL pre-filtering (warm tier -> prompt)

- Warm-tier total (`SELECT COUNT(*) FROM defects`): **40**
- Rows returned by `WarmStore.defects_since('2026-04-01T00:00:00Z', limit=50)`: **17**
- Share of history the model sees: **17/40 = 42.5%**
- Query: `SELECT * FROM defects WHERE ts > ? ORDER BY ts DESC LIMIT ?`
- Index used by SQLite: **yes, idx_defects_ts**

## EXPLAIN QUERY PLAN

```
7 | 0 | 0 | SEARCH defects USING INDEX idx_defects_ts (ts>?)
```

## Rows in the slice (newest first)

| id | ts | shift | component | severity |
|---|---|---|---|---|
| DEF-20260429-001 | 2026-04-29T12:05:28Z | A | coolant-loop-CL-5 | medium |
| DEF-20260427-001 | 2026-04-27T01:19:46Z | C | capacitor-bank-C-7 | critical |
| DEF-20260425-001 | 2026-04-25T20:51:09Z | B | welder-W-9 | low |
| DEF-20260423-001 | 2026-04-23T10:34:52Z | A | rotor-coil-RC-8 | high |
| DEF-20260421-001 | 2026-04-21T04:07:18Z | C | pressure-sensor-PS-22 | low |
| DEF-20260419-001 | 2026-04-19T17:23:44Z | B | dielectric-tank-DT-1 | high |
| DEF-20260417-001 | 2026-04-17T22:58:37Z | C | capacitor-bank-C-7 | medium |
| DEF-20260415-001 | 2026-04-15T13:42:11Z | A | conveyor-belt-B-12 | low |
| DEF-20260413-001 | 2026-04-13T02:16:55Z | C | insulation-stack-IS-2 | medium |
| DEF-20260411-001 | 2026-04-11T19:48:23Z | B | capacitor-bank-C-7 | low |
| DEF-20260409-001 | 2026-04-09T08:31:02Z | A | vacuum-pump-VP-4 | low |
| DEF-20260407-001 | 2026-04-07T15:09:47Z | B | motor-M-3 | medium |
| DEF-20260406-001 | 2026-04-06T03:54:29Z | C | capacitor-bank-C-7 | critical |
| DEF-20260404-001 | 2026-04-04T11:38:14Z | A | coolant-loop-CL-5 | low |
| DEF-20260403-001 | 2026-04-03T16:12:50Z | B | welder-W-9 | high |
| DEF-20260402-001 | 2026-04-02T23:27:36Z | C | capacitor-bank-C-7 | medium |
| DEF-20260401-001 | 2026-04-01T06:44:08Z | A | rotor-coil-RC-8 | low |
