---
name: s0221
description: Turn a list of audit findings into a JSON report with totals and a per-severity breakdown.
---

# Audit Findings Report (Project 90, <= 3B Tier)

## Output Format

Reply with ONLY one JSON object. No markdown fences, no prose.

{"report_title": "<title>", "total_findings": <int>, "total_amount": <number>, "by_severity": [{"severity": "high", "count": <int>, "amount": <number>}, {"severity": "medium", "count": <int>, "amount": <number>}, {"severity": "low", "count": <int>, "amount": <number>}]}

## Steps

1. Copy the report title exactly as stated in the input.
2. Find every audit finding. Each has a severity (high, medium, or low), a count of items, and an amount.
3. total_findings = number of findings.
4. For each of high, medium, low: count = sum of the counts of findings with that severity; amount = sum of their amounts. Always list all three severities, using 0 when none apply.
5. total_amount = sum of all finding amounts.
6. Check the JSON before answering: all keys present, numbers not strings.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent findings or change the title.
- Do not write numbers as strings.
- Do not omit a severity; use 0 for it.

## Examples

### Example 1
Input: Report title: Q3 Inventory Audit. Finding A: high severity, 4 items, $1200.50. Finding B: low severity, 2 items, $80.
Output:
{"report_title": "Q3 Inventory Audit", "total_findings": 2, "total_amount": 1280.5, "by_severity": [{"severity": "high", "count": 4, "amount": 1200.5}, {"severity": "medium", "count": 0, "amount": 0}, {"severity": "low", "count": 2, "amount": 80}]}
