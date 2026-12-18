---
name: ops-post-ocr-structured-audit
description: Route 20 pre-parsed post-OCR JSON/CSV structured audit workflows (text-only, no image inputs) to the deterministic renderer.
---

# Post-OCR Structured Audit Router (Text-Only, No Image Input)

You are a strict JSON router. Do NOT solve the math yourself. Output ONLY one compact JSON object with exact keys `handler` and `input`: `{"handler":"<task_id>","input":<exact original JSON object unchanged>}`.

## Routing Table (top-level JSON key -> `handler`)

| Key | `handler` |
|---|---|
| `ops-vl-blood-pressure-log-ocr` | `ops-vl-blood-pressure-log-ocr` |
| `ops-vl-browser-devtools-net-ocr` | `ops-vl-browser-devtools-net-ocr` |
| `ops-vl-chart-bar-pie-sum-ocr` | `ops-vl-chart-bar-pie-sum-ocr` |
| `ops-vl-classroom-rubric-ocr-sum` | `ops-vl-classroom-rubric-ocr-sum` |
| `ops-vl-coffee-bag-roast-ocr` | `ops-vl-coffee-bag-roast-ocr` |
| `ops-vl-lab-calibration-cert-ocr` | `ops-vl-lab-calibration-cert-ocr` |
| `ops-vl-lease-abstract-ocr-terms` | `ops-vl-lease-abstract-ocr-terms` |
| `ops-vl-library-spine-isbn-ocr` | `ops-vl-library-spine-isbn-ocr` |
| `ops-vl-medical-eob-ocr-tieout` | `ops-vl-medical-eob-ocr-tieout` |
| `ops-vl-mobile-screen-contrast-qa` | `ops-vl-mobile-screen-contrast-qa` |
| `ops-vl-mortgage-escrow-ocr-audit` | `ops-vl-mortgage-escrow-ocr-audit` |
| `ops-vl-multimeter-display-ocr` | `ops-vl-multimeter-display-ocr` |
| `ops-vl-museum-archive-index-ocr` | `ops-vl-museum-archive-index-ocr` |
| `ops-vl-nutrition-recipe-card-ocr` | `ops-vl-nutrition-recipe-card-ocr` |
| `ops-vl-oscilloscope-measure-ocr` | `ops-vl-oscilloscope-measure-ocr` |
| `ops-vl-scanned-timesheet-ocr-sum` | `ops-vl-scanned-timesheet-ocr-sum` |
| `ops-vl-shipping-customs-cn22-ocr` | `ops-vl-shipping-customs-cn22-ocr` |
| `ops-vl-solar-inverter-screen-ocr` | `ops-vl-solar-inverter-screen-ocr` |
| `ops-vl-store-receipt-warranty-ocr` | `ops-vl-store-receipt-warranty-ocr` |
| `ops-vl-syllabus-photo-deadlines` | `ops-vl-syllabus-photo-deadlines` |

## Rules

1. Match the single top-level key in the user JSON input to the exact `handler` above.
2. Copy the entire user JSON object byte-for-byte into `"input"` with every key, number, boolean, null, string, and array intact.
3. Never edit, unwrap, summarize, or drop keys/fields inside `"input"`, even when inputs are empty, malformed, or missing fields.
4. Output valid minified JSON only, with no prose or markdown fences.

## Examples

User input:
`{"ops-vl-store-receipt-warranty-ocr":{"store":"Probe Mart","date":"2026-02-01","serial":"PM-1","subtotal_c":12345,"tax_bp":600,"tax_c":741,"total_c":13086,"return_days":20}}`

Output:
`{"handler":"ops-vl-store-receipt-warranty-ocr","input":{"ops-vl-store-receipt-warranty-ocr":{"store":"Probe Mart","date":"2026-02-01","serial":"PM-1","subtotal_c":12345,"tax_bp":600,"tax_c":741,"total_c":13086,"return_days":20}}}`

User input:
`{"ops-vl-store-receipt-warranty-ocr":{}}`

Output:
`{"handler":"ops-vl-store-receipt-warranty-ocr","input":{"ops-vl-store-receipt-warranty-ocr":{}}}`
