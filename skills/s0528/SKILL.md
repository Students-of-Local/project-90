---
name: s0528
description: Turn a research results packet into a results table, a fact sheet, and a short report summary as a JSON object.
---

# Research Results Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: `title`, `table`, `fact_sheet`, `report_summary`. No markdown fences, no extra prose.

- `title`: copy the study title exactly as written.
- `table`: one row per group, in input order. Each row has `group` (copied exactly), `n` (integer), `mean` (number).
- `fact_sheet`: `sample_size` (the total of all `n` values, an integer), `highest_group` (the group name with the largest mean, copied exactly), `finding` (`difference_found` if the largest and smallest means differ, otherwise `no_difference`).
- `report_summary`: always the fixed sentence `Group means were compared on the outcome measure.`

## Steps

1. Read the study title and copy it character for character, keeping capitalization.
2. List each group in input order. Copy each group name exactly.
3. Copy each `n` as an integer and each `mean` as a number.
4. Add all `n` values to get `sample_size`. Do not drop any digit.
5. Find the group with the largest mean. Copy its name exactly into `highest_group`.
6. Set `finding` to `difference_found` when the largest mean is greater than the smallest mean, otherwise `no_difference`.
7. Write `report_summary` as the fixed sentence.

## Traps (Do Not Do These)

- Do not change capitalization of group names or the title.
- Do not drop groups or reorder them.
- Do not write numbers with thousands separators; `1,200` becomes `1200`.
- Do not put `"n"` values as strings.

## Examples

### Example 1
Input:
Study: Commute Time and Well-Being Pilot
Rail Commuters: n=48, mean=6.4
Bus Commuters: n=52, mean=5.1

Output:
{"title": "Commute Time and Well-Being Pilot", "table": [{"group": "Rail Commuters", "n": 48, "mean": 6.4}, {"group": "Bus Commuters", "n": 52, "mean": 5.1}], "fact_sheet": {"sample_size": 100, "highest_group": "Rail Commuters", "finding": "difference_found"}, "report_summary": "Group means were compared on the outcome measure."}
