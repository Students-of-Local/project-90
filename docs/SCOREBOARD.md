# Project 90 Scoreboard

> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.

## Progress Toward the 90%

- **Status:** P90 Certified: 3 tasks (2 skills) · 11,061 awaiting tests
- **Cataloged repetitive tasks:** 11,064 across 59 domains ([`registry/tasks.json`](../registry/tasks.json) + [`registry/domains/`](../registry/domains))
- **Verified 0-failure skills (held-out):** 2
- **Total blind distilled trials run:** 60 (0 failures)
- **Promotion bar:** `<= 3B` parameters, blind `heldout.jsonl`, **0 failures** across all seeds.

## Held-Out A/B Results (Bare vs. Distilled)

| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Speed | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `conventional-commit` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.07 | 93.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `invoice-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | 30/30 (100.0%) | +60.0 pp | 0 | 1.20 | 85.0 tok/s | **P90 CERTIFIED (0 failures)** |

## Reproduce Any Row

```sh
PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 scoreboard --write
```
