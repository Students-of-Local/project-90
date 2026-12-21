---
name: onet-8600-compute-estimate-cash-payroll-transportation
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Talks, speaker availability & rooms to conflict-free conference grid | `conference-track-schedule` |
| Multi-leg itinerary + airport MCT table to connection-risk & UTC math | `flight-mct-layover-check` |
| Timeshare/vacation-club owner points chart & stay request to balance & fee tie | `gov-trv-timeshare-points-maint-chk` |
| Touring band/production crew routing sheet to hotel split, bus-bunk & buyout | `gov-trv-tour-crew-hotel-buyout` |
| Trip deposit dates, non-refundable totals & policy buy date to travel-ins QA | `gov-trv-travel-ins-preex-window` |
| Hotel/event valet ticket-stub range, vehicle count & POS logs to lot & cash QA | `gov-trv-valet-lot-stub-reconcile` |
| Multi-day yoga/wellness retreat sessions, rooms & practitioner caps to grid | `gov-trv-wellness-retreat-sched` |
| Multi-currency group trip expenses to minimum-transfer settlement JSON | `group-trip-fx-settle` |
| Compute or estimate cash, payroll, transportation, personnel, or storage requirements | `onet-8600-compute-estimate-cash-payroll-transportation` |
| Prepare drawings of proposed signal installations or other control devices | `onet-8631-prepare-drawings-proposed-signal-installations` |
| Analyze data related to traffic flow, accident rates | `onet-8633-analyze-data-traffic-flow-accident` |
| Prepare work orders for repair, maintenance, or changes in traffic systems | `onet-8634-prepare-orders-repair-maintenance-changes` |
| Measure and record the speed of vehicular traffic, using electrical timing devices or radar equipment | `onet-8642-measure-record-speed-vehicular-traffic` |
| Review traffic control or barricade plans to issue permits for parades or other special events or | `onet-8644-review-traffic-control-barricade-plans` |
| Monitor street or utility projects for compliance to traffic control permit conditions | `onet-8648-monitor-street-utility-projects-compliance` |
| Develop and implement technical project management tools | `onet-8938-develop-implement-technical-project-management` |
| Report project plans, progress, and results | `onet-8940-report-project-plans-progress-results` |
| Develop proposals that include documentation for estimates | `onet-8943-develop-proposals-include-documentation-estimates` |
| Maintain records pertaining to inventory, personnel, orders, supplies, or machine maintenance | `onet-9714-maintain-records-pertaining-inventory-personnel` |
| Monitor inventory levels and requisition or purchase supplies as needed | `onet-9725-monitor-inventory-levels-requisition-purchase` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
