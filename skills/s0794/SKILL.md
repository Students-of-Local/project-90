---
name: s0794
description: Turn a radiology procedure log into a JSON record documenting performance, interpretation and outcome of every procedure.
---

# Procedure Documentation (Project 90, <= 3B Tier)

Output ONE JSON object. No ``` fences, no extra words.

## Output skeleton

    {"report_id":"...","procedures":[{"procedure":"...","status":"...","interpretation":"...","dose_flag":"...","outcome":"...","follow_up":"..."}],"performed_count":0,"contrast_total_ml":0}

## Steps

1. report_id: copy the accession number character for character (e.g. ACC-20417).
2. One entry in procedures for EVERY procedure line, in log order. Never skip or reorder.
3. procedure: copy the name exactly, same capitalization (e.g. CT-Guided Lung Biopsy). No numbering.
4. status (from the wording):
   - completed = "technically successful" / "completed"
   - aborted = "stopped early" / "aborted"
   - cancelled = "not performed" / "cancelled"
5. interpretation (from the impression):
   - normal = "no abnormality"; benign = "benign"; suspicious = "suspicious" / "highly suspicious";
   - indeterminate = "indeterminate" / "cannot exclude"
   - not_applicable = status is cancelled, OR "no images obtained" / "not assessed".
6. dose_flag: compare the procedure's mGy with the dose alert level.
   above_alert ONLY if mGy is strictly greater than the alert. Equal or lower = at_or_below_alert.
7. outcome: no_complication = none; minor_complication = minor (e.g. small hematoma);
   major_complication = major (e.g. pneumothorax requiring chest tube).
8. follow_up: take the FIRST rule that fits:
   1. status cancelled -> reschedule
   2. outcome major_complication -> urgent_review
   3. interpretation suspicious -> tumor_board
   4. interpretation indeterminate -> repeat_imaging
   5. outcome minor_complication -> observation
   6. otherwise -> routine
9. performed_count: number of procedures whose status is NOT cancelled.
10. contrast_total_ml: add the contrast mL of ALL procedures (digits only, 0 if none).

## Traps

- "aborted" still counts as performed. Only cancelled does not.
- Do not drop cancelled procedures; they still get an entry.
- Do not write units or words inside numbers. Numbers have no quotes.
- Use only the listed enum words, with underscores exactly as shown.
- A dose of 500 with alert 500 is at_or_below_alert.

## Example

Input:

    Accession ACC-20417 | Dose alert level: 500 mGy
    1. CT-Guided Lung Biopsy - technically successful. Contrast 0 mL. Air kerma 120.5 mGy. Impression: highly suspicious for malignancy. Complication: none.
    2. Renal Artery Angiogram - stopped early. Contrast 80 mL. Air kerma 560.0 mGy. Impression: indeterminate. Complication: small hematoma.
    3. Liver Biopsy - not performed. Contrast 0 mL. Air kerma 0 mGy. Impression: no images obtained. Complication: none.

Output:

    {"report_id":"ACC-20417","procedures":[{"procedure":"CT-Guided Lung Biopsy","status":"completed","interpretation":"suspicious","dose_flag":"at_or_below_alert","outcome":"no_complication","follow_up":"tumor_board"},{"procedure":"Renal Artery Angiogram","status":"aborted","interpretation":"indeterminate","dose_flag":"above_alert","outcome":"minor_complication","follow_up":"repeat_imaging"},{"procedure":"Liver Biopsy","status":"cancelled","interpretation":"not_applicable","dose_flag":"at_or_below_alert","outcome":"no_complication","follow_up":"reschedule"}],"performed_count":2,"contrast_total_ml":80}
