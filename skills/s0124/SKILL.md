---
name: s0124
description: Decide whether an entity's accounting method is appropriate and compliant with statute, returning a fixed JSON verdict.
---

# Accounting Method Compliance Check (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object with exactly these keys, no prose, no fences:

{"entity": "<entity name>", "method_category": "cash|accrual|hybrid", "verdict": "compliant|non-compliant", "reason": "<fixed reason>"}

## Steps

1. Find the entity name in the input. Copy it exactly into "entity".
2. Find the accounting method the entity used. Set "method_category" to cash, accrual, or hybrid.
3. Find what the statute requires. Compare it with the method used.
4. If they match, verdict is "compliant" and reason is "method matches statutory requirement".
5. If they differ, verdict is "non-compliant" and reason is "method differs from statutory requirement".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the four listed.
- Do not write free-text reasons; use only the two fixed reason strings.

## Examples

### Example 1
Input: Harbor Freight Partners reports on a cash basis, but the statute requires accrual.
Output: {"entity": "Harbor Freight Partners", "method_category": "cash", "verdict": "non-compliant", "reason": "method differs from statutory requirement"}

### Example 2
Input: Miller Grain Co uses the accrual method, which the statute requires.
Output: {"entity": "Miller Grain Co", "method_category": "accrual", "verdict": "compliant", "reason": "method matches statutory requirement"}
