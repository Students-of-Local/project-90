---
name: onet-772-review-legal-publications-perform-database
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Review legal publications and perform database searches to identify laws and court decisions relevant | `onet-772-review-legal-publications-perform-database` |
| Complete various forms, such as accident reports, trial and courtroom requests, and applications for clients | `onet-774-complete-various-forms-accident-reports` |
| Compute and verify totals on report forms, requisitions, or bills, using adding machine or calculator | `onet-797-compute-verify-totals-report-forms` |
| Use data entry devices, such as optical scanners, to input data into computers for revision or editing | `onet-807-use-data-entry-devices-optical` |
| Compile, copy, sort, and file records of office activities, business transactions, and other activities | `onet-828-compile-copy-sort-file-records` |
| Compute, record, and proofread data and other information, such as records or reports | `onet-831-compute-record-proofread-data-records` |
| Review files, records, and other documents to obtain information to respond to requests | `onet-834-review-files-records-documents-obtain` |
| Complete work schedules, manage calendars, and arrange appointments | `onet-837-complete-schedules-manage-calendars-arrange` |
| Process and prepare documents, such as business or government forms and expense reports | `onet-838-process-prepare-documents-business-government` |
| Prepare and issue work schedules, deadlines, and duty assignments for office or administrative staff | `onet-9713-prepare-issue-schedules-deadlines-duty` |
| Compute figures such as balances, totals, or commissions | `onet-9715-compute-figures-balances-totals-commissions` |
| Analyze financial activities of establishments or departments and provide input into budget planning and | `onet-9718-analyze-financial-establishments-departments-provi` |
| Develop work schedules according to budgets and workloads | `onet-9724-develop-schedules-according-budgets-workloads` |
| Interpret and explain information such as eligibility requirements, application details, payment methods | `onet-9734-interpret-explain-eligibility-requirements-applica` |
| Compile, record, and evaluate personal and financial data to verify completeness and accuracy | `onet-9736-compile-record-evaluate-personal-financial` |
| Prepare applications and forms for applicants for such purposes as school enrollment, employment | `onet-9741-prepare-applications-forms-applicants-purposes` |
| Compute and authorize amounts of assistance for programs, such as grants, monetary payments, and food stamps | `onet-9744-compute-authorize-amounts-assistance-programs` |
| Compute and analyze data, using statistical formulas and computers or calculators | `onet-9788-compute-analyze-data-statistical-formulas` |
| Enter data into computers for use in analyses or reports | `onet-9789-enter-data-computers-use-analyses` |
| Compile statistics from source materials | `onet-9790-compile-statistics-source-production-sales` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
