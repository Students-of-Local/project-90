---
name: onet-3967-maintain-records-files-revisions
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain records and files of work and revisions | `onet-3967-maintain-records-files-revisions` |
| Review manufacturer's and trade catalogs, drawings and other data relative to operation, maintenance | `onet-3978-review-manufacturer-trade-catalogs-drawings` |
| Create basic designs, drawings, and illustrations for product labels, cartons, direct mail, or television | `onet-6888-create-basic-designs-drawings-illustrations` |
| Prepare sketches of ideas, detailed drawings, illustrations, artwork, or blueprints | `onet-6896-prepare-sketches-ideas-detailed-drawings` |
| Evaluate feasibility of design ideas | `onet-6902-evaluate-feasibility-design-ideas-factors` |
| Monitor and review programming to ensure that schedules are met, guidelines are adhered to | `onet-7663-monitor-review-programming-schedules-met` |
| Check completed program logs for accuracy and conformance | `onet-7665-check-completed-program-logs-accuracy` |
| Monitor network transmissions for advisories concerning daily program schedules, program content, special feeds | `onet-7673-monitor-network-transmissions-advisories-concernin` |
| Develop promotions for current programs and specials | `onet-7674-develop-promotions-current-programs-specials` |
| Develop ideas for programs and features that a station could produce | `onet-7676-develop-ideas-programs-features-station` |
| Review information about programs and schedules to ensure accuracy and provide such information | `onet-7678-review-about-programs-schedules-accuracy` |
| Read news, read or record public service and promotional announcements, or perform other on-air duties | `onet-7679-read-news-read-record-public` |
| Record verbatim proceedings of courts, legislative assemblies, committee meetings, and other proceedings | `onet-8655-record-verbatim-proceedings-courts-legislative` |
| Record depositions and other proceedings for attorneys | `onet-8661-record-depositions-proceedings-attorneys` |
| Prepare rough drafts and scale working drawings of sets | `onet-9286-prepare-rough-drafts-scale-working` |
| Estimate set- or exhibit-related costs, including materials, construction, and rental of props or locations | `onet-9288-estimate-set-exhibit-costs-construction` |
| Submit plans for approval, and adapt plans to serve intended purposes | `onet-9293-submit-plans-approval-adapt-plans` |
| Prepare preliminary renderings of proposed exhibits | `onet-9294-prepare-preliminary-renderings-proposed-exhibits` |
| Check translations of technical terms and terminology | `onet-9330-check-translations-technical-terms-terminology` |
| Read written materials, such as legal documents, scientific works, or news reports | `onet-9331-read-written-legal-documents-scientific` |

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
