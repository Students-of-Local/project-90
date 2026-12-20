---
name: ab-test-stats-card
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Control vs variant counts to verified lift & z-test JSON | `ab-test-stats-card` |
| Pipeline task dependency list to valid topological execution order | `dag-topo-cycle-check` |
| SQL aggregation & spec to valid dbt schema/semantic YAML | `dbt-metric-yaml` |
| Raw step counts to exact conversion & drop-off funnel JSON | `funnel-cohort-math` |
| Sample raw log lines to verified named-capture regex/Grok pattern | `grok-log-pattern-synth` |
| Create or maintain databases of known test defects | `onet-14644-create-maintain-databases-known-test` |
| Identify system data, hardware, or software components required to meet user needs | `onet-14673-identify-data-hardware-software-components` |
| Develop databases that support Web applications and Web sites | `onet-14704-develop-databases-support-web-applications` |
| Document technical factors such as server load, bandwidth, database performance, and browser and device types | `onet-14728-document-technical-factors-server-load` |
| Track, compile, and analyze Web site usage data | `onet-14749-track-compile-analyze-web-site` |
| Identify, evaluate and recommend hardware or software technologies to achieve desired database performance | `onet-16101-identify-evaluate-recommend-hardware-software` |
| Identify and correct deviations from database development standards | `onet-16104-identify-correct-deviations-database-development` |
| Document and communicate database schemas, using accepted notations | `onet-16105-document-communicate-database-schemas-accepted` |
| Develop or maintain archived procedures, procedural codes, or queries for applications | `onet-16106-develop-maintain-archived-procedural-codes` |
| Develop data models for applications, metadata tables, views or related database structures | `onet-16108-develop-data-models-applications-metadata` |
| Design database applications | `onet-16110-design-database-applications-interfaces-data` |
| Create and enforce database development standards | `onet-16112-create-enforce-database-development-standards` |
| Develop database architectural strategies at the modeling | `onet-16114-develop-database-architectural-strategies-modelin` |
| Develop and document database architectures | `onet-16115-develop-document-database-architectures` |
| Test software systems or applications for software enhancements or new products | `onet-16116-test-software-applications-software-enhancements` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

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
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}
