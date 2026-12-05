---
name: s1485
description: Check a carrier's operating rules, employee qualification guidelines, and training/testing program against listed regulation requirements and report per-requirement compliance.
---

# Carrier Operating Rules Compliance Check (Project 90, <= 3B Tier)

## Output Format

Output ONE JSON object and nothing else. No markdown fences, no prose.

{"program_name": "<program name>", "findings": [{"requirement_id": "<id>", "program_element": "<element>", "status": "<status>"}], "compliant_count": <integer>, "non_compliant_count": <integer>}

- program_element: one of operating_rules, qualification_guidelines, training_program, testing_program, absent.
- status: one of compliant, non_compliant, not_addressed.

## Steps

1. Read the program name exactly as printed. Copy it with its original capitalization.
2. For each requirement listed, find the matching program section.
3. If the requirement is not covered anywhere in the program, set program_element to "absent" and status to "not_addressed".
4. Otherwise set program_element to the program part that covers it.
5. Status is "compliant" when the program meets the standard as stated (meets_standard is yes). Status is "non_compliant" when it does not meet the standard (meets_standard is no).
6. Keep findings in the same order the requirements are listed.
7. compliant_count is the number of findings with status compliant. non_compliant_count is the number with status non_compliant. Do not count not_addressed in either.
8. Count the findings and check both counts before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent requirement IDs that are not in the input.
- Do not treat a partially covered requirement as compliant unless the input says it meets the standard.
- Do not drop any requirement from findings.

## Examples

### Example 1
Input: Program "Harbor Freight Rail Operating Rules". R-4.2 qualification present, meets standard yes. R-7.1 testing absent, meets standard no.
Output:
{"program_name": "Harbor Freight Rail Operating Rules", "findings": [{"requirement_id": "R-4.2", "program_element": "qualification_guidelines", "status": "compliant"}, {"requirement_id": "R-7.1", "program_element": "absent", "status": "not_addressed"}], "compliant_count": 1, "non_compliant_count": 0}

### Example 2
Input: Program "Northline Operating Rules". R-2.1 operating rules partial, meets standard no. R-3.4 training present, meets standard yes.
Output:
{"program_name": "Northline Operating Rules", "findings": [{"requirement_id": "R-2.1", "program_element": "operating_rules", "status": "non_compliant"}, {"requirement_id": "R-3.4", "program_element": "training_program", "status": "compliant"}], "compliant_count": 1, "non_compliant_count": 1}
