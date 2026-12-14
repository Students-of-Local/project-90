# hr-jd-wa-epoa-benefits-lint

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
| --- | --- |
| hr-jd-wa-epoa-benefits-lint | WA EPOA benefits lint |
| hr-leave-bereavement-jury-vote | Bereavement jury vote |
| hr-leave-domestic-violence-safe | Safe time grant |
| hr-leave-organ-bone-donor-pay | Donor leave paid |
| hr-leave-school-activities-ca | School visit caps |
| hr-leave-state-unpaid-small-org | Small org FMLA |
| hr-leave-userra-differential | USERRA pay differential |
| hr-leave-volunteer-ff-ems-protect | Responder dispatch protect |
| hr-loa-equity-vesting-pause | LOA vesting shift |
| hr-loa-return-to-work-fitness | Return to work gate |
| hr-loop-panel-cross-team-check | Panel cross team |
| hr-loop-panel-feedback-latency | Scorecard SLA latency |
| hr-loop-question-bank-assign | Question bank assign |
| hr-loop-recording-purge-calc | Recording purge due |
| hr-loop-reference-slot-book | Reference call booking |
| hr-loop-reschedule-cascade-fix | Loop reschedule swap |
| hr-loop-scorecard-pre-debrief | Debrief scorecard hold |
| hr-loop-shadow-pairing-rules | Shadow pairing caps |
| hr-loop-superday-room-pack | Superday room grid |
| hr-loop-takehome-blind-assign | Blind takehome grading |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Example shape

Input:

Task: WA EPOA benefits lint
Entity: Sample Clinic | Date: 2029-01-01
Wapost: min=80000; max=110000; floor=75000; bonus=1
Jdrows: J1|1|1|1|1; J2|1|0|1|0

Output:

{"task_id":"hr-jd-wa-epoa-benefits-lint","lines":["Task: WA EPOA benefits lint","Entity: Sample Clinic | Date: 2029-01-01","Wapost: min=80000; max=110000; floor=75000; bonus=1","Jdrows: J1|1|1|1|1; J2|1|0|1|0"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

Schema: task_id is one of the twenty ids above and lines holds 2 to 16 strings.
