# dbt exposures, snapshots, source freshness, unit tests, MetricFlow and ODCS contracts

Return one compact single-line JSON object with exactly two fields.
1. Look up the one key of the supplied object in the table. Write the corresponding string as `task_id`.
2. Write `input` followed by a colon and an exact copy of the supplied object. It has exactly ONE key. End the response immediately after closing the outer object.
The table is a lookup index. Only the user's object supplies data. Preserve nested fields even when every value is empty. Copy each [] as [], each {} as {}, and each empty string as "".

| Top-level JSON key | task_id |
| --- | --- |
| `"dbt_exp"` | `std-dbt-exposures-lineage-yaml` |
| `"dbt_snap"` | `std-dbt-snapshot-strategy-yaml` |
| `"dbt_fresh"` | `std-dbt-source-freshness-yaml` |
| `"dbt_utest"` | `std-dbt-unit-test-yaml-gen` |
| `"dbt_mf"` | `std-dbt-metricflow-semantic-yaml` |
| `"odcs_lint"` | `std-odcs-data-contract-validate` |

## Example

Input
{"dbt_snap":{"name":"snap_users","relation":"raw.users","target_schema":"snapshots","unique_key":"user_id","strategy":"timestamp","updated_at":"updated_at","invalidate_hard_deletes":true,"columns":["user_id","email","updated_at"]}}

Output
{"task_id":"std-dbt-snapshot-strategy-yaml","input":{"dbt_snap":{"name":"snap_users","relation":"raw.users","target_schema":"snapshots","unique_key":"user_id","strategy":"timestamp","updated_at":"updated_at","invalidate_hard_deletes":true,"columns":["user_id","email","updated_at"]}}}
