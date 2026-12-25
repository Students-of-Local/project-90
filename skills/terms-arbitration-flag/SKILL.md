---
name: terms-arbitration-flag
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Output ONLY one compact JSON object with keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve anything. A deterministic script computes the answer from your JSON.

## Subject to `workflow` Mapping

| Exact Memo Title | `workflow` |
| --- | --- |
| Maker parts list to cent-verified BOM JSON | `bom-cost-rollup` |
| Brand hex colors to full foreground/background WCAG contrast matrix | `color-palette-wcag-json` |
| Media transform spec to safe verified ffmpeg args | `ffmpeg-cmd-builder` |
| METS 1.12 preservation XML audited for fileSec IDREFs & structMap | `std-mets-v112-structmap-audit` |
| MODS 3.8 XML mapped via LoC crosswalk to MARCXML <record> tags | `std-mods-to-marcxml-crosswalk` |
| Library of Congress MODS 3.8 XML bibliographic validator | `std-mods-v38-xml-validate` |
| MARC21 852/853/863 & ANSI Z39.71 serial holdings gap & range parser | `std-niso-ansi-z39-71-holdings` |
| Scholarly repository items audited for CC license URI & embargo end | `std-oa-license-sherpa-audit` |
| OAI-PMH ListRecords XML batch parsed with resumptionToken tracking | `std-oai-pmh-resumption-harvest` |
| Library catalog dump grouped into FRBR work clusters & holdings sum | `std-oclc-owi-work-cluster-dedupe` |
| EDItEUR ONIX for Books 3.0 XML <Product> feed to metadata JSON | `std-onix30-book-product-extract` |
| ANSI/NISO Z39.88 OpenURL Key/Encoded-Value (KEV) link resolver | `std-openurl-kev-ctx-parse` |
| 16-digit ORCID researcher ID normalizer & ISO 7064 Mod 11-2 check | `std-orcid-iso7064-mod11-2` |
| PREMIS 3.0 preservation metadata XML audit (fixity & event links) | `std-premis-v3-preservation-lint` |
| Merged .ris exports deduped by DOI, PMID or (year, author, title) | `std-ris-deduplicate-doi-title` |
| Front-matter & archival Roman numerals (i..mmmcmxcix) <-> integer | `std-roman-numeral-page-parse` |
| Research Organization Registry (ROR) ID Crockford Base32 & Mod-97 | `std-ror-org-id-validate` |
| SRU / Z39.50 Contextual Query Language (CQL) AST parser & linter | `std-sru-cql-search-query-lint` |
| Consumer/SaaS Terms of Service text to clause-presence risk card | `terms-arbitration-flag` |
| USPTO/Nice class watch notices to class-overlap & deadline JSON | `trademark-watch-triage` |

## Rules

1. Match the ENTIRE title line after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to column 1 and copy the exact column 2 slug. Do not pick a row sharing only some words, and never guess or kebab-case.
2. Ignore lead-in lines (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY `- key: value` bullets from the memo into `"fields"`. Never invent keys from the title or split prose inside one bullet.
3. Bullet `- key: "text"` means strip the memo's surrounding double quotes: output `"key":"text"` with ZERO quote characters or backslashes inside the value. NEVER emit `"key":"\"text\""`.
4. Unquoted `8`, `-5`, `true`, `false`, `null` become JSON number/boolean/null with NO quotes. Quoted `"24"` stays the JSON string `"24"` (outer quotes stripped).
5. Copy `[...]` arrays, `{...}` objects, and XML strings character-for-character with exact tags; never add, drop, or reorder characters.
6. Keep every bullet's exact key name; never drop, rename, abbreviate, or merge keys.
7. `(empty submission)` still routes by the exact title and emits `"fields":{}` (never invent keys); `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
8. Emit minified single-line JSON only, no prose or fences.

## Examples (synthetic; never copy these keys into real output)

Input:
Ticket: Sample Text Fields
- note: "i-vi, 1-24"
- code: "24"
- arr: [1,2]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note":"i-vi, 1-24","code":"24","arr":[1,2]}}

Input:
Memo - Sample Empty
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}

Input: Ticket: Sample Palette
- palette: "brand:#335577|surface:#EEEEEE"
- count: 7
Output: {"workflow":"<exact-column-2-slug>","fields":{"palette":"brand:#335577|surface:#EEEEEE","count":7}}

Input: Ticket: Sample XML
- doc_xml: "<root><tag>A</tag></root>"
Output: {"workflow":"<exact-column-2-slug>","fields":{"doc_xml":"<root><tag>A</tag></root>"}}
