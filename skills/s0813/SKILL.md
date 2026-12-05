---
name: s0813
description: Read an orthoptic assessment record and classify each test reading as normal, borderline or abnormal, then give counts and the overall recommendation as JSON.
---

# Orthoptic Test Result Interpretation (Project 90, <= 3B Tier)

Input: a clinic assessment record with a patient id, an age, and 1 to 6 test readings.
Output: one JSON object. Nothing else.

## Output Format

No ``` fences. No extra words. Keys in this order:

{"patient_id": "<copied exactly>", "results": [{"test": "<code>", "interpretation": "<word>"}], "abnormal_count": 0, "borderline_count": 0, "overall": "<code>"}

- One entry in `results` for every test line, in the same order as the record.
- `patient_id`: copy character for character, same capital letters, hyphens and digits.

## Test codes (write the code, never the long name)

| the record says | code |
|---|---|
| near point of convergence, NPC break (cm) | npc_break_cm |
| cover test at distance, 6 m (prism dioptres) | distance_deviation_pd |
| cover test at near, 33 cm (prism dioptres) | near_deviation_pd |
| stereoacuity, Titmus, TNO (seconds of arc) | stereoacuity_arcsec |
| visual acuity, worse eye (logMAR) | va_worse_eye_logmar |
| amplitude of accommodation, push-up (dioptres) | accommodation_amplitude_d |

## Limits (these exact rules; edges are inclusive)

Use the first row that fits, top to bottom: normal, then borderline, else abnormal.

| code | normal if | borderline if | abnormal if |
|---|---|---|---|
| npc_break_cm | value <= 6 | value <= 10 | value > 10 |
| distance_deviation_pd | size <= 4 | size <= 10 | size > 10 |
| near_deviation_pd | size <= 6 | size <= 15 | size > 15 |
| stereoacuity_arcsec | value <= 60 | value <= 200 | value > 200 |
| va_worse_eye_logmar | value <= 0.10 | value <= 0.30 | value > 0.30 |
| accommodation_amplitude_d | value >= MIN | value >= MIN - 2 | value < MIN - 2 |

- "size" means ignore the sign: -12 and +12 are both size 12. Only the two deviation tests use size.
- MIN = 15 - (0.25 x age in years). Age 8: 15 - 2 = 13. Age 40: 15 - 10 = 5. Age 9: 15 - 2.25 = 12.75.
- Word meanings here are rule-based: "borderline" means ONLY "above the normal limit but not above the borderline limit". A value exactly on a limit belongs to the lower (better) group. A bigger logMAR number or bigger stereo number is worse.

## Steps

1. Copy the patient id.
2. Find the age. Find every test line. Note its code and number.
3. For each test, apply its row in the Limits table. Write `normal`, `borderline` or `abnormal`.
4. Count how many are `abnormal` and how many are `borderline`.
5. Pick `overall`:
   - abnormal_count is 1 or more: `refer_ophthalmologist`
   - else borderline_count is 1 or more: `recheck_3_months`
   - else: `no_further_action`
6. Re-read: results has one entry per test, counts match the entries, overall follows step 5.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not write long test names; use the codes only.
- Do not drop, add or reorder tests.
- Do not treat a negative deviation as smaller. -12 is size 12 and abnormal at distance.
- Do not use the age for any test except accommodation.
- Do not call a value on the limit worse: NPC 6 is normal, NPC 10 is borderline.
- Do not change the patient id (keep `Ward-0417-B`, not `ward-0417-b`).

## Examples

### Example 1
Input:
Orthoptic Assessment - Record OR-20418 - Age 8 y
Near point of convergence (break): 4 cm
Cover test at distance: -3 PD
Titmus stereoacuity: 100 sec arc
Visual acuity worse eye: 0.05 logMAR

Work: NPC 4 <= 6 normal. Distance size 3 <= 4 normal. Stereo 100: above 60, <= 200 borderline. VA 0.05 <= 0.10 normal. Abnormal 0, borderline 1.

Output:
{"patient_id": "OR-20418", "results": [{"test": "npc_break_cm", "interpretation": "normal"}, {"test": "distance_deviation_pd", "interpretation": "normal"}, {"test": "stereoacuity_arcsec", "interpretation": "borderline"}, {"test": "va_worse_eye_logmar", "interpretation": "normal"}], "abnormal_count": 0, "borderline_count": 1, "overall": "recheck_3_months"}

### Example 2
Input:
Binocular Vision Clinic | ID Ward-0417-B | Patient aged 40
Push-up amplitude of accommodation: 2.5 D
NPC break 12 cm
Prism cover test at 33 cm: +8 PD

Work: MIN = 15 - 10 = 5. MIN - 2 = 3. Value 2.5 < 3 abnormal. NPC 12 > 10 abnormal. Near size 8: above 6, <= 15 borderline. Abnormal 2, borderline 1.

Output:
{"patient_id": "Ward-0417-B", "results": [{"test": "accommodation_amplitude_d", "interpretation": "abnormal"}, {"test": "npc_break_cm", "interpretation": "abnormal"}, {"test": "near_deviation_pd", "interpretation": "borderline"}], "abnormal_count": 2, "borderline_count": 1, "overall": "refer_ophthalmologist"}
