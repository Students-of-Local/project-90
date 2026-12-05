---
name: s1269
description: Decide whether a policyholder or agent request requires a policy change and extract the requested limit, deductible, change type and rate change so the renderer computes the premium effect.
---

# Policy Change Review (s1269, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order. No fences, no prose.

{"policy_number": "...", "change_type": "...", "new_limit_usd": 0, "new_deductible_usd": 0, "rate_change_percent": 0.0, "current_annual_usd": 0.0}

The renderer computes change_needed, the new premium and the premium difference from these values.

## Reading the input

The input is usually a table: a header row of column names, then one data row. Columns can come in ANY order (the first column may be an agent code), so match each value to its header name, not its position.

Header names (they vary):
- policy number: "Pol. no.", "Policy"
- reason for the request: "Reason for contact", "Request"
- current limit: "Limit on file", "Cur limit" (not used in output)
- current deductible: "Ded. on file", "Cur ded." (not used in output)
- requested limit: "Asked limit", "Req limit"
- requested deductible: "Asked ded.", "Req ded."
- annual premium: "Premium/yr", "Annual premium"
- rate change: "Filed rate change", "Rate adj."

Ignore "Agent code", "Eff. date", "Source doc" and "Named insured". An agent code is a bare number like 5325 and is NEVER the policy number.

## Steps

1. policy_number: find the header "Pol. no." (or "Policy") and copy the value under it, character for character, with original capitalization. A policy number always has letters, a dash, then digits (like HOM-43734 or AUT-12345). If the value you picked is only digits with no dash, you picked the wrong column (probably Agent code): go back and pick the letters-dash-digits value. Never use a policy number from the example.
2. change_type: read the reason/request wording. Use these cues:
   - coverage_increase: "raise the limit", "increase coverage", "higher limit"
   - coverage_decrease: "lower the limit", "reduce coverage", "decrease coverage"
   - add_driver: "add driver", "add a driver", "new driver"
   - remove_driver: "remove driver", "drop driver", "remove a driver"
   - address_change: "new address", "moved to", "change of address"
   - vehicle_change: "replace vehicle", "new vehicle", "sold the vehicle"
   - no_change: "no change", "no changes needed", "just confirming" (or the request asks for nothing new)
3. new_limit_usd = the REQUESTED limit (Asked limit / Req limit). new_deductible_usd = the REQUESTED deductible (Asked ded. / Req ded.). Even if the request is a driver or vehicle change, still copy the requested figures from those columns (not the "on file" ones).
4. rate_change_percent: the filed rate change as a plain number (12.5 percent becomes 12.5, -3.4% becomes -3.4, -6.2 percent becomes -6.2). Use 0 if none.
5. current_annual_usd: the annual premium as a number with cents ("$2116.50" becomes 2116.5, "1,484.75" becomes 1484.75).
6. Money amounts: drop $ and commas but keep EVERY digit. Each comma stands for three more digits:
   - 1,000 becomes 1000
   - 5,000 becomes 5000 (NOT 5)
   - 500,000 or $500,000 becomes 500000
   - 233,000 becomes 233000

## Traps

- Do not wrap output in ``` fences.
- Do not compute the new premium or the difference yourself; only copy the figures.
- Take every value from the current input. If a value is absent, use 0.
- Do not put the agent code in policy_number.

## Examples

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
POLICY SERVICE REGISTER EXTRACT
Pol. no. | Named insured | Reason for contact | Limit on file | Ded. on file | Asked limit | Asked ded. | Premium/yr | Filed rate change | Agent code
ZLK-90412 | Marisol Thornbury | raise the limit | 250,000 | 1,000 | 400,000 | 2,500 | 1,180.00 | 12.5% | 7741

Output: {"policy_number": "ZLK-90412", "change_type": "coverage_increase", "new_limit_usd": 400000, "new_deductible_usd": 2500, "rate_change_percent": 12.5, "current_annual_usd": 1180.0}

EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input (agent code is the FIRST column here):
Agent code | Pol. no. | Named insured | Reason for contact | Source doc | Limit on file | Ded. on file | Asked limit | Asked ded. | Premium/yr | Filed rate change | Eff. date
8810 | QRT-20577 | Odalys Venkataraman | remove a driver | email of 2026-01-09 | 100000 | 2,000 | 100,000 | 2,000 | 960.00 | -4 percent | 2026-02-01

The policy number is under "Pol. no.": QRT-20577 (8810 is the agent code, so it is wrong).
Output: {"policy_number": "QRT-20577", "change_type": "remove_driver", "new_limit_usd": 100000, "new_deductible_usd": 2000, "rate_change_percent": -4.0, "current_annual_usd": 960.0}

(In your answer every value comes from your own input, not from these examples.)
