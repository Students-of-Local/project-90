# SQLite query routing

Return one JSON object with exactly two keys.
Choose `task_id` from the table using the original top-level key, even for empty or null values.
Set `input` to the complete original JSON object. Preserve all nested keys, strings, numbers, and array elements verbatim.

| Top-level JSON key | task_id |
| --- | --- |
| `"anti_join"` | `std-sql-anti-join-not-exists` |
| `"calendar_spine"` | `std-sql-calendar-spine-left-join` |
| `"pareto_spec"` | `std-sql-cumulative-pareto-8020` |
| `"first_last_frame"` | `std-sql-first-last-value-frame` |
| `"gaps_islands"` | `std-sql-gaps-and-islands` |
| `"interval_merge"` | `std-sql-interval-coalesce-merge` |
| `"interval_overlap"` | `std-sql-interval-overlap-detect` |
| `"keyset_page"` | `std-sql-keyset-cursor-pagination` |
| `"vwap_spec"` | `std-sql-moving-weighted-vwap` |
| `"ntile_spec"` | `std-sql-ntile-quartile-buckets` |

## Examples

Input
{"anti_join":{"parent_table":"customers","child_table":"orders","parent_key":"id","child_key":"customer_id","select_cols":["id","name"]}}

Output
{"task_id":"std-sql-anti-join-not-exists","input":{"anti_join":{"parent_table":"customers","child_table":"orders","parent_key":"id","child_key":"customer_id","select_cols":["id","name"]}}}

Input
{"ntile_spec":{"table":"accounts","id_col":"id","metric_col":"spend","buckets":4}}

Output
{"task_id":"std-sql-ntile-quartile-buckets","input":{"ntile_spec":{"table":"accounts","id_col":"id","metric_col":"spend","buckets":4}}}
