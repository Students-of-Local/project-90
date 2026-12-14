# hr-timecard-24h-sleep-exclusion

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
|---|---|
| hr-timecard-24h-sleep-exclusion | sleep time exclusion |
| hr-timecard-auto-meal-override | meal override audit |
| hr-timecard-biometric-bipa-gate | biometric consent gate |
| hr-timecard-ca-day-of-rest-7th | seventh day rest |
| hr-timecard-ca-meal-penalty | meal premium penalty |
| hr-timecard-ca-reporting-time | reporting time floor |
| hr-timecard-ca-rest-recovery | rest recovery premium |
| hr-timecard-ca-split-shift | split shift premium |
| hr-timecard-chicago-fair-work | chicago schedule premiums |
| hr-timecard-co-compson-breaks | comps meal rest |
| hr-timecard-donning-doffing-gap | donning doffing gap |
| hr-timecard-eu-48h-17wk-avg | eu 48 hour average |
| hr-timecard-eu-daily-weekly-rest | eu rest gap proof |
| hr-timecard-il-odrita-rest-day | odrisa rest day |
| hr-timecard-ma-sunday-blue-law | sunday blue law |
| hr-timecard-midday-travel-pay | midday travel pay |
| hr-timecard-missed-punch-sla | missed punch queue |
| hr-timecard-nv-8h-daily-meal | nevada meal rest |
| hr-timecard-ny-callin-pay-floor | call in pay floor |
| hr-timecard-ny-sec162-meals | ny meal window |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Example shape

Input:

Task: sleep time exclusion
Entity: Sample House | Date: 2029-01-01
Sleepcfg: rate=25.00; agree=1
Shifts: S1|22:00|60; S2|23:00|180

Output:

{"task_id":"hr-timecard-24h-sleep-exclusion","lines":["Task: sleep time exclusion","Entity: Sample House | Date: 2029-01-01","Sleepcfg: rate=25.00; agree=1","Shifts: S1|22:00|60; S2|23:00|180"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

The card schema takes task_id and lines, where lines holds the four copied brief lines in order.
