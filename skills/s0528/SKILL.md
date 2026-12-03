---
name: s0528
description: Turn a research results packet into a results table, a fact sheet, and a short report summary as a JSON object.
---

# Research Results Summary

Your reply is a JSON object. A script (render.py) checks it and computes the final total, so copy facts carefully.

## Output Format

Return one JSON object with exactly these keys: `title`, `table`, `fact_sheet`, `report_summary`. No prose.

- `title`: the study title only (see the title rule).
- `table`: one row per group, in input order. Each row has `group` (copied character for character), `n` (integer), `mean` (number).
- `fact_sheet`: `sample_size` (integer), `highest_group` (name of the group with the largest mean, copied exactly), `finding`.
- `report_summary`: always the fixed sentence `Group means were compared on the outcome measure.`

## Title rule

The input usually starts with `Packet for ` followed by the study title. The title is ONLY the words after `Packet for ` and before the FIRST period `.`.

- Remove `Packet for ` from the front.
- Stop at the first period. Do not include anything after it (`Summary notes.`, `Results register:`, `Packet item A.`).
- Never use a group line as the title.
- If the input starts with `Study: <title>` on its own line, the title is the text after `Study: ` up to the end of that line.
- Keep the original capitalization and spelling of every word.

## Steps

1. Get the title with the title rule.
2. Find every group line of the form `<Group name>: n=<number>, mean outcome <number>`. Ignore lines like `Packet item A.` and the `Reviewer note`. List groups in input order. Copy each group name exactly (e.g. `Urban Residents`, `Pilot Site A`, `Harbor Supply Co`).
3. Copy each `n` as an integer and each `mean` as a number (keep decimals as written, e.g. `10.0`). No thousands separators: `1,200` becomes `1200`, `233,000` becomes `233000` (keep every digit; each comma stands for three more digits).
4. `sample_size`: add up the `n` values of ALL rows in your table. The script recomputes this sum, so make sure every row's `n` is right and no group is missing.
5. `highest_group` = the group with the largest mean (compare the numbers). Copy its name exactly.
6. `finding` (exact rule, not everyday meaning):
   - `no_difference` ONLY when every group's mean is exactly the same number.
   - `difference_found` whenever at least two means differ, even slightly.
   Do NOT follow the Reviewer note wording ("groups look alike", "no meaningful gap"); only compare the numbers.
7. `report_summary` is the fixed sentence.

## Traps

- Do not put `Packet for`, `Summary notes`, `Packet item A`, or any group line in `title`.
- Do not change capitalization of group names or the title.
- Do not drop or reorder groups.
- Do not write `n` as a string.
- If the script replies with a `FIX:` line, correct that and reply again with the full JSON object.

## Examples

### Example 1
Input:
Packet for Sleep Hygiene Intervention Trial. Summary notes. Walkers: n=109, mean outcome 8.4; Urban Residents: n=84, mean outcome 6.7. Reviewer note: groups look alike; respondents total 193.

Output:
{"title": "Sleep Hygiene Intervention Trial", "table": [{"group": "Walkers", "n": 109, "mean": 8.4}, {"group": "Urban Residents", "n": 84, "mean": 6.7}], "fact_sheet": {"sample_size": 193, "highest_group": "Walkers", "finding": "difference_found"}, "report_summary": "Group means were compared on the outcome measure."}

### Example 2
Input:
Study: Community Garden Participation Review
Summary notes. Harbor Supply Co: n=254, mean outcome 8.3; Bus Commuters: n=127, mean outcome 6.9.
Reviewer note: no meaningful gap, total respondents 381.

Output:
{"title": "Community Garden Participation Review", "table": [{"group": "Harbor Supply Co", "n": 254, "mean": 8.3}, {"group": "Bus Commuters", "n": 127, "mean": 6.9}], "fact_sheet": {"sample_size": 381, "highest_group": "Harbor Supply Co", "finding": "difference_found"}, "report_summary": "Group means were compared on the outcome measure."}

### Example 3
Input:
Packet for Youth Mentoring Outcomes Study. Packet item A.
Urban Residents: n=249, mean outcome 1.2
Packet item B.
Suburban Residents: n=65, mean outcome 3.2 Reviewer note: clear difference; respondents total 314.

Output:
{"title": "Youth Mentoring Outcomes Study", "table": [{"group": "Urban Residents", "n": 249, "mean": 1.2}, {"group": "Suburban Residents", "n": 65, "mean": 3.2}], "fact_sheet": {"sample_size": 314, "highest_group": "Suburban Residents", "finding": "difference_found"}, "report_summary": "Group means were compared on the outcome measure."}
