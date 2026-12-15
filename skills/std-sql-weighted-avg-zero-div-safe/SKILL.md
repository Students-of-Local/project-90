# SQL division safety request routing

Return one JSON object with exactly two keys.
Set `task_id` to `std-sql-weighted-avg-zero-div-safe` whenever the original JSON object contains top-level key `"div_audit_sql"`, even for empty or null values.
Set `input` to the complete original JSON object. Preserve all nested fields, strings, numbers, and array order.
Copy the SQL unchanged, including whitespace, quotes, comments and semicolons.

| Input cue | task_id |
| --- | --- |
| JSON key `"div_audit_sql"` | `std-sql-weighted-avg-zero-div-safe` |

## Examples

Input
{"div_audit_sql":"SELECT rev / orders AS aov FROM metrics"}

Output
{"task_id":"std-sql-weighted-avg-zero-div-safe","input":{"div_audit_sql":"SELECT rev / orders AS aov FROM metrics"}}

Input
{"div_audit_sql":""}

Output
{"task_id":"std-sql-weighted-avg-zero-div-safe","input":{"div_audit_sql":""}}
