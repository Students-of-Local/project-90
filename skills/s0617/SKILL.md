---
name: s0617
description: Compile circulation, materials and equipment records from a library activity log into a maintenance record summary.
---

# Library Records Compilation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"branch": <string>, "checkouts": <integer>, "returns": <integer>, "overdue_items": <integer>, "items_in_repair": <integer>, "equipment_loans": <integer>, "status": <"open" or "closed">}
No markdown fences. No extra prose.

## Steps

1. Read the log header. Copy the branch name exactly, keeping its original capitalization (for example `Harbor Branch`).
2. Count checkout transactions (lines marked CHECKOUT). Write the count as an integer.
3. Count return transactions (lines marked RETURN).
4. Count items marked OVERDUE.
5. Count materials marked IN REPAIR.
6. Count equipment loans (lines marked EQUIPMENT LOAN).
7. Read the status line. Use exactly `open` or `closed`.
8. Check every field: integers have no commas and no decimal point.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the branch name's capitalization.
- Do not add keys that are not listed.
- Do not write counts as strings.

## Examples

### Example 1
Input:
Branch: Harbor Branch
Status: open
CHECKOUT 1042 | CHECKOUT 1043 | RETURN 1040 | OVERDUE 1011 | IN REPAIR 0007 | EQUIPMENT LOAN 3
Output:
{"branch": "Harbor Branch", "checkouts": 2, "returns": 1, "overdue_items": 1, "items_in_repair": 1, "equipment_loans": 1, "status": "open"}
