---
name: s1023
description: Route a customer order for merchandise or materials to the correct fulfillment department and summarize it.
---

# Take Orders and Route to Departments

You only copy facts out of the order. A script (`render.py`) does the arithmetic and builds the final answer, so do NOT add up totals yourself.

## Output Format

Return one JSON object, no prose, no fences, with exactly these keys:

{"customer": "<customer name>", "order_ref": "<order ref>", "department": "<department>", "lines": [{"quantity": <integer>, "unit_price": <number>}]}

## Steps

1. `customer`: the requesting business name. Copy it character for character with its original capitalization, even if it starts a sentence. Example: `Harbor Supply Co`.
2. `order_ref`: the reference such as `PO-44817`. Copy it exactly (letters, dash, digits).
3. `department`: look in the order for ONE of these six category phrases (any capitalization, usually after "Category:"). Match it EXACTLY against this table:

   | Category phrase in the order | department value |
   |---|---|
   | `finished goods` | `merchandise_fulfillment` |
   | `merchandise` | `merchandise_fulfillment` |
   | `retail` | `merchandise_fulfillment` |
   | `materials` | `materials_fulfillment` |
   | `raw stock` | `materials_fulfillment` |
   | `supplies` | `materials_fulfillment` |

   Careful: `finished goods` are products ready to sell, so they are MERCHANDISE (`merchandise_fulfillment`), even though the word "goods" sounds like stock. Only the words `materials`, `raw stock` and `supplies` give `materials_fulfillment`. Never decide from the item names or the customer name, only from the category phrase.
   Output the department value itself (the right-hand column), never the phrase.
4. `lines`: one object per item line, in order of appearance, even if two lines have the same item name. Each object has:
   - `quantity`: the whole number of units (the number after `qty` or before `units`).
   - `unit_price`: the price per unit in dollars, without the `$` sign, keeping all decimals (`$17.29` -> `17.29`).
   Do not multiply. Do not add. Do not output a total or a line count.
5. Thousands separators: remove every comma and keep every digit. `233,000` becomes `233000`; `1,250,000` becomes `1250000`; `$1,250.50` becomes `1250.5`. Never write a comma inside a number.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the customer name or the order reference.
- Do not skip a line item or merge two lines.
- Do not put the quantity in `unit_price` or the price in `quantity`.
- Do not send `finished goods`, `merchandise` or `retail` requests to `materials_fulfillment`.
- Do not send materials/raw stock/supplies requests to `merchandise_fulfillment`.
- Do not copy the Note sentence (for example "please fill promptly") into any field.

## Example 1

Input:
Please route this request for Harbor Supply Co. Reference PO-44817. Category: supplies.
- Copper wire 12 gauge: 40 units at $3.50 each
- Steel bracket: qty 12 at $2.25 each
Note: please fill promptly.

Output:
{"customer": "Harbor Supply Co", "order_ref": "PO-44817", "department": "materials_fulfillment", "lines": [{"quantity": 40, "unit_price": 3.5}, {"quantity": 12, "unit_price": 2.25}]}

## Example 2 (finished goods, thousands separators)

Input:
Order request from Cedar Outfitters, reference PO-90210. Category: Finished Goods.
- Wool scarf: qty 8 at $14.25 each
- Rain poncho: 233,000 units at $1,009.99 each

Output:
{"customer": "Cedar Outfitters", "order_ref": "PO-90210", "department": "merchandise_fulfillment", "lines": [{"quantity": 8, "unit_price": 14.25}, {"quantity": 233000, "unit_price": 1009.99}]}

If the script replies with a `FIX:` line, correct the reply as it says and answer again with the JSON object only.
