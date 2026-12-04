---
name: s0822
description: Schedule an MRI appointment for a research subject or clinical patient from a scheduling request.
---

# MRI Appointment Scheduling

You only extract facts. A script (render.py) does the time arithmetic and builds the final record.

## Output Format

Return one JSON object, no code fences, no prose, exactly these fields:

{"subject_name": "<name>", "subject_type": "research_subject" or "clinical_patient", "scanner": "<scanner>", "start_time": "<window start>", "scan_minutes": <integer>, "prep_minutes": <integer>}

Do NOT output prep_start_time or end_time. Do not do any time arithmetic.

## Steps

1. subject_name: copy the person's name character for character, keeping capital letters (e.g. `Corwin Adeyemi`).
2. scanner: copy the scanner name EXACTLY as written in the input, character for character. Never add words and never drop words. Do NOT append the word `Scanner` unless the input itself has it right after the model name. If the input says `Tarsen 1.5T`, output `Tarsen 1.5T`. If the input says `Quillon 3T Scanner`, output `Quillon 3T Scanner`.
3. subject_type:
   - `research_subject` ONLY if the input says "research subject", "study participant" or "enrolled in the study".
   - `clinical_patient` in every other case, including "patient referral", "referred by", "clinical patient".
   - Words like "referred by" mean clinical_patient, never research_subject.
4. start_time: copy the START of the window (the first time in the window), format YYYY-MM-DDTHH:MM:SSZ. Do not use the window end, and do not change it.
5. scan_minutes: the scan duration as a plain integer ("Scan min 75" -> 75).
6. prep_minutes: the prep duration as a plain integer ("Prep min 10" -> 10; "Prep min 0" -> 0).

## Traps

- No code fences, no extra fields.
- Numbers are plain integers, keep every digit.
- start_time is the window start, not the end, not the date alone.
- The scanner is copied, not completed: do not add `Scanner` to it.

## Examples

Input: Harbor Ridge: Subject Orrin Vautrin, research subject, window 2026-03-14T09:00:00Z to 2026-03-14T12:00:00Z, scan 45 minutes, prep 15 minutes, scanner Quillon 3T Scanner.
Output: {"subject_name": "Orrin Vautrin", "subject_type": "research_subject", "scanner": "Quillon 3T Scanner", "start_time": "2026-03-14T09:00:00Z", "scan_minutes": 45, "prep_minutes": 15}

Input: | Subject | Ilse Marrante |
| Status | referred by |
| Window | 2026-01-09T08:00:00Z - 2026-01-09T11:00:00Z |
| Scan min | 60 |
| Prep min | 30 |
| Scanner | Brenmoor 3T |
Output: {"subject_name": "Ilse Marrante", "subject_type": "clinical_patient", "scanner": "Brenmoor 3T", "start_time": "2026-01-09T08:00:00Z", "scan_minutes": 60, "prep_minutes": 30}

Input: Packet item 1: referral note, study participant, for the subject Harbor Supply Co.
Packet item 2: window 2026-02-10T13:00:00Z to 2026-02-10T16:00:00Z.
Packet item 3: scan 30 min, prep 10 min, scanner Tarsen 1.5T.
Output: {"subject_name": "Harbor Supply Co", "subject_type": "research_subject", "scanner": "Tarsen 1.5T", "start_time": "2026-02-10T13:00:00Z", "scan_minutes": 30, "prep_minutes": 10}
