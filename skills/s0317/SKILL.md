---
name: s0317
description: Turn a game feature design spec into the test specification handed to QA staff (test type, priority, pass/fail values, platforms, case counts, ready/blocked), as one JSON object.
---

# Test Specification Handoff for QA (Project 90, <= 3B Tier)

You are the game designer. You read a feature design spec and give QA a test specification.
Reply with ONE JSON object. No ``` fences. No extra words.

## Output Format (keys in this order)

{"feature_name": "...", "build_version": "...", "requirements": [ENTRY, ENTRY], "total_test_runs": 0, "blocked_count": 0}

ENTRY (one per requirement row, same order as the spec):
{"req_id": "...", "test_type": "...", "priority": "...", "comparator": "...", "unit": "...", "pass_value": 0, "fail_value": 0, "platform_scope": "...", "test_cases": 0, "test_runs": 0, "execution": "...", "status": "..."}

## Steps

1. Copy feature_name and build_version exactly as written (keep capital letters, dashes, dots).
2. Count the platforms in the platform list. Call it N.
3. For EACH requirement row, in order, read: req_id, area, limit words, number, unit, failure impact, certification note, status.
4. Copy req_id and unit exactly. Remove thousands commas from the number: `8,000` becomes 8000 (keep every digit).
5. comparator (by the limit words):
   - at_most: "no more than", "at most", "must not exceed", "maximum"
   - at_least: "at least", "no less than", "minimum"
   - exactly: "exactly", "must equal"
6. pass_value = the number. fail_value = the nearest value outside the limit:
   - at_most: number + 1
   - at_least: number - 1
   - exactly: number + 1
7. test_type from area:
   - performance -> performance_test
   - networking (online, matchmaking) -> network_test
   - save data -> data_integrity_test
   - localization -> localization_test
   - UI flow (menu, HUD) -> functional_test
   - gameplay rules (combat, economy) -> functional_test
   - controls (input) -> compatibility_test
8. priority from the failure impact:
   - crash or data loss -> P1
   - cannot progress / blocks progress / soft lock -> P2
   - gameplay is degraded -> P3
   - cosmetic / visual only -> P4
   OVERRIDE: if the row says a platform certification requirement applies, priority is P1 whatever the impact. "no certification impact" or "Cert: none" means NO override.
9. platform_scope: area performance, networking or controls -> "all_platforms". Every other area -> "primary_only". (This is a rule of this skill, not the everyday meaning.)
10. execution: test_type performance_test or data_integrity_test -> "automated". Anything else -> "manual".
11. status: row marked Draft or "design TBD" -> "blocked_draft". Row Approved or signed off -> "ready_to_test".
12. test_cases by priority: P1 = 5, P2 = 3, P3 = 2, P4 = 1.
13. test_runs = test_cases x platforms covered. all_platforms covers N platforms. primary_only covers 1.
14. BLOCKED rows: test_cases = 0 and test_runs = 0. Still fill priority, test_type and the other fields normally.
15. total_test_runs = add up test_runs of all rows. blocked_count = number of rows with status blocked_draft.
16. Run the checker lines mentally: every req_id from the spec is present, in order.

## Traps (Do Not Do These)

- Do not skip, merge or reorder requirement rows. Ignore meeting notes, changelog lines and comments that are not requirement rows.
- Do not use the number from a changelog or an old value; use the row's current limit.
- Do not write 8,000. Write 8000.
- Do not change capitalization of names (`Harbor Siege Mode`, `Console A`).
- Do not add keys. Do not write words like "pass" in number fields.
- A blocked row still has a priority; only its counts are 0.

## Example

Input:
FEATURE SPEC: Harbor Siege Mode    Build: 0.9.14-rc2
Target platforms: PC, Console A, Console B
Req | Area | Design value | Failure impact | Cert | Status
REQ-101 | Performance | Load time no more than 8,000 ms | players cannot progress past loading | platform certification requirement | Approved
REQ-102 | Gameplay rules | Crew size at least 2 players | gameplay is degraded | no certification impact | Draft
REQ-103 | Save data | Save slots exactly 3 slots | data loss on overwrite | Cert: none | Approved
Note: art wants a new loading screen (not a requirement).

Work: N = 3.
REQ-101: performance_test, at_most, 8000 / 8001, cert gives P1, all_platforms, 5 cases, runs 5x3 = 15, automated, ready.
REQ-102: functional_test, at_least, 2 / 1, gameplay degraded gives P3, primary_only, Draft so blocked, cases 0, runs 0, manual.
REQ-103: data_integrity_test, exactly, 3 / 4, data loss gives P1, primary_only, 5 cases, runs 5, automated, ready.
Total runs = 15 + 0 + 5 = 20. Blocked = 1.

Output:
{"feature_name": "Harbor Siege Mode", "build_version": "0.9.14-rc2", "requirements": [{"req_id": "REQ-101", "test_type": "performance_test", "priority": "P1", "comparator": "at_most", "unit": "ms", "pass_value": 8000, "fail_value": 8001, "platform_scope": "all_platforms", "test_cases": 5, "test_runs": 15, "execution": "automated", "status": "ready_to_test"}, {"req_id": "REQ-102", "test_type": "functional_test", "priority": "P3", "comparator": "at_least", "unit": "players", "pass_value": 2, "fail_value": 1, "platform_scope": "primary_only", "test_cases": 0, "test_runs": 0, "execution": "manual", "status": "blocked_draft"}, {"req_id": "REQ-103", "test_type": "data_integrity_test", "priority": "P1", "comparator": "exactly", "unit": "slots", "pass_value": 3, "fail_value": 4, "platform_scope": "primary_only", "test_cases": 5, "test_runs": 5, "execution": "automated", "status": "ready_to_test"}], "total_test_runs": 20, "blocked_count": 1}
