---
name: gov-edu-waitlist-priority-order
description: Route one education waitlist, exam credit-map, rubric tally, or Anki leech triage JSON specification (4 standards) into a compact two-key JSON envelope with handler first and input second.
---

# Education Registrar, Rubric & Study Triage Suite (4 Standards)

Return one compact single-line JSON object with exactly two keys, in this order:
1. `"handler"`: the exact task ID from the routing table matching the single top-level key in the user's JSON object, even when its value is `{}` or `null`.
2. `"input"`: the complete original JSON object copied verbatim, preserving every nested key, string, number, boolean, null, and array order.

- Output ONLY one compact single-line JSON object (no newlines, no indentation, no markdown fences, no commentary).
- Never compute, filter, sort, drop, add, or alter any value inside `"input"`.

## Routing Table (choose exactly one handler)

| top-level JSON key | handler |
| --- | --- |
| `"waitlist_order"` | `gov-edu-waitlist-priority-order` |
| `"exam_credits"` | `gov-edu-ap-ib-clep-credit-map` |
| `"rubric_tally"` | `rubric-score-tally` |
| `"anki_leech"` | `gov-edu-anki-tag-leech-triage` |

## Example 1

Input:
{"waitlist_order":{"seats":1,"applicants":[{"id":"u0","senior":true,"major":true,"applied":10,"conflict":false,"eligible":true}]}}

Output:
{"handler":"gov-edu-waitlist-priority-order","input":{"waitlist_order":{"seats":1,"applicants":[{"id":"u0","senior":true,"major":true,"applied":10,"conflict":false,"eligible":true}]}}}

## Example 2

Input:
{"anki_leech":{"cards":[{"id":"c0","tags":["Bio::Cell"],"lapses":2,"mastered":true,"suspended":false}]}}

Output:
{"handler":"gov-edu-anki-tag-leech-triage","input":{"anki_leech":{"cards":[{"id":"c0","tags":["Bio::Cell"],"lapses":2,"mastered":true,"suspended":false}]}}}
