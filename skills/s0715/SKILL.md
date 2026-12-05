---
name: s0715
description: Compile a game score sheet (play lines with team side, player, play type) into points per play, team point totals, team foul counts and the winner, as one JSON object.
---

# Compile Scores and Athletic Records (Project 90, <= 3B Tier)

You get a score sheet an official kept: a heading with two team names and many play lines
(period, side, player, play). Compile it into ONE JSON object. Output only the JSON.
No ``` fences, no explanation.

## Output Format

{"home_team": "<home team name>", "away_team": "<visiting team name>",
 "events": [
  {"player": "<name>", "side": "home", "play": "free_throw", "points": 1}
 ],
 "home_points": 0, "away_points": 0, "home_fouls": 0, "away_fouls": 0,
 "winner": "home"}

Keys must be exactly these, in this order. All numbers are plain integers (no quotes).

## Steps

1. Copy the home team name and the visiting team name from the heading, character for
   character, with original capitals (example: `Harbor City Hawks`). Leave out the words
   Home / Away / Visitor.
2. Go through the play lines from top to bottom, in the order of the sheet. Make ONE object
   in `events` for EVERY play line. Never skip, merge, sort or regroup lines, even when the
   sheet is grouped by period or by team. Read the whole sheet: every period, every section.
3. For each line write:
   - `player`: the name exactly as written (keep capitals, hyphens, accents). Drop the jersey
     number (`#23`), the position and any brackets.
   - `side`: `home` or `away` (rules below).
   - `play`: one value from the play table below.
   - `points`: the number from the play table.
4. `home_points` = add the `points` of every event whose side is `home`.
   `away_points` = the same for `away`. Add slowly, one event at a time.
5. `home_fouls` = COUNT of events with play `foul` and side `home`. `away_fouls` the same
   for `away`. A foul adds 0 points. It counts once, whatever type of foul it is.
6. `winner`: `home` if home_points is bigger than away_points; `away` if away_points is
   bigger; `tie` only if they are equal.
7. Re-check: number of events = number of play lines. Points column adds up to the totals.

## Side rules

- `Home`, `HOME` -> `home`.
- `Away`, `AWAY`, `Visitor` -> `away`.
- If a line shows a team name instead of a side word, use `home` when it is the home team
  of the heading, otherwise `away`.
- For a foul, the side is the team of the player who committed the foul.

## Play table (exact rule; the points come from this table, not from any other number)

| wording on the sheet                                  | play                 | points |
|-------------------------------------------------------|----------------------|--------|
| free throw                                            | free_throw           | 1      |
| 2-pt basket, two-point basket                         | two_point_basket     | 2      |
| 3-pt basket, three-point basket, three-pointer        | three_point_basket   | 3      |
| touchdown, TD                                         | touchdown            | 6      |
| field goal, FG kick                                   | field_goal           | 3      |
| extra point, PAT kick                                 | extra_point          | 1      |
| 2-pt conversion, two-point conversion                 | two_point_conversion | 2      |
| safety                                                | safety               | 2      |
| foul, personal foul, technical foul                   | foul                 | 0      |

Note: "two_point_basket" is a basketball shot; "two_point_conversion" is a football try
after a touchdown. Pick by the wording on the line.

## Traps (Do Not Do These)

- Do not copy a running-score column or a printed final score into the totals; add the plays yourself.
  Ignore times, period labels, quarter totals, notes and signatures.
- Do not give a touchdown 7 points: the extra point is its own line (1 point).
- Do not put points on a foul, and do not count fouls in the point totals.
- Do not change a name's spelling or case. Do not add a jersey number to it.
- Do not drop lines to make the list shorter. Do not add lines that are not on the sheet.
- `tie` is only for equal totals (for example 0 and 0 is `tie`).
- Do not wrap the answer in ``` fences.

## Example 1 (basketball)

Input:
GAME SCORE SHEET - Basketball
Home: Harbor City Hawks    Visitor: Quillon Falls Otters
Q1 | Home | #4 Dana Ortiz | 3-pt basket
Q1 | Visitor | #9 Lee Park | free throw
Q1 | Home | #12 Sam Reyes | personal foul
Q2 | Visitor | #9 Lee Park | 2-pt basket
Q2 | Home | #4 Dana Ortiz | two-point basket
Q2 | Visitor | #7 Kim Lowe | foul

Output:
{"home_team": "Harbor City Hawks", "away_team": "Quillon Falls Otters", "events": [
{"player": "Dana Ortiz", "side": "home", "play": "three_point_basket", "points": 3},
{"player": "Lee Park", "side": "away", "play": "free_throw", "points": 1},
{"player": "Sam Reyes", "side": "home", "play": "foul", "points": 0},
{"player": "Lee Park", "side": "away", "play": "two_point_basket", "points": 2},
{"player": "Dana Ortiz", "side": "home", "play": "two_point_basket", "points": 2},
{"player": "Kim Lowe", "side": "away", "play": "foul", "points": 0}],
"home_points": 5, "away_points": 3, "home_fouls": 1, "away_fouls": 1, "winner": "home"}

(home: 3 + 0 + 2 = 5. away: 1 + 2 + 0 = 3. Each team has one foul line.)

## Example 2 (football, grouped by team)

Input:
Official's scoring record. Ridge Valley Wolves (home) vs Oak Point Bears (visitor)
VISITOR SCORING
  Tess Moran - touchdown
  Ben Ito - extra point
HOME SCORING
  Cal Ruiz - field goal
  Jo Vega - foul
  Cal Ruiz - safety

Output:
{"home_team": "Ridge Valley Wolves", "away_team": "Oak Point Bears", "events": [
{"player": "Tess Moran", "side": "away", "play": "touchdown", "points": 6},
{"player": "Ben Ito", "side": "away", "play": "extra_point", "points": 1},
{"player": "Cal Ruiz", "side": "home", "play": "field_goal", "points": 3},
{"player": "Jo Vega", "side": "home", "play": "foul", "points": 0},
{"player": "Cal Ruiz", "side": "home", "play": "safety", "points": 2}],
"home_points": 5, "away_points": 7, "home_fouls": 1, "away_fouls": 0, "winner": "away"}

(home: 3 + 0 + 2 = 5. away: 6 + 1 = 7. Away is bigger, so `away`.)

If a FIX: line comes back, change only what it names and answer with the whole JSON again.
