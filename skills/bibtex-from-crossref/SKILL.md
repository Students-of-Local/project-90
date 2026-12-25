---
name: bibtex-from-crossref
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Crossref Works JSON API payload to clean LaTeX-escaped BibTeX | `bibtex-from-crossref` |
| ISO 2709 MARC21 binary/MRK leader, directory & subfield validator | `marc21-bib-record` |
| Compile and maintain records relating to circulation, materials, and equipment | `onet-1702-compile-maintain-records-relating-circulation` |
| Verify bibliographical data for materials, including author, title, publisher, publication date, and edition | `onet-1705-verify-bibliographical-data-author-title` |
| Send out notices about lost or overdue books | `onet-1707-send-out-notices-about-lost` |
| Design posters and special displays to promote use of library facilities or specific reading programs at libraries | `onet-1717-design-posters-special-displays-promote` |
| Compile bibliographies and prepare abstracts on subjects of interest to particular organizations or groups | `onet-1718-compile-bibliographies-prepare-abstracts-subjects` |
| Compile data and create statistical reports on library usage | `onet-18518-compile-data-create-statistical-reports` |
| Review and evaluate materials | `onet-22409-review-evaluate-book-reviews-catalogs` |
| Develop, maintain, and troubleshoot information access aids | `onet-22425-develop-maintain-troubleshoot-access-aids` |
| CSL-JSON bibliography formatted cleanly to APA 7, MLA 9 or Chicago | `std-apa7-mla9-chicago-norm` |
| codemeta.json v3.0 software citation JSON-LD validator & CFF sync | `std-codemeta-jsonld-sync` |
| Embedded HTML COinS (<span class='Z3988'>) metadata to CSL-JSON | `std-coins-html-span-extract` |
| COUNTER Release 5 (TR_J1/TR_B1) usage reports reconciled to totals | `std-counter-r5-usage-rollup` |
| Citation Style Language (CSL 1.0.2) .csl XML schema & term audit | `std-csl-style-xml-validate` |
| Author filing strings converted to LC Cutter & Cutter-Sanborn codes | `std-cutter-sanborn-table-calc` |
| DataCite Metadata Schema 4.5 XML validator (DOI, ORCID & ROR) | `std-datacite-schema45-xml-lint` |
| Dewey Decimal (DDC) call numbers parsed & sorted in shelf order | `std-dewey-ddc-callnumber-sort` |
| Digitized newspaper reel catalog audited for issue date gaps & paths | `std-digital-microfilm-reel-index` |
| OASIS DITA .ditamap topicref & conref link-integrity XML validator | `std-dita-ditamap-ref-audit` |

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
