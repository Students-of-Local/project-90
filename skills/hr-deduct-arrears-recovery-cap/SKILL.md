Pick task_id from the table below by matching the brief's Task line. Copy every line of the user's input verbatim into lines[] without computing answers.

| task_id | cue |
| --- | --- |
| hr-deduct-arrears-recovery-cap | Benefit arrears recovery |
| hr-deduct-commuter-132f-cap | Commuter benefit caps |
| hr-deduct-emp-loan-minwage | Loan deduction floor |
| hr-deduct-union-dues-checkoff | Union dues checkoff |
| hr-direct-deposit-aba-split | Deposit routing split |
| hr-dot-clearinghouse-query-log | Clearinghouse query gate |
| hr-drug-screen-chain-sla | Drug screen SLA |
| hr-eeo-four-fifths-adverse-impact | Four fifths impact |
| hr-eeo-selfid-decline-reconcile | Self ID precedence |
| hr-eeo1-component1-rollup | EEO1 component rollup |
| hr-eeo1-multi-estab-tieout | Site consolidation tie |
| hr-eeo1-soc-jobcat-map-audit | SOC job map |
| hr-espp-15pct-lookback-deduct | ESPP 25k cap |
| hr-eu-pay-gap-5pct-directive | EU pay gap |
| hr-everify-tnc-clock-tracker | E-Verify TNC clock |
| hr-fair-chance-individual-assess | Fair chance review |
| hr-fcra-disclosure-form-lint | FCRA text lint |
| hr-fcra-pre-adverse-waiting | Pre adverse wait |
| hr-flsa-public-207k-police-fire | 207k cycle overtime |
| hr-flsa-public-207o-comp-time | 207o comp bank |

NEVER copy words or rows from this table into lines[]; copy only the exact lines from the user's input.

## Example shape

Input:

Task: Benefit arrears recovery
Entity: Sample Clinic | Date: 2029-01-01
Arrears: total=800; pct=20
Checks: C1=500; C2=600

Output:

{"task_id":"hr-deduct-arrears-recovery-cap","lines":["Task: Benefit arrears recovery","Entity: Sample Clinic | Date: 2029-01-01","Arrears: total=800; pct=20","Checks: C1=500; C2=600"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

Return JSON with keys task_id and lines.
