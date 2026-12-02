---
name: s0946
description: Keep records documenting an animal's health, diet, or behavior from a written observation log.
---

# Animal Record Keeping (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:
{"animal_name": "...", "species": "...", "date": "YYYY-MM-DD", "health_status": "healthy|monitor|concern", "diet_item": "...", "diet_amount_g": 0, "behavior_note": "...", "behavior_category": "calm|active|agitated"}

No markdown fences. No extra keys. No prose before or after.

## Steps

1. Copy animal_name and species exactly as written, with original capitalization.
2. Copy the observation date as YYYY-MM-DD.
3. health_status: "healthy" for healthy/normal/no issues; "monitor" for monitor/watch/observe; "concern" for concern/abnormal/vet.
4. Copy diet_item exactly as written.
5. diet_amount_g: the grams fed as an integer. Remove thousands separators and keep every digit (1,250 becomes 1250).
6. Copy behavior_note exactly as written.
7. behavior_category: "calm" for calm/relaxed/settled; "active" for active/playful/energetic; "agitated" for agitated/restless/aggressive.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names or notes.
- Do not drop digits when removing commas.

## Examples

### Example 1
Input: Juniper, African grey parrot, 2026-02-10: healthy, pelleted mix 45 g, settled well during training.
Output:
{"animal_name": "Juniper", "species": "African grey parrot", "date": "2026-02-10", "health_status": "healthy", "diet_item": "pelleted mix", "diet_amount_g": 45, "behavior_note": "settled well during training.", "behavior_category": "calm"}

### Example 2
Input: Harbor Supply Co log: Rex, Border collie, 2026-03-01, concern, raw beef 1,250 g, restless and agitated at feeding.
Output:
{"animal_name": "Rex", "species": "Border collie", "date": "2026-03-01", "health_status": "concern", "diet_item": "raw beef", "diet_amount_g": 1250, "behavior_note": "restless and agitated at feeding.", "behavior_category": "agitated"}
