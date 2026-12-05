---
name: s1269
description: Decide whether a policy change is needed from a policyholder or agent letter and the original application, and state the premium and coverage effect.
---

# Policy Change Review (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:
{"change_needed": "yes|no", "change_type": "...", "premium_effect": "increase|decrease|no_change|undetermined", "premium_change_amount": 0, "coverage_effect": "broader|narrower|unchanged", "effective_date": "YYYY-MM-DD"}

No markdown fences. No extra prose.

## Steps

1. Read the letter. Find the requested change.
2. Set change_needed to "yes" if the letter asks for a change. Set it to "no" if it only confirms existing terms.
3. Pick change_type from the cue words: "raise the limit" or "increase coverage" means coverage_increase. "lower the limit" or "reduce coverage" means coverage_decrease. "add driver" or "new named insured" means driver_or_insured_update. "new address" or "moved to" means address_or_contact_update. "sold the vehicle" or "new vehicle" means vehicle_or_property_update. If no change, use none.
4. Find the current premium and the quoted premium. Premium change amount = quoted premium minus current premium, copied as a plain number with no thousands separators (233,000 becomes 233000). If the letter gives no quoted premium, set premium_effect to undetermined and premium_change_amount to 0.
5. premium_effect is "increase" when the amount is greater than 0, "decrease" when less than 0, "no_change" when 0.
6. coverage_effect: "broader" for a coverage increase, "narrower" for a decrease, "unchanged" otherwise.
7. effective_date: copy the date from the letter as YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy the policy number and names with their original capitalization.
- Remove thousands separators but keep every digit: 233,000 is 233000.
- "no_change" means the premium difference is exactly 0, not that the change is small.
- Do not invent a quoted premium.

## Examples

### Example 1
Input: Please raise the limit on policy POL-204417. Current premium 1,180.00, quoted premium 1,392.40, effective 2026-04-01.
Output: {"change_needed": "yes", "change_type": "coverage_increase", "premium_effect": "increase", "premium_change_amount": 212.4, "coverage_effect": "broader", "effective_date": "2026-04-01"}

### Example 2
Input: Just confirming our address is unchanged. Policy POL-99120. No premium change requested.
Output: {"change_needed": "no", "change_type": "none", "premium_effect": "undetermined", "premium_change_amount": 0, "coverage_effect": "unchanged", "effective_date": ""}
