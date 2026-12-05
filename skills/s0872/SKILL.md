---
name: s0872
description: Turn a speech-language therapy data sheet into a JSON progress record showing, for each treatment objective, the latest percent correct and whether the objective is met, progressing, unchanged or regressing.
---

# Document Client Progress Toward Treatment Objectives (Project 90, <= 3B Tier)

You read a client's data sheet (objectives with criterion and baseline, plus dated session scores) and write ONE line of JSON.

## Output Format

Exactly this shape. No ``` fences, no extra words before or after.

{"client":"<name>","objectives":[{"objective":"<wording>","latest_percent":<integer>,"status":"<status>"}],"met_count":<integer>}

- One entry in "objectives" per objective, in the same order as the sheet.
- "client" and "objective" are copied character for character (keep capital letters, punctuation, slashes like /s/). Objective = the wording only: drop the list number (1., Obj 1), the criterion and the baseline.
- "status" is one of: met, progressing, no_change, regressing, no_data.

## Steps (do them in order, for each objective)

1. Write down the criterion (target %) and the baseline %. Both are whole numbers.
2. List the sessions oldest first, as the sheet gives them.
3. Cross out every session marked partial, cut short, left early or partial session. Never use those. Keep all the others (full sessions).
4. For each kept session: percent = correct x 100 / trials. Round to a whole number; exactly .5 rounds UP (5/8 = 62.5 -> 63; 7/12 = 58.33 -> 58). Scores may be written 8/10, 8 of 10, or 8 out of 10 trials.
5. latest = percent of the LAST kept session. previous = percent of the kept session just before it (if there is one).
6. Pick status with the FIRST rule that fits (use the rounded whole percents):
   - no kept session at all -> no_data (and latest_percent 0)
   - met: there are at least 2 kept sessions AND latest >= target AND previous >= target. ("met" needs two kept sessions in a row at or above the target. One session at target is NOT met.)
   - progressing: latest > baseline
   - no_change: latest = baseline
   - regressing: latest < baseline
7. met_count = how many objectives got status met.
8. Output the JSON line.

## Traps (Do Not Do These)

- Do not use a partial / cut short / left early session as latest or previous.
- Do not average sessions; only the last kept session (and the one before it for met) count.
- Do not reorder objectives. Do not add keys. Do not put % signs in numbers.
- Do not decide met from one session. Do not compare with the baseline before checking met.
- Do not change the wording of names or objectives.
- latest_percent is a whole number like 90, never 0.9 or "90%".

## Example 1

Input:
SPEECH-LANGUAGE PROGRESS DATA - MARCH
Client: Mara Ellison
Plan of care objectives
1. Produce /s/ in initial position of words | criterion 80% | baseline 40%
2. Follow two-step directions | criterion 90% | baseline 60%
Session data (oldest first)
Obj 1: 03/03 6/10 full; 03/05 4/5 left early; 03/10 8/10 full; 03/12 9/10 full
Obj 2: 03/03 12/20 full; 03/10 12/20 full; 03/12 10/20 full

Work:
- Obj 1: cross out 03/05 (left early). Kept: 60, 80, 90. latest 90, previous 80, target 80 -> both >= 80 -> met.
- Obj 2: kept: 60, 60, 50. latest 50. Target 90 not reached. 50 < baseline 60 -> regressing.
- met_count = 1.

Output:
{"client":"Mara Ellison","objectives":[{"objective":"Produce /s/ in initial position of words","latest_percent":90,"status":"met"},{"objective":"Follow two-step directions","latest_percent":50,"status":"regressing"}],"met_count":1}

## Example 2

Input:
Client: Theo Brandt
Goals: (A) Name common objects from pictures - 75% criterion, baseline 30%.
(B) Use past tense -ed in sentences - 80% criterion, baseline 50%.
A: 04/01 3 of 10 full session | 04/03 7 of 12 full session | 04/08 2 of 4 partial session
B: 04/01 5 of 10 full session | 04/03 5 of 10 full session

Work:
- A: cross out 04/08. Kept: 30, 58 (7/12 = 58.33). latest 58. Not >= 75. 58 > baseline 30 -> progressing.
- B: kept: 50, 50. latest 50. Not >= 80. 50 = baseline 50 -> no_change.
- met_count = 0.

Output:
{"client":"Theo Brandt","objectives":[{"objective":"Name common objects from pictures","latest_percent":58,"status":"progressing"},{"objective":"Use past tense -ed in sentences","latest_percent":50,"status":"no_change"}],"met_count":0}
