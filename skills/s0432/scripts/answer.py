#!/usr/bin/env python3
"""Answer key: ordered inspection/review checklist for a completed solar PV project."""
from __future__ import annotations


def answer(facts):
    kw = facts["system_kw"]
    mount = facts["mount_type"]
    inv = facts["inverter_type"]
    batt = facts["battery"] == "with_battery"
    grid = facts["interconnection"] == "grid_tied"
    purpose = facts["purpose"]
    big = kw >= 25
    catalog = [
        ("PERMIT_FINAL_SIGNOFF", "doc", True),
        ("AS_BUILT_DRAWINGS", "doc", True),
        ("EQUIPMENT_DATASHEET_MATCH", "doc", True),
        ("UTILITY_PTO_LETTER", "doc", grid),
        ("STRUCTURAL_ENGINEER_LETTER", "doc", mount in ("ground", "carport")),
        ("ARC_FLASH_STUDY_REVIEW", "doc", big),
        ("BATTERY_PERMIT_AND_SPEC_REVIEW", "doc", batt),
        ("WARRANTY_AND_MANUAL_PACKET", "doc", True),
        ("MODULE_RACKING_TORQUE", "field", True),
        ("ROOF_FLASHING_SEALANT", "field", mount == "rooftop"),
        ("FIRE_SETBACK_PATHWAYS", "field", mount == "rooftop"),
        ("GROUND_FOUNDATION_FENCING", "field", mount == "ground"),
        ("CARPORT_FOOTING_CLEARANCE", "field", mount == "carport"),
        ("GROUNDING_BONDING_CONTINUITY", "field", True),
        ("STRING_VOC_IV_TEST", "field", inv in ("string", "central")),
        ("MICROINVERTER_COMM_CHECK", "field", inv == "micro"),
        ("RAPID_SHUTDOWN_TEST", "field", mount in ("rooftop", "carport")),
        ("INVERTER_COMMISSIONING", "field", True),
        ("BATTERY_INSTALL_VENTING", "field", batt),
        ("LABELS_AND_SIGNAGE", "field", True),
        ("PRODUCTION_METER_CHECK", "field", big),
        ("OFFGRID_AUTONOMY_TEST", "field", not grid),
    ]
    want = {
        "document_review": ("doc",),
        "field_inspection": ("field",),
        "combined": ("doc", "field"),
    }[purpose]
    items = [code for code, kind, ok in catalog if ok and kind in want]
    return {
        "project_id": facts["project_id"],
        "site_name": facts["site_name"],
        "purpose": purpose,
        "checklist": items,
    }
