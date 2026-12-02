---
name: s0088
description: Check each monitored cash-flow and reserve item against its legal or regulatory limit and report compliance status.
---

# Compliance Monitoring of Financial Activity (Project 90, <= 3B Tier)

## Output Format

Return one JSON object. No markdown fences, no prose.

{"entity": "<entity copied exactly>", "period": "<period copied exactly>", "overall_compliant": true or false, "items": [{"name": "<requirement name copied exactly>", "status": "compliant" or "non_compliant"}]}

## Steps

1. Copy entity and period exactly as written, keeping original capitalization.
2. For each requirement in the record, read its kind, limit and observed value.
3. Status rule:
   - kind minimum: compliant only if observed is greater than or equal to limit. Otherwise non_compliant.
   - kind maximum: compliant only if observed is less than or equal to limit. Otherwise non_compliant.
4. Reserve check: if the record states a reserve balance and a required minimum, the balance must be at least the minimum; otherwise add an item named "Reserve minimum" with status non_compliant.
5. overall_compliant is true only when every item is compliant.
6. Remove thousands separators from numbers: 233,000 becomes 233000. Keep every digit.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not mark a value compliant when it equals a maximum only by rounding; use the exact stated numbers.
- Do not copy enum words from the everyday meaning of the label; "minimum" means the observed value must be at least the limit.
- Do not invent requirements that the record does not list.

## Examples

### Example 1
Input: Entity Harbor Supply Co, period Q3 2025. Reserve balance 94,000, required minimum 90,000. Requirement "Minimum operating reserve", kind minimum, limit 90000, observed 94000.
Output:
{"entity": "Harbor Supply Co", "period": "Q3 2025", "overall_compliant": true, "items": [{"name": "Minimum operating reserve", "status": "compliant"}]}

### Example 2
Input: Requirement "Maximum short-term debt ratio", kind maximum, limit 0.3, observed 0.35.
Output item: {"name": "Maximum short-term debt ratio", "status": "non_compliant"}
