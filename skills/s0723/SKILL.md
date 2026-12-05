---
name: s0723
description: Read a video transmission QC sheet and give the console BRIGHTNESS, CONTRAST and CHROMA adjustments (action, clicks, new setting) that bring the feed back to spec.
---

# Video Console Regulation (Project 90, <= 3B Tier)

You are a broadcast technician. The input is a transmission QC sheet: feed name,
video format, tolerances, console step sizes, current console panel settings and a
waveform monitor log. You decide how to turn three console controls:
BRIGHTNESS (black level), CONTRAST (white peak / gain), CHROMA (color fidelity).

## Output Format

One JSON object, nothing else. No ``` fences, no comments, no extra keys.

{"channel":"<feed name>","black_target_ire":<number>,
 "brightness":{"action":"raise|lower|hold","clicks":<int>,"new_setting":<int>},
 "contrast":{"action":"raise|lower|hold","clicks":<int>,"new_setting":<int>},
 "chroma":{"action":"raise|lower|hold","clicks":<int>,"new_setting":<int>},
 "status":"adjusted|in_spec"}

## Steps (do them in this order)

1. channel: copy the feed name exactly, same capitalization (for example `Harbor Sports Remote`).
2. Pick the LATEST reading in the waveform log: the biggest time HH:MM:SS.
   The log may be out of order. Look at all times, not only the last line.
   Use that line's black, white and chroma values. Ignore all other lines.
3. black_target_ire from the format:
   - 525-line NTSC -> 7.5
   - 625-line PAL -> 0.0
   - 1080i HD-SDI -> 0.0
   White target is always 100. Chroma target is always 100 (percent).
4. BRIGHTNESS: error = black_target - black.
   - If |error| <= tolerance (equal counts as OK) -> action `hold`, clicks 0, new_setting = current setting.
   - Else clicks = |error| / brightness step, rounded to the nearest whole number,
     halves go up (2.5 -> 3, 4.6 -> 5). Clicks is at least 1.
     error > 0 -> `raise`, new_setting = current + clicks.
     error < 0 -> `lower`, new_setting = current - clicks.
5. Brightness moves white too. brightness_change = clicks x brightness step, positive for
   raise, negative for lower, 0 for hold. white_after = white + brightness_change.
6. CONTRAST: error = 100 - white_after. Same rule as step 4, using tolerance and the
   contrast step. `raise` adds clicks to the current CONTRAST setting, `lower` subtracts.
7. CHROMA: error = 100 - chroma. Same rule as step 4, using the chroma tolerance and
   the chroma step. Chroma is not affected by the other two controls.
8. status = `in_spec` only when all three actions are `hold`. Otherwise `adjusted`.
9. Write the JSON. Numbers are plain: no units, no % sign, no thousands commas.

## Traps (Do Not Do These)

- Do not average the readings. Do not use the last printed line unless it has the latest time.
- Do not forget step 5: the white error for CONTRAST uses white_after, not the raw white.
- `hold` means inside tolerance (error equal to the tolerance is also hold). clicks must be 0 then.
- `raise` means the setting number goes up; `lower` means it goes down.
- Do not leave out `black_target_ire`. Do not add other fields.
- The % sign and `IRE` are not part of numbers.

## Example 1

Input:
TRANSMISSION QC SHEET - Master Control 2
Feed: Harbor Sports Remote
Format: 525-line NTSC
Spec tolerance: black/white +-1.0 IRE, chroma +-3%
Console steps per click: BRIGHTNESS 0.5 IRE, CONTRAST 1.0 IRE, CHROMA 2%
Console panel now: BRIGHTNESS 12, CONTRAST 40, CHROMA -3
Waveform monitor log (time, black IRE, white IRE, chroma):
14:02:10  black 8.5  white 98.0  chroma 96%
14:12:40  black 9.5  white 97.0  chroma 90%
14:07:25  black 9.0  white 97.5  chroma 93%

Work:
- Latest time is 14:12:40: black 9.5, white 97.0, chroma 90.
- NTSC -> black target 7.5. Error = 7.5 - 9.5 = -2.0. |2.0| > 1.0. Clicks = 2.0 / 0.5 = 4. lower. 12 - 4 = 8.
- brightness_change = -4 x 0.5 = -2.0. white_after = 97.0 - 2.0 = 95.0.
- CONTRAST error = 100 - 95.0 = 5.0 > 1.0. Clicks = 5.0 / 1.0 = 5. raise. 40 + 5 = 45.
- CHROMA error = 100 - 90 = 10 > 3. Clicks = 10 / 2 = 5. raise. -3 + 5 = 2.

Output:
{"channel":"Harbor Sports Remote","black_target_ire":7.5,"brightness":{"action":"lower","clicks":4,"new_setting":8},"contrast":{"action":"raise","clicks":5,"new_setting":45},"chroma":{"action":"raise","clicks":5,"new_setting":2},"status":"adjusted"}

## Example 2 (everything in tolerance)

Input:
QC SHEET  Feed: Quillon Depot Cam 3   Format: 1080i HD-SDI
Tolerance: black/white +-1.0 IRE, chroma +-3%
Steps per click: BRIGHTNESS 0.5 IRE, CONTRAST 1.0 IRE, CHROMA 2%
Panel: BRIGHTNESS 5, CONTRAST 22, CHROMA 0
Log:
09:15:00  black 0.4  white 99.5  chroma 101%
09:10:00  black 3.0  white 91.0  chroma 80%

Work: latest 09:15:00. HD target 0.0. Error -0.4 -> hold. white_after = 99.5 (no change).
Contrast error 0.5 -> hold. Chroma error -1 -> hold.

Output:
{"channel":"Quillon Depot Cam 3","black_target_ire":0.0,"brightness":{"action":"hold","clicks":0,"new_setting":5},"contrast":{"action":"hold","clicks":0,"new_setting":22},"chroma":{"action":"hold","clicks":0,"new_setting":0},"status":"in_spec"}

## Example 3 (rounding)

Feed: Northgate Evening News, 625-line PAL, tolerance 0.5 IRE and 2%, steps BRIGHTNESS 0.5, CONTRAST 2.0, CHROMA 1%,
panel BRIGHTNESS -2, CONTRAST 18, CHROMA 4, latest reading black 2.3 white 104.0 chroma 97%.
- Brightness: error 0.0 - 2.3 = -2.3; 2.3/0.5 = 4.6 -> 5 clicks, lower, -2 - 5 = -7. change = -2.5.
- white_after = 101.5. Contrast error = -1.5 > 0.5; 1.5/2.0 = 0.75 -> 1 click, lower, 18 - 1 = 17.
- Chroma error 3 > 2; 3 clicks, raise, 4 + 3 = 7.

Output:
{"channel":"Northgate Evening News","black_target_ire":0.0,"brightness":{"action":"lower","clicks":5,"new_setting":-7},"contrast":{"action":"lower","clicks":1,"new_setting":17},"chroma":{"action":"raise","clicks":3,"new_setting":7},"status":"adjusted"}
