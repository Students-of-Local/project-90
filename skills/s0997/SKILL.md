---
name: s0997
description: Report estimated delivery date, warranty end date, and service contract terms for a technical product purchase.
---

# Inform Customers of Delivery, Warranty and Service Information (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, no markdown fences, no prose:

{"customer_name": "...", "product_name": "...", "estimated_delivery_date": "YYYY-MM-DD", "delivery_status": "on_schedule|delayed|expedited", "warranty_end_date": "YYYY-MM-DD", "warranty_months": 0, "service_contract": "none|basic|extended|premium", "service_contract_end_date": "YYYY-MM-DD"}

## Steps

1. Copy customer_name and product_name exactly as written in the input, with original capitalization.
2. Read order_date (YYYY-MM-DD) and lead_time_days.
3. estimated_delivery_date = order_date plus lead_time_days days.
4. delivery_status: "on schedule" or "standard" means on_schedule; "delayed" or "backordered" means delayed; "expedited" or "rush" means expedited.
5. warranty_months: copy the integer.
6. warranty_end_date = estimated_delivery_date plus warranty_months months (same day of month, clamped to month end).
7. service_contract: "no service contract" or "none" means none; basic, extended, premium as stated.
8. service_contract_end_date = estimated_delivery_date plus service contract months. If service_contract is none, use estimated_delivery_date.
9. Copy every number exactly. When removing thousands separators, keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or alter customer or product names.
- Do not compute the warranty from the order date; it runs from the delivery date.

## Examples

### Example 1
Input: Harbor Supply Co ordered Spectrum Gas Analyzer X200 on 2026-02-10 with 21 days lead time, on schedule, 24 month warranty, extended service contract for 36 months.
Output: {"customer_name": "Harbor Supply Co", "product_name": "Spectrum Gas Analyzer X200", "estimated_delivery_date": "2026-03-03", "delivery_status": "on_schedule", "warranty_end_date": "2028-03-03", "warranty_months": 24, "service_contract": "extended", "service_contract_end_date": "2029-03-03"}
