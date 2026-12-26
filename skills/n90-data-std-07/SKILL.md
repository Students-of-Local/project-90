---
name: n90-data-std-07
description: Route identifier-validation and SQL-pattern memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# Data Standards 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Airport/airline 3-letter IATA <-> 4-letter ICAO code & region map | `std-icao-iata-airport-airline` |
| EU + GB/CH VAT number syntax & country-specific checksum validator | `std-eu-vat-syntax-checksum` |
| FDA 10-char UNII SRS & RxNorm CUI ingredient list normalizer | `std-rxnorm-unii-fda-check` |
| SNOMED CT Identifier (SCTID) partition & Verhoeff check validator | `std-snomed-ct-verhoeff-check` |
| SAM.gov 12-char UEI (Crockford Base32), D-U-N-S & CAGE validator | `std-sam-uei-duns-cage-parse` |
| SEPA Creditor Identifier (CCzzBBB...) Mod-97-10 & structure check | `std-sepa-creditor-id-check` |
| Clickstream timestamp table to 30-min inactivity session SQL query | `std-sql-sessionization-timeout` |
| Dimension delta feed to SCD Type 2 effective-date SQL MERGE query | `std-sql-scd-type2-merge` |
| Unordered account ledger to tie-broken running balance & overdraft SQL | `std-sql-running-balance-ledger` |
| Signup & activity event tables to cohort-month retention SQL query | `std-sql-cohort-retention-matrix` |
| Sparse daily metrics to gap-safe RANGE BETWEEN 6 DAYS rolling SQL | `std-sql-rolling-7d-range-frame` |
| Partitioned ranking SQL comparing ROW_NUMBER, RANK & DENSE_RANK ties | `std-sql-top-n-per-group-ties` |
| Wide multi-quarter table to normalized tall rows via VALUES/UNION SQL | `std-sql-unpivot-cross-join` |
| Numeric groups to exact SQL PERCENTILE_CONT median & p95 query | `std-sql-median-percentile-cont` |
| User event log to timestamp-ordered conversion funnel SQL query | `std-sql-funnel-ordered-steps` |
| Sales fact table to ROLLUP / GROUPING SETS hierarchical summary SQL | `std-sql-grouping-sets-rollup` |
| Two source snapshots to FULL OUTER JOIN reconciliation diff SQL | `std-sql-full-outer-reconcile` |
| Nested JSON array column to normalized child rows via json_each/UNNEST | `std-sql-json-extract-unnest` |
| Delimited tag column to trimmed lowercased distinct bridge-table SQL | `std-sql-regex-split-normalize` |
| Purchase receipts & sales to FIFO inventory layer-valuation SQL | `std-sql-fifo-inventory-layers` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
