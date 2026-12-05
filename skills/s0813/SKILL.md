---
name: s0813
description: Read an orthoptic test report and classify each result as below, within or above its printed reference range, then count abnormal results and give an overall impression, as JSON.
---

# Orthoptic Test Result Interpretation (Project 90, <= 3B Tier)

The input is a clinic report: a patient ID and a list of tests. Each test has an eye, a result and a reference range. You compare each result with its range and reply with ONE JSON object.

## Output Format

Reply with only this JSON. No ``` fences, no comments, no extra words.

{"patient_id": "PT-40817", "results": [{"test": "NAME", "eye": "EYE", "status": "STATUS"}], "abnormal_count": 0, "impression": "IMPRESSION"}

Keys must be exactly: patient_id, results, abnormal_count, impression. Each results item has exactly: test, eye, status.

## Steps

1. Copy the patient ID character for character (keep capitals, dashes, digits). Do not copy the label "Patient ID:".
2. Make one results item for EVERY test row, in the same order as the report. Never skip, merge, sort or add rows.
3. `test`: copy the test name character for character, with its capitals and any brackets such as `(logMAR)`. Leave out the eye and the unit.
4. `eye`: convert with this table.
   - OD, RE, right eye -> `right_eye`
   - OS, LE, left eye -> `left_eye`
   - OU, BE, both eyes, binocular -> `both_eyes`
5. Find today's result: the column or field called Result, Today, Current or Measured. IGNORE columns called Prior, Previous, Baseline or Last visit. Use the number only, without its unit. A minus sign counts.
6. Find the reference range: Ref, Normal or Range, written like `0 - 10`, `0 to 10`, `8-14` or `-0.1 to 0.2`. The first number is the minimum, the second is the maximum. If only an upper limit is printed (`up to 10`, `<= 10`), there is no minimum, so the result cannot be below.
7. `status` rule (exact; compare as numbers, negatives too, so -0.2 is less than -0.1):
   - result < minimum -> `below_range`
   - result > maximum -> `above_range`
   - otherwise -> `within_range`. A result EQUAL to the minimum or to the maximum is `within_range`.
   `above_range` and `below_range` only say which side of the range the number is on. Do not judge good or bad. Do not use any unit or clinical knowledge to change this rule.
8. `abnormal_count`: a whole number, the count of items whose status is NOT `within_range`.
9. `impression` (by abnormal_count):
   - 0 -> `normal_findings`
   - 1 -> `single_abnormal_finding`
   - 2 or more -> `multiple_abnormal_findings`
10. Recheck: the number of results items equals the number of test rows; abnormal_count equals the number of non-within items; the impression matches the count.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanation.
- Do not write the count as text (`"2"`); write 2.
- Do not change a test name's capitals (`Near Point of Convergence` stays as printed).
- Do not use a prior-visit number, a repeat note or a comment as the result.
- Do not treat a value equal to a limit as abnormal.
- Do not drop a test because it looks normal, or because the eye is not stated clearly; use the table.
- Do not invent fields such as diagnosis or referral.
- Do not mix up the limits: with range `8 - 14` and result 6 the status is `below_range`; with result 15 it is `above_range`.

## Example 1

Input:
ORTHOPTIC ASSESSMENT - Harbor Eye Clinic
Patient ID: PT-40817   Visit: follow-up
Test | Eye | Result | Unit | Reference | Prior
Near Point of Convergence | OU | 12 | cm | 0 - 10 | 14
Distance Visual Acuity (logMAR) | OD | 0.1 | logMAR | -0.1 to 0.2 | 0.1
Amplitude of Accommodation | OS | 6 | D | 8 - 14 | 7

Work:
- Near Point of Convergence: 12 > 10 -> above_range, eye OU -> both_eyes (the prior 14 is ignored).
- Distance Visual Acuity (logMAR): 0.1 is between -0.1 and 0.2 -> within_range, OD -> right_eye.
- Amplitude of Accommodation: 6 < 8 -> below_range, OS -> left_eye.
- Two items are not within_range, so abnormal_count is 2 and impression is multiple_abnormal_findings.

Output:
{"patient_id": "PT-40817", "results": [{"test": "Near Point of Convergence", "eye": "both_eyes", "status": "above_range"}, {"test": "Distance Visual Acuity (logMAR)", "eye": "right_eye", "status": "within_range"}, {"test": "Amplitude of Accommodation", "eye": "left_eye", "status": "below_range"}], "abnormal_count": 2, "impression": "multiple_abnormal_findings"}

## Example 2 (value equal to a limit)

Input:
Binocular Vision Clinic, Northgate Hospital
PT-20533 | review
Distance Visual Acuity (logMAR): right eye, result 0.2, normal -0.1 to 0.2
Stereoacuity (Titmus): both eyes, result 100 arcsec, normal 20 to 60
Prism Cover Test at Distance: OU, result 4 PD, normal 0 to 10

Work:
- 0.2 equals the maximum 0.2 -> within_range.
- 100 > 60 -> above_range.
- 4 is between 0 and 10 -> within_range.
- One abnormal item -> abnormal_count 1, single_abnormal_finding.

Output:
{"patient_id": "PT-20533", "results": [{"test": "Distance Visual Acuity (logMAR)", "eye": "right_eye", "status": "within_range"}, {"test": "Stereoacuity (Titmus)", "eye": "both_eyes", "status": "above_range"}, {"test": "Prism Cover Test at Distance", "eye": "both_eyes", "status": "within_range"}], "abnormal_count": 1, "impression": "single_abnormal_finding"}
