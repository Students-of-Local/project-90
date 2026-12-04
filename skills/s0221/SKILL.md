---
name: s0221
description: Turn an audit workpaper packet into a structured JSON audit findings report (condition, criteria, cause, effect, severity, recommendation, status, totals, opinion).
---

# Audit Findings Report (Project 90, <= 3B Tier)

Input: a workpaper packet with the client, period, report date, materiality and several tested controls (findings).
Output: ONE JSON object. No ``` fences, no prose before or after.

## Output skeleton (keys in this order)

{"entity":"","audit_period":"","report_date":"YYYY-MM-DD","management_response_due":"YYYY-MM-DD","follow_up_date":"YYYY-MM-DD","findings":[{"control_ref":"","area":"","condition":"","criteria":"","cause":"","exceptions":0,"exception_rate_pct":0.0,"projected_misstatement":0,"severity":"","recommendation":"","management_response":"","status":""}],"total_exceptions":0,"total_projected_misstatement":0,"high_count":0,"medium_count":0,"low_count":0,"clean_count":0,"open_items":0,"aggregate_vs_materiality":"","overall_opinion":""}

One entry in "findings" per tested control, in the order the packet lists them.

## Steps

1. Copy text exactly, character for character, with original capitalization: entity (`Harbor Supply Co`), audit_period, control_ref, area, condition, criteria. Do not add or drop a final period.
2. Numbers: remove $ and commas but keep every digit. `200,000` -> `200000`. `2,000,000` -> `2000000` (two comma groups = six zeros).
3. For each finding compute:
   - exception_rate_pct = exceptions / sample_size x 100, rounded half up to 1 decimal (3.333 -> 3.3). Write it with a decimal point (`0.0`, `8.0`).
   - projected_misstatement = error_amount / sample_value x population_value, rounded half up to a whole dollar number (integer).
4. cause = pick by meaning of the packet wording:
   - `training`: staff not trained, training gap.
   - `system`: system does not enforce / allows the problem.
   - `policy_gap`: no written procedure, policy silent.
   - `oversight`: no supervisory review, reviewer did not sign off.
   - `override`: management override, bypassed by a manager.
   - `none_noted`: "no cause applicable" (test had 0 exceptions).
5. severity: use the first rule that fits (projected = the rounded whole number from step 3, rate = the 1-decimal rate):
   - exceptions is 0 -> `no_exception`
   - projected >= materiality -> `high`
   - projected x 2 >= materiality, OR rate >= 10.0 -> `medium`
   - otherwise -> `low`
   ("low" means exceptions exist but are small; it does NOT mean no problem.)
6. recommendation: if severity is `no_exception` -> `no_action`. Else by cause:
   training -> `train_staff`; system -> `enforce_system_control`; policy_gap -> `document_procedure`; oversight -> `add_supervisory_review`; override -> `restrict_and_monitor_overrides`.
7. management_response: `agreed` (management agrees / concurs), `partially_agreed` (agrees in part), `disagreed` (disagrees / does not concur), `no_response` (none received / outstanding).
8. status: severity `no_exception` -> `closed`. Else if response is `disagreed` or `no_response` -> `open_unresolved`. Else (`agreed` or `partially_agreed`) -> `open_in_remediation`.
9. Report level:
   - report_date copied as written. management_response_due = report_date + 30 days. follow_up_date = report_date + 90 days. (Count real calendar days, month lengths differ.)
   - total_exceptions = sum of exceptions. total_projected_misstatement = sum of projected_misstatement.
   - high_count, medium_count, low_count, clean_count = number of findings with severity high / medium / low / no_exception.
   - open_items = number of findings whose status is not `closed`.
   - aggregate_vs_materiality = `at_or_above_materiality` if total_projected_misstatement >= materiality, else `below_materiality`.
   - overall_opinion: any high -> `ineffective`; else any medium or low -> `effective_with_exceptions`; else `effective`.
10. Re-read: every finding present, enum words spelled exactly, counts add up to the number of findings.

## Traps

- Do not wrap in ``` fences. Do not add keys (no summary, no notes).
- Do not reword condition or criteria. Do not put $ or commas in numbers.
- Findings may be in a table or in paragraphs, and fields may come in any order. Find each one.
- "Management agrees" with an exception is still open (`open_in_remediation`), not closed.
- Rate is a percent number (8.0), not a fraction (0.08).

