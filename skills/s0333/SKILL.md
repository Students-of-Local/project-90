---
name: s0333
description: Extract network segment sizing facts; render.py computes the required size and the grow/keep/shrink action.
---

# Adjust Network Sizes to Meet Demand

You do NOT do any arithmetic. You only copy facts from the input into JSON. A script computes required_units and action.

## Output Format

Return ONE JSON object with exactly these keys and nothing else:

{"segment": "<name>", "current_units": <integer>, "demand_units": <integer>, "target_utilization_percent": <number>, "growth_headroom_percent": <number>}

No markdown fences, no prose, no other keys.

## Steps

1. segment: the input usually starts "<Name> capacity review." The name is ONLY the words BEFORE "capacity review". Never write "capacity review" (or "review") in segment. Copy the name character for character, keeping capitalization (for example `Harbor Supply Co Floor 3`). Also leave out words like "Segment" unless part of the name.
2. current_units: the current / installed / provisioned size in units (ports). Plain integer.
3. demand_units: the measured peak demand in units. Plain integer. Do not confuse it with current_units.
4. target_utilization_percent: the utilization ceiling / cap / target maximum, as the number written in the input (60.0% -> 60.0). Do NOT divide by 100.
5. growth_headroom_percent: the growth headroom percent, as written (0.0 stays 0.0). Do NOT divide by 100.
6. If a number has thousands separators, keep every digit: `233,000` becomes `233000`.
7. Do not compute required_units or action; leave them out.

## Example 1

Input: Harbor Supply Co Floor 3 capacity review. Current size: 240 capacity units (ports). Measured peak demand: 198 units. Target maximum utilization: 75.0%. Growth headroom reserved: 10.0% of demand. Work out whether this segment must grow, can stay, or may shrink.

Output:
{"segment": "Harbor Supply Co Floor 3", "current_units": 240, "demand_units": 198, "target_utilization_percent": 75.0, "growth_headroom_percent": 10.0}

(The segment stops before "capacity review".)

## Example 2

Input: Peak load worksheet. Segment Westgate Core Link is provisioned at 96 units. Observed demand peaked at 30 units. The ceiling is 60.0 percent, and we add 0.0 percent headroom.

Output:
{"segment": "Westgate Core Link", "current_units": 96, "demand_units": 30, "target_utilization_percent": 60.0, "growth_headroom_percent": 0.0}

## If you get a FIX message

Read it, correct the named field in your JSON, and reply again with the whole JSON object.
