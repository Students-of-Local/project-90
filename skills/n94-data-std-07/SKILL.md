---
name: n94-data-std-07
description: N94 Data Std 07
---

# N94 Data Std 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject + Keys to `workflow` Mapping

| Memo Subject / Request Title | Bullet Keys | `workflow` |
| --- | --- | --- |
| Bulk staging CSV table to deduplicated staging-to-target MERGE SQL | `tbl, key_cols` | `std-sql-upsert-staging-pattern` |
| SQLMesh MODEL (...) header & SQL validated for kind, grain & macros | `kind, has_grain` | `std-sqlmesh-model-audit` |
| Substrait JSON relational plan audited for field indices & anchors | `rels, max_idx` | `std-substrait-plan-rel-audit` |
| Synthetic CSV audited against real CSV for moment parity & zero leaks | `drift_pct, exact_dups` | `std-synthetic-tabular-copula-check` |
| Raw survey CSV to normalized numeric codebook & top-box table | `scores, scale_max` | `survey-likert-codebook` |
| Timestamped CSV to missing-interval & duplicate-key report | `steps, expect_cnt` | `timeseries-gap-audit` |
| BCP 47 language tags to canonical IANA RFC 5646 normalized form | `tag, has_region` | `bcp47-tag-canonicalize` |
| Freeform country names & codes to ISO 3166-1 alpha-2, alpha-3 & numeric | `code, upper_ok` | `country-code-normalize` |
| Translate schedules across Unix Cron, AWS EventBridge & systemd OnCalendar | `expr, target` | `cron-eventbridge-conv` |
| POSIX 5-field crontab parser to next-N UTC fire timestamps | `cron_expr, n_fires` | `cron-posix-schedule` |
| CSS Color Level 4 converter across hex, rgb, hsl, hwb & oklch | `hex_col, fmt_out` | `css-color-convert` |
| Malformed/mixed-delimiter/BOM CSV to strict RFC 4180 UTF-8 CSV | `delim, has_bom` | `csv-rfc4180-sanitize` |
| JSON record array to strict RFC 4180 CRLF quoted CSV serializer | `cols, row_cnt` | `csv-rfc4180-serialize` |
| National phone numbers + region hint to ITU-T E.164 format | `digits, cc` | `e164-phone-normalize` |
| Raw RFC 5322 .eml/MBOX archive headers to threaded JSONL metadata index | `headers, has_reply` | `eml-mbox-header-index` |
| Clinical vitals payload to HL7 FHIR R4 Patient & Observation pair | `loinc, val_num` | `fhir-r4-patient-observation` |
| Apache .htaccess RewriteRule/Redirect rules to Nginx or Caddy equivalent | `src_path, target_web` | `htaccess-to-nginx-caddy` |
| RFC 9110 HTTP-date parser to canonical GMT IMF-fixdate string | `tz_name, year` | `http-date-imf-fixdate` |
| ICAO 9303 TD1/TD2/TD3 passport MRZ decoder & 7-3-1 check digits | `doc_type, mrz_len` | `icao9303-mrz-check` |
| RFC 5545 RRULE recurrence expander with EXDATE & RDATE filtering | `freq, count` | `ics-rrule-expand` |

## Extraction Rules

1. Match BOTH the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` AND its bullet keys to one exact row above, then copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"` or `"abc-xyz"`) -> plain JSON string with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
