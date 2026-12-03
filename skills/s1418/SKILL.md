---
name: s1418
description: Record the details of each machine malfunction in a shift log as a structured record.
---

# Record Details of Machine Malfunctions (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"malfunctions": [{"machine_id": "...", "date": "YYYY-MM-DD", "time": "YYYY-MM-DDTHH:MM:SSZ", "malfunction_type": "...", "description": "...", "action_taken": "...", "downtime_minutes": 0}]}

## Steps

1. Find every malfunction in the input. One entry per malfunction.
2. Copy machine_id exactly as written, with original capitalization.
3. Write date as YYYY-MM-DD and time as an ISO UTC timestamp ending in Z.
4. Choose malfunction_type by its exact rule:
   - jam: the machine jammed or was blocked.
   - temperature_fault: a temperature problem (overheat, thermocouple).
   - pressure_fault: a pressure problem, high or low.
   - motor_fault: a drive, motor or belt problem.
   - spinneret_clog: the spinneret was clogged or plugged.
   - other: anything else. Note: "other" applies only when none of the above fits.
5. Copy description and action_taken as written.
6. downtime_minutes: a whole number of minutes. Convert hours to minutes. Remove thousands separators but keep every digit: 1,200 becomes 1200.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent malfunctions or fields not in the input.
- Do not drop digits when removing commas.
- Do not change the capitalization of machine_id.

## Examples

### Example 1
Input: Line 4 Extruder stopped 2026-03-14 at 09:30 UTC. Spinneret plate partially clogged; cleaned with solvent. Down 45 minutes.
Output: {"malfunctions": [{"machine_id": "Line 4 Extruder", "date": "2026-03-14", "time": "2026-03-14T09:30:00Z", "malfunction_type": "spinneret_clog", "description": "Spinneret plate partially clogged", "action_taken": "cleaned with solvent", "downtime_minutes": 45}]}
