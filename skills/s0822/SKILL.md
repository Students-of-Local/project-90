---
name: s0822
description: Schedule an MRI appointment for a research subject or clinical patient from a scheduling request.
---

# MRI Appointment Scheduling (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no code fences, no prose:
{"subject_name": "<name>", "subject_type": "research_subject" or "clinical_patient", "scanner": "<scanner>", "prep_start_time": "<time>", "start_time": "<time>", "end_time": "<time>"}

## Steps

1. Copy subject_name and scanner exactly as written, keeping original capitalization.
2. Set subject_type to research_subject if the input says research subject or study participant; otherwise clinical_patient.
3. Schedule the scan at the start of the window: start_time = window_start.
4. end_time = start_time plus scan_minutes.
5. prep_start_time = start_time minus prep_minutes.
6. All times use the form YYYY-MM-DDTHH:MM:SSZ.

## Traps

- Do not wrap output in code fences.
- Do not add fields not listed above.
- Keep every digit of a number; do not drop digits.

## Examples

Input: Subject Orrin Vautrin, research subject, window 2026-03-14T09:00:00Z to 2026-03-14T12:00:00Z, scan 45 minutes, prep 15 minutes, scanner Quillon 3T Scanner.
Output: {"subject_name": "Orrin Vautrin", "subject_type": "research_subject", "scanner": "Quillon 3T Scanner", "prep_start_time": "2026-03-14T08:45:00Z", "start_time": "2026-03-14T09:00:00Z", "end_time": "2026-03-14T09:45:00Z"}
