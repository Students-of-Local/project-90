---
name: s0719
description: Read an A/V equipment repair log and policy, decide per asset whether the supervisor must be notified of a major repair, and output strict JSON.
---

# Notify Supervisor of Major Repairs (Project 90, <= 3B Tier)

Input: a repair log / shift report for audio-video equipment. It contains a policy
line (a dollar threshold) and one row per asset with an asset tag, a status and a
repair estimate. Output: one JSON object. No prose, no markdown fences.

## Output Format

{"notifications": [{"asset_id": "<tag>", "action": "notify_supervisor"}, {"asset_id": "<tag>", "action": "log_only"}], "notify_count": <integer>}

- One entry per asset row, in the same order as the log.
- asset_id: copy the tag exactly as written.
- action: only `notify_supervisor` or `log_only`.
- notify_count: a JSON integer (no quotes) = how many entries are `notify_supervisor`.

## Steps

1. Find the policy threshold N: the dollar amount at or above which a repair is major.
2. Go through the asset rows one by one, in order. For each row write down:
   - the asset tag,
   - the status (in service / degraded / out of service),
   - the repair estimate (the dollar estimate for the repair, not the purchase price or replacement value).
3. Decide the action:
   - estimate >= N  -> `notify_supervisor` (exactly equal to N counts).
   - status is out of service -> `notify_supervisor` (even if the estimate is small).
   - otherwise -> `log_only` (a degraded or in-service unit under N is `log_only`).
4. Count the `notify_supervisor` entries and write that as notify_count.
5. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add any explanation.
- Do not skip rows or reorder them. Do not add assets that are not in the log.
- Do not treat "degraded" alone as major.
- Do not use "below N" for an estimate equal to N: equal means notify.
- Do not write numbers as strings: notify_count is 3, not "3".
- Do not change asset tags (keep dashes, letters, digits).

## Example

Input:
EQUIPMENT REPAIR LOG - Studio B, week 14
Policy: any repair estimated at 2500 dollars or more, and any unit that is out of service, must be reported to the supervisor.
AV-1042 | Camera CCU | Status: degraded | Repair estimate: 1800
AV-2210 | Audio mixer | Status: out of service | Repair estimate: 600
AV-3317 | Video switcher | Status: in service | Repair estimate: 2500
AV-4408 | Projector | Status: degraded | Repair estimate: 3200
AV-5521 | Headset | Status: in service | Repair estimate: 90

Reasoning: N = 2500.
AV-1042 degraded, 1800 < 2500 -> log_only.
AV-2210 out of service -> notify_supervisor.
AV-3317 2500 = N -> notify_supervisor.
AV-4408 3200 >= 2500 -> notify_supervisor.
AV-5521 90 -> log_only.
Count = 3.

Output:
{"notifications": [{"asset_id": "AV-1042", "action": "log_only"}, {"asset_id": "AV-2210", "action": "notify_supervisor"}, {"asset_id": "AV-3317", "action": "notify_supervisor"}, {"asset_id": "AV-4408", "action": "notify_supervisor"}, {"asset_id": "AV-5521", "action": "log_only"}], "notify_count": 3}
