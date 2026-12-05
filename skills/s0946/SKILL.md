---
name: s0946
description: Turn one animal's dated care and training log into a JSON care record (category, status, follow-up per entry) with zero failures on a small model.
---

# Animal Care Log to Record (Project 90, <= 3B Tier)

The input is a messy log for ONE animal: weigh-ins, feedings, training sessions.
The log may be a list, a table with | bars, or full sentences. Each dated line is one entry.
You write one JSON record. JSON only. No ``` fences, no explanation.

## Output Format

{"animal":"<name>","entries":[
{"date":"YYYY-MM-DD","category":"diet","status":"full","follow_up":"no"},
{"date":"YYYY-MM-DD","category":"health","status":"loss","follow_up":"yes"}
],"follow_up_count":1}

Keys: animal, entries, follow_up_count. Each entry has exactly: date, category, status, follow_up.

## Steps

1. animal: copy the animal's name exactly as written, same capitals, all words (Blue Moon).
2. Make one entry for EVERY dated line, in the order written. Never skip, merge or sort.
3. date: copy the date as YYYY-MM-DD, exactly as written in the log.
4. category (pick by what the line documents):
   - health = weigh-in, body weight, scale.
   - diet = feeding, meal, ration, food offered / eaten.
   - behavior = training session, drill, recall, reps, trials, correct answers.
5. Find two numbers on the line: VALUE and BASELINE. Ignore times (08:30), doses, temperatures, dates, notes.
   Remove thousands commas keeping every digit: 1,700 becomes 1700, 2,000 becomes 2000.
   Ignore units (g, kg, lb).
   - health: VALUE = today's weight. BASELINE = previous / last weigh-in weight.
   - diet: VALUE = amount eaten. BASELINE = amount offered.
   - behavior: VALUE = number correct / successful. BASELINE = number of attempts / trials.
6. status: compute the limits with multiplication, then compare VALUE.
   A VALUE exactly equal to a limit counts as the HIGHER (better) group.
   - diet (limits: BASELINE x 0.9 and BASELINE x 0.5):
     full = VALUE >= BASELINE x 0.9
     partial = VALUE >= BASELINE x 0.5 but below BASELINE x 0.9
     poor = VALUE < BASELINE x 0.5
   - behavior (limits: BASELINE x 0.8 and BASELINE x 0.5):
     on_target = VALUE >= BASELINE x 0.8
     developing = VALUE >= BASELINE x 0.5 but below BASELINE x 0.8
     off_target = VALUE < BASELINE x 0.5
   - health (limits: BASELINE x 0.98 = low, BASELINE x 1.02 = high):
     gain = VALUE > high
     loss = VALUE < low
     stable = VALUE from low to high, both limits included.
     "stable" here means within 2 percent of the last weight, not "same weight".
7. follow_up: "yes" when status is poor, gain, loss or off_target. Otherwise "no".
   Everything else (full, partial, stable, on_target, developing) is "no".
8. follow_up_count: count the entries whose follow_up is "yes". A whole number.
9. Before answering: entries count equals dated lines; status words match the category
   (diet: full/partial/poor, health: stable/gain/loss, behavior: on_target/developing/off_target).

## Traps (Do Not Do These)

- Do not use the thresholds of another category.
- Do not swap VALUE and BASELINE (eaten is VALUE, offered is BASELINE).
- Do not change the date format or invent dates. Do not add keys such as notes.
- Do not write numbers as strings. follow_up_count is 2, not "2".
- Do not drop an entry because its note looks unimportant.
- Do not reorder entries by category or date; keep log order.

## Example 1 (sentences)

Input:
Care log - Blue Moon (gelding)
2026-03-03 AM feed: offered 2,000 g pellets, Blue Moon ate 1,700 g.
2026-03-04 Weigh-in: 512 kg today; last weigh-in 540 kg.
2026-03-05 Groundwork 08:30: 9 of 10 halts correct.

Work:
- 03-03 diet: VALUE 1700, BASELINE 2000. 2000 x 0.9 = 1800, 2000 x 0.5 = 1000. 1700 is between: partial, no.
- 03-04 health: VALUE 512, BASELINE 540. low 529.2, high 550.8. 512 < 529.2: loss, yes.
- 03-05 behavior: VALUE 9, BASELINE 10. 10 x 0.8 = 8. 9 >= 8: on_target, no.

Output:
{"animal":"Blue Moon","entries":[
{"date":"2026-03-03","category":"diet","status":"partial","follow_up":"no"},
{"date":"2026-03-04","category":"health","status":"loss","follow_up":"yes"},
{"date":"2026-03-05","category":"behavior","status":"on_target","follow_up":"no"}
],"follow_up_count":1}

## Example 2 (table)

Input:
Aviary record: Nina
| Date | Entry | Staff note |
| 2026-04-10 | Weight 0.46 kg (prev 0.45 kg) | perky |
| 2026-04-11 | Fed 18 g of 40 g offered | dropped seed |
| 2026-04-12 | Recall drill: 4 correct / 10 tries | windy |
| 2026-04-13 | Step-up reps: 6 of 10 correct | calm |

Work:
- 04-10 health: VALUE 0.46, BASELINE 0.45. high = 0.459. 0.46 > 0.459: gain, yes.
- 04-11 diet: 40 x 0.5 = 20. 18 < 20: poor, yes.
- 04-12 behavior: 10 x 0.5 = 5. 4 < 5: off_target, yes.
- 04-13 behavior: 6 >= 5 and 6 < 8: developing, no.

Output:
{"animal":"Nina","entries":[
{"date":"2026-04-10","category":"health","status":"gain","follow_up":"yes"},
{"date":"2026-04-11","category":"diet","status":"poor","follow_up":"yes"},
{"date":"2026-04-12","category":"behavior","status":"off_target","follow_up":"yes"},
{"date":"2026-04-13","category":"behavior","status":"developing","follow_up":"no"}
],"follow_up_count":3}
