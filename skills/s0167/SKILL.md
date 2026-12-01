---
name: s0167
description: Compute duty and tariff payments owed on a shipment from its declared value and stated rates.
---

# Customs Duty and Tariff Calculation

You only extract four facts from the input. A script (render.py) does all the arithmetic and rounding, so do NOT calculate anything yourself.

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:

{"shipment_id": "<id>", "declared_value": <number>, "duty_rate_percent": <number>, "tariff_rate_percent": <number>}

## Steps

1. shipment_id: copy the shipment identifier exactly as written (e.g. LX-8-002).
2. declared_value: the declared/stated value as a plain number (no currency word, no commas, no $).
3. duty_rate_percent: the ad valorem duty rate as written, as a percent number ("2.5%" -> 2.5, "15 percent" -> 15). Do not divide by 100.
4. tariff_rate_percent: the additional tariff rate, same way.
5. Use numbers, not strings, for the three numeric fields. Do not round or change any value.

## Traps

- Do not compute duty, tariff or totals; do not add extra keys.
- Do not mix up the duty rate and the tariff rate; read the labels.
- Do not wrap output in fences.
- Keep decimals exactly as in the input (999.99 stays 999.99).

## Example

Input: Shipment SH-1, declared value 1000, duty 5%, tariff 10%.
Output: {"shipment_id": "SH-1", "declared_value": 1000, "duty_rate_percent": 5, "tariff_rate_percent": 10}

If the script prints a FIX: line, correct the reply as it says and answer again.
