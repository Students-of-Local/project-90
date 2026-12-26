---
name: n94-data-std-02
description: Route patent, payroll, PDF TOC, PubMed, podcast RSS, 13F, XBRL, STEP/IFC, STL/OBJ, journald, table, METAR, schema, EXIF, history, OPF, cron, shard, Croissant, and Docker layer memos to 1 of 20 workflows.
---

# N94 Data Std 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| USPTO / EPO patent text/XML to CPC classes, dates & claim tree JSON | `std-patent-biblio-claims-extract` |
| Payroll register report text to balanced gross-to-net employee CSV | `std-payroll-register-gross-net` |
| PDF outline / page-label text dump to monotonic TOC tree JSON | `std-pdf-bookmark-outline-extract` |
| MEDLINE/PubMed .nbib tagged text (PMID/TI/AU/MH) to citation JSON | `std-pubmed-medline-nbib-extract` |
| Podcast RSS XML (itunes:/podcast:) to episode duration & MP3 JSON | `std-rss-podcast-itunes-extract` |
| SEC EDGAR Form 13F informationTable XML to CUSIP-checked holdings CSV | `std-sec-13f-holdings-xml-extract` |
| 10-K/10-Q balance sheet & cash flow text to balanced JSON | `std-sec-edgar-xbrl-table-extract` |
| STEP ISO-10303-21 / IFC BIM header & entity dump to unit & count JSON | `std-step-ifc-entity-count-extract` |
| ASCII/binary STL & OBJ 3D mesh dump to triangle count, bbox & edge check | `std-stl-obj-mesh-header-extract` |
| systemd Journal Export Format stream to typed structured JSONL | `std-systemd-journal-export-parse` |
| Unstructured text to Markdown/CSV/JSON table | `table-convert` |
| Raw METAR/sensor log text to SI-unit weather CSV | `weather-station-csv` |
| Messy CSV/JSONL folder to unified typed schema map | `dataset-schema-audit` |
| Photo EXIF metadata dump to chronological event-album plan | `exif-album-cluster` |
| Browser history JSONL rolled up by eTLD+1 domain & canonical URL | `std-browser-history-domain-rollup` |
| Ebook metadata.opf XML dump audited for ISBN-13, author_sort & series | `std-calibre-metadata-opf-lint` |
| Multi-host crontab & systemd timer inventory checked for herd overlap | `std-cron-crontab-inventory-audit` |
| Large CSV/JSONL dataset split spec into balanced hash/range shards | `std-csv-shard-split-recombine` |
| MLCommons Croissant croissant.json dataset metadata validator | `std-dataset-card-croissant-lint` |
| Container image layer file lists audited for .wh.* shadows & dupes | `std-docker-layer-tar-bloat-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
