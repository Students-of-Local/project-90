---
name: s1309
description: Sign overhaul documents for equipment replaced or repaired, from a repair log.
---

# Sign Overhaul Documents (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no extra prose:

{"equipment": "...", "work_performed": "replaced" or "repaired", "work_date": "YYYY-MM-DD", "signed_by": "...", "sign_off_status": "signed" or "unsigned"}

## Steps

1. Find the equipment name or asset tag. Copy it character for character, keeping its capitalization.
2. Decide work_performed. Use "replaced" if the log says replaced or replacement. Use "repaired" if the log says repaired or repair.
3. Find the completion date. Write it as YYYY-MM-DD.
4. Find the technician name. Copy it character for character, keeping its capitalization.
5. Decide sign_off_status. Use "signed" if the log says signed off, signed by, or signature. Use "unsigned" if the log says unsigned, not signed, or pending signature.
6. Check every key is present and every value matches the rules above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the case of names. "Chiller Unit CH-4" stays "Chiller Unit CH-4".
- "Replacement" means "replaced", not "repaired".
- "Pending signature" means "unsigned".

## Examples

### Example 1
Input: Log entry: Chiller Unit CH-4 was replaced on 2026-02-11 by Dana Whitfield. Overhaul document signed off.
Output:
{"equipment": "Chiller Unit CH-4", "work_performed": "replaced", "work_date": "2026-02-11", "signed_by": "Dana Whitfield", "sign_off_status": "signed"}

### Example 2
Input: Pump P-17 repaired 2026-05-03, technician Omar Haddad. Document pending signature.
Output:
{"equipment": "Pump P-17", "work_performed": "repaired", "work_date": "2026-05-03", "signed_by": "Omar Haddad", "sign_off_status": "unsigned"}
