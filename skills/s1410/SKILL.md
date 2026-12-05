---
name: s1410
description: Read a semiconductor work order and processing chart, then output JSON with each operation's run order, total minutes and temperature limits.
---

# Work Order Sequence and Specifications (Project 90, <= 3B Tier)

You get a work order (lot header) and a processing chart. Rows may be a table or sentences, and they are NOT in run order. Output ONE JSON object and nothing else.

## Output Format

No ``` fences, no comments, no extra text. Exactly these keys:

{"work_order_no": "WO-00000", "lot_id": "LT-0000", "operations": [{"name": "Op Name", "run_order": 1, "total_minutes": 10, "temp_low_c": 20, "temp_high_c": 30}], "total_process_minutes": 10}

- `operations` has one object per chart operation, in the order the chart LISTS them (top to bottom). Do NOT sort by run order.
- `run_order`, `total_minutes`, `total_process_minutes` are whole numbers.
- `temp_low_c`, `temp_high_c` are numbers (keep a decimal like 778 or 783 as computed).

## Steps

1. Copy the work order number and the lot id character for character (keep prefix, dashes, capital letters). Do not add words like "Work Order" or "Lot".
2. Find the wafer count in the header (Qty, wafers, lot size). `1,200` means 1200.
3. List the operations top to bottom as the chart gives them. Copy each name exactly (e.g. `Hot Plate Bake`, `Photoresist Coat`). Ignore Line / Item / Row numbers: they are NOT the run order.
4. For each operation write down: the operation it runs after (words like "runs after", "follows", "preceded by", "prev", "requires"), time in minutes, basis, setpoint, tolerance.
   - The first operation has predecessor START (or "none", "first", "begin", "-").
5. Find run order by following the chain:
   - run_order 1 = the operation whose predecessor is START.
   - run_order 2 = the operation whose predecessor is the run_order 1 operation.
   - run_order 3 = the operation whose predecessor is the run_order 2 operation. Continue until all are numbered.
   - Each operation gets a different number from 1 to N.
6. Total minutes of each operation (the basis rule):
   - basis says per wafer / each wafer / min per wafer: total_minutes = minutes x wafer count.
   - basis says per lot / per batch / whole lot: total_minutes = minutes (do NOT multiply).
   - "batch" here only means the time already covers the whole lot at once.
7. Temperature limits: temp_low_c = setpoint - tolerance. temp_high_c = setpoint + tolerance. (22 +/- 3 gives 19 and 25.)
8. total_process_minutes = add up all total_minutes (operations run one after another).
9. Write the JSON. Check: run_order uses every number 1..N once; names are spelled as in the chart; sum is right.

## Traps (Do Not Do These)

- Do not put operations in run order; keep chart listing order.
- Do not use Line numbers as run_order.
- Do not multiply by wafers for per lot / per batch operations.
- Do not change capitalization of names or ids.
- Do not forget to add AND subtract the tolerance (two numbers).
- Do not wrap the JSON in ``` fences.
- Ignore notes that are not about sequence, time, basis or temperature (customer, product name, signatures).

## Examples

### Example 1 (table)
Input:
WORK ORDER WO-48213   Lot: LT-7731-B   Qty: 25 wafers
Product: Gate Module G2
Line | Operation | Runs after | Time | Basis | Setpoint | Tol
1 | Oxide Etch | Photoresist Coat | 4 min | per wafer | 22 C | +/-3 C
2 | Resist Strip | Oxide Etch | 30 min | per lot | 120 C | +/-5 C
3 | Photoresist Coat | START | 2 min | per wafer | 90 C | +/-2 C

Work: chain START -> Photoresist Coat (1) -> Oxide Etch (2) -> Resist Strip (3).
Oxide Etch 4 x 25 = 100; Resist Strip 30; Photoresist Coat 2 x 25 = 50; total 180.
Output:
{"work_order_no": "WO-48213", "lot_id": "LT-7731-B", "operations": [{"name": "Oxide Etch", "run_order": 2, "total_minutes": 100, "temp_low_c": 19, "temp_high_c": 25}, {"name": "Resist Strip", "run_order": 3, "total_minutes": 30, "temp_low_c": 115, "temp_high_c": 125}, {"name": "Photoresist Coat", "run_order": 1, "total_minutes": 50, "temp_low_c": 88, "temp_high_c": 92}], "total_process_minutes": 180}

### Example 2 (sentences)
Input:
Work Order: WO-90417 | Lot LT-2208 | 12 wafers
Route notes: Furnace Anneal is the first step (no predecessor). Final Rinse follows Nitride Deposition. Nitride Deposition follows Furnace Anneal.
Furnace Anneal: 45 min per lot at 900 C, tolerance 10 C.
Final Rinse: 10 min per lot at 25 C, tolerance 3 C.
Nitride Deposition: 6 min each wafer at 780.5 C, tolerance 2.5 C.

Work: listing order is Furnace Anneal, Final Rinse, Nitride Deposition. Chain: Furnace Anneal (1) -> Nitride Deposition (2) -> Final Rinse (3).
Nitride Deposition 6 x 12 = 72. Total 45 + 10 + 72 = 127.
Output:
{"work_order_no": "WO-90417", "lot_id": "LT-2208", "operations": [{"name": "Furnace Anneal", "run_order": 1, "total_minutes": 45, "temp_low_c": 890, "temp_high_c": 910}, {"name": "Final Rinse", "run_order": 3, "total_minutes": 10, "temp_low_c": 22, "temp_high_c": 28}, {"name": "Nitride Deposition", "run_order": 2, "total_minutes": 72, "temp_low_c": 778, "temp_high_c": 783}], "total_process_minutes": 127}
