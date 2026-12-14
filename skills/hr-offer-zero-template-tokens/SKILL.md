# hr-offer-zero-template-tokens

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
| --- | --- |
| hr-offer-zero-template-tokens | offer placeholder lint |
| hr-onboarding-buddy-match | onboarding buddy match |
| hr-onboarding-day1-gate-audit | day1 readiness gate |
| hr-onboarding-policy-ack-log | policy ack window |
| hr-osha-300-7day-recordable | osha recordable 7day |
| hr-osha-300-dafw-djtr-180cap | osha dafw djtr cap |
| hr-osha-300-privacy-case-redact | osha privacy redact |
| hr-osha-300a-summary-tieout | osha 300a tieout |
| hr-osha-301-incident-parity | osha 301 parity |
| hr-osha-ita-mar2-naics-gate | osha ita march2 |
| hr-osha-severe-8h-24h-clock | osha severe clock |
| hr-osha-trir-dart-ltifr-calc | osha trir dart |
| hr-parental-12mo-window-spouse | parental bonding window |
| hr-pay-equity-cohort-residual | pay equity residual |
| hr-payroll-net-zero-check-qa | payroll negative net |
| hr-perf-360-anonymity-k3-gate | perf 360 anonymity |
| hr-perf-calibration-bell-curve | perf calibration curve |
| hr-perf-cycle-completion-sla | perf cycle completion |
| hr-perf-goal-okr-weight-check | perf goal weights |
| hr-perf-leave-prorated-review | perf leave proration |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Example shape

Input:

Task: offer placeholder lint
Entity: Sample Corp | Date: 2029-01-01
Scan: hours=2080; tol=100
Letters: L-901|90000|43.27|0; L-902|60000|28.85|1

Output:

{"task_id":"hr-offer-zero-template-tokens","lines":["Task: offer placeholder lint","Entity: Sample Corp | Date: 2029-01-01","Scan: hours=2080; tol=100","Letters: L-901|90000|43.27|0; L-902|60000|28.85|1"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

Schema: task_id is one listed id and lines is an array of copied brief strings.
