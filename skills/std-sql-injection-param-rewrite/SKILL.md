---
name: std-sql-injection-param-rewrite
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Release SHA256SUMS + binary file list to completeness check | `sec-release-checksum-verify` |
| renovate.json to automerge guardrails & cron schedule lint | `sec-renovate-json-validate` |
| restic snapshots & stats JSON to stale-host & size audit | `sec-restic-repo-stats-audit` |
| rsyslog / syslog-ng config to TLS forwarding & disk-queue lint | `sec-rsyslog-syslogng-lint` |
| SRE runbook Markdown bash blocks to destructive-command audit | `sec-runbook-command-lint` |
| Thanos/Mimir compaction YAML to downsampling retention audit | `sec-thanos-ruler-retention` |
| Traefik / Caddy JSON access logs to per-route p99 & 5xx card | `sec-traefik-accesslog-p99` |
| Vector vector.toml to acyclic DAG & sink connectivity audit | `sec-vector-toml-pipeline` |
| Velero Schedule & BackupStorageLocation YAML to TTL & cron lint | `sec-velero-backup-schedule` |
| Disk inventory (/dev/disk/by-id) to balanced ZFS vdev layout | `sec-zfs-pool-vdev-plan` |
| String-concatenated SQL templates converted to bound $1/? parameters | `std-sql-injection-param-rewrite` |
| Nested JSON array column to normalized child rows via json_each/UNNEST | `std-sql-json-extract-unnest` |
| Spatial lat/lon bounding-box & Haversine top-K nearest-store SQL | `std-sql-lat-lon-bounding-filter` |
| Numeric groups to exact SQL PERCENTILE_CONT median & p95 query | `std-sql-median-percentile-cont` |
| MySQL queries (backticks/IFNULL/DATE_FORMAT) ported to PostgreSQL | `std-sql-mysql-to-postgres-port` |
| Delimited tag column to trimmed lowercased distinct bridge-table SQL | `std-sql-regex-split-normalize` |
| Sparse daily metrics to gap-safe RANGE BETWEEN 6 DAYS rolling SQL | `std-sql-rolling-7d-range-frame` |
| Unordered account ledger to tie-broken running balance & overdraft SQL | `std-sql-running-balance-ledger` |
| Non-sargable WHERE YEAR(dt)/SUBSTR() predicates to range bounds | `std-sql-sargable-predicate-fix` |
| Dimension delta feed to SCD Type 2 effective-date SQL MERGE query | `std-sql-scd-type2-merge` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: String-concatenated SQL templates converted to bound $1/? parameters
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"std-sql-injection-param-rewrite","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Dimension delta feed to SCD Type 2 effective-date SQL MERGE query
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"std-sql-scd-type2-merge","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Release SHA256SUMS + binary file list to completeness check
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"sec-release-checksum-verify","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
