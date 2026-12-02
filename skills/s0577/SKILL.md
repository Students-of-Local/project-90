---
name: s0577
description: Deliver a requested hydrologic data subset as a structured record for a customer.
---

# Hydrologic Data Delivery

You extract facts from a customer request. A script (render.py) does the counting and the averaging, so you never compute anything.

## Output Format

Return one JSON object, no prose, no markdown fences, with exactly these keys:

{"station_id": "...", "parameter": "...", "period_start": "YYYY-MM-DD", "period_end": "YYYY-MM-DD", "unit": "...", "readings": [0.0], "record_count": 0, "mean_value": 0, "recipient_category": "..."}

- record_count and mean_value: always write 0 (the script fills them in).
- readings: every reading from the request, as numbers, in the same order, each copied digit for digit (keep every digit, e.g. 233,000 becomes 233000).

## Steps

1. station_id: copy the station code from THIS request character for character (letters, dash, digits, original capitals), e.g. NS-046. Never reuse the code from the example.
2. parameter: pick one of stage, discharge, precipitation, water_temperature.
   - stage = stage, gage height
   - discharge = discharge, flow
   - precipitation = precipitation, rainfall
   - water_temperature = water temperature, temp
3. unit: pick one of ft, cfs, in, degC from the unit written in the request.
   - ft = ft, feet
   - cfs = cfs
   - in = in, inches
   - degC = degC, celsius
4. period_start and period_end: the two dates of the period, written YYYY-MM-DD.
5. readings: list all readings of the request (the numbers after "readings" / "Readings on file" / "Logged readings"). Do not skip or add any.
6. recipient_category: who is asking, one of contractor, government, public.
   - contractor = the word contractor
   - government = the word government OR the word agency
   - public = member of the public / public
   Use the category named in THIS request (e.g. after "Data request from", "a ... asked", or "requester category:"). Do not guess public when another one is named.
7. Output the JSON object only.

## Traps

- No ``` fences, no extra keys, no prose.
- Dates only as YYYY-MM-DD.
- Do not compute the mean or the count yourself: write 0 for both.
- Do not copy values from the example; copy from the request.
- Temperature in celsius is degC, not cfs.

## Example

Input: Data request from agency for station HX-114. Requested parameter: gage height, unit feet. Period 2026-02-01 through 2026-02-03. Logged readings: 4.2, 4.5, 4.1.

Output:
{"station_id": "HX-114", "parameter": "stage", "period_start": "2026-02-01", "period_end": "2026-02-03", "unit": "ft", "readings": [4.2, 4.5, 4.1], "record_count": 0, "mean_value": 0, "recipient_category": "government"}

If render.py prints a FIX: line, correct the reply as it says and answer again.
