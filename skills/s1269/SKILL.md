---
name: s1269
description: Decide whether a policy change is needed from a policyholder letter and application excerpt, and state its premium and coverage effect.
---

# Policy Change Review (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys: change_needed, change_type, premium_change_usd, new_annual_premium_usd, effective_date, coverage_effect. No markdown fences, no prose.

## Steps

1. Read the letter. Find the requested change using the cue phrases in the facts.
2. Copy the requested effective date as YYYY-MM-DD.
3. Find the current limit on the application and the requested limit in the letter. Copy numbers as digits only (drop commas and dollar signs).
4. Find the premium rate per 1000 dollars in the rating table.
5. Compute the change in coverage and the premium change using the rules below.
6. Fill each key using the enum rules below.

## Enum Rules

- change_needed: "yes" only when the letter asks for a change; "no" for a no-request letter.
- change_type: coverage_increase when the requested limit is higher than the current limit; coverage_decrease when it is lower; address_correction or vehicle_or_property_update for those requests; none when no change is needed.
- coverage_effect: broadened when coverage goes up; narrowed when it goes down; unchanged when equal or no change.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Keep every digit when removing thousands separators: 200,000 becomes 200000.
- Copy the effective date exactly as YYYY-MM-DD.
- "Within" means the change is exactly at the limit, not merely near it.

## Examples

### Example 1
Input: Letter: "Please increase coverage to $300,000 effective 2026-04-01." Application limit $200,000. Rate $4 per 1000. Current premium $1200.
Output: {"change_needed":"yes","change_type":"coverage_increase","premium_change_usd":400.0,"new_annual_premium_usd":1600.0,"effective_date":"2026-04-01","coverage_effect":"broadened"}
