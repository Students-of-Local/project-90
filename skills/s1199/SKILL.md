---
name: s1199
description: Complete a postal form (change of address, theft or loss of mail, or special service) as a JSON object.
---

# Postal Form Completion (s1199)

## Output Format

Return exactly one JSON object with keys form_type, customer_name, effective_date, service_level, tracking_number. No markdown fences, no prose.

## Steps

1. Find the request category: change of address, theft or loss, or special service.
2. Copy the customer name exactly as written, keeping capitalization.
3. Write the effective date as YYYY-MM-DD.
4. Set service_level to registered, priority, or none.
5. Copy the tracking number exactly as written. Use NONE if there is none.

## Traps

- Do not wrap output in code fences.
- Do not add keys beyond the five listed.
- Do not change capitalization of names.

## Examples

Input: Change of address request for Maria Ostrowski, effective 14 March 2026, no special service, no tracking number.
Output: {"form_type": "address_change", "customer_name": "Maria Ostrowski", "effective_date": "2026-03-14", "service_level": "none", "tracking_number": "NONE"}

Input: Registered mail claim by Harbor Supply Co, tracking 9405 5036 9930 0000 1234 56, effective 2026-01-09.
Output: {"form_type": "special_service", "customer_name": "Harbor Supply Co", "effective_date": "2026-01-09", "service_level": "registered", "tracking_number": "9405 5036 9930 0000 1234 56"}
