---
name: s0140
description: Review farm-product customer orders against a stock sheet, total the confirmed demand per product, and say how much to buy. Output one JSON object.
---

# Order Review: Product Types and Quantities Needed (Project 90, <= 3B Tier)

The input has a STOCK list (product, unit, on hand) and a list of customer ORDERS
(order number, customer, product, quantity, status). It may be a table, bullet lines or short e-mail style sentences.

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after.

{"orders":[{"order_no":"...","product":"...","quantity":0,"decision":"count"}],
 "products":[{"product":"...","on_hand":0,"demand":0,"to_buy":0,"action":"buy"}]}

- `orders` has ONE entry for EVERY order line, in the order they appear in the input, top to bottom.
- `products` has ONE entry for EVERY stock-sheet product, in stock-sheet order.
- All numbers are plain digits: `12,000` becomes `12000` (3 digits after each comma stay). No quotes, no commas, no units.
- Copy order numbers and product names character for character, with the same capital letters (`Hard Red Wheat`, `PO-2101`). Do not add the unit to a name.

## Steps

1. Find the stock sheet. For each product note its name and on-hand number (0 if none/nil).
2. Go through the orders from the first to the last. For each one write an `orders` entry:
   - `order_no`: the order number as written.
   - `product`: the product name as written (it matches a stock-sheet name).
   - `quantity`: the amount ordered, digits only. Ignore prices, dates, customer names, delivery notes.
   - `decision`: `count` ONLY if the status says confirmed, firm or booked. Use `skip` for every other status:
     cancelled / canceled / void, and on hold / hold / held. (A line that is on hold is NOT demand yet.)
3. For each stock-sheet product, in order, write a `products` entry:
   - `on_hand`: from the stock sheet.
   - `demand`: add up `quantity` of the orders whose `decision` is `count` and whose product is this product. No count orders = 0.
   - `to_buy`: if demand is bigger than on_hand, demand minus on_hand; otherwise 0.
   - `action`:
     - `no_demand` when demand is 0.
     - `buy` when demand is bigger than on_hand (equal is NOT buy).
     - `covered` when demand is 1 or more and demand is not bigger than on_hand (on_hand equal to demand is covered).
4. Check: every order line is listed once; skipped orders are not in any demand sum; `to_buy` is never negative; JSON is valid.

## Traps (Do Not Do These)

- Do not drop cancelled or on-hold orders from `orders`; list them with `skip`.
- Do not count `skip` orders in demand.
- Do not subtract on_hand when demand is smaller: to_buy is 0, never negative.
- Do not reorder products or orders, do not merge orders, do not rename products.
- Do not write numbers with commas or as strings.
- A product with stock but no orders still gets an entry (`no_demand`, to_buy 0).

## Example

Input:
Harbor Supply Co - weekly grain desk
STOCK ON HAND
Product | Unit | On hand
Yellow Corn | bushels | 12,000
Hard Red Wheat | bushels | 6,000
Soybeans | bushels | 0

CUSTOMER ORDERS
PO-2101 | Delta Feed Mill | Yellow Corn | 8,000 | confirmed
PO-2102 | Ridge Dairy | Yellow Corn | 6,500 | cancelled
PO-2103 | Delta Feed Mill | Hard Red Wheat | 5,000 | firm
PO-2104 | Lakeview Bakery | Hard Red Wheat | 1,500 | on hold
PO-2105 | Ridge Dairy | Yellow Corn | 9,000 | confirmed

Work: Yellow Corn counts 8000 + 9000 = 17000; on hand 12000; to_buy 5000, buy.
Hard Red Wheat counts 5000 only; on hand 6000; covered, to_buy 0. Soybeans: no counted orders.

Output:
{"orders":[
{"order_no":"PO-2101","product":"Yellow Corn","quantity":8000,"decision":"count"},
{"order_no":"PO-2102","product":"Yellow Corn","quantity":6500,"decision":"skip"},
{"order_no":"PO-2103","product":"Hard Red Wheat","quantity":5000,"decision":"count"},
{"order_no":"PO-2104","product":"Hard Red Wheat","quantity":1500,"decision":"skip"},
{"order_no":"PO-2105","product":"Yellow Corn","quantity":9000,"decision":"count"}],
"products":[
{"product":"Yellow Corn","on_hand":12000,"demand":17000,"to_buy":5000,"action":"buy"},
{"product":"Hard Red Wheat","on_hand":6000,"demand":5000,"to_buy":0,"action":"covered"},
{"product":"Soybeans","on_hand":0,"demand":0,"to_buy":0,"action":"no_demand"}]}
