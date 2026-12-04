---
name: s0369
description: Rate each security control from its performance indicator (counted / population as a percent) against its goal and escalation threshold, then tally and give an overall quality.
---

# Assess Security Control Quality from Performance Indicators (Project 90, <= 3B Tier)

Input: a security control performance review (a table or list). Each control row has an ID, a name, an indicator, a count "X of Y", a goal, and an escalation threshold.
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"controls":[{"control_id":"<ID>","rate_percent":<number>,"rating":"<rating>"}],"effective_count":<int>,"needs_improvement_count":<int>,"ineffective_count":<int>,"overall_quality":"<quality>"}

- One entry in "controls" per control row, in the SAME ORDER as the input. Never skip or add one.
- control_id: copy the ID character for character (same capitals, dashes, digits).
- rating is one of: effective, needs_improvement, ineffective.
- overall_quality is one of: strong, adequate, weak.

## Steps

1. For each control row find: counted (the X), population (the Y), the goal percent, the threshold percent.
   Remove thousands commas and keep every digit: `1,200` becomes 1200, `12,480` becomes 12480.
2. Direction comes from the goal wording:
   - "at least" / "minimum" / "higher is better" means at_least (a high rate is good).
   - "no more than" / "at most" / "ceiling" / "lower is better" means at_most (a low rate is good).
3. rate_percent = counted / population x 100, rounded to 1 decimal (5 rounds up). Write 94.0, not 94.
   Example: 188 of 200: 188 / 200 = 0.94, x 100 = 94.0.
4. Rate each control using the rounded rate from step 3:
   - at_least: rate >= goal -> effective. Else rate >= threshold -> needs_improvement. Else ineffective.
   - at_most: rate <= goal -> effective. Else rate <= threshold -> needs_improvement. Else ineffective.
   - A rate exactly equal to the goal is effective. A rate exactly equal to the threshold is needs_improvement.
   - Meaning here (not everyday meaning): "ineffective" ONLY when the rate is past the threshold. Missing the goal but staying inside the threshold is needs_improvement, not ineffective.
5. Count the ratings: effective_count, needs_improvement_count, ineffective_count. They must add up to the number of controls.
6. overall_quality:
   - weak: ineffective_count is 1 or more.
   - strong: ineffective_count is 0 AND needs_improvement_count is 0.
   - adequate: ineffective_count is 0 AND needs_improvement_count is 1 or more.
7. Check: same number of entries as rows, ids copied exactly, counts add up, JSON only.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not put the percent sign in rate_percent; write the number only.
- Do not mix up direction: for at_most a LOWER rate is better.
- Do not rate on the unrounded rate; use the 1-decimal rate.
- Do not reorder controls, and do not drop controls that look unimportant.
- Do not write "1" or "true" in quotes for numbers; counts are plain integers.

## Example 1

Input:
Harbor Supply Co - Security Control Performance Review, Q2 2025
ID | Control | Indicator | Counted of Population | Goal | Escalate
AC-2 | Privileged account review | Accounts reviewed on time | 188 of 200 | at least 95% | below 85%
VM-1 | Patch management | Critical patches missed past SLA | 54 of 1,200 | no more than 3% | above 6%
LG-4 | Log collection | Sources forwarding logs | 1,462 of 1,490 | at least 97% | below 90%
IR-3 | Phishing response | Reports not triaged within 24h | 9 of 40 | no more than 10% | above 20%

Work:
- AC-2: at_least, 94.0. Below goal 95, not below 85 -> needs_improvement.
- VM-1: at_most, 54/1200 = 4.5. Above goal 3, not above 6 -> needs_improvement.
- LG-4: at_least, 1462/1490 = 98.1. At or above 97 -> effective.
- IR-3: at_most, 9/40 = 22.5. Above 20 -> ineffective.
- Counts 1 / 2 / 1. One ineffective -> weak.

Output:
{"controls":[{"control_id":"AC-2","rate_percent":94.0,"rating":"needs_improvement"},{"control_id":"VM-1","rate_percent":4.5,"rating":"needs_improvement"},{"control_id":"LG-4","rate_percent":98.1,"rating":"effective"},{"control_id":"IR-3","rate_percent":22.5,"rating":"ineffective"}],"effective_count":1,"needs_improvement_count":2,"ineffective_count":1,"overall_quality":"weak"}

## Example 2 (boundary values)

Input:
Quillon Depot controls scorecard
NET-7 | Firewall rules with no owner | 12 of 240 | no more than 5% | above 10%
BK-1 | Backup restore tests passed | 38 of 40 | at least 95% | below 80%

Work: NET-7: 12/240 = 5.0, equals goal -> effective. BK-1: 38/40 = 95.0, equals goal -> effective. No weak ones -> strong.

Output:
{"controls":[{"control_id":"NET-7","rate_percent":5.0,"rating":"effective"},{"control_id":"BK-1","rate_percent":95.0,"rating":"effective"}],"effective_count":2,"needs_improvement_count":0,"ineffective_count":0,"overall_quality":"strong"}
