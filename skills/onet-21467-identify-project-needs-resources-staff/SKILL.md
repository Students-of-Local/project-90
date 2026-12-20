---
name: onet-21467-identify-project-needs-resources-staff
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Identify project needs such as resources, staff, or finances by reviewing project objectives and schedules | `onet-21467-identify-project-needs-resources-staff` |
| Produce and distribute project documents | `onet-21475-produce-distribute-project-documents` |
| Design security policies, programs, or practices to ensure adequate security relating to alarm response | `onet-21485-design-security-policies-programs-practices` |
| Develop or review specifications for design or construction of security systems | `onet-21488-develop-review-specifications-design-construction` |
| Prepare documentation for case reports or court proceedings | `onet-21497-prepare-documentation-case-reports-court` |
| Prepare, maintain, or update security procedures, security system drawings, or related documentation | `onet-21498-prepare-maintain-update-security-security` |
| Review design drawings or technical documents for completeness, correctness, or appropriateness | `onet-21502-review-design-drawings-technical-documents` |
| Monitor payment of hand-delivered jackpots to ensure promptness | `onet-23131-monitor-payment-hand-delivered-jackpots` |
| Record the specifics of malfunctioning machines and document malfunctions needing repair | `onet-23138-record-specifics-malfunctioning-machines-document` |
| Report customer-related incidents occurring in gaming areas to supervisors | `onet-23139-report-customer-incidents-occurring-gaming` |
| Record, issue receipts for, and pay off bets | `onet-23148-record-issue-receipts-pay-off` |
| Determine how many gaming tables to open each day and schedule staff accordingly | `onet-23150-how-many-gaming-tables-open` |
| Establish policies on types of gambling offered, odds, or extension of credit | `onet-23154-establish-policies-types-gambling-offered` |
| Analyze and record personnel or operational data and write related activity reports | `onet-23157-analyze-record-personnel-operational-data` |
| Analyze compensation policies, government regulations | `onet-3273-analyze-compensation-policies-government-regulatio` |
| Write articles, manuals, and other publications and assist | `onet-5206-write-articles-manuals-publications-assist` |
| Review and approve new programs, or recommend modifications to existing programs | `onet-5210-review-approve-new-programs-recommend` |
| Prepare, maintain, or oversee the preparation and maintenance of attendance, activity, planning | `onet-5211-prepare-maintain-oversee-preparation-maintenance` |
| Organize and direct committees of specialists, volunteers | `onet-5216-organize-direct-committees-volunteers-staff` |
| Establish, coordinate, and oversee particular programs across school districts | `onet-5227-establish-coordinate-oversee-particular-programs` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Record, issue receipts for, and pay off bets
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-23148-record-issue-receipts-pay-off","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Establish, coordinate, and oversee particular programs across school districts
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-5227-establish-coordinate-oversee-particular-programs","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Identify project needs such as resources, staff, or finances by reviewing project objectives and schedules
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-21467-identify-project-needs-resources-staff","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
