---
name: toolkit-check-digits
description: "Deterministic check-digit validation, normalization, masking, and MRZ verification across 10 standard identifier families."
---

# Identifier & Check-Digit Calculator Toolkit

## Role of the Model (Routing Only)

These **10 operations** are 100% deterministically solvable by code (`llm_needed: false`).
Do **not** compute check digits, offsets, or table lookups in prose. Your ONLY job when invoked on messy input is:

1. **Detector-first send-back:** If any required input is absent, return exact v2 send-back JSON:
   ```json
   {"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
   ```
2. **Route & extract arguments:** Otherwise emit a single JSON tool call (no markdown fences):
   ```json
   {"op": "<operation_name>", "args": { ... }}
   ```
3. The deterministic toolkit executes `toolkits/check-digits/calc.py --call '<json>'` and `toolkits/check-digits/check.py` verifies the result.

## Operations (10)

| Operation (`op`) | Family | Required `args` Fields |
| --- | --- | --- |
| `gtin_check` | `gtin-check-digit` | `barcode`, `barcode_type` |
| `iban_validate` | `iban-normalize-validate` | `iban_text`, `format_mode` |
| `isbn_convert` | `isbn-10-13-convert` | `isbn_text`, `output_mode` |
| `issn_check` | `issn-check-digit` | `issn_text`, `normalize_format` |
| `isin_check` | `isin-check-digit` | `isin_text`, `input_kind` |
| `lei_validate` | `lei-validate-extract` | `counterparty_text`, `validation_mode` |
| `vin_check` | `vin-check-digit` | `vin`, `region` |
| `npi_check` | `npi-check-digit` | `npi_text`, `input_kind` |
| `pan_luhn_mask` | `pan-luhn-validate-mask` | `card_text`, `mask_policy` |
| `mrz_check` | `icao9303-mrz-check` | `format`, `mrz_lines` |

## Setup & CLI

```sh
./toolkits/setup.sh
.venv/bin/python toolkits/check-digits/calc.py --list-ops
.venv/bin/python toolkits/check-digits/calc.py --call '{"op": "gtin_check", "args": {}}'
```
