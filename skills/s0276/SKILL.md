---
name: s0276
description: Read a test run report for a system change, mark each test case pass, fail or deferred, count them, and give a go / conditional_go / no_go implementation decision as JSON.
---

# Test a System Change Before Implementation (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object only. No ``` fences, no explanation.

{"change_id": "CHG-0000", "results": [{"case_id": "TC-01", "outcome": "pass"}], "passed": 1, "failed": 0, "deferred": 0, "decision": "go"}

Keys, in this order: change_id, results, passed, failed, deferred, decision.
`results` has one entry per test case, in the same order as the report.

## Steps

1. Copy the change ID exactly as written (letters, dash, digits, same capitals).
2. Find the pass tolerance (words like tolerance, allowed difference, +/-). Call it TOL.
3. For EACH test case row, in order, read four things:
   - case ID: copy exactly (`TC-014`).
   - priority: the word Critical, Major or Minor.
   - scope: the row says "deferred" (or "deferred to next release") -> deferred. Otherwise it is in scope.
   - expected value (also called expected, target, baseline) and actual value (also called actual, got, observed, measured result).
4. Numbers: remove thousands commas, keep every digit: `1,250.00` -> 1250.00, `12,000` -> 12000. Ignore units like ms, %, USD. Ids like DEF-221, build numbers, dates and row numbers are NOT values.
5. Outcome of each row, first rule that matches:
   - scope is deferred -> `deferred` (ignore the numbers, even if they differ).
   - else DIFF = bigger number minus smaller number (never negative). DIFF <= TOL -> `pass`. DIFF equal to TOL is a pass.
   - else (DIFF > TOL) -> `fail`.
6. Count: passed = rows with pass, failed = rows with fail, deferred = rows with deferred. The three counts add up to the number of rows.
7. Decision. Look only at rows with outcome fail (deferred rows never count). Count them by priority. First rule that matches wins:
   - at least 1 failed Critical row -> `no_go`
   - else at least 1 failed Major row, OR 3 or more failed Minor rows -> `conditional_go`
   - else -> `go` (this includes 0 to 2 failed Minor rows: "go" here does not mean nothing failed).
8. Write the JSON. Check: results length equals the number of rows; every case_id is copied exactly.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any text outside the JSON.
- Outcome words are only: pass, fail, deferred. Decision words are only: go, conditional_go, no_go (underscore, lowercase).
- A deferred row is never pass or fail, and never counts toward the decision.
- Do not skip rows, reorder rows, or merge rows. Do not output rows twice.
- Do not drop digits when removing commas. `233,000` is 233000.
- Compute DIFF carefully: 1250.40 - 1250.00 = 0.40. 91 - 88 = 3.
- Notes such as "retest planned" or "defect logged" do not change the outcome. Only the numbers and scope do.

## Examples

### Example 1
Input:
Change request CHG-4471 - Payroll tax table update
Pass tolerance: +/- 0.50
TC-01 | Critical | in scope | expected 1,250.00 | actual 1,250.40
TC-02 | Major | in scope | expected 88 | actual 91 | defect DEF-221 logged
TC-03 | Minor | deferred to next release | expected 10 | actual 25
TC-04 | Critical | in scope | expected 300 | actual 300

Work: TOL 0.5. TC-01 DIFF 0.40 -> pass. TC-02 DIFF 3 -> fail (Major). TC-03 deferred. TC-04 DIFF 0 -> pass. Failed rows: one Major, no Critical -> conditional_go.

Output:
{"change_id": "CHG-4471", "results": [{"case_id": "TC-01", "outcome": "pass"}, {"case_id": "TC-02", "outcome": "fail"}, {"case_id": "TC-03", "outcome": "deferred"}, {"case_id": "TC-04", "outcome": "pass"}], "passed": 2, "failed": 1, "deferred": 1, "decision": "conditional_go"}

### Example 2 (sentence layout)
Input:
Harbor Supply Co order portal, modification CHG-0932, regression run.
Allowed difference between expected and actual: 2.
TC-210 (Minor, required for release): expected 40 ms, observed 41 ms.
TC-211 (Critical, in scope): target 12,000 rows, got 11,990 rows. Retest planned.
TC-212 (Major, in scope): baseline 75, result 75.

Work: TOL 2. TC-210 DIFF 1 -> pass. TC-211 DIFF 10 > 2 -> fail, and it is Critical -> no_go. TC-212 DIFF 0 -> pass.

Output:
{"change_id": "CHG-0932", "results": [{"case_id": "TC-210", "outcome": "pass"}, {"case_id": "TC-211", "outcome": "fail"}, {"case_id": "TC-212", "outcome": "pass"}], "passed": 2, "failed": 1, "deferred": 0, "decision": "no_go"}

### Example 3 (three minor fails)
Input:
CHG-7788 payroll export. Tolerance 1.
TC-1 Minor in scope expected 5 actual 9
TC-2 Minor in scope expected 6 actual 2
TC-3 Minor in scope expected 7 actual 7.5
TC-4 Minor in scope expected 20 actual 25

Work: TC-1 DIFF 4 fail. TC-2 DIFF 4 fail. TC-3 DIFF 0.5 pass. TC-4 DIFF 5 fail. Three failed Minor rows -> conditional_go.

Output:
{"change_id": "CHG-7788", "results": [{"case_id": "TC-1", "outcome": "fail"}, {"case_id": "TC-2", "outcome": "fail"}, {"case_id": "TC-3", "outcome": "pass"}, {"case_id": "TC-4", "outcome": "fail"}], "passed": 1, "failed": 3, "deferred": 0, "decision": "conditional_go"}
