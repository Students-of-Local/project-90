---
name: s0315
description: Test each project deliverable in a submission packet against the quality standard, decide submit or hold, flag late ones, and output one JSON object.
---

# Submit Deliverables Against Quality Standards (Project 90, <= 3B Tier)

Input: a submission packet. It gives the project name, a submission date, a quality
standard (minimum pass rate, maximum major defects) and a register of deliverables.
Output: ONE JSON object. No ``` fences, no extra words before or after.

## Output Format

{"project": "<project name>", "results": [ROW, ROW], "submitted_count": N, "held_count": N, "batch_status": "<value>"}

ROW = {"name": "<deliverable name>", "decision": "submit", "failed_checks": [], "pass_rate_percent": 95.0, "timing": "on_time", "days_late": 0}

One ROW per deliverable, in the same order as the register.

## Steps (do them in order, for each deliverable)

1. Copy the project name and each deliverable name character for character,
   keeping capitals (example: `Harbor Supply Co Portal Upgrade`). The name is the title only,
   not the ID code (D1, DL-02) in front of it.
2. Pass rate: tests_passed / tests_total * 100, rounded to 1 decimal.
   Example 190/200 = 0.95 -> 95.0. Example 37/40 = 92.5. Example 88/120 = 73.3.
3. Run the 4 checks. Add the name of a check to failed_checks ONLY if it fails:
   - `critical_defects`: open critical defects is 1 or more. (0 passes.)
   - `major_defects`: open major defects is MORE than the allowed maximum.
     Equal to the maximum passes.
   - `pass_rate`: pass rate is BELOW the minimum. Equal to the minimum passes.
     (Compare the unrounded value if close: 94.96 is below 95.)
   - `signoff`: sign-off is anything other than signed off. Pending and rejected both fail.
4. List failed checks in this fixed order: critical_defects, major_defects, pass_rate, signoff.
5. decision: `submit` if failed_checks is empty, otherwise `hold`.
6. Timing: compare the submission date with the deliverable's due date.
   - `late` only if the submission date is AFTER the due date. days_late = number of days between
     them (2025-03-10 to 2025-03-14 is 4). Count across month ends carefully.
   - `on_time` if the submission date is the due date or earlier. days_late = 0.
   - Lateness does NOT change the decision. Only failed checks do.
7. After all rows: submitted_count = rows with decision submit; held_count = rows with decision hold.
8. batch_status:
   - `all_submitted`: held_count is 0.
   - `none_submitted`: submitted_count is 0.
   - `partial`: anything else.
9. Output the JSON. pass_rate_percent is a number (no quotes, no % sign). Counts are integers.

## Enum meanings

- decision: `submit` = release to the client; `hold` = do not release (at least one failed check).
- timing: `late` means strictly after the due date; submitting on the due date is `on_time`.
- batch_status `partial` = some submitted and some held.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not mark a deliverable hold because it is late. Late is only timing.
- Do not fail a check on equality: major defects equal to the maximum is fine,
  pass rate equal to the minimum is fine.
- Do not add checks to failed_checks that pass. Do not invent other check names.
- Do not reorder deliverables. Do not rename them or add IDs.
- Do not write 95% or "95.0". Write 95.0.
- Do not skip a deliverable, even if its numbers look fine.

## Example

Input:
PROJECT: Harbor Supply Co Portal Upgrade
Quality standard QS-4: critical defects open must be 0; major defects open at most 2;
test pass rate at least 95%; sponsor sign-off required.
Planned submission date: 2025-03-14
REGISTER
D1 | Data Migration Plan | due 2025-03-10 | critical 0 | major 1 | tests 190/200 | Signed off
D2 | User Guide | due 2025-03-14 | critical 1 | major 0 | tests 50/50 | Sign-off pending

Work:
- D1: rate 95.0 (equal to 95, passes). critical 0 ok. major 1 <= 2 ok. signed ok. -> submit.
  Due 03-10, submission 03-14 -> late, 4 days.
- D2: rate 100.0 ok. critical 1 -> critical_defects. pending -> signoff. -> hold.
  Due 03-14 = submission date -> on_time, 0.
- submitted 1, held 1 -> partial.

Output:
{"project": "Harbor Supply Co Portal Upgrade", "results": [{"name": "Data Migration Plan", "decision": "submit", "failed_checks": [], "pass_rate_percent": 95.0, "timing": "late", "days_late": 4}, {"name": "User Guide", "decision": "hold", "failed_checks": ["critical_defects", "signoff"], "pass_rate_percent": 100.0, "timing": "on_time", "days_late": 0}], "submitted_count": 1, "held_count": 1, "batch_status": "partial"}
