---
name: s0383
description: Compile electrical study data (circuit ratings and current readings) and write a JSON load study report with projected load, utilization, status and a recommendation.
---

# Electrical Study Data Report (Project 90, <= 3B Tier)

## Output Format

Reply with ONE raw JSON object. No ``` fences, no extra words.

{"project_name": "<copied>", "study_type": "existing|potential",
 "circuits": [{"circuit_id": "<copied>", "projected_amps": 0.0, "utilization_percent": 0.0, "status": "ok|watch|overloaded"}],
 "total_rated_amps": 0, "total_projected_amps": 0.0, "overloaded_count": 0,
 "recommendation": "no_action|monitor|upgrade"}

## Steps

1. project_name: copy the project or site name character for character, same capitalization (example: Northgate Pumping Station).
2. study_type: `existing` if the packet describes an existing, in-service or as-built installation. `potential` if it describes a proposed, planned or potential project.
3. Find growth percent (N% load growth). Use N.
4. For each circuit, in the order listed, copy circuit_id exactly (F-1 stays F-1).
5. peak = the LARGEST reading of that circuit (all phases/readings). Ignore the others.
6. projected_amps = peak x (100 + N) / 100, rounded to 1 decimal (0.05 and up rounds up).
7. utilization_percent = projected_amps / rated_amps x 100, rounded to 1 decimal (use the rounded projected_amps).
8. status from utilization_percent:
   - `ok`: 80.0 or less.
   - `watch`: above 80.0 up to and including 100.0. (Exactly 100.0 is watch, NOT overloaded.)
   - `overloaded`: above 100.0.
9. total_rated_amps = sum of rated_amps of all circuits (whole number; 1,200 means 1200, keep all digits).
10. total_projected_amps = sum of the circuits' projected_amps.
11. overloaded_count = number of circuits with status overloaded.
12. recommendation:
   - `upgrade` if overloaded_count is 1 or more.
   - else `monitor` if any circuit is watch.
   - else `no_action`.
13. Output every circuit once, none skipped. Run the checker if available and fix every FIX: line.

## Traps (Do Not Do These)

- Do not average the readings. Use the largest.
- Do not use the rating as the load. Rating is only the divisor.
- Do not write % signs or units inside numbers.
- Do not add keys or commentary. Do not change the case of names.
- `watch` is a loading band, not a warning about data quality.

## Example 1

Input (packet excerpt):
Load Study Data Sheet - Northgate Pumping Station (existing installation, in service)
Projected load growth: 10%
F-1 rating 200 A; readings A 150, B 162, C 158
F-2 rating 400 A; readings A 210, B 205, C 190
F-3 rating 100 A; readings A 96, B 91, C 99

Work: F-1 peak 162, x1.10 = 178.2, 178.2/200 = 89.1 -> watch.
F-2 peak 210, 231.0, 231.0/400 = 57.75 -> 57.8 -> ok.
F-3 peak 99, 108.9, 108.9/100 = 108.9 -> overloaded.
Totals: rated 700, projected 178.2+231.0+108.9 = 518.1, overloaded 1 -> upgrade.

Output:
{"project_name": "Northgate Pumping Station", "study_type": "existing", "circuits": [{"circuit_id": "F-1", "projected_amps": 178.2, "utilization_percent": 89.1, "status": "watch"}, {"circuit_id": "F-2", "projected_amps": 231.0, "utilization_percent": 57.8, "status": "ok"}, {"circuit_id": "F-3", "projected_amps": 108.9, "utilization_percent": 108.9, "status": "overloaded"}], "total_rated_amps": 700, "total_projected_amps": 518.1, "overloaded_count": 1, "recommendation": "upgrade"}

## Example 2

Input: Quillon Mill Feeder Addition, proposed installation, 5 percent growth. B-7 rated 600 A, readings 310, 295, 300.
Work: peak 310 x1.05 = 325.5; 325.5/600 = 54.25 -> 54.3 -> ok. No watch, no overloaded.

Output:
{"project_name": "Quillon Mill Feeder Addition", "study_type": "potential", "circuits": [{"circuit_id": "B-7", "projected_amps": 325.5, "utilization_percent": 54.3, "status": "ok"}], "total_rated_amps": 600, "total_projected_amps": 325.5, "overloaded_count": 0, "recommendation": "no_action"}
