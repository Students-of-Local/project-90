---
name: n93-data-std-07
description: Route GS1 EAN/SSCC barcodes and SQLite/DuckDB/MySQL/Postgres/BigQuery/Snowflake SQL rewrite, lineage, FTS5, and pragma audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N93 Data Std 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| GS1 EAN-8 & EAN-13 barcode Mod-10 check & GS1 prefix country map | `std-ean8-ean13-check-digit` |
| GS1 18-digit SSCC-18 pallet/carton ID parser & Mod-10 validator | `std-sscc18-gs1-check-digit` |
| Monthly user activity to new/retained/churned/resurrected state SQL | `std-sql-churn-reactivation-state` |
| Monthly revenue series to calendar-safe MoM & YoY delta SQL query | `std-sql-yoy-mom-growth-cte` |
| SQL aggregate metrics with NULLIF zero-div & decimal-cast safety | `std-sql-weighted-avg-zero-div-safe` |
| Idempotent INSERT ON CONFLICT DO UPDATE updating changed rows only | `std-sql-upsert-conflict-preserve` |
| Spatial lat/lon bounding-box & Haversine top-K nearest-store SQL | `std-sql-lat-lon-bounding-filter` |
| Deterministic ordered STRING_AGG / GROUP_CONCAT SQL query | `std-sql-string-agg-ordered` |
| SQLite queries (strftime/iif/json_extract) ported to DuckDB SQL | `std-sql-sqlite-to-duckdb-port` |
| MySQL queries (backticks/IFNULL/DATE_FORMAT) ported to PostgreSQL | `std-sql-mysql-to-postgres-port` |
| BigQuery SQL (SAFE_DIVIDE/STRUCT/TIMESTAMP_TRUNC) to DuckDB SQL | `std-sql-bigquery-to-duckdb-port` |
| Snowflake SQL (IFF/NVL/QUALIFY/DATEADD) ported to PostgreSQL CTEs | `std-sql-snowflake-to-postgres-port` |
| Correlated scalar subquery rewritten as single-pass GROUP BY JOIN | `std-sql-correlate-to-join-rewrite` |
| Non-sargable WHERE YEAR(dt)/SUBSTR() predicates to range bounds | `std-sql-sargable-predicate-fix` |
| SQLite FTS5 virtual table, sync triggers & BM25 ranked search SQL | `std-sql-sqlite-fts5-query-build` |
| DuckDB native PIVOT/UNPIVOT & COLUMNS(*) SQL query synthesis | `std-sql-duckdb-pivot-unpivot-sql` |
| Multi-CTE / INSERT SELECT SQL parsed to column-level lineage DAG | `std-sql-column-lineage-extract` |
| String-concatenated SQL templates converted to bound $1/? parameters | `std-sql-injection-param-rewrite` |
| Costly SQL VIEW converted to Postgres MATERIALIZED VIEW + UNIQUE INDEX | `std-sql-view-to-matview-refresh` |
| SQLite PRAGMA & sqlite_master dump audited for WAL, FK & dup indexes | `std-sqlite-pragma-integrity-audit` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
