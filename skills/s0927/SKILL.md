---
name: s0927
description: Turn a janitorial stock and equipment count sheet into a JSON requisition (order or hold per item, cases, cost, approval flag).
---

# Requisition Cleaning Supplies and Equipment (Project 90, <= 3B Tier)

Input: a custodial stock / equipment count sheet for one site. Each line has an item, its kind (supply or equipment), counts, par level, case size and case price. The sheet also gives an approval limit in dollars.
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"site":"<site name>","items":[{"item":"<name>","decision":"order","priority":"urgent","packs":0,"units":0,"line_cost":0.0}],"total_cost":0.0,"approval":"no_approval"}

- `items` has one entry per sheet line, in the same order as the sheet. Never skip, add or reorder lines.
- Copy `site` and each `item` name character for character (keep capital letters, slashes, digits).
- `decision`: only `order` or `hold`.
- `priority`: only `urgent`, `routine` or `none`.
- `approval`: only `needs_approval` or `no_approval`.
- `packs` and `units` are whole numbers. `line_cost` and `total_cost` are numbers with 2 decimals, no $ sign.
- Remove thousands commas from numbers, keep every digit: `1,250.00` becomes `1250.00`.

## Field names on the sheet

- on_hand = On hand / Count / Counted
- damaged = Damaged / Broken / Out of service / Leaking
- on_order = On order / Open PO / Incoming
- par = Par / Par level / Max / Target
- reorder point = Reorder point / Min / Minimum
- pack_size = Case of / Pack / Units per case
- case_price = Case price / Price per case / Cost per case
- limit = Approval limit / Supervisor approval above

## Steps (do them for every line, in order)

1. usable = on_hand - damaged (never below 0).
2. net = usable + on_order.
3. Should this line be ordered?
   - kind supply: yes when net <= reorder point (equal counts as yes).
   - kind equipment: yes when net < par. Ignore the reorder point for equipment.
   - If not, decision = `hold`, priority = `none`, packs = 0, units = 0, line_cost = 0.00. Stop for this line.
4. If yes: need = par - net. packs = need divided by pack_size, ROUNDED UP to a whole number (19 / 6 = 3.17, so 4 packs).
5. If packs comes out 0, treat the line as `hold` (step 3 hold values).
6. units = packs x pack_size. line_cost = packs x case_price (2 decimals).
7. priority for an order line: `urgent` when usable is 0, otherwise `routine`.
8. total_cost = sum of all line_cost values (2 decimals).
9. approval = `needs_approval` ONLY when total_cost is strictly greater than the approval limit. If total_cost equals the limit or is lower, it is `no_approval`.

## Traps (Do Not Do These)

- Do not round packs down or to nearest; always up.
- Do not use on_hand alone: subtract damaged first, then add on_order.
- Do not use the reorder point for equipment.
- Do not count on_order units as missing; they reduce the need.
- Do not order exactly `need` units; order whole cases.
- Do not wrap the output in ``` fences. Do not add fields or comments.
- `urgent` is only about usable being 0, not about how big the order is.

## Example

Input:
NORTHGATE Middle School - Custodial closet count, week 14
Approval limit: $500.00 (supervisor sign-off above this)
Item | Type | On hand | Damaged | On order | Par | Min | Case of | Case price
Floor Cleaner Concentrate | supply | 6 | 1 | 0 | 24 | 10 | 6 | 38.50
Mop Heads | supply | 14 | 0 | 0 | 20 | 8 | 12 | 27.00
Wet/Dry Vacuum | equipment | 2 | 2 | 0 | 2 | 1 | 1 | 189.99

(The site name is written exactly as the sheet gives it, here `Northgate Middle School` as the sheet title names it.)

Work:
- Floor Cleaner Concentrate: usable 5, net 5. 5 <= 10 so order. need 19, packs 4 (19/6 rounded up), units 24, cost 4 x 38.50 = 154.00. usable is not 0, so routine.
- Mop Heads: usable 14, net 14. 14 > 8 so hold.
- Wet/Dry Vacuum: equipment, usable 0, net 0. 0 < 2 so order. need 2, packs 2, units 2, cost 2 x 189.99 = 379.98. usable 0 so urgent.
- total = 154.00 + 379.98 = 533.98. 533.98 > 500 so needs_approval.

Output:
{"site":"Northgate Middle School","items":[{"item":"Floor Cleaner Concentrate","decision":"order","priority":"routine","packs":4,"units":24,"line_cost":154.0},{"item":"Mop Heads","decision":"hold","priority":"none","packs":0,"units":0,"line_cost":0.0},{"item":"Wet/Dry Vacuum","decision":"order","priority":"urgent","packs":2,"units":2,"line_cost":379.98}],"total_cost":533.98,"approval":"needs_approval"}

## Last check before answering

- Same number of lines as the sheet, same order.
- hold lines have packs 0, units 0, line_cost 0.0, priority none.
- order lines have packs >= 1 and priority urgent or routine.
- total_cost equals the sum of line_cost.
