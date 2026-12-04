---
name: s0140
description: Review a farm-product order log and stock sheet, decide which orders count, total demand per product type, and compute the quantity still to buy.
---

# Farm Order Review (Project 90, <= 3B Tier)

You are a farm products buyer. You read the order log and the stock sheet, then work out
which product types and how many bushels you must buy to meet demand.

## Output Format

Reply with ONE JSON object only. No ``` fences, no words before or after.

{"orders":[{"order_no":"PO-1","product":"corn","quantity":100,"counted":"yes"}],
 "products":[{"product":"corn","demand":100,"on_hand":40,"inbound":10,"to_buy":50,"action":"buy"}]}

- `orders`: one entry for EVERY order line, in the same order as the log (cancelled and quote lines too).
- `products`: one entry for EVERY row of the stock sheet, in the same order as the stock sheet.

## Steps

1. For each order line in the log, in order, write an `orders` entry:
   - `order_no`: copy character for character (capitals, dashes, digits), e.g. `PO-4471`.
   - `product`: map the wording to one of these exact lowercase names:
     corn (corn, yellow corn, maize), soybeans (soybeans, soy, soya), wheat (wheat, HRW, SRW),
     oats (oats), barley (barley, malting barley), sorghum (sorghum, milo).
   - `quantity`: whole number. Remove thousands commas and keep every digit:
     `12,000` becomes `12000` (comma then three digits), `1,250,000` becomes `1250000`.
     Ignore unit words such as bu or bushels.
   - `counted`: `"yes"` ONLY if the status is confirmed (also written firm order or released).
     Everything else is `"no"`: cancelled (canceled, void) and quote (inquiry, not yet firm).
     A quote is NOT demand even though it looks like an order.
2. For each stock sheet row, in order, write a `products` entry:
   - `product`: the lowercase name from step 1.
   - `demand`: add up `quantity` of the orders with `counted` = yes for that product.
     No counted orders means 0.
   - `on_hand`: the stock sheet number, commas removed.
   - `inbound`: the stock sheet in-transit number (already purchased), commas removed; 0 if none.
   - `to_buy`: demand minus on_hand minus inbound. If the result is below 0, write 0.
   - `action`: `"buy"` if to_buy is greater than 0; otherwise `"no_purchase"`.
     (When stock exactly equals demand, to_buy is 0 and action is `no_purchase`.)
3. Check before answering:
   - number of `orders` entries = number of order lines; every `order_no` copied exactly.
   - every demand equals the sum of its yes quantities.
   - every to_buy was recomputed; never negative.
   - all numbers are plain JSON numbers (no quotes, no commas).

## Traps (Do Not Do These)

- Do not skip cancelled or quote lines in `orders`; list them with `"counted":"no"`.
- Do not add quotes or inbound stock to demand. Inbound is subtracted from the need.
- Do not write a negative to_buy.
- Do not use capitalized or plural product names other than the ones listed (`corn`, not `Corn`).
- Do not put numbers in quotes. Do not add extra keys.

## Example

Input:
ORDER LOG
PO-4471 | Harbor Supply Co | yellow corn | 12,000 bu | confirmed
PO-4472 | Delta Feed Mill | soybeans | 8,500 bu | firm order
PO-4473 | Harbor Supply Co | corn | 3,000 bu | cancelled
PO-4474 | Prairie Foods | maize | 5,000 bu | quote
PO-4475 | Delta Feed Mill | corn | 4,000 bu | confirmed
STOCK SHEET (bu)
corn: on hand 9,000, inbound 2,000
soybeans: on hand 10,000, inbound 0
wheat: on hand 1,500, inbound 0

Work: corn counted 12000 + 4000 = 16000; 16000 - 9000 - 2000 = 5000 to buy.
Soybeans demand 8500; 8500 - 10000 is below 0, so 0. Wheat has no orders: demand 0, to_buy 0.

Output:
{"orders":[{"order_no":"PO-4471","product":"corn","quantity":12000,"counted":"yes"},{"order_no":"PO-4472","product":"soybeans","quantity":8500,"counted":"yes"},{"order_no":"PO-4473","product":"corn","quantity":3000,"counted":"no"},{"order_no":"PO-4474","product":"corn","quantity":5000,"counted":"no"},{"order_no":"PO-4475","product":"corn","quantity":4000,"counted":"yes"}],"products":[{"product":"corn","demand":16000,"on_hand":9000,"inbound":2000,"to_buy":5000,"action":"buy"},{"product":"soybeans","demand":8500,"on_hand":10000,"inbound":0,"to_buy":0,"action":"no_purchase"},{"product":"wheat","demand":0,"on_hand":1500,"inbound":0,"to_buy":0,"action":"no_purchase"}]}
