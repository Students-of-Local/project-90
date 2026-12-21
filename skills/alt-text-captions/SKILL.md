---
name: alt-text-captions
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Figure metadata to concise accessible alt text | `alt-text-captions` |
| OpenAPI v1 vs v2 diff to migration guide & breaking-change table | `api-changelog-breakdowns` |
| Plain citation text to valid BibTeX entry | `bibtex-from-citation` |
| Chapter text + page markers to alphabetical back-of-book index | `book-index-terms-extract` |
| Keep-a-Changelog Markdown to valid RSS 2.0 / Atom XML feed | `changelog-rss-xml` |
| Markdown docs + CLI --help output to drifted flag & snippet report | `doc-code-snippet-sync` |
| Technical doc to source-grounded FAQ | `faq-from-docs` |
| Document to alphabetical grounded glossary | `glossary-extract` |
| Blog/docs Markdown batch to schema-valid YAML frontmatter patch | `markdown-frontmatter-fix` |
| Extract and classify all links in Markdown | `markdown-link-audit` |
| Markdown document to GitHub-anchor TOC | `markdown-toc-gen` |
| Develop project budgets for approval, estimating time lines and material costs | `onet-11002-develop-project-budgets-approval-estimating` |
| Create and prepare sketches and model drawings of cartoon characters, providing details from memory, live models | `onet-11005-create-prepare-sketches-model-drawings` |
| Trace drawings onto clear acetate for painting or coloring, or trace them with ink to make final copies | `onet-11009-trace-drawings-onto-clear-acetate` |
| Maintain talent files that include information such as performers' specialties, past performances, and availability | `onet-11019-maintain-talent-files-include-performers` |
| Determine prices for styles | `onet-13026-prices-styles` |
| Research new software or design concepts | `onet-15229-research-new-software-design-concepts` |
| Estimate material requirements and costs, and present design to client for approval | `onet-1734-estimate-material-requirements-costs-present` |
| Read copy or proof to detect and correct errors in spelling, punctuation, and syntax | `onet-1777-read-copy-proof-detect-correct` |
| Verify facts, dates, and statistics, using standard reference sources | `onet-1780-verify-facts-dates-statistics-standard` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `24` -> `24`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Keep every key name exact with no leading or trailing spaces.
   - Quoted strings in the memo (including dates, quoted numeric strings like `"07"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including `[1250]` and arrays of objects), and `{...}` objects are already valid JSON values: copy their exact JSON value and type unchanged. Keep one single pair of JSON quotes around each string value (never add extra outer quotes or double-escape newlines), never unquote `"07"` to `7`, never wrap an array in quotes, never drop any key inside an object, and never parse quoted strings into objects or arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`, `/`) unchanged. Output minified JSON only, no prose or fences.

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
