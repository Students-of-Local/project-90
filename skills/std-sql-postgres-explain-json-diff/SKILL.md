# SQL Engineering, Schema DDL, Execution Plan & Query Audit Suite

Wrap the unmodified input payload in a single deterministic envelope so `scripts/render.py` computes the exact JSON report.

## Output format

Emit only these four parts and stop immediately after `END_DOC`:

TASK: <exact task_id>
BEGIN_DOC
<exact unmodified input>
END_DOC

## Cue to task_id mapping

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

## Rules

1. Line 1 is ALWAYS `TASK: <exact task_id>`. Line 2 is ALWAYS `BEGIN_DOC` alone on its own line.
2. Copy every key, quote, semicolon, and character of the input verbatim between `BEGIN_DOC` and `END_DOC`.
3. Stop immediately after `END_DOC`.

## Examples

Input:
{"null_audit_sql":"SELECT id FROM users WHERE deleted_at = NULL"}

Output:
TASK: std-sql-null-three-valued-audit
BEGIN_DOC
{"null_audit_sql":"SELECT id FROM users WHERE deleted_at = NULL"}
END_DOC

Input:
{"div_audit_sql":"SELECT rev / orders AS aov FROM metrics"}

Output:
TASK: std-sql-weighted-avg-zero-div-safe
BEGIN_DOC
{"div_audit_sql":"SELECT rev / orders AS aov FROM metrics"}
END_DOC

Input:
{"arrow_ddl":"CREATE TABLE events (id BIGINT NOT NULL, ts TIMESTAMPTZ, amt NUMERIC(12,2));"}

Output:
TASK: std-sql-ddl-to-arrow-schema
BEGIN_DOC
{"arrow_ddl":"CREATE TABLE events (id BIGINT NOT NULL, ts TIMESTAMPTZ, amt NUMERIC(12,2));"}
END_DOC

Input:
{"tx_blocks":["BEGIN; UPDATE t SET v=2; COMMIT;"]}

Output:
TASK: std-sql-deadlock-lock-order-audit
BEGIN_DOC
{"tx_blocks":["BEGIN; UPDATE t SET v=2; COMMIT;"]}
END_DOC

Input:
{"schema":"app","index_predicates":null}

Output:
TASK: std-sql-postgres-gin-gist-index
BEGIN_DOC
{"schema":"app","index_predicates":null}
END_DOC
