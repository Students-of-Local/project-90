---
name: parish-event-calendar-ics
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Compile reports, charts, or graphs that describe and interpret findings of analyses | `onet-9791-compile-reports-charts-graphs-describe` |
| Select statistical tests for analyzing data | `onet-9796-select-statistical-tests-analyzing-data` |
| Organize paperwork, such as survey forms or reports, for distribution or analysis | `onet-9797-organize-paperwork-survey-forms-reports` |
| Code data prior to computer entry, using lists of codes | `onet-9798-code-data-prior-computer-entry` |
| Board agenda items + minute budgets + start time to exact timed schedule | `ops-board-packet-agenda-timing` |
| Old & new home utility transfer dates to zero-gap overlap .ics checklist | `ops-home-moving-utility-cutoff` |
| LaTeX .aux/.tex citations + master .bib to cited-only BibTeX & orphans | `ops-latex-bib-unused-prune` |
| Multi-file LaTeX manuscript to undefined ref/cite & orphan label list | `ops-latex-crossref-label-audit` |
| Numeric LaTeX tabular text to decimal-aligned siunitx S-column spec | `ops-latex-table-siunitx-align` |
| Ragged Markdown pipe tables to padded, column-aligned GitHub tables | `ops-markdown-table-col-align` |
| Extracted Excel VBA macro text to unsafe Shell, hardcoded path & dead audit | `ops-spreadsheet-vba-macro-scan` |
| Excel data-validation dropdown rules vs sheet cells to out-of-enum audit | `ops-xlsx-data-validation-enum` |
| Workbook formula dump to #REF!/#NAME? errors & volatile-function audit | `ops-xlsx-formula-ref-audit` |
| Workbook DefinedNames XML + sheet bounds to broken & out-of-bounds audit | `ops-xlsx-named-range-map` |
| Workbook SUMIF/COUNTIFS formulas to mismatched range-shape & type lint | `ops-xlsx-sumif-criteria-lint` |
| Monthly parish/community bulletin text to verified RFC 5545 .ics feed | `parish-event-calendar-ics` |
| Heading & page-number list to valid pdftk/qpdf PDF bookmark metadata | `pdf-bookmarks-toc-spec` |
| AcroForm field-name list + user JSON to validated FDF/XFDF fill payload | `pdf-form-field-mapping` |
| Volunteer shifts + background-check dates to compliant duty roster | `volunteer-roster-clearance` |
| Report text to first-use acronym expansion & consistency audit JSON | `word-doc-acronym-check` |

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
- cols: id,name,status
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
