---
name: s0369
description: Rate each security control from a performance-indicator scorecard (effective / needs_improvement / ineffective), count the ratings and give an overall posture, as strict JSON.
---

# Security Control Quality Assessment (Project 90, <= 3B Tier)

Input: a scorecard (table or list) with one row per security control. Each row has an
id, a name, an indicator, a rule (higher or lower is better), a target, a critical
limit and a measured value.
Output: ONE JSON object. No ``` fences. No extra words.

## Output Format

{"controls":[{"control_id":"AC-2","rating":"effective"}],"effective_count":0,"needs_improvement_count":0,"ineffective_count":0,"overall":"adequate"}

- `controls` has one entry per scorecard row, in the same order as the scorecard.
- `control_id`: copy character for character (capitals, dash, digits).
- `rating`: only `effective`, `needs_improvement` or `ineffective`.
- `overall`: only `strong`, `adequate` or `weak`.

## Steps

1. For each row write down: id, direction, target, critical limit, measured.
   - Direction is HIGHER if the row says: higher is better, at least, minimum, min, >=.
   - Direction is LOWER if the row says: lower is better, at most, maximum, max, <=.
   - Numbers: drop %, units and thousands commas. Keep every digit: `1,200` becomes `1200`.
2. Rate each row with these exact rules.
   HIGHER rows:
   - measured >= target -> `effective`
   - else measured >= critical limit -> `needs_improvement`
   - else -> `ineffective`
   LOWER rows:
   - measured <= target -> `effective`
   - else measured <= critical limit -> `needs_improvement`
   - else -> `ineffective`
3. Equal counts as meeting. Example: HIGHER, target 95, measured 95 -> `effective`.
4. Count the ratings: effective_count, needs_improvement_count, ineffective_count.
   The three counts must add up to the number of rows.
5. Total = number of rows. Pick `overall` in this order:
   - if ineffective_count * 3 >= total -> `weak`
   - else if ineffective_count is 0 AND effective_count * 4 >= total * 3 -> `strong`
   - else -> `adequate`
6. Check: same row order, ids copied exactly, counts match your ratings.

## Traps (Do Not Do These)

- `needs_improvement` does not mean "bad": it means target missed but critical limit still met.
- For LOWER rows a smaller measured value is better. Do not reverse the comparison.
- Compare with the critical limit only when the target is missed.
- Do not reorder, skip or merge rows. Do not invent ids.
- Do not wrap the output in ``` fences. Do not add fields.

## Example

Input:
Scorecard Q3 - Harbor Supply Co
ID | Control | Indicator | Rule | Target | Critical limit | Measured
AC-2 | Account Review | Stale accounts % | lower is better | 2 | 5 | 1.8
PM-1 | Patch Management | Critical patches within 14 days % | higher is better | 95 | 85 | 91
IR-4 | Incident Response | Mean hours to contain | lower is better | 4 | 8 | 9.5

Work:
- AC-2 LOWER: 1.8 <= 2 -> effective
- PM-1 HIGHER: 91 < 95, but 91 >= 85 -> needs_improvement
- IR-4 LOWER: 9.5 > 4 and 9.5 > 8 -> ineffective
- counts 1, 1, 1; total 3; ineffective 1 * 3 = 3 >= 3 -> weak

Output:
{"controls":[{"control_id":"AC-2","rating":"effective"},{"control_id":"PM-1","rating":"needs_improvement"},{"control_id":"IR-4","rating":"ineffective"}],"effective_count":1,"needs_improvement_count":1,"ineffective_count":1,"overall":"weak"}

## Second example (strong)

Input rows: BK-3 higher target 98 limit 90 measured 98; EP-7 higher target 99 limit 95 measured 99.4;
EN-2 Disk Encryption lower target 1 limit 3 measured 0.
Output:
{"controls":[{"control_id":"BK-3","rating":"effective"},{"control_id":"EP-7","rating":"effective"},{"control_id":"EN-2","rating":"effective"}],"effective_count":3,"needs_improvement_count":0,"ineffective_count":0,"overall":"strong"}
