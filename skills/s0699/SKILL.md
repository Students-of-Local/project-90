---
name: s0699
description: Audit a preschool special education student record packet for completeness and accuracy against district rules and return a structured status.
---

# Student Record Audit (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no markdown fences, no prose:

{"student_id": "...", "record_status": "...", "missing_items": [...], "inconsistent_items": [...], "total_service_minutes_logged": 0, "total_service_minutes_required": 0}

## Steps

1. Read the packet. Note the student ID exactly as written (for example `PS-40182`). Copy it character for character, keeping capitalization.
2. Check the three required items: IEP date, parent signature, evaluation report. A required item is "absent" if the packet says it is missing, unsigned, or not on file. Otherwise it is present.
3. Add each absent item to missing_items using these names: iep_date, parent_signature, evaluation_report, service_log, progress_note, consent_form.
4. Check consistency: a date that disagrees between the IEP and a log entry is date_mismatch; a name spelled differently across documents is name_mismatch; a period with no service entry is missing_entry_for_period; service minutes that disagree with the IEP requirement is service_minutes_mismatch.
5. Sum all service log minutes. Remove thousands separators but keep every digit: `1,200` becomes `1200`, `12,450` becomes `12450`.
6. Set record_status:
   - complete_and_accurate: no missing items and no inconsistent items.
   - incomplete: missing items only.
   - inconsistent: inconsistent items only.
   - incomplete_and_inconsistent: both.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write the student ID in lowercase or drop its prefix.
- Do not treat an item as present just because a field is blank; blank means absent.
- Do not drop digits when removing commas: `233,000` is `233000`, not `23300`.
- Do not invent items not stated in the packet.

## Examples

### Example 1
Input: Student PS-40182 (Mara Velden). IEP dated 2026-01-09. Parent signature absent. Evaluation report on file. Required 120 min/week; logged entries total 90.
Output:
{"student_id": "PS-40182", "record_status": "incomplete", "missing_items": ["parent_signature"], "inconsistent_items": ["service_minutes_mismatch"], "total_service_minutes_logged": 90, "total_service_minutes_required": 120}

### Example 2
Input: Student PS-17305 (Dane Okonkwo). All three required items present. Service log totals 1,200 minutes; IEP requires 1200 minutes. No inconsistencies.
Output:
{"student_id": "PS-17305", "record_status": "complete_and_accurate", "missing_items": [], "inconsistent_items": [], "total_service_minutes_logged": 1200, "total_service_minutes_required": 1200}
