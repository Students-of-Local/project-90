---
name: s0390
description: Read a mechanical drawing's title block and feature table plus an inspection report, and output a JSON verdict per feature (deviation, status) with a disposition.
---

# Drawing vs Inspection Report (Project 90, <= 3B Tier)

The input has two parts: (1) a drawing with a title block and a feature table (nominal, tolerance, class); (2) a computer-generated inspection report with measured values per feature ID. You judge each feature.

## Output Format

Reply with ONE JSON object. No ``` fences. No extra words.

{"part_number": "...", "revision": "...", "report_no": "...", "units": "mm",
 "features": [{"id": "...", "criticality": "critical", "deviation": 0.0, "status": "in_tolerance"}],
 "out_of_tolerance_count": 0, "critical_out_count": 0, "disposition": "accept"}

## Steps

1. Copy `part_number` from the title block, character for character (same capitals, dashes). No "P/N" label.
2. Copy `revision` (no word "REV"). Copy `report_no` from the report header, exactly.
3. `units`: "mm" if the drawing says mm or millimeters. "in" if it says INCHES or inches.
4. One entry in `features` for each row of the DRAWING feature table, in the drawing table's order (the report may be in another order; match rows by feature ID).
   - `id`: copy exactly.
   - `criticality`: CRITICAL -> "critical". MINOR -> "minor".
   - nominal: the drawing's nominal value. measured: the value in the report for the same ID.
   - Tolerance: `+a/-b` means plus = a, minus = b. `±a` means plus = a and minus = a. `+0.10/-0.00` means plus 0.10, minus 0.
   - upper limit = nominal + plus. lower limit = nominal - minus.
   - `deviation` = measured - nominal. Keep the sign (negative if measured is smaller). Round to 4 decimals.
   - `status` (exact rules):
     - "over_limit": measured is GREATER than the upper limit.
     - "under_limit": measured is LESS than the lower limit.
     - "in_tolerance": everything else. Measured equal to a limit is still "in_tolerance".
5. `out_of_tolerance_count` = number of features whose status is not "in_tolerance".
6. `critical_out_count` = number of those features that are "critical".
7. `disposition` (labels are special, follow the rule):
   - "reject": critical_out_count is 1 or more.
   - else "review": out_of_tolerance_count is 1 or more (only minor features are out).
   - else "accept": no feature is out.
8. Numbers are plain decimals. Remove thousands commas: 1,250.5 becomes 1250.5.

## Traps (Do Not Do These)

- Do not use a nominal or tolerance from the report; they come from the drawing table. Measured values come only from the report.
- Do not put units or the symbol Ø in numbers.
- Do not write numbers as strings ("0.04" is wrong, 0.04 is right).
- Do not change the case of IDs or part numbers. Do not skip a feature.
- A measured value equal to a limit is NOT out of tolerance.

## Example

Input:
DRAWING BRK-4471-02   REV C   UNITS: mm   Supplier: Harbor Supply Co
Material: 6061-T6 bar
ID | Feature | Nominal | Tolerance | Class
D1 | Bore Ø | 25.00 | +0.03/-0.00 | CRITICAL
L2 | Overall length | 80.00 | ±0.10 | MINOR
H3 | Hole spacing | 40.00 | ±0.15 | MINOR

INSPECTION REPORT CMM-20931 (auto-generated)
H3  40.15  OK
D1  25.04  FLAG
L2  79.93  OK

Work:
- D1: upper limit 25.03. Measured 25.04 is greater, so over_limit. deviation 0.04.
- L2: limits 79.90 to 80.10. 79.93 is inside, in_tolerance. deviation -0.07.
- H3: limits 39.85 to 40.15. 40.15 equals the upper limit, in_tolerance. deviation 0.15.
- out count 1, critical out count 1, so disposition "reject".

Output:
{"part_number": "BRK-4471-02", "revision": "C", "report_no": "CMM-20931", "units": "mm",
 "features": [
  {"id": "D1", "criticality": "critical", "deviation": 0.04, "status": "over_limit"},
  {"id": "L2", "criticality": "minor", "deviation": -0.07, "status": "in_tolerance"},
  {"id": "H3", "criticality": "minor", "deviation": 0.15, "status": "in_tolerance"}],
 "out_of_tolerance_count": 1, "critical_out_count": 1, "disposition": "reject"}
