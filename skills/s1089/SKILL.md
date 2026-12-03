---
name: s1089
description: Check whether the changes made to a customer case resolved the reported problem and report the verification result.
---

# Verify Customer Problem Resolution (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, and nothing else:

{"case_id": "...", "problem_category": "...", "changes_applied": <integer>, "resolution_status": "..."}

No markdown fences. No prose.

## Steps

1. Read the case id exactly as written. Copy it character for character with its original capitalization.
2. Set problem_category to the enum value whose cue appears in the problem. Use the cue table: billing, delivery, account_access, product_defect.
3. Go through each change line. A change counts as applied only when its status cue is `applied`, `completed` or `done`. The status `not applied`, `pending` or `skipped` does not count. Count the applied changes and write the total as changes_applied.
4. Read the verification line. Set resolution_status to:
   - resolved: the verification says verified, resolved or confirmed.
   - not_resolved: the verification says still failing, not resolved or reproduced.
   - not_checked: the verification says not checked or unverified, or no verification is given.
5. Check the output: all four keys present, changes_applied is a whole number.

## Traps (Do Not Do These)

- Do not count a change whose status is `not applied`, `pending` or `skipped`.
- Do not treat a verifier name as a resolution status.
- Do not write the case id in a different case or with added characters.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: Case CS-40213. Problem: double charge on invoice. Changes: Refund issued (applied); Update billing address (not applied). Verification: Dana Whitfield confirmed the fix.
Output: {"case_id": "CS-40213", "problem_category": "billing", "changes_applied": 1, "resolution_status": "resolved"}

### Example 2
Input: Case CS-77105. Problem: package never arrived. Changes: Reship order to new address (done). Verification: not checked.
Output: {"case_id": "CS-77105", "problem_category": "delivery", "changes_applied": 1, "resolution_status": "not_checked"}
