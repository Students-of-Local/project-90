---
name: s0116
description: Read a short underwriting note and output one JSON object that reduces the coverage limit for a substandard risk and sets the endorsement or rating surcharge.
---

# Substandard Risk Adjustment (Project 90, <= 3B Tier)

You get an underwriting note. It gives a policy number, a coverage limit,
a premium, a risk rating (acceptable / marginal / poor) and a hazard
(fire / flood / theft). Answer with ONE JSON object. Nothing else.

## Output Format

{"policy_number": "POL-00000", "risk_rating": "marginal", "new_coverage_limit": 0, "endorsement": "none", "rating_applied": "none", "new_premium": 0}

Exactly these 6 keys, in this order. No ``` fences, no extra words.

## Reference table (fixed, use it exactly)

| risk_rating | new_coverage_limit | endorsement | rating_applied | new_premium |
|---|---|---|---|---|
| acceptable | limit unchanged | none | none | premium unchanged |
| marginal | limit x 0.90 (take off 10%) | by hazard, see below | none | premium unchanged |
| poor | limit x 0.75 (take off a quarter) | none | surcharge_30 | premium x 1.30 (add 30%) |

Endorsement for a marginal risk, by hazard:
- fire -> protective_safeguards
- flood -> flood_exclusion
- theft -> theft_deductible

## Steps

1. Copy the policy number exactly as written (letters, dash, digits).
2. Find the risk rating: "acceptable risk", "marginal risk" or "poor risk". Write acceptable, marginal or poor.
3. Find the coverage limit and the premium (whole dollars). Ignore commas and $ signs.
4. Find the hazard word (fire, flood or theft). It matters only for marginal.
5. Fill the row of the table for the rating.
6. Do the arithmetic carefully. Round new_coverage_limit to a whole dollar. Round new_premium to 2 decimals.
7. Write numbers with no $ and no commas (example: 225000).
8. Output the JSON object only.

## Traps (Do Not Do These)

- Do not add an endorsement for acceptable or poor risks: write "none".
- Do not apply a surcharge to marginal risks: write "none".
- Do not change the premium for acceptable or marginal risks.
- Do not use the hazard for poor risks (the surcharge is used instead).
- Do not write numbers as strings. Do not add other keys.
- Do not invent other endorsement names.

## Examples

### Example 1 (poor)
Input:
Policy POL-20417 carries a coverage limit of $400,000 and an annual premium of $2,000. The underwriter classed it as a poor risk because of flood exposure.
Output:
{"policy_number": "POL-20417", "risk_rating": "poor", "new_coverage_limit": 300000, "endorsement": "none", "rating_applied": "surcharge_30", "new_premium": 2600}

### Example 2 (marginal)
Input:
POL-77310: limit $250,000, premium $1,800. This is a marginal risk; the main hazard is fire.
Output:
{"policy_number": "POL-77310", "risk_rating": "marginal", "new_coverage_limit": 225000, "endorsement": "protective_safeguards", "rating_applied": "none", "new_premium": 1800}

### Example 3 (acceptable)
Input:
POL-31559 has a $180,000 limit and a $950 premium. It is an acceptable risk with a theft concern.
Output:
{"policy_number": "POL-31559", "risk_rating": "acceptable", "new_coverage_limit": 180000, "endorsement": "none", "rating_applied": "none", "new_premium": 950}
