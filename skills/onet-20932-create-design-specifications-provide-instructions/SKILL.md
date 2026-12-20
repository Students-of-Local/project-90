---
name: onet-20932-create-design-specifications-provide-instructions
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Create design specifications to provide instructions on garment sewing and assembly | `onet-20932-create-design-specifications-provide-instructions` |
| Identify opportunities or implement changes to improve manufacturing processes or products or to reduce costs | `onet-20960-identify-opportunities-implement-changes-improve` |
| Determine root causes of failures or recommend changes in designs, tolerances, or processing methods | `onet-20962-root-causes-failures-recommend-changes` |
| Prepare, or direct the preparation of, product or system layouts and detailed drawings and schematics | `onet-21900-prepare-direct-preparation-product-layouts` |
| Compile and maintain records documenting engineering schematics, installed equipment | `onet-21989-compile-maintain-records-documenting-engineering` |
| Produce electronics drawings or other graphics representing industrial control, instrumentation, sensors | `onet-21997-produce-electronics-drawings-graphics-representin` |
| Design or modify engineering schematics for electrical transmission and distribution systems or | `onet-21999-design-modify-engineering-schematics-electrical` |
| Produce electrical, electronic | `onet-22016-produce-electrical-electronic-mechanical-drawings` |
| Translate electromechanical drawings into design specifications, applying principles of engineering | `onet-22021-translate-electromechanical-drawings-design-speci` |
| Develop or implement programs to address problems related to production, materials, safety, or quality | `onet-22031-develop-implement-programs-address-problems` |
| Develop production, inventory, or quality assurance programs | `onet-22032-develop-production-inventory-quality-assurance` |
| Identify opportunities for improvements in quality, cost, or efficiency of automation equipment | `onet-22034-identify-opportunities-improvements-quality-cost` |
| Prepare layouts, drawings, or sketches of machinery or equipment | `onet-22038-prepare-layouts-drawings-sketches-machinery` |
| Interpret engineering sketches, specifications, or drawings | `onet-22082-interpret-engineering-sketches-specifications-dra` |
| Enter Global Positioning System (GPS) data, legal deeds, field notes | `onet-22125-enter-global-positioning-gps-data` |
| Prepare topographic or contour maps of land surveyed, including site features and other relevant information | `onet-22128-prepare-topographic-contour-maps-land` |
| Record survey measurements or descriptive data, using notes, drawings, sketches, or inked tracings | `onet-22129-record-survey-measurements-descriptive-data` |
| Prepare and submit compliance, operational, and safety forms or reports | `onet-23616-prepare-submit-compliance-operational-safety` |
| Trace electrical circuitry to ensure compliance of electrical systems with applicable codes or laws | `onet-23618-trace-electrical-circuitry-compliance-electrical` |
| Verify that well field monitoring data conforms to applicable regulations | `onet-23619-verify-well-field-monitoring-data` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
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
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}
