---
name: s0088
description: Report reserve-fund status and cash-flow covenant compliance from a treasury monitoring packet, with zero failures.
---

# Treasury Reserve and Cash-Flow Monitoring (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object with these keys, in this order, and nothing else. No markdown fences, no prose.

{"entity": "<entity>", "period": "<period>", "reserve_checks": [{"name": "<name>", "status": "meets|below|exceeds"}], "cash_flow_compliant": true|false, "all_requirements_met": true|false}

## Steps

1. Copy the entity name and period label exactly as written, with their original capitalization. Example: `Harbor Supply Co` stays `Harbor Supply Co`.
2. For each reserve fund in the schedule, in the order listed, read its balance and required minimum. Remove commas from numbers and keep every digit: `233,000` becomes `233000`, `1,250,000` becomes `1250000`.
3. Set status by comparing balance to required minimum:
   - `below` when balance is strictly less than the minimum.
   - `meets` when balance equals the minimum exactly. This holds even though the everyday word "exceeds" might seem to fit; an equal balance is `meets`, never `exceeds`.
   - `exceeds` when balance is strictly greater than the minimum.
4. Set `cash_flow_compliant` to `true` only when net operating cash flow is at least the compliance floor (equal counts as compliant). Otherwise `false`.
5. Set `all_requirements_met` to `true` only when every reserve status is `meets` or `exceeds` AND `cash_flow_compliant` is `true`. Otherwise `false`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of the entity or period.
- Do not keep commas in numbers; remove them and keep all digits.
- Do not call an equal balance `exceeds`; equal is `meets`.
- Do not invent reserve funds not in the schedule.
- Do not output a status word outside meets, below, exceeds.

## Examples

### Example 1
Input packet:
Entity: Harbor Supply Co | Period: FY2025 Q3
Reserve schedule:
- Operating Reserve: balance 480,000; required minimum 450,000
- Debt Service Reserve: balance 120,000; required minimum 120,000
Cash flow: net operating 233,000; covenant floor 250,000

Output:
{"entity": "Harbor Supply Co", "period": "FY2025 Q3", "reserve_checks": [{"name": "Operating Reserve", "status": "exceeds"}, {"name": "Debt Service Reserve", "status": "meets"}], "cash_flow_compliant": false, "all_requirements_met": false}

### Example 2
Input packet:
Entity: Quillon Depot Partners | Period: FY2026 Q1
Reserve schedule:
- Capital Replacement Fund: balance 88,500; required minimum 95,000
Cash flow: net operating 310,000; covenant floor 300,000

Output:
{"entity": "Quillon Depot Partners", "period": "FY2026 Q1", "reserve_checks": [{"name": "Capital Replacement Fund", "status": "below"}], "cash_flow_compliant": true, "all_requirements_met": false}
