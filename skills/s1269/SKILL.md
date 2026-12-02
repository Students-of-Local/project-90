---
name: s1269
description: Decide whether a policy change packet requires a policy record change and state the effect of each change.
---

# Policy Change Review (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `change_needed` ("yes" or "no") and `changes` (an array). No markdown fences, no prose.

Each item in `changes` has `field`, `old_value`, `new_value`, `effect`.

## Steps

1. Read the letter or agent note and the original application.
2. If the packet requests a change, set `change_needed` to "yes". Otherwise "no" and `changes` is [].
3. For each requested change, copy `old_value` and `new_value` exactly as written, with original capitalization.
4. Pick `field` from the enum that matches the change.
5. Pick `effect` by the rule: premium increase raises cost; premium decrease lowers cost; coverage expanded means broader coverage; coverage reduced means narrower coverage; no premium change means neither.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy string values character for character, keeping capitals (for example `Harbor Supply Co`).
- When removing thousands separators, keep every digit: `233,000` becomes `233000`.
- "Change needed" means the packet asks for a change, not that the packet merely mentions a policy.

## Examples

### Example 1
Input: Letter from Harbor Supply Co requests deductible change from 500 to 1000.
Output:
{"change_needed": "yes", "changes": [{"field": "deductible", "old_value": "500", "new_value": "1000", "effect": "premium_decrease"}]}
