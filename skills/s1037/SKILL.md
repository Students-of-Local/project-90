---
name: s1037
description: Merge a master record list with an update batch, keep one group, sort the result and compile a JSON summary of count and total.
---

# Sort, Merge and Compile Record Lists (Project 90, <= 3B Tier)

The input is a records-office request: a MASTER LIST, an UPDATE BATCH, a target group and a sort rule.

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences. No comments. No extra text.

{"rows":[
{"record_id":"D-101","status":"kept","position":4,"final_amount":1250.5},
{"record_id":"D-102","status":"replaced","position":0,"final_amount":0}
],"record_count":4,"total_amount":1835.74}

- One row for EVERY record line, in the order written: master lines first, then update lines. Skipped lines get a row too.
- Copy record_id character for character (capitals, hyphens, digits).
- Numbers: no $ sign, no commas. `1,250.50` becomes `1250.5`. `233,000` becomes `233000` (keep every digit).

## Status words (exact rules, read twice)

First, a line is IN GROUP only if its Group text equals the target group exactly.

- `skipped`: the line is NOT in group.
- `replaced`: an in-group MASTER line whose ID also appears on an in-group UPDATE line. The old master line is dropped.
- `updated`: an in-group UPDATE line whose ID is on an in-group MASTER line. This is the NEW line and it wins. (Not the old one.)
- `added`: an in-group UPDATE line whose ID is on no in-group master line.
- `kept`: an in-group MASTER line with no in-group update line of the same ID.

FINAL LIST = the lines with status kept, updated or added.

## Steps

1. Write down every line: source (master or update), ID, name, group, amount (as plain number).
2. Compare each Group with the target group. Different text means `skipped`.
3. For each remaining line, give its status using the rules above. Match IDs exactly.
4. Take only the FINAL LIST lines and sort them with the sort rule:
   - alphabetical by name: ignore capital letters, compare letter by letter (A before B).
   - largest amount first: the biggest amount is position 1.
   - Tie: the line written first in the document goes first.
5. Give positions 1, 2, 3, ... to the sorted lines. Replaced and skipped lines get position 0.
6. final_amount = the line amount for final-list lines. Replaced and skipped lines get 0.
7. record_count = how many lines are in the final list. total_amount = add all final_amount values (check the sum twice).
8. Output the JSON object only.

## Traps (Do Not Do These)

- Do not drop rows. Replaced and skipped lines still need a row with position 0 and final_amount 0.
- Do not reorder rows to the sorted order. Rows stay in document order; only `position` shows the sort.
- Do not use the old master amount when an update line exists for that ID.
- Do not change a name or ID: `Harbor Supply Co` stays `Harbor Supply Co`.
- Do not count skipped or replaced lines in record_count or total_amount.
- Group names must match exactly: `Billing` is not `Billing Dept`.
- Do not wrap the output in ``` fences.

## Example

Input:
RECORDS OFFICE - FILE REFRESH
Build the list for group: Billing. Sort: alphabetical by name.

MASTER LIST
ID     Name               Group    Amount
D-101  Harbor Supply Co   Billing  $1,250.50
D-102  Amber Print Shop   Billing  300
D-103  Cobalt Freight     Payroll  980
D-104  Delta Tools        Billing  75.25

UPDATE BATCH
D-102  Amber Print Shop   Billing  410
D-105  Birch Hollow Ltd   Billing  99.99
D-103  Cobalt Freight     Payroll  1,000

Work:
- D-101 master Billing: no update -> kept.
- D-102 master Billing: update exists -> replaced.
- D-103 master Payroll -> skipped. D-104 master Billing: no update -> kept.
- D-102 update Billing: ID on master -> updated (410).
- D-105 update Billing: new ID -> added (99.99).
- D-103 update Payroll -> skipped.
- Final list names: Harbor Supply Co, Delta Tools, Amber Print Shop, Birch Hollow Ltd.
- Sorted by name: Amber (1), Birch (2), Delta (3), Harbor (4).
- Total: 1250.5 + 75.25 + 410 + 99.99 = 1835.74. Count 4.

Output:
{"rows":[
{"record_id":"D-101","status":"kept","position":4,"final_amount":1250.5},
{"record_id":"D-102","status":"replaced","position":0,"final_amount":0},
{"record_id":"D-103","status":"skipped","position":0,"final_amount":0},
{"record_id":"D-104","status":"kept","position":3,"final_amount":75.25},
{"record_id":"D-102","status":"updated","position":1,"final_amount":410},
{"record_id":"D-105","status":"added","position":2,"final_amount":99.99},
{"record_id":"D-103","status":"skipped","position":0,"final_amount":0}
],"record_count":4,"total_amount":1835.74}

## Example 2 (amount sort)

Target group Payroll, sort: largest amount first. Master P-7 Linden Office Park Payroll 233,000; master P-8 Maple Court Payroll 18,000.25; update P-9 Quarry Lane Depot Payroll 51,000.
All three are in group: P-7 kept, P-8 kept, P-9 added. Positions: P-7 is 1, P-9 is 2, P-8 is 3. Total 302000.25, count 3.

{"rows":[
{"record_id":"P-7","status":"kept","position":1,"final_amount":233000},
{"record_id":"P-8","status":"kept","position":3,"final_amount":18000.25},
{"record_id":"P-9","status":"added","position":2,"final_amount":51000}
],"record_count":3,"total_amount":302000.25}
