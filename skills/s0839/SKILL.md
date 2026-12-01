---
name: s0839
description: Plan beam modifying devices (compensators, shields, wedge filters) for radiation treatment delivery.
---

# Beam Modifying Device Planning (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no fences, no prose:

{"plan_id": "<plan id>", "devices": [{"device": "...", "purpose": "...", "placement": "..."}]}

## Steps

1. Copy plan_id exactly as written in the input.
2. For each device requirement stated in the input, add one entry to devices.
3. device: map the stated device to compensator, shield, or wedge_filter.
4. purpose: map the stated reason to tissue_heterogeneity_correction, organ_at_risk_protection, or dose_gradient_shaping.
5. placement: map the stated location to on_applicator, on_tray, or in_beam_path.
6. Do not add devices the input does not state.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent devices or purposes.
- Do not change plan_id.

## Examples

### Example 1
Input: Plan PL-4471. A wedge filter is needed to shape the dose gradient, placed in the beam path.
Output: {"plan_id": "PL-4471", "devices": [{"device": "wedge_filter", "purpose": "dose_gradient_shaping", "placement": "in_beam_path"}]}
