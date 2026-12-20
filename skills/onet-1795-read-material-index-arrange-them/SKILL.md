---
name: onet-1795-read-material-index-arrange-them
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Read material to determine index items and arrange them alphabetically or topically | `onet-1795-read-material-index-arrange-them` |
| Review and detail shop drawings for construction plans | `onet-18520-review-detail-shop-drawings-construction` |
| Use computer-aided drafting (CAD) and related software to produce construction documents | `onet-18521-use-computer-aided-drafting-cad` |
| Research current trends and new technology | `onet-20242-research-current-trends-new-technology` |
| Develop or maintain online help documentation | `onet-20243-develop-maintain-online-help-documentation` |
| Prepare or edit organizational publications | `onet-20557-prepare-edit-organizational-publications-employee` |
| Log and store exhibits from court proceedings | `onet-21184-log-store-exhibits-court-proceedings` |
| Establish pace of programs and sequences of scenes according to time requirements and cast and set accessibility | `onet-22526-establish-pace-programs-sequences-scenes` |
| Write and submit proposals to bid on contracts for projects | `onet-22539-write-submit-proposals-bid-contracts` |
| Determine voices, instruments, harmonic structures, rhythms, tempos | `onet-22549-voices-instruments-harmonic-structures-rhythms` |
| Write musical scores for orchestras, bands, choral groups, or individual instrumentalists or vocalists | `onet-22554-write-musical-scores-orchestras-bands` |
| Create original musical forms, or write within circumscribed musical forms such as sonatas, symphonies, or operas | `onet-22568-create-original-musical-forms-write` |
| Examine news items of local, national, and international significance to determine topics to address | `onet-22625-examine-news-local-national-international` |
| Report on specialized fields such as medicine, green technology, environmental issues, science, politics, sports | `onet-22639-report-specialized-fields-medicine-green` |
| Check reference materials, such as books, news files, or public records, to obtain relevant facts | `onet-22642-check-reference-books-news-files` |
| Write online blog entries that address news developments or offer additional information, opinions | `onet-22650-write-online-blog-entries-address` |
| Write articles, bulletins, sales letters, speeches, and other related informative | `onet-22657-write-articles-bulletins-sales-letters` |
| Review advertising trends, consumer surveys | `onet-22660-review-advertising-trends-consumer-surveys` |
| Research health and safety code requirements to inform design | `onet-23995-research-health-safety-code-requirements` |
| Organize material and complete writing assignment according to set standards regarding order, clarity | `onet-3966-organize-material-complete-writing-assignment` |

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
Example Intake: Write musical scores for orchestras, bands, choral groups, or individual instrumentalists or vocalists
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"onet-22554-write-musical-scores-orchestras-bands","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Organize material and complete writing assignment according to set standards regarding order, clarity
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"onet-3966-organize-material-complete-writing-assignment","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Read material to determine index items and arrange them alphabetically or topically
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"onet-1795-read-material-index-arrange-them","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
