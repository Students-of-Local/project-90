---
name: n94-data-std-01
description: Route bank statements, CSV cleanup, dedupe, event badges, BAI2, BOM, CVE, EXIF, ffprobe, git numstat, iCal, ID3/Vorbis, JATS XML, k8s audit, KiCad BOM/CPL, Markdown frontmatter, parcel deeds, nginx, NMEA-0183, and lockfile PURL memos to 1 of 20 deterministic workflows.
---

# N94 Data Std 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Plain-text bank statement to balance-reconciled CSV | `bank-statement-csv` |
| Dirty CSV cleanup & schema normalization | `csv-normalize` |
| Duplicate row cluster plan from JSON/CSV | `dedupe-records` |
| Conference/attendee email text to badge & dietary CSV | `event-badge-extract` |
| BAI2 bank cash-management statement (01/02/03/16/49/98/99) to CSV | `std-bai2-bank-cash-extract` |
| Engineering BOM text dump to hierarchical ref-des-verified BOM JSON | `std-bill-of-materials-csv-extract` |
| CVE 5.0 / OSV / GHSA JSON advisories to normalized vulnerability CSV | `std-cve-nvd-advisory-extract` |
| ExifTool metadata dump to ISO UTC, decimal GPS & IPTC rights JSON | `std-exif-xmp-iptc-photo-extract` |
| ffprobe JSON dump to codec, rational FPS, DAR/SAR & bitrate summary | `std-ffprobe-media-stream-extract` |
| git log --numstat output to per-author & directory churn summary JSON | `std-git-blame-commit-stats-extract` |
| .ics VEVENT export to attendee PARTSTAT RSVP & organizer JSON | `std-ical-ics-attendee-rsvp-extract` |
| ID3v2 / VorbisComment / MP4 audio tag dumps to ISRC discography JSON | `std-id3v2-flac-vorbis-tag-extract` |
| PubMed Central JATS XML article to ORCID, affiliation & ref JSON | `std-jats-xml-article-extract` |
| Kubernetes API audit JSONL to verb, user, RBAC & 4xx/5xx summary | `std-k8s-audit-event-extract` |
| KiCad schematic netlist & pos file to grouped BOM + CPL centroid CSV | `std-kicad-bom-cpl-extract` |
| Markdown docs with YAML/TOML frontmatter & pipe tables to JSON | `std-markdown-frontmatter-table-extract` |
| Recorded property deed & assessor text to APN, legal & price JSON | `std-municipal-parcel-deed-extract` |
| Nginx nginx.conf server & location blocks to structured routing JSON | `std-nginx-server-block-extract` |
| NMEA-0183 GPS sentences ($GPGGA/$GPRMC) to XOR-checked WGS84 JSONL | `std-nmea0183-ais-sentence-extract` |
| package-lock.json / Cargo.lock / poetry.lock to PURL & hash inventory | `std-package-lock-purl-extract` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
