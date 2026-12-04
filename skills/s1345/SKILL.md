---
name: s1345
description: Produce a structured project status and progress report (identifier, site, date, percent complete, item counts, status, next milestone) from a radio/cellular tower project work log.
---

# Project Status and Progress Report (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, no markdown fences, no prose:

{"project_id": "...", "site": "...", "report_date": "YYYY-MM-DD", "percent_complete": 0.0, "completed_items": 0, "open_items": 0, "status": "on_track|at_risk|delayed", "next_milestone": "YYYY-MM-DD"}

## Steps

1. Find the project identifier (the project code). Copy it exactly, with original capitalization.
2. Find the site location label. Copy it exactly, original capitalization, no added words.
3. Find the status date. Write it as YYYY-MM-DD.
4. Count work items: `total`, `completed` (items marked complete), `open` (items still open). `completed` + `open` must equal `total`.
5. percent_complete = completed / total * 100, rounded to 1 decimal place. Write it as a plain number (no % sign).
6. Choose status by the rule below. Use the enum value, not the label text.
7. Find the next milestone date. Write it as YYYY-MM-DD.

## Status rule (exact)

- `on_track`: the source says on track, on schedule or green.
- `at_risk`: the source says at risk, amber or watch.
- `delayed`: the source says delayed, behind, red or overdue.
- If several apply, use the most severe: delayed > at_risk > on_track.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences. Do not add prose.
- Copy strings character for character, keeping original capitalization.
- Remove thousands separators but keep every digit: `1,204` becomes `1204`.
- Dates must be YYYY-MM-DD. Do not write month names.
- Percent is a plain number: `62.5`, not `62.5%`.
- Do not invent fields. Do not output `completed` or `open` as strings.

## Examples

### Example 1
Input: Project PRJ-1032 (Cedar Ridge), Ridgeline County Sector 4. Status date 10 February 2026. 14 items, 9 complete, 5 open. Status: at risk. Next milestone 2 March 2026.
Output:
{"project_id": "PRJ-1032", "site": "Ridgeline County Sector 4", "report_date": "2026-02-10", "percent_complete": 64.3, "completed_items": 9, "open_items": 5, "status": "at_risk", "next_milestone": "2026-03-02"}

### Example 2
Input: Project PRJ-2207 (Harbor Supply Co yard). Status date 2026-01-05. 8 items, 8 complete, 0 open. On schedule. Next milestone 2026-01-20.
Output:
{"project_id": "PRJ-2207", "site": "Harbor Supply Co yard", "report_date": "2026-01-05", "percent_complete": 100.0, "completed_items": 8, "open_items": 0, "status": "on_track", "next_milestone": "2026-01-20"}

### Example 3
Input: Project PRJ-3390 (Westfield mast 12). Status date 14 March 2026. 1,204 meters of cable pulled counts as work; 20 items total, 3 complete, 17 open. Behind schedule. Next milestone 1 April 2026.
Output:
{"project_id": "PRJ-3390", "site": "Westfield mast 12", "report_date": "2026-03-14", "percent_complete": 15.0, "completed_items": 3, "open_items": 17, "status": "delayed", "next_milestone": "2026-04-01"}
