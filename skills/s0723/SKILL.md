---
name: s0723
description: Read a video console QC sheet and output, per feed, the brightness, contrast and fidelity control moves as JSON.
---

# Video Console Regulation (Project 90, <= 3B Tier)

You get a console QC sheet with one row per transmission feed. For each feed you
regulate three things: brightness (black level), contrast (peak white level) and
fidelity (chroma level). Output one JSON object and nothing else.

## Output Format

No markdown fences, no extra words. Exactly this shape (one object per feed, in sheet order):

{"feeds":[{"feed_name":"<name>","brightness_action":"<raise|lower|hold>","brightness_amount":<number>,"contrast_action":"<raise|lower|hold>","contrast_amount":<number>,"fidelity_action":"<raise|lower|hold>","fidelity_amount":<number>,"status":"<on_spec|adjust>"}]}

## Rules (fixed numbers, same for every feed)

| Control | Reading to use | Target | hold range (both ends included) |
|---|---|---|---|
| brightness | black level (IRE) | 7.5 | 6.0 to 9.0 |
| contrast | peak white level (IRE) | 100.0 | 97.0 to 103.0 |
| fidelity | chroma level (reference = 100) | 100.0 | 95.0 to 105.0 |

For each control:
- `hold` = reading is inside the hold range (6.0 and 9.0 count as inside). Amount is `0`.
- `raise` = reading is BELOW the low end of the range. The control must go up.
- `lower` = reading is ABOVE the high end of the range. The control must go down.
- amount (when raise or lower) = distance from the reading to the TARGET, as a plain
  positive number, never negative. Example: reading 5.2, target 7.5, amount 2.3.
- `status` = `on_spec` only when all three actions are `hold`. Otherwise `adjust`.

## Steps

1. Find each feed row on the sheet. Ignore audio level, timecode, notes, preset names.
2. Copy `feed_name` character for character, with the original capitalization.
3. Take the three readings from that row: black level, peak white, chroma. Use the
   numbers as written. Never reuse numbers from the example.
4. Brightness uses the black level, contrast uses the peak white, fidelity uses the chroma level.
5. For each, compare the reading with its hold range and choose hold / raise / lower.
6. If raise or lower, subtract reading and target (big minus small) to get the amount.
   Keep one decimal at most (2.3, 9, 12.5).
7. Set status. Write the JSON for every feed, in the same order as the sheet.
8. Re-check: every hold has amount 0; every raise/lower has amount above 0.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not use the target as the edge of the hold range; use the ranges in the table.
- Do not put a minus sign on an amount. Direction lives in the action word.
- Do not swap readings between controls (black level is NOT contrast).
- Do not skip a feed and do not add feeds that are not on the sheet.
- Do not change the spelling or case of a feed name.

## Example

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer).
Take every value strictly from the current input.

Input:
CONSOLE QC SHEET - Studio Control 3
Feed | Black(IRE) | PeakWhite(IRE) | Chroma | Audio
Vesper Bay Morning Show | 5.2 | 101.5 | 88 | -20dB
Cobalt Hill Weather Cam | 7.0 | 109.0 | 103 | -18dB

Work:
- Vesper Bay Morning Show: black 5.2 is below 6.0 -> raise, 7.5 - 5.2 = 2.3.
  White 101.5 is inside 97.0-103.0 -> hold, 0. Chroma 88 is below 95 -> raise, 100 - 88 = 12.
  Status adjust.
- Cobalt Hill Weather Cam: black 7.0 inside -> hold, 0. White 109.0 is above 103.0 -> lower,
  109.0 - 100 = 9. Chroma 103 inside -> hold, 0. Status adjust.

Output:
{"feeds":[{"feed_name":"Vesper Bay Morning Show","brightness_action":"raise","brightness_amount":2.3,"contrast_action":"hold","contrast_amount":0,"fidelity_action":"raise","fidelity_amount":12,"status":"adjust"},{"feed_name":"Cobalt Hill Weather Cam","brightness_action":"hold","brightness_amount":0,"contrast_action":"lower","contrast_amount":9,"fidelity_action":"hold","fidelity_amount":0,"status":"adjust"}]}
