---
name: s0730
description: Verify key numbers and timecodes in a film conform/cut list and report per-shot frame counts and status as JSON.
---

# Verify Key Numbers and Time Codes (Project 90, <= 3B Tier)

The input is a cut list: a header with film gauge and frame rate, then one row per shot:
`Clip | TC in | TC out | Key in | Key out`. Rows may have extra columns or notes; ignore those.

## Output Format

Reply with ONE JSON object, no ``` fences, no other text:

{"frames_per_foot":16,"clips":[{"clip":"NAME","tc_frames":40,"key_frames":40,"status":"ok"}],"flagged_count":0}

One entry in "clips" per row, in the same order as the input.

## Steps

1. Gauge: `35mm` means frames_per_foot = 16. `16mm` means frames_per_foot = 40.
2. Frame rate FPS = the number before `fps` in the header.
3. For each row, copy the clip name character for character (keep capitals, spaces, digits).
4. Timecode is HH:MM:SS:FF. It is INVALID if MM >= 60, or SS >= 60, or FF >= FPS (FF equal to FPS is invalid), or HH >= 24.
   Frames of a timecode = ((HH*60 + MM)*60 + SS) * FPS + FF.
   tc_frames = frames(TC out) - frames(TC in). If either timecode is invalid, or the result is 0 or negative, tc_frames = -1.
5. Key number is `PREFIX FEET+FR`, for example `KJ 23 0100+04`: prefix `KJ 23`, feet `0100`, frames `04`.
   It is INVALID if FR >= frames_per_foot (35mm: FR 16 or more; 16mm: FR 40 or more).
   Frames of a key = FEET * frames_per_foot + FR (FEET has leading zeros; 0100 is one hundred).
   key_frames = frames(key out) - frames(key in). If either key is invalid, or the result is 0 or negative, key_frames = -1.
6. status = the FIRST rule that is true, checked in this order:
   - `invalid_timecode`: tc_frames is -1.
   - `invalid_key_number`: key_frames is -1.
   - `key_prefix_mismatch`: the prefix (letters and 2 digits) of key in differs from key out.
   - `length_mismatch`: tc_frames is not equal to key_frames.
   - `ok`: none of the above.
   Note: `invalid_timecode` means a bad timecode value or out not after in, not only a typo.
7. flagged_count = number of clips whose status is not `ok`.
8. Compute carefully; do the multiplication and subtraction digit by digit.
   Even when a row is flagged, still give the other frame count if it is valid.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add explanation.
- Do not drop, add or reorder clips. Do not change the clip name.
- Key frames use frames_per_foot (16 or 40), not FPS. Timecode uses FPS, not 16 or 40.
- Leading zeros: `0207` is 207, so 207*16 = 3312 for 35mm.
- Use -1, not 0, for a frame count that cannot be computed.
- A status is exactly one of: ok, invalid_timecode, invalid_key_number, key_prefix_mismatch, length_mismatch.

## Example 1

Input:
Cut list - Harbor Supply Co reel 4. Gauge: 35mm 4-perf. Frame rate: 24 fps.
Harbor Wide 03 | 01:00:10:12 | 01:00:12:04 | KJ 23 0100+04 | KJ 23 0102+12
Dock Insert 7 | 01:02:00:00 | 01:02:05:00 | KJ 23 0200+00 | KJ 23 0207+09
Pier Cutaway | 01:10:04:02 | 01:10:06:26 | KJ 23 0300+00 | KJ 23 0300+08
Rail Yard 2 | 01:05:00:00 | 01:05:01:00 | KJ 23 0400+00 | KL 23 0401+08

Work:
- Harbor Wide 03: TC 252 to 292 = 40. Keys 1604 to 1644 = 40. Equal, ok.
- Dock Insert 7: TC 5 s = 120. Keys 3200 to 3321 = 121. Not equal, length_mismatch.
- Pier Cutaway: FF 26 >= 24, invalid timecode, tc_frames -1. Keys 0 to 8 = 8.
- Rail Yard 2: 24 and 24, but prefix KJ 23 vs KL 23, key_prefix_mismatch.

Output:
{"frames_per_foot":16,"clips":[{"clip":"Harbor Wide 03","tc_frames":40,"key_frames":40,"status":"ok"},{"clip":"Dock Insert 7","tc_frames":120,"key_frames":121,"status":"length_mismatch"},{"clip":"Pier Cutaway","tc_frames":-1,"key_frames":8,"status":"invalid_timecode"},{"clip":"Rail Yard 2","tc_frames":24,"key_frames":24,"status":"key_prefix_mismatch"}],"flagged_count":3}

## Example 2

Input:
Negative conform. 16mm. 25 fps.
Mill Pond 01 | 10:00:00:10 | 10:00:02:00 | KS 08 0050+10 | KS 08 0051+10
Weir Gate | 10:03:00:00 | 10:03:01:00 | KS 08 0070+45 | KS 08 0071+10

Work: 16mm so frames_per_foot = 40.
- Mill Pond 01: TC 10 to 50 = 40. Keys 2010 to 2050 = 40. ok.
- Weir Gate: TC 25. Key in FR 45 >= 40, invalid, key_frames -1. invalid_key_number.

Output:
{"frames_per_foot":40,"clips":[{"clip":"Mill Pond 01","tc_frames":40,"key_frames":40,"status":"ok"},{"clip":"Weir Gate","tc_frames":25,"key_frames":-1,"status":"invalid_key_number"}],"flagged_count":1}
