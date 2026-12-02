---
name: s0204
description: Prepare data to calculate sewer service charges and capacity fees from a utility customer record.
---

# Prepare Sewer Service Charge and Capacity Fee Data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"customer_class": "residential" | "commercial" | "industrial", "billable_water_kgal": <number>, "service_charge": <number>, "capacity_fee": <number>, "total_charge": <number>}

## Steps

1. Read the customer record. Identify the customer class from its wording.
2. Billable water: for residential, use the winter average monthly use (thousand gallons). For commercial and industrial, use the metered use for the period.
3. Service charge = billable_water_kgal * service rate, plus the base charge.
4. Capacity fee = connection units * capacity rate.
5. total_charge = service_charge + capacity_fee.
6. Copy numbers exactly as written. Remove thousands separators but keep every digit.

## Traps

- Do not wrap output in fences.
- Do not use metered use for a residential account when a winter average is given.
- Do not drop digits when removing commas: 233,000 becomes 233000.

## Examples

Input: Residential account, metered 14.5 kgal, winter average 9.0 kgal, service rate 6.2, base charge 12.0, capacity rate 850.0, connection units 1.0.
Output: {"customer_class": "residential", "billable_water_kgal": 9.0, "service_charge": 67.8, "capacity_fee": 850.0, "total_charge": 917.8}

Input: Commercial account (Harbor Supply Co), metered 120.0 kgal, service rate 5.4, base charge 40.0, capacity rate 850.0, connection units 2.5.
Output: {"customer_class": "commercial", "billable_water_kgal": 120.0, "service_charge": 688.0, "capacity_fee": 2125.0, "total_charge": 2813.0}
