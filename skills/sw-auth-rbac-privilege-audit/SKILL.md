---
name: sw-auth-rbac-privilege-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| RBAC role-inheritance + resource ACL JSON to escalation & dead-role audit | `sw-auth-rbac-privilege-audit` |
| SCIM 2.0 User/Group JSON + PATCH ops to RFC 7643/7644 schema audit | `sw-auth-scim-patch-schema` |
| Set-Cookie response headers + auth config to cookie hardening audit | `sw-auth-session-cookie-lint` |
| Multi-tenant ORM/SQL queries AST to missing tenant_id predicate scan | `sw-auth-tenant-filter-ast-check` |
| MFA issuer, account & policy spec to RFC 6238 otpauth:// & test vectors | `sw-auth-totp-otpauth-verify` |
| Outbound webhook URL allowlist & CIDR policy to SSRF bypass test suite | `sw-auth-webhook-ssrf-cidr-guard` |
| Service advisory lock usages to collision-free 64-bit key namespace map | `sw-db-advisory-lock-namespace` |
| Old vs new Apache Avro .avsc schemas to BACKWARD/FORWARD compat verdict | `sw-db-avro-schema-compat-check` |
| SQL foreign-key graph to ON DELETE CASCADE transitive blast-radius map | `sw-db-cascade-blast-radius` |
| ClickHouse MergeTree DDL + query filters to ORDER BY & TTL check | `sw-db-clickhouse-order-key-audit` |
| Database DSN/URI strings (with redacted passwords) to TLS & timeout lint | `sw-db-conn-uri-tls-audit` |
| Pending SQL migration scripts to DROP/TRUNCATE/DELETE-without-WHERE gate | `sw-db-destructive-ddl-guard` |
| Historical vs new Parquet/DuckDB column schemas to safe widening audit | `sw-db-duckdb-parquet-evolution` |
| Postgres CREATE TYPE ... AS ENUM DDL to zero-lock lookup-table SQL | `sw-db-enum-to-lookup-table` |
| SQL CREATE TABLE & CREATE INDEX DDL to unindexed foreign-key report | `sw-db-fk-missing-index-audit` |
| SQL SELECT ... ORDER BY ... OFFSET query to deterministic keyset SQL | `sw-db-keyset-pagination-rewrite` |
| Alembic/Flyway/Goose migration files to revision DAG & gap audit | `sw-db-migration-chain-checksum` |
| SQL schema DDL to float-currency & naive-TIMESTAMP anti-pattern audit | `sw-db-money-timestamp-schema-lint` |
| MySQL schema dump to legacy utf8mb3 & 767-byte index prefix audit | `sw-db-mysql-utf8mb4-audit` |
| Postgres RANGE/LIST partition DDL to gap, overlap & default-bloat audit | `sw-db-pg-partition-bounds-audit` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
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