## Example

Input:
AUDIT WORKPAPER PACKET - Harbor Supply Co
Period: Year ended 31 December 2025 | Report date: 2026-02-14
Overall materiality: $40,000

F1 | AP-03 | Accounts Payable
Condition: Invoices paid without three-way match
Criteria: Procurement Policy 4.2 requires PO, receipt and invoice match
Tested 50 invoices (sample value $200,000; population $2,000,000); 4 exceptions, error $6,000.
Cause: no supervisory review of payments over $5,000
Response: management agrees

F2 | PR-01 | Payroll
Condition: Terminated employee remained on payroll for one cycle
Criteria: HR Standard 7.1 requires removal before the next pay run
Tested 30 employees (sample value $90,000; population $900,000); 1 exception, error $1,500.
Cause: system does not enforce removal on termination
Response: management disagrees

F3 | IT-02 | Access Control
Condition: User access reviews completed quarterly
Criteria: IT Policy 9.3 requires quarterly access review
Tested 25 reviews (sample value $50,000; population $500,000); 0 exceptions, error $0.
Cause: no cause applicable
Response: management agrees

Work: F1 rate 4/50x100 = 8.0; projected 6000/200000x2000000 = 60000 >= 40000 -> high; oversight -> add_supervisory_review; agreed -> open_in_remediation.
F2 rate 1/30x100 = 3.3; projected 1500/90000x900000 = 15000; 15000x2 = 30000 < 40000, rate < 10 -> low; system -> enforce_system_control; disagreed -> open_unresolved.
F3 no exceptions -> no_exception, no_action, closed.
Totals: exceptions 5; projected 75000 >= 40000; high 1, low 1, clean 1; open 2; ineffective.
Dates: 2026-02-14 + 30 = 2026-03-16; + 90 = 2026-05-15.

Output:
{"entity":"Harbor Supply Co","audit_period":"Year ended 31 December 2025","report_date":"2026-02-14","management_response_due":"2026-03-16","follow_up_date":"2026-05-15","findings":[{"control_ref":"AP-03","area":"Accounts Payable","condition":"Invoices paid without three-way match","criteria":"Procurement Policy 4.2 requires PO, receipt and invoice match","cause":"oversight","exceptions":4,"exception_rate_pct":8.0,"projected_misstatement":60000,"severity":"high","recommendation":"add_supervisory_review","management_response":"agreed","status":"open_in_remediation"},{"control_ref":"PR-01","area":"Payroll","condition":"Terminated employee remained on payroll for one cycle","criteria":"HR Standard 7.1 requires removal before the next pay run","cause":"system","exceptions":1,"exception_rate_pct":3.3,"projected_misstatement":15000,"severity":"low","recommendation":"enforce_system_control","management_response":"disagreed","status":"open_unresolved"},{"control_ref":"IT-02","area":"Access Control","condition":"User access reviews completed quarterly","criteria":"IT Policy 9.3 requires quarterly access review","cause":"none_noted","exceptions":0,"exception_rate_pct":0.0,"projected_misstatement":0,"severity":"no_exception","recommendation":"no_action","management_response":"agreed","status":"closed"}],"total_exceptions":5,"total_projected_misstatement":75000,"high_count":1,"medium_count":0,"low_count":1,"clean_count":1,"open_items":2,"aggregate_vs_materiality":"at_or_above_materiality","overall_opinion":"ineffective"}
