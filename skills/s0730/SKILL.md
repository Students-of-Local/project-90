---
name: s0730
description: Verify key numbers and time codes for every clip of a cut list against a lab report and return one JSON object with a status pair per clip.
---

# Verify Key Numbers and Time Codes (Project 90, <= 3B Tier)

Follow the steps in order. Do not skip a clip. Output JSON only.

## Output Format

One JSON object, no ``` fences, no extra words before or after:

{"clips": [
{"clip_name": "<name>", "key_number_status": "<value>", "timecode_status": "<value>"},
{"clip_name": "<name>", "key_number_status": "<value>", "timecode_status": "<value>"}
]}

- One entry per clip, in the order of the CUT LIST (not the lab report order).
- clip_name: copy character for character, same capitals and spaces (`Harbor Pier Wide`).
- key_number_status is exactly one of: match, mismatch, malformed
- timecode_status is exactly one of: ok, invalid_code, out_before_in, duration_error

## Where to look in the input

- Header gives the frame rate, e.g. `24 fps`. Call it FPS (24, 25 or 30). Timecode is non-drop.
- Cut list: for each clip find its name, key number (may be labelled Key, Keykode, Edge, KN), IN, OUT and duration (Dur, Length).
- Lab report: the key number printed for the SAME clip name. Match by clip name, never by row position.
- Ignore notes, comments, reel headers and totals.

## Step A: key_number_status (decide first, stop at the first rule that fits)

A well-formed key number has exactly this shape: 2 CAPITAL letters, space, 2 digits, space, 4 digits, space, 4 digits, plus sign, 2 digits.
Example shape: `KJ 23 4567 8901+12`. Also the last 2 digits (the frame offset after +) must be 00 to 15.

1. Take the key number from the CUT LIST. If it breaks the shape (lowercase letter, letter O instead of zero, a group with too few or too many digits, a missing space or plus sign) or its offset is 16 or more: `malformed`.
2. Else compare with the lab key number character by character. Any difference at all (one digit, the offset, a letter): `mismatch`.
3. Else (identical): `match`.

Note: `mismatch` is used only when the cut-list key number is well-formed. A malformed number is always `malformed`, even if it also differs from the lab.

## Step B: timecode_status (stop at the first rule that fits)

A timecode is HH:MM:SS:FF. It is valid only if hours are 00-23, minutes 00-59, seconds 00-59 and frames 00 to FPS-1 (24 fps: frames 00-23; 25 fps: 00-24; 30 fps: 00-29).

1. If IN, OUT or the listed duration is not valid: `invalid_code`.
2. Turn each into total frames: total = ((HH*60 + MM)*60 + SS) * FPS + FF.
   If OUT total is less than or EQUAL to IN total: `out_before_in`.
3. Compute OUT total - IN total. If it is not equal to the listed duration total: `duration_error`.
4. Else: `ok`.

Names are everyday words but follow these rules exactly: `out_before_in` also covers OUT equal to IN. `duration_error` only applies after both codes are valid and OUT is later than IN.

## Steps

1. Read FPS from the header.
2. List the clip names from the cut list in order.
3. For each clip do Step A, then Step B. Write the arithmetic down briefly for yourself before answering.
4. Write the JSON object. Count: entries in output = clips in cut list.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not change clip name capitalization or spelling.
- Do not use any status word that is not in the lists above.
- Do not compare key numbers loosely: `8901+12` and `8901+13` are different.
- Do not forget that frame 24 is invalid at 24 fps (frames stop at 23).
- Do not drop a clip because it looks fine.

## Worked Example

Input:
CUT LIST - Reel 4 - 24 fps NDF
Harbor Pier Wide | KJ 23 4567 8901+12 | IN 01:02:03:04 | OUT 01:02:05:10 | DUR 00:00:02:06
Dock Crane Close | KJ 23 4567 8911+12 | IN 00:10:00:05 | OUT 00:10:03:30 | DUR 00:00:03:25
Net Loft Insert | kj 23 4570 0100+03 | IN 00:20:00:00 | OUT 00:20:02:00 | DUR 00:00:02:00
Boat Ramp Low | KJ 23 4575 2200+07 | IN 00:30:05:00 | OUT 00:30:05:00 | DUR 00:00:00:00
Salt Shed Door | KJ 23 4580 3300+15 | IN 00:40:00:00 | OUT 00:40:03:00 | DUR 00:00:02:20
LAB REPORT
Dock Crane Close: KJ 23 4567 8901+12
Harbor Pier Wide: KJ 23 4567 8901+12
Salt Shed Door: KJ 23 4580 3300+15
Boat Ramp Low: KJ 23 4575 2200+07
Net Loft Insert: KJ 23 4570 0100+03

Work:
- Harbor Pier Wide: key identical, match. IN = 3723*24+4 = 89356, OUT = 3725*24+10 = 89410, diff 54, DUR = 2*24+6 = 54, ok.
- Dock Crane Close: well-formed, lab has 8901 but cut has 8911, mismatch. OUT frames 30 is above 23, invalid_code.
- Net Loft Insert: lowercase kj, malformed. Times: IN 1200*24=28800, OUT 1202*24=28848, diff 48, DUR 48, ok.
- Boat Ramp Low: identical, match. OUT equals IN, out_before_in.
- Salt Shed Door: identical, offset 15 allowed, match. IN 2400*24 = 57600, OUT 2403*24 = 57672, diff 72, DUR = 2*24+20 = 68, duration_error.

Output:
{"clips": [
{"clip_name": "Harbor Pier Wide", "key_number_status": "match", "timecode_status": "ok"},
{"clip_name": "Dock Crane Close", "key_number_status": "mismatch", "timecode_status": "invalid_code"},
{"clip_name": "Net Loft Insert", "key_number_status": "malformed", "timecode_status": "ok"},
{"clip_name": "Boat Ramp Low", "key_number_status": "match", "timecode_status": "out_before_in"},
{"clip_name": "Salt Shed Door", "key_number_status": "match", "timecode_status": "duration_error"}
]}
