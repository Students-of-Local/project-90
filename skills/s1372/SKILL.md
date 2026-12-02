---
name: s1372
description: Read a plating production schedule and produce one setup record per scheduled run, copying run facts exactly and classifying each setup.
---

# Plating Machine Setup From Production Schedule (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object. No markdown fences. No prose.

{"schedule_id": "<schedule id>", "setups": [{"run_id": "...", "machine": "...", "process": "...", "bath_chemistry": "...", "rack_type": "...", "current_amps": 0.0, "duration_min": 0, "setup_summary": "..."}]}

## Steps

1. Copy schedule_id exactly, with original capitalization.
2. For each run in the schedule, in schedule order, create one entry in setups.
3. Copy run_id, machine, bath_chemistry, rack_type EXACTLY, with original capitalization and spacing.
4. process: map the process named in the run to one of zinc_plate, nickel_plate, chrome_plate, anodize. Zinc -> zinc_plate. Nickel -> nickel_plate. Chrome or chromium -> chrome_plate. Anodize or anodise -> anodize.
5. current_amps: copy the number exactly as written (a decimal number, not a string).
6. duration_min: copy the integer exactly as written.
7. setup_summary:
   - "high_current_long_cycle_setup" if current_amps >= 100 AND duration_min >= 45.
   - "high_current_setup" if current_amps >= 100 and duration_min < 45.
   - "long_cycle_setup" if current_amps < 100 and duration_min >= 45.
   - "standard_setup" otherwise.
   Note: a value of exactly 100 counts as high current (>= 100).
8. Remove thousands separators when reading numbers: 1,200 becomes 1200. Keep every digit.
9. Do not add runs that are not in the schedule. Do not drop runs.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of machine, run_id, bath_chemistry or rack_type. Keep "Line 2" as "Line 2", not "line 2".
- Do not invent fields not in the schema.
- Do not write current_amps or duration_min as strings.

## Examples

### Example 1
Input: Schedule SCH-4410. Run R-01 on Line 2, Bracket B7, zinc plating, bath ZN-ACID-3, Rack H, 45.5 A, 25 min. Run R-02 on Line 1, Shaft S40, nickel plating, bath NI-SULF-1, Barrel rack, 120.0 A, 60 min.
Output:
{"schedule_id": "SCH-4410", "setups": [{"run_id": "R-01", "machine": "Line 2", "process": "zinc_plate", "bath_chemistry": "ZN-ACID-3", "rack_type": "Rack H", "current_amps": 45.5, "duration_min": 25, "setup_summary": "standard_setup"}, {"run_id": "R-02", "machine": "Line 1", "process": "nickel_plate", "bath_chemistry": "NI-SULF-1", "rack_type": "Barrel", "current_amps": 120.0, "duration_min": 60, "setup_summary": "high_current_long_cycle_setup"}]}
