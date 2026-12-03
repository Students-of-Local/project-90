---
name: s0800
description: Summarize a neurodiagnostic test record into a report addressed to the referring physician.
---

# Submit Neurodiagnostic Report to Physician (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:
addressee, patient_ref, study_type, study_date, results, overall_impression

No markdown fences. No prose before or after the JSON.

## Steps

1. Copy `addressee` exactly from the referring physician line (keep the title, e.g. `Dr. Maren Okafor`).
2. Copy `patient_ref` exactly as written (e.g. `NR-30982`).
3. Copy `study_type` exactly as written, keeping original capitalization.
4. Write `study_date` as `YYYY-MM-DD`.
5. For each measurement, in input order, make one entry in `results`:
   - `name` copied exactly, `value` as a number (remove thousands separators, keep every digit), `unit` copied exactly.
   - `status` is `normal`, `abnormal`, or `borderline` from the status the record gives.
6. `overall_impression` is `normal`, `abnormal`, or `inconclusive` from the record's overall impression.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names, units or the patient reference.
- When removing thousands separators, keep every digit: `1,250` becomes `1250`.
- Do not invent measurements that are not in the record.
- `status` and `overall_impression` must be exactly one of the listed enum values.

## Examples

### Example 1
Input:
Study: Nerve Conduction Study on 2026-02-11. Referring physician: Dr. Maren Okafor. Patient ref NR-30982.
Measurements: Median motor distal latency 6.8 ms (within normal); Ulnar sensory amplitude 4.1 uV (abnormal).
Overall: abnormal study.

Output:
{"addressee": "Dr. Maren Okafor", "patient_ref": "NR-30982", "study_type": "Nerve Conduction Study", "study_date": "2026-02-11", "results": [{"name": "Median motor distal latency", "value": 6.8, "unit": "ms", "status": "normal"}, {"name": "Ulnar sensory amplitude", "value": 4.1, "unit": "uV", "status": "abnormal"}], "overall_impression": "abnormal"}
