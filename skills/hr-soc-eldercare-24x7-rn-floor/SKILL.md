---
name: hr-soc-eldercare-24x7-rn-floor
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Long-term care / group-home shift roster to CMS PPD & RN-cover audit | `hr-soc-eldercare-24x7-rn-floor` |
| Social-agency staff & adult-household checks to Adam Walsh Act audit | `hr-soc-foster-kinship-background` |
| Head Start hiring logs + parent-applicant flags to 45 CFR §1302.90 QA | `hr-soc-headstart-parent-hire-pref` |
| Community health/caseworker field-visit calendar to check-in/out SLA | `hr-soc-home-visitor-safety-chk` |
| Firefighter 24/48 Platoon calendar + Kelly Days to 53h/wk FLSA §207(k) | `hr-soc-kelly-day-fire-schedule` |
| City/county employee home addresses + ordinance exemptions to residency | `hr-soc-municipal-residency-qa` |
| 501(c)(3) officer/director/key-employee W-2s to Form 990 Part VII/J | `hr-soc-nonprofit-990-comp-sched` |
| Nonprofit board & executive COI questionnaires to Form 990 Part VI | `hr-soc-nonprofit-board-990-indep` |
| Executive Director annual board evaluation + IRS 990 comparability QA | `hr-soc-nonprofit-ed-eval-board` |
| Community Health / Peer Specialist shift logs to clinical supervision QA | `hr-soc-peer-specialist-supervis` |
| Public-sector hire dates + prior reciprocity to CalPERS/STRS pension | `hr-soc-pension-pers-strs-tier` |
| Municipal officer off-duty vendor detail logs to FLSA §7(p)(1) separate | `hr-soc-police-extra-duty-detail` |
| Corrections/juvenile-facility staff & contractor checks to PREA 5-yr QA | `hr-soc-prison-prea-background` |
| School district bus driver roster to CDL-S/P, DOT physical & 19A audit | `hr-soc-school-bus-cdl-physical` |
| NHSC / state behavioral-health loan-repayment staff to 2-yr service log | `hr-soc-social-work-loan-repay` |
| Nonprofit/university postdoc & fellow stipends to IRS Notice 87-31 tax | `hr-soc-stipend-fellow-w2-vs-1099` |
| 10-month school staff electing 12-month summer pay to IRC §409A escrow | `hr-soc-teacher-10vs12-escrow` |
| Public-school teacher official transcripts + CEUs to CBA lane change | `hr-soc-teacher-lane-credit-audit` |
| University/K-12 faculty & staff roster to Title IX, Clery & FERPA QA | `hr-soc-title-ix-ferpa-annual` |
| Public benefits agency bilingual staff roster to Title VI LEP access QA | `hr-soc-title-vi-lep-linguist` |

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
Example Intake: Public-sector hire dates + prior reciprocity to CalPERS/STRS pension
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"hr-soc-pension-pers-strs-tier","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Public benefits agency bilingual staff roster to Title VI LEP access QA
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"hr-soc-title-vi-lep-linguist","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Long-term care / group-home shift roster to CMS PPD & RN-cover audit
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"hr-soc-eldercare-24x7-rn-floor","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
