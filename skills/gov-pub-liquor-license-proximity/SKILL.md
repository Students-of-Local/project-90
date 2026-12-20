---
name: gov-pub-liquor-license-proximity
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Liquor-license applications + school/church geo coords & ward quotas to audit | `gov-pub-liquor-license-proximity` |
| General-obligation / revenue bond serial maturity table to P&I & coverage tie | `gov-pub-muni-bond-debt-service` |
| Municipal cemetery interment, marker-permit & plot-sale receipts to fund split | `gov-pub-muni-cemetery-care-fund` |
| Municipal water/sewer/trash billing export vs rate ordinance blocks to audit | `gov-pub-muni-utility-block-audit` |
| Municipal lien-search parcel request to unpaid utility, mowing & code payoff | `gov-pub-municipal-lien-payoff` |
| Off-duty police/fire detail timesheets + vendor billing rates to invoice tie | `gov-pub-offduty-detail-invoice` |
| Passed municipal ordinances log to code-section amendment, repeal & effective QA | `gov-pub-ordinance-codify-diff` |
| Commercial sign permit specs (area, height, frontage) to zoning sign-code audit | `gov-pub-sign-permit-code-check` |
| Winter snow-route lane-miles + truck spreader rates to salt tonnage & route | `gov-pub-snowplow-salt-inventory` |
| SEC Form 13F-HR infotable XML to CUSIP check & x1000 market-value sum | `leg-edgar-13f-holdings-xml` |
| SEC Form 8-K filing batch metadata to Item enum & 4-biz-day timeliness | `leg-edgar-8k-item-clock-audit` |
| SEC DEF 14A Summary Comp Table text to NEO pay column sum & CEO ratio | `leg-edgar-def14a-sct-payratio` |
| SEC Form 10-K/10-Q iXBRL cover-page HTML to dei: facts & CIK JSON | `leg-edgar-dei-cover-extract` |
| SEC Form D XML filing to Reg D 506(b)/506(c) exemption & state-notice | `leg-edgar-form-d-regd-extract` |
| Hague / USPTO design patent figure metadata JSON to 7-view symmetry audit | `leg-hague-design-view-audit` |
| Public-private concession KPI outage log to availability-payment net JSON | `leg-p3-availability-deduction` |
| PACER / CM-ECF docket HTML/text to chronological entry & open-motion | `leg-pacer-docket-pending-list` |
| First-filed utility/design/TM priority dates to Paris 6m/12m deadline | `leg-paris-priority-6m-12m-ics` |
| PCT Rule 92bis assignment/address update log to 30-month cutoff check | `leg-patent-pct-ib306-record-chg` |
| USPTO Trademark Notice of Abandonment log to 2-month petition window | `leg-tm-abandon-revival-2mo-ics` |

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
