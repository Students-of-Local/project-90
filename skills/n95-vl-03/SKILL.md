---
name: n95-vl-03
description: Extract structured JSON fields from 13 flatbed-scanned visual document types (chemical label, handwritten gradebook, handwritten check register, baggage tag, ICAO MRZ, Gantt chart, paystub YTD, restaurant receipt, parking ticket, Form W-2, connector pinout, schematic BOM, handwritten vaccine card) or refuse unreadable scans.
---

# N95 VL 03

Look at the attached document image and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script validates and computes the final result from your JSON.

## Unreadable Scan Rule

If the image is heavily blurred, washed out by glare, or scribbled over/occluded so required values cannot be read reliably, output EXACTLY:
`{"workflow":"unreadable-image","fields":{}}`
Never guess or invent numbers from an unreadable scan.

## Document Header to `workflow` and `fields` Schema

| Document Type | `workflow` | Required `fields` |
| --- | --- | --- |
| Chemical / Reagent Label | `chemical-bottle-label-ocr` | `name` (str), `cas` (str), `lot` (str), `exp_yr` (int) |
| Gradebook Sheet / Log | `gradebook-sheet-ocr` | `student` (str), `s1` (int), `s2` (int), `s3` (int), `avg` (int) |
| Checkbook Register | `multimodal-check-register-ocr` | `prev_c` (usd), `debit_c` (usd), `credit_c` (usd), `bal_c` (usd) |
| Airline Baggage Tag | `ops-vl-airline-baggage-tag-ocr` | `tag10` (str), `route` (str), `wt_kg` (int), `limit_kg` (int) |
| Travel Document MRZ | `ops-vl-driver-license-mrz-check` | `dob6` (str), `dob_cd` (int), `exp6` (str), `exp_cd` (int) |
| Project Gantt Timeline | `ops-vl-gantt-screenshot-csv-ocr` | `task` (str), `start_day` (int), `end_day` (int), `span_days` (int) |
| Paystub / Earnings Statement | `ops-vl-paycheck-ytd-delta-ocr` | `bucket` (str), `prior_c` (usd), `curr_c` (usd), `new_c` (usd) |
| Restaurant / Cafe Receipt | `ops-vl-receipt-tax-tip-reconcile` | `sub_c` (usd), `tax_c` (usd), `tip_c` (usd), `total_c` (usd) |
| Parking Garage Receipt | `ops-vl-toll-parking-receipt-ocr` | `in_min` (int), `out_min` (int), `fee_c` (usd), `tax_c` (usd), `total_c` (usd) |
| Form W-2 Wage Statement | `ops-vl-w2-box-crosswalk-audit` | `box3_c` (usd), `box4_c` (usd), `box5_c` (usd), `box6_c` (usd) |
| Connector Harness Pinout | `ops-vl-wiring-harness-pinout-qa` | `pin` (int), `signal` (str), `color` (str), `awg` (int) |
| PCB Schematic BOM | `schematic-bom-ocr` | `desig` (str), `value` (str), `pkg` (str) |
| Immunization Record Card | `vaccine-record-ocr` | `vax` (str), `dose` (int), `lot` (str), `year` (int) |
| Heavily blurred / glare / occluded | `unreadable-image` | `{}` (empty object) |

## Extraction Rules

1. For dollar amounts (`prev_c`, `debit_c`, `credit_c`, `bal_c`, `prior_c`, `curr_c`, `new_c`, `sub_c`, `tax_c`, `tip_c`, `total_c`, `fee_c`, `box3_c`, `box4_c`, `box5_c`, `box6_c`), copy the exact printed dollar string (e.g. `"$450.00"`, `"$4,550.00"`, `"$3.20"`). The script converts dollars to exact cents.
2. For parking tickets, copy the printed minute integer inside parentheses (e.g. `08:00 (480 min)` -> `480`).
3. For Gantt charts, copy only the task ID code (e.g. `T-14`). For paystubs, `bucket` is the row cell value (`GROSS`, `401K`), NOT the document title.
4. For unreadable scans (blurred, glared, or ink-scribbled over the data values), output `{"workflow":"unreadable-image","fields":{}}` even if the title is visible.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown fences.
