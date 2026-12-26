---
name: n94-data-std-04
description: N94 Data Std 04
---

# N94 Data Std 04

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject + Keys to `workflow` Mapping

| Memo Subject / Request Title | Bullet Keys | `workflow` |
| --- | --- | --- |
| Small Parquet object inventory grouped into 128-256MB compaction plan | `sizes_mb` | `std-parquet-file-compaction-plan` |
| Redacted otpauth://totp metadata audited for issuer, alg & digits | `alg, digits, has_issuer` | `std-password-vault-totp-uri-lint` |
| Ungeotagged photo UTC times + GPX tracklog interpolated to EXIF GPS | `photo_ts, gpx_start, gpx_end` | `std-photo-burst-gps-geotag-join` |
| Podcast RSS episodes vs local MP3 tree to missing-download manifest | `rss_eps, local_eps` | `std-podcast-feed-archive-plan` |
| Workspace file tree compared against canonical template manifest JSON | `actual, template` | `std-project-scaffold-manifest-diff` |
| Receipt metadata + messy PDFs mapped to collision-free rename plan | `date, vendor, amount_c` | `std-receipt-pdf-folder-renamer` |
| Research Object Crate ro-crate-metadata.json JSON-LD validator | `has_ctx, has_root, parts_n` | `std-ro-crate-metadata-validate` |
| File SHA-1/CRC32 hash list matched against Logiqx No-Intro XML DAT | `file_crc, dat_crcs` | `std-rom-no-intro-dat-audit` |
| rsync --itemize-changes output summarized into add/update/delete plan | `flags` | `std-rsync-dryrun-delta-summarize` |
| S3 object inventory CSV to lifecycle tiering & exact GB-month savings | `gb, age_days` | `std-s3-lifecycle-storage-tier` |
| Kafka topic inventory + Schema Registry subjects audited for parity | `topics, subjects` | `std-schema-registry-topic-map` |
| Spreadsheet formula & sheet metadata dump audited for #REF!/cycles | `refs, has_cycle` | `std-spreadsheet-workbook-audit` |
| Timestamped backup filenames to GFS daily/weekly/monthly prune plan | `backups, keep_n` | `std-sqlite-backup-retention-plan` |
| POSIX symlink tree dump audited for dangling targets & cycles | `links` | `std-symlink-dangling-cycle-audit` |
| Code enum definitions vs data-dictionary Markdown table sync audit | `enums, dict_rows` | `std-tabular-dictionary-code-sync` |
| POSIX ustar/PAX tar member dump audited for links, modes & byte sums | `sizes, mode` | `std-tar-ustar-pax-header-audit` |
| Personal/business tax PDF metadata sorted into IRS form-year tree | `form, year` | `std-tax-year-document-index` |
| terraform.tfstate resources vs cloud inventory to drift & orphan plan | `state_ids, cloud_ids` | `std-terraform-state-orphan-audit` |
| Flat transaction CSV + pivot spec to verified crosstab table | `rows` | `csv-pivot-crosstab` |
| Sensitive CSV to format-preserving anonymized CSV | `vals` | `csv-synthetic-mask` |

## Extraction Rules

1. Match BOTH the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` AND its bullet keys to one exact row above, then copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"` or `"abc-xyz"`) -> plain JSON string with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
