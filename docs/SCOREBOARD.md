# Project 90 Scoreboard

> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.

## Progress Toward the 90%

- **Status:** 3 tested tasks, 2 certified skills; 1,007 more planned
- **Cataloged repetitive tasks:** 1,010 across 52 domains ([`registry/tasks.json`](../registry/tasks.json) + [`registry/domains/`](../registry/domains))
- **Verified 0-failure skills (held-out):** 2
- **Total blind distilled trials run:** 60 (0 failures)
- **Promotion bar:** `<= 3B` parameters, blind `heldout.jsonl`, **0 failures** across all seeds.

## Held-Out A/B Results (Bare vs. Distilled)

| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Speed | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `conventional-commit` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.07 | 93.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `invoice-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | 30/30 (100.0%) | +60.0 pp | 0 | 1.20 | 85.0 tok/s | **P90 CERTIFIED (0 failures)** |

## Scriptable Ledger (Excluded from 90% Model Claim)

- **Scriptable (0 failures, public + sealed):** 40/55 tested families (72.73% of tested families; 3.78% of all 1,059 ledger rows)
- **Scriptable on messy variant (reported separately):** 35 families
- **Model-only denominator (`tested - scriptable`):** 15 tested families (18 all tested rows incl. certified skills)
- **Full ledger:** [`docs/SCRIPTABLE.md`](SCRIPTABLE.md) & [`registry/scriptable.json`](../registry/scriptable.json)

## Reproduce Any Row

```sh
PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 scoreboard --write
```
