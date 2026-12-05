---
name: s0369
description: Rate each security control from its performance indicator (result vs target vs red line) and output a JSON scorecard with counts and an overall grade.
---

# Security Control Quality Scorecard (Project 90, <= 3B Tier)

Input: a control performance report. Each control has ONE indicator with a
measured result, a target, and a red line. Rows may be a table (pipes, tabs,
columns) or sentences/lines. Output: ONE JSON object, nothing else.

## Output Format

Raw JSON only. No ``` fences, no explanation, no text before or after.

{"controls":[{"control_id":"<id>","rating":"<rating>"}],"effective_count":N,"needs_improvement_count":N,"ineffective_count":N,"overall_quality":"<grade>"}

- One entry in "controls" per control row, in the SAME ORDER as the input. Never skip, merge or reorder.
- control_id: copy the ID character for character (same letters, case, dash, digits). Example `AC-02`, not `ac02`.
- The three counts are whole numbers (no quotes, no decimals).

## Steps

1. For each control row find five things:
   - the ID (like `AC-02`, `NW-11`)
   - the direction: HIGHER is good if the target says `at least`, `>=`, `min`, `minimum`, `higher is better`. LOWER is good if it says `at most`, `<=`, `max`, `maximum`, `no more than`, `lower is better`.
   - measured = the result for the period (the "Result", "Actual", "Measured", "Current" number)
   - target = the number after the direction words
   - red line = the second limit, labelled `red line`, `critical`, `escalate`, `escalation`, `alert`, `fail below`, `fail above`, `breach`. It is on the worse side of the target.
2. Remove units (`%`, `hours`, `days`) and thousands commas: `1,240` becomes `1240`, `12,500` becomes `12500`. Compare numbers as numbers (`96.5` is bigger than `95`; `9` is smaller than `48`).
3. Rate the row with EXACTLY these rules. Equal counts as passing.

   HIGHER is good:
   - measured >= target -> `effective`
   - else measured >= red line -> `needs_improvement`
   - else (measured < red line) -> `ineffective`

   LOWER is good:
   - measured <= target -> `effective`
   - else measured <= red line -> `needs_improvement`
   - else (measured > red line) -> `ineffective`

   Word meanings (they are only labels for these rules):
   - `effective` = the result reached the target (equal to target is effective).
   - `needs_improvement` = the result missed the target but did not pass the red line (equal to the red line is still needs_improvement).
   - `ineffective` = the result is past the red line (strictly worse than it).

4. Count the ratings: effective_count, needs_improvement_count, ineffective_count. The three counts add up to the number of rows.
5. overall_quality:
   - `weak` if ineffective_count is 1 or more
   - else `adequate` if needs_improvement_count is 1 or more
   - else `strong` (every control effective)
   These are only labels for these rules.
6. Write the JSON. Re-check: row count, order, IDs copied exactly, counts add up.

## Traps (Do Not Do These)

- Do not judge by "bigger is better" for every row. Check the direction for EACH row; patch time, open findings and false-positive rates are usually lower-is-good.
- Do not use the target as the red line or the red line as the target.
- Do not treat equal as a miss: result 90 with `at least 90` is effective.
- Do not drop a digit when removing commas (`2,000` is `2000`).
- Do not change the ID or add the control name to it.
- Do not add fields such as names, notes, percentages or summaries.
- Ignore headings, dates, owners, notes and totals lines that are not a control row.

## Examples

### Example 1 (table)
Input:
Control Effectiveness Report - Q3 Review
| ID | Control | Indicator | Result | Target | Red line |
| AC-02 | Privileged Access Review | Accounts reviewed on time (%) | 96.5 | at least 95 | below 85 |
| PM-07 | Patch Deployment | Critical patch time (hours) | 60 | at most 48 | above 72 |
| IR-04 | Incident Response Drill | Drills passed this year (count) | 1 | at least 4 | below 2 |

Work: AC-02 higher good, 96.5 >= 95 -> effective. PM-07 lower good, 60 > 48 but 60 <= 72 -> needs_improvement. IR-04 higher good, 1 < 4 and 1 < 2 -> ineffective. One of each -> weak.

Output:
{"controls":[{"control_id":"AC-02","rating":"effective"},{"control_id":"PM-07","rating":"needs_improvement"},{"control_id":"IR-04","rating":"ineffective"}],"effective_count":1,"needs_improvement_count":1,"ineffective_count":1,"overall_quality":"weak"}

### Example 2 (lines, commas, equal values)
Input:
Harbor Supply Co - security control KPIs, January
NW-11 Firewall Rule Audit: stale rules measured 1,240 rules; target <= 1,500; escalate above 2,000.
EN-03 Disk Encryption: endpoint coverage 91.0%, target >= 98%, critical below 90%.
LG-09 Log Retention: retained 90 days, minimum 90 days, red line 60 days.

Work: NW-11 lower good, 1240 <= 1500 -> effective. EN-03 higher good, 91.0 < 98 but 91.0 >= 90 -> needs_improvement. LG-09 higher good, 90 >= 90 -> effective. No ineffective, one needs_improvement -> adequate.

Output:
{"controls":[{"control_id":"NW-11","rating":"effective"},{"control_id":"EN-03","rating":"needs_improvement"},{"control_id":"LG-09","rating":"effective"}],"effective_count":2,"needs_improvement_count":1,"ineffective_count":0,"overall_quality":"adequate"}
