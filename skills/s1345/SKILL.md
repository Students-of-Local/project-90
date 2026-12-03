---
name: s1345
description: Produce a structured project status report from a radio/cellular/tower installation work log.
---

# Project Status Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"project_name": "...", "site_id": "...", "phase": "...", "percent_complete": 0, "open_items": 0, "next_milestone_date": "YYYY-MM-DD"}

No markdown fences. No extra prose.

## Steps

1. Copy the project name exactly as written in the log header. Keep original capitalization.
2. Copy the site identifier exactly as written.
3. Choose the phase by its exact cue: `planning` (planning or design phase), `site_survey` (site survey or survey complete), `installation` (installation or install in progress), `testing` (testing or commissioning), `closeout` (closeout or handover). Use the most advanced phase mentioned as current.
4. percent_complete is the overall completion number as a plain number (62% becomes 62). Do not add the percent sign.
5. open_items is the count of items listed as open or pending. Write it as an integer.
6. next_milestone_date: copy the next milestone date and write it as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of the project name or site id.
- Do not write percent_complete as a string.
- Do not invent fields.

## Examples

### Example 1
Input:
Project: Ridgeline Cell Upgrade. Site RL-0412. Install in progress. Overall 62% complete. 4 items still open. Next milestone 2026-04-18.
Output:
{"project_name": "Ridgeline Cell Upgrade", "site_id": "RL-0412", "phase": "installation", "percent_complete": 62, "open_items": 4, "next_milestone_date": "2026-04-18"}

### Example 2
Input:
Project: Harbor Supply Co Tower Refit. Site HS-0097. Testing and commissioning underway. 35% complete. 0 open items. Next milestone 2026-06-02.
Output:
{"project_name": "Harbor Supply Co Tower Refit", "site_id": "HS-0097", "phase": "testing", "percent_complete": 35, "open_items": 0, "next_milestone_date": "2026-06-02"}
