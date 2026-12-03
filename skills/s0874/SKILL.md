---
name: s0874
description: Record and maintain a psychiatric patient's vital signs, eating habits, behavior, progress, treatments, and discharge plan status from a shift log.
---

# Psychiatric Patient Record Entry (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"patient_name": ..., "unit": ..., "temperature_c": ..., "pulse_bpm": ..., "systolic_mmhg": ..., "diastolic_mmhg": ..., "respirations_per_min": ..., "meals_taken": ..., "meals_scheduled": ..., "intake": ..., "behavior": ..., "agitation_episodes": ..., "goal_status": ..., "medication_given": ..., "doses_given": ..., "doses_ordered": ..., "discharge_plan_status": ..., "target_discharge_date": ...}

## Steps

1. Read the shift log. Find the patient name and unit.
2. Copy the patient name and unit character for character, keeping original capitalization.
3. Find the vital signs: temperature in Celsius, pulse, blood pressure as systolic/diastolic, respirations.
4. Count meals taken and meals scheduled.
5. Pick the intake value from the enum rule below.
6. Pick the behavior value and count agitation episodes.
7. Pick the goal status value.
8. Copy the medication name exactly. Count doses given and doses ordered.
9. Pick the discharge plan status and copy the target date (YYYY-MM-DD).
10. Check every field type: integers are whole numbers, numbers may have decimals, strings are quoted.

## Enum rules (exact)

- intake: `full` only when the log says the patient ate all or finished the tray. `partial` when some was eaten. `refused` when the patient declined. A log that says "ate some" is `partial`, not `full`.
- behavior: the dominant behavior of the shift. Use `agitated` for yelling or aggression. Use `restless` for pacing or fidgeting.
- goal_status: `met` only for "goal met" or "achieved". `partially met` for partial progress. `not met` only when the log states no progress.
- discharge_plan_status: `ready` only when finalized or approved. Pending or no plan is `not started`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent fields. Do not add keys.
- Do not change capitalization of the patient name or unit.
- Do not write numbers as words.
- Keep all digits when a number has commas.

## Examples

### Example 1
Input log: Patient Harbor Ellis, Cedar Ward B. Temp 36.8 C, pulse 78, BP 122/80, respirations 16. Ate some at 2 of 3 meals. Restless, one agitation episode. Goal partly met. Lorazine given 2 of 2 doses ordered. Discharge plan in progress, target 2026-04-02.
Output:
{"patient_name": "Harbor Ellis", "unit": "Cedar Ward B", "temperature_c": 36.8, "pulse_bpm": 78, "systolic_mmhg": 122, "diastolic_mmhg": 80, "respirations_per_min": 16, "meals_taken": 2, "meals_scheduled": 3, "intake": "partial", "behavior": "restless", "agitation_episodes": 1, "goal_status": "partially met", "medication_given": "Lorazine", "doses_given": 2, "doses_ordered": 2, "discharge_plan_status": "in progress", "target_discharge_date": "2026-04-02"}

### Example 2
Input log: Patient Quillan Marsh, Oriel Unit. Temp 37.1 C, pulse 92, BP 134/86, respirations 18. Refused breakfast and lunch, ate dinner, 1 of 3 meals taken as full? No: meals taken 1 of 3, intake partial. Calm all shift, no agitation. Goal not met. Sertraline 1 of 1 doses given. Discharge plan ready, target 2026-05-10.
Output:
{"patient_name": "Quillan Marsh", "unit": "Oriel Unit", "temperature_c": 37.1, "pulse_bpm": 92, "systolic_mmhg": 134, "diastolic_mmhg": 86, "respirations_per_min": 18, "meals_taken": 1, "meals_scheduled": 3, "intake": "partial", "behavior": "calm", "agitation_episodes": 0, "goal_status": "not met", "medication_given": "Sertraline", "doses_given": 1, "doses_ordered": 1, "discharge_plan_status": "ready", "target_discharge_date": "2026-05-10"}
