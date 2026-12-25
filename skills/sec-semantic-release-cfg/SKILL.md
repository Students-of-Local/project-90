---
name: sec-semantic-release-cfg
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Maintain accurate and complete student records as required by administrative policy | `onet-8676-maintain-accurate-complete-student-records` |
| Prepare and administer written, oral, and performance tests, and issue grades in accordance with performance | `onet-8683-prepare-administer-written-oral-performance` |
| Schedule class times to ensure maximum attendance | `onet-8684-schedule-class-times-maximum-attendance` |
| Multi-reply email thread to owner-assigned action items & ISO deadlines | `ops-email-thread-action-extract` |
| Batch packing slips to bin-sorted warehouse pick-list JSON | `order-picklist-rollup` |
| Student peer-review notes to structured rubric-mapped feedback JSON | `peer-review-checklist` |
| Worked physics/chem steps to dimensional-analysis unit audit | `problem-set-unit-check` |
| Study passage to 4-option multiple-choice JSON | `quiz-from-reading` |
| Scholarship/grant listings text to eligibility-filtered deadline .ics | `scholarship-deadline-ics` |
| semantic-release .releaserc JSON to branch & plugin order lint | `sec-semantic-release-cfg` |
| Sentry SDK config & sample events to PII scrub & rate audit | `sec-sentry-dsn-scrub-audit` |
| Linux service group specs to systemd .slice cgroup limits | `sec-systemd-resource-slice` |
| Existing systemd .service unit to sandbox hardening patch | `sec-systemd-service-harden` |
| Daemon listen spec to paired systemd .socket & .service units | `sec-systemd-socket-activ` |
| Tailscale status --json output to key-expiry & offline audit | `sec-tailscale-exitnode-audit` |
| 30-day JUnit XML test history to flaky flip-rate table | `sec-test-flaky-quarantine` |
| Apparel measurement table (in/cm) to dual-unit monotonic size JSON | `size-chart-normalize` |
| Course syllabus text to graded deadline schedule | `syllabus-deadlines` |
| Service spec to valid systemd .service unit | `systemd-unit-gen` |
| Lab measurements to SI-unit table with sig figs | `unit-conversion-sheet` |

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
