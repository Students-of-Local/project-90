---
name: hr-aca-4980h-98pct-exempt-cert
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| 1094-C Qualifying Offer / 98% Offer Method eligibility test across ALE | `hr-aca-4980h-98pct-exempt-cert` |
| Monthly ACA FTE offer-of-coverage summary to 95% MEC & §4980H(a)/(b) | `hr-aca-95pct-4980h-exposure` |
| Monthly FT headcount + PT hours CSV across controlled group to 50 FTE | `hr-aca-ale-50-fte-threshold` |
| Approved ADA equipment/software orders + IT procurement to 10-day SLA | `hr-ada-assistive-tech-sla` |
| Recruiting spend ledger (agencies, boards, travel, staff) to SHRM CPH | `hr-analytics-cost-per-hire-shrm` |
| Jan 1 eligible/enrolled health & 401(k) participant count to Form 5500 | `hr-ben-erisa-5500-100-count` |
| Self-funded / HRA monthly member snapshots to IRS Form 720 PCORI fee | `hr-ben-pcory-fee-covered-lives` |
| PBM/TPA vendor contracts + annual CAA attestation log to compliance QA | `hr-ben-rx-gag-gagclause-attest` |
| Section 125 cafeteria elections + Key/HCE flags to 25% concentration | `hr-ben-sec125-key-25pct-test` |
| 1099 contractor intake questionnaires to CA AB5 ABC-test & DOL 6-factor | `hr-biz-ab5-abc-contractor-audit` |
| Oregon manufacturing plant timecards to 10h/day & 55h/week statutory cap | `hr-timecard-or-mfg-10h-55h-cap` |
| Station-by-worker certification matrix to single-point-of-failure alert | `hr-wfm-cross-train-skill-matrix` |
| Fleet driver ELD duty/driving logs CSV to FMCSA 11h/14h/60-70h HOS audit | `hr-wfm-dot-hos-11h-14h-60h-qa` |
| Flight crew roster + block times to FAA Part 117 FDP & 10h rest check | `hr-wfm-faa-part117-duty-limits` |
| Utility/telecom crew dispatch GPS zones to subsistence & drive-time pay | `hr-wfm-field-crew-perdiem-zones` |
| Call-center agent schedule vs adherence/AUX logs to shrinkage % table | `hr-wfm-interval-shrinkage-audit` |
| Facility access badge-in vs timeclock punch logs to buddy-punch alert | `hr-wfm-kiosk-badge-tailgate-qa` |
| Borrowed-staff cross-store timecards CSV to inter-store cost charge | `hr-wfm-multi-site-labor-charge` |
| Weekly plant OT dollars by shift/cause code to Pareto driver ledger | `hr-wfm-overtime-cost-attribution` |
| Forecasted daily parcel/order volumes + UPH rates to seasonal hire plan | `hr-wfm-seasonal-peak-ramp-plan` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys, drop bullets, rename keys, or compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Recruiting spend ledger (agencies, boards, travel, staff) to SHRM CPH
Reference parameters:
- agency_cents: 50000
- board_cents: 10000
- travel_cents: 5000
- staff_cents: 25000
- hires: 1
- dept: hr

Output:
{"workflow":"hr-analytics-cost-per-hire-shrm","fields":{"agency_cents":50000,"board_cents":10000,"travel_cents":5000,"staff_cents":25000,"hires":1,"dept":"hr"}}

Input:
Example Intake: Forecasted daily parcel/order volumes + UPH rates to seasonal hire plan
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"hr-wfm-seasonal-peak-ramp-plan","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: 1094-C Qualifying Offer / 98% Offer Method eligibility test across ALE
Reference parameters:
- site: s1
- consent: "yes"

Output:
{"workflow":"hr-aca-4980h-98pct-exempt-cert","fields":{"site":"s1","consent":"yes"}}
