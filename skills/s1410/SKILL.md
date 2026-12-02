---
name: s1410
description: Determine specifications and sequence of operations from a semiconductor processing work order packet.
---

# Semiconductor Work Order Specifications and Sequence (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only. No markdown fences, no prose.

Keys in this order:
- wo_number, lot_id, product (copy from the header exactly)
- target_thickness_nm, target_resistivity_ohm_cm (numbers as stated)
- operations: array of objects in chart order, each with step_no, operation, tool, setpoint, unit, duration_min, precedes_check

## Steps

1. Read the work order header. Copy wo_number, lot_id, product exactly, keeping the original capitalization.
2. Read the target thickness and target resistivity. Write them as plain numbers. Remove thousands separators but keep every digit.
3. Read the processing chart row by row. Keep the chart order.
4. For each row, copy step number, operation name, tool name, setpoint, unit, and duration exactly.
5. Set precedes_check to "yes" when the row says the step is followed by an inspection, metrology, or check. Otherwise set "no".
6. Do not drop any row. Do not add rows.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names. "Harbor Supply Co" stays "Harbor Supply Co".
- Do not change thousands: "1,200" becomes 1200.
- Do not reorder operations.

## Examples

### Example 1
Input:
Work order WO-4417, lot LT-88213, product Harbor Supply Co wafer run A. Target thickness 120 nm, target resistivity 0.015 ohm-cm.
Chart:
1 | Oxide growth | Furnace F3 | 950 C | 45 min | no inspection follows
2 | Resist coat | Track T2 | 2500 rpm | 2 min | followed by inspection
Output:
{"wo_number":"WO-4417","lot_id":"LT-88213","product":"Harbor Supply Co wafer run A","target_thickness_nm":120,"target_resistivity_ohm_cm":0.015,"operations":[{"step_no":1,"operation":"Oxide growth","tool":"Furnace F3","setpoint":950,"unit":"C","duration_min":45,"precedes_check":"no"},{"step_no":2,"operation":"Resist coat","tool":"Track T2","setpoint":2500,"unit":"rpm","duration_min":2,"precedes_check":"yes"}]}
