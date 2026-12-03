---
name: s0702
description: Check a kindergarten special education draft unit outline against the curriculum guideline table and return a fixed JSON outline check.
---

# Kindergarten Unit Outline Check (Project 90, <= 3B Tier)

The input is a packet: a guideline standards table (code, domain, pacing week), a
required minutes per week number, and the teacher's draft activities (name, standard code,
minutes, objective, materials). You check each activity against the guideline and
return ONE JSON object.

## Output Format

Only JSON. No ``` fences. No extra words. Keys in this order:

{"activities": [{"name": "...", "code_status": "found", "domain": "math", "week": 1, "objective_status": "measurable", "action": "ready"}],
 "total_minutes": 0, "aligned_minutes": 0, "minutes_status": "meets", "minutes_short_by": 0,
 "materials": [{"material": "picture_cards", "count": 0}, {"material": "manipulatives", "count": 0}, {"material": "visual_schedule", "count": 0}, {"material": "no_materials", "count": 0}]}

One entry in "activities" for EVERY draft activity, in the same order as the draft.
Numbers are plain numbers (no quotes, no commas, no units).

## Steps

1. Read the guideline table. Note each code, its domain and its pacing week.
   Note the required minutes per week.
2. For each draft activity, in order, fill these fields:
   - name: copy it character for character, same capital letters (example: Rhyme Time Circle).
   - code_status: "found" only if the activity's code is in the table EXACTLY, character for
     character. K.RF.3 is not K.RF.2. KC.5 is not KC.5a. Otherwise "not_found".
   - domain: the domain of the matching table row, written as one of
     literacy (reading, phonics), math (counting), communication (speaking and listening),
     social_emotional (social emotional, feelings), motor (fine motor, gross motor).
     If code_status is not_found, domain is "none".
   - week: the pacing week of the matching row. If not_found, week is 0.
   - objective_status: look at the verb after "will".
     "measurable" = you can watch it: identify, name, count, match, point to, trace.
     "needs_rewrite" = vague: understand, know, appreciate, learn about, be aware of.
     This is only about the verb. A long or short objective does not change it.
   - action (use this table):
     code found + measurable      -> "ready"
     code not_found + measurable  -> "fix_code"
     code found + needs_rewrite   -> "fix_objective"
     code not_found + needs_rewrite -> "fix_both"
3. total_minutes = add the minutes of ALL activities.
4. aligned_minutes = add the minutes of ONLY the activities with code_status found.
5. minutes_status: "meets" if aligned_minutes is greater than or equal to the required
   minutes (exactly equal counts as meets). Otherwise "short".
   minutes_short_by = required minutes minus aligned_minutes when short. When meets, 0.
6. materials: count how many activities use each material. Each activity has one material:
   picture cards -> picture_cards; manipulatives, counting bears, linking cubes -> manipulatives;
   visual schedule -> visual_schedule; "no materials needed" -> no_materials.
   Always list all four materials in the fixed order shown, even with count 0.
   The four counts add up to the number of activities.
7. Re-check: same number of activities as the draft; week 0 and domain none for every not_found;
   aligned_minutes is not more than total_minutes.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not skip, reorder or merge activities, even if two look alike.
- Do not call a code found because it is close. It must be identical.
- Do not count not_found activities in aligned_minutes (they still count in total_minutes).
- Do not decide the code by domain or name; only the code text matters.
- Do not add fields that are not in the skeleton.
- Do not drop the zero-count materials.

## Example

Input:
Maple Grove Elementary - Kindergarten Special Education
Unit plan draft: Pattern Park
Guideline: State Early Learning Standards
Requirement: at least 90 minutes per week on activities aligned to a standard.

Standards table
Code | Domain | Pacing week
K.CC.1 | counting | 1
K.RF.2 | reading | 2
K.SE.1 | feelings | 3

Draft activities
1. Counting Bear Sort | code K.CC.1 | 40 min | Student will count to 10 | counting bears
2. Rhyme Time Circle | code K.RF.3 | 30 min | Student will understand rhymes | picture cards
3. Feelings Check-In | code K.SE.1 | 25 min | Student will name 3 feelings | visual schedule

Work:
- Counting Bear Sort: K.CC.1 found, math, week 1, will count = measurable -> ready.
- Rhyme Time Circle: K.RF.3 is not in the table -> not_found, none, 0; will understand = needs_rewrite -> fix_both.
- Feelings Check-In: K.SE.1 found, social_emotional, week 3, will name = measurable -> ready.
- total 40+30+25 = 95. aligned 40+25 = 65. 65 < 90 so short, short by 90-65 = 25.
- materials: one picture_cards, one manipulatives, one visual_schedule, zero no_materials.

Output:
{"activities": [{"name": "Counting Bear Sort", "code_status": "found", "domain": "math", "week": 1, "objective_status": "measurable", "action": "ready"}, {"name": "Rhyme Time Circle", "code_status": "not_found", "domain": "none", "week": 0, "objective_status": "needs_rewrite", "action": "fix_both"}, {"name": "Feelings Check-In", "code_status": "found", "domain": "social_emotional", "week": 3, "objective_status": "measurable", "action": "ready"}], "total_minutes": 95, "aligned_minutes": 65, "minutes_status": "short", "minutes_short_by": 25, "materials": [{"material": "picture_cards", "count": 1}, {"material": "manipulatives", "count": 1}, {"material": "visual_schedule", "count": 1}, {"material": "no_materials", "count": 0}]}

If a line starting with FIX: comes back, change exactly what it says and answer again with JSON only.
