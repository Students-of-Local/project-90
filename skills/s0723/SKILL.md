---
name: s0723
description: Read a master-control QC log and decide, for fidelity (chroma), brightness (black level) and contrast (peak white), whether to raise, lower or hold each video console control and what the new setting is. Output one JSON object.
---

# Video console regulation (Project 90, <= 3B Tier)

## Output Format

One JSON object, nothing else. No ``` fences, no comments, no extra words.

{"channel":"<feed name>","controls":[{"parameter":"fidelity","error":0,"action":"hold","new_setting":0},{"parameter":"brightness","error":0,"action":"hold","new_setting":0},{"parameter":"contrast","error":0,"action":"hold","new_setting":0}],"adjustments_needed":0,"status":"ready"}

- `controls` always has exactly 3 items, in this order: fidelity, brightness, contrast.
- Numbers are plain: `-6`, `4`, `7.5`. No unit, no `+` sign, no quotes.

## Which line is which (the log may be a table, a list or a sentence)

| parameter | other names in the log | the 4 numbers you need |
|---|---|---|
| fidelity | chroma level, color burst, chroma gain, saturation | reading, target, tolerance, setting |
| brightness | black level, pedestal, setup, lift | reading, target, tolerance, setting |
| contrast | peak white, white level, video gain, luma gain | reading, target, tolerance, setting |

- reading = the measured / as-found / scope value (waveform monitor or vectorscope, in IRE).
- target = the spec-sheet / facility standard value.
- tolerance = the number after `+/-`, `±` or `within` on the spec sheet. Use the number only.
- setting = the console panel / knob / fader position now (in steps).
- Ignore everything else: audio levels, sync, timecode, operator names, other feeds, times.
- channel = the feed name copied character for character (keep capital letters and digits), e.g. `Studio B Feed 2`.

## Steps (do them in order for each of the 3 parameters)

1. Find reading, target, tolerance, setting.
2. error = reading - target. It can be negative. Keep decimals (`7.5`).
3. Pick the action by this exact rule:
   - If the error without its minus sign is LESS THAN OR EQUAL TO the tolerance: `hold`. Equal to the tolerance is still `hold`.
   - Else if error is below 0 (reading too low): `raise`.
   - Else (error above 0, reading too high): `lower`.
4. new_setting:
   - `hold`: new_setting = setting (unchanged).
   - `raise` or `lower`: new_setting = setting - error. (1 step moves the reading 1 IRE, and a higher setting gives a higher reading.) This brings the reading exactly to the target, not just to the edge of the tolerance.
   - Check: error -6, setting 52 -> 52 - (-6) = 58. Error 4, setting 61 -> 61 - 4 = 57.
5. adjustments_needed = how many of the 3 actions are `raise` or `lower` (0 to 3).
6. status = `ready` if adjustments_needed is 0, otherwise `adjust`.
7. Write the JSON. Re-read it: 3 controls, right order, action matches the sign of error.

## Traps (Do Not Do These)

- Do not use the tolerance as the amount to move. Move by the full error.
- Do not call it `hold` when the error is bigger than the tolerance, even by a little.
- `raise`/`lower` describe the control and the reading, not the sign of the error: negative error = `raise`.
- Do not change the order of the three controls to match the log.
- Do not add keys such as units, notes or the time. Do not wrap in ``` fences.
- Do not drop decimals: `7.5` stays `7.5`, `20.5 + 2.5 = 23`.
- Do not read a target as a reading. The spec sheet holds targets and tolerances; the scope readout holds readings.

## Examples

### Example 1
Input:
MASTER CONTROL QC LOG - evening shift
Feed: Studio B Feed 2   Format: 1080i   Audio: -20 dBFS (ok)
Spec sheet (facility standard)
 Parameter            | Target | Tolerance
 Chroma level (burst) | 40     | +/-3 IRE
 Black level (pedestal)| 7.5   | +/-1
 Peak white (video gain)| 100  | +/-2
Scope readout 21:40: chroma burst 34 IRE; black level 7.5; peak white 104
Console panel positions: Chroma 52, Black 18, Gain 61

Work: fidelity error 34-40 = -6, 6 > 3, raise, 52+6 = 58. Brightness error 0, hold, 18. Contrast error 104-100 = 4, 4 > 2, lower, 61-4 = 57. Two adjustments.

Output:
{"channel":"Studio B Feed 2","controls":[{"parameter":"fidelity","error":-6,"action":"raise","new_setting":58},{"parameter":"brightness","error":0,"action":"hold","new_setting":18},{"parameter":"contrast","error":4,"action":"lower","new_setting":57}],"adjustments_needed":2,"status":"adjust"}

### Example 2 (decimals, error equal to the tolerance)
Input:
Remote Truck 4 - pre-air line-up. Vectorscope shows burst at 41.5 IRE (target 40, tolerance 1.5). Waveform: setup 5 IRE against a 7.5 target, tolerance 1. White clip reads 98, target 100, tolerance 2. Panel: chroma gain 48, pedestal 20.5, video gain 70.

Work: fidelity error 1.5, 1.5 <= 1.5, hold, 48. Brightness error 5-7.5 = -2.5, 2.5 > 1, raise, 20.5+2.5 = 23. Contrast error -2, 2 <= 2, hold, 70. One adjustment.

Output:
{"channel":"Remote Truck 4","controls":[{"parameter":"fidelity","error":1.5,"action":"hold","new_setting":48},{"parameter":"brightness","error":-2.5,"action":"raise","new_setting":23},{"parameter":"contrast","error":-2,"action":"hold","new_setting":70}],"adjustments_needed":1,"status":"adjust"}

### Example 3 (everything in range)
Input:
Feed Harbor Supply Co Promo Loop. Targets: chroma 40 (+/-2), black 7 (+/-1), white 100 (+/-3). Scope: chroma 39, black 7.5, white 101. Console: chroma 60, black 15, gain 44.

Output:
{"channel":"Harbor Supply Co Promo Loop","controls":[{"parameter":"fidelity","error":-1,"action":"hold","new_setting":60},{"parameter":"brightness","error":0.5,"action":"hold","new_setting":15},{"parameter":"contrast","error":1,"action":"hold","new_setting":44}],"adjustments_needed":0,"status":"ready"}
