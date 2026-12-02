---
name: s1318
description: Extract parts ledger numbers; render.py computes on-hand stock, reorder decisions and total order cost.
---

# Parts inventory and reorder

You do NOT do any arithmetic. You only copy values from the ledger into JSON. `scripts/render.py` computes on_hand, order_needed, order_quantity and total_order_cost, and prints the final answer (it keeps only part_name, on_hand, order_needed, order_quantity per part, plus total_order_cost).

## Output format

Reply with one JSON object and nothing else (no prose):

{"parts": [ {"part_name": ..., "opening_stock": ..., "received": ..., "consumed": ..., "reorder_threshold": ..., "reorder_qty": ..., "unit_price": ...}, ... ]}

Exactly these 7 keys per part. Do NOT output on_hand, order_needed, order_quantity or total_order_cost: render.py adds them.

## Steps

1. One entry per part, in the same order as the ledger. Keep every part, even ones with 0 received or 0 consumed.
2. `part_name`: copy character for character, with the original capitalization and every word (e.g. `Pickup Roller`, not `Roller`; `Harbor Supply Co`). Do not add or drop words.
3. Map the ledger wording to the fields:
   - `opening_stock`: "open", "opening stock", "started the period with N on the shelf"
   - `received`: "rcvd", "received", "N came in"
   - `consumed`: "used", "consumed by repairs", "N went out to repair jobs"
   - `reorder_threshold`: "reorder point", "reorder when on hand is at or below N", "Re-stock trigger is N"
   - `reorder_qty`: "order lot", "standard order N units", "normal order size N"
   - `unit_price`: "price", "unit price", "each costs" (number only, no $ or USD)
4. Numbers are plain JSON numbers. Remove thousands commas and keep every digit: `233,000` becomes `233000`.
5. Do not mix up the columns: `received` is not `consumed`, and `reorder_threshold` is not `reorder_qty`. Use the numbers of the same part only.
6. If a value is 0 in the ledger, write 0 (never leave it out).

## Example

Input:
Parts ledger, current period.
Harbor Supply Co: opening stock 12, received 4, consumed by repairs 9, reorder when on hand is at or below 5, standard order 10 units, unit price $42.50.

Output:
{"parts":[{"part_name":"Harbor Supply Co","opening_stock":12,"received":4,"consumed":9,"reorder_threshold":5,"reorder_qty":10,"unit_price":42.5}]}

Same data in table style: `- Harbor Supply Co | open 12 | rcvd 4 | used 9 | reorder point 5 | order lot 10 | price 42.50 USD` gives the same output.

Prose style: `Fuser Film started the period with 3 on the shelf, 0 came in, 2 went out to repair jobs. Re-stock trigger is 2, normal order size 4, each costs 18.00.` gives
{"part_name":"Fuser Film","opening_stock":3,"received":0,"consumed":2,"reorder_threshold":2,"reorder_qty":4,"unit_price":18}

If render.py returns a FIX line, correct the reply as it says and answer again with the JSON only.
