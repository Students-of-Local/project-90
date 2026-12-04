---
name: s1319
description: Complete a repair bill and shop record from a repair packet: extract the facts, a script computes labor, parts, expenses, tax, grand total, and status.
---

# Complete Repair Bills and Shop Records

You only COPY facts from the packet. You do NOT add, multiply or round anything: a script (render.py) does all the arithmetic after you answer.

## Output Format

Return one JSON object and nothing else (no markdown fences, no comments, no extra keys):

{"record_id": "...", "customer": "...", "status": "billable", "labor_rate": 0.0, "labor_minutes": 0, "parts": [{"unit_price": 0.0, "quantity": 1}], "expenses": [0.0], "tax_rate_percent": 0.0}

Do NOT output labor_hours, labor_total, parts_total, expense_total, tax_total or grand_total.

## Steps

1. `record_id`: the repair order number exactly as printed (for example `RO-40213`).
2. `customer`: the customer name character for character, with its original capitalization (for example `Harbor Supply Co`, `Pine Ridge Schools`). No titles, no extra words.
3. `status`: choose the one value whose cue appears in the packet:
   - `billable` when the packet says "billable" or "customer pays"
   - `warranty` when it says "warranty" or "under warranty"
   - `disputed` when it says "disputed" or "under dispute"
4. `labor_rate`: the hourly rate in dollars as a number (`$85.00 per hour` -> 85.0).
5. `labor_minutes`: the TOTAL labor minutes as an integer. Use the printed total/sum ("sum 255", "total 270 min", "logged 105 minutes total"). Do not convert to hours.
6. `parts`: one object per part line, in the order printed: `unit_price` (dollars) and `quantity`. Two lines with the same part name stay two separate objects. Do NOT multiply them. Do not include the part name.
7. `expenses`: a list with every expense amount (courier fee, parking, ...). If the packet says none, use `[]`.
8. `tax_rate_percent`: the percent number as written (`9.5 percent` -> 9.5, `5%` -> 5, `11%` -> 11). Never turn it into 0.095.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not compute totals; never output any total field.
- Keep every digit of amounts: `1,250` becomes 1250 (one comma = three more digits), `233,000` becomes 233000.
- Do not merge part lines and do not skip a part line. Do not put the quantity into the price.
- Expenses go in `expenses` only; do not add them to parts.
- `status` is exactly one of billable, warranty, disputed.
- Copy names with their original capitalization.

## Worked Example

Packet:
"Repair order RO-40213 for Harbor Supply Co. Status: billable. Labor rate $85.00/hr. Time card: tech entry 90 min (total 90 min). Parts: Toner drum unit $42.50 qty 2. Expenses: Courier fee $12.00, Parking $7.25. Sales tax 8%."

Your reply:
{"record_id": "RO-40213", "customer": "Harbor Supply Co", "status": "billable", "labor_rate": 85.0, "labor_minutes": 90, "parts": [{"unit_price": 42.5, "quantity": 2}], "expenses": [12.0, 7.25], "tax_rate_percent": 8.0}

The script then prints the final bill (tax is charged on labor + parts only):
{"record_id": "RO-40213", "customer": "Harbor Supply Co", "labor_hours": 1.5, "labor_total": 127.5, "parts_total": 85.0, "expense_total": 19.25, "tax_total": 17.0, "grand_total": 248.75, "status": "billable"}

If the script prints a FIX: line, correct your reply as it says and answer again.
