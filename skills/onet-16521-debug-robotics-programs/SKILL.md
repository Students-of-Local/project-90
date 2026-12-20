---
name: onet-16521-debug-robotics-programs
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Debug robotics programs | `onet-16521-debug-robotics-programs` |
| Design software to control robotic systems for applications, such as military defense or manufacturing | `onet-16528-design-software-control-robotic-applications` |
| Write reports to document wind farm collector system test results | `onet-16547-write-reports-document-wind-farm` |
| Monitor wind farm construction to ensure compliance with regulatory standards or environmental requirements | `onet-16555-monitor-wind-farm-construction-compliance` |
| Develop specifications for wind technology components | `onet-16557-develop-specifications-wind-technology-components` |
| Develop active control algorithms, electronics, software, electromechanical | `onet-16558-develop-active-control-algorithms-electronics` |
| Analyze operation of wind farms or wind farm components to determine reliability, performance | `onet-16562-analyze-operation-wind-farms-wind` |
| Review specifications and recommend engineering or manufacturing changes to achieve solar design objectives | `onet-16564-review-specifications-recommend-engineering-manuf` |
| Develop design specifications and functional requirements for residential, commercial | `onet-16570-develop-design-specifications-functional-requirem` |
| Create checklists for review or inspection of completed solar installation projects | `onet-16573-create-checklists-review-inspection-completed` |
| Design or coordinate design of photovoltaic (PV) or solar thermal systems | `onet-16574-design-coordinate-design-photovoltaic-solar` |
| Conduct engineering site audits to collect structural, electrical | `onet-16575-conduct-engineering-site-audits-collect` |
| Maintain service records of robotic equipment or automated production systems | `onet-16579-maintain-service-records-robotic-equipment` |
| Document robotics test procedures and results | `onet-16581-document-robotics-test-results` |
| Document test results, using cameras, spreadsheets, documents, or other tools | `onet-16606-document-test-results-cameras-spreadsheets` |
| Analyze test data for automotive systems, subsystems, or component parts | `onet-16608-analyze-test-data-automotive-subsystems` |
| Document non-destructive testing methods, processes, or results | `onet-16616-document-destructive-testing-methods-results` |
| Interpret or evaluate test results in accordance with applicable codes, standards, specifications, or procedures | `onet-16620-interpret-evaluate-test-results-accordance` |
| Identify defects in concrete or other building materials, using thermal or infrared testing | `onet-16621-identify-defects-concrete-building-thermal` |
| Identify defects in solid materials, using ultrasonic testing techniques | `onet-16622-identify-defects-solid-ultrasonic-testing` |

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
Example Intake: Design or coordinate design of photovoltaic (PV) or solar thermal systems
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-16574-design-coordinate-design-photovoltaic-solar","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Identify defects in solid materials, using ultrasonic testing techniques
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-16622-identify-defects-solid-ultrasonic-testing","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Debug robotics programs
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16521-debug-robotics-programs","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
