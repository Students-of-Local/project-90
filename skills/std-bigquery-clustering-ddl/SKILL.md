# BigQuery DDL, ClickHouse DDL and X.509 SAN lint

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"bq_ddl"` | `std-bigquery-clustering-ddl` |
| `"ch_ddl"` | `std-clickhouse-replacing-mergetree` |
| `"x509_lint"` | `std-csr-subject-san-lint` |

## Example

Input
{"bq_ddl":{"table":"analytics.prod.clicks","columns":[{"name":"event_ts","type":"TIMESTAMP"},{"name":"account_id","type":"STRING"}],"partition":{"column":"event_ts","granularity":"DAY"},"filters":[{"column":"account_id","op":"eq","selectivity":0.02}]}}

Output
{"task_id":"std-bigquery-clustering-ddl","input":{"bq_ddl":{"table":"analytics.prod.clicks","columns":[{"name":"event_ts","type":"TIMESTAMP"},{"name":"account_id","type":"STRING"}],"partition":{"column":"event_ts","granularity":"DAY"},"filters":[{"column":"account_id","op":"eq","selectivity":0.02}]}}}
