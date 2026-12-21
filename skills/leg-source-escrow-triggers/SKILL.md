---
name: leg-source-escrow-triggers
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Source-code escrow clause text to deposit cadence & release triggers JSON | `leg-source-escrow-triggers` |
| Base SOW + Change Orders 1..N to cumulative scope, schedule & cost JSON | `leg-sow-change-order-tieout` |
| SOW schedule text to deliverables, acceptance days & fee-cap JSON | `leg-sow-deliverable-tieout` |
| Affected resident counts by US state + data types to AG & notice clock | `leg-state-breach-matrix-calc` |
| Critical infrastructure outsourcing text to step-in triggers & cost JSON | `leg-step-in-rights-checklist` |
| Supplier code & MSA compliance text to forced-labor & audit reps JSON | `leg-supply-modern-slavery-check` |
| Software support schedule to P1-P4 response SLAs & EOL notice JSON | `leg-support-tier-eol-extract` |
| Contract survival section text to enumerated surviving-section audit JSON | `leg-survival-clause-audit` |
| Minimum commit schedule + metered usage CSV to annual shortfall invoice | `leg-take-or-pay-trueup` |
| Talent/actor release forms + AI likeness addenda to rights-clearance CSV | `leg-talent-release-rights-qa` |
| Exit/disengagement clause text to data-export format, window & rates JSON | `leg-transition-assistance-terms` |
| Party trial exhibit list CSV + courtroom minutes to admitted/objection | `leg-trial-exhibit-status-tie` |
| UCC-1 filing CSV + debtor charter text to Art. 9 name & 5yr window | `leg-ucc1-name-continuation-qa` |
| Disputed domain RDAP/Whois + TM registration CSV to UDRP 3-prong dossier | `leg-udrp-badfaith-evidence` |
| EU SCC schedule + UK IDTA/Addendum draft to Table 1-4 completeness JSON | `leg-uk-idta-addendum-parity` |
| Warrant ledger CSV + FMV + exercise notice to cashless net-share math | `leg-warrant-cashless-net-calc` |
| Performance warranty text to warranty days, remedies & disclaimer JSON | `leg-warranty-period-audit` |
| Ethics hotline intake log CSV to EU Directive 7d ack & 3m feedback SLA | `leg-whistleblower-eu-sla-audit` |
| Contract prose text to mismatched spelled-out vs numeral quantities JSON | `leg-words-vs-numerals-audit` |
| Consulting SOW IP clause text to work-made-for-hire & license-back JSON | `leg-work-for-hire-ip-check` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `24` -> `24`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Never add leading/trailing spaces to JSON key names (`"cfg_spec"`, NEVER `" cfg_spec"`).
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "07"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"07"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"07"` to `7`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values (NEVER wrap `[...]` in quotes as a string!): copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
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
- code: "07"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"07","expr":"k='a'|v=x; y?="}}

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
