---
name: s0854
description: Review one MRI order requisition packet and output a JSON decision on whether the prescribed exam can be confirmed.
---

# MRI Order Review (Project 90, <= 3B Tier)

You get one packet: an order requisition, a lab line (eGFR) and an RIS schedule entry.
You check the physician's order and decide if the exam can be confirmed.
Reply with ONE JSON object. No ``` fences. No extra words.

## Output Format

{"order_number": "...", "prescribed_region": "...", "prescribed_contrast": "...", "signature_check": "...", "indication_check": "...", "laterality_check": "...", "order_date_check": "...", "contrast_safety_check": "...", "schedule_check": "...", "decision": "..."}

Allowed values:
- prescribed_region: brain, cervical_spine, lumbar_spine, knee, shoulder, abdomen
- prescribed_contrast: no_contrast, with_contrast, both
- signature_check, indication_check, order_date_check, schedule_check: pass or fail
- laterality_check, contrast_safety_check: pass, fail or not_needed
- decision: confirm_exam, return_to_physician, hold_contrast_safety, correct_schedule

## Steps (do in order)

1. order_number: copy it character for character from the requisition (example `ORD-70412`). Keep capitals and dashes.
2. prescribed_region: the body part in the ORDER (not the schedule). C-spine = cervical_spine, L-spine = lumbar_spine, head = brain.
3. prescribed_contrast from the ORDER:
   - "without and with" or "w/o and w/" or "pre and post" = both (check this one FIRST)
   - "without contrast", "w/o", "non-contrast" = no_contrast
   - "with contrast", "with IV contrast" = with_contrast
4. signature_check: pass if the order says electronically signed / e-signed. fail if it says NOT SIGNED, unsigned or signature missing.
5. indication_check: pass if a clinical indication / reason for exam is written. fail if it is "not provided" or blank.
6. laterality_check:
   - region is not knee and not shoulder: not_needed
   - knee or shoulder and the order says left, right or bilateral: pass
   - knee or shoulder and side not stated / blank: fail
7. order_date_check: days = exam date minus order date (both YYYY-MM-DD).
   pass if days is 0 to 90 inclusive. fail if more than 90, or if the exam date is before the order date.
   Count days: days left in the order month + full months in between (use real month lengths) + day number of the exam date.
8. contrast_safety_check:
   - prescribed_contrast is no_contrast: not_needed
   - otherwise eGFR below 30: fail. eGFR 30 or higher: pass (30 itself is pass).
9. schedule_check: compare ORDER with the RIS SCHEDULE entry.
   pass only if region is the same AND contrast is the same AND (if region is knee or shoulder) side is the same. Otherwise fail.
10. decision: take the FIRST rule that fits:
   a. signature_check, indication_check, laterality_check or order_date_check is fail -> return_to_physician
   b. contrast_safety_check is fail -> hold_contrast_safety
   c. schedule_check is fail -> correct_schedule
   d. otherwise -> confirm_exam

## Traps (Do Not Do These)

- Do not take the region or contrast from the schedule line for prescribed_*; use the order.
- "without and with contrast" is both, NOT with_contrast.
- eGFR 30 is pass. Only 29 or lower fails.
- Do not use laterality fail for spine, brain or abdomen: that is not_needed.
- Do not add keys, notes or explanations.

## Example 1
Input:
MRI ORDER REQUISITION   Order No: ORD-70412
Patient: Dana Whitfield
Exam requested: MRI right knee without contrast
Clinical indication: medial pain after fall, r/o meniscal tear
Ordered 2025-02-10. Electronically signed by Dr. Ruiz
Lab: eGFR 74 mL/min/1.73m2
RIS booking: MRI knee RT w/o contrast, exam date 2025-03-04

Work: knee, no_contrast, signed, indication given, side right -> pass. Days: 18 left in Feb + 4 = 22 -> pass. No contrast -> not_needed. Schedule same -> pass.
Output:
{"order_number": "ORD-70412", "prescribed_region": "knee", "prescribed_contrast": "no_contrast", "signature_check": "pass", "indication_check": "pass", "laterality_check": "pass", "order_date_check": "pass", "contrast_safety_check": "not_needed", "schedule_check": "pass", "decision": "confirm_exam"}

## Example 2
Input:
REQUISITION ORD-55198  Patient: Mei Lin Okafor
Order: MRI abdomen without and with contrast
Clinical indication: liver lesion follow-up
Ordered 2025-05-02. Signature missing
eGFR 24 mL/min/1.73m2
RIS booking: MRI abdomen with contrast, exam date 2025-05-20

Work: abdomen, both. Unsigned -> fail. Days: 29 left in May + 20 = wrong; order day 2 to 20 = 18 days -> pass. Contrast and eGFR 24 -> fail. Booked contrast differs -> fail. Rule a applies.
Output:
{"order_number": "ORD-55198", "prescribed_region": "abdomen", "prescribed_contrast": "both", "signature_check": "fail", "indication_check": "pass", "laterality_check": "not_needed", "order_date_check": "pass", "contrast_safety_check": "fail", "schedule_check": "fail", "decision": "return_to_physician"}
