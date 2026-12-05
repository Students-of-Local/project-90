---
name: s1386
description: Compare encoded CNC tape or computer printout instructions against original part specifications and blueprints to verify machining accuracy.
---

# CNC Tape & Printout Instruction Verification (Project 90, <= 3B Tier)

Verify CNC program instruction blocks (feed rate, spindle speed, coordinates, tool numbers, coolant, operation) against blueprint specs.

## Output Format
Return exactly one raw JSON object matching this structure (no markdown fences, no extra text):
{
  "program_id": "<exact program_id>",
  "part_number": "<exact part_number>",
  "overall_status": "VERIFIED_PASS" | "VERIFIED_FAIL",
  "block_verifications": [
    {
      "block_number": "<exact block_number>",
      "instruction_type": "<exact instruction_type>",
      "status": "MATCH" | "MISMATCH",
      "discrepancy_type": "NONE" | "FEED_RATE_MISMATCH" | "SPINDLE_SPEED_MISMATCH" | "COORDINATE_DIMENSION_MISMATCH" | "TOOL_CALL_MISMATCH" | "COOLANT_MODE_MISMATCH" | "OPERATION_SEQUENCE_MISMATCH"
    }
  ],
  "discrepancy_count": <integer count of MISMATCH blocks>
}

## Verification Rules
1. Copy `program_id` and `part_number` character for character from input.
2. For each block in `blocks` (preserve exact input order):
   - Copy `block_number` and `instruction_type` character for character.
   - Compare `programmed_feed_ipm` with blueprint `specified_feed_ipm`. If they differ -> status `MISMATCH`, discrepancy_type `FEED_RATE_MISMATCH`.
   - Else compare `programmed_speed_rpm` with blueprint `specified_speed_rpm`. If they differ -> status `MISMATCH`, discrepancy_type `SPINDLE_SPEED_MISMATCH`.
   - Else compare coordinates: `programmed_x` vs `blueprint_x`, `programmed_y` vs `blueprint_y`, `programmed_z` vs `blueprint_z`. Tolerance is `coord_tolerance`. If abs(programmed - blueprint) > coord_tolerance on any axis -> status `MISMATCH`, discrepancy_type `COORDINATE_DIMENSION_MISMATCH`.
   - Else compare `programmed_tool_id` with `blueprint_tool_id`. If they differ -> status `MISMATCH`, discrepancy_type `TOOL_CALL_MISMATCH`.
   - Else compare `programmed_coolant` with `blueprint_coolant`. If they differ -> status `MISMATCH`, discrepancy_type `COOLANT_MODE_MISMATCH`.
   - Else compare `programmed_op_code` with `blueprint_op_code`. If they differ -> status `MISMATCH`, discrepancy_type `OPERATION_SEQUENCE_MISMATCH`.
   - If all match -> status `MATCH`, discrepancy_type `NONE`.
3. Count total blocks with status `MISMATCH` into `discrepancy_count`.
4. If `discrepancy_count` is 0 -> `overall_status` is `VERIFIED_PASS`. Otherwise `VERIFIED_FAIL`.

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
{
  "program_id": "O8812",
  "part_number": "BRACKET-X77",
  "overall_status": "VERIFIED_FAIL",
  "block_verifications": [
    {
      "block_number": "N010",
      "instruction_type": "ROUGH_FACING",
      "status": "MATCH",
      "discrepancy_type": "NONE"
    },
    {
      "block_number": "N020",
      "instruction_type": "PROFILE_POCKET",
      "status": "MISMATCH",
      "discrepancy_type": "COORDINATE_DIMENSION_MISMATCH"
    }
  ],
  "discrepancy_count": 1
}
