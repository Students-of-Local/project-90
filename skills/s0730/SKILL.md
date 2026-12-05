---
name: s0730
description: Verify key numbers and time codes for each clip on a reel check sheet by comparing the lab log with the read-back from the materials, and output one JSON object.
---

# Verify Key Numbers and Time Codes (Project 90, <= 3B Tier)

The input is a reel check sheet. It has a header (reel name and frame rate), a LOG
section (lab report / EDL: key number, TC in, TC out per clip) and a READ-BACK section
(what was read off the workprint edge or the tape window burn). Compare them clip by clip.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"reel": "<reel name>", "clips": [{"clip_id": "<id>", "key_status": "match", "timecode_status": "match", "verdict": "verified"}], "verified_count": 1}

- "reel": copy the reel name from the header character for character (keep capitals, e.g. `Reel 2 Night Harbor`). Do not add the fps.
- "clips": one object per clip, in the same order as the LOG. Copy clip_id exactly (e.g. `SC12-TK3`).
- "verified_count": how many clips have verdict "verified" (a whole number).

## Steps (do them for every clip)

1. Note the frame rate from the header (24, 25 or 30). The largest legal FF is that number minus 1.
2. KEY NUMBER. Take the log key number and the read-back key number. Ignore spaces only.
   Every letter, digit and the `+NN` frame offset must be identical.
   - identical -> key_status = "match"
   - anything different (one digit, a letter, the +NN part) -> "mismatch"
3. TIME CODE, part A: is the READ-BACK time code valid? Check both read-back TC in and TC out.
   A time code is written HH:MM:SS:FF (four 2-digit groups, colons). It is bad if:
   - MM is 60 or more, or SS is 60 or more, or
   - FF is the frame rate or more (at 24 fps, FF 24 to 99 is bad), or
   - it is not four 2-digit groups, or
   - TC out is not later than TC in (equal or earlier is bad).
   If any of these is true -> timecode_status = "invalid". Stop; do not do part B.
   NOTE: "invalid" here is NOT about the log. Only the read-back values are tested.
4. TIME CODE, part B (only if part A passed): compare read-back TC in with log TC in, and
   read-back TC out with log TC out, character for character.
   - both equal -> "match"
   - either different -> "mismatch"
5. VERDICT from the two statuses ("match" means exactly equal, nothing looser):
   - key match and timecode match -> "verified"
   - key mismatch and timecode match -> "fix_key_number"
   - key match and timecode mismatch OR invalid -> "fix_timecode"
   - key mismatch and timecode mismatch OR invalid -> "fix_both"
6. Count the "verified" verdicts for verified_count. Output the JSON.

## Traps (Do Not Do These)

- Do not skip clips or reorder them. One result per LOG clip.
- Do not treat a close key number as a match. `1234+08` and `1234+09` differ.
- Do not call a time code valid just because it matches the log: a read-back FF of 30 at 24 fps is "invalid" even if the log has the same text.
- Do not add fields, notes, or markdown. Do not write the key numbers or time codes in the output.
- Do not change capitalization of clip ids or the reel name.

## Example

Input:
REEL CHECK SHEET - Reel 2 Night Harbor - 24 fps
LAB LOG
Clip      Key number          TC in        TC out
SC12-TK3  KJ 23 4567 1234+08  01:02:10:05  01:02:18:12
SC12-TK4  KJ 23 4567 1250+02  01:03:00:00  01:03:07:10
SC14-TK1  KJ 23 4567 2001+00  01:05:00:00  01:05:09:10
SC15-TK2  KJ 23 4568 0010+11  01:06:20:08  01:06:25:00
READ-BACK (workprint edge / tape burn-in)
SC12-TK3  KJ 23 4567 1234+08  01:02:10:05  01:02:18:12
SC12-TK4  KJ 23 4567 1205+02  01:03:00:00  01:03:07:10
SC14-TK1  KJ 23 4567 2001+00  01:05:00:00  01:05:09:30
SC15-TK2  KJ 23 4568 0010+12  01:06:20:08  01:06:24:23

Work:
- SC12-TK3: keys identical; TCs valid and equal -> match, match, verified.
- SC12-TK4: 1250 vs 1205 differ -> mismatch; TCs equal and valid -> match -> fix_key_number.
- SC14-TK1: keys identical -> match; read-back out FF 30 is 24 or more -> invalid -> fix_timecode.
- SC15-TK2: +11 vs +12 -> mismatch; read-back TCs valid but out differs from log -> mismatch -> fix_both.
- verified_count = 1.

Output:
{"reel": "Reel 2 Night Harbor", "clips": [{"clip_id": "SC12-TK3", "key_status": "match", "timecode_status": "match", "verdict": "verified"}, {"clip_id": "SC12-TK4", "key_status": "mismatch", "timecode_status": "match", "verdict": "fix_key_number"}, {"clip_id": "SC14-TK1", "key_status": "match", "timecode_status": "invalid", "verdict": "fix_timecode"}, {"clip_id": "SC15-TK2", "key_status": "mismatch", "timecode_status": "mismatch", "verdict": "fix_both"}], "verified_count": 1}
