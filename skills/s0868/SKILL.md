---
name: s0868
description: Return a dictated medical report as a structured packet ready for physician review and signature.
---

# Return Dictated Report for Physician Signature (Project 90)

## Output Format

Output exactly one JSON object with these keys, in this order, and nothing else. No code fences, no prose.

{"patient_name": "...", "record_number": "...", "encounter_date": "YYYY-MM-DD", "physician_name": "...", "report_type": "...", "report_text": "...", "delivery_channel": "...", "status": "pending_signature"}

## Steps

1. Copy patient_name exactly as written in the header, keeping original capitalization. Do not add titles.
2. Copy record_number exactly, with the MRN prefix removed.
3. Convert the encounter date to YYYY-MM-DD.
4. Copy physician_name exactly, with "Dr." removed.
5. Pick report_type: operative, discharge_summary, consultation, progress_note, or radiology.
6. Copy report_text exactly as dictated, without the header lines.
7. Pick delivery_channel: printed or electronic.
8. Set status to "pending_signature".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names. Keep "Marisol Quintero" as written.
- Do not drop any digits from the record number.
- Do not add fields beyond the eight listed.

## Examples

### Example 1
Input:
Header: Patient: Marisol Quintero, MRN K-40817, Date of service 02/11/2026, Dr. Hollis Brandt. Operative report, delivery: electronic.
Dictation: Procedure performed: laparoscopic cholecystectomy. Findings unremarkable.
Output:
{"patient_name": "Marisol Quintero", "record_number": "K-40817", "encounter_date": "2026-02-11", "physician_name": "Hollis Brandt", "report_type": "operative", "report_text": "Procedure performed: laparoscopic cholecystectomy. Findings unremarkable.", "delivery_channel": "electronic", "status": "pending_signature"}
