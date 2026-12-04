---
name: s0936
description: Complete and maintain time and attendance forms and inventory lists for a recreation program.
---

# Time and Attendance and Inventory Lists

You only COPY facts from the input. A script (render.py) does all the adding and comparing afterwards. Never add hours yourself.

## Output Format

Return one JSON object only, no fences, no prose, exactly these fields:

{"worker": "<name>", "shift_hours": [<number>, ...], "overtime_threshold": <number>, "total_hours": 0, "overtime_hours": 0, "items": [{"item": "<name>", "on_hand": <integer>, "minimum": <integer>, "status": "ok|low|missing"}]}

## Steps

1. worker: copy the worker name character for character, keeping capitalization (for example `Dana Pellerin`).
2. shift_hours: list every shift length from the input, one number per shift, in order. Do not add them up. Do not skip any. Keep decimals as written (`8.8` stays `8.8`).
3. overtime_threshold: the weekly limit number. It may be called "OT limit", "Overtime starts past ... weekly hours" or "Weekly overtime threshold".
4. total_hours and overtime_hours: always write 0. The script computes them.
5. items: one entry per inventory line, in the same order as the input.
   - item: copy the name character for character, original capitalization (for example `Badminton rackets`, `First aid kits`).
   - on_hand: the number after "counted".
   - minimum: the number after "reorder minimum".
   - status: "missing" if on_hand is 0; else "low" ONLY if on_hand is strictly smaller than minimum; else "ok". Equal counts are "ok" (10 with minimum 10 is ok; 8 with minimum 8 is ok).
6. One entry per inventory line only. Never put notes or reasoning inside item names.

## Traps

- No code fences, no extra text, no extra fields.
- Do not change item capitalization.
- Every inventory line has both a count and a minimum: do not mix them up.

## Example

Input: Time sheet - Harbor Supply Co. Employee: Dana Pellerin. Shift hours: 8, 9.5, 7. Weekly overtime threshold: 20 hours. Inventory audit: Volleyballs counted 4, reorder minimum 6; First aid kits counted 6, reorder minimum 6; Pool noodles counted 0, reorder minimum 3.

Output:
{"worker": "Dana Pellerin", "shift_hours": [8, 9.5, 7], "overtime_threshold": 20, "total_hours": 0, "overtime_hours": 0, "items": [{"item": "Volleyballs", "on_hand": 4, "minimum": 6, "status": "low"}, {"item": "First aid kits", "on_hand": 6, "minimum": 6, "status": "ok"}, {"item": "Pool noodles", "on_hand": 0, "minimum": 3, "status": "missing"}]}
