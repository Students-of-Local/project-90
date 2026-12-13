# Project 90 Scoreboard

> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.

## Progress Toward the 90%

- **Status:** P90 Certified: 23 tasks (22 skills) · 11,001 awaiting tests
- **Cataloged repetitive tasks:** 11,024 across 77 domains ([`registry/tasks.json`](../registry/tasks.json) + [`registry/domains/`](../registry/domains))
- **Verified 0-failure skills (held-out):** 22
- **Total blind distilled trials run (certified skills):** 750 (0 failures)
- **Committed evidence below the bar:** `business-formula-calc` (9 of 60), `csv-table-normalize` (15 of 48), `d1-batch-search-filter` (21 of 60), `formula-calc-engine` (3 of 69), `html-head-audit` (3 of 48), `intent-router` (3 of 48), `multi-step-runner` (12 of 48), `pipeline-plan-route` (3 of 51), `record-reconcile-diff` (4 of 48), `schedule-sla-calc` (9 of 57), `unit-dim-convert` (11 of 54)
- **Promotion bar:** `<= 3B` parameters, blind `heldout.jsonl`, **0 failures** across all seeds.

## Held-Out A/B Results (Bare vs. Distilled)

| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Speed | Gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `branch-name-gen` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.00 | 89.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `business-formula-calc` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/60 (0.0%) | 51/60 (85.0%) | +85.0 pp | 9 | 1.10 | 71.2 tok/s | **FAIL (9 fail)** |
| `chart-builder` | `data-viz` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 54/54 (100.0%) | 54/54 (100.0%) | +0.0 pp | 0 | 1.15 | 86.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `chmod-symbolic-calc` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.00 | 92.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `conventional-commit` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.07 | 76.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `crm-lead-qualify` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.00 | 225.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `csv-table-normalize` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/48 (0.0%) | 33/48 (68.8%) | +68.8 pp | 15 | 1.25 | 27.9 tok/s | **FAIL (15 fail)** |
| `d1-batch-search-filter` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24/60 (40.0%) | 39/60 (65.0%) | +25.0 pp | 21 | 1.00 | 75.6 tok/s | **FAIL (21 fail)** |
| `formula-calc-engine` | `business-finance-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/69 (0.0%) | 66/69 (95.7%) | +95.7 pp | 3 | 1.87 | 28.1 tok/s | **FAIL (3 fail)** |
| `html-head-audit` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24/48 (50.0%) | 45/48 (93.8%) | +43.8 pp | 3 | 1.00 | 94.2 tok/s | **FAIL (3 fail)** |
| `intent-router` | `p90-routing` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 4/48 (8.3%) | 45/48 (93.8%) | +85.4 pp | 3 | 1.00 | 66.8 tok/s | **FAIL (3 fail)** |
| `invoice-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12/30 (40.0%) | 30/30 (100.0%) | +60.0 pp | 0 | 1.20 | 72.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `json-card-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 39/42 (92.9%) | 42/42 (100.0%) | +7.1 pp | 0 | 1.00 | 34.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `json-repair-validate` | `data-config` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 48/48 (100.0%) | 48/48 (100.0%) | +0.0 pp | 0 | 1.12 | 31.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `multi-step-runner` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 6/48 (12.5%) | 36/48 (75.0%) | +62.5 pp | 12 | 1.50 | 29.2 tok/s | **FAIL (12 fail)** |
| `pipeline-plan-route` | `workflow-planning` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/51 (0.0%) | 48/51 (94.1%) | +94.1 pp | 3 | 1.00 | 101.9 tok/s | **FAIL (3 fail)** |
| `record-reconcile-diff` | `finance-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/48 (0.0%) | 44/48 (91.7%) | +91.7 pp | 4 | 1.19 | 80.9 tok/s | **FAIL (4 fail)** |
| `s0116` | `Business and Financial Operations Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 223.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0432` | `Architecture and Engineering Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 225.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0853` | `healthcare-data-entry` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 215.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0882` | `Protective Service Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 225.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0981` | `sales-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 228.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1065` | `office-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 229.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1261` | `Office and Administrative Support Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 224.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1363` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 217.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1378` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 218.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1436` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 126.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1498` | `transportation-inspection` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 80.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `schedule-sla-calc` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/57 (0.0%) | 48/57 (84.2%) | +84.2 pp | 9 | 1.00 | 23.6 tok/s | **FAIL (9 fail)** |
| `shipping-tracking-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.00 | 225.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `ssh-config-entry` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.08 | 27.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `tax-1099-extract` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 0/36 (0.0%) | 36/36 (100.0%) | +100.0 pp | 0 | 1.00 | 210.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `unit-dim-convert` | `engineering-science` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 0/54 (0.0%) | 43/54 (79.6%) | +79.6 pp | 11 | 1.00 | 29.8 tok/s | **FAIL (11 fail)** |

## Reproduce Any Row

```sh
PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 scoreboard --write
```
