---
name: s0715
description: Compile a game scoresheet into player points, team totals, result, foul-outs, top scorers and updated win-loss records, as one JSON object.
---

# Compile Scores and Athletic Records (Project 90, <= 3B Tier)

You get a game scoresheet. Players are listed by team with free throws (FT), two-point baskets (2PT), three-point baskets (3PT) and personal fouls (PF). The sheet also gives a foul-out limit and each team's win-loss record before the game. You reply with ONE JSON object. No ``` fences. No other text.

## Output Format

{"home_total":0,"away_total":0,"margin":0,"result":"home_win","home_record":{"wins":0,"losses":0},"away_record":{"wins":0,"losses":0},"home_players":[{"name":"Full Name","points":0,"fouled_out":"no","top_scorer":"no"}],"away_players":[{"name":"Full Name","points":0,"fouled_out":"no","top_scorer":"no"}]}

All numbers are plain integers (no commas). Use exactly these keys.

## Steps

1. Home team = the team labeled Home. Away team = the team labeled Visitor or Away. Home players go in `home_players`, visitors in `away_players`. Keep players in the same order as on the sheet. One output row per player, including players with all zeros.
2. For each player: points = FT + 2 x (2PT) + 3 x (3PT). The columns hold the NUMBER of baskets, not points. Do the arithmetic for every player.
3. `home_total` = sum of the points of all home players. `away_total` = sum of the points of all away players.
4. `margin` = bigger total minus smaller total (0 if equal).
5. `result`: `home_win` if home_total is bigger; `away_win` if away_total is bigger; `tie` if they are equal.
6. Records are wins-losses (6-3 means 6 wins, 3 losses). Start from the record before the game. The winner gets wins + 1. The loser gets losses + 1. On a `tie` both records stay unchanged.
7. `fouled_out` is "yes" when the player's PF is greater than or equal to the foul-out limit (PF equal to the limit counts as yes). Otherwise "no". Read the limit from the sheet.
8. `top_scorer` is "yes" when the player's points equal the highest points of ANY player on BOTH teams, and that highest number is more than 0. If two players share the highest number, both get "yes". Everyone else gets "no".
9. Copy each player name character for character, with the same capitalization, without the jersey number (for example `Dan Ortiz`).

## Traps (Do Not Do These)

- Do not count a three-pointer as 2 points or add it again as a two-pointer.
- Do not treat the column numbers as points; multiply first.
- Do not reorder, drop or add players.
- Do not change anyone's record on a tie.
- Do not put the record before the game in the output; give the record AFTER the game.
- Do not use "won"/"lost"/"Home"; use only `home_win`, `away_win`, `tie`, "yes", "no".
- Do not wrap the output in ``` fences or add explanation.

## Example 1

Input:

GAME SCORESHEET - Varsity Boys
Home: Harbor Hawks    Visitor: Granite Ridge
Players disqualified at 5 personal fouls.
Record before game (W-L): Harbor Hawks 6-3; Granite Ridge 4-5

HOME - Harbor Hawks
No  Player       FT  2PT  3PT  PF
4   Dan Ortiz     2    3    1   5
10  Lee Park      0    2    0   2

VISITOR - Granite Ridge
No  Player       FT  2PT  3PT  PF
7   Sam Rowe      4    2    2   3
22  Ty Brandt     1    1    0   4

Work:
- Dan Ortiz 2 + 6 + 3 = 11, PF 5 = limit 5, so fouled out. Lee Park 0 + 4 + 0 = 4.
- Home total 11 + 4 = 15.
- Sam Rowe 4 + 4 + 6 = 14. Ty Brandt 1 + 2 + 0 = 3. Away total 17.
- Away wins by 2. Home record 6-4. Away record 5-5.
- Highest points is 14 (Sam Rowe).

Output:

{"home_total":15,"away_total":17,"margin":2,"result":"away_win","home_record":{"wins":6,"losses":4},"away_record":{"wins":5,"losses":5},"home_players":[{"name":"Dan Ortiz","points":11,"fouled_out":"yes","top_scorer":"no"},{"name":"Lee Park","points":4,"fouled_out":"no","top_scorer":"no"}],"away_players":[{"name":"Sam Rowe","points":14,"fouled_out":"no","top_scorer":"yes"},{"name":"Ty Brandt","points":3,"fouled_out":"no","top_scorer":"no"}]}

## Example 2 (tie, limit 6)

Home Cedar Falls Comets 10-2, Visitor Mill Creek Bears 3-9, limit 6. Ava Lindqvist (home) FT 3, 2PT 4, 3PT 2, PF 2 gives 3+8+6 = 17. Marcus Doyle (home) FT 1, 2PT 2, 3PT 0, PF 6 gives 5 and fouled out. Priya Nair (visitor) FT 5, 2PT 3, 3PT 2, PF 1 gives 17. Joe Kimball (visitor) FT 0, 2PT 1, 3PT 1, PF 3 gives 5. Totals 22 and 22: `tie`, margin 0, records stay 10-2 and 3-9. Ava Lindqvist and Priya Nair both 17, so both are top_scorer "yes".
