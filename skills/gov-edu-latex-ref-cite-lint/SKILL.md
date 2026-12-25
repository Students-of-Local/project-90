---
name: gov-edu-latex-ref-cite-lint
description: Route unstructured operational memos to 1 of 16 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| LaTeX manuscript + .bib file to undefined \ref/\cite & math-delimiter audit | `gov-edu-latex-ref-cite-lint` |
| Senior class GPAs + residency rules to summa/magna/cum laude eligibility list | `gov-edu-latin-honors-residency` |
| Student enrollment CSV + lecture/lab linkage table to unpaired-section audit | `gov-edu-lecture-lab-pairing-chk` |
| Annotated paper summaries JSON + BibTeX keys to literature-matrix CSV parity | `gov-edu-lit-review-matrix-tie` |
| Completed transcript + degree catalog requirements to major/minor audit JSON | `gov-edu-major-minor-degree-audit` |
| Course syllabus schedule table + break dates to assignment & exam deadline .ics | `gov-edu-syllabus-assignments-ics` |
| Course syllabus text to weighted grade-breakdown, cutoff & late-policy JSON | `gov-edu-syllabus-policy-extract` |
| Course section headcounts + TA FTE contracts to balanced weekly grader hours | `gov-edu-ta-grader-hour-balance` |
| Semester start/end, holiday list & MWF/TR pattern to exact class-meeting .ics | `gov-edu-term-pattern-session-ics` |
| Thesis/dissertation section drafts + target outline limits to word-budget audit | `gov-edu-thesis-word-budget-qa` |
| Unofficial college transcript text to term/cumulative GPA & repeat-exclusion tie | `gov-edu-transcript-repeat-gpa-tie` |
| External college courses CSV + articulation matrix to equivalent degree credits | `gov-edu-transfer-articulation-map` |
| Incoming class tuition, merit grants & waivers CSV to discount rate & net rev | `gov-edu-tuition-discount-cohort` |
| Peer-tutor availability + student help requests to subject-matched session .ics | `gov-edu-tutor-center-slot-match` |
| Target-language corpus text + known-lemma list to i+1 unknown vocabulary batch | `gov-edu-vocab-iplus1-study-batch` |
| Exam date + topic list + daily hours to spaced-repetition schedule | `study-plan-spaced-rep` |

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
