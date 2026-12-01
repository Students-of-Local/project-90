---
name: s0352
description: Produce a JSON test plan for a proposed change to a database application or system.
---

# Test Changes to Database Applications or Systems (Project 90, <= 3B Tier)

## Output Format

Reply with one JSON object and nothing else. No markdown fences, no prose.

{"system": "<system name>", "change_kind": "<schema|query|configuration|procedure>", "test_count": <integer>, "expected_failures": <integer>, "verdict_rule": "<all_pass|expected_failures_only>"}

## Steps

1. Copy the system name exactly as written in the input.
2. Choose change_kind: use "schema" if the input mentions a table, column, or index; "query" if it mentions a query or statement; "configuration" if it mentions config or a setting; "procedure" if it mentions a stored procedure or procedure.
3. Copy test_count as the number of planned test cases the input states.
4. Copy expected_failures as the number of test cases the input says will fail. If none is stated, use 0.
5. Set verdict_rule to "all_pass" if expected_failures is 0, otherwise "expected_failures_only".
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys that are not in the skeleton.
- Do not change the system name or spell it differently.
- Do not write numbers as words.

## Examples

### Example 1
Input: The OrdersDB schema change adds an index on customer_id. We plan 4 tests and expect 1 to fail until the index is created.
Output:
{"system": "OrdersDB", "change_kind": "schema", "test_count": 4, "expected_failures": 1, "verdict_rule": "expected_failures_only"}

### Example 2
Input: InventoryApp query rewrite for the stock report. Three test cases are planned; all are expected to pass.
Output:
{"system": "InventoryApp", "change_kind": "query", "test_count": 3, "expected_failures": 0, "verdict_rule": "all_pass"}
