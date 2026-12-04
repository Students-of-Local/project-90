---
name: s0088
description: Report reserve-fund status and cash-flow covenant compliance from a treasury monitoring packet.
---

# Treasury Reserve and Cash-Flow Monitoring

You only copy facts and numbers. A script (render.py) builds the final answer. Your reply must be one JSON object and nothing else: no prose, no thinking, no notes inside the JSON.

## Reply shape

{"entity": "<entity>", "period": "<period>", "reserve_checks": [{"name": "<reserve name>", "balance": 0, "required_minimum": 0, "status": "meets|below|exceeds"}], "net_operating": 0, "compliance_floor": 0, "cash_flow_compliant": true, "all_requirements_met": true}

## Steps

1. `entity`: the organization name, copied character for character with its original capitalization (e.g. `Harbor Supply Co`, `Westbrook Water District`, `Larkspur Logistics Inc`). It may appear after "Re:", after "Prepared for the Controller of", or at the start of a sentence ("X closed ..."). Do not include words like "the" or "Controller".
2. `period`: the reporting period label copied exactly (e.g. `FY2025 Q3`, `May 2023`, `H1 FY2024`, `Q4 2025`).
3. `reserve_checks`: one entry per reserve fund that is printed in the packet with BOTH a balance and a minimum. List each once, in the order the funds first appear.
   - Find the lines/sentences that give a balance (balance on hand, closing balance, ...) AND a minimum for a named fund. Count them. Make exactly that many entries. If there is one such fund, reply with exactly one entry. Never add a fund that has no balance and minimum in the packet.
   - The `name` is a short fund name copied exactly from the packet (e.g. `Capital Replacement Reserve`, `Bond Reserve`). Never write sentences or comments in a name. Never use a name from the example below unless the packet itself prints it.
   - Cash-flow lines (net operating CF, receipts, payroll, capital expenditures, covenant test) and officer notes such as "Operating cash flow test: covenant met" are NOT reserves. Never make an entry for them.
   - `balance` = the period-end figure (labels: balance on hand, ending balance, closing balance, bal).
   - `required_minimum` = the minimum (labels: regulatory minimum, required minimum, minimum required, min. required).
   - Ignore "prior quarter" / "last quarter" figures; they are not the balance.
   - Numbers: remove commas and dollar signs and keep every digit. Each comma stands for three more digits: `233,000` becomes `233000`, `2,610,000` becomes `2610000`, `$27,001` becomes `27001`.
   - `status` (compare the two numbers you copied, digit by digit):
     - `below`: balance is less than the minimum.
     - `meets`: balance is exactly equal to the minimum (the same number twice). Equal is `meets`, never `below`.
     - `exceeds`: balance is greater than the minimum, even by 1 (27001 vs 27000 is `exceeds`; 147000 vs 137000 is `exceeds`, not `meets`).
   - Cross-check with the packet's status note if there is one: "above minimum" / "exceeds minimum" / "surplus" means `exceeds`; "equal to the minimum" / "at the minimum" / "meets minimum" means `meets`; "below minimum" / "shortfall" / "under the minimum" means `below`.
4. `net_operating`: net operating cash flow (labels: Net operating CF, Net operating cash flow, Net cash from operating activities). Not receipts, payments or capital expenditures.
5. `compliance_floor`: the loan covenant's required floor (labels: required floor, covenant floor, minimum net operating cash flow, floor).
6. `cash_flow_compliant`: true when net_operating is greater than or equal to compliance_floor (equal is true), else false.
7. `all_requirements_met`: true only if no status is `below` and cash_flow_compliant is true.

The script recomputes statuses and the booleans from your numbers, so the numbers must be copied correctly.

## Traps

- Do not change capitalization of names.
- Do not drop digits when removing commas.
- Do not list a reserve twice, and do not invent one (no "Operating Reserve" unless printed with a balance and minimum).
- Do not use the prior-quarter number as the balance.
- Do not put any commentary or reasoning in the reply.

## Example

Input:
Harbor Supply Co, FY2025 Q3. Maintenance Reserve: balance 480,000; required minimum 450,000 (prior quarter 470,000). Sinking Fund Reserve: balance 120,000; required minimum 120,000. Cash flow: net operating 233,000; covenant floor 250,000. Operating cash flow test: out of compliance.

Reply:
{"entity": "Harbor Supply Co", "period": "FY2025 Q3", "reserve_checks": [{"name": "Maintenance Reserve", "balance": 480000, "required_minimum": 450000, "status": "exceeds"}, {"name": "Sinking Fund Reserve", "balance": 120000, "required_minimum": 120000, "status": "meets"}], "net_operating": 233000, "compliance_floor": 250000, "cash_flow_compliant": false, "all_requirements_met": false}

If the script prints a line starting with `FIX:`, correct your reply as it says and answer again.
