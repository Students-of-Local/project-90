---
name: onet-17908-prepare-bills-lading-statements-shipping
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare bills of lading, statements of shipping records | `onet-17908-prepare-bills-lading-statements-shipping` |
| Design, implement, or oversee product take back or reverse logistics programs to ensure products are recycled | `onet-19541-design-implement-oversee-product-take` |
| Evaluate and select information or other technology solutions | `onet-19542-evaluate-select-technology-solutions-improve` |
| Review the environmental records of freight carriers to inform shipping decisions | `onet-19833-review-environmental-records-freight-carriers` |
| Evaluate the use of inventory tracking technology, Web-based warehousing software | `onet-19995-evaluate-use-inventory-tracking-technology` |
| Develop logistic metrics, internal analysis tools, or key performance indicators for business units | `onet-19996-develop-logistic-metrics-internal-analysis` |
| Evaluate the use of technologies | `onet-19998-evaluate-use-technologies-global-positioning` |
| Develop or document reverse logistics management processes to ensure maximal efficiency of product recycling | `onet-20001-develop-document-reverse-logistics-management` |
| Review global, national, or regional transportation or logistics reports for ways | `onet-20004-review-global-national-regional-transportation` |
| Determine requirements for compliance with environmental certification standards | `onet-20005-requirements-compliance-environmental-certificati` |
| Develop or document procedures to minimize or mitigate carbon output resulting | `onet-20007-develop-document-minimize-mitigate-carbon` |
| Assess the environmental impact or energy efficiency of logistics activities, using carbon mitigation software | `onet-20008-assess-environmental-impact-energy-efficiency` |
| Perform administrative functions | `onet-20177-perform-administrative-functions-reviewing-writin` |
| Check all load-related documentation for completeness and accuracy | `onet-20693-check-load-documentation-completeness-accuracy` |
| Manage activities related to strategic or tactical purchasing, material requirements planning | `onet-20943-manage-strategic-tactical-purchasing-material` |
| Monitor inventory levels of products or materials in warehouses | `onet-21350-monitor-inventory-levels-products-warehouses` |
| Analyze internal processes and recommend and implement procedural or policy changes to improve operations | `onet-22-analyze-internal-recommend-implement-procedural` |
| Determine if inventory quantities are sufficient for needs, ordering more materials when necessary | `onet-2532-inventory-quantities-sufficient-needs-ordering` |
| Adjust inventory records to reflect product movement | `onet-2681-adjust-inventory-records-reflect-product` |
| Record details of calls, dispatches, and messages | `onet-2706-record-details-calls-dispatches-messages` |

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
