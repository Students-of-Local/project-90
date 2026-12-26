---
name: n94-data-std-05
description: Route DuckDB ETL, JSON flatten, outlier z-score, Parquet evolution, SQL diff/CTE/DDL/dialect/EXPLAIN, USPS Pub 28, Airflow DAG, Arrow Flight/IPC, Avro-to-Parquet, boolean norm, LTV payback, Benford, entropy, and CSV profile memos to 1 of 20 deterministic workflows.
---

# N94 Data Std 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CSV/JSONL transform spec to verified read-only DuckDB SQL | `duckdb-etl-script` |
| Nested JSONL records to deterministic flat CSV mapping spec | `json-flatten-csv-map` |
| Numeric dataset CSV to IQR/z-score anomaly flag report | `outlier-zscore-flag` |
| v1 vs v2 Parquet/Avro schema JSON to backward/forward compatibility check | `parquet-schema-evolution` |
| Old vs new SQL DDL to safe additive-vs-breaking diff report | `schema-diff-migration` |
| Plain-English column rule to verified Excel/Sheets formula | `spreadsheet-formula-gen` |
| Complex multi-CTE SQL query to Mermaid DAG & unused-CTE audit | `sql-cte-dependency-graph` |
| SQL CREATE TABLE DDL to structured data dictionary Markdown/JSON | `sql-ddl-data-dict` |
| SQL query dialect translation (Postgres/SQLite/DuckDB/MySQL) | `sql-dialect-translate` |
| EXPLAIN ANALYZE plan to index & scan-bottleneck JSON | `sql-explain-bottleneck` |
| US street addresses normalized to USPS Publication 28 standard form | `std-address-usps-pub28-norm` |
| Airflow DAG task graph & config audited for cycles & idempotency | `std-airflow-cron-sla-dag-lint` |
| Two Apache Arrow schema JSON specs audited for type/null/tz drift | `std-arrow-flight-schema-diff` |
| Arrow IPC record-batch layout metadata 64-byte alignment & offset audit | `std-arrow-ipc-buffer-align` |
| Avro logical types mapped to Parquet physical & logical annotations | `std-avro-to-parquet-type-map` |
| Dirty boolean CSV columns (Y/N/1/0/t/f/Yes) to strict true/false/null | `std-boolean-enum-standardize` |
| Cohort retention, ARPU, margin & CAC CSV to exact LTV & payback month | `std-cohort-ltv-payback-calc` |
| Transaction amount CSV audited against Benford's Law 1st-digit math | `std-csv-benford-first-digit` |
| Categorical CSV columns to Shannon entropy, Gini & top-K share JSON | `std-csv-cardinality-entropy-calc` |
| CSV profiler computing nulls, distincts, min/max, p50/p95 & types | `std-csv-column-profile-stats` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
