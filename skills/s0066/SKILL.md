---
name: s0066
description: Review a fund offering document or marketing material for regulatory compliance elements and report the result.
---

# Review Offering Documents or Marketing Materials for Compliance (s0066)

## Output Format

Return one JSON object with exactly these keys:
- fund_name: copy the fund name exactly as written, with original capitalization.
- compliant: "yes" if missing_elements is empty, otherwise "no".
- missing_elements: array of strings chosen from risk_disclosure, performance_disclaimer, fee_disclosure. Include an item only when the input says that element is absent.
- excess_return_pct: total return minus benchmark return, as a number with one decimal place.

No markdown fences. No extra prose.

## Steps

1. Read the document. Find the fund name and copy it exactly.
2. Check risk disclosure: if the input says a risk disclosure is absent or not included, add "risk_disclosure" to missing_elements.
3. Check performance disclaimer: if the input says it is absent, add "performance_disclaimer".
4. Check fee disclosure: if the input says fees are not disclosed, add "fee_disclosure".
5. Set compliant to "no" if missing_elements has any item, else "yes".
6. Compute excess_return_pct = total_return_pct - benchmark_return_pct. Keep one decimal place.

## Traps (Do Not Do These)

- Do not change the fund name's capitalization.
- Do not add an element to missing_elements unless the input states it is absent.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input: Marketing brochure for Harbor Growth Fund. No risk disclosure included. Performance shown. No performance disclaimer. Fees disclosed. Total return 12.5%, benchmark return 9.0%.
Output:
{"fund_name": "Harbor Growth Fund", "compliant": "no", "missing_elements": ["risk_disclosure", "performance_disclaimer"], "excess_return_pct": 3.5}
