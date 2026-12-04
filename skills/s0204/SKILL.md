---
name: s0204
description: Prepare per-account sewer service charge and capacity fee data from a utility billing register.
---

# Sewer Service Charge and Capacity Fee Data (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object, no markdown fences, no prose:

{"account_id": "<string>", "customer_name": "<string>", "class": "residential|commercial|industrial", "sewer_service_charge": <number>, "capacity_fee_total": <number>, "total_due": <number>}

## Steps

1. Find the account row. Copy account_id exactly as written, including dashes.
2. Copy customer_name exactly as written, with original capitalization. Do not drop words such as Co, Inc, or LLC.
3. Pick class by its cue words: residential (residential, single-family, home), commercial (commercial, retail, office), industrial (industrial, manufacturing, plant). Use the exact enum value.
4. Read metered_gallons. Remove thousands separators but keep every digit: 233,000 becomes 233000. Count digit groups: each comma stands for three more digits.
5. sewer_service_charge = metered_gallons / 1000 * base_rate_per_1000. Round to 2 decimals.
6. capacity_fee_total = capacity_units * capacity_fee_per_unit. Round to 2 decimals.
7. total_due = sewer_service_charge + capacity_fee_total + prior_balance. Round to 2 decimals. If no prior balance is stated, use 0.
8. Check that every field is present and the JSON types are right: numbers are not quoted, text is quoted.

## Traps

- Do not wrap output in ``` fences.
- Do not drop words from customer_name; do not change its capitalization.
- Do not keep thousands commas in metered_gallons.
- A class is not "within" or "other"; use only the three enum values.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input: Account SW-4417, Harbor Supply Co, commercial, 233,000 gallons at $6.25 per 1000, 3 capacity units at $1200.00 each, no prior balance.
Output:
{"account_id": "SW-4417", "customer_name": "Harbor Supply Co", "class": "commercial", "sewer_service_charge": 1456.25, "capacity_fee_total": 3600.0, "total_due": 5056.25}

### Example 2
Input: Account RS-0102, Maple Lane Residence, residential, 18,500 gallons at $4.10 per 1000, 1 capacity unit at $900.00, prior balance $25.00.
Output:
{"account_id": "RS-0102", "customer_name": "Maple Lane Residence", "class": "residential", "sewer_service_charge": 75.85, "capacity_fee_total": 900.0, "total_due": 1000.85}
