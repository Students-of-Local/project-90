---
name: soil-npk-fertilizer-calc
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare colored drawings of landscape and interior designs for presentation to client | `onet-21937-prepare-colored-drawings-landscape-interior` |
| Calculate heat loss and gain of buildings and structures to determine required equipment specifications | `onet-21941-calculate-heat-loss-gain-buildings` |
| Prepare cost estimates, contracts, bidding documents | `onet-21942-prepare-cost-estimates-contracts-bidding` |
| Review rough sketches, drawings, specifications | `onet-21944-review-rough-sketches-drawings-specifications` |
| Review completed construction drawings and cost estimates for accuracy and conformity to standards and regulations | `onet-21948-review-completed-construction-drawings-cost` |
| Examine electronic schematics and supporting documents to develop, compute | `onet-21949-examine-electronic-schematics-supporting-document` |
| Draft detail and assembly drawings of design components, circuitry or printed circuit boards | `onet-21951-draft-detail-assembly-drawings-design` |
| Compare logic element configuration on display screen with engineering schematics and calculate figures | `onet-21963-compare-logic-element-configuration-display` |
| Review blueprints to determine customer requirements and consult with assembler regarding schematics | `onet-21965-review-blueprints-customer-requirements-consult` |
| Write technical reports and draw charts that display statistics and data | `onet-21969-write-technical-reports-draw-charts` |
| Prepare and interpret specifications, calculating weights, volumes, or stress factors | `onet-21972-prepare-interpret-specifications-calculating-weig` |
| Create bills of materials | `onet-24018-create-bills` |
| Compile data required for map preparation | `onet-3517-compile-data-required-map-preparation` |
| Determine map content and layout, as well as production specifications such as scale, size, projection | `onet-3519-map-content-layout-well-production` |
| Prepare and alter trace maps, charts, tables, detailed drawings | `onet-3524-prepare-alter-trace-maps-charts` |
| Study legal records to establish boundaries of local, national, and international properties | `onet-3526-study-legal-records-establish-boundaries` |
| User-research interview ASR transcript to quote-grounded Q&A JSON | `ops-omni-interview-qna-pair-map` |
| Recorded lecture ASR transcript + syllabus terms to timestamped glossary | `ops-omni-lecture-keyterm-glossary` |
| Raw diarized meeting ASR transcript to roster-mapped turn JSON | `ops-omni-meeting-diarize-repair` |
| Soil-test N-P-K lbs/acre target + fertilizer grade to exact bag order | `soil-npk-fertilizer-calc` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
