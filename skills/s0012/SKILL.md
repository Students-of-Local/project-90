---
name: s0012
description: Extract the fields of a food service expenditure; render.py decides the category and remaining budget.
---

# Food Service Budget Authorization Check

You only EXTRACT four values. Do NOT compute anything and do NOT pick a category:
the script `scripts/render.py` does the subtraction and the category.

## Output Format

Return one JSON object with exactly these keys:

{"expenditure": "<name as stated, lowercase>", "amount": <number>, "budget_remaining": <number>, "authorized": "yes" or "no"}

No markdown fences. No extra keys. No prose.

## Steps

1. expenditure: only the item name (e.g. "uniform aprons", "walk-in cooler repair"), lowercase.
   Leave out words like "Expenditure", "for", prices, and approval text.
2. amount: the cost/price/spend of the item, as a plain number (remove $ and commas: $2,274 -> 2274).
   Keep cents if given (12.50).
3. budget_remaining: the budget left/remaining/available BEFORE this item, plain number.
   Copy it as written; do not subtract.
4. authorized (check for a negation FIRST):
   - "no" if the text says "not authorized", "not approved", "unauthorized", "no approval",
     "without approval", or similar negation.
   - "yes" if the text says "authorized by" or "approved by" (with no negation).
   (Careful: "not authorized P. Nwosu" is "no" even though it contains the word authorized.)

## Traps (Do Not Do These)

- Do not swap amount and budget_remaining (the amount is the cost of the item).
- Do not subtract or compare numbers yourself, and do not change "no" to "yes" because the item is over budget or within budget; authorization comes only from the approval wording.
- Do not add a category or remaining_budget key.
- Do not put $ or text inside number values.
- Do not wrap output in ``` fences.

## Example

Input: ice machine filter | amount $2,226 | budget_remaining $2,464 | approved by L. Haverford
Output:
{"expenditure": "ice machine filter", "amount": 2226, "budget_remaining": 2464, "authorized": "yes"}

Input: Expenditure catering linens for $365 against a remaining budget of $4,734; this line is not authorized S. Tanaka.
Output:
{"expenditure": "catering linens", "amount": 365, "budget_remaining": 4734, "authorized": "no"}

The script then prints the final answer (category, expenditure, amount, remaining_budget).
