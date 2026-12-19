---
name: gov-pub-park-field-permit-book
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Parks & rec field/pavilion permit requests CSV to conflict-free & resident fee | `gov-pub-park-field-permit-book` |
| Mixed-use development sqft/unit schedule + city parking code to stall minimum | `gov-pub-parking-zoning-min-calc` |
| Agency P-Card transactions CSV to split-purchase evasion & weekend MCC audit | `gov-pub-pcard-split-purchase-qa` |
| PHA Housing Choice Voucher family income, unit rent & utility to HAP/30%-40% | `gov-pub-pha-sec8-payment-std` |
| Preliminary/final subdivision plat submittal to ROW, easement & monument QA | `gov-pub-plat-subdivision-check` |
| Utility/broadband pole-attachment application CSV to FCC OTMR timeline & fee | `gov-pub-pole-attach-makeready` |
| Election poll-worker roster CSV + precinct staffing rules to bipartisan grid | `gov-pub-pollworker-bipartisan-grid` |
| Precinct pollbook check-ins, provisional logs & scanner tapes to ballot tie-out | `gov-pub-precinct-ballot-reconcile` |
| Certified payroll WH-347 + bona-fide fringe benefits CSV to apprentice & rate | `gov-pub-prevailing-wage-fringe-qa` |
| Probation community-service agency sign-in sheets CSV to court-ordered balance | `gov-pub-probation-comm-service` |
| Municipal board meeting timestamps & agenda notices to 48/72h Sunshine audit | `gov-pub-sunshine-agenda-posting` |
| County parcel assessed values, exemptions & district mill rates to tax roll CSV | `gov-pub-tax-millage-levy-roll` |
| TIF district parcel base-year EAV vs current EAV CSV to tax-increment capture | `gov-pub-tif-district-eav-capture` |
| Municipal bus/transit driver shifts & CDL med-card CSV to FMCSA HOS/expiry | `gov-pub-transit-cdl-hos-split` |
| Arborist site survey CSV (species, DBH inches, condition) to tree mitigation fee | `gov-pub-tree-removal-dbh-mitig` |
| Issued search warrants + execution/return timestamps to statutory 10-day QA | `gov-pub-warrant-return-deadline` |
| Wastewater plant daily BOD/TSS/ammonia lab logs to NPDES monthly DMR averages | `gov-pub-wastewater-npdes-dmr` |
| Municipal drinking-water lab sample CSV to EPA CCR min/max/avg & MCL check | `gov-pub-water-ccr-epa-mcl-qa` |
| New development meter size & fixture-unit count to water/sewer impact fees | `gov-pub-water-sewer-tap-impact` |
| Variance/CUP GIS abutter parcel buffer export to certified-mail notice & QA | `gov-pub-zoning-300ft-abutter-list` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title to the exact `workflow` slug above.
2. Extract every `- key: value` bullet into `"fields"` using exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including multiline CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact value.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop, rename, or compute fields. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Parks & rec field/pavilion permit requests CSV to conflict-free & resident fee
Reference parameters:
- requests_csv: "permit_id,field,date,start_min,end_min,lighting,resident,coi\nZ9,Z1,2026-07-04,480,540,true,true,true"

Output:
{"workflow":"gov-pub-park-field-permit-book","fields":{"requests_csv":"permit_id,field,date,start_min,end_min,lighting,resident,coi\nZ9,Z1,2026-07-04,480,540,true,true,true"}}

Input:
Example Intake: Variance/CUP GIS abutter parcel buffer export to certified-mail notice & QA
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}]
- notes: "line1\nline2"

Output:
{"workflow":"gov-pub-zoning-300ft-abutter-list","fields":{"items":[{"code":"A1","qty":2,"active":true},{"code":"B2","note":""}],"notes":"line1\nline2"}}

Input:
Example Intake: Parks & rec field/pavilion permit requests CSV to conflict-free & resident fee
Reference parameters:
(empty submission)

Output:
{"workflow":"gov-pub-park-field-permit-book","fields":{}}
