---
name: s0194
description: Produce a structured letter-of-thanks plan for a donor gift record.
---

# Write and Send Letters of Thanks to Donors (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"salutation": "<donor name>", "gift_summary": "<summary>", "send_date": "<YYYY-MM-DD>", "delivery_method": "<mail|email>", "signature": {"name": "<sender name>", "title": "<sender title>"}}

No markdown fences. No extra prose.

## Steps

1. Copy the donor name exactly as written, with its original capitalization.
2. Map the designation to gift_summary:
   - general_fund -> "general fund gift received"
   - capital_campaign -> "capital campaign gift received"
   - scholarship -> "scholarship gift received"
   - program -> "program gift received"
3. send_date is the gift date plus 7 days, in YYYY-MM-DD form.
4. delivery_method is "email" when salutation_style is informal, otherwise "mail".
5. Copy the sender name and title exactly.

## Traps (Do Not Do These)

- Do not change the capitalization of the donor or sender name.
- Do not add keys that are not in the output format.
- Do not compute send_date from any date other than the gift date.

## Examples

### Example 1
Input: donor Eleanor Vance, formal; gift 250.0 on 2026-02-14, scholarship; sender Marcus Holt, Development Officer.
Output: {"salutation": "Eleanor Vance", "gift_summary": "scholarship gift received", "send_date": "2026-02-21", "delivery_method": "mail", "signature": {"name": "Marcus Holt", "title": "Development Officer"}}

### Example 2
Input: donor Tomas Reyes, informal; gift 1200.5 on 2026-01-03, general_fund; sender Priya Nandakumar, Major Gifts Manager.
Output: {"salutation": "Tomas Reyes", "gift_summary": "general fund gift received", "send_date": "2026-01-10", "delivery_method": "email", "signature": {"name": "Priya Nandakumar", "title": "Major Gifts Manager"}}
