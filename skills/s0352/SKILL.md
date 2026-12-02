---
name: s0352
description: Test and evaluate changes to database applications or systems against performance and integrity thresholds.
---

# Database Change Verification (Project 90, <= 3B Tier)

Evaluate test results for database application and system changes. Output pure JSON only.

## Output Format

```json
{
  "change_id": "<exact change_id>",
  "target_system": "<exact target_system>",
  "change_type": "schema_migration" | "index_rebuild" | "query_optimization" | "engine_upgrade",
  "latency_delta_ms": <post_change_p99_latency_ms - baseline_p99_latency_ms rounded to 2 decimal places>,
  "latency_status": "PASS" | "FAIL",
  "data_integrity_status": "PASS" | "FAIL",
  "error_status": "PASS" | "FAIL",
  "overall_result": "PASSED" | "FAILED",
  "rollback_required": "YES" | "NO",
  "deployment_action": "APPROVE_PROMOTION" | "TRIGGER_ROLLBACK"
}
```

## Calculation and Evaluation Rules

1. `change_id` and `target_system`: copy verbatim from the input.
2. `change_type`: identify the change category from cue keywords:
   - `schema migration` / `ddl update` / `table alteration` -> `schema_migration`
   - `index rebuild` / `reindexing` / `index recreation` -> `index_rebuild`
   - `query optimization` / `stored procedure tuning` / `plan rewrite` -> `query_optimization`
   - `engine upgrade` / `version upgrade` / `patch application` -> `engine_upgrade`
3. `latency_delta_ms`: `round(post_change_p99_latency_ms - baseline_p99_latency_ms, 2)`.
4. `latency_status`: `PASS` if `post_change_p99_latency_ms <= max_allowed_latency_ms`; otherwise `FAIL`.
5. `data_integrity_status`: `PASS` if `row_discrepancy_count == 0`; otherwise `FAIL`.
6. `error_status`: `PASS` if `error_count == 0`; otherwise `FAIL`.
7. `overall_result`: `PASSED` if `latency_status == "PASS"` AND `data_integrity_status == "PASS"` AND `error_status == "PASS"`; otherwise `FAILED`.
8. `rollback_required`: `NO` if `overall_result == "PASSED"`, `YES` if `overall_result == "FAILED"`.
9. `deployment_action`: `APPROVE_PROMOTION` if `overall_result == "PASSED"`, `TRIGGER_ROLLBACK` if `overall_result == "FAILED"`.

## Traps

- Do not wrap the JSON output in markdown fences (` ``` `).
- Output only valid JSON. Do not write explanation or notes.
- Do not drop fields.

## Example

Input:
Change ID CHG-1042 for target system accounts-db underwent schema migration testing. Baseline p99 latency was 30.0 ms, while post-change p99 latency was 32.45 ms against a max allowed latency threshold of 40.0 ms. The test run observed 0 errors and a row discrepancy count of 0.

Output:
{
  "change_id": "CHG-1042",
  "target_system": "accounts-db",
  "change_type": "schema_migration",
  "latency_delta_ms": 2.45,
  "latency_status": "PASS",
  "data_integrity_status": "PASS",
  "error_status": "PASS",
  "overall_result": "PASSED",
  "rollback_required": "NO",
  "deployment_action": "APPROVE_PROMOTION"
}
