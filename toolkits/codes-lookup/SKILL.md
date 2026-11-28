---
name: toolkit-codes-lookup
description: "Deterministic official table lookups and exact regulatory/financial arithmetic for FDA NDC, CMS ICD-10-CM FY2027, USITC HTS 2026 Rev 23, 49 CFR 172.101 HMT, 21 CFR 101.9 nutrition rounding, and exact-cent budget variance across 6 families."
---

# Official Code-Table & Deterministic Calculation Toolkit

## Role of the Model (Routing Only)

These **6 operations** are 100% deterministically solvable by code (`llm_needed: false`).
Do **not** compute these in prose. Either dispatch via the bundled `toolkits/script-runner/` skill or emit:
`{"op": "<operation_name>", "args": { ... }}` (or v2 send-back if any required input is absent).

## Operations (6)

| Operation (`op`) | Family | Required `args` Fields |
| --- | --- | --- |
| `ndc_10_to_11` | `ndc-10-to-11` | `hyphenated_ndc10`, `output_format` |
| `icd10cm_validate` | `icd10cm-code-validate` | `code_text` |
| `hts_format_lookup` | `hts-code-format-lookup` | `hts_text` |
| `hazmat_hmt_lookup` | `hazmat-hmt-lookup` | `shipping_paper_text`, `packing_group_basis` |
| `nutrition_label_round` | `nutrition-label-rounding` | `nutrients_per_serving`, `population`, `dv_basis` |
| `budget_variance` | `budget-variance` | `month`, `categories` |

## Setup & CLI

```sh
./toolkits/setup.sh
.venv/bin/python toolkits/codes-lookup/calc.py --list-ops
.venv/bin/python toolkits/codes-lookup/calc.py --call '{"op": "ndc_10_to_11", "args": {}}'
```
