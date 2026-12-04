---
name: s0071
description: Estimate the cost of wind farm preventive maintenance, repair and operations work items from a work-order packet and output one JSON object.
---

# Wind Farm Cost Estimate (Project 90, <= 3B Tier)

You get a work-order packet. Estimate each item's cost, then the totals. Output ONE JSON object only.

## Output Format

No ``` fences, no prose before or after. Keys in this order:

{"site": "<site name>", "items": [{"work_order": "<id>", "category": "<category>", "estimated_cost": 0.00}], "preventive_maintenance_total": 0.00, "repair_total": 0.00, "operations_total": 0.00, "grand_total": 0.00}

- One entry in "items" per work item, in the same order as the packet.
- category is exactly one of: preventive_maintenance, repair, operations.
- Costs are plain numbers with 2 decimals. No $ and no commas.

## Steps

1. Copy the site name character for character (keep capital letters), e.g. `Cedar Ridge Wind Farm`.
2. Find the labor rate in dollars per hour. Find the repair contingency percent (the N% number).
3. For each work item copy the work order number exactly (e.g. `WO-3101`). Find: units (turbines or jobs), hours per unit, parts cost per unit.
4. Remove thousands commas, keeping every digit: `1,850` becomes `1850`. `12,400` becomes `12400`.
5. Pick the category by the words on the item line, checking in this order:
   - repair: the line says repair, corrective, or unplanned fault.
   - preventive_maintenance: the line says preventive maintenance, scheduled service, planned inspection, or PM.
   - operations: anything else (site monitoring, site support, routine running costs).
6. Base cost = units x (hours_per_unit x labor_rate + parts_per_unit).
7. If category is repair: cost = base x (100 + contingency percent) / 100. The contingency is for repair items ONLY. Preventive maintenance and operations get no contingency.
8. Round each item cost to 2 decimals (half a cent rounds up). Write it as estimated_cost.
9. Totals: add the rounded item costs of each category. grand_total = the three totals added. A category with no items has total 0.00.
10. Ignore other numbers in the packet (farm capacity, dates, budgets, quote totals). Use only the steps above.
11. Write the JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not add contingency to preventive_maintenance or operations items.
- Do not drop an item or change the packet order.
- Do not use the word "corrective" or "PM" as the category; use the three exact enum names.
- Do not write $ or thousands commas in numbers.
- Do not forget to multiply by units.
- Do not change the case of names: `Cedar Ridge Wind Farm` stays as written.

## Example

Input:
CEDAR RIDGE WIND FARM - Q3 WORK ORDER PACKET (site: Cedar Ridge Wind Farm)
Rates: technician labor $95.00 per hour. Repair jobs carry a 12% contingency.
WO-3101 | Preventive maintenance: gearbox oil sampling and bolt torque check | 8 turbines | 3.5 h each | parts $140 each
WO-3102 | Repair: blade leading-edge repair | 2 turbines | 14 h each | parts $1,850 each
WO-3103 | Site monitoring and road grading | 1 job | 40 h | parts $600

Work:
- WO-3101 preventive_maintenance: 8 x (3.5 x 95 + 140) = 8 x 472.5 = 3780.00
- WO-3102 repair: base 2 x (14 x 95 + 1850) = 2 x 3180 = 6360; x 112 / 100 = 7123.20
- WO-3103 operations: 1 x (40 x 95 + 600) = 4400.00
- Totals: PM 3780.00, repair 7123.20, operations 4400.00, grand 15303.20

Output:
{"site": "Cedar Ridge Wind Farm", "items": [{"work_order": "WO-3101", "category": "preventive_maintenance", "estimated_cost": 3780.00}, {"work_order": "WO-3102", "category": "repair", "estimated_cost": 7123.20}, {"work_order": "WO-3103", "category": "operations", "estimated_cost": 4400.00}], "preventive_maintenance_total": 3780.00, "repair_total": 7123.20, "operations_total": 4400.00, "grand_total": 15303.20}

## Before answering

Check: every packet item appears once; each category total equals the sum of its items; grand_total equals the three totals added; only repair items include the contingency.
