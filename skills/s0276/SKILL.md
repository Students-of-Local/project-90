---
name: s0276
description: Test a modified pricing rule against its change request, mark each staging test pass or fail with a defect cause, and decide if the modification is ready for implementation.
---

# Test a System Modification Before Implementation (Project 90, <= 3B Tier)

You are the QA tester. The change request says how the system must behave AFTER the modification.
For every test in the staging log you work out the correct result yourself, compare it with what the
build returned, name the defect, and decide whether the change can go live.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"change_id":"...","system_name":"...","results":[{"test_id":"...","expected_total":0.0,"result":"pass","cause":"none"}],"tests_run":0,"tests_failed":0,"tests_at_or_above_threshold":0,"tests_below_threshold":0,"decision":"approve"}

One entry in `results` per test, in log order.

## Steps

1. Copy `change_id` (like CR-4471) and `system_name` (like Harbor Supply Co Order Portal) character for
   character, same capitalization.
2. Read the change request: kind (discount = total goes down, surcharge/handling fee = total goes up),
   OLD percent and OLD threshold, NEW percent and NEW threshold, flat shipping fee.
   Remove commas from money: `1,250.00` -> `1250`. Write percents without the % sign.
3. Set s = -1 for a discount, s = +1 for a surcharge.
4. For EACH test in the log, with subtotal S and observed total X, compute:
   - B = S + fee  (no adjustment)
   - N = S + s * S * new_percent / 100 + fee  (new rule applied)
   - E (expected) = N if S >= new_threshold, otherwise B.  S equal to the threshold counts as "at or above".
   - O = S + s * S * old_percent / 100 + fee if S >= old_threshold, otherwise B  (what the OLD rule gives)
5. result = "pass" only if X equals E to the cent. Otherwise "fail". Never use X to compute E.
6. cause, first rule that fits:
   - pass -> "none"
   - X equals O -> "old_rule_applied"  (build still runs the old rule)
   - S >= new_threshold and X equals B -> "adjustment_missing"  (no discount/surcharge applied)
   - S < new_threshold and X equals N -> "adjustment_wrongly_applied"  (new rule used below threshold)
   - anything else -> "other_mismatch"
7. `expected_total` = E as a number (two decimals at most).
8. Counts: `tests_run` = number of tests; `tests_failed` = number of "fail";
   `tests_at_or_above_threshold` = tests with S >= new_threshold;
   `tests_below_threshold` = tests with S < new_threshold.
9. decision, first rule that fits:
   - "hold" if tests_failed is 1 or more (a defect blocks release)
   - "needs_more_tests" if no test is at or above the threshold OR no test is below it
     (all passing but the boundary is not covered)
   - "approve" otherwise (no failures and both sides covered)
   Note: "approve" here only means the tests support implementing; it is not a sign-off on anything else.

## Traps (Do Not Do These)

- Percent 10 means S * 10 / 100, not S * 10.
- Use the NEW threshold for E and the OLD threshold and OLD percent only for O.
- Do not copy the observed total into expected_total.
- Fee is added once per order, after the adjustment, and is never discounted.
- Keep test IDs exactly as logged (TC-01, PT-1).
- Do not skip tests that look like regression tests (below the threshold); they still get a row.

## Example

Input:
CHANGE REQUEST CR-4471 - Harbor Supply Co Order Portal
Requirement: customers receive a discount of 10% on orders with subtotal of $400.00 or more
(currently 5% on orders of $500.00 or more). Shipping flat fee $8.00 on every order.
Staging build 2.14 test log:
TC-01 | subtotal $450.00 | returned $413.00
TC-02 | subtotal $600.00 | returned $578.00
TC-03 | subtotal $300.00 | returned $308.00
TC-04 | subtotal $500.00 | returned $508.00

Work: s = -1, fee 8.
TC-01: B=458, N=450-45+8=413, E=413 (450>=400). O: 450<500 so 458. X=413 -> pass, none.
TC-02: N=600-60+8=548, E=548. O=600-30+8=578. X=578 -> fail, old_rule_applied.
TC-03: 300<400 so E=B=308. X=308 -> pass, none.
TC-04: N=500-50+8=458, E=458. O=500-25+8=483. B=508. X=508 equals B -> fail, adjustment_missing.
Counts: run 4, failed 2, at/above 400: 3, below: 1. Failures exist -> hold.

Output:
{"change_id":"CR-4471","system_name":"Harbor Supply Co Order Portal","results":[{"test_id":"TC-01","expected_total":413.0,"result":"pass","cause":"none"},{"test_id":"TC-02","expected_total":548.0,"result":"fail","cause":"old_rule_applied"},{"test_id":"TC-03","expected_total":308.0,"result":"pass","cause":"none"},{"test_id":"TC-04","expected_total":458.0,"result":"fail","cause":"adjustment_missing"}],"tests_run":4,"tests_failed":2,"tests_at_or_above_threshold":3,"tests_below_threshold":1,"decision":"hold"}

## Surcharge note

For a surcharge (s = +1) the adjusted total is HIGHER than B: S=900, new 4%, fee 12.50 gives
N = 900 + 36 + 12.50 = 948.50.

## Final check before answering

- One row per logged test, same order. tests_run equals the number of rows.
- Every "pass" row has cause "none"; every "fail" row has a cause other than "none".
- Decision follows step 9 exactly.
