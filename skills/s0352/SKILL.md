---
name: s0352
description: Test and evaluate changes to database applications or systems against performance and integrity thresholds.
---

# Database Change Verification

The input is a DBA note about one database change. Your job is to EXTRACT values. A script (render.py) does all the arithmetic and PASS/FAIL logic and produces the final answer. Do not round or compute anything yourself beyond best effort.

## Output: one JSON object, nothing else (no prose)

```json
{
  "change_id": "<copied exactly>",
  "target_system": "<copied exactly>",
  "change_type": "schema_migration|index_rebuild|query_optimization|engine_upgrade",
  "baseline_p99_latency_ms": <number: latency BEFORE the change, copied exactly>,
  "post_change_p99_latency_ms": <number: latency AFTER the change, copied exactly>,
  "max_allowed_latency_ms": <number: the limit / threshold, copied exactly>,
  "error_count": <integer>,
  "row_discrepancy_count": <integer>,
  "latency_delta_ms": <after minus before>,
  "latency_status": "PASS|FAIL",
  "data_integrity_status": "PASS|FAIL",
  "error_status": "PASS|FAIL",
  "overall_result": "PASSED|FAILED",
  "rollback_required": "YES|NO",
  "deployment_action": "APPROVE_PROMOTION|TRIGGER_ROLLBACK"
}
```

## Steps

1. Copy `change_id` and `target_system` verbatim.
2. `change_type` from cue words:
   - schema migration / ddl update / table alteration -> `schema_migration`
   - index rebuild / reindexing / index recreation -> `index_rebuild`
   - query optimization / stored procedure tuning / plan rewrite -> `query_optimization`
   - engine upgrade / version upgrade / patch application -> `engine_upgrade`
3. Copy the three latency numbers exactly as written. Do not mix them up: "before"/"baseline" is the baseline, "after"/"post-change" is the post-change value, "limit"/"threshold" is the max allowed.
4. Copy the error count and the row discrepancy count as integers.
5. Fill the remaining fields as best you can (rules: latency PASS if post <= limit; integrity PASS if discrepancies == 0; error PASS if errors == 0; overall PASSED only if all three PASS; rollback YES and TRIGGER_ROLLBACK when FAILED, else NO and APPROVE_PROMOTION). The script recomputes them from your copied numbers, so the copied numbers matter most.

The runner passes your reply to render.py. If it prints a `FIX:` line, correct the reply and answer again.

## Example

Input: Change ID CHG-1042 for target system accounts-db underwent schema migration testing. Baseline p99 latency was 30.0 ms, while post-change p99 latency was 32.45 ms against a max allowed latency threshold of 40.0 ms. The test run observed 0 errors and a row discrepancy count of 0.

Reply:
{"change_id": "CHG-1042", "target_system": "accounts-db", "change_type": "schema_migration", "baseline_p99_latency_ms": 30.0, "post_change_p99_latency_ms": 32.45, "max_allowed_latency_ms": 40.0, "error_count": 0, "row_discrepancy_count": 0, "latency_delta_ms": 2.45, "latency_status": "PASS", "data_integrity_status": "PASS", "error_status": "PASS", "overall_result": "PASSED", "rollback_required": "NO", "deployment_action": "APPROVE_PROMOTION"}
