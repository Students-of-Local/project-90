---
name: s0730
description: Verify key numbers and time codes on a clip note and report the verified duration.
---

# Verify Time Codes (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no fences, no prose:

{"clip_name": "<clip name copied exactly>", "duration_seconds": <number>, "time_codes_consistent": <true or false>}

## Steps

1. Copy the clip name exactly as written.
2. Read the start time code and end time code (HH:MM:SS:FF).
3. Convert both to frame counts using the stated frame rate: frames = ((HH*60+MM)*60+SS)*fps+FF.
4. duration_seconds = (end_frames - start_frames) / fps, rounded to 3 decimals.
5. time_codes_consistent is true when the stated reported duration equals duration_seconds to within 0.05 seconds, otherwise false.

## Traps

- Do not wrap output in code fences.
- Do not add keys that are not in the schema.
- Do not invent a clip name.

## Example

Input: Clip Harbor_B_roll at 24 fps, start 01:00:10:00, end 01:00:12:12, reported 2.5 seconds.
Output: {"clip_name": "Harbor_B_roll", "duration_seconds": 2.5, "time_codes_consistent": true}
