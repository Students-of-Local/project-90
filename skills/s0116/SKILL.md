---
name: s0116
description: Score a commercial property risk with the rating tables, cut the policy limit and add a premium surcharge when substandard, and list the required endorsements as JSON.
---

# Substandard Risk: Reduce Limit, Rate, Endorse (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences. No other text.

{"policy_no": "...", "insured": "...", "risk_points": 0, "risk_class": "standard", "revised_limit": 0, "revised_premium": 0.00, "endorsements": []}

- policy_no, insured: copied character for character from the worksheet (keep capital letters, hyphens, spaces).
- risk_points: whole number. revised_limit: whole number, no commas, no decimal point.
- revised_premium: number with 2 decimals, no $ and no commas.
- endorsements: list of codes from the fixed list below (can be empty []).

## Steps

1. Copy the policy number and the insured name exactly.
2. Find these facts in the worksheet (wording varies):
   construction, occupancy, fire protection class, losses in last 5 years, flood zone, requested limit, base premium.
   Remove commas in money: 500,000 becomes 500000 (keep every digit; each comma hides three digits).
3. Look up points in each table. Write the 4 numbers, then add them.

   Construction: masonry (or brick and block) = 0; metal (metal building, steel panel) = 5; frame (wood frame) = 15.

   Fire protection class: 1 to 4 = 0; 5 to 7 = 10; 8 to 10 = 20.

   Losses in last 5 years: 0 = 0; 1 = 10; 2 = 25; 3 or more = 40.

   Occupancy: office = 0; retail = 5; warehouse (or storage) = 10; restaurant (cooking) = 20.

4. risk_points = the sum of the 4 numbers.
5. risk_class from risk_points:
   - 0 to 29 = "standard" (NOT substandard: limit and premium stay unchanged).
   - 30 to 59 = "substandard_moderate".
   - 60 or more = "substandard_severe".
6. Decrease the value of the policy and apply the rating:
   - standard: revised_limit = limit; revised_premium = base premium.
   - substandard_moderate: revised_limit = limit x 0.85; revised_premium = base premium x 1.20.
   - substandard_severe: revised_limit = limit x 0.70; revised_premium = base premium x 1.40.
   Round the limit to a whole dollar and the premium to cents.
7. Endorsements. Add each code whose rule is true, in THIS order:
   1. coinsurance_90: when risk_class is not "standard".
   2. wind_hail_deductible: when construction is frame.
   3. flood_exclusion: when the worksheet says flood zone Yes (inside the special flood hazard area).
   4. cooking_suppression_warranty: when occupancy is restaurant.
   5. loss_control_plan: when losses in last 5 years is 2 or more.
   If none is true, use [].
8. Write the JSON object and nothing else.

## Traps (Do Not Do These)

- Do not reduce the limit or raise the premium for a "standard" risk.
- "standard" endorsements can still apply (for example frame construction still gets wind_hail_deductible).
- Do not invent endorsement codes. Do not repeat a code. Do not reorder them.
- Do not drop digits: 400,000 x 0.70 = 280000, not 28000.
- Do not add $ signs, commas, units or comments inside the JSON.
- Count only losses in the last 5 years. Use the base premium, not any other premium figure.
- Losses: the number of claims, not dollars.

## Examples

### Example 1 (standard)
Input:
UNDERWRITING WORKSHEET - Commercial Property
Policy no: CP-48213 | Insured: Harbor Supply Co
Building: masonry, used as warehouse. Fire protection class 3.
Loss runs (5 yrs): 0 losses. Flood zone: No.
Requested limit: $500,000. Base annual premium: $4,200.00

Work: masonry 0 + class 3 is 0 + 0 losses is 0 + warehouse 10 = 10 points. 10 is under 30, so standard. Nothing changes. No endorsement rule is true.

Output:
{"policy_no": "CP-48213", "insured": "Harbor Supply Co", "risk_points": 10, "risk_class": "standard", "revised_limit": 500000, "revised_premium": 4200.00, "endorsements": []}

### Example 2 (severe)
Input:
SUBMISSION FILE
Policy no: CP-77190 | Insured: Northgate Diner LLC
Wood frame building, restaurant with full-service cooking. Protection class 8.
Loss runs: 2 claims in past 5 years. Flood zone: Yes.
Requested limit: $400,000. Base premium: $6,850.50

Work: frame 15 + class 8 is 20 + 2 losses is 25 + restaurant 20 = 80 points. 80 is 60 or more, so substandard_severe. Limit 400000 x 0.70 = 280000. Premium 6850.50 x 1.40 = 9590.70. Endorsements: all five rules are true.

Output:
{"policy_no": "CP-77190", "insured": "Northgate Diner LLC", "risk_points": 80, "risk_class": "substandard_severe", "revised_limit": 280000, "revised_premium": 9590.70, "endorsements": ["coinsurance_90", "wind_hail_deductible", "flood_exclusion", "cooking_suppression_warranty", "loss_control_plan"]}

### Example 3 (moderate)
Input:
Policy no: CP-90255 | Insured: Lakeview Dental Group
Metal building, professional offices. Fire protection class 8.
Loss runs (5 yrs): 1 loss. Flood zone: No.
Requested limit: $250,000. Base annual premium: $1,800.00

Work: metal 5 + class 8 is 20 + 1 loss is 10 + office 0 = 35 points. 35 is 30 to 59, so substandard_moderate. Limit 250000 x 0.85 = 212500. Premium 1800.00 x 1.20 = 2160.00. Only coinsurance_90 applies.

Output:
{"policy_no": "CP-90255", "insured": "Lakeview Dental Group", "risk_points": 35, "risk_class": "substandard_moderate", "revised_limit": 212500, "revised_premium": 2160.00, "endorsements": ["coinsurance_90"]}
