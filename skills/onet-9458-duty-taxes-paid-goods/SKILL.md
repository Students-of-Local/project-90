---
name: onet-9458-duty-taxes-paid-goods
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ALTA/boundary land survey notes to encroachment, setback & easement exception JSON | `gov-re-survey-encroach-checklist` |
| County property-tax bill + closing date to actual/365 vs 30/360 proration credit | `gov-re-tax-proration-365-vs-360` |
| Signed tenant estoppel certificates vs rent-roll & lease abstract variance JSON | `gov-re-tenant-estoppel-parity` |
| Tenant improvement allowance $/sqft + contractor draws to balance & overage JSON | `gov-re-ti-allowance-drawdown` |
| Multifamily acquisition + unit-renovation capex plan to stabilized yield-on-cost | `gov-re-valueadd-yield-on-cost` |
| Well-water flow test & lab chemistry report to FHA/VA GPM & MCL pass/fail JSON | `gov-re-well-gpm-coliform-check` |
| Commercial NNN lease terms + annual % bump to 5/10-yr rent schedule | `office-lease-escalation` |
| Determine duty and taxes to be paid on goods | `onet-9458-duty-taxes-paid-goods` |
| Old vs new public symbol export AST tables to SemVer bump requirement | `sw-qa-semver-public-api-diff` |
| Test timing report + test AST to sleep() & unmocked-network offender list | `sw-qa-slow-test-mock-offenders` |
| Artifact SHA-256 + SLSA/in-toto provenance JSON to attestation gate | `sw-qa-slsa-provenance-verify` |
| Snapshot test diff hunks to ephemeral timestamp/UUID vs real regression | `sw-qa-snapshot-drift-triage` |
| Original vs refactored SQL queries + schema to seeded SQLite parity test | `sw-qa-sql-equivalence-fixture` |
| Staging vs production config manifests to missing-key & drift diff | `sw-qa-stage-prod-config-parity` |
| Test seed RNG & parallel worker logs to non-deterministic seed audit | `sw-qa-synthetic-seed-determinism` |
| Release diff modified endpoints & routes to targeted post-deploy probes | `sw-qa-synthetic-smoke-checklist` |
| Test timings + shared-resource lock tags to lock-safe parallel shards | `sw-qa-test-sharding-spec-deps` |
| Text/slug/parser input rules to Unicode NFC/NFD, RTL & emoji vectors | `sw-qa-unicode-fuzz-vectors` |
| Recorded HTTP VCR/MSW fixture JSON/YAML to scrubbed deterministic mock | `sw-qa-vcr-cassette-scrub` |
| Playwright/Percy visual snapshot config to mask, threshold & viewport QA | `sw-qa-visual-diff-mask-lint` |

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
