---
name: s0383
description: Turn a feeder metering log for an existing or potential electrical study into one JSON study report (peak load, percent of rating, status, recommendation).
---

# Feeder Loading Study Report (Project 90, <= 3B Tier)

You get a metering log from an electrical engineering study. Compile the numbers and write the report as ONE JSON object.

## Output Format

Raw JSON only. No ``` fences, no words before or after. Exactly these keys:

{"project_name": "...", "study_type": "existing", "feeders": [{"feeder_id": "...", "rated_a": 0, "peak_reading_a": 0, "projected_peak_a": 0, "loading_percent": 0.0, "status": "normal"}], "watch_count": 0, "overloaded_count": 0, "max_loading_percent": 0.0, "recommendation": "no_action"}

## Steps

1. project_name: copy the project name character for character (keep capital letters, spaces, hyphens). Do not add the word "Project:".
2. study_type (exactly one word):
   - "existing" if the study is of the existing / as-built / current system.
   - "potential" if the study is of a potential / proposed project or expansion.
3. feeders: one object per log row, in the same order as the log. For each row:
   - feeder_id: copy the first-column name exactly (`F-101`, `MCC North`, `Panel B`).
   - rated_a: the Rating number, digits only.
   - peak_reading_a: the LARGEST of the three readings (06:00, 13:00, 19:00).
   - projected_peak_a: if study_type is "existing", the same as peak_reading_a (ignore the New load column). If "potential", peak_reading_a + the New load number of that row.
   - loading_percent: projected_peak_a * 100 / rated_a, rounded to 1 decimal (a 5 in the next digit rounds up). Always write one decimal, like 80.0.
   - status, by the loading_percent you just wrote:
     - "normal": below 80.0.
     - "watch": 80.0 up to and INCLUDING 100.0. (A feeder at exactly 100.0 is "watch", not "overloaded".)
     - "overloaded": above 100.0.
4. watch_count: how many feeders have status "watch".
5. overloaded_count: how many feeders have status "overloaded".
6. max_loading_percent: the largest loading_percent among the feeders.
7. recommendation:
   - "upgrade_required" if overloaded_count is 1 or more.
   - otherwise "monitor" if watch_count is 1 or more.
   - otherwise "no_action".

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not use the average of the readings; use the largest.
- Do not add the New load number in an existing-system study.
- Do not drop, sort or rename feeders; keep log order.
- Do not put units or % signs in numbers. loading_percent is a plain number.
- Do not use any status or recommendation word other than the ones above.
- Numbers with commas: remove the comma and keep every digit (`1,200` becomes 1200).

## Examples

### Example 1 (existing system)
Input:
LARKFIELD SUBSTATION - FEEDER LOADING STUDY
Scope: existing system (as-built), no new load
Project: Larkfield Substation Upgrade
Feeder | Rating (A) | 06:00 | 13:00 | 19:00 | New load (A)
F-101 | 400 | 312 | 340 | 338 | 0
F-102 | 300 | 181 | 198 | 190 | 0
F-103 | 250 | 180 | 205 | 262 | 0

Work: F-101 peak 340, 340*100/400 = 85.0 watch. F-102 peak 198, 66.0 normal. F-103 peak 262, 104.8 overloaded.

Output:
{"project_name": "Larkfield Substation Upgrade", "study_type": "existing", "feeders": [{"feeder_id": "F-101", "rated_a": 400, "peak_reading_a": 340, "projected_peak_a": 340, "loading_percent": 85.0, "status": "watch"}, {"feeder_id": "F-102", "rated_a": 300, "peak_reading_a": 198, "projected_peak_a": 198, "loading_percent": 66.0, "status": "normal"}, {"feeder_id": "F-103", "rated_a": 250, "peak_reading_a": 262, "projected_peak_a": 262, "loading_percent": 104.8, "status": "overloaded"}], "watch_count": 1, "overloaded_count": 1, "max_loading_percent": 104.8, "recommendation": "upgrade_required"}

### Example 2 (potential project)
Input:
Harbor Supply Co Warehouse Expansion - proposed project load check
MCC North, rated 200 A: readings 96 / 120 / 110 A, new load 40 A
Panel B, rated 125 A: readings 60 / 70 / 65 A, new load 20 A

Work: MCC North peak 120, projected 120+40 = 160, 160*100/200 = 80.0 watch. Panel B peak 70, projected 90, 72.0 normal.

Output:
{"project_name": "Harbor Supply Co Warehouse Expansion", "study_type": "potential", "feeders": [{"feeder_id": "MCC North", "rated_a": 200, "peak_reading_a": 120, "projected_peak_a": 160, "loading_percent": 80.0, "status": "watch"}, {"feeder_id": "Panel B", "rated_a": 125, "peak_reading_a": 70, "projected_peak_a": 90, "loading_percent": 72.0, "status": "normal"}], "watch_count": 1, "overloaded_count": 0, "max_loading_percent": 80.0, "recommendation": "monitor"}
