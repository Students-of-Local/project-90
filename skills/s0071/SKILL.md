---
name: s0071
description: Estimate the cost of wind farm work orders (preventive maintenance, repairs, operations) from a rate card and work-order lines, and total them by category.
---

# Wind Farm Operations Cost Estimate (Project 90, <= 3B Tier)

You get a work-order packet: a site name, a labor rate card (dollars per hour for three kinds of work) and a list of work orders. You return ONE JSON object. No markdown fences, no extra words.

## Output Format (exact keys, exact order)

{"site_name": "<site name>", "orders": [{"order_id": "<id>", "category": "<preventive|repair|operations>", "cost": <number>}], "preventive_total": <number>, "repair_total": <number>, "operations_total": <number>, "grand_total": <number>}

- `orders` has one entry per work order, in the same order as the packet. Never skip, merge, sort or add orders.
- Numbers are plain: no $ sign, no commas, at most 2 decimals.

## Category rules (exact)

Pick the category from the words on the work-order line:
- `preventive` = scheduled or planned servicing. Words: "Preventive maintenance", "Scheduled service", "PM".
- `repair` = fixing a fault or breakdown. Words: "Corrective repair", "Repair", "Breakdown fix".
- `operations` = routine running work that is neither servicing nor a fix. Words: "Site operations", "Operations", "Remote monitoring".
The category sets which hourly rate to use. Do not use the turbine, the date or the crew name to decide.

## Steps

1. Copy the site name exactly, same capitalization (`Harbor Ridge Wind Farm`).
2. Read the rate card: rate for preventive, rate for repair, rate for operations. Drop the $ sign.
3. For each work order, in packet order:
   a. Copy the order id exactly (`WO-2101`, keep letters, dash, digits).
   b. Choose its category (rules above).
   c. labor = labor hours x the rate of that category.
   d. cost = labor + parts cost + equipment cost.
   e. Remove thousands commas, keeping every digit: `14,300` is 14300, `1,250,000` is 1250000. A dash or blank cost is 0.
   f. Round cost to 2 decimals.
4. preventive_total = add the cost of every order whose category is preventive. Same for repair_total and operations_total. A category with no orders totals 0.
5. grand_total = preventive_total + repair_total + operations_total. It must also equal the sum of all order costs.
6. Re-check each addition once. Then write the JSON.

## Traps (Do Not Do These)

- Do not use one rate for all orders. Each order uses the rate of its own category.
- Do not multiply parts or equipment by the rate. Only labor hours get the rate.
- Do not drop digits when removing commas.
- Do not wrap output in ``` fences or add explanation.
- Do not copy other columns (turbine, date, status, notes) into the output.
- Do not change the order of the orders.

## Example

Input:
Harbor Ridge Wind Farm - Q3 maintenance and operations packet
Labor rates per hour: Preventive maintenance $120 | Repair $180 | Operations $90
WO-2101 | T-04 | Preventive maintenance | 8 h | parts $1,250 | equipment -
WO-2102 | T-11 | Corrective repair, gearbox bearing | 12.5 h | parts $14,300 | crane $6,500
WO-2103 | Site | Site operations, SCADA review | 6 h | parts $0 | lift rental $400
WO-2104 | T-07 | Scheduled service (PM) | 4.5 h | parts $380 | equipment $0

Work:
- WO-2101 preventive: 8 x 120 = 960; 960 + 1250 + 0 = 2210
- WO-2102 repair: 12.5 x 180 = 2250; 2250 + 14300 + 6500 = 23050
- WO-2103 operations: 6 x 90 = 540; 540 + 0 + 400 = 940
- WO-2104 preventive: 4.5 x 120 = 540; 540 + 380 + 0 = 920
- preventive_total = 2210 + 920 = 3130; repair_total = 23050; operations_total = 940
- grand_total = 3130 + 23050 + 940 = 27120

Output:
{"site_name": "Harbor Ridge Wind Farm", "orders": [{"order_id": "WO-2101", "category": "preventive", "cost": 2210}, {"order_id": "WO-2102", "category": "repair", "cost": 23050}, {"order_id": "WO-2103", "category": "operations", "cost": 940}, {"order_id": "WO-2104", "category": "preventive", "cost": 920}], "preventive_total": 3130, "repair_total": 23050, "operations_total": 940, "grand_total": 27120}

## If the checker prints FIX lines

Change only what the line names, then print the whole JSON again.
