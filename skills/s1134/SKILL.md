---
name: s1134
description: Summarize monitor-review feedback for desktop publishing work in progress, listing open modifications per item and counting items awaiting visual check.
---

# Monitor Feedback Review (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys and no markdown fences:

{"project_name": "<project title>", "items": [{"item_name": "<item>", "open_modifications": <integer>, "awaiting_visual_check": "yes" or "no"}], "total_awaiting_visual_check": <integer>}

## Steps

1. Find the project title in the log header. Copy it exactly, with its original capitalization. Drop the word Project if present.
2. For each work item, copy its name exactly, with its original capitalization.
3. Count open_modifications: the number of modification requests for that item not marked done.
4. Set awaiting_visual_check to "yes" when the item has a cue such as awaiting visual, needs monitor check, or verify on screen. Otherwise set it to "no". The cues visual confirmed, checked on screen, and no visual check mean "no".
5. total_awaiting_visual_check is the count of items whose value is "yes".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy names character for character, including their capitalization.
- Do not count a done modification as open.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input:
Project: Harbor Atlas 2026
Cover Spread A: fix kerning [open]; swap logo [done]; awaiting visual check
Index Pages: all corrections done; visual confirmed
Output:
{"project_name": "Harbor Atlas 2026", "items": [{"item_name": "Cover Spread A", "open_modifications": 1, "awaiting_visual_check": "yes"}, {"item_name": "Index Pages", "open_modifications": 0, "awaiting_visual_check": "no"}], "total_awaiting_visual_check": 1}
