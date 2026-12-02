---
name: s0822
description: Produce a scheduled MRI appointment record for a research subject or clinical patient from a scheduling request.
---

# Schedule MRI Appointments (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no fences, no prose:
{"patient_name": "...", "scan_type": "research|clinical", "date": "YYYY-MM-DD", "start_time": "YYYY-MM-DDTHH:MM:SSZ", "duration_minutes": N, "room": "..."}

## Steps

1. Copy the patient or subject name exactly, with original capitalization.
2. Set scan_type to research if the request names a research subject or study; otherwise clinical.
3. Set date to the requested date.
4. Set start_time to the requested date at the earliest acceptable hour, seconds 00, UTC Z.
5. Copy duration_minutes and room exactly.

## Traps

- Do not wrap output in fences.
- Keep every digit when reading numbers.

## Example

Input: Harbor Supply Co, research subject, requested 2026-03-14, earliest hour 9, 45 minutes, room MRI-2.
Output: {"patient_name": "Harbor Supply Co", "scan_type": "research", "date": "2026-03-14", "start_time": "2026-03-14T09:00:00Z", "duration_minutes": 45, "room": "MRI-2"}
