# SQL request routing

Return one JSON object with exactly two keys.
Choose task_id from the table using the original top-level keys, even for empty or null values.
Set input to the complete original JSON object. Preserve all nested fields, strings, numbers, and array order.
Copy the SQL unchanged, including whitespace, quotes, comments and semicolons.

| Input cue | task_id |
| --- | --- |
| JSON keys `"plan_before"` and `"plan_after"` | `std-sql-postgres-explain-json-diff` |
| JSON key `"dep_ddl"` | `std-sql-table-dependency-order` |
| JSON key `"fk_audit_ddl"` | `std-sql-foreign-key-cascade-audit` |
| JSON key `"tx_blocks"` | `std-sql-deadlock-lock-order-audit` |
| JSON keys `"schema_ddl"` and `"star_sql"` | `std-sql-select-star-expand` |
| JSON key `"arrow_ddl"` | `std-sql-ddl-to-arrow-schema` |
| JSON key `"rust_ddl"` | `std-sql-ddl-to-rust-serde-struct` |
| JSON key `"sqlite_loose_ddl"` | `std-sql-sqlite-strict-table-ddl` |
| JSON key `"check_rules"` | `std-sql-check-constraint-synth` |
| JSON key `"partition_spec"` | `std-sql-postgres-partition-ddl` |
| JSON key `"rls_spec"` | `std-sql-postgres-rls-policy-gen` |
| JSON key `"index_predicates"` | `std-sql-postgres-gin-gist-index` |
| JSON key `"null_audit_sql"` | `std-sql-null-three-valued-audit` |
| JSON key `"money_audit_sql"` | `std-sql-float-money-decimal-fix` |
| JSON key `"tz_audit_sql"` | `std-sql-timestamp-tz-audit` |
| JSON key `"div_audit_sql"` | `std-sql-weighted-avg-zero-div-safe` |

## Examples

Input
{"null_audit_sql":"SELECT sku FROM stock WHERE sold_at = NULL"}

Output
{"task_id":"std-sql-null-three-valued-audit","input":{"null_audit_sql":"SELECT sku FROM stock WHERE sold_at = NULL"}}

Input
{"check_rules":[{"kind":"range","column":"size","min":2,"max":8}]}

Output
{"task_id":"std-sql-check-constraint-synth","input":{"check_rules":[{"kind":"range","column":"size","min":2,"max":8}]}}

Input
{"schema":"catalog","index_predicates":null}

Output
{"task_id":"std-sql-postgres-gin-gist-index","input":{"schema":"catalog","index_predicates":null}}

Input
{"fk_audit_ddl":"CREATE TABLE venues (id INT PRIMARY KEY); CREATE TABLE booths (id INT PRIMARY KEY, venue_id INT REFERENCES venues(id));"}

Output
{"task_id":"std-sql-foreign-key-cascade-audit","input":{"fk_audit_ddl":"CREATE TABLE venues (id INT PRIMARY KEY); CREATE TABLE booths (id INT PRIMARY KEY, venue_id INT REFERENCES venues(id));"}}

Input
{"tx_blocks":["BEGIN; UPDATE racks SET qty=5; COMMIT;",42]}

Output
{"task_id":"std-sql-deadlock-lock-order-audit","input":{"tx_blocks":["BEGIN; UPDATE racks SET qty=5; COMMIT;",42]}}
