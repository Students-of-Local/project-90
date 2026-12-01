---
name: s0841
description: Compile a patient medical-record entry documenting condition, treatment, record count and status, as strict JSON.
---

# Medical Record Compilation (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else (no fences, no prose):

{"patient_id": "...", "visit_date": "...", "condition": "...", "treatment": "...", "record_count": 0, "record_status": "complete"}

## Steps

1. Read the input. Find the patient id, visit date, condition, treatment, number of record documents, and compilation status.
2. Copy patient_id, visit_date, condition and treatment exactly as written in the input.
3. record_count is an integer (no quotes).
4. record_status must be one of: complete, pending, incomplete. Map cues: "fully compiled"/"complete" -> complete; "awaiting signature"/"pending" -> pending; "missing documents"/"incomplete" -> incomplete.
5. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not listed.
- Do not write record_count as a string.
- Do not paraphrase condition or treatment.

## Examples

### Example 1
Input: Patient PT-1042 seen 2024-03-11 for type 2 diabetes, treated with metformin 500 mg daily. 4 record documents compiled; the record is fully compiled.
Output:
{"patient_id": "PT-1042", "visit_date": "2024-03-11", "condition": "type 2 diabetes", "treatment": "metformin 500 mg daily", "record_count": 4, "record_status": "complete"}

### Example 2
Input: Patient PT-2207 visit 2024-07-02, hypertension, lisinopril 10 mg. 2 documents on file; still awaiting signature.
Output:
{"patient_id": "PT-2207", "visit_date": "2024-07-02", "condition": "hypertension", "treatment": "lisinopril 10 mg", "record_count": 2, "record_status": "pending"}
