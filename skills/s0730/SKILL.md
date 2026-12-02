---
name: s0730
description: Verify key numbers and time codes in a film roll log and answer with one JSON verdict per clip.
---

# Verify Key Numbers and Time Codes (Project 90, <= 3B Tier)

The input is a roll log from the lab or the cutting room. It has a header (roll label, edge prefix, frame rate) and one row per clip with a key number in, key number out, timecode in and timecode out. Other columns (scene, take, notes) are noise: ignore them.

## Output Format

Reply with ONE JSON object. No ``` fences, no other words. Keys in this order:

{"roll": "<roll label>", "fps": <int>, "clips": [ {"clip": "<name>", "key_frames": <int>, "tc_frames": <int>, "key_check": "<enum>", "tc_check": "<enum>", "length_check": "<enum>", "clip_verdict": "<enum>"} ], "error_count": <int>, "reel_verdict": "<enum>"}

One entry in `clips` per log row, same order as the log.

## Steps (do them in order for every clip)

1. Copy `roll` character for character from the header (keep capitals, spaces), for example `Roll A014`. Copy `fps` as a number. Read the edge prefix (for example KJ23).
2. Copy `clip` character for character.
3. Key number looks like `KJ23 0456+08`: prefix `KJ23`, foot count `0456` (= 456), frame count `08` (= 8). Remove leading zeros when you do arithmetic.
4. `key_frames` = (foot_out - foot_in) * 16 + (frame_out - frame_in). Can be negative. 16 frames make one foot.
5. Timecode looks like `01:02:03:10` = HH:MM:SS:FF. Compute
   sec_diff = (HH_out - HH_in) * 3600 + (MM_out - MM_in) * 60 + (SS_out - SS_in)
   `tc_frames` = sec_diff * fps + (FF_out - FF_in). Can be negative.
6. `key_check`: take the FIRST rule that is true.
   - `bad_frame`: the frame count after the + is 16 or more in key in OR key out (a foot only has frames 00 to 15).
   - `wrong_prefix`: the prefix of key in OR key out is not exactly the roll's edge prefix (compare all 4 characters).
   - `out_not_after_in`: key_frames is 0 or less.
   - `ok`: none of the above.
7. `tc_check`: take the FIRST rule that is true.
   - `bad_field`: in timecode in OR out, HH is 24 or more, MM is 60 or more, SS is 60 or more, or FF is equal to or more than fps (at 24 fps, FF 24 is bad; at 25 fps, FF 25 is bad).
   - `out_not_after_in`: tc_frames is 0 or less.
   - `ok`: none of the above.
8. `length_check`: `match` only when key_frames and tc_frames are the same number, otherwise `mismatch`. Always compute it, even if a check above failed.
9. `clip_verdict`: `verified` only when key_check is `ok` AND tc_check is `ok` AND length_check is `match`. Otherwise `flag`. Note: a clip can have length_check `match` and still be `flag`.
10. `error_count` = number of clips whose clip_verdict is `flag`.
11. `reel_verdict`: `all_verified` when error_count is 0, otherwise `has_flags`.

## Traps (Do Not Do These)

- Do not use 24 as frames per foot: it is 16.
- Do not skip the prefix test: `KJ24` is not `KJ23`.
- Do not treat the out point as included: out minus in is the length, no +1.
- Do not change clip names or the roll label; copy them exactly.
- Do not write numbers as strings. Do not add keys. Do not add comments.
- A frame count of 15 is fine; 16 is bad. Foot counts are never bad.

## Example

Input:
ROLL LOG - Roll A014
Edge prefix: KJ23   Frame rate: 24 fps
Clip | Key in | Key out | TC in | TC out
A014_C001 | KJ23 0456+08 | KJ23 0461+03 | 01:02:03:10 | 01:02:06:13
A014_C002 | KJ23 0470+17 | KJ23 0475+02 | 01:02:10:00 | 01:02:14:00
A014_C003 | KJ24 0480+00 | KJ24 0483+08 | 01:03:00:00 | 01:03:02:08
A014_C004 | KJ23 0490+04 | KJ23 0492+04 | 01:04:10:05 | 01:04:11:29

Work:
- C001: key (461-456)*16 + (3-8) = 80-5 = 75. tc: sec_diff 3, 3*24 + (13-10) = 75. All fine: verified.
- C002: frame 17 is above 15: bad_frame. key (5)*16 + (2-17) = 65. tc 4*24 + 0 = 96. 65 is not 96: mismatch. flag.
- C003: prefix KJ24 is not KJ23: wrong_prefix. key 3*16 + 8 = 56. tc 2*24 + 8 = 56: match. Still flag.
- C004: key (2)*16 + 0 = 32, key ok. tc sec_diff 1, 24 + (29-5) = 48. FF 29 is 24 or more: bad_field. 32 is not 48: mismatch. flag.
- 3 clips flagged.

Output:
{"roll": "Roll A014", "fps": 24, "clips": [{"clip": "A014_C001", "key_frames": 75, "tc_frames": 75, "key_check": "ok", "tc_check": "ok", "length_check": "match", "clip_verdict": "verified"}, {"clip": "A014_C002", "key_frames": 65, "tc_frames": 96, "key_check": "bad_frame", "tc_check": "ok", "length_check": "mismatch", "clip_verdict": "flag"}, {"clip": "A014_C003", "key_frames": 56, "tc_frames": 56, "key_check": "wrong_prefix", "tc_check": "ok", "length_check": "match", "clip_verdict": "flag"}, {"clip": "A014_C004", "key_frames": 32, "tc_frames": 48, "key_check": "ok", "tc_check": "bad_field", "length_check": "mismatch", "clip_verdict": "flag"}], "error_count": 3, "reel_verdict": "has_flags"}

## Last check before answering

- Same number of clips as log rows, same order.
- Every clip_verdict agrees with its three checks; error_count agrees with the verdicts.
- Only the JSON object is in the reply.
