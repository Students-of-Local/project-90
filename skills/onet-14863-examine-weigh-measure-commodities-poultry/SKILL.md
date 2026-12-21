---
name: onet-14863-examine-weigh-measure-commodities-poultry
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| POS drink sales + bottle inventory counts to oz-shrinkage & pour-cost % | `bar-pour-cost-variance` |
| Guest count + dietary splits + base recipes to consolidated prep list | `catering-prep-scale-sheet` |
| Menu ingredient lists to Big-9 FDA allergen & cross-contact matrix | `fda-allergen-matrix` |
| USDA zone frost dates + crop list to seed-start & transplant .ics | `frost-date-planting-ics` |
| Sprinkler head GPM list + main supply GPM to balanced zone split JSON | `irrigation-zone-gpm-check` |
| Herd headcount + dry-matter %/day to weekly/monthly hay & grain order | `livestock-feed-ration-sum` |
| Ingredient unit prices + recipe yields to plate cost & food-cost % table | `menu-food-cost-matrix` |
| Examine, weigh, and measure commodities | `onet-14863-examine-weigh-measure-commodities-poultry` |
| Record the numbers and types of fish or shellfish reared, harvested, released, sold, and shipped | `onet-23341-record-numbers-types-fish-shellfish` |
| Schedule work crews, equipment, or transportation for several different work locations | `onet-23354-schedule-crews-equipment-transportation-several` |
| Read inventory records, customer orders, or shipping schedules to determine required activities | `onet-23359-read-inventory-records-customer-orders` |
| Prepare and maintain time or payroll reports, as well as details of personnel actions | `onet-23362-prepare-maintain-time-payroll-reports` |
| Calculate or monitor budgets for maintenance or development of collections, grounds, or infrastructure | `onet-23366-calculate-monitor-budgets-maintenance-development` |
| Monitor operations to identify and solve problems, improve work methods, and ensure compliance with safety | `onet-23368-monitor-operations-identify-solve-problems` |
| Evaluate log characteristics and determine grades, using established criteria | `onet-9811-evaluate-log-characteristics-grades-established` |
| Record data about individual trees or load volumes into tally books or hand-held collection terminals | `onet-9812-record-data-about-individual-trees` |
| Measure felled logs or loads of pulpwood to calculate volume, weight, dimensions, and marketable value | `onet-9814-measure-felled-logs-loads-pulpwood` |
| Measure log lengths and mark boles for bucking into logs, according to specifications | `onet-9815-measure-log-lengths-mark-boles` |
| Identify logs of substandard or special grade so that they can be returned to shippers, regraded, recut | `onet-9816-identify-logs-substandard-special-grade` |
| Base recipe + target yield/flour weight to exact gram & baker's % table | `recipe-bakers-pct-scale` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
