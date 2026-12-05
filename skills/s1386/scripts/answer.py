from __future__ import annotations

import math
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    program_id = facts["program_id"]
    part_number = facts["part_number"]
    coord_tolerance = float(facts["coord_tolerance"])
    blocks = facts["blocks"]

    block_verifications = []
    discrepancy_count = 0

    for b in blocks:
        b_num = b["block_number"]
        inst_type = b["instruction_type"]
        p_feed = float(b["programmed_feed_ipm"])
        s_feed = float(b["specified_feed_ipm"])
        p_rpm = int(b["programmed_speed_rpm"])
        s_rpm = int(b["specified_speed_rpm"])

        p_x = float(b["programmed_x"])
        b_x = float(b["blueprint_x"])
        p_y = float(b["programmed_y"])
        b_y = float(b["blueprint_y"])
        p_z = float(b["programmed_z"])
        b_z = float(b["blueprint_z"])

        p_tool = b["programmed_tool_id"]
        b_tool = b["blueprint_tool_id"]
        p_cool = b["programmed_coolant"]
        b_cool = b["blueprint_coolant"]
        p_op = b["programmed_op_code"]
        b_op = b["blueprint_op_code"]

        # Comparison priority
        discrepancy = "NONE"
        if not math.isclose(p_feed, s_feed, rel_tol=1e-5, abs_tol=1e-5):
            discrepancy = "FEED_RATE_MISMATCH"
        elif p_rpm != s_rpm:
            discrepancy = "SPINDLE_SPEED_MISMATCH"
        elif (
            abs(p_x - b_x) > coord_tolerance + 1e-9
            or abs(p_y - b_y) > coord_tolerance + 1e-9
            or abs(p_z - b_z) > coord_tolerance + 1e-9
        ):
            discrepancy = "COORDINATE_DIMENSION_MISMATCH"
        elif p_tool != b_tool:
            discrepancy = "TOOL_CALL_MISMATCH"
        elif p_cool != b_cool:
            discrepancy = "COOLANT_MODE_MISMATCH"
        elif p_op != b_op:
            discrepancy = "OPERATION_SEQUENCE_MISMATCH"

        status = "MATCH" if discrepancy == "NONE" else "MISMATCH"
        if status == "MISMATCH":
            discrepancy_count += 1

        block_verifications.append(
            {
                "block_number": b_num,
                "instruction_type": inst_type,
                "status": status,
                "discrepancy_type": discrepancy,
            }
        )

    overall_status = "VERIFIED_PASS" if discrepancy_count == 0 else "VERIFIED_FAIL"

    return {
        "program_id": program_id,
        "part_number": part_number,
        "overall_status": overall_status,
        "block_verifications": block_verifications,
        "discrepancy_count": discrepancy_count,
    }
