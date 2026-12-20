---
name: onet-22063-maintain-accurate-record-batch-record
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain accurate record or batch-record documentation of nanoproduction | `onet-22063-maintain-accurate-record-batch-record` |
| Prepare capability data, training materials, or other documentation for transfer of processes to production | `onet-22065-prepare-capability-data-training-documentation` |
| Analyze or estimate production costs, such as labor, equipment, and plant space | `onet-22071-analyze-estimate-production-costs-labor` |
| Conduct failure analyses, document results, and recommend corrective actions | `onet-22075-conduct-failure-analyses-document-results` |
| Prepare equipment inspection schedules, reliability schedules, work plans, or other records | `onet-22083-prepare-equipment-inspection-schedules-reliabilit` |
| Prepare specifications, designs, or sketches for machines, components, or systems related to the generation | `onet-22085-prepare-specifications-designs-sketches-machines` |
| Analyze test data to identify defects or determine calibration requirements | `onet-22088-analyze-test-data-identify-defects` |
| Verify part dimensions or clearances using precision measuring instruments to ensure conformance to specifications | `onet-22100-verify-part-dimensions-clearances-precision` |
| Write and submit reports about the results of calibration tests | `onet-22102-write-submit-reports-about-results` |
| Check all layers of maps to ensure accuracy, identifying and marking errors and making corrections | `onet-22104-check-layers-maps-accuracy-identifying` |
| Design or develop information databases that include geographic or topographic data | `onet-22105-design-develop-databases-include-geographic` |
| Monitor mapping work or the updating of maps to ensure accuracy, inclusion of new or changed information | `onet-22106-monitor-mapping-updating-maps-accuracy` |
| Identify and compile database information to create requested maps | `onet-22110-identify-compile-database-create-requested` |
| Compare survey computations with applicable standards to determine adequacy of data | `onet-22112-compare-survey-computations-applicable-standards` |
| Analyze aerial photographs to detect and interpret significant military, industrial, resource | `onet-22113-analyze-aerial-photographs-detect-interpret` |
| Prepare, develop and maintain maps and databases | `onet-22227-prepare-develop-maintain-maps-databases` |
| Prepare, maintain and update files and records, including land use data and statistics | `onet-22228-prepare-maintain-update-files-records` |
| Research, compile, analyze and organize information from maps, reports, investigations | `onet-22229-research-compile-analyze-organize-maps` |
| Collect information and make judgments through observation, interviews, and review of documents | `onet-22232-collect-make-judgments-observation-interviews` |
| Compare findings from one site with archeological data from other sites to find similarities or differences | `onet-22237-compare-findings-one-site-archeological` |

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
Example Intake: Design or develop information databases that include geographic or topographic data
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-22105-design-develop-databases-include-geographic","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Compare findings from one site with archeological data from other sites to find similarities or differences
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-22237-compare-findings-one-site-archeological","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Maintain accurate record or batch-record documentation of nanoproduction
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-22063-maintain-accurate-record-batch-record","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
