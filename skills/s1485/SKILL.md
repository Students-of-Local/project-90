---
name: s1485
description: Check a carrier's operating rules, employee qualification guidelines, or training and testing program against regulation requirements and report compliance per requirement.
---

# Carrier Program Compliance Examination (s1485)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"carrier_name": "...", "program_name": "...", "standard_name": "...", "items": [{"requirement_id": "...", "compliance": "compliant"}], "compliant_count": 0, "non_compliant_count": 0}

## Steps

1. Copy carrier_name, program_name, and standard_name exactly as written in the input, keeping original capitalization.
2. List every requirement from the standard in input order. Do not skip or add any.
3. For each requirement, read its program_status.
4. Set compliance to "compliant" only if program_status is "addressed".
5. Set compliance to "non_compliant" if program_status is "partially_addressed" or "not_addressed".
6. compliant_count = number of items with compliance "compliant".
7. non_compliant_count = number of items with compliance "non_compliant".
8. Check that compliant_count + non_compliant_count equals the number of items.

## Traps (Do Not Do These)

- Do not mark "partially_addressed" as compliant. Only "addressed" is compliant.
- Do not drop any requirement from the list.
- Do not change capitalization of carrier, program, or standard names.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input facts: carrier Harbor Supply Co; requirements R1 addressed, R2 partially_addressed, R3 not_addressed.
Output:
{"carrier_name": "Harbor Supply Co", "program_name": "Driver Qualification and Training Manual", "standard_name": "Sample Carrier Safety Standard 391", "items": [{"requirement_id": "R1", "compliance": "compliant"}, {"requirement_id": "R2", "compliance": "non_compliant"}, {"requirement_id": "R3", "compliance": "non_compliant"}], "compliant_count": 1, "non_compliant_count": 2}
