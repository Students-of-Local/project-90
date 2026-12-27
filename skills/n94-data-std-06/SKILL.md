---
name: n94-data-std-06
description: Route CSV sniffing, FD, sequence, ragged-row, FK, Parquet typing, DMY/MDY, dbt, CDC, Delta Lake, ratio, name, k-anonymity, PII, RFM, scientific, and SI unit memos to 1 of 20 workflows.
---

# N94 Data Std 06

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Bullet Keys |
| --- | --- | --- |
| Unknown delimited text table sniffer (delimiter, quote, header, BOM) | `std-csv-encoding-delimiter-sniff` | delim, has_bom, has_header |
| Tabular CSV audited for candidate X -> Y functional dependencies | `std-csv-functional-dependency` | pairs |
| Invoice/event ID sequence CSV audited for gaps, duplicates & resets | `std-csv-monotonic-sequence-audit` | ids |
| Ragged CSV with mismatched column counts repaired with row audit log | `std-csv-ragged-row-repair` | expected_cols, row_counts |
| Multi-table CSV bundle audited for dangling foreign keys & orphans | `std-csv-referential-integrity` | parent_ids, child_fks |
| Raw CSV sample & null tokens to typed Parquet write spec JSON | `std-csv-to-typed-parquet-plan` | col_name, sample, has_lead_zero |
| Mixed slash/dot date columns disambiguated as column-wide MDY vs DMY | `std-date-ambiguous-dmy-mdy-detect` | parts_a, parts_b |
| Source inventory & SLA thresholds to dbt sources.yml freshness config | `std-dbt-source-freshness-yaml` | source_name, warn_hr, err_hr |
| Messy SQL model formatted to strict SQLFluff dialect rules | `std-dbt-sqlfluff-style-fix` | has_select, kw_upper |
| dbt 1.8 SQL model + boundary specs to valid dbt unit_tests YAML | `std-dbt-unit-test-yaml-gen` | model, input_rows, expect_rows |
| Debezium CDC envelope stream (op c/u/d/r) replayed to table state | `std-debezium-cdc-event-apply` | ops |
| Delta Lake _delta_log JSON commit actions replayed to active file state | `std-delta-log-checkpoint-audit` | added, removed |
| Row width, compression & target MB to Parquet row-group config math | `std-parquet-rowgroup-sizing` | row_bytes, target_mb |
| Mixed % / decimal / basis-points (bps) columns to uniform ratio scale | `std-percentage-ratio-normalize` | raw_val, unit |
| Freeform person names split into prefix, given, middle, surname & suffix | `std-person-name-parse-split` | full_name |
| Quasi-identifier CSV audited for exact k-anonymity equivalence classes | `std-pii-k-anonymity-check` | group_sizes, k_min |
| Text/CSV PII & secret scanner (email, phone, Luhn PAN, IBAN, AWS key) | `std-pii-regex-luhn-scanner` | text_tag, has_email, has_key |
| Order history CSV + snapshot date to quintile RFM scores & segments | `std-rfm-customer-segmentation` | rec_days, freq, mon_cents |
| Mixed scientific (1.23e-4), engineering & locale numbers to Decimal | `std-scientific-eng-num-normalize` | mantissa, exp |
| Mixed metric/IEC string quantities (1500ms/512MiB/3.2kg) to base units | `std-si-prefix-unit-parse` | val, prefix |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug (read to the final words of the title).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`, never add `\"` quotes, never drop duplicates, and never change letter case). Example: `- tags: "x|y|y"` -> `{"tags":"x|y|y"}`, `- p: "a/b"` -> `{"p":"a/b"}`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
