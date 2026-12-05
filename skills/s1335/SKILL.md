---
name: s1335
description: Keep records of audiovisual work orders and their test and maintenance reports as a structured record list.
---

# Keep Records of Work Orders and Test and Maintenance Reports (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with key `records`. `records` lists every work order from the input, in input order. Each record has: `order_number`, `site`, `equipment`, `opened_on`, `status`, `technician`, `reports`. Each entry of `reports` has: `report_type`, `report_date`, `result`, `reading`.

No markdown fences. No extra prose.

## Steps

1. Find every work order block in the input. Keep input order.
2. For each work order, copy `order_number`, `site`, `equipment`, `technician` exactly as written, with original capitalization.
3. Convert `opened_on` to `YYYY-MM-DD`.
4. Set `status`: `closed` if the status cue says closed or completed; `in_progress` if it says in progress; otherwise `open`.
5. For each report attached to the work order, in input order:
   - `report_type` is `test` for a test report, `maintenance` for a maintenance report.
   - `report_date` is written `YYYY-MM-DD`.
   - `result`: `pass` if the result says pass or passed; `fail` if it says fail or failed; `not_applicable` if it says n/a or not applicable.
   - `reading` is the measured number as a plain number, with no units and no thousands separators. Keep every digit: `1,250` becomes `1250`.
6. If a work order has no reports, output `"reports": []`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names, sites or equipment (`Harbor Hall A` stays `Harbor Hall A`).
- Do not drop digits when removing commas: `233,000` becomes `233000`.
- `result` value `pass` holds only when the input says pass or passed, not when it merely says the reading is in range.
- Do not invent reports or work orders that are not in the input.

## Examples

### Example 1
Input:
Work order WO-40217, site Harbor Hall A, equipment Projector PX-220, opened 3 February 2026, status: closed, technician Dana Okafor.
Test report dated 4 February 2026, result: pass, reading 48.5.

Output:
{"records": [{"order_number": "WO-40217", "site": "Harbor Hall A", "equipment": "Projector PX-220", "opened_on": "2026-02-03", "status": "closed", "technician": "Dana Okafor", "reports": [{"report_type": "test", "report_date": "2026-02-04", "result": "pass", "reading": 48.5}]}]}

### Example 2
Input:
Work order WO-40231, site Cedar Annex, equipment Mixer MX-9, opened 10 February 2026, status: in progress, technician Priya Raman. No reports yet.

Output:
{"records": [{"order_number": "WO-40231", "site": "Cedar Annex", "equipment": "Mixer MX-9", "opened_on": "2026-02-10", "status": "in_progress", "technician": "Priya Raman", "reports": []}]}
