---
name: s0723
description: Classify each video console parameter (fidelity, brightness, contrast) of a transmission against its limit and give the regulation outcome.
---

# Regulate Video Transmission Parameters (Project 90, <= 3B Tier)

## Input

A console readout for one transmission lists three parameters: fidelity, brightness and contrast. Each has a reading and a configured limit.

## Output Format

Return ONLY a JSON object, no fences, no prose:

{"transmission_id": "<as written>", "channel": "<as written>", "fidelity_status": "within|above|below", "brightness_status": "within|above|below", "contrast_status": "within|above|below", "regulation_outcome": "regulated|adjust_required"}

## Steps

1. Copy transmission_id and channel exactly, with their original capitalization and suffixes.
2. For each parameter, compare reading to limit:
   - `within` only when reading equals limit exactly.
   - `above` when reading is greater than limit.
   - `below` when reading is less than limit.
   Note: `within` here means equal to the limit, not merely close to it.
3. regulation_outcome is `regulated` only when all three statuses are `within`; otherwise `adjust_required`.
4. Check every field before answering.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write a status other than within, above or below.
- Do not treat a reading slightly off the limit as within.
- Do not drop thousands separators incorrectly; keep every digit.

## Examples

### Example 1
Input: Transmission TX-4471 on channel Harbor Two. Fidelity reading 92.5 against limit 90.0. Brightness reading 70.0 against limit 70.0. Contrast reading 48.0 against limit 55.0.
Output:
{"transmission_id": "TX-4471", "channel": "Harbor Two", "fidelity_status": "above", "brightness_status": "within", "contrast_status": "below", "regulation_outcome": "adjust_required"}

### Example 2
Input: Transmission TX-1080 on channel Quillon Main. Fidelity 95.0 against 95.0. Brightness 60.0 against 60.0. Contrast 50.0 against 50.0.
Output:
{"transmission_id": "TX-1080", "channel": "Quillon Main", "fidelity_status": "within", "brightness_status": "within", "contrast_status": "within", "regulation_outcome": "regulated"}
