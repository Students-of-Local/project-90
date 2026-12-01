---
name: s0116
description: Read a short underwriting note, copy out five facts as JSON; a script computes the adjusted limit, endorsement and premium.
---

# Substandard Risk Adjustment

You get an underwriting note. It gives a policy number, a coverage limit,
a premium, a risk rating (acceptable / marginal / poor) and a hazard
(fire / flood / theft).

Your job is ONLY to copy the facts. Do NOT do any arithmetic. Do NOT
compute new limits or premiums: a script does that.

## Output Format

One JSON object, exactly these 5 keys, nothing else (no extra words):

{"policy_number": "POL-00000", "coverage_limit": 0, "base_premium": 0, "risk_rating": "marginal", "hazard": "fire"}

## Steps

1. policy_number: copy exactly as written (POL- and digits).
2. coverage_limit: the CURRENT limit from the note, whole dollars, no $ and no commas, unchanged.
3. base_premium: the CURRENT premium from the note, whole dollars, no $ and no commas, unchanged. Do not multiply it.
4. risk_rating: acceptable, marginal or poor (from "acceptable risk", "marginal risk", "poor risk").
5. hazard: fire, flood or theft. Always fill it, even for poor or acceptable risks.
6. Numbers are plain JSON numbers, not strings.

## Traps

- Do not reduce the limit yourself. Copy the original number.
- Do not add 30% yourself. Copy the original premium.
- Do not add other keys.

## Example

Input:
Policy POL-20417 carries a coverage limit of $400,000 and an annual premium of $2,000. The underwriter classed it as a poor risk because of flood exposure.

Output:
{"policy_number": "POL-20417", "coverage_limit": 400000, "base_premium": 2000, "risk_rating": "poor", "hazard": "flood"}

If you get a FIX message, correct the reply and send the JSON object again.
