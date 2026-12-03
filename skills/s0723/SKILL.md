---
name: s0723
description: Compare video console fidelity, brightness and contrast readings with targets and tolerances, and report status and correction.
---

# Video Console Regulation (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `console`, `channel`, `adjustments`. `adjustments` is a list with one object per parameter, keys `name`, `status`, `correction`. No markdown fences, no prose.

## Steps

1. Copy `console` and `channel` exactly as written, keeping capitalization.
2. For each parameter, compute deviation = reading minus target.
3. If |deviation| is less than or equal to tolerance, status is `within` and correction is 0.
   Status `within` holds only when |deviation| equals or is less than tolerance. It is not the everyday sense of "nearly right".
4. If deviation is greater than tolerance, status is `above` and correction is -deviation.
5. If deviation is less than negative tolerance, status is `below` and correction is -deviation.
6. Keep numbers as plain numbers, no units or separators.

## Traps

- Do not wrap output in fences.
- Do not drop any parameter.
- Keep the sign of the correction exactly as computed.

## Example

Input: console VC-4 Console, channel Harbor Feed, fidelity reading 92.5 target 95.0 tolerance 2.0.
Output:
{"console": "VC-4 Console", "channel": "Harbor Feed", "adjustments": [{"name": "fidelity", "status": "within", "correction": 0}]}
