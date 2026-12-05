---
name: s0730
description: Verify key numbers and time codes on a film reel's conform check sheet, clip by clip, and return a strict JSON verdict with a release or hold.
---

# Verify Key Numbers and Time Codes (Project 90, <= 3B Tier)

Input: a check sheet for one reel or roll. It has a reel label, the film format
(35mm or 16mm), the timecode frame rate (fps), and one row per clip with:
log key number, key number read on the negative, timecode in, timecode out,
and the logged frame count (column may be called Dur, Frames, Length).
Output: ONE JSON object. No ``` fences, no extra words.

## Output Format

{"reel":"<reel label>","items":[
{"clip":"<name>","key_status":"...","key_offset_frames":0,"tc_status":"...","duration_frames":0,"verdict":"..."}
],"items_to_fix":0,"release":"hold"}

One item per sheet row, in sheet order. Never skip or merge rows.
Copy the reel label and each clip name character for character, same capital
letters, same spaces (`Harbor Rd 12A`, `Quillon Lab Roll 12`).
Numbers are plain JSON integers, no quotes.

## Steps

1. Read the header. Frames per foot (fpf): 35mm = 16, 16mm = 40.
   Read fps (24, 25 or 30).
2. For each row do the KEY CHECK, then the TIMECODE CHECK, then the verdict.

### KEY CHECK
A key looks like `KJ 23 4410+07`: prefix `KJ 23`, foot count 4410, frame count 07.
Take the log key and the negative key. Apply in this order, stop at the first hit:
- bad_frame_count: either key has a frame count (after the +) that is
  >= fpf (35mm: 16 or more; 16mm: 40 or more). key_offset_frames = 0.
- match: both keys are exactly identical. key_offset_frames = 0.
- prefix_differs: the prefixes (first 5 characters) are different.
  key_offset_frames = 0.
- count_differs: same prefix, different foot or frame count.
  position = foot * fpf + frame count, for each key.
  key_offset_frames = negative-key position minus log-key position
  (minus sign if the negative key is earlier).

### TIMECODE CHECK
Timecode is HH:MM:SS:FF. Check BOTH tc_in and tc_out first.
- invalid_code: any HH >= 24, MM >= 60, SS >= 60, or FF >= fps.
  duration_frames = 0.
- Otherwise frames = ((HH*60 + MM)*60 + SS) * fps + FF, for in and for out.
- out_before_in: out frames <= in frames. duration_frames = 0.
- Otherwise duration_frames = out frames - in frames.
  If it equals the logged frame count: tc_status ok.
  If not: tc_status duration_mismatch (duration_frames is still out minus in).
  Note: `ok` only means the computed length equals the logged length.

### VERDICT
- verdict = pass only if key_status is match AND tc_status is ok.
  Anything else = fix.
- items_to_fix = number of rows with verdict fix.
- release = release if items_to_fix is 0, otherwise hold.

## Traps (Do Not Do These)

- Do not compare keys by eye as "close enough". One changed digit differs.
- The invalid frame count test comes BEFORE match. `KJ 23 4430+18` on 35mm
  is bad_frame_count even if both keys are identical.
- Do not use the logged frame count to compute duration; compute out minus in.
- Seconds to frames multiply by fps (24, 25 or 30), not 60.
- Do not reorder, rename or drop clips. Do not add fields.
- Do not wrap the answer in ``` fences.

## Example 1
Input:
CONFORM CHECK SHEET  Reel R07  35mm 4-perf negative  transfer 24 fps
Clip | Log key | Neg key | TC in | TC out | Frames
Harbor Rd 12A | KJ 23 4410+07 | KJ 23 4410+07 | 01:02:10:05 | 01:02:12:05 | 48
Dock Pan 14 | KJ 23 4415+02 | KJ 23 4415+05 | 01:05:00:00 | 01:05:03:12 | 84
Alley Wide 3 | KJ 23 4420+12 | KJ 24 4420+12 | 01:07:00:10 | 01:07:01:30 | 44
Roof Tilt 9 | KJ 23 4430+03 | KJ 23 4430+18 | 01:09:05:00 | 01:09:04:10 | 20
Gate Close 2 | KJ 23 4440+00 | KJ 23 4440+00 | 01:10:00:00 | 01:10:01:06 | 32

Work: fpf 16, fps 24.
- Harbor Rd 12A: keys identical, match. 12:05 minus 10:05 = 2 s = 48. ok. pass.
- Dock Pan 14: same prefix. log 4415*16+2, neg 4415*16+5, offset +3. count_differs.
  3 s + 12 = 84 = logged, ok. fix.
- Alley Wide 3: prefixes KJ 23 vs KJ 24, prefix_differs, offset 0. FF 30 >= 24,
  invalid_code, duration 0. fix.
- Roof Tilt 9: frame count 18 >= 16, bad_frame_count. Out 04:10 is before in 05:00,
  out_before_in, duration 0. fix.
- Gate Close 2: match. 1 s + 6 = 30 frames, logged 32, duration_mismatch, 30. fix.

Output:
{"reel":"Reel R07","items":[
{"clip":"Harbor Rd 12A","key_status":"match","key_offset_frames":0,"tc_status":"ok","duration_frames":48,"verdict":"pass"},
{"clip":"Dock Pan 14","key_status":"count_differs","key_offset_frames":3,"tc_status":"ok","duration_frames":84,"verdict":"fix"},
{"clip":"Alley Wide 3","key_status":"prefix_differs","key_offset_frames":0,"tc_status":"invalid_code","duration_frames":0,"verdict":"fix"},
{"clip":"Roof Tilt 9","key_status":"bad_frame_count","key_offset_frames":0,"tc_status":"out_before_in","duration_frames":0,"verdict":"fix"},
{"clip":"Gate Close 2","key_status":"match","key_offset_frames":0,"tc_status":"duration_mismatch","duration_frames":30,"verdict":"fix"}
],"items_to_fix":4,"release":"hold"}

## Example 2
Input:
Lab report - Quillon Lab Roll 12 - 16mm negative - telecine 25 fps
Pier Walk 5 | log EN 07 0312+39 | read EN 07 0312+39 | 00:14:20:10 - 00:14:22:10 | dur 50
Porch Cu 8 | log EN 07 0318+10 | read EN 07 0317+30 | 00:15:00:00 - 00:15:04:00 | dur 100

Work: fpf 40, fps 25.
- Pier Walk 5: frame count 39 < 40, identical, match. 2 s * 25 = 50. ok. pass.
- Porch Cu 8: log 318*40+10 = 12730, read 317*40+30 = 12710, offset -20,
  count_differs. 4 s * 25 = 100, ok. fix.

Output:
{"reel":"Quillon Lab Roll 12","items":[
{"clip":"Pier Walk 5","key_status":"match","key_offset_frames":0,"tc_status":"ok","duration_frames":50,"verdict":"pass"},
{"clip":"Porch Cu 8","key_status":"count_differs","key_offset_frames":-20,"tc_status":"ok","duration_frames":100,"verdict":"fix"}
],"items_to_fix":1,"release":"hold"}
