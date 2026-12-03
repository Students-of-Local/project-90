---
name: s0276
description: Decide whether a system modification is ready for implementation from its test results and list the test outcomes.
---

# Test System Modifications Before Implementation (Project 90)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"modification": ..., "total_tests": ..., "passed": ..., "failed": ..., "ready": ...}

No markdown fences. No prose.

## Steps

1. Find the modification name. Copy it character for character with its original capitalization.
2. Find the total number of tests executed. Write it as a plain integer.
3. Find the number of tests that passed. Write it as a plain integer.
4. Find the number of tests that failed. Write it as a plain integer.
5. Set `ready` to "ready" only when failed is exactly 0. Otherwise set it to "not_ready".

## Traps

- Do not wrap output in ``` fences.
- Do not round or change any count.
- A modification with any failing test is "not_ready", even if most tests passed.
- Remove thousands separators but keep every digit.

## Examples

### Example 1
Input: Modification "Billing Cache Refactor": 40 tests run, 40 passed, 0 failed.
Output:
{"modification": "Billing Cache Refactor", "total_tests": 40, "passed": 40, "failed": 0, "ready": "ready"}

### Example 2
Input: Modification "Login Retry Patch": 25 tests run, 22 passed, 3 failed.
Output:
{"modification": "Login Retry Patch", "total_tests": 25, "passed": 22, "failed": 3, "ready": "not_ready"}
