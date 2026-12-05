---
name: s1325
description: Verify a telecom equipment database extract against a technician field audit and output one JSON verdict per record.
---

# Database Verification (Project 90, <= 3B Tier)

The input is a site worksheet. It has a DATABASE extract (what the computer system says) and a FIELD audit (what the technician found). Rows are matched by asset tag. Your job: compare each database row with its field row.

## Output Format

Reply with ONE JSON object. No ``` fences. No extra words.

{"site": "<site name>", "results": [{"asset_tag": "<tag>", "verdict": "<verdict>"}], "mismatch_count": <integer>, "overall": "<overall>"}

- site: copy the site name exactly (keep capital letters).
- results: one entry per database row, in the order the database lists them.
- asset_tag: copy exactly, for example AT-40817.

## Steps

1. Copy the site name from the worksheet header.
2. Take the first database row. Copy its asset tag.
3. Find the field row with the same asset tag.
4. If the field status is Not Found: verdict is `not_found`. Stop for this row.
5. Otherwise make three comparisons:
   - Serial: database serial and field serial must be the SAME characters, every letter, digit and hyphen. A capital letter versus a lowercase letter counts as different. One changed or swapped digit counts as different.
   - Port: database port and field port must be the SAME characters.
   - Status: the status words must be the same word (Active, Spare, Retired). Ignore capital versus lowercase here only.
6. Count how many of the three differ, and pick the verdict:
   - 0 differ: `verified`
   - only serial differs: `serial_mismatch`
   - only port differs: `port_mismatch`
   - only status differs: `status_mismatch`
   - 2 or 3 differ: `multiple_mismatch`
7. Repeat steps 2-6 for every database row.
8. mismatch_count = the number of results whose verdict is NOT `verified` (`not_found` counts as a mismatch). Count them one by one.
9. overall = `all_verified` if mismatch_count is 0, otherwise `corrections_needed`.

The words in a verdict mean exactly the rule above. For example `status_mismatch` means ONLY the status differs and serial and port are identical.

## Traps (Do Not Do These)

- Do not skip rows. The results list must have as many entries as there are database rows.
- Do not reorder rows. Use database order.
- Do not fix or guess a serial. Copy and compare it as written.
- Do not call two serials equal because they look similar (SN-8800-C is not SN-8080-C).
- Do not compare serial or port with the status; compare like with like.
- Do not write a verdict outside the six listed. Do not add other keys.
- mismatch_count is a number, not text.

## Example

Input:
Site Equipment Verification Worksheet
Site: Marlow Street Exchange
DATABASE extract (asset | serial | port | status)
AT-40817 | SN-7731-A | Shelf 2/Slot 4 | Active
AT-40818 | SN-7732-A | Shelf 2/Slot 5 | Spare
AT-40819 | SN-8800-C | Shelf 3/Slot 1 | Active
AT-40820 | SN-5150-B | Shelf 3/Slot 2 | Retired
FIELD audit (asset | serial read | port found | status seen)
AT-40817 | SN-7731-A | Shelf 2/Slot 4 | Active
AT-40818 | SN-7732-A | Shelf 2/Slot 6 | Spare
AT-40819 | SN-8080-C | Shelf 3/Slot 3 | Active
AT-40820 | - | - | Not Found

Reasoning:
- AT-40817: all three equal, verified.
- AT-40818: only the port differs (Slot 5 vs Slot 6), port_mismatch.
- AT-40819: serial differs and port differs, two differ, multiple_mismatch.
- AT-40820: Not Found, not_found.
- 3 records are not verified, so mismatch_count is 3 and overall is corrections_needed.

Output:
{"site": "Marlow Street Exchange", "results": [{"asset_tag": "AT-40817", "verdict": "verified"}, {"asset_tag": "AT-40818", "verdict": "port_mismatch"}, {"asset_tag": "AT-40819", "verdict": "multiple_mismatch"}, {"asset_tag": "AT-40820", "verdict": "not_found"}], "mismatch_count": 3, "overall": "corrections_needed"}

## Example 2 (all good)

Site: Harbor Supply Co Annex. One database row AT-10002 | ZX-440917 | Rack 1/Port 12 | Active. Field row AT-10002 | ZX-440917 | Rack 1/Port 12 | Active.

Output:
{"site": "Harbor Supply Co Annex", "results": [{"asset_tag": "AT-10002", "verdict": "verified"}], "mismatch_count": 0, "overall": "all_verified"}
