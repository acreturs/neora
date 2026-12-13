# Data used in the overnight run (not included)

The overnight run also used data that is not ours, so it is not part of this public repository:

| Set | Source |
|---|---|
| `synstarts` | Syn-STARTS (synthetic START cases, 100 validated cases sampled) |
| `triagebench` | TRIAGE benchmark (53 cases) |
| `te-train`, `te-dev`, `te-test`, `test50de` | TriageEdge synthetic dataset (unvalidated; field-hospital adaptation) |

Our own test sets (`hard-*`, `hard2-*`) are in `training/daten/`. `daten.py` shows the expected JSONL format
(`id`, `text`, `expected_category`, `expected_fields`, `source`).
