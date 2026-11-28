---
name: toolkit-codes-lookup
description: "Deterministic official table lookups and regulatory arithmetic for FDA NDC, CMS ICD-10-CM FY2027, USITC HTS 2026 Rev 23, 49 CFR 172.101 HMT, and 21 CFR 101.9 nutrition rounding across 5 families."
---

# Official Code-Table & Regulatory Rounding Toolkit

## Role of the Model (Routing Only)

These **5 operations** are 100% deterministically solvable by code (`llm_needed: false`).
Do **not** compute check digits, offsets, or table lookups in prose. Your ONLY job when invoked on messy input is:

1. **Detector-first send-back:** If any required input is absent, return exact v2 send-back JSON:
   ```json
   {"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
   ```
2. **Route & extract arguments:** Otherwise emit a single JSON tool call (no markdown fences):
   ```json
   {"op": "<operation_name>", "args": { ... }}
   ```
3. The deterministic toolkit executes `toolkits/codes-lookup/calc.py --call '<json>'` and `toolkits/codes-lookup/check.py` verifies the result.

## Operations (5)

| Operation (`op`) | Family | Required `args` Fields |
| --- | --- | --- |
| `ndc_10_to_11` | `ndc-10-to-11` | `hyphenated_ndc10`, `output_format` |
| `icd10cm_validate` | `icd10cm-code-validate` | `code_text` |
| `hts_format_lookup` | `hts-code-format-lookup` | `hts_text` |
| `hazmat_hmt_lookup` | `hazmat-hmt-lookup` | `shipping_paper_text`, `packing_group_basis` |
| `nutrition_label_round` | `nutrition-label-rounding` | `nutrients_per_serving`, `population`, `dv_basis` |

## Setup & CLI

```sh
./toolkits/setup.sh
.venv/bin/python toolkits/codes-lookup/calc.py --list-ops
.venv/bin/python toolkits/codes-lookup/calc.py --call '{"op": "ndc_10_to_11", "args": {}}'
```
