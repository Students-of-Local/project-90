---
name: s0918
description: Turn a bar count sheet (par, on hand, on order, pack size, case price, source) into an order/requisition list in whole cases with costs, as JSON.
---

# Bar Order / Requisition (Project 90, <= 3B Tier)

You get a bar count sheet. For EVERY item row decide: order from vendor, requisition from storeroom, no order, or discontinued. Answer with JSON only.

## Output Format

One JSON object. No ``` fences. No text before or after. Keys in this order:

{"lines": [
{"item": "<name>", "need_units": 0, "decision": "order", "cases": 0, "line_cost": 0.00},
...
], "total_cost": 0.00}

- One entry per item row, in the same order as the sheet. Never skip or add rows.
- item: copy the name character for character (capital letters, apostrophes, size such as 750ml). Example: Harbor Gold Rum 750ml.
- need_units: whole number. cases: whole number. line_cost and total_cost: plain numbers, 2 decimals, no $ sign, no commas.
- decision is exactly one of: order, requisition, no_order, discontinued.

## Steps (do them for each row, in this order)

1. Read the row. Find 5 numbers and the source. Headers may be in any order or have other names:
   - on hand = on hand / count / counted / in stock.
   - on order = on order / incoming / open PO / ordered. A blank, - or none means 0.
   - par = par / par level / target / stock to.
   - pack = units per case: 12/cs, case of 12, 12pk, 12 per case all mean 12. Single items = 1.
   - case price = price of ONE case (drop the $; 1,250.00 becomes 1250.00).
2. Find the source:
   - Vendor, Distributor, Supplier -> vendor.
   - Storeroom, House stock, Requisition -> storeroom.
   - Discontinued, No longer available, Do not reorder -> discontinued.
   - If the sheet has section headings (for example VENDOR ITEMS, STOREROOM REQUISITIONS), every row under a heading has that source.
3. need_units = par - on_hand - on_order. If the result is below 0, write 0.
4. decision (check in this order, take the first that fits):
   a. source is discontinued -> discontinued
   b. need_units is 0 -> no_order
   c. source is vendor -> order
   d. source is storeroom -> requisition
5. cases:
   - discontinued or no_order -> 0.
   - otherwise cases = need_units divided by pack, ROUNDED UP to a whole number. Divide; if there is any remainder, add 1. Never round down.
     (10 needed, pack 6: 6 goes in once, remainder 4, so 2 cases. 12 needed, pack 12: exactly 1 case. 7 needed, pack 1: 7 cases.)
6. line_cost = cases x case price, 2 decimals. 0 when cases is 0.
7. total_cost = sum of all line_cost values (all rows, including requisitions). Add them carefully.
8. Before answering: row count equals the sheet row count; every item name is copied exactly; no ``` fences.

## Traps (Do Not Do These)

- Do not ignore on order: units already ordered reduce what you need.
- Do not order when on hand is at or above par minus on order: that is no_order with 0 cases.
- Do not order a discontinued item even if it is below par: decision discontinued, cases 0, line_cost 0.
- Do not use the case price as a per-bottle price; do not multiply by the pack size.
- "requisition" is the decision word for storeroom items; "order" is only for vendor items. They are costed the same way.
- Do not reorder, rename, shorten or re-capitalize item names. Do not drop a trailing size such as 1L.
- Do not add keys such as vendor, notes or category. Do not output $ or thousands commas.
- Skip title lines, totals printed on the sheet, notes and signature lines: only item rows count.

## Example 1

Input:
Riverside Tap House - Weekly Bar Order Sheet (units = bottles or each)
Item | Source | On hand | On order | Par | Pack | Case price
Harbor Gold Rum 750ml | Vendor | 4 | 0 | 14 | 6 | $132.00
Lime Juice 1L | Storeroom | 2 | 3 | 12 | 1 | $4.50
Cocktail Napkins | Vendor | 20 | 0 | 15 | 10 | $18.75
Old Pier Gin 1L | Discontinued | 1 | 0 | 6 | 12 | $150.00

Work:
- Harbor Gold Rum 750ml: need 14-4-0 = 10; vendor -> order; 10/6 = 1 remainder 4 -> 2 cases; 2 x 132.00 = 264.00.
- Lime Juice 1L: need 12-2-3 = 7; storeroom -> requisition; pack 1 -> 7 cases; 7 x 4.50 = 31.50.
- Cocktail Napkins: 15-20-0 is below 0 -> need 0; no_order; 0 cases; 0.00.
- Old Pier Gin 1L: need 5; discontinued; 0 cases; 0.00.
- total = 264.00 + 31.50 = 295.50.

Output:
{"lines": [
{"item": "Harbor Gold Rum 750ml", "need_units": 10, "decision": "order", "cases": 2, "line_cost": 264.00},
{"item": "Lime Juice 1L", "need_units": 7, "decision": "requisition", "cases": 7, "line_cost": 31.50},
{"item": "Cocktail Napkins", "need_units": 0, "decision": "no_order", "cases": 0, "line_cost": 0.00},
{"item": "Old Pier Gin 1L", "need_units": 5, "decision": "discontinued", "cases": 0, "line_cost": 0.00}
], "total_cost": 295.50}

## Example 2 (sections instead of a Source column)

Input:
BLUE HERON LOUNGE - closing count
VENDOR ITEMS (Harbor Supply Co)
  Copper Still Bourbon 750ml - count 3, incoming 6, par 24, 12/cs, 1,020.00 per case
  Bar Straws 500ct - count 1, incoming 0, par 4, case of 1, 9.40 per case
STOREROOM REQUISITIONS
  Simple Syrup 1L - count 0, incoming 0, par 5, 1 each, 3.10 per case

Work:
- Copper Still Bourbon 750ml: need 24-3-6 = 15; vendor -> order; 15/12 = 1 remainder 3 -> 2 cases; 2 x 1020.00 = 2040.00.
- Bar Straws 500ct: need 3; order; pack 1 -> 3 cases; 28.20.
- Simple Syrup 1L: need 5; requisition; 5 cases; 15.50.
- total = 2040.00 + 28.20 + 15.50 = 2083.70.

Output:
{"lines": [
{"item": "Copper Still Bourbon 750ml", "need_units": 15, "decision": "order", "cases": 2, "line_cost": 2040.00},
{"item": "Bar Straws 500ct", "need_units": 3, "decision": "order", "cases": 3, "line_cost": 28.20},
{"item": "Simple Syrup 1L", "need_units": 5, "decision": "requisition", "cases": 5, "line_cost": 15.50}
], "total_cost": 2083.70}
