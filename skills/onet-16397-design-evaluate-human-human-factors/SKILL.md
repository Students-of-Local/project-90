---
name: onet-16397-design-evaluate-human-human-factors
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Design or evaluate human work systems | `onet-16397-design-evaluate-human-human-factors` |
| Create or maintain formal engineering documents | `onet-16492-create-maintain-formal-engineering-documents` |
| Develop formal documentation for microelectromechanical systems (MEMS) devices | `onet-16502-develop-formal-documentation-microelectromechanic` |
| Create schematics and physical layouts of integrated microelectromechanical systems (MEMS) components or packaged | `onet-16503-create-schematics-physical-layouts-integrated` |
| Design or engineer nanomaterials, nanodevices, nano-enabled products, or nanosystems | `onet-16544-design-engineer-nanomaterials-nanodevices-nano` |
| Create or maintain wind farm layouts, schematics, or other visual documentation for wind farms | `onet-16559-create-maintain-wind-farm-layouts` |
| Read and interpret blueprints, schematics, work specifications, drawings, or charts | `onet-16602-read-interpret-blueprints-schematics-specificatio` |
| Record or report operational data, such as readings on meters, instruments, and gauges | `onet-17866-record-report-operational-data-readings` |
| Read and interpret instruction manuals or technical drawings related | `onet-17869-read-interpret-instruction-manuals-technical` |
| Prepare, maintain, or review validation and compliance documentation | `onet-18146-prepare-maintain-review-validation-compliance` |
| Evaluate manufactured products according to specifications and quality standards | `onet-18175-evaluate-manufactured-products-according-specific` |
| Examine developed prints for defects, such as broken lines, spots, or blurs | `onet-19466-examine-developed-prints-defects-broken` |
| Maintain records, such as quantities or types of processing completed, materials used, or customer charges | `onet-19472-maintain-records-quantities-types-processing` |
| Read work orders to determine required processes, techniques, materials, or equipment | `onet-19480-read-orders-required-techniques-equipment` |
| Prepare, maintain, or revise quality assurance documentation or procedures | `onet-20197-prepare-maintain-revise-quality-assurance` |
| Evaluate product data or design from inspections or reports for conformance to engineering principles | `onet-20725-evaluate-product-data-design-inspections` |
| Develop design criteria for aeronautical or aerospace products or systems | `onet-20726-develop-design-criteria-aeronautical-aerospace` |
| Program computer numerical control (CNC) machines to fabricate model parts | `onet-20924-program-computer-numerical-control-cnc` |
| Use computer-aided design (CAD) and computer-aided manufacturing (CAM) software or hardware | `onet-20925-use-computer-aided-design-cad` |
| Input specifications into computers to assist with pattern design and pattern cutting | `onet-20930-input-specifications-computers-assist-pattern` |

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
Example Intake: Evaluate manufactured products according to specifications and quality standards
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-18175-evaluate-manufactured-products-according-specific","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Input specifications into computers to assist with pattern design and pattern cutting
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-20930-input-specifications-computers-assist-pattern","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Design or evaluate human work systems
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-16397-design-evaluate-human-human-factors","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
