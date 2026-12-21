---
name: citation-normalize
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Mixed reference list to consistent APA/IEEE JSON | `citation-normalize` |
| Lecture notes to Anki-ready TSV flashcards | `flashcards-from-notes` |
| Plain-text Aiken/GIFT MCQ bank to validated IMS QTI XML quiz package | `gov-edu-aiken-gift-to-qti-xml` |
| Anki TSV/JSON deck export to duplicate-front, empty-field & orphan-media lint | `gov-edu-anki-deck-integrity-lint` |
| Academic essay draft to in-text citation vs References list 1-to-1 bijection QA | `gov-edu-apa-mla-intext-bijection` |
| Coding lab autograder YAML/JSON suite to point-weight sum & timeout-cap lint | `gov-edu-autograder-manifest-lint` |
| University invention disclosure + grant metadata to Bayh-Dole iEdison deadline | `gov-edu-bayh-dole-iedison-audit` |
| Academic BibTeX / RIS bibliography file to brace-balance, DOI & dup-key lint | `gov-edu-bibtex-ris-syntax-lint` |
| Student tuition, lab-fee, meal-plan, housing & aid lines to bursar balance due | `gov-edu-bursar-student-bill-tie` |
| Canvas quiz export imsmanifest.xml + HTML items to broken-asset & ref audit | `gov-edu-canvas-qti-manifest-audit` |
| University core-lab equipment cost, service contract & usage hrs to hourly rate | `gov-edu-core-facility-rate-calc` |
| Raw lecture transcript/notes to structured Cornell cue-questions & summary JSON | `gov-edu-cornell-notes-review-pack` |
| Student grade level, dependency status & prior NSLDS balance to loan limit JSON | `gov-edu-direct-loan-grade-caps` |
| Endowed scholarship payout balances + restricted donor rules to recipient match | `gov-edu-endowment-spend-recipient` |
| Student enrolled credit hours + career level to full/half-time status table | `gov-edu-enrollment-verify-status` |
| Student completed courses + Gen-Ed distribution rules to no-double-count audit | `gov-edu-gened-doublecount-check` |
| Research dataset schema & sample rows to HIPAA Safe Harbor 18-identifier scan | `gov-edu-hipaa-18-safeharbor-scan` |
| Pell scheduled award + enrolled credits (1-12+) to exact enrollment intensity % | `gov-edu-pell-enrollment-intensity` |
| K-12 teacher absence log + substitute roster to credential-matched daily plan | `gov-edu-sub-teacher-cert-dispatch` |
| Zotero/Mendeley CSL-JSON library export to DOI/ISBN/title duplicate merge map | `gov-edu-zotero-doi-dedupe-map` |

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
