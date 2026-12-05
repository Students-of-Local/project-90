---
name: s0997
description: Inform a customer of the estimated delivery date, service contract end date, and warranty end date for a purchased technical or scientific product.
---

# Delivery, Service Contract and Warranty Information (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no markdown fences, no prose):

{"customer_name": "...", "product_name": "...", "estimated_delivery_date": "YYYY-MM-DD", "service_contract_end_date": "YYYY-MM-DD", "warranty_end_date": "YYYY-MM-DD", "warranty_status": "active" or "expired"}

## Steps

1. Read the input. Copy the customer name and product name exactly, with original capitalization, as they appear.
2. Estimated delivery date: add lead_time_days calendar days to order_date.
3. Service contract end date: add service_contract_months months to service_contract_start. The end date is the day before the same day-of-month in the final month. Example: start 2026-02-01 plus 12 months ends 2027-01-31.
4. Warranty end date: add warranty_months months to warranty_start, using the same rule as step 3.
5. Warranty status: "active" if as_of_date is on or before the warranty end date, otherwise "expired".
6. Write every date as YYYY-MM-DD with four-digit year, two-digit month and day.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the customer or product name.
- Do not count the start day itself when adding days; lead_time_days counts forward from order_date.
- Do not invent fields that are not listed in the output format.

## Examples

### Example 1
Input facts: customer_name "Harbor Supply Co", product_name "Model QX-40 spectrometer", order_date 2026-01-10, lead_time_days 21, service_contract_start 2026-02-01, service_contract_months 12, warranty_start 2026-01-31, warranty_months 24, as_of_date 2026-03-01.
Output:
{"customer_name": "Harbor Supply Co", "product_name": "Model QX-40 spectrometer", "estimated_delivery_date": "2026-01-31", "service_contract_end_date": "2027-01-31", "warranty_end_date": "2028-01-30", "warranty_status": "active"}
