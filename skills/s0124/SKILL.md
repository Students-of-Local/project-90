---
name: s0124
description: Judge whether accounting methods in a described system or records are appropriate and compliant with cited statutory provisions, returning a fixed JSON verdict.
---

# Examine Accounting Methods for Appropriateness and Compliance (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else. No markdown fences, no prose before or after.

{"appropriate": <true|false>, "compliant": <true|false>, "methods_reviewed": [<strings>], "provisions_cited": [<strings>], "rationale": "<one or two sentences>"}

## Steps

1. Read the input. List every accounting method mentioned (for example cash basis, accrual basis, inventory valuation, depreciation method, revenue recognition). Copy each name as written into methods_reviewed.
2. List every statutory provision or code section mentioned in the input. Copy each citation as written into provisions_cited. If none is mentioned, use an empty array.
3. Decide appropriateness: is each method suited to the nature of the business and the income it reports? If the input gives no reason to doubt it, set appropriate to true. If the input shows a method that distorts income or does not fit the business, set appropriate to false.
4. Decide compliance: does each method follow the cited provisions? If a provision requires a method the taxpayer did not use, or forbids the method used, set compliant to false. If no provision conflicts, set compliant to true.
5. Write rationale in one or two sentences that name the decisive method or provision.
6. Check the output: it is one JSON object, booleans are lowercase true/false, arrays are arrays of strings, and no keys are added.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences.
- Do not put booleans in quotes. Write true, not "true".
- Do not invent provisions or methods that are not in the input.
- Do not set compliant to true just because appropriate is true, or the reverse.
- Do not add keys beyond the five listed.

## Examples

### Example 1
Input: A retailer with inventory above $10 million uses the cash method for its federal return and records purchases when paid.
Output:
{"appropriate": false, "compliant": false, "methods_reviewed": ["cash method"], "provisions_cited": [], "rationale": "A retailer with inventory above the gross receipts threshold may not use the cash method for purchases and sales, so the method is inappropriate and noncompliant."}

### Example 2
Input: A small consultancy with $200,000 gross receipts uses the cash method. The cited provision permits cash accounting for qualifying small businesses.
Output:
{"appropriate": true, "compliant": true, "methods_reviewed": ["cash method"], "provisions_cited": ["qualifying small business cash-method provision"], "rationale": "The business is below the gross receipts threshold in the cited provision, so cash accounting is appropriate and compliant."}
