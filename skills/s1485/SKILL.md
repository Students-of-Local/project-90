---
name: s1485
description: Compare a carrier operating rule, qualification guideline, or training/testing program against its governing regulation requirements and report compliance gaps.
---

# Carrier Rule Compliance Check (Project 90, <= 3B Tier)

## Output Format

Return one JSON object. No markdown fences, no prose.

{"item_name": "<carrier document title>", "item_kind": "<operating_rule|qualification_guideline|training_program|testing_program>", "overall_status": "<compliant|non_compliant>", "requirements": [{"requirement_id": "<id>", "status": "<met|not_met>", "gap": "<none|missing_element|below_minimum|wrong_frequency|no_documented_testing>"}]}

## Steps

1. Read the carrier document title and kind. Copy the title exactly, including capitalization.
2. For each requirement, in input order, compare the carrier against the regulation.
3. Decide the gap for each requirement with these exact rules:
   - `missing_element`: element_present is `no`.
   - `below_minimum`: element present, and carrier_value is less than minimum_required.
   - `wrong_frequency`: element present, minimum met, and frequency_carrier is not equal to frequency_required. A carrier frequency of 0 means no documented testing, so use `no_documented_testing` instead.
   - `no_documented_testing`: frequency_carrier is 0.
   - `none`: otherwise.
4. status is `met` when gap is `none`, otherwise `not_met`.
5. overall_status is `compliant` only when every requirement is met.
6. Keep requirement ids exactly as written. Do not drop or reorder requirements.

## Traps

- `below_minimum` means strictly less than. Equal to the minimum is met.
- A carrier value above the minimum is met.
- Do not wrap output in ``` fences.
- Do not invent requirements that are not in the input.

## Example

Input: carrier Ridgeline Freight Brake Testing Program (testing_program); R-1 element present, frequency 12 vs 12; R-2 element present, minimum 8, carrier 6, frequency 24 vs 24.
Output:
{"item_name": "Ridgeline Freight Brake Testing Program", "item_kind": "testing_program", "overall_status": "non_compliant", "requirements": [{"requirement_id": "R-1", "status": "met", "gap": "none"}, {"requirement_id": "R-2", "status": "not_met", "gap": "below_minimum"}]}
