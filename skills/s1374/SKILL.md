---
name: s1374
description: Compute final text size and page position for each text block on a page layout job sheet.
---

# Prepress Text Size and Page Layout (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `page` and `blocks`. No markdown fences, no prose.

{"page": "<page label exactly as written>", "blocks": [{"block": "<block name exactly as written>", "final_size_pt": <number>, "position": "top|middle|bottom"}]}

## Steps

1. Read the page label and copy it exactly, including capitalization.
2. For each text block, copy its name exactly, including capitalization.
3. final_size_pt = start point size + requested change. Keep the sign of the change.
4. position is the placement stated for that block: top, middle, or bottom.
5. Keep one entry per block, in input order.

## Traps (Do Not Do These)

- Do not change capitalization of block names (`Harbor Supply Co notice` stays as written).
- Do not add units to numbers; final_size_pt is a plain number.
- Do not wrap output in fences.

## Examples

### Example 1
Input: Page label `Page 4`. Block `Harbor Supply Co notice` starts at 10 pt, change +2.5, placed at top.
Output: {"page": "Page 4", "blocks": [{"block": "Harbor Supply Co notice", "final_size_pt": 12.5, "position": "top"}]}

### Example 2
Input: Page label `Page 7`. Block `Quillon Depot schedule` starts at 9 pt, change -1, placed at bottom.
Output: {"page": "Page 7", "blocks": [{"block": "Quillon Depot schedule", "final_size_pt": 8, "position": "bottom"}]}
