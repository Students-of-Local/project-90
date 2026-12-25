---
name: std-excel-serial-date-convert
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Excel 1900 (Lotus 1900-02-29 bug) & 1904 serial numbers to ISO dates | `std-excel-serial-date-convert` |
| Multi-currency FX quotes to exact cross rates & triangular arb check | `std-fx-triangulation-cross-rate` |
| Value distribution vector to Lorenz curve, Gini & P90/P10 ratio | `std-gini-lorenz-inequality-calc` |
| Column profile stats & rules to Great Expectations suite JSON | `std-great-expectations-suite` |
| S3/GCS Hive partition paths audited for key consistency, skew & gaps | `std-hive-partition-path-parse` |
| Event table DDL + filter patterns to Apache Iceberg partition spec | `std-iceberg-partition-spec-gen` |
| JSON Schema Draft 2020-12 objects compiled to typed SQL DDL | `std-jsonschema-to-sql-ddl` |
| Source event JSON + transform rules to Kafka Connect SMT config JSON | `std-kafka-connect-smt-config` |
| Time-to-event + censor data to Kaplan-Meier S(t) & median survival | `std-kaplan-meier-survival-table` |
| IFRS 16 / ASC 842 lease liability & ROU asset PV schedule to cents | `std-lease-ifrs16-asc842-schedule` |
| General ledger journal entries to balanced trial-balance & A=L+E proof | `std-ledger-trial-balance-check` |
| Dirty free-text category strings mapped to canonical enum vocabulary | `std-lookup-fuzzy-canon-map` |
| Two numeric samples to tie-corrected Mann-Whitney U, z & effect size | `std-mann-whitney-u-rank-test` |
| Basket transactions to exact pair support, confidence & lift metrics | `std-market-basket-apriori-lift` |
| Ranked search hits + relevance judgments to MRR, MAP@K & NDCG@K | `std-ndcg-mrr-ranking-eval` |
| Open Data Contract Standard (ODCS) YAML validator for SLA & quality | `std-odcs-data-contract-validate` |
| (x, y) observations to OLS slope, intercept, R^2, SE & t-stats | `std-ols-linear-regression-stats` |
| European option inputs (S, K, T, r, q, sigma) to BSM price & Greeks | `std-options-black-scholes-greeks` |
| Directed graph edges to stationary PageRank vector (L1 < 1e-10) | `std-pagerank-power-iter-check` |
| Column cardinality & dtype profile to Parquet encoding & codec plan | `std-parquet-compression-bench` |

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
