---
name: onet-1270-write-update-maintain-computer-programs
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Write, update, and maintain computer programs or software packages | `onet-1270-write-update-maintain-computer-programs` |
| Maintain records of daily data communication transactions, problems and remedial actions taken | `onet-1287-maintain-records-daily-data-communication` |
| Test programs or databases, correct errors, and make necessary modifications | `onet-1300-test-programs-databases-correct-errors` |
| Specify users and user access levels for each segment of database | `onet-1305-specify-users-user-access-levels` |
| Develop data models describing data elements and how they are used, following procedures and using pen, template | `onet-1306-develop-data-models-describing-data` |
| Review procedures in database management system manuals to make changes to database | `onet-1309-review-database-management-manuals-make` |
| Select and enter codes to monitor database performance and to create production databases | `onet-1311-select-enter-codes-monitor-database` |
| Review workflow charts developed by programmer analyst to understand tasks computer will perform | `onet-1314-review-workflow-charts-developed-programmer` |
| Perform data backups and disaster recovery operations | `onet-1317-perform-data-backups-disaster-recovery` |
| Develop testing programs that address areas such as database impacts, software scenarios, regression testing | `onet-14640-develop-testing-programs-address-areas` |
| Review designs, codes, test plans, or documentation to ensure quality | `onet-16117-review-designs-codes-test-plans` |
| Prepare functional or technical documentation for data warehouses | `onet-16119-prepare-functional-technical-documentation-data` |
| Write new programs or modify existing programs to meet customer requirements | `onet-16120-write-new-programs-modify-existing` |
| Verify the structure, accuracy, or quality of warehouse data | `onet-16121-verify-structure-accuracy-quality-warehouse` |
| Select methods, techniques, or criteria for data warehousing evaluative procedures | `onet-16122-select-methods-techniques-criteria-data` |
| Perform system analysis, data analysis or programming, using a variety of computer languages and procedures | `onet-16123-perform-analysis-data-analysis-programming` |
| Map data between source systems, data warehouses, and data marts | `onet-16124-map-data-source-data-warehouses` |
| Develop and implement data extraction procedures from other systems, such as administration, billing, or claims | `onet-16126-develop-implement-data-extraction-administration` |
| Develop or maintain standards | `onet-16127-develop-maintain-standards-organization-structure` |
| Design and implement warehouse database structures | `onet-16128-design-implement-warehouse-database-structures` |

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
Example Intake: Review designs, codes, test plans, or documentation to ensure quality
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16117-review-designs-codes-test-plans","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Design and implement warehouse database structures
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-16128-design-implement-warehouse-database-structures","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Write, update, and maintain computer programs or software packages
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-1270-write-update-maintain-computer-programs","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
