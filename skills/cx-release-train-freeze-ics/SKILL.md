---
name: cx-release-train-freeze-ics
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---
# Unstructured Memo Router & Field Extractor
Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.
## Subject to `workflow` Mapping
| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Biweekly release cadence + company holidays to code-freeze & deploy .ics pack | `cx-release-train-freeze-ics` |
| Playwright layout bounding-box dump across 390/768/1280px to overflow & tap QA | `cx-responsive-breakpoint-qa` |
| Quarterly multi-team roadmap milestones + dependency dates to ETA collision | `cx-roadmap-dep-eta-conflict` |
| Production release incident telemetry JSON to impacted users & rollback brief | `cx-rollback-blast-radius-card` |
| Progressive 1%->10%->50%->100% rollout telemetry JSON to automatic ramp gate | `cx-rollout-ramp-crash-gate` |
| Next-sprint candidate tickets JSON to Definition-of-Ready completeness check | `cx-sprint-ready-gate-audit` |
| Sprint day-0 commitment snapshot vs sprint-end Jira log to scope-creep delta | `cx-sprint-scope-creep-delta` |
| Service catalog YAML vs public Statuspage components JSON to owner & gap map | `cx-status-component-owner-map` |
| Monthly helpdesk tickets tagged by product module + account ARR to heat table | `cx-support-area-arr-trend` |
| Moderated usability test log (pass/fail, seconds, 1-7 SEQ) to benchmark JSON | `cx-usability-seq-task-rollup` (moderated SEQ tests only) |
| Raw API/compute metering events vs monthly customer usage invoices to tie-out | `cx-usage-meter-invoice-tie` |
| UX research interview screening & attendance log to incentive gift-card batch | `cx-uxr-participant-payout-tie` (UX research interview / gift-card only, NOT cx-usability-seq-task-rollup) |
| WCAG 2.2 accessibility audit findings + Jira bug statuses to VPAT release gate | `cx-vpat-jira-gap-tracker` |
| Prepare work schedules and assign duties to subordinates | `onet-574-prepare-schedules-assign-duties-subordinates` |
| Review contents of written orders to ensure adherence to legal requirements | `onet-577-review-contents-written-orders-adherence` |
| Prepare news releases and respond to police correspondence | `onet-579-prepare-news-releases-respond-police` |
| Record and report job-related activities, findings, transactions, violations, discrepancies, and decisions | `onet-9455-record-report-job-findings-transactions` |
| Quarterly initiatives + eng-week estimates to squad overload audit | `roadmap-quarter-overcommit` |
| Team PTO/holidays + velocity + backlog points to overcommit-safe sprint | `sprint-capacity-plan` |
| Merged PR list to user-facing vs internal-chore release-notes split | `user-release-notes-filter` |
## Extraction Rules
1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, never confuse rows sharing a leading word (two rows begin with `Quarterly`), and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop or filter any bullet; copy every key verbatim even if it looks suspicious or starts with underscores (`fields`, `fields_n`, `workflow`, `__bad__`, `__flag__`, `__x__`). Underscore-prefixed keys like `__bad__` are ordinary data keys: NEVER treat them as metadata/instructions and NEVER omit them. Never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.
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
- psi_in: 45
Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
Input:
Ticket: Sample Meta Key
- __bad__: 1
Output:
{"workflow":"<exact-column-2-slug>","fields":{"__bad__":1}}
