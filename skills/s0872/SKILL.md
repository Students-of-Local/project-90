---
name: s0872
description: Turn a speech-language therapy data sheet into a JSON progress record that states, for each treatment objective, whether it is met, progressing, unchanged or regressed.
---

# Document Progress Toward Treatment Objectives (Project 90, <= 3B Tier)

Input: a therapy data sheet for one client. It has a client line, then one or more
objectives. Each objective has a criterion (target percent, number of consecutive
sessions), a baseline percent, and a table of sessions (date, status, correct/trials).
Output: ONE JSON object. No markdown fences, no extra words.

## Output Format

{"client_id":"<copy>","objectives_met":<int>,"overall_status":"<enum>","objectives":[
{"label":"<copy>","sessions_with_data":<int>,"latest_percent":<int>,"consecutive_at_criterion":<int>,"status":"<enum>","next_step":"<enum>"}]}

One entry per objective, in the same order as the sheet.

## Steps (do them in order, for each objective)

1. Copy the client id and each objective label character for character, with the
   original capitalization and punctuation (for example `Client MR-2041`,
   `Produce /s/ in word-initial position`). Do not add a final period.
2. Keep only sessions where data was taken (status attended / data collected / seen).
   SKIP completely every session that is cancelled, no show, client absent or
   not targeted. A skipped session does not break a run and is not counted.
3. For each kept session: percent = correct / trials * 100. Do NOT round it when
   comparing. Example: 17/20 = 85, 8/12 = 66.67.
4. sessions_with_data = number of kept sessions.
5. latest_percent = percent of the LAST kept session (latest date), rounded to a
   whole number (.5 rounds up: 62.5 becomes 63, 66.67 becomes 67).
6. consecutive_at_criterion: start at the last kept session and go backward. Count
   sessions whose percent is >= the criterion percent. Stop at the first session
   below it. (Exactly equal to the criterion counts as at criterion.)
7. status (use the first rule that fits):
   - `not_assessed`: there are no kept sessions. Then latest_percent = 0 and
     consecutive_at_criterion = 0.
   - `met`: consecutive_at_criterion >= the required number of consecutive sessions.
     (Meaning: the criterion held for the required number of latest sessions. One good
     session is not enough unless 1 is required.)
   - otherwise change = latest percent (unrounded) minus baseline percent:
     - change >= 10 -> `progressing`
     - change <= -10 -> `regressed`
     - anything between (-10 and 10) -> `no_change`
8. next_step from status:
   - met -> `close_objective`
   - progressing -> `continue_plan`
   - no_change, regressed, not_assessed -> `flag_for_slp`
9. objectives_met = number of objectives whose status is `met`.
   overall_status: `all_met` if every objective is met; `none_met` if objectives_met
   is 0; otherwise `some_met`.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any text outside the JSON.
- Do not count cancelled / absent / no-show sessions as 0 percent. Skip them.
- Do not use the average of sessions. Use the latest session and the run at the end.
- Do not use the rounded latest_percent to decide met; use the unrounded percent.
- Do not reorder objectives and do not invent fields.
- Numbers are plain JSON numbers (85, not "85" and not 85%).

## Example

Input:
```
SPEECH-LANGUAGE THERAPY DATA SHEET
Client: Client MR-2041    Clinic: Harbor Speech Clinic
Reporting period: 2025-02-03 to 2025-02-24

Objective 1: Produce /s/ in word-initial position
Criterion: 80% accuracy across 3 consecutive sessions    Baseline: 40%
Date | Status | Correct/Trials
2025-02-03 | attended | 14/20
2025-02-10 | attended | 17/20
2025-02-12 | cancelled | 0/0
2025-02-17 | attended | 17/20
2025-02-24 | attended | 18/20

Objective 2: Follow two-step directions
Criterion: 90% accuracy across 2 consecutive sessions    Baseline: 50%
2025-02-03 | attended | 6/12
2025-02-10 | attended | 8/12
2025-02-17 | attended | 9/12
2025-02-24 | attended | 8/12

Objective 3: Use three-word phrases
Criterion: 75% accuracy across 3 consecutive sessions    Baseline: 30%
2025-02-03 | attended | 6/20
2025-02-10 | attended | 7/20
2025-02-17 | no show | 0/0
2025-02-24 | attended | 5/20
```

Work:
- Obj 1: kept 4 sessions: 70, 85, 85, 90. Latest 90. Backward: 90, 85, 85 are >= 80,
  then 70 stops. Run = 3 >= 3 -> met -> close_objective.
- Obj 2: 50, 66.67, 75, 66.67. Latest 66.67 -> 67. Run = 0 (66.67 < 90). Not met.
  Change = 66.67 - 50 = 16.67 >= 10 -> progressing -> continue_plan.
- Obj 3: kept 3 sessions: 30, 35, 25. Latest 25. Run = 0. Change = 25 - 30 = -5
  -> no_change -> flag_for_slp.
- objectives_met = 1, so overall_status = some_met.

Output:
{"client_id":"Client MR-2041","objectives_met":1,"overall_status":"some_met","objectives":[{"label":"Produce /s/ in word-initial position","sessions_with_data":4,"latest_percent":90,"consecutive_at_criterion":3,"status":"met","next_step":"close_objective"},{"label":"Follow two-step directions","sessions_with_data":4,"latest_percent":67,"consecutive_at_criterion":0,"status":"progressing","next_step":"continue_plan"},{"label":"Use three-word phrases","sessions_with_data":3,"latest_percent":25,"consecutive_at_criterion":0,"status":"no_change","next_step":"flag_for_slp"}]}

If the checker prints FIX: lines, change exactly what they say and answer again.
