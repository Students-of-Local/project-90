---
name: s1338
description: Record repairs made, time spent, and parts used from a small-engine repair work order.
---

# Record Repairs, Time, and Parts (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"customer": "...", "equipment": "...", "repairs": [{"repair": "..."}], "total_hours": 0.0, "parts_used": [{"name": "...", "quantity": 0}]}

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy the customer name exactly as written, including capital letters.
2. Copy the equipment name exactly as written.
3. For each log entry, in order, add one item to `repairs` with the repair text copied exactly.
4. Add up the labor hours of all log entries. Write the sum as a number (for example 1.75).
5. For each parts line item, in order, add one item to `parts_used` with the part name (without any part number) and an integer quantity.
6. Output the JSON.

## Traps (Do Not Do These)

- Do not drop or merge repair entries.
- Do not round total_hours; keep the exact sum.
- Quantities are integers, never strings.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input:
Customer: Harbor Supply Co. Equipment: Trimax 26 Brushcutter.
Log: Replaced spark plug, 0.5 h. Cleaned carburetor jets, 1.25 h.
Parts: Spark plug (PN 44-12), qty 1; Fuel filter (PN 9-3), qty 2.
Output:
{"customer": "Harbor Supply Co", "equipment": "Trimax 26 Brushcutter", "repairs": [{"repair": "Replaced spark plug"}, {"repair": "Cleaned carburetor jets"}], "total_hours": 1.75, "parts_used": [{"name": "Spark plug", "quantity": 1}, {"name": "Fuel filter", "quantity": 2}]}
