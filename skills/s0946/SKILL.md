---
name: s0946
description: Turn one daily animal care log into a JSON record of the animal's health, diet and behavior, using fixed lookup tables and simple arithmetic.
---

# Animal Care Record (Project 90, <= 3B Tier)

Input: one daily care log for one animal (name, species, date, two weights, meal rows, care notes).
Output: ONE JSON object. No markdown fences. No extra words before or after.

## Output Format

{"animal_name":"...","species":"...","record_date":"YYYY-MM-DD","weight_change_kg":0.0,"weight_status":"gain|loss|stable","intake_percent":0,"intake_status":"full|reduced|poor","observations":[{"record_type":"health|diet|behavior","flag":"routine|follow_up"}],"next_step":"escalate|routine"}

## Steps

1. Copy animal_name and species character for character (keep capital letters, e.g. `Labrador Retriever`, `Quarter Horse`). Copy record_date as YYYY-MM-DD.
2. Weight. previous = the earlier weight, current = today's weight (kg).
   - weight_change_kg = current - previous, rounded to 2 decimals (negative if lighter). Example 26.4 - 28.0 = -1.6.
   - limit = previous * 0.05.
   - weight_status = `loss` if the change is -limit or lower; `gain` if the change is +limit or higher; otherwise `stable`.
3. Meals. Add up ALL offered grams. Add up ALL eaten grams. Remove thousands commas keeping every digit (`1,200` is `1200`).
   - intake_percent = eaten * 100 / offered, rounded to a whole number (.5 rounds up). Example 550 * 100 / 800 = 68.75 -> 69.
   - intake_status = `full` if intake_percent is 90 or more; `reduced` if 50 to 89; `poor` if below 50.
4. Notes. Make ONE object in `observations` for EACH note line, in the same order. Find the cue phrase in the note, then copy record_type and flag from this table:

| cue phrase in note | record_type | flag |
|---|---|---|
| limping, favoring a leg, uneven gait | health | follow_up |
| vomited, vomiting, threw up | health | follow_up |
| wound check, bandage changed, scratch cleaned | health | routine |
| vaccine given, booster given, dewormer given | health | routine |
| refused food, left the bowl untouched, not interested in feed | diet | follow_up |
| diet changed, new feed started, switched feed | diet | routine |
| supplement added, started joint supplement, vitamin added | diet | routine |
| lunged at, growled at handler, snapped at | behavior | follow_up |
| flinched, backed away, cowered | behavior | routine |
| pacing along the fence, repetitive circling, weaving at the door | behavior | follow_up |
| sat on cue, came on recall, target touch correct | behavior | routine |

   Note: `routine` and `follow_up` are only the flag from this table, whatever the note sounds like.
5. next_step = `escalate` if ANY observation flag is `follow_up`, OR weight_status is `loss`, OR intake_status is `poor`. Otherwise `routine`.
6. Write the JSON object. Check: observations count equals the number of note lines; intake_percent is a whole number; every word is spelled as in the lists above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences. Do not add fields or explanations.
- Do not use only the last meal; use the sums of all meals.
- Do not skip a note line. Do not merge two notes into one object.
- Do not put the note text in observations; only record_type and flag.
- A weight change is `stable` when it is smaller than 5 percent of the previous weight, even if it is not zero.
- Weights are numbers, not strings: -1.6 not "-1.6".

## Examples

### Example 1
Input:
DAILY CARE LOG - Harbor Kennels
Animal: Juno (Labrador Retriever)   Date: 2026-03-14
Weight: yesterday 28.0 kg, today 26.4 kg
Meals: 07:30 offered 400 g, ate 400 g; 17:30 offered 400 g, ate 150 g
Notes: 08:10 limping on rear left; 10:00 sat on cue 5 of 5

Work: change -1.6; limit 1.4; -1.6 <= -1.4 so loss. Eaten 550, offered 800, 69 -> reduced. limping -> health follow_up; sat on cue -> behavior routine. Loss, so escalate.

Output:
{"animal_name":"Juno","species":"Labrador Retriever","record_date":"2026-03-14","weight_change_kg":-1.6,"weight_status":"loss","intake_percent":69,"intake_status":"reduced","observations":[{"record_type":"health","flag":"follow_up"},{"record_type":"behavior","flag":"routine"}],"next_step":"escalate"}

### Example 2
Input:
Copper Ridge Stable - horse chart
Copper | Quarter Horse | 2026-04-02
Wt prev 512.0 kg; wt now 515.5 kg
Feed: AM offered 2,500 g / ate 2,500 g. PM offered 2,500 g / ate 2,400 g.
- vitamin added to the AM ration
- flinched at the clippers
- bandage changed on the left hock

Work: change 3.5; limit 25.6; stable. Eaten 4900, offered 5000, 98 -> full. vitamin added -> diet routine; flinched -> behavior routine; bandage changed -> health routine. No follow_up, no loss, not poor -> routine.

Output:
{"animal_name":"Copper","species":"Quarter Horse","record_date":"2026-04-02","weight_change_kg":3.5,"weight_status":"stable","intake_percent":98,"intake_status":"full","observations":[{"record_type":"diet","flag":"routine"},{"record_type":"behavior","flag":"routine"},{"record_type":"health","flag":"routine"}],"next_step":"routine"}
