---
name: s1139
description: Report how a publication master was sent to a printer from a delivery log entry.
---

# Publication Master Delivery Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"master_title": ..., "printer_name": ..., "method": ..., "date_sent": ..., "confirmed": ...}

No markdown fences. No extra prose.

## Steps

1. Copy master_title exactly as written, with its original capitalization.
2. Copy printer_name exactly as written, with its original capitalization.
3. Set method: "electronic transmission" if the log says transmitted, uploaded, or sent electronically; "hand delivery" if it says delivered by hand or courier; "mail" if it says mailed or sent by mail.
4. Set date_sent as YYYY-MM-DD.
5. Set confirmed to "yes" only if receipt is confirmed; otherwise "no".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names.
- Do not write "yes" for a pending receipt.

## Examples

### Example 1
Input:
Log: Harbor Notes Quarterly master transmitted to Quillon Press Co on 2026-03-14. Receipt confirmed.
Output:
{"master_title": "Harbor Notes Quarterly", "printer_name": "Quillon Press Co", "method": "electronic transmission", "date_sent": "2026-03-14", "confirmed": "yes"}

### Example 2
Input:
Log: Field Atlas master mailed to Brightwater Print on 2026-05-02. No confirmation yet.
Output:
{"master_title": "Field Atlas", "printer_name": "Brightwater Print", "method": "mail", "date_sent": "2026-05-02", "confirmed": "no"}
