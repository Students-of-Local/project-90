---
name: academic-citation-format
description: Route unstructured academic citation memos to 1 of 10 edition-pinned workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT format the citation yourself. An audited deterministic script computes and verifies the final citation from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Journal article metadata to edition-pinned citation & note formats | `acad-cite-journal` |
| Authored book details to edition-pinned citation with publisher-city rule | `acad-cite-book` |
| Edited book chapter metadata to edition-pinned academic reference | `acad-cite-chapter` |
| Conference proceedings paper details to edition-pinned academic reference | `acad-cite-conference` |
| Website, report, or preprint details to edition-pinned academic reference | `acad-cite-web-preprint` |
| In-text citation batch to edition-pinned parenthetical & compressed ranges | `acad-cite-intext` |
| Citation metadata migration across academic style manuals and editions | `acad-cite-edition-migrate` |
| Academic style query to canonical pinned edition metadata and rules | `acad-cite-edition-resolve` |
| Dissertation or thesis record to edition-pinned academic reference | `acad-cite-thesis` |
| Research dataset or software package details to edition-pinned reference | `acad-cite-dataset-software` |

## Extraction Rules

1. Match the memo's opening `Subject:`, `Ticket:`, `Memo -`, `Work Request:`, or `Example Intake:` title line to the exact `workflow` slug above.
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted text (including names with `,` or `;`, malformed values like `, MissingPart`, URLs with `:`, ordinals like `2nd`, dates like `2024-08-15`, unknown codes like `custom-99`, and pipe-delimited batches) becomes ONE single JSON string verbatim.
   - Unquoted integers (`2024`, `4`) and single-dot decimals (`2.1`) MUST be bare JSON numbers (NEVER quoted strings like `"2024"`); multi-dot version strings (`1.4.0`) MUST be JSON strings verbatim (do NOT drop trailing `.0`). Unquoted `true`/`false`/`null` MUST be bare JSON booleans or `null`.
   - Unquoted JSON arrays (`[...]`) and objects (`{...}`) become JSON arrays/objects (do NOT wrap them in string quotes).
   - Quoted strings (such as `"yes"`, `"   "`, or `""`) MUST keep their exact JSON string type and value verbatim (do NOT convert `"yes"` to a boolean).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Copy every bullet key and value verbatim without fixing invalid values or altering types. Output minified JSON only, with no prose or markdown fences.

## Examples

Input:
Memo - Sample Single-Bullet Intake
Recorded citation parameters from intake:
- lookup_tag: custom-99

Output:
{"workflow":"<matching-workflow-slug>","fields":{"lookup_tag":"custom-99"}}

Input:
Example Intake: Sample Catalog Intake
Reference parameters:
- mode_tag: brief
- rev_label: 2nd
- item_count: 4
- active_flag: true

Output:
{"workflow":"<matching-workflow-slug>","fields":{"mode_tag":"brief","rev_label":"2nd","item_count":4,"active_flag":true}}

Input:
Work Request: Sample Record Intake
Submitted metadata for verification:
- names_line: Alpha, B.; Beta, C.; Gamma, D.
- rec_year: 2024
- bad_slot: , MissingPart
- link_addr: https://example.org/item
- rec_date: 2024-08-15
- rel_num: 2.1

Output:
{"workflow":"<matching-workflow-slug>","fields":{"names_line":"Alpha, B.; Beta, C.; Gamma, D.","rec_year":2024,"bad_slot":", MissingPart","link_addr":"https://example.org/item","rec_date":"2024-08-15","rel_num":2.1}}

Input:
Example Intake: Sample Batch Intake
Reference parameters:
- batch_line: A, X~2020~5~first~1|B, Y~2022~-~subsequent~2
- flag_opt: false

Output:
{"workflow":"<matching-workflow-slug>","fields":{"batch_line":"A, X~2020~5~first~1|B, Y~2022~-~subsequent~2","flag_opt":false}}

Input:
Subject: Sample Missing Details Intake
Please review and process the following request details:
(no details provided)

Output:
{"workflow":"<matching-workflow-slug>","fields":null}
