---
name: s0839
description: Plan beam modifying devices (compensators, shields, wedge filters) from a radiation treatment plan summary.
---

# Beam Modifier Planning (Project 90, <= 3B Tier)

## Output Format

Return a single JSON object with exactly these keys, in this order, and nothing else:

{"plan_id": "...", "device_type": "...", "selected_device_setting": 0, "sized_dimension_cm": 0, "safety_status": "...", "efficacy_status": "..."}

No markdown fences, no prose.

## Steps

1. Copy `plan_id` exactly, with its original capitalization.
2. Read `device_type` from the requested device. Use `compensator`, `shield`, or `wedge`.
3. For a wedge, `selected_device_setting` is the smallest available wedge angle at or above the surface slope. Use the available wedge angle as given.
4. For a shield, `selected_device_setting` is the shield thickness in cm.
5. `sized_dimension_cm` is the field length in cm for a wedge or compensator, and the shield thickness in cm for a shield.
6. `safety_status` is `within_limit` only when the max organ dose is at least the expected organ dose. Otherwise `exceeds_limit`.
7. `efficacy_status` is `adequate` when the wedge angle covers the surface slope, and `inadequate` otherwise.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Copy `plan_id` character for character.
- When a number has thousands separators, drop the commas and keep every digit.
- `within_limit` holds only when the organ dose is at or below the limit, not merely near it.

## Examples

### Example 1
Input: Plan PL-2041. Wedge requested. Surface slope 15 degrees, available wedge 45 degrees, field length 12 cm, organ limit 45 Gy with expected organ dose 40 Gy.
Output: {"plan_id": "PL-2041", "device_type": "wedge", "selected_device_setting": 45, "sized_dimension_cm": 12, "safety_status": "within_limit", "efficacy_status": "adequate"}
