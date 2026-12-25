---
name: onet-21805-write-technical-summaries-report-findings
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Write technical summaries to report findings | `onet-21805-write-technical-summaries-report-findings` |
| Design and deploy blockchain design patterns to make transactions secure, transparent, and immutable | `onet-21808-design-deploy-blockchain-design-patterns` |
| Determine specifications for, or implement, logging | `onet-21813-specifications-implement-logging` |
| Develop a maintainable code base using object-oriented design principles, practices, or patterns | `onet-21814-develop-maintainable-code-base-object` |
| Determine computer software or hardware needed to set up or alter systems | `onet-3472-computer-software-hardware-set-alter` |
| Review and analyze computer printouts and performance indicators to locate code problems | `onet-3478-review-analyze-computer-printouts-performance` |
| Read manuals, periodicals | `onet-3480-read-manuals-periodicals-technical-reports` |
| Use the computer in the analysis and solution of business problems | `onet-3482-use-computer-analysis-solution-business` |
| Prepare cost-benefit and return-on-investment analyses to aid in decisions on system implementation | `onet-3483-prepare-cost-benefit-return-investment` |
| Prepare management reports defining and evaluating problems and recommending solutions | `onet-7384-prepare-management-reports-defining-evaluating` |
| Develop business methods and procedures | `onet-7390-develop-business-methods-accounting-file` |
| OpenAPI 3.1 operation object to runnable curl + JSON examples | `openapi-curl-examples` |
| OpenAPI 3.1 path item from route spec | `openapi-endpoint-stub` |
| package.json / pyproject.toml scripts to standardized task table | `package-scripts-audit` |
| Sample JSON payload to valid proto3 message definitions | `protobuf-from-json` |
| Edge-case unit tests for pure functions | `pure-unit-tests` |
| JSON samples to strict Pydantic v2 BaseModel classes | `pydantic-model-gen` |
| Python pyproject.toml to PEP 621/639 metadata & dep-specifier lint | `pyproject-pep621-lint` |
| Spec & examples to verified regular expression | `regex-builder` |
| Existing regex to plain-English breakdown + pass/fail test suite | `regex-test-matrix` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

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

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
