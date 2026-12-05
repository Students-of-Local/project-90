---
name: s1269
description: Decide whether a policyholder or agent request requires a policy change and state the resulting limit, deductible and premium effect.
---

# Policy Change Review (s1269, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order. No fences, no prose.

{"policy_number": "...", "change_needed": "yes|no", "change_type": "...", "new_limit_usd": 0, "new_deductible_usd": 0, "new_annual_premium_usd": 0.0, "premium_difference_usd": 0.0}

## Steps

1. Copy policy_number exactly as printed, with original capitalization.
2. Find the request in the letter or memo. Match its wording to a change_type using the cues. If the request says the policy stays as is, use no_change.
3. change_needed is "yes" only when change_type is not no_change.
4. new_limit_usd and new_deductible_usd are the proposed figures. If no change is requested, repeat the current figures.
5. new_annual_premium_usd = current_annual_usd multiplied by (1 + rate_change_percent / 100), rounded to 2 decimals.
6. premium_difference_usd = new_annual_premium_usd minus current_annual_usd, rounded to 2 decimals.
7. Remove thousands separators but keep every digit: 233,000 becomes 233000.

## Traps

- Do not wrap output in ``` fences.
- A rate change of 0 means the premium is unchanged; do not invent a surcharge.
- A decrease in coverage still uses the stated rate change, which may be negative.

## Examples

Input: Policy POL-40217 for Dana Whitfield. Letter of 2026-02-03 asks to raise the limit from 250,000 to 400,000. Deductible stays 500. Current premium 1180.00, rate change 12.5%.
Output: {"policy_number": "POL-40217", "change_needed": "yes", "change_type": "coverage_increase", "new_limit_usd": 400000, "new_deductible_usd": 500, "new_annual_premium_usd": 1327.5, "premium_difference_usd": 147.5}
