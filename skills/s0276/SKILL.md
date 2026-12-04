---
name: s0276
description: Read a test execution log for a system change plus its exit criteria and output a JSON release-readiness verdict with a next action per test.
---

# Test a system modification before implementation (Project 90, <= 3B Tier)

Input: a change-request test report. It has a header (change id, system name), a table of tests (id, result, defect severity) and exit criteria (minimum pass rate, major defects allowed).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"change_id":"...","test_actions":[{"test_id":"...","action":"..."}],"passed_count":0,"failed_count":0,"unexecuted_count":0,"critical_failures":0,"major_failures":0,"pass_rate_percent":0.0,"decision":"..."}

Keys in exactly this order. `test_actions` has one entry per test row, in the log order.

## Steps

1. Copy `change_id` character for character from the header (keep capitals and dashes: `CR-4821`).
2. For each test row copy the test id exactly (`TC-101`). Read its result: PASS = passed, FAIL = failed, BLOCKED = blocked, NOT RUN / skipped = not run.
3. Give each test an `action`:
   - passed -> `accept`
   - failed with severity Major or Critical -> `fix_and_retest`
   - failed with any other severity (Minor, low, none, `-`) -> `log_and_defer`
   - blocked -> `unblock_and_run`
   - not run -> `execute`
4. Count: `passed_count` = passed tests. `failed_count` = failed tests. `unexecuted_count` = blocked + not run tests.
5. `critical_failures` = FAILED tests with severity Critical. `major_failures` = FAILED tests with severity Major. (Severity on a test that did not fail is ignored.)
6. `pass_rate_percent` = passed / (passed + failed) * 100, rounded to 1 decimal (half up). Blocked and not-run tests are NOT in the division. If passed + failed is 0, write 0.0.
7. Read the exit criteria: minimum pass rate N (write N without the % sign when comparing) and the major defects allowed M.
8. `decision`, check in this order and stop at the first match:
   - `hold_fix_defects` if critical_failures > 0, OR major_failures > M, OR pass_rate_percent (the number you wrote) is lower than N.
   - `hold_finish_testing` if unexecuted_count > 0.
   - `release` otherwise.
   Note: `release` means every test ran and all criteria hold. `hold_finish_testing` is used only when the defect rules are fine but some tests have not run.
9. Check: passed_count + failed_count + unexecuted_count = number of test rows. Check that the number of `fix_and_retest` = critical_failures + major_failures.

## Traps (Do Not Do These)

- Do not put blocked or not-run tests into the pass rate.
- Do not count a Major defect on a PASS row.
- Do not change case of ids. Do not drop or reorder tests.
- Do not write the % sign or text in number fields.
- Do not add keys or explanations.

## Example

Input:
CHANGE REQUEST CR-4821 - Harbor Supply Co Order Portal, tax-rule update
Test execution log (build 2.7.1)
ID     | Test                    | Result  | Defect severity
TC-101 | Tax on domestic order   | PASS    | -
TC-102 | Tax on export order     | FAIL    | Major
TC-103 | Invoice PDF layout      | FAIL    | Minor
TC-104 | Refund after tax change | BLOCKED | -
TC-105 | Rounding of line tax    | PASS    | -
TC-106 | Audit log entry         | NOT RUN | -
Exit criteria: pass rate of executed tests at least 60%; open major defects allowed: 1; no critical defects.

Work: passed 2, failed 2, unexecuted 2. Critical 0, major 1. Rate = 2/4 = 50.0. Rate 50.0 < 60 -> hold_fix_defects.

Output:
{"change_id":"CR-4821","test_actions":[{"test_id":"TC-101","action":"accept"},{"test_id":"TC-102","action":"fix_and_retest"},{"test_id":"TC-103","action":"log_and_defer"},{"test_id":"TC-104","action":"unblock_and_run"},{"test_id":"TC-105","action":"accept"},{"test_id":"TC-106","action":"execute"}],"passed_count":2,"failed_count":2,"unexecuted_count":2,"critical_failures":0,"major_failures":1,"pass_rate_percent":50.0,"decision":"hold_fix_defects"}
