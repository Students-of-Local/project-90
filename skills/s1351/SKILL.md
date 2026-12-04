---
name: s1351
description: Schedule a customer HVAC visit, open a work order, and count house requisitions and stock orders from a service request record.
---

# Schedule Work and Initiate Work Orders

## Output Format

Return one JSON object with exactly these keys, in this order:

{"customer_name": "...", "service_type": "...", "scheduled_day": "...", "scheduled_hour": 0, "work_order_status": "opened", "house_requisition_count": 0, "stock_order_count": 0}

No markdown fences. No extra prose. No extra keys.

## Steps

1. Copy the customer name exactly as written, with its original capitalization, including when it starts the input.
2. Set service_type to repair, maintenance, or installation. Use installation for new unit, replacement, or install cues even if the request also says emergency.
3. Set scheduled_day to the technician's first free day, lowercase.
4. Set scheduled_hour to the start hour of the free slot on a 24-hour clock. Keep the integer.
5. Set work_order_status to "opened".
6. Count the part lines the house has on hand (house_requisition_count) and the part lines that must be ordered from stock (stock_order_count). Copy the counts as numbers.

## Traps (Do Not Do These)

- Do not change the capitalization of the customer name.
- Do not write day names in capitals; use lowercase.
- Do not let an emergency cue override a new install: a new unit or replacement is installation.
- Do not invent counts. Count only the part lines listed in the record.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Customer: Maya Ortiz. Request: rooftop unit, no cooling today, repair needed. Technician free Tuesday from 9 AM. Parts: 2 on hand in house, 1 to order from stock.
Output:
{"customer_name": "Maya Ortiz", "service_type": "repair", "scheduled_day": "tuesday", "scheduled_hour": 9, "work_order_status": "opened", "house_requisition_count": 2, "stock_order_count": 1}

### Example 2
Input:
Customer: Harbor Supply Co. Request: annual tune-up and inspection of a split system. Technician free Friday from 13:00. Parts: 0 on hand, 0 to order.
Output:
{"customer_name": "Harbor Supply Co", "service_type": "maintenance", "scheduled_day": "friday", "scheduled_hour": 13, "work_order_status": "opened", "house_requisition_count": 0, "stock_order_count": 0}

### Example 3
Input:
Packet: the call log notes Kenji Mori asked for a full replacement (split system condenser, 3 ton). Status: emergency call. Availability: saturday starting hour 17. House requisition lines available: 2; stock order lines needed: 0.
Output:
{"customer_name": "Kenji Mori", "service_type": "installation", "scheduled_day": "saturday", "scheduled_hour": 17, "work_order_status": "opened", "house_requisition_count": 2, "stock_order_count": 0}
