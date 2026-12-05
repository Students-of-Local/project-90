---
name: s0467
description: Review a drawing schedule, cost estimate and code table line by line and return a JSON review result.
---

# Drawing and Estimate Review (Project 90, <= 3B Tier)

The packet has a drawing schedule, a cost estimate sheet and a code minimum table. Reply with ONE JSON object only. No ``` fences, no prose.

## Output Format

{"project": "<name>", "lines": [{"item": "<item>", "qty_status": "match", "extension_status": "correct", "code_status": "conforms", "action": "approve", "corrected_extended": 0.00}], "stated_total_status": "correct", "corrected_total": 0.00, "lines_needing_action": 0, "decision": "approved"}

One entry in "lines" per estimate line, in the same order as the estimate. Copy `project` and each `item` character for character, keeping capital letters (example: `Harbor Supply Co Dock Lighting`).

## Steps

1. Per line, collect 6 numbers: drawing qty, estimate qty, unit cost, estimate extended amount, drawing rating (amps shown on the drawing), code minimum rating (amps). Also collect the stated estimate total.
2. Remove commas and $ from numbers, keeping every digit: `2,226.00` becomes `2226.00`, `12,400` becomes `12400`.
3. qty_status: `match` if drawing qty equals estimate qty exactly. Otherwise `mismatch`.
4. extension_status: compute estimate qty x unit cost, rounded to cents. `correct` if it equals the estimate extended amount. Otherwise `incorrect`.
5. code_status: `conforms` if drawing rating is greater than OR EQUAL to the code minimum. `violates` only if the drawing rating is lower than the code minimum. Equal conforms.
6. action (decide from steps 3-5):
   - estimate is fine when qty_status is `match` AND extension_status is `correct`.
   - estimate fine and `conforms`: `approve`.
   - estimate NOT fine and `conforms`: `correct_estimate`.
   - estimate fine and `violates`: `revise_drawing`.
   - estimate NOT fine and `violates`: `correct_both`.
7. corrected_extended: drawing qty x unit cost, rounded to cents. Always the drawing qty, even when the line is approved.
8. stated_total_status: add up all the estimate extended amounts exactly as written (not the corrected ones). `correct` if the sum equals the stated total. Otherwise `incorrect`.
9. corrected_total: the sum of all corrected_extended values.
10. lines_needing_action: the number of lines whose action is not `approve`.
11. decision: `approved` only if lines_needing_action is 0 AND stated_total_status is `correct`. Otherwise `returned`.

## Traps (Do Not Do These)

- Do not use the estimate qty for corrected_extended. Use the drawing qty.
- Do not call equal ratings a violation.
- Do not skip, add or reorder lines.
- Do not write numbers as strings. Do not add fields or comments.
- Do not wrap the output in ``` fences.

## Example

Input (summary of the packet):
Project: Harbor Supply Co Dock Lighting
Drawing schedule: LED high-bay fixture qty 12, rated 20 A. Feeder conduit 2 in EMT 240 ft, conductor 60 A.
Estimate: LED high-bay fixture 12 @ 185.50 = 2,226.00. Feeder conduit 2 in EMT 250 @ 8.40 = 2,100.00. Total 4,326.00.
Code table minimum: fixture circuit 20 A, feeder 70 A.

Work: Line 1: qty match, 12 x 185.50 = 2226.00 correct, 20 >= 20 conforms, approve, corrected 2226.00. Line 2: 240 vs 250 mismatch, 250 x 8.40 = 2100.00 correct, 60 < 70 violates, estimate not fine and violates gives correct_both, corrected 240 x 8.40 = 2016.00. Sum as written 4326.00 equals the total, so correct. Corrected total 4242.00. One line needs action, so returned.

Output:
{"project": "Harbor Supply Co Dock Lighting", "lines": [{"item": "LED high-bay fixture", "qty_status": "match", "extension_status": "correct", "code_status": "conforms", "action": "approve", "corrected_extended": 2226.0}, {"item": "Feeder conduit 2 in EMT", "qty_status": "mismatch", "extension_status": "correct", "code_status": "violates", "action": "correct_both", "corrected_extended": 2016.0}], "stated_total_status": "correct", "corrected_total": 4242.0, "lines_needing_action": 1, "decision": "returned"}
