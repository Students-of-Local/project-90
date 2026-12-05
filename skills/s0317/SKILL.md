---
name: s0317
description: Turn a game designer's build handoff note or feature table into a JSON test specification list (priority, test type, QA team, test passes per feature) for QA staff.
---

# Test Specifications for QA Staff (Project 90, <= 3B Tier)

You get a handoff document from a video game designer: an email, a table, a changelog or a ticket list.
It names a build, a QA lead, and several features. You write the test specification handoff as JSON.

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences, no prose before or after.

{"build_label": "<build name>",
 "qa_lead": "<QA person name>",
 "specs": [
  {"feature_id": "<id>", "priority": "P1|P2|P3", "test_type": "...", "qa_team": "...", "test_passes": <integer>}
 ],
 "total_test_passes": <integer>,
 "p1_count": <integer>}

One entry in `specs` per feature, in the same order as the document. Never skip or add a feature.

## Steps

1. Copy `build_label` exactly as written (keep the word before the version, e.g. `Build 0.9.4-rc2`, `Nightly 2291`).
2. Copy `qa_lead` exactly: the person the specs are addressed to. Full name only, no title.
3. For each feature, in document order, read five things:
   - id (copy exactly, same capital letters and hyphen, e.g. `FT-204`)
   - area
   - change type
   - platform count (a number; if only platform names are listed, count the names)
   - open crash bugs (a number; "none" or "no open crashes" = 0)
4. Work out priority with this rule, first match wins:
   - open crash bugs is 1 or more -> `P1`
   - else change type is new or modified -> `P2`
   - else (bugfix with 0 crash bugs) -> `P3`
5. Work out test_type from the change type:
   - new (new feature) -> `full_functional`
   - modified (reworked, tuned, changed) -> `regression`
   - bugfix (bug fix) -> `fix_verification`
6. Work out qa_team from the area:
   - combat (weapons, damage) -> `gameplay_qa`
   - multiplayer (matchmaking, online co-op) -> `network_qa`
   - menus (UI, HUD) -> `ui_qa`
   - audio (sound, music) -> `media_qa`
   - rendering (graphics, lighting) -> `media_qa`
7. test_passes = platform count. If priority is `P1`, double it (platform count x 2).
8. total_test_passes = add up every test_passes. p1_count = how many specs have priority `P1`.
9. Check before answering: spec count equals feature count; total adds up; p1_count is right.

## Traps (Do Not Do These)

- Only OPEN CRASH bugs count. Ignore closed bugs, minor bugs, visual bugs, polish items and ticket counts.
- A bugfix with crash bugs is still `P1`, and its test_type stays `fix_verification`.
- Priority P1 is decided by crash bugs alone; a new feature with 0 crash bugs is `P2`, not `P1`.
- Only P1 doubles test_passes. P2 and P3 keep the platform count.
- Do not write feature titles, notes or explanations. Only the fields shown.
- Numbers are plain integers: `4`, not `"4"` and not `4.0`.
- Keep the feature order of the document, even if the ids are not sorted.
- Do not use area words as the id. The id is the ticket code such as `GD-81`.
- Do not wrap the answer in ``` fences.

## Example 1

Input:
From: Dana Whitfield (Design)
To: QA - attn Priya Raman, QA Lead
Subject: Specs for Build 0.9.4-rc2

Priya, these go into Build 0.9.4-rc2. Minor visual bugs are tracked elsewhere.

| ID | Feature | Area | Change | Platforms | Open crash bugs |
| FT-204 | Shield bash | combat | new feature | 3 | 0 |
| FT-211 | Lobby timeout | matchmaking | modified | 2 | 2 |
| FT-219 | Pause menu fix | menus | bugfix | 3 | 0 |

Work:
- FT-204: 0 crashes, new -> P2; new -> full_functional; combat -> gameplay_qa; passes 3.
- FT-211: 2 crashes -> P1; modified -> regression; matchmaking = multiplayer -> network_qa; passes 2 x 2 = 4.
- FT-219: 0 crashes, bugfix -> P3; fix_verification; menus -> ui_qa; passes 3.
- total 3 + 4 + 3 = 10; P1 count 1.

Output:
{"build_label": "Build 0.9.4-rc2", "qa_lead": "Priya Raman", "specs": [{"feature_id": "FT-204", "priority": "P2", "test_type": "full_functional", "qa_team": "gameplay_qa", "test_passes": 3}, {"feature_id": "FT-211", "priority": "P1", "test_type": "regression", "qa_team": "network_qa", "test_passes": 4}, {"feature_id": "FT-219", "priority": "P3", "test_type": "fix_verification", "qa_team": "ui_qa", "test_passes": 3}], "total_test_passes": 10, "p1_count": 1}

## Example 2

Input:
Harbor Light Studio - build handoff
Build: Nightly 2291. Send to Tomas Aldric (QA).
* GD-77 - reworked ambient mix, sound, ships on 4 platforms, crash bugs open: none, 5 closed
* GD-81 - bug fix for shadow flicker in lighting, 1 platform, 1 open crash bug

Output:
{"build_label": "Nightly 2291", "qa_lead": "Tomas Aldric", "specs": [{"feature_id": "GD-77", "priority": "P2", "test_type": "regression", "qa_team": "media_qa", "test_passes": 4}, {"feature_id": "GD-81", "priority": "P1", "test_type": "fix_verification", "qa_team": "media_qa", "test_passes": 2}], "total_test_passes": 6, "p1_count": 1}

## If a FIX: line comes back

Read the line, change only that field, and send the whole JSON object again.
