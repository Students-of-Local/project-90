---
name: s0854
description: Confirm a physician's MRI order is complete and safe to schedule, output a structured confirmation.
---

# Review Physician MRI Orders (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with these keys, in this order:
patient_id, exam_type, body_region, contrast_required, order_complete, safety_screen_status, confirmation_status.
No markdown fences. No extra prose.

## Steps

1. Copy patient_id, exam_type, body_region exactly as written, keeping original capitalization.
2. contrast_required is true when the order says "with contrast" or "gadolinium" or "contrast: yes"; otherwise false.
3. order_complete is true only when every required order field is present (fields present equals fields required).
4. safety_screen_status: "cleared" when screen says clear; "needs_review" when screen says flag; "contraindicated" when screen says positive.
5. confirmation_status:
   - "rejected" when contraindicated.
   - "hold" when order_complete is false, or safety_screen_status is needs_review, or contrast_required is true and no renal value is recorded.
   - "confirmed" otherwise.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy strings exactly, including capital letters (e.g. "PT-44817", "MRI Lumbar Spine").
- "confirmed" requires every condition to be fine: a flagged screen is never confirmed.
- Do not invent fields.

## Examples

### Example 1
Input: Patient PT-44817. Order: MRI Lumbar Spine, lumbar spine, without contrast. Fields 5 of 5 present. Screen: clear. eGFR: none.
Output:
{"patient_id": "PT-44817", "exam_type": "MRI Lumbar Spine", "body_region": "lumbar spine", "contrast_required": false, "order_complete": true, "safety_screen_status": "cleared", "confirmation_status": "confirmed"}

### Example 2
Input: Patient PT-90213. Order: MRI Brain, head, with contrast. Fields 4 of 5 present. Screen: clear. eGFR: none.
Output:
{"patient_id": "PT-90213", "exam_type": "MRI Brain", "body_region": "head", "contrast_required": true, "order_complete": false, "safety_screen_status": "cleared", "confirmation_status": "hold"}
