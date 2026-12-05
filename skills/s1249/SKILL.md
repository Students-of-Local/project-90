---
name: s1249
description: Verify a license application for completeness and accuracy and decide whether the applicant qualifies.
---

# License Application Verification (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences, no prose.

{"applicant_name": "...", "license_type": "...", "complete": "yes|no", "accurate": "yes|no", "qualified": "yes|no", "missing_fields": 0, "issues": []}

## Steps

1. Copy applicant_name and license_type exactly as written in the input, keeping original capitalization.
2. complete: "yes" if every required field is filled in, otherwise "no". missing_fields is the number of required fields not filled in (total minus complete).
3. accurate: "yes" if the application contains no recorded errors, otherwise "no".
4. qualified: "yes" only if the applicant meets ALL of the following: age is at least minimum_age; if residency is required the applicant is a resident; fee paid equals fee required; background check is cleared. Otherwise "no".
5. issues: list every failed rule from this set, once each: incomplete_fields (if complete is no), underage, residency_not_met, fee_short, background_not_cleared. Use [] if none.
6. Check every constraint before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of names. Copy them character for character.
- Remove commas from dollar amounts when reading them: 1,200 becomes 1200.
- "minimum_age" of 18 means age 18 qualifies; only ages below it fail.
- A background check that is pending is not cleared.

## Examples

### Example 1
Input: Applicant Maren Tollis, Marriage License, 11 of 12 required fields complete, age 17, minimum age 18, no residency requirement, fee paid 75 of 75, background check cleared.
Output:
{"applicant_name": "Maren Tollis", "license_type": "Marriage License", "complete": "no", "accurate": "yes", "qualified": "no", "missing_fields": 1, "issues": ["incomplete_fields", "underage"]}

### Example 2
Input: Applicant Dov Harrow Jr, Firearms Dealer License, all 8 required fields complete, age 34, minimum age 21, residency required and applicant is a resident, fee paid 250 of 250, background check cleared.
Output:
{"applicant_name": "Dov Harrow Jr", "license_type": "Firearms Dealer License", "complete": "yes", "accurate": "yes", "qualified": "yes", "missing_fields": 0, "issues": []}
