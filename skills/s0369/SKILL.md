---
name: s0369
description: Rate security controls from a scorecard of performance indicators (target vs measured) and output one JSON object.
---

# Security Control Quality Assessment (Project 90, <= 3B Tier)

## Output Format

One JSON object. No ``` fences, no extra words before or after.

{"assessments":[{"control_name":"<name>","rating":"<rating>"}],"effective_count":0,"needs_improvement_count":0,"ineffective_count":0,"overall":"<overall>"}

- `assessments` has one entry per control, in the same order as the input.
- `control_name`: copy the control's name character for character (keep capitals, ID prefix, spaces).
- `rating` is exactly one of: `effective`, `needs_improvement`, `ineffective`.
- `overall` is exactly one of: `sound`, `needs_work`, `at_risk`.

## Steps

1. For each control find three things: the direction, the target, the measured value.
   - Direction is "higher" if the target says `at least`, `minimum of` or `floor of`.
   - Direction is "lower" if the target says `at most`, `maximum of` or `no more than`.
2. Write numbers without commas or units: `1,250` becomes `1250`, `96.5%` becomes `96.5`. Keep every digit.
3. Rate each control with its rule. Compute the limit first, then compare.
   - Higher direction:
     - `effective` if measured >= target.
     - else `needs_improvement` if measured >= target x 0.9.
     - else `ineffective`.
   - Lower direction:
     - `effective` if measured <= target.
     - else `needs_improvement` if measured <= target x 1.1.
     - else `ineffective`.
   - Equal to a limit counts as passing that limit. Target 0 in the lower direction: any measured above 0 is `ineffective`.
   - `needs_improvement` means a near miss (within 10 percent of the target). It does not mean "fine".
4. Count how many controls got each rating.
5. Set `overall`:
   - `at_risk` if ineffective_count is 1 or more.
   - else `needs_work` if needs_improvement_count is 1 or more.
   - else `sound`.
6. The three counts must add up to the number of controls.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not reorder, drop or rename controls.
- Do not treat a high measured value as good for a lower direction control.
- Do not use the word `within`, `pass` or `fail` as a rating. Use only the three rating words.
- Do not drop digits from numbers: `1,250` is 1250.

## Example 1

Input:
Q2 Security Controls Scorecard - Harbor Supply Co
AC-2 Account Review | accounts reviewed on time (%) | target: at least 95 | measured: 91
SI-2 Patch Management | mean days to patch critical flaws | target: at most 7 | measured: 8
CP-9 Backup Verification | restore tests passed (%) | target: at least 98 | measured: 99

Work:
- AC-2: higher. 95 x 0.9 = 85.5. 91 < 95 but 91 >= 85.5, so needs_improvement.
- SI-2: lower. 7 x 1.1 = 7.7. 8 > 7 and 8 > 7.7, so ineffective.
- CP-9: higher. 99 >= 98, so effective.
- Counts: 1, 1, 1. An ineffective exists, so at_risk.

Output:
{"assessments":[{"control_name":"AC-2 Account Review","rating":"needs_improvement"},{"control_name":"SI-2 Patch Management","rating":"ineffective"},{"control_name":"CP-9 Backup Verification","rating":"effective"}],"effective_count":1,"needs_improvement_count":1,"ineffective_count":1,"overall":"at_risk"}

## Example 2

Input:
Firewall Rules Hygiene: stale rules per 1,000 - maximum of 20 - measured 15
IA-5 MFA Coverage: users enrolled (%) - minimum of 90 - measured 90

Work:
- Firewall Rules Hygiene: lower. 15 <= 20, effective.
- IA-5 MFA Coverage: higher. 90 >= 90, effective.
- Counts: 2, 0, 0. overall sound.

Output:
{"assessments":[{"control_name":"Firewall Rules Hygiene","rating":"effective"},{"control_name":"IA-5 MFA Coverage","rating":"effective"}],"effective_count":2,"needs_improvement_count":0,"ineffective_count":0,"overall":"sound"}
