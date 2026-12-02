---
name: s0715
description: Compile a basketball game's final score, quarter scores, team fouls and per-player records from a scorebook log, as one JSON object.
---

# Compile Scores and Athletic Records (Project 90, <= 3B Tier)

The input is a scorebook: a game number, two team names, a Home roster, an Away (Visitor) roster, and a play log. Each log line has a period, a player name and an event. You tally it into one JSON object.

## Output Format

Reply with ONE JSON object only. No ``` fences, no extra words. Keys in this order:

{"game_number":"G-0000","home_points":0,"away_points":0,"margin":0,"winner":"home","home_fouls":0,"away_fouls":0,"periods":[{"period":1,"home_points":0,"away_points":0},{"period":2,"home_points":0,"away_points":0},{"period":3,"home_points":0,"away_points":0},{"period":4,"home_points":0,"away_points":0}],"players":[{"name":"Full Name","team":"home","points":0,"threes":0,"fouls":0,"fouled_out":false,"top_scorer":false}]}

`periods` always has exactly 4 entries (1, 2, 3, 4). `players` has one entry per rostered player, in roster order (Home roster first if it is listed first, otherwise the order printed).

## Event table (the exact rule for each log line)

| Log wording | Points | Other |
|---|---|---|
| 2-pt FG, two-point basket, field goal | 2 | |
| 3-pt FG, three-point basket, three-pointer | 3 | threes +1 |
| FT made, free throw made, free throw good | 1 | |
| FT missed, free throw missed, missed free throw | 0 | nothing changes |
| personal foul, PF, foul on | 0 | fouls +1 |

A missed free throw scores nothing and is NOT a foul. Ignore it.

## Steps

1. Copy the game number exactly, character for character (example `G-1042`).
2. Write the roster list. Each player belongs to the team of the roster heading they are under: Home or Away (Visitor/Visitors means away). Copy each name exactly, keeping capital letters.
3. Go through the log ONE line at a time, from the first line to the last. The log may be out of period order. For each line, find the player, then use the event table:
   - add the points to that player's points,
   - add the same points to that player's team total,
   - add the same points to that team's total for the line's period (Q1 means period 1),
   - threes: add 1 for a three-point basket,
   - fouls: add 1 to the player's fouls and to the team's fouls.
4. Team totals: home_points and away_points are the sums from step 3.
5. margin = the bigger total minus the smaller total (never negative; 0 if equal).
6. winner: "home" if home_points is bigger, "away" if away_points is bigger, "tie" if equal. Write the word, not the team name.
7. home_fouls and away_fouls: the sums of the fouls of that team's players.
8. fouled_out is true when the player's fouls are 5 or more. With 4 or fewer it is false.
9. top_scorer: find the highest points of any player in the game. Every player with exactly that number gets true (a tie gives several true). Everyone else is false. If the highest is 0, all are false.
10. Check before answering:
   - the four period scores of a team add up to that team's total,
   - the players' points of a team add up to that team's total,
   - the players' fouls of a team add up to that team's fouls.
   If a check fails, recount the log lines.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not use team names in `winner` or `team`; only home, away, tie.
- Do not count a missed free throw as points or as a foul.
- Do not skip players with no events: they still appear with zeros and false.
- Do not rewrite names (no changing case, no nicknames).
- true and false are written without quotes; numbers have no quotes.
- Only log lines count. Do not invent plays or periods beyond 1 to 4.

## Example

Input:
Scorebook G-1042. Home: Riverside Hawks. Visitor: Lake City Comets.
Home roster: Dana Cruz, Eli Park
Visitor roster: Sam Ortiz, Tia Bell
Log:
Q1 Dana Cruz 3-pt FG
Q1 Sam Ortiz field goal
Q1 Eli Park personal foul
Q2 Dana Cruz FT made
Q2 Tia Bell FT missed
Q3 Sam Ortiz 2-pt FG
Q4 Eli Park three-pointer
Q4 Sam Ortiz PF

Work:
- Dana Cruz: 3 + 1 = 4 points, 1 three, 0 fouls. Eli Park: 3 points, 1 three, 1 foul. Sam Ortiz: 2 + 2 = 4 points, 1 foul. Tia Bell: 0.
- Home = 4 + 3 = 7. Away = 4 + 0 = 4. margin 3, winner home.
- Periods: Q1 home 3 away 2; Q2 home 1 away 0; Q3 home 0 away 2; Q4 home 3 away 0. (Home 3+1+0+3 = 7, away 2+0+2+0 = 4.)
- Fouls: home 1 (Eli Park), away 1 (Sam Ortiz).
- Highest points is 4: Dana Cruz and Sam Ortiz are both top_scorer true.

Output:
{"game_number":"G-1042","home_points":7,"away_points":4,"margin":3,"winner":"home","home_fouls":1,"away_fouls":1,"periods":[{"period":1,"home_points":3,"away_points":2},{"period":2,"home_points":1,"away_points":0},{"period":3,"home_points":0,"away_points":2},{"period":4,"home_points":3,"away_points":0}],"players":[{"name":"Dana Cruz","team":"home","points":4,"threes":1,"fouls":0,"fouled_out":false,"top_scorer":true},{"name":"Eli Park","team":"home","points":3,"threes":1,"fouls":1,"fouled_out":false,"top_scorer":false},{"name":"Sam Ortiz","team":"away","points":4,"threes":0,"fouls":1,"fouled_out":false,"top_scorer":true},{"name":"Tia Bell","team":"away","points":0,"threes":0,"fouls":0,"fouled_out":false,"top_scorer":false}]}
