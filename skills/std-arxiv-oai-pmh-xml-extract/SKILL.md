---
name: std-arxiv-oai-pmh-xml-extract
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| arXiv Atom / OAI-PMH XML to canonical YYMM.NNNNN ID & category JSON | `std-arxiv-oai-pmh-xml-extract` |
| AWS IAM policy JSON to Statement actions, ARNs & privilege-risk audit | `std-aws-iam-policy-action-extract` |
| Municipal building permit text to occupancy, valuation & fee JSON | `std-building-permit-code-extract` |
| HL7 C-CDA Continuity of Care XML to RxNorm meds & allergies JSON | `std-cda-ccda-xml-meds-extract` |
| Real estate ALTA / Closing Disclosure text to balanced cash-to-close | `std-closing-disclosure-alta-extract` |
| Certificate of Analysis (CoA) text to numeric spec vs pass/fail JSON | `std-coa-lab-certificate-extract` |
| Export commercial invoice & packing list to HS/weight-summed JSON | `std-commercial-invoice-pack-extract` |
| Court caption & docket text to case number, parties & filing JSON | `std-court-caption-docket-extract` |
| AMA CPT & CMS HCPCS Level II billing code & 2-char modifier audit | `std-cpt-hcpcs-syntax-lint` |
| Credit card statement text to balanced APR, fee & roll-forward JSON | `std-credit-card-stmt-apr-extract` |
| Grant & funder acknowledgment prose to Funder DOI & award ID JSON | `std-crossref-orcid-grant-extract` |
| US CBP Form 7501 Entry Summary text to HTS-10 & duty-reconciled JSON | `std-customs-entry-7501-extract` |
| CVSS v3.1 vector string parser & exact Base/Temporal score calc | `std-cvss-v31-vector-score-calc` |
| DICOM tag dump (0010,0010..0028,0010) to study/series/geometry JSON | `std-dicom-tag-header-extract` |
| Docker Compose YAML to port map, volumes, networks & secret audit | `std-docker-compose-port-vol-extract` |
| UN/EDIFACT ORDERS/INVOIC segments (UNH/LIN/MOA/UNT) to balanced JSON | `std-edifact-orders-invoic-extract` |
| EPUB 2/3 content.opf & nav.xhtml XML to ISBN, spine & TOC map JSON | `std-epub-opf-ncx-toc-extract` |
| Commercial electric/gas/water utility invoice to meter & kWh JSON | `std-esg-utility-meter-bill-extract` |
| FASTA / FASTQ sequencing header & quality text to N50, GC% & Q30 | `std-fasta-fastq-stats-extract` |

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
