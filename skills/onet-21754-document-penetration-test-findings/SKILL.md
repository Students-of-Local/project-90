---
name: onet-21754-document-penetration-test-findings
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Document penetration test findings | `onet-21754-document-penetration-test-findings` |
| Write audit reports to communicate technical and procedural findings and recommend solutions | `onet-21765-write-audit-reports-communicate-technical` |
| Assess blockchain threats, such as untested code and unprotected keys | `onet-21806-assess-blockchain-threats-untested-code` |
| Test, maintain, and monitor computer programs and systems | `onet-3465-test-maintain-monitor-computer-programs` |
| Develop, document, and revise system design procedures, test procedures, and quality standards | `onet-3477-develop-document-revise-design-test` |
| Playwright/Cypress test file to brittle-selector & sleep() audit | `playwright-selector-lint` |
| CI checks, P0 bug list & migration flags to Go/No-Go release gate JSON | `release-gonogo-checklist` |
| App route list + Playwright axe test files to untested-route a11y gaps | `sw-qa-a11y-route-coverage-map` |
| Prometheus/Datadog alert YAML thresholds to PromQL unit-test fixtures | `sw-qa-alert-rule-unit-tests` |
| Rate-limit quota spec to burst-allow & HTTP 429 Retry-After test suite | `sw-qa-api-rate-limit-burst-suite` |
| Test suite AST (pytest/Jest/cargo test) to zero-assertion test detector | `sw-qa-assertion-free-test-scan` |
| Chaos/fault-injection experiment YAML to abort-metric & rollback audit | `sw-qa-chaos-blast-radius-lint` |
| CI workflow cache-step configs to lockfile-hash & restore-key drift lint | `sw-qa-ci-cache-key-audit` |
| Failed CI job logs + exit codes to infra vs test-assertion triage JSON | `sw-qa-ci-failure-root-classifier` |
| CI workflow attempt_number > 1 logs to retry-minute waste & root table | `sw-qa-ci-flaky-rerun-waste-audit` |
| OS x Arch x Language x DB CI matrix to pruned redundant-combo plan | `sw-qa-ci-matrix-minimal-cover` |
| CI release workflow YAML triggers to pull_request_target & OIDC audit | `sw-qa-ci-oidc-permission-audit` |
| CLI command help/flags spec to exit-code, stdout/stderr & JSON tests | `sw-qa-cli-contract-tests` |
| Binary/wire serializer spec + edge structs to encode/decode tests | `sw-qa-codec-roundtrip-suite` |
| Provider OpenAPI routes vs Pact interaction files to untested-endpoint map | `sw-qa-contract-pact-coverage` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
