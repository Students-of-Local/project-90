# hr-screen-osha-hazwoper-gate

Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief and copy the brief lines verbatim into lines.

| task_id | cue |
| --- | --- |
| hr-screen-osha-hazwoper-gate | HAZWOPER gate |
| hr-screen-reapply-cooldown-gate | Reapply cooldown |
| hr-screen-recruiter-req-load | Req load |
| hr-screen-rehire-cooldown-check | Rehire check |
| hr-screen-shift-coverage-match | Shift fit |
| hr-screen-typed-skills-test-qa | Typing test |
| hr-screen-union-apprentice-tier | Union ratio |
| hr-screen-weighted-rubric-score | Rubric score |
| hr-sec125-pretax-taxability-qa | Sec125 QA |
| hr-sick-ca-sb616-accrual-cap | SB616 accrual |
| hr-sick-co-hfwa-phe-ledger | HFWA ledger |
| hr-sick-frontload-vs-accrual | Grant audit |
| hr-sick-il-plawa-chicago-dual | PLAWA dual |
| hr-sick-mn-esst-accrual-cap | ESST accrual |
| hr-sick-nj-ma-az-or-wait-gate | Wait gate |
| hr-sick-ny-employer-size-tier | NY PSL tier |
| hr-sick-regular-rate-payout | Sick rate |
| hr-sick-wa-unlimited-accrual | WA accrual |
| hr-std-elimination-salary-coord | STD bridge |
| hr-tb-immunization-clinical | TB clearance |

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Example shape

Input:

Task: HAZWOPER gate
Entity: Sample Site | Date: 2029-01-05
hazwoper: window=365; minhours=40
applicants: A1|2027-08-23|2028-12-16|40; A2|2026-10-28|2028-01-05|40

Output:

{"task_id":"hr-screen-osha-hazwoper-gate","lines":["Task: HAZWOPER gate","Entity: Sample Site | Date: 2029-01-05","hazwoper: window=365; minhours=40","applicants: A1|2027-08-23|2028-12-16|40; A2|2026-10-28|2028-01-05|40"]}

## Check before output

- Reply starts with { and ends with }.
- task_id matches the Task cue row from the table above.
- lines[] contains all four input lines in order, unchanged, with no line dropped, merged, or split.
- Only two keys: task_id and lines.

The object has exactly two keys: task_id as a string and lines as an array of two to sixteen strings.
