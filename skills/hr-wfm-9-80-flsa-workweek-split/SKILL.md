# hr-wfm-9-80-flsa-workweek-split

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
| --- | --- |
| hr-wfm-9-80-flsa-workweek-split | Noon Friday split |
| hr-wfm-attendance-no-call-noshow | No call no show |
| hr-wfm-bilingual-shift-coverage | Bilingual clinic cover |
| hr-wfm-break-relief-floater-sim | Break relief floater |
| hr-wfm-campus-resident-duty-80h | Resident duty cap |
| hr-wfm-clopening-11h-gap-lint | Clopening gap lint |
| hr-wfm-compressed-4x10-election | Four ten election |
| hr-wfm-credential-gated-shifts | Credential gate shift |
| hr-wfm-cross-train-skill-matrix | Skill matrix backup |
| hr-wfm-dot-hos-11h-14h-60h-qa | Driver hours audit |
| hr-wfm-evv-caregiver-gps-tie | EVV unit tie |
| hr-wfm-faa-part117-duty-limits | Crew duty limit |
| hr-wfm-fatigue-night-rotation | Forward night rotation |
| hr-wfm-field-crew-perdiem-zones | Crew per diem |
| hr-wfm-holiday-sign-up-lottery | Holiday lottery fair |
| hr-wfm-interval-shrinkage-audit | Shrinkage interval audit |
| hr-wfm-kiosk-badge-tailgate-qa | Badge tailgate check |
| hr-wfm-labor-law-meal-waiver-qa | Meal waiver bounds |
| hr-wfm-multi-site-labor-charge | Cross store charge |
| hr-wfm-nurse-skillmix-12h-grid | Nurse skill mix |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Example shape

Input:

Task: Noon Friday split
Entity: Sample Works | Date: 2029-01-05
Split: cap=40; split=3.0; rate=27.50
Punches: P9|W1|32.0|6.0; P8|W2|34.0|2.0

Output:

{"task_id":"hr-wfm-9-80-flsa-workweek-split","lines":["Task: Noon Friday split","Entity: Sample Works | Date: 2029-01-05","Split: cap=40; split=3.0; rate=27.50","Punches: P9|W1|32.0|6.0; P8|W2|34.0|2.0"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

Schema note: task_id is one of the twenty ids above and lines is an array of 2 to 16 text strings.
