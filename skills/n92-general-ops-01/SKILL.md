---
name: n92-general-ops-01
description: Route archival EAD3/EAC-CPF, IIIF, ISMN/ISTC/ISRC, ISO language/script, MeSH, WARC/Memento & CFP memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 General Ops 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| EAD 2002 / EAD3 archival finding aid XML date & unitid validator | `std-ead3-finding-aid-lint` |
| EAC-CPF archival authority XML validator (entityType & existDates) | `std-eac-cpf-authority-lint` |
| IIIF Presentation API 3.0 Manifest JSON-LD canvas & anno validator | `std-iiif-presentation-v3-lint` |
| Universal Decimal Classification (UDC) faceted notation parser | `std-udc-universal-decimal-parse` |
| Publishing BISAC subject codes mapped to EDItEUR Thema taxonomy | `std-bisac-thema-subject-map` |
| NISO RP-9 KBART Phase II e-resource holdings TSV validator | `std-kbart-serial-holdings-lint` |
| ISO 10957 ISMN sheet-music ID (979-0-...) EAN-13 Mod-10 check | `std-ismn-13-music-check-digit` |
| ISO 21047 ISTC textual work identifier Mod-16-3 check validator | `std-istc-textual-work-check` |
| DDEX ERN XML release notification audited for ISRC, UPC & territory | `std-isrc-ddex-ern-xml-audit` |
| ISO 639-1, ISO 639-2/B, ISO 639-2/T & ISO 639-3 language crosswalk | `std-iso639-1-2-3-lang-crosswalk` |
| ISO 15924 4-letter & numeric writing-script codes mapper (Latn/Hans) | `std-iso15924-script-code-map` |
| Serial journal titles abbreviated per ISO 4 & ISSN LTWA rules | `std-iso4-journal-abbrev-gen` |
| Manuscript box/folder CSV audited for contiguous numbering & feet | `std-archival-box-folder-inventory` |
| US GPO SuDoc classification numbers parsed & sorted in shelf order | `std-sudoc-govdoc-callnum-sort` |
| NLM MeSH descriptor IDs & tree codes (C19.246) rolled up to roots | `std-mesh-tree-hierarchy-rollup` |
| ISO 28500 WARC headers & CDX web-archive index audited for fixity | `std-archive-warc-cdx-index-audit` |
| RFC 7089 Memento HTTP headers & TimeMap link-relation parser | `std-memento-rfc7089-link-parse` |
| TEI XML <app>/<rdg> critical apparatus to per-witness variant matrix | `std-tei-critical-apparatus-diff` |
| Web-citation snapshot tree audited for missing assets & Memento date | `std-zotero-snapshot-html-prune` |
| Academic CFP deadline JSON (AoE/UTC) to TZ-resolved .ics calendar pack | `ops-web-conference-deadline-ics` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
