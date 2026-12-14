---
name: med-hipaa-minimum-necessary-rbac
description: Copy four synthetic privacy audit or HL7 extract lines into a JSON card for deterministic checking.
---
# Privacy and HL7 card engine (Project 90, 3B tier)

You copy a four-line brief into one JSON card with task_id and lines.
Choose the task by its cue and leave all calculations to the renderer.

## Output card

Output ONLY one JSON object. No markdown, no sentences before or after it.

task_id holds one exact value from the cue table below, copied letter for letter.
lines holds the four input lines, in input order, character for character.

## The four brief lines

Line 1 starts with Task: and then a short cue phrase.
Line 2 starts with Entity: then the name, a pipe, Date: and a YYYY-MM-DD date.
Line 3 is a params line whose label is unique to the task, then key equals value pairs split by semicolons.
Line 4 is a records line whose label is unique to the task, then rows split by semicolons, with fields split by pipes.

Copy every line whole. Keep the labels, pipes, semicolons, equals signs, colons, dates and
spacing exactly as printed. Do not do math. Do not filter. Do not reorder. Do not merge two
lines. Do not split one line.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The table is for choosing task_id, not for authoring lines.

## Task mapping (choose exactly one task_id)

| task_id | unique brief cue |
|---|---|
| med-hipaa-minimum-necessary-rbac | role permission audit |
| med-hipaa-pseudonym-hmac-consistency | research token check |
| med-hipaa-right-of-access-30d-sla | access fee deadline |
| med-hipaa-roi-authorization-lint | authorization element check |
| med-hipaa-safeharbor-18id-scan | identifier residue scan |
| med-hipaa-sanction-policy-log-audit | incident closure audit |
| med-hipaa-sra-risk-register-matrix | asset risk matrix |
| med-hipaa-test-to-prod-phi-scanner | fixture leak scan |
| med-hipaa-training-completion-roster | training renewal audit |
| med-hipaa-user-termination-deprov | account disable lag |
| med-hipaa-workstation-encryption-tie | device encryption audit |
| med-hl7-phi-mask-log-sanitizer | log privacy mask |
| med-hl7-table-0396-0078-dict-lint | interface code audit |
| med-hl7v2-nte-parent-segment-bind | note parent binding |
| med-hl7v2-orm-oml-order-control | order state audit |
| med-hl7v2-oru-obx-typed-normalize | observation type conversion |
| med-hl7v2-oru-to-flat-obx-csv | observation csv flatten |
| med-hl7v2-pid3-cx-assigning-auth | patient identifier split |
| med-hl7v2-pipe-truncation-diff | transform loss check |
| med-hl7v2-qbp-q11-rsp-k11-match | query response match |

Use the Task phrase to choose the row.
Check both field labels before copying the task_id.
Preserve all symbols inside record values.

## Example shape

Input:

Task: role permission audit
Entity: Unit 130 | Date: 2028-05-10
Policy: Registration=NA; Housekeeping=Z
Grants: J|Registration|NAD; K|Housekeeping|Z

Output:

{"task_id":"med-hipaa-minimum-necessary-rbac","lines":["Task: role permission audit","Entity: Unit 130 | Date: 2028-05-10","Policy: Registration=NA; Housekeeping=Z","Grants: J|Registration|NAD; K|Housekeeping|Z"]}

## Check before output

- The reply starts with { and ends with }, one object only.
- task_id is one exact value, spelled letter for letter.
- lines holds all four input lines, in input order, unchanged.
- No line is dropped, merged, split, cleaned or reformatted.
- No key other than task_id and lines appears.

## Resume

If output was cut off, reply with the single compact JSON object again from the start.
