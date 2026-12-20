---
name: onet-16209-develop-maintain-design-level-documentation
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Develop and maintain design level documentation, including mechanics, guidelines, and mission outlines | `onet-16209-develop-maintain-design-level-documentation` |
| Create and manage documentation, production schedules, prototyping goals | `onet-16212-create-manage-documentation-production-schedules` |
| Document all aspects of formal game design | `onet-16216-document-aspects-formal-game-design` |
| Monitor regulatory activity to maintain compliance with records and document management laws | `onet-16219-monitor-regulatory-activity-maintain-compliance` |
| Prepare support documentation and training materials for end users of document management systems | `onet-16224-prepare-support-documentation-training-end` |
| Document technical functions and specifications for new or proposed content management systems | `onet-16228-document-technical-functions-specifications-new` |
| Develop, document, or maintain standards, best practices, or system usage procedures | `onet-16229-develop-document-maintain-standards-best` |
| Conduct needs assessments to identify document management requirements of departments or end users | `onet-16231-conduct-needs-assessments-identify-document` |
| Implement electronic document processing, retrieval | `onet-16238-implement-electronic-document-processing-retrieva` |
| Prepare and record changes to official documents and confirm changes with legal and compliance management staff | `onet-20368-prepare-record-changes-official-documents` |
| Analyze user needs and software requirements to determine feasibility of design within time and cost constraints | `onet-21662-analyze-user-needs-software-requirements` |
| Design, develop and modify software systems | `onet-21667-design-develop-modify-software-scientific` |
| Monitor functioning of equipment to ensure system operates in conformance with specifications | `onet-21671-monitor-functioning-equipment-operates-conformanc` |
| Prepare reports or correspondence concerning project specifications, activities, or status | `onet-21673-prepare-reports-correspondence-concerning-project` |
| Perform integrated or computerized Geographic Information Systems (GIS) analyses to address scientific problems | `onet-21724-perform-integrated-computerized-geographic-gis` |
| Design, program, or model Geographic Information Systems (GIS) applications or procedures | `onet-21733-design-program-model-geographic-gis` |
| Perform file signature analysis to verify files on storage media or discover potential hidden files | `onet-21796-perform-file-signature-analysis-verify` |
| Perform forensic investigations of operating or file systems | `onet-21797-perform-forensic-investigations-operating-file` |
| Write cyber defense recommendations, reports, or white papers using research or experience | `onet-21803-write-cyber-defense-recommendations-reports` |
| Write reports, sign affidavits, or give depositions for legal proceedings | `onet-21804-write-reports-sign-affidavits-give` |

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
Example Intake: Analyze user needs and software requirements to determine feasibility of design within time and cost constraints
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-21662-analyze-user-needs-software-requirements","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Write reports, sign affidavits, or give depositions for legal proceedings
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-21804-write-reports-sign-affidavits-give","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Develop and maintain design level documentation, including mechanics, guidelines, and mission outlines
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16209-develop-maintain-design-level-documentation","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
