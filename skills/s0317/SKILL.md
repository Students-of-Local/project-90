---
name: s0317
description: Turn a game design change list into a QA test specification handoff (JSON) with test type, QA team, priority and test case count per feature.
---

# Test Specification Handoff for QA (Project 90, <= 3B Tier)

You are a game designer handing test specifications to QA staff.
Input: a design change list with one record per feature.
Output: ONE JSON object. No ``` fences. No extra text.

## Output Format

{"game_title":"...","build_number":"...","features":[
{"feature_id":"...","feature_name":"...","test_type":"...","qa_team":"...","priority":"...","test_case_count":0}
],"total_test_cases":0,"p1_feature_count":0}

One entry in "features" for EVERY feature record, in the same order as the input. Never drop or reorder.

## Steps

1. Copy game_title and build_number character for character (keep capital letters). build_number is digits and dots only, no "build" or "v".
2. For each feature record read: ID, name, area, change type, risk, scope, acceptance criteria number, platforms number. Layout varies (table, bullets, sentences). Copy ID and name exactly, e.g. `FT-204`, `Dash Cancel Combo`, `Harbor Lights`.
3. AREA decides test_type and qa_team (words in the input that signal the area are in the first column):

| area words | test_type | qa_team |
|---|---|---|
| combat, weapons, enemy AI | gameplay_functional | gameplay_qa |
| menu, HUD, interface | ui_usability | gameplay_qa |
| audio, sound, music | audio_sync | media_qa |
| multiplayer, matchmaking, online co-op | network_load | online_qa |
| economy, shop, currency | balance_exploit | systems_qa |
| save data, save file, cloud save | save_integrity | systems_qa |

4. PRIORITY score = change points + risk points.
   - change points: new feature / newly added = 3; reworked / redesigned = 2; bug fix / defect fix = 1.
   - risk points: high risk = 2; medium risk = 1; low risk = 0.
   - score 4 or more = "P1"; score 2 or 3 = "P2"; score 0 or 1 = "P3".
   (P1 is the most urgent. It is a label, not a count.)
5. test_case_count = acceptance criteria number TIMES platforms number. Example: 5 criteria and 3 platforms = 15.
6. DEFERRED rule: if the record says "deferred" or "cut from this build", still list it, but set test_type "none", qa_team "none", priority "none", test_case_count 0. (Records saying "in build" or "included in this build" are normal.)
7. total_test_cases = sum of every test_case_count. p1_feature_count = how many features have priority "P1".
8. Check: feature count matches the input, totals add up, every value is spelled exactly as in the tables.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not skip deferred features; they stay in the list with "none" and 0.
- Do not add criteria and platforms; multiply them.
- Do not change the capitalization of names or titles.
- Do not invent values; test_type, qa_team and priority use only the words in the tables.
- Numbers are plain JSON numbers (12), never strings ("12").

## Example 1

Input:
EMBER REACH - Design Change List for QA handoff
Game: Ember Reach
Build: 0.9.14

FT-204 | Dash Cancel Combo | combat | new feature | high risk | in build | 4 acceptance criteria | 3 platforms
FT-212 | Inventory Sort Button | menu | bug fix | low risk | in build | 2 acceptance criteria | 2 platforms
FT-219 | Cloud Save Sync | cloud save | reworked | medium risk | in build | 5 acceptance criteria | 3 platforms
FT-230 | Seasonal Shop Rotation | shop | new feature | medium risk | deferred | 3 acceptance criteria | 3 platforms

Work:
- FT-204: 3+2=5 -> P1; combat; 4x3=12.
- FT-212: 1+0=1 -> P3; menu; 2x2=4.
- FT-219: 2+1=3 -> P2; cloud save; 5x3=15.
- FT-230: deferred -> none, none, none, 0.
- total 12+4+15+0=31; P1 count 1.

Output:
{"game_title":"Ember Reach","build_number":"0.9.14","features":[
{"feature_id":"FT-204","feature_name":"Dash Cancel Combo","test_type":"gameplay_functional","qa_team":"gameplay_qa","priority":"P1","test_case_count":12},
{"feature_id":"FT-212","feature_name":"Inventory Sort Button","test_type":"ui_usability","qa_team":"gameplay_qa","priority":"P3","test_case_count":4},
{"feature_id":"FT-219","feature_name":"Cloud Save Sync","test_type":"save_integrity","qa_team":"systems_qa","priority":"P2","test_case_count":15},
{"feature_id":"FT-230","feature_name":"Seasonal Shop Rotation","test_type":"none","qa_team":"none","priority":"none","test_case_count":0}
],"total_test_cases":31,"p1_feature_count":1}

## Example 2

Input:
Harbor Lights, build 1.2.0 - QA notes
- HL-31 Ranked Matchmaking Queue: matchmaking, redesigned, high risk, included in this build. 6 acceptance criteria, 2 platforms.
- HL-35 Boss Theme Crossfade: music, redesigned, low risk, included in this build. 3 acceptance criteria, 4 platforms.

Output:
{"game_title":"Harbor Lights","build_number":"1.2.0","features":[
{"feature_id":"HL-31","feature_name":"Ranked Matchmaking Queue","test_type":"network_load","qa_team":"online_qa","priority":"P1","test_case_count":12},
{"feature_id":"HL-35","feature_name":"Boss Theme Crossfade","test_type":"audio_sync","qa_team":"media_qa","priority":"P2","test_case_count":12}
],"total_test_cases":24,"p1_feature_count":1}
