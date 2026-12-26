---
name: n95-vl-05
description: Read 13 realistic flatbed-scanned finance, tax, medical, check, wiring, meter, ER, paystub, rack, and W-2 images (including messy handwriting) or refuse unreadable scans via LFM3-VL-2B.
---

# N95 VL 05

Inspect the attached document image and output ONLY one compact single-line JSON object:
`{"workflow":"<slug>","fields":{...}}`
Do NOT compute sums or checks. An audited script computes and verifies the final JSON from your extraction.

| Visual Document Type | `workflow` | Exact `fields` |
| --- | --- | --- |
| `Form 1099` Copy B (TIN, tax year, Box 1) | `form-1099-photo-extract` | `form_type`, `tin`, `tax_yr` (int), `box1` (exact `$` string) |
| `HEALTH / BENEFITS ID CARD` (Member, RxBIN, RxPCN, Copay) | `insurance-card-ocr` | `member`, `rxbin`, `rxpcn`, `copay` (exact `$` string) |
| `WIRING HARNESS PINOUT DIAGRAM` (From/To pin, color, AWG) | `multimodal-wiring-diagram-bom` | `from_pin`, `to_pin`, `color`, `awg` (int) |
| `COMMERCIAL BANK CHECK` (MICR routing9, num & words amt) | `ops-vl-bank-check-micr-routing` | `routing9` (9 digits, no spaces), `num_amt` (exact `$` string), `words_amt` (exact `$` string) |
| `TRAVEL FX RECEIPT` (local charge, FX rate x100, USD post) | `ops-vl-expense-receipt-fx-pair` | `local_amt` (exact string), `fx_x100` (int, rate×100), `usd_amt` (exact `$` string) |
| `INSURANCE POLICY DECLARATIONS` (Policy #, Cov A/B, Total) | `ops-vl-insurance-policy-dec-ocr` | `policy`, `cov_a` (`$` string), `cov_b` (`$` string), `total` (`$` string) |
| `MEDICATION ADMINISTRATION RECORD` (Med, mg, X count, freq) | `ops-vl-pharmacy-mar-chart-ocr` | `med`, `mg` (int), `checked` (int), `freq` (int) |
| `AP INVOICE vs PURCHASE ORDER MATCH` (PO #, inv, po) | `ops-vl-scanned-invoice-po-match` | `po`, `inv_amt` (`$` string), `po_amt` (`$` string) |
| `UTILITY METER STATEMENT` (Prior, Current, Billing Days) | `ops-vl-utility-meter-ocr-bounds` | `prev_r` (int), `curr_r` (int), `bill_days` (int) |
| `ER SCHEMA SKETCH` whiteboard (Table, PK, FK ref table) | `ops-vl-whiteboard-er-schema-sql` | `tbl`, `pk`, `fk_tbl` (table name only, no `_id`) |
| `EARNINGS & PAYSTUB STATEMENT` (Gross, Tax, Ded, Net) | `paystub-photo-reconcile` | `gross` (`$` string), `tax` (`$` string), `ded` (`$` string), `net` (`$` string) |
| `SERVER RACK PATCH PANEL` (U Start, U End, Port Label) | `server-rack-port-ocr` | `u_start` (int), `u_end` (int), `port` (label only) |
| `Form W-2` Wage & Tax Statement (EIN, Box 1, 3, 4) | `w2-photo-extract` | `ein`, `box1` (`$` string), `box3` (`$` string), `box4` (`$` string) |
| Blurred / glare / ink-scribbled / illegible scan | `unreadable-image` | `{}` (empty object - NEVER guess!) |

## Rules

1. If text/numbers are heavily blurred, glared out, scribbled over, occluded, or illegible, output `{"workflow":"unreadable-image","fields":{}}`. NEVER invent or guess numbers.
2. Copy EVERY currency amount verbatim as a JSON string (e.g. `"$1,250.00"`, `"EUR 100.00"`). Do NOT convert dollars to cents yourself: the audited script parses exact cents deterministically! Convert FX rate (`1.10`) to integer `fx_x100` (`110`).
3. Copy strings verbatim (EIN/TIN with `-`, 9-digit MICR routing, 6-digit RxBIN, table/column names lowercase as drawn, port/PO/policy IDs uppercase).
4. Bare integers ONLY (no quotes around numbers). Minified JSON only, no markdown or prose.
