---
name: s1074
description: Track in-house stock moves against running balances and fill in the inventory transfer form (hold, value, accounts, low-stock alert) as one JSON object.
---

# Inventory Transfer Form (Project 90, <= 3B Tier)

You get an internal stock transfer sheet. You monitor the stock as it moves
(running balances) and complete the transfer form for the bookkeeper.
Reply with ONE JSON object. No ``` fences. No extra words.

## Output Format

{"form_batch":"...","movements":[ LINE, LINE, ... ],"total_posted_value":0.0,"held_count":0}

LINE = {"move_ref":"","item_code":"","from_location":"","to_location":"","status":"","qty_posted":0,"source_balance_after":0,"dest_balance_after":0,"transfer_value":0.0,"debit_account":"","credit_account":"","entry_type":"","low_stock_alert":""}

One LINE for EVERY movement, in the same order as the sheet.

## Steps

1. Copy the batch number (like ITF-2291) character for character into form_batch.
2. Write down three small tables from the sheet:
   - item: unit cost and reorder point.
   - location: account class. Words to class: Raw Materials or RM = raw_materials; WIP or Work in Process = work_in_process; Finished Goods or FG = finished_goods.
   - balance: units on hand per (item, location). A pair that is not listed has 0.
3. Go through the movements one by one, top to bottom. Balances carry from line to line.
   For each movement:
   a. before = current balance of the item at the from location.
   b. If qty is MORE than before: status = "held_short_stock" (nothing moves). Otherwise status = "posted". Careful: qty EQUAL to before is still "posted".
   c. If posted: from balance = before - qty; to balance = to balance + qty. qty_posted = qty.
      transfer_value = qty x unit cost (2 decimals, e.g. 270.0).
      debit_account = account class of the to location. credit_account = account class of the from location.
      entry_type = "journal_entry" if debit_account and credit_account are different; "location_change_only" if they are the same.
      low_stock_alert = "yes" if the new from balance is LESS than the item's reorder point (equal is "no"), else "no".
   d. If held: qty_posted = 0, transfer_value = 0.0, debit_account = "none", credit_account = "none",
      entry_type = "held_no_entry", low_stock_alert = "no". Both balances stay as they were (source_balance_after = before, dest_balance_after = current to balance).
   e. source_balance_after and dest_balance_after = the balances right after this line.
4. total_posted_value = add up every transfer_value. held_count = number of held_short_stock lines.
5. Copy move_ref, item_code, from_location, to_location exactly as printed (keep capitals, hyphens, spaces).
   Numbers have no thousands commas: 1,250 becomes 1250 (keep every digit).

## Traps (Do Not Do These)

- Do not skip or reorder movements. Do not drop held ones.
- Do not reset balances between lines: a later line uses the balance left by earlier posted lines.
- A held line changes no balance.
- Do not use unit cost of another item. Do not add words that are not enum values.
- status values are ONLY posted / held_short_stock. Accounts are ONLY raw_materials / work_in_process / finished_goods / none.

## Example

Input:
STOCK TRANSFER SHEET   Batch ITF-2291
Locations: Dock Store (Raw Materials); Annex Rack (RM); Line 2 Cell (WIP); Packing Cage (Finished Goods)
Item master: BRG-204 bearing, $4.50 each, reorder at 20 | SHF-310 shaft, $12.00 each, reorder at 10
Counts: BRG-204 Dock Store 100; BRG-204 Line 2 Cell 15; SHF-310 Line 2 Cell 8
Moves:
T-01 BRG-204 Dock Store -> Line 2 Cell qty 60
T-02 SHF-310 Line 2 Cell -> Packing Cage qty 12
T-03 BRG-204 Dock Store -> Line 2 Cell qty 30
T-04 SHF-310 Line 2 Cell -> Packing Cage qty 5
T-05 BRG-204 Dock Store -> Annex Rack qty 10

Work:
T-01: before 100, posted. Dock 40, Line 2 Cell 75. 60 x 4.50 = 270.00. WIP / raw: journal_entry. 40 is not below 20: no.
T-02: before 8, qty 12 is more: held. Balances stay 8 and 0.
T-03: before 40, posted. Dock 10, Line 2 Cell 105. 135.00. 10 below 20: yes.
T-04: before 8, posted. Line 2 Cell 3, Packing Cage 5. 60.00. finished_goods / work_in_process: journal_entry. 3 below 10: yes.
T-05: before 10, qty 10 equal: posted. Dock 0, Annex Rack 10. 45.00. raw_materials / raw_materials: location_change_only. 0 below 20: yes.
Total 270 + 135 + 60 + 45 = 510.00. Held 1.

Output:
{"form_batch":"ITF-2291","movements":[
{"move_ref":"T-01","item_code":"BRG-204","from_location":"Dock Store","to_location":"Line 2 Cell","status":"posted","qty_posted":60,"source_balance_after":40,"dest_balance_after":75,"transfer_value":270.0,"debit_account":"work_in_process","credit_account":"raw_materials","entry_type":"journal_entry","low_stock_alert":"no"},
{"move_ref":"T-02","item_code":"SHF-310","from_location":"Line 2 Cell","to_location":"Packing Cage","status":"held_short_stock","qty_posted":0,"source_balance_after":8,"dest_balance_after":0,"transfer_value":0.0,"debit_account":"none","credit_account":"none","entry_type":"held_no_entry","low_stock_alert":"no"},
{"move_ref":"T-03","item_code":"BRG-204","from_location":"Dock Store","to_location":"Line 2 Cell","status":"posted","qty_posted":30,"source_balance_after":10,"dest_balance_after":105,"transfer_value":135.0,"debit_account":"work_in_process","credit_account":"raw_materials","entry_type":"journal_entry","low_stock_alert":"yes"},
{"move_ref":"T-04","item_code":"SHF-310","from_location":"Line 2 Cell","to_location":"Packing Cage","status":"posted","qty_posted":5,"source_balance_after":3,"dest_balance_after":5,"transfer_value":60.0,"debit_account":"finished_goods","credit_account":"work_in_process","entry_type":"journal_entry","low_stock_alert":"yes"},
{"move_ref":"T-05","item_code":"BRG-204","from_location":"Dock Store","to_location":"Annex Rack","status":"posted","qty_posted":10,"source_balance_after":0,"dest_balance_after":10,"transfer_value":45.0,"debit_account":"raw_materials","credit_account":"raw_materials","entry_type":"location_change_only","low_stock_alert":"yes"}
],"total_posted_value":510.0,"held_count":1}
