---
name: s0719
description: Read an AV equipment inspection log, decide which items need a major repair, and output a JSON notification record for the supervisor.
---

# Notify Supervisor of Major Equipment Repairs (Project 90, <= 3B Tier)

You get an equipment inspection log, a repair policy line with a dollar threshold, and
the name of the supervisor. Decide which items need a MAJOR repair and give the
supervisor notification record as JSON.

## Output Format

Output ONE JSON object and nothing else. No ``` fences, no explanation.

{"supervisor": "<name>", "notify_supervisor": true, "major_count": 0, "major_cost_total": 0,
 "items": [{"equipment": "<name>", "asset_tag": "<tag>", "major_repair": false, "priority": "none"}]}

- `items` has one entry for EVERY log line, in the same order as the log.
- `priority` is exactly one of: `immediate`, `standard`, `none`.

## Steps

1. Copy the supervisor name exactly (same capitalization) into `supervisor`.
2. Find the threshold in the policy line. Remove `$` and commas, keeping every digit
   (`1,250.00` becomes `1250`; `12,000` becomes `12000`).
3. Go through the log lines one by one. For each line copy the equipment name and asset
   tag character for character. Read the fault words and the repair estimate
   (remove `$` and commas the same way).
4. Pick `priority` for the line. Use the FIRST rule that matches:
   - Rule A, `immediate`: the fault is a safety hazard. Hazard words: exposed wiring,
     burning smell, overheating, sparking. The estimate does not matter.
   - Rule B, `standard`: not a hazard, and estimate >= threshold. Equal counts!
     (estimate 500 with threshold 500 is `standard`).
   - Rule C, `none`: everything else. This includes failed or worn equipment whose
     estimate is below the threshold, and lines with no fault. Failure alone is NOT major.
5. Set `major_repair` to true when priority is `immediate` or `standard`, else false.
6. `major_count` = how many items have `major_repair` true.
7. `major_cost_total` = add the estimates of ONLY the major items (hazard items too).
   Write a plain number with no `$` or commas, at most 2 decimals. If none are major, 0.
8. `notify_supervisor` = true if `major_count` is 1 or more, else false.
9. Re-check: item count equals log line count, order matches, names copied exactly.

## Fault words (for step 4)

| Kind | Words in the log |
|---|---|
| no_fault | no fault found, passed check |
| minor_wear | worn, loose, scuffed |
| component_failure | failed, not working, dead |
| safety_hazard | exposed wiring, burning smell, overheating, sparking |

Only safety_hazard triggers Rule A. The other kinds are decided by the estimate.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any text around the JSON.
- Do not change capitalization or spelling of names and tags.
- Do not drop log lines that are not major; list them with `none`.
- Do not use `>`; the rule is `>=` (at or above the threshold).
- Do not put `$` or commas in numbers. Do not write numbers as strings.
- Do not use true/false as strings; write them without quotes.
- Do not add keys that are not shown above.

## Example 1

Input:
Eastgate Studio B - Equipment Check. Supervisor on duty: Marcus Teller
Policy: a repair is major when the estimate is $500.00 or more, or when the fault is a safety hazard.
Log:
AV-101 | Harbor Mixer Console | worn fader caps | est $120.00
AV-114 | Main Stage Projector | failed lamp driver | est $640.00
AV-120 | Rack Power Strip | burning smell at outlet | est $45.00
AV-131 | Stage Monitor Wedge | failed driver | est $499.99

Work:
- AV-101: worn, 120 < 500 -> none.
- AV-114: failed, 640 >= 500 -> standard.
- AV-120: burning smell -> immediate (cost ignored for the rule).
- AV-131: failed, 499.99 < 500 -> none.
- major_count 2; total 640 + 45 = 685.

Output:
{"supervisor": "Marcus Teller", "notify_supervisor": true, "major_count": 2, "major_cost_total": 685, "items": [{"equipment": "Harbor Mixer Console", "asset_tag": "AV-101", "major_repair": false, "priority": "none"}, {"equipment": "Main Stage Projector", "asset_tag": "AV-114", "major_repair": true, "priority": "standard"}, {"equipment": "Rack Power Strip", "asset_tag": "AV-120", "major_repair": true, "priority": "immediate"}, {"equipment": "Stage Monitor Wedge", "asset_tag": "AV-131", "major_repair": false, "priority": "none"}]}

## Example 2

Input:
Northwind Broadcast Truck - weekly inspection. Report to: Priya Okafor
Policy: major repair = estimate of $1,000.50 or above, or any safety hazard.
Log:
V-22 | Lobby LED Wall | passed check | est $0
A-7 | Wireless Mic Receiver | dead channel 2 | est $1,000.50

Output:
{"supervisor": "Priya Okafor", "notify_supervisor": true, "major_count": 1, "major_cost_total": 1000.5, "items": [{"equipment": "Lobby LED Wall", "asset_tag": "V-22", "major_repair": false, "priority": "none"}, {"equipment": "Wireless Mic Receiver", "asset_tag": "A-7", "major_repair": true, "priority": "standard"}]}

## Example 3 (nothing major)

Input:
Supervisor: Dana Whitfield. Major repair threshold $2,000.
C-3 | Camera Tripod Head | loose pan lock | est $85

Output:
{"supervisor": "Dana Whitfield", "notify_supervisor": false, "major_count": 0, "major_cost_total": 0, "items": [{"equipment": "Camera Tripod Head", "asset_tag": "C-3", "major_repair": false, "priority": "none"}]}
