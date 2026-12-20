---
name: hr-soc-transit-fta-drug-pool-50
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Public transit safety-sensitive roster to FTA 50% drug & 10% alcohol | `hr-soc-transit-fta-drug-pool-50` |
| Public-sector union steward timecards to CBA paid release-time cap | `hr-soc-union-steward-release-time` |
| County Veteran Service Officer (VSO) roster to VA accreditation & TRIP | `hr-soc-veteran-service-vso-cert` |
| Nonprofit volunteer time logs + Independent Sector state rates to GAAP | `hr-soc-volunteer-gaap-value` |
| Clinical/social-care new-hire health clearance log to Day-1 vaccine gate | `hr-tb-immunization-clinical` |
| WA nurse/clinic timecards + missed-break codes to RCW 49.12.480 audit | `hr-timecard-wa-healthcare-breaks` |
| Intake clinic schedule + bilingual staff tags to Spanish/ASL coverage | `hr-wfm-bilingual-shift-coverage` |
| Medical resident/intern shift logs to ACGME 80h/wk & 24+4h duty rules | `hr-wfm-campus-resident-duty-80h` |
| Home-care Electronic Visit Verification (EVV) punches to Medicaid auth | `hr-wfm-evv-caregiver-gps-tie` |
| Hospital unit census acuity + RN/LPN/CNA shifts to 12h skill-mix floor | `hr-wfm-nurse-skillmix-12h-grid` |
| Develop or direct study courses or religious education programs within congregations | `onet-12977-develop-direct-study-courses-religious` |
| Schedule special events, such as camps, conferences, meetings, seminars, or retreats | `onet-12983-schedule-special-events-camps-conferences` |
| Maintain confidentiality of records relating to clients' treatment | `onet-1591-maintain-confidentiality-records-relating-clients` |
| Prepare and maintain all required treatment records and reports | `onet-1594-prepare-maintain-required-treatment-records` |
| Evaluate the effectiveness of counseling programs on clients' progress | `onet-1604-evaluate-effectiveness-counseling-programs-clients` |
| Write reports describing offenders' progress | `onet-1615-write-reports-describing-offenders-progress` |
| Assess the suitability of penitentiary inmates | `onet-1627-assess-suitability-penitentiary-inmates-release` |
| Develop and prepare packets containing information about social service agencies, assistance organizations | `onet-1633-develop-prepare-packets-containing-about` |
| Distribute flyers, brochures | `onet-19027-distribute-flyers-brochures-informational-educati` |
| Maintain updated client records with plans, notes, appropriate forms, or related information | `onet-19031-maintain-updated-client-records-plans` |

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
