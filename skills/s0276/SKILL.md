---
name: s0276
description: Test a system modification before implementation and report test outcome, open defects and readiness.
---

# Test System Modifications Before Implementation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"change_id": "<string>", "tests_run": <integer>, "tests_failed": <integer>, "open_defects": <integer>, "ready_for_implementation": <true or false>, "test_date": "<YYYY-MM-DD>"}

No markdown fences. No prose.

## Steps

1. Read the change ID exactly as written. Copy it character for character, keeping its original capitalization.
2. Set tests_run to the total number of test cases executed.
3. Set tests_failed to the number of failed test cases.
4. Count open_defects: the number of defects whose status is open. Defects marked resolved, closed or fixed do not count.
5. Set ready_for_implementation to true only when ALL of these hold:
   - tests_failed is 0,
   - open_defects is 0,
   - no open defect has severity critical.
   Otherwise set it to false.
6. Copy the test date exactly as written and write it as YYYY-MM-DD.
7. If a number has a thousands separator, remove the commas and keep every digit. Example: 1,205 becomes 1205.

## Traps (Do Not Do These)

- Do not count resolved defects as open.
- Do not set ready_for_implementation to true when any test failed, even if all defects are resolved.
- Do not treat a minor open defect as blocking: only critical open defects block readiness when tests pass. A major open defect also means not ready, because open_defects is not 0.
- Do not wrap output in ``` fences.
- Do not add keys that are not listed above.

## Examples

### Example 1
Input:
Change CR-2041 for Harbor Supply Co Order Portal. Ran 48 test cases in integration on 2026-02-11, 45 passed, 3 failed. Defects: DEF-310 critical open; DEF-312 minor resolved.
Output:
{"change_id": "CR-2041", "tests_run": 48, "tests_failed": 3, "open_defects": 1, "ready_for_implementation": false, "test_date": "2026-02-11"}

### Example 2
Input:
Change CR-1187 for Northgate Ledger Service. Ran 1,020 test cases in staging on 2026-03-02. All passed. Defects: DEF-201 minor open; DEF-202 major resolved.
Output:
{"change_id": "CR-1187", "tests_run": 1020, "tests_failed": 0, "open_defects": 1, "ready_for_implementation": false, "test_date": "2026-03-02"}
