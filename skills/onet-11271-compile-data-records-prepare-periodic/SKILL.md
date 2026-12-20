---
name: onet-11271-compile-data-records-prepare-periodic
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Compile data from records to prepare periodic reports | `onet-11271-compile-data-records-prepare-periodic` |
| Read incoming correspondence to ascertain nature of writers' concerns and | `onet-11273-read-incoming-correspondence-ascertain-nature` |
| Review correspondence for format and typographical accuracy | `onet-11275-review-correspondence-format-typographical-accura` |
| Maintain files and control records to show correspondence activities | `onet-11276-maintain-files-control-records-show` |
| Complete form letters in response to requests or problems identified by correspondence | `onet-11278-complete-form-letters-response-requests` |
| Route correspondence to other departments for reply | `onet-11279-route-correspondence-departments-reply` |
| Compute costs of records furnished to requesters, and write letters to obtain payment | `onet-11283-compute-costs-records-furnished-requesters` |
| Compile data pertinent to manufacture of special products for customers | `onet-11290-compile-data-pertinent-manufacture-special` |
| Sort and file correspondence and perform miscellaneous clerical duties | `onet-2479-sort-file-correspondence-perform-miscellaneous` |
| Prepare invitation-of-bid forms, and mail forms to supplier firms or distribute forms for public posting | `onet-2548-prepare-invitation-bid-forms-mail` |
| Process transactions, such as term deposits, retirement savings plan contributions, automated teller transactions | `onet-2558-process-transactions-term-deposits-retirement` |
| Prepare responses to correspondence containing routine inquiries | `onet-2776-prepare-responses-correspondence-containing-routin` |
| Transmit information or documents to customers, using computer, mail, or facsimile machine | `onet-750-transmit-documents-customers-computer-mail` |
| Process and prepare memos, correspondence, travel vouchers, or other documents | `onet-758-process-prepare-memos-correspondence-travel` |
| Compile and record medical charts, reports, or correspondence, using typewriter or personal computer | `onet-776-compile-record-medical-charts-reports` |
| Maintain medical records, technical library, or correspondence files | `onet-781-maintain-medical-records-technical-library` |
| Transmit correspondence or medical records by mail, e-mail, or fax | `onet-783-transmit-correspondence-medical-records-mail` |
| Prepare correspondence or assist physicians or medical scientists with preparation of reports, speeches, articles | `onet-789-prepare-correspondence-assist-physicians-medical` |
| Research, compile, and prepare reports, manuals, correspondence | `onet-9716-research-compile-prepare-reports-manuals` |
| Inbound MIME attachment manifest to double-ext, macro & archive flags | `ops-email-attachment-type-risk` |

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

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
