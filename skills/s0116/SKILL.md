---
name: s0116
description: Extract the facts from a commercial property underwriting worksheet as JSON; render.py scores the risk, adjusts limit and premium and lists endorsements.
---

# Substandard Risk: extract the facts

You do NOT do any arithmetic. You only read the worksheet and copy facts into one JSON object. A script (render.py) computes points, class, limit, premium and endorsements from your facts.

## Output Format

Reply with ONE JSON object. No ``` fences. No other text.

{"policy_no": "...", "insured": "...", "construction": "masonry", "occupancy": "office", "protection_class": 1, "loss_count": 0, "flood_zone": "not_in_flood_zone", "coverage_limit": 0, "base_premium": 0.0}

Use exactly these 9 keys and no others.

## Steps

1. policy_no: copy character for character (for example CP-31000), keep capitals and hyphen.
2. insured: copy the business name character for character with its original capitals and spaces (for example Harbor Supply Co). Do NOT copy the full stop that ends the sentence: "Bayview Hardware Inc." becomes "Bayview Hardware Inc". Ignore words like "Insured:" or "Submission for".
3. construction: one of three words.
   - "masonry": the worksheet says masonry or brick and block.
   - "frame": wood frame or frame construction.
   - "metal": metal building or steel panel.
4. occupancy: one of four words.
   - "office": office or professional offices.
   - "retail": retail or retail store.
   - "warehouse": warehouse or storage.
   - "restaurant": restaurant or full-service cooking.
   Use the Occupancy sentence only, not the insured's name (a name like "Ridgeline Storage LP" says nothing about occupancy).
5. protection_class: the whole number after "Public protection class" or "Fire protection class".
6. loss_count: the number of claims (or losses) in the last 5 years. A whole number. Not dollars.
7. flood_zone: one of two values.
   - "in_flood_zone": "Flood zone: Yes" or "inside the special flood hazard area".
   - "not_in_flood_zone": "Flood zone: No" or "outside the special flood hazard area".
   Note: "outside" means NOT in the zone.
8. coverage_limit: the requested limit as a whole number with no $ and no commas. Keep every digit: 500,000 becomes 500000; 233,000 becomes 233000 (each comma stands for three more digits).
9. base_premium: the BASE annual premium as a plain number, no $ and no commas: $4,200.00 becomes 4200.00.
10. Write the JSON object and nothing else.

## Traps

- Do not add risk_points, risk_class, revised_limit, revised_premium or endorsements. The script does that.
- Do not drop digits in the limit.
- Do not put a period after the insured name.
- Enum words must be exactly as listed (lowercase, underscores).

## Example 1

Input:
UNDERWRITING WORKSHEET - Commercial Property
Policy no: CP-48213 | Insured: Harbor Supply Co
Building: brick and block, used as storage. Fire protection class 3.
Loss runs (5 yrs): 0 losses. Flood zone: No.
Requested limit: $500,000. Base annual premium: $4,200.00

Output:
{"policy_no": "CP-48213", "insured": "Harbor Supply Co", "construction": "masonry", "occupancy": "warehouse", "protection_class": 3, "loss_count": 0, "flood_zone": "not_in_flood_zone", "coverage_limit": 500000, "base_premium": 4200.00}

## Example 2

Input:
Policy no: CP-77190 | Insured: Northgate Diner LLC.
Wood frame building, restaurant with full-service cooking. Protection class 8.
Loss runs: 2 claims in past 5 years. inside the special flood hazard area.
Requested limit: $400,000. Base premium: $6,850.50

Output:
{"policy_no": "CP-77190", "insured": "Northgate Diner LLC", "construction": "frame", "occupancy": "restaurant", "protection_class": 8, "loss_count": 2, "flood_zone": "in_flood_zone", "coverage_limit": 400000, "base_premium": 6850.50}

## If render.py answers with a FIX: line

Correct the named field in your JSON and reply again with the full object.
