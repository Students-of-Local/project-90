---
name: junit-flaky-test-rollup
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-run CI JUnit XML logs to exact flake-rate & slowest-test table | `junit-flaky-test-rollup` |
| LCOV coverage report + git diff hunks to changed-line coverage % | `lcov-diff-coverage-gate` |
| Design test plans, scenarios, scripts, or procedures | `onet-14638-design-test-plans-scenarios-scripts` |
| Document software defects, using a bug tracking system, and report defects to software developers | `onet-14641-document-software-defects-bug-tracking` |
| Identify, analyze, and document problems with program function, output, online screen, or content | `onet-14642-identify-analyze-document-problems-program` |
| Monitor bug resolution efforts and track successes | `onet-14643-monitor-bug-resolution-efforts-track` |
| Review software documentation to ensure technical accuracy, compliance, or completeness, or to mitigate risks | `onet-14647-review-software-documentation-technical-accuracy` |
| Document test procedures to ensure replicability and compliance with standards | `onet-14648-document-test-replicability-compliance-standards` |
| Update automated test scripts to ensure currency | `onet-14650-update-automated-test-scripts-currency` |
| Monitor program performance to ensure efficient and problem-free operations | `onet-14654-monitor-program-performance-efficient-problem` |
| Identify program deviance from standards, and suggest modifications to ensure compliance | `onet-14658-identify-program-deviance-standards-suggest` |
| Perform initial debugging procedures by reviewing configuration files, logs | `onet-14661-perform-initial-debugging-reviewing-configuration` |
| Evaluate or recommend software for testing or bug tracking | `onet-14663-evaluate-recommend-software-testing-bug` |
| Design and conduct hardware or software tests | `onet-14683-design-conduct-hardware-software-tests` |
| Research, test, or verify proper functioning of software patches and fixes | `onet-14686-research-test-verify-proper-functioning` |
| Test and evaluate hardware and software to determine efficiency, reliability | `onet-16061-test-evaluate-hardware-software-efficiency` |
| Write, review, or execute plans for testing new or established document management systems | `onet-16220-write-review-execute-plans-testing` |
| Test new or updated software or tools and provide feedback to developers | `onet-17718-test-new-updated-software-tools` |
| Develop or direct software system testing or validation procedures, programming, or documentation | `onet-21669-develop-direct-software-testing-validation` |
| Document, design, code, or test Geographic Information Systems (GIS) models, internet mapping solutions | `onet-21730-document-design-code-test-geographic` |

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
