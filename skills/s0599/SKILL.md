---
name: s0599
description: Summarize pertinent legal or insurance details or statute sections from a reference excerpt into a fixed structured summary.
---

# Summarize Legal or Insurance Details (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else (no fences, no prose):

{"instrument": "<instrument name>", "jurisdiction": "<jurisdiction>", "section_label": "<section label>", "effective_year": <integer>, "coverage_limit": <number>, "exclusions": ["<item>", ...], "holding": "applies" | "does_not_apply" | "partial"}

## Steps

1. Find the instrument name exactly as printed. Copy it character for character with its original capitalization.
2. Find the jurisdiction exactly as printed. Copy it character for character.
3. Find the section or clause label exactly as printed (for example `Section 14.2(b)`).
4. Find the four-digit year the provision took effect. Output it as an integer.
5. Find the coverage limit. Remove thousands separators and keep every digit: `250,000` becomes `250000`. Count the digit groups: each comma stands for three more digits.
6. List every exclusion item in the order printed, each exactly as written, without bullets.
7. Set `holding` by these exact rules:
   - `applies` only when the text says the provision shall apply or is held to apply to the facts.
   - `does_not_apply` only when the text says it shall not apply or does not apply.
   - `partial` only when the text says it applies only in part.
   If the text does not match one of these, output `partial`.
8. Check that the output is valid JSON with all seven keys and no extra keys.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not lowercase or rewrite the instrument name, jurisdiction, or section label.
- Do not drop digits when removing commas from the coverage limit.
- Do not add keys not listed above.

## Examples

### Example 1
Input:
The Marlow Fire Policy, enacted in the State of Varn, provides at Section 14.2(b) that the coverage limit effective 2011 is 250,000 dollars. Exclusions: flood damage; intentional acts. The provision shall apply to the stated facts.
Output:
{"instrument": "Marlow Fire Policy", "jurisdiction": "State of Varn", "section_label": "Section 14.2(b)", "effective_year": 2011, "coverage_limit": 250000, "exclusions": ["flood damage", "intentional acts"], "holding": "applies"}
