---
name: s0719
description: Read an AV repair log plus the major-repair policy and mark which items need a supervisor notice, with a reason and a count.
---

# Notify Supervisor of Major Repairs (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after.

{"supervisor": "<name>", "items": [{"equipment": "<name>", "notify": "yes", "reason": "cost_over_threshold"}], "notify_count": 1}

Keys, exactly: `supervisor`, `items`, `notify_count`. Each item has exactly: `equipment`, `notify`, `reason`.

## Steps

1. Find the supervisor name in the policy or notify line. Copy it character for character, without title words (`Dana Whitlock`, not `Supervisor Dana Whitlock`).
2. Find the policy threshold: the dollar amount at or above which a repair is major. Write it as plain digits: `$3,000` becomes `3000`; `$12,500` becomes `12500` (keep every digit).
3. Go through the log rows from top to bottom. Make ONE output item per row, in the same order. Never skip, merge, sort or add rows. Ignore header lines, totals and notes lines.
4. For each row copy the equipment name character for character, keeping capitals and the model or tag (`Studio B Mixing Console SSL-9`).
5. Read the row's estimated repair cost as plain digits (remove `$` and commas: `2,450` becomes `2450`).
6. Decide two yes/no questions:
   - COST: is the estimate greater than or EQUAL to the threshold? Equal counts as yes. Example: 3000 vs threshold 3000 is yes; 2999 is no.
   - HAZARD: does the row mention smoking, burning smell, sparking, exposed wiring, or safety hazard? Only these words make HAZARD yes.
7. Set `reason` with this table:
   - COST yes and HAZARD yes: `both`
   - COST yes, HAZARD no: `cost_over_threshold`
   - COST no, HAZARD yes: `safety_hazard`
   - COST no, HAZARD no: `none`
8. Set `notify`: `no` when reason is `none`, otherwise `yes`.
9. `notify_count` = how many items have notify `yes` (a number, not text).
10. Re-check: item count equals row count; order matches the log; names copied exactly.

## Traps (Do Not Do These)

- Words like failed, dead, degraded, intermittent, cosmetic do NOT make a repair major. A failed unit that costs less than the threshold is `none`. (Everyday meaning would say a dead unit is major; here only cost or hazard counts.)
- A cheap hazard row (for example estimate 350, exposed wiring) still gets notify `yes`, reason `safety_hazard`.
- Do not compare against a total or a budget; compare each row's own estimate.
- If a row has two numbers (a part number and a cost), the cost is the one in the estimate / USD / `$` column. Model numbers like `SSL-9` stay in the name.
- Do not write `$`, commas or quotes around numbers. `notify_count` is a number.
- Do not translate names or fix spelling. Do not add comments or extra keys.

## Examples

### Example 1
Input:
HARBOR THEATER AV SHOP - REPAIR LOG, week 14
Policy: a repair is MAJOR when the estimate is $3,000 or more, or the unit is a safety hazard. Notify Supervisor Dana Whitlock of every major repair.

| Item | Fault reported | Est. repair (USD) |
| Studio B Mixing Console SSL-9 | no output on bus 3 | 4,200 |
| Cam 3 Tripod Head | scuffed casing | 90 |
| Rack 2 Power Amp PA-40 | burning smell at rear | 350 |
| Lobby Projector HP-7 | intermittent image, dead pixel | 3,000 |
| Lav Mic Kit 12 | dead receiver | 240 |

Output:
{"supervisor": "Dana Whitlock", "items": [{"equipment": "Studio B Mixing Console SSL-9", "notify": "yes", "reason": "cost_over_threshold"}, {"equipment": "Cam 3 Tripod Head", "notify": "no", "reason": "none"}, {"equipment": "Rack 2 Power Amp PA-40", "notify": "yes", "reason": "safety_hazard"}, {"equipment": "Lobby Projector HP-7", "notify": "yes", "reason": "cost_over_threshold"}, {"equipment": "Lav Mic Kit 12", "notify": "no", "reason": "none"}], "notify_count": 3}

Why: row 1 is 4200 >= 3000. Row 2 is cheap and not a hazard. Row 3 is a hazard. Row 4 is exactly 3000, so it counts. Row 5 is dead but only 240, so none.

### Example 2
Input:
Notify: Marcus Delgado (Chief Engineer). Major repair = estimate of 1500 USD or above, or any safety hazard.
Fault tickets:
#41 Harbor Stage Projector HP-7 - sparking at lamp housing, quote $2,100
#42 Lav Mic Kit 12 - failed, quote $240

Output:
{"supervisor": "Marcus Delgado", "items": [{"equipment": "Harbor Stage Projector HP-7", "notify": "yes", "reason": "both"}, {"equipment": "Lav Mic Kit 12", "notify": "no", "reason": "none"}], "notify_count": 1}
