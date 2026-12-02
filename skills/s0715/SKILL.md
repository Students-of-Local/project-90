---
name: s0715
description: Total the counted points in a game scorebook log and report final score, margin and result as one JSON object.
---

# Compile Scores and Athletic Records (Project 90, <= 3B Tier)

Input: an official's scorebook. A header gives the game id, the HOME team and the AWAY team. Below it is a scoring log: one row per scoring attempt with a side (HOME or AWAY), a score type, and a status.

## Output Format

Reply with ONE JSON object, exactly these 7 keys, nothing else. No ``` fences, no words before or after.

{"game_id": "<text>", "home_team": "<text>", "away_team": "<text>", "home_points": <int>, "away_points": <int>, "margin": <int>, "result": "home_win"}

- game_id, home_team, away_team: copy exactly as written in the header.
- home_points, away_points, margin: whole numbers, no quotes.
- result: exactly one of home_win, away_win, tie.

## Points table

| Score type in the log | Points |
|---|---|
| free throw / FT | 1 |
| field goal / FG | 2 |
| three-pointer / 3PT | 3 |

## Steps

1. Copy game_id, home team name, away team name from the header.
2. Go through the log rows one at a time, top to bottom.
3. If a row says "waved off" or "disallowed", SKIP it (0 points).
4. Otherwise ("good" / "scored") look up its points in the table.
5. Add those points to HOME total if the row says HOME, to AWAY total if the row says AWAY.
6. margin = bigger total minus smaller total (0 if equal).
7. result: home total bigger -> home_win; away total bigger -> away_win; equal -> tie.
8. Write the JSON object.

## Traps (Do Not Do These)

- Do not count waved off / disallowed rows.
- Do not use the team name order to decide the side; use the HOME / AWAY label.
- Do not write the winner's name in result; use only home_win, away_win, tie.
- Do not put quotes around numbers. Do not add extra keys or commentary.
- Do not use a total printed by someone else in the notes; add the rows yourself.

## Example

Input:
Game G-2041 | HOME: Harbor Hawks | AWAY: Cedar Owls
1. HOME FG good
2. AWAY 3PT good
3. HOME FT good
4. AWAY FG waved off
5. HOME 3PT good

Work: HOME = 2 + 1 + 3 = 6. AWAY = 3 (row 4 skipped). margin = 3. Home bigger.

Output:
{"game_id": "G-2041", "home_team": "Harbor Hawks", "away_team": "Cedar Owls", "home_points": 6, "away_points": 3, "margin": 3, "result": "home_win"}

## Tie example

Rows: AWAY FG good, HOME FG good -> 2 and 2.
"home_points": 2, "away_points": 2, "margin": 0, "result": "tie"
