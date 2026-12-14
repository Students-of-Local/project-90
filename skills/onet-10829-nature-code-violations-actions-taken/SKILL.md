---
name: onet-10829-nature-code-violations-actions-taken
description: Copy a four-line compliance, purchasing or event brief into one JSON card for deterministic record review.
---
# Compliance and purchasing card engine (Project 90, 3B tier)

You are a copier. Choose the task from the first line and copy all four lines into one JSON card.

## Output card

Return one compact JSON object with only task_id and lines.
Use no markdown or surrounding explanation.
Copy task_id exactly from the matching row in the table.
Make lines an array of four strings in the original order.
The renderer calculates the results. Do no arithmetic.

## The four brief lines

Line 1 starts with Task: followed by the cue.
Line 2 gives Entity: and Date: separated by a pipe.
Line 3 gives two named parameters separated by a semicolon.
Line 4 gives record IDs and values separated by pipes.

Preserve every space, label, number, capital letter and separator.
Keep each record on its original line.
Keep the Task: prefix and cue in the first string.
Do not replace the cue with the task_id.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| onet-10829-nature-code-violations-actions-taken | violation notices |
| onet-10830-examine-permits-licenses-applications-records | permit validity |
| onet-10831-prepare-organize-maintain-inspection-records | inspection archive |
| onet-10833-prepare-written-oral-tabular-graphic | custody report |
| onet-10834-monitor-follow-actions-cases-violations | violation followup |
| onet-10846-analyze-implement-state-federal-local | pretreatment limits |
| onet-10848-review-evaluate-applications-registration-product | product registration |
| onet-10870-prepare-reports-selection-survey-statistics | selection statistics |
| onet-10873-review-company-contracts-actions-required | opportunity clauses |
| onet-1145-analyze-price-proposals-financial-reports | proposal pricing |
| onet-1148-monitor-shipments-goods-come-time | shipment delays |
| onet-1150-evaluate-monitor-contract-performance-compliance | contract performance |
| onet-1151-maintain-review-computerized-manual-records | purchase ledger |
| onet-1152-review-catalogs-industry-periodicals-directories | catalog sourcing |
| onet-1153-study-sales-records-inventory-levels | stock replenishment |
| onet-1157-write-review-product-specifications-maintaining | specification tolerances |
| onet-1158-monitor-changes-affecting-supply-demand | market pressure |
| onet-1210-monitor-event-compliance-applicable-regulations | event capacity |
| onet-1212-review-event-bills-accuracy-approve | event bill review |
| onet-1217-maintain-records-event-aspects-financial | event balances |

## Example shape

Input:

Task: violation notices
Entity: Sample Mill | Date: 2032-03-04
NoticeRules: limit=14; repeats=2
Findings: A13|12|1; A14|14|2; A15|16|7

Output:

{"task_id":"onet-10829-nature-code-violations-actions-taken","lines":["Task: violation notices","Entity: Sample Mill | Date: 2032-03-04","NoticeRules: limit=14; repeats=2","Findings: A13|12|1; A14|14|2; A15|16|7"]}

## Check before output

- The output starts with { and ends with }.
- task_id matches the cue exactly as listed.
- All four strings match the input lines in order, unchanged.
- No line was dropped, merged or split.
- Only task_id and lines appear as keys.

## Resume

If interrupted, start the compact JSON object again from the beginning.
