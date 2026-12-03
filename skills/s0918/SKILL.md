---
name: s0918
description: Turn a bar stock-count sheet into a JSON list of what to requisition from the storeroom and what to order from vendors (whole cases), with costs.
---

# Bar Order / Requisition List (Project 90, <= 3B Tier)

Input: a bar stock sheet. Each item row gives: name, vendor, on hand, reorder point, par, storeroom stock, units per case (pack size), price per unit.
Output: ONE JSON object. No ``` fences. No extra words before or after.

## Output Format

{"bar": "<bar name>", "lines": [
  {"name": "<item>", "vendor": "<vendor>", "action": "none", "requisition_units": 0, "order_cases": 0, "order_cost": 0.00}
], "total_order_cost": 0.00, "total_cases": 0}

- One line per sheet item, in the SAME order as the sheet. Never skip an item.
- Copy bar name, item name and vendor character for character, keeping capital letters (example: `Harbor Supply Co`).
- Keys: bar, lines, total_order_cost, total_cases. Line keys: name, vendor, action, requisition_units, order_cases, order_cost.

## Steps (do them for every item, in order)

1. Read on_hand (H), reorder point (R), par (P), storeroom stock (S), units per case (K), price per unit (U).
2. If H is MORE than R: the item is fine. action "none", requisition_units 0, order_cases 0, order_cost 0.00. Go to the next item.
   (If H equals R, it IS restocked: "at or below" the reorder point triggers.)
3. Otherwise need = P - H. (If need is 0 or less, treat as "none".)
4. requisition_units = the smaller of need and S. (Pull from the storeroom first; it costs nothing.)
5. left = need - requisition_units.
6. order_cases = left divided by K, ROUNDED UP to a whole number. If left is 0, order_cases is 0. (Example: left 7, K 6 -> 2 cases.)
7. order_cost = order_cases x K x U, with 2 decimals. If order_cases is 0, cost is 0.00.
8. action:
   - requisition_units > 0 and order_cases > 0 -> "requisition_and_order"
   - requisition_units > 0 only -> "requisition"
   - order_cases > 0 only -> "order"
   - both 0 -> "none"
9. After all items: total_order_cost = sum of every order_cost (2 decimals). total_cases = sum of every order_cases.
10. Re-read: same number of lines as the sheet, all numbers plain (no $ and no commas: 1,250.50 becomes 1250.50).

## Traps (Do Not Do These)

- Do not order the whole need when the storeroom has some: requisition first, order only the rest.
- Do not order loose bottles: orders are whole cases, rounded UP.
- price is per UNIT, not per case. Multiply by K.
- Do not change the order of items, drop "none" items, or rename items/vendors.
- Do not wrap the answer in ``` fences or add commentary.
- Requisition units never exceed storeroom stock S.

## Example

Input:
COPPER DOOR TAVERN - Weekly Stock Count (Copper Door Tavern)
Item | Vendor | On hand | Reorder at | Par | Storeroom | Case pack | Price/unit
Aldous Gin 750ml | Harbor Supply Co | 2 | 4 | 12 | 3 | 6 | $18.50
Lime Juice 1L | Bayline Foods | 6 | 4 | 10 | 5 | 12 | $4.25
Cocktail Napkins | Harbor Supply Co | 1 | 2 | 5 | 10 | 10 | $0.30
Dry Vermouth 1L | Northgate Wine Merchants | 3 | 3 | 6 | 0 | 12 | $9.00

Work:
- Aldous Gin: H 2 <= R 4. need 10. requisition 3. left 7. cases 2 (7/6 up). cost 2 x 6 x 18.50 = 222.00. requisition_and_order.
- Lime Juice: H 6 > R 4. none.
- Cocktail Napkins: H 1 <= 2. need 4. requisition 4. left 0. cases 0. requisition.
- Dry Vermouth: H 3 = R 3, so restock. need 3. storeroom 0, requisition 0. left 3. cases 1. cost 12 x 9.00 = 108.00. order.
- total 222.00 + 108.00 = 330.00; cases 2 + 1 = 3.

Output:
{"bar": "Copper Door Tavern", "lines": [{"name": "Aldous Gin 750ml", "vendor": "Harbor Supply Co", "action": "requisition_and_order", "requisition_units": 3, "order_cases": 2, "order_cost": 222.00}, {"name": "Lime Juice 1L", "vendor": "Bayline Foods", "action": "none", "requisition_units": 0, "order_cases": 0, "order_cost": 0.00}, {"name": "Cocktail Napkins", "vendor": "Harbor Supply Co", "action": "requisition", "requisition_units": 4, "order_cases": 0, "order_cost": 0.00}, {"name": "Dry Vermouth 1L", "vendor": "Northgate Wine Merchants", "action": "order", "requisition_units": 0, "order_cases": 1, "order_cost": 108.00}], "total_order_cost": 330.00, "total_cases": 3}
