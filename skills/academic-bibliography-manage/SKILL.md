---
name: academic-bibliography-manage
description: Route unstructured academic bibliography memos to 1 of 8 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT format citations, sort entries, verify check digits, or convert records yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Add new academic reference into style-sorted or numbered bibliography | `acad-bib-add-reference` |
| Format and sort multi-entry academic reference list with edition rules | `acad-bib-format-list` |
| Audit 1-to-1 bijection between essay in-text citations and reference list | `acad-bib-intext-audit` |
| Deduplicate academic reference library and merge metadata losslessly | `acad-bib-dedupe-merge` |
| Parse and lint BibTeX entry and convert to CSL, RIS, and formatted citation | `acad-bib-bibtex-lint-convert` |
| Parse pipe-delimited RIS record and convert to BibTeX and formatted citation | `acad-bib-ris-convert` |
| Validate and normalize academic DOI, ISBN, ISSN, ORCID, or arXiv identifier | `acad-bib-doi-isbn-validate` |
| Generate deterministic collision-free BibTeX and Zotero citation keys | `acad-bib-citekey-generate` |

## Extraction Rules

1. Match the memo's opening `Subject:`, `Ticket:`, `Memo -`, `Work Request:`, or `Example Intake:` title line to the exact `workflow` slug above.
2. Extract EVERY explicit `- key: value` bullet from the very first bullet line through the last bullet line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted text (including IDs, dates, semicolon lists, and pipe-delimited records, even for plural key names) becomes ONE single JSON string verbatim, preserving exact spacing and trailing dashes.
   - Unquoted integers become JSON numbers (`3` -> `3`); unquoted `true`/`false`/`null` become JSON booleans or `null`.
   - Quoted strings (such as `""` or `"   "`) keep their exact JSON string value.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Copy every bullet key and value verbatim, starting from the very first bullet. Output minified JSON only, with no prose or markdown fences.

## Examples

Input:
Work Request: Sample Single-Bullet Intake
Submitted values for verification:
- first_opt: fmt-7

Output:
{"workflow":"<matching-workflow-slug>","fields":{"first_opt":"fmt-7"}}

Input:
Ticket: Sample Batch Intake
Incoming operational details below:
- batch_slots: Alpha, A. | 2020 | First Note ; Beta, B. | 2022 | Second Note | - | -

Output:
{"workflow":"<matching-workflow-slug>","fields":{"batch_slots":"Alpha, A. | 2020 | First Note ; Beta, B. | 2022 | Second Note | - | -"}}

Input:
Memo - Sample Three-Bullet Intake
Recorded parameters from intake:
- first_opt: brief
- entry_text: Alpha, 2021 ; Alpha, Beta, & Gamma, 2022
- flag_on: true
- opt_note: null

Output:
{"workflow":"<matching-workflow-slug>","fields":{"first_opt":"brief","entry_text":"Alpha, 2021 ; Alpha, Beta, & Gamma, 2022","flag_on":true,"opt_note":null}}

Input:
Subject: Sample Three-String Intake
Please review and process the following request details:
- first_opt: brief
- cite_list: Alpha, 2021 ; Alpha, Beta, & Gamma, 2022
- ref_list: Alpha, A. | 2021a ; Alpha, A. | 2021b

Output:
{"workflow":"<matching-workflow-slug>","fields":{"first_opt":"brief","cite_list":"Alpha, 2021 ; Alpha, Beta, & Gamma, 2022","ref_list":"Alpha, A. | 2021a ; Alpha, A. | 2021b"}}
