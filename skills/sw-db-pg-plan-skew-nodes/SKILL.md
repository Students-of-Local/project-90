---
name: sw-db-pg-plan-skew-nodes
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Database query-plan JSON tree to >=10x row-estimate skew & spill audit | `sw-db-pg-plan-skew-nodes` |
| Database schema DDL + data-classification YAML to unclassified-column diff | `sw-db-pii-column-catalog-audit` |
| Postgres migration SQL files to ACCESS EXCLUSIVE lock-hazard report | `sw-db-postgres-lock-hazard-lint` |
| Endpoint list (read-your-writes vs analytics) to primary/replica route map | `sw-db-read-replica-lag-routing` |
| SQL table DDL + seed JSON fixtures to FK-safe topological insert order | `sw-db-seed-topo-insert-order` |
| Postgres job-queue table DDL & worker SQL to SKIP LOCKED safety audit | `sw-db-skip-locked-queue-lint` |
| Parameterized SQL files + callsite arg tuples to arity & type mismatch | `sw-db-sql-bind-param-audit` |
| SQLite CREATE TABLE DDL to STRICT mode & WITHOUT ROWID eligibility | `sw-db-sqlite-strict-audit` |
| SQL CREATE TRIGGER & function definitions to table-mutation DAG | `sw-db-trigger-side-effect-map` |
| SQL CREATE VIEW definitions to ordered rebuild DAG & CTE depth check | `sw-db-view-dependency-dag` |
| 5-field cron expression + IANA timezone to DST-aware next-N timestamps | `sw-dist-cron-dst-fire-table` |
| Throughput MB/s, consumers & retention days to Kafka topic config JSON | `sw-dist-kafka-topic-sizing` |
| Distributed lock acquire/renew/release spec to fencing-token safety check | `sw-dist-lock-fencing-audit` |
| Transactional outbox DDL + consumer handlers to idempotency & index check | `sw-dist-outbox-cdc-audit` |
| SQS/worker lambda configs to visibility-timeout & DLQ redrive audit | `sw-dist-sqs-dlq-timeout-audit` |
| Structured JSON log samples to unredacted PII & secret token report | `sw-obs-json-log-pii-redaction` |
| Prometheus metric definitions + label specs to cardinality & naming lint | `sw-obs-prom-metric-cardinality` |
| W3C traceparent / tracestate specs to valid & malformed parser vectors | `sw-obs-traceparent-header-vectors` |
| Webhook secret & sample JSON bodies to exact SHA-256 HMAC test vectors | `webhook-hmac-test-vectors` |
| SLA & max-window spec to exponential-backoff & jitter schedule table | `webhook-retry-backoff-plan` |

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
