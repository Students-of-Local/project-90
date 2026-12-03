---
name: s0204
description: Prepare structured sewer service charge and capacity fee data from a utility account record and rate schedule.
---

# Prepare Data for Sewer Service Charges and Capacity Fees (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"customer_class": "...", "billable_thousand_gallons": 0.0, "base_charge": 0.0, "usage_charge": 0.0, "sewer_service_charge": 0.0, "capacity_fee": 0.0}

## Steps

1. Read the customer class from the account record. Use exactly one of: residential, commercial, industrial.
2. Read the metered gallons as a whole number. Remove any thousands separators (233,000 becomes 233000).
3. billable_thousand_gallons = metered gallons divided by 1000, rounded to 2 decimals.
4. base_charge = the monthly base charge in dollars, rounded to 2 decimals.
5. usage_charge = billable_thousand_gallons times the usage rate per 1,000 gallons, rounded to 2 decimals.
6. sewer_service_charge = base_charge plus usage_charge, rounded to 2 decimals.
7. capacity_fee = capacity fee per ERU times the ERU count, rounded to 2 decimals.
8. Check every constraint before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the output format.
- Keep every digit when removing thousands separators: 233,000 is 233000.
- Copy the customer class in lowercase exactly as one of the three allowed values.
- Do not round intermediate values; round only the final reported numbers.

## Examples

### Example 1
Input: Residential account. Metered use 8,500 gallons. Base charge $22.50 per month. Usage rate $6.40 per 1,000 gallons. Capacity fee $3,200.00 per ERU, 1 ERU.
Output:
{"customer_class": "residential", "billable_thousand_gallons": 8.5, "base_charge": 22.5, "usage_charge": 54.4, "sewer_service_charge": 76.9, "capacity_fee": 3200.0}

### Example 2
Input: Commercial account, Harbor Supply Co. Metered use 233,000 gallons. Base charge $45.00. Usage rate $4.10 per 1,000 gallons. Capacity fee $3,200.00 per ERU, 4 ERUs.
Output:
{"customer_class": "commercial", "billable_thousand_gallons": 233.0, "base_charge": 45.0, "usage_charge": 955.3, "sewer_service_charge": 1000.3, "capacity_fee": 12800.0}
