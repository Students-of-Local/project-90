---
name: n95-vl-04
description: Extract structured JSON fields from 13 realistic document scans (breaker panels, thermal grocery receipts, shipping scales, auction lots, 5-dial electric meters, handwritten cycle counts, PCB silkscreens, split checks, paginated UI tables, water strips, org charts, code screenshots, VIN decals) and refuse unreadable/scribbled scans.
---

# N95 VL 04 (Realistic Scans & Handwriting OCR)

Read the attached image directly and output ONLY one compact JSON object:
`{"workflow":"<slug>","fields":{...}}`
If the image is heavily blurred, glare-washed, blank, or scribbled over / illegible, output:
`{"workflow":"unreadable-image","fields":{}}`

## Visual Document to `workflow` & `fields`

| Document Type / Header | `workflow` | Required `fields` (exact types) |
| --- | --- | --- |
| Breaker Panel / Load Center Schedule | `circuit-breaker-panel-ocr` | `slot`:int, `poles`:int, `amps`:int, `load`:str |
| Grocery Thermal Receipt (`ITEM`, `NET WT`, `SALES TAX`, `TOTAL`) | `grocery-receipt-unit-price` | `item`:str, `price`:str, `oz`:int, `tax`:str, `total`:str |
| Shipping Scale LCD + UPC-12 Label | `multimodal-shipping-scale-ocr` | `weight_oz`:int, `unit`:str, `track12`:str |
| Auction Catalog Lot (`LOT #`, Low/High Estimate) | `ops-vl-auction-catalog-lot-ocr` | `lot`:int, `low`:str, `high`:str |
| 5-Dial Electric Meter (`Previous`/`Current`/`Usage kWh`) | `ops-vl-electrical-meter-kwh-ocr` | `prev_dial`:int, `curr_dial`:int, `usage`:int |
| Handwritten Warehouse Cycle Count / Clipboard | `ops-vl-handwritten-inventory-ocr` | `sku`:str, `counted`:int, `expected`:int |
| PCB Silkscreen Audit (`Board ID`, `Silkscreen Parts`, `BOM`) | `ops-vl-pcb-silkscreen-ocr-bom` | `board`:str, `silk_cnt`:int, `bom_cnt`:int |
| Dining Check w/ Handwritten `TIP` & `SPLIT DINERS` | `ops-vl-restaurant-split-check-ocr` | `sub`:str, `tax`:str, `tip`:str, `diners`:int |
| Paginated Table Audit (`Page 1`, `Page 2`, `Overlap`, `Footer`) | `ops-vl-ui-table-pagination-ocr` | `p1_rows`:int, `p2_rows`:int, `overlap`:int, `footer`:int |
| Pool/Aquarium Water Test Strip (`pH x10`, `Cl`, `Hardness`) | `ops-vl-water-test-strip-color-ocr` | `ph_x10`:int, `cl_ppm`:int, `hard_ppm`:int |
| Org Chart Diagram (`PARENT -> CHILD`, `LEVEL`) | `org-diagram-to-csv` | `parent`:str, `child`:str, `level`:int |
| Code Editor Screenshot (`Language`, `Function`, `Open (`, `Close )`) | `screenshot-code-extract` | `lang`:str, `func`:str, `open_p`:int, `close_p`:int |
| Vehicle Tire & Loading / VIN Placard (`17-char VIN`, `PSI`) | `vin-door-sticker-ocr` | `vin17`:str, `front_psi`:int, `rear_psi`:int |
| Blurred / Glare / Blank / Ink-Scribbled Unreadable Scan | `unreadable-image` | `{}` (empty object) |

## Extraction Rules

1. Copy dollar amounts verbatim as JSON strings (e.g. `"$4.80"`, `"$100.00"`, `"$0.40"`). Do NOT multiply or convert to cents — the script converts them automatically.
2. Emit all integer fields as bare JSON numbers with NO quotes (never `"20"`).
3. On handwritten sheets, ignore crossed-out typos and read the clean final number.
4. For `ops-vl-water-test-strip-color-ocr`, read `ph_x10` as integer `pH * 10` (e.g. `7.4` -> `74`, `6.8` -> `68`).
5. Never invent or guess obscured values. If critical text is blurred, glared out, blank, or scribbled over, output `{"workflow":"unreadable-image","fields":{}}`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown fences.
