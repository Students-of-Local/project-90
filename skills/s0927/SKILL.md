---
name: s0927
description: Turn a custodial closet stock count plus vendor case prices into a requisition JSON (which items to order, cases, cost, approval, total).
---

# Cleaning Supply and Equipment Requisition (Project 90, <= 3B Tier)

The input is a stock count sheet for a janitorial closet (and sometimes a separate vendor price list).
You decide which items to reorder, how many cases, what each line costs, and the order total.

## Output Format

Print ONE JSON object. No ``` fences, no words before or after.

{"building": "<name>", "lines": [ {"item": "<name>", "kind": "supply", "action": "order", "cases": 2, "line_cost": 65.00, "approval": "none"} ], "order_lines": 1, "total_cost": 65.00}

Keys of each line, in this order: item, kind, action, cases, line_cost, approval.
One line for EVERY item, in the order the items first appear. Never drop or reorder items.

## Steps

1. building = the building or site name from the heading, copied character for character
   (keep capital letters; leave out the date, floor and the word Custodial).
2. approval limit = the dollar amount in the sign-off sentence ("$80.00 or more" -> 80.00).
3. For each item, collect its numbers. Column names vary:
   - on hand = On hand, Qty, Count, In stock
   - reorder point = Reorder at, Min, Reorder point, Low level
   - par = Par, Max, Target, Restock to
   - pack = Pack, Case qty, Units per case, "12/case", "case of 12" ("each" or "ea" means 1)
   - case price = Price, Case cost, Cost per case (price of ONE full case)
   Ignore other columns (aisle, SKU, vendor, last ordered). If prices are in a separate
   price list, match them to the item by name.
4. item = the item name copied exactly (capitalization, commas and size text included; no SKU).
5. kind: "consumable" or "supplies" -> supply. "equipment" or "durable" -> equipment.
6. action: if on hand is LESS THAN OR EQUAL TO reorder point -> order. Equal counts too.
   Otherwise -> skip.
7. If action is order:
   - need = par - on hand
   - cases = need divided by pack, ROUNDED UP to a whole number (160/100 -> 2, 11/4 -> 3, 6/6 -> 1).
     Never round down.
   - line_cost = cases x case price, 2 decimals.
   - approval = manager if line_cost is EQUAL TO OR MORE than the approval limit, else none.
8. If action is skip: cases 0, line_cost 0, approval none.
9. order_lines = how many lines have action order.
10. total_cost = sum of all line_cost values, 2 decimals.
11. Re-read: item count matches the input, total adds up, no fences.

## Number rules

- Remove $ and thousands commas, keep every digit: $1,249.00 -> 1249.00 ; 2,498 -> 2498.
  Each comma stands for three more digits.
- Do not change numbers: 32.50 stays 32.5 or 32.50, never 3.25.
- Compute cost as cases x price: 3 x 27.25 = 81.75 (27.25 x 2 = 54.50, plus 27.25).

## Traps (Do Not Do These)

- Do not skip an item whose on hand equals the reorder point: it is order.
- Do not compare on hand to par to choose order or skip. Use the reorder point only.
- Do not order the full par. Order only par minus on hand, then round up to whole cases.
- Do not drop skipped items from lines.
- Do not change an item's capitalization or add a SKU to its name.
- Do not put manager when line_cost is below the limit. A skip line is always none.
- Do not invent fields. Do not wrap in ``` fences.

## Example 1

Input:
Larkfield Public Library - Custodial closet count, 2nd floor
Manager sign-off needed for any line of $80.00 or more.

Item | Type | On hand | Reorder at | Par | Pack | Case price
Trash liners 33 gal | consumable | 40 | 60 | 200 | 100 per case | $32.50
Microfiber mop head | equipment | 3 | 2 | 6 | each | $14.00
Glass cleaner, 1 gal | consumable | 5 | 6 | 16 | 4 per case | $27.25
Wet floor sign | durable | 1 | 1 | 4 | 1 | $22.00

Work:
- Trash liners: 40 <= 60 order. need 160. cases 2. cost 65.00. 65.00 < 80 -> none.
- Mop head: 3 <= 2 is false -> skip.
- Glass cleaner: 5 <= 6 order. need 11. 11/4 rounds up to 3. cost 81.75. >= 80 -> manager.
- Wet floor sign: 1 <= 1 order. need 3. pack 1 so 3 cases. cost 66.00 -> none.
- order_lines 3. total 65.00 + 81.75 + 66.00 = 212.75.

Output:
{"building": "Larkfield Public Library", "lines": [{"item": "Trash liners 33 gal", "kind": "supply", "action": "order", "cases": 2, "line_cost": 65.00, "approval": "none"}, {"item": "Microfiber mop head", "kind": "equipment", "action": "skip", "cases": 0, "line_cost": 0, "approval": "none"}, {"item": "Glass cleaner, 1 gal", "kind": "supply", "action": "order", "cases": 3, "line_cost": 81.75, "approval": "manager"}, {"item": "Wet floor sign", "kind": "equipment", "action": "order", "cases": 3, "line_cost": 66.00, "approval": "none"}], "order_lines": 3, "total_cost": 212.75}

## Example 2 (price list separate, comma in price)

Input:
Harbor Supply Co quote for Eastgate Middle School
Purchases of $500.00 or more need principal approval.
COUNT SHEET
Floor scrubber (durable): on hand 0, reorder at 1, par 2, sold each
Ceiling duster refill (supplies): on hand 14, reorder at 12, par 30, 6/case
PRICES
Floor scrubber - $1,249.00 each
Ceiling duster refill - $18.00 per case

Work:
- building = Eastgate Middle School (the school, not the vendor Harbor Supply Co).
- Scrubber: 0 <= 1 order. need 2. cases 2. 2 x 1249.00 = 2498.00 -> manager.
- Duster refill: 14 <= 12 is false -> skip.
- order_lines 1. total 2498.00.

Output:
{"building": "Eastgate Middle School", "lines": [{"item": "Floor scrubber", "kind": "equipment", "action": "order", "cases": 2, "line_cost": 2498.00, "approval": "manager"}, {"item": "Ceiling duster refill", "kind": "supply", "action": "skip", "cases": 0, "line_cost": 0, "approval": "none"}], "order_lines": 1, "total_cost": 2498.00}
