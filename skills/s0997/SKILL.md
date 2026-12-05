---
name: s0997
description: Summarize estimated delivery date, warranty, and service contract for a technical product purchase.
---

# Customer Purchase Information (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: customer, product, estimated_delivery_date, warranty_summary, service_contract. No markdown fences, no extra prose.

## Steps

1. Copy the customer name and product name character for character with their original capitalization.
2. Compute estimated_delivery_date: add ship_days business days (Monday to Friday) to order_date. Write it as YYYY-MM-DD.
3. Set warranty_summary: if warranty_coverage is parts_and_labor, write "<N> years parts and labor". If parts, write "<N> years parts only". If none, write "no warranty". N is warranty_years.
4. Set service_contract: "included" when service_contract is yes, otherwise "not included".
5. Check that the output is valid JSON and uses only the five keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop any digit when copying numbers.
- Do not count weekends as business days.
- The value "included" means the contract is included; do not write "yes".

## Examples

### Example 1
Input: Customer Harbor Supply Co ordered Spectra 400 on 2026-02-10. Estimated 12 business days to ship. Warranty 2 years parts and labor. Service contract purchased.
Output:
{"customer": "Harbor Supply Co", "product": "Spectra 400", "estimated_delivery_date": "2026-02-26", "warranty_summary": "2 years parts and labor", "service_contract": "included"}
