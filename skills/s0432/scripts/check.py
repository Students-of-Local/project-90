#!/usr/bin/env python3
"""Two-layer checker for the solar closeout checklist skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CATALOG = [
    ("PERMIT_FINAL_SIGNOFF", "doc"),
    ("AS_BUILT_DRAWINGS", "doc"),
    ("EQUIPMENT_DATASHEET_MATCH", "doc"),
    ("UTILITY_PTO_LETTER", "doc"),
    ("STRUCTURAL_ENGINEER_LETTER", "doc"),
    ("ARC_FLASH_STUDY_REVIEW", "doc"),
    ("BATTERY_PERMIT_AND_SPEC_REVIEW", "doc"),
    ("WARRANTY_AND_MANUAL_PACKET", "doc"),
    ("MODULE_RACKING_TORQUE", "field"),
    ("ROOF_FLASHING_SEALANT", "field"),
    ("FIRE_SETBACK_PATHWAYS", "field"),
    ("GROUND_FOUNDATION_FENCING", "field"),
    ("CARPORT_FOOTING_CLEARANCE", "field"),
    ("GROUNDING_BONDING_CONTINUITY", "field"),
    ("STRING_VOC_IV_TEST", "field"),
    ("MICROINVERTER_COMM_CHECK", "field"),
    ("RAPID_SHUTDOWN_TEST", "field"),
    ("INVERTER_COMMISSIONING", "field"),
    ("BATTERY_INSTALL_VENTING", "field"),
    ("LABELS_AND_SIGNAGE", "field"),
    ("PRODUCTION_METER_CHECK", "field"),
    ("OFFGRID_AUTONOMY_TEST", "field"),
]
CODES = [c for c, _ in CATALOG]
KIND = dict(CATALOG)
PURPOSES = ("document_review", "field_inspection", "combined")
KEYS = ("project_id", "site_name", "purpose", "checklist")
ALWAYS = [
    "PERMIT_FINAL_SIGNOFF", "AS_BUILT_DRAWINGS", "EQUIPMENT_DATASHEET_MATCH",
    "WARRANTY_AND_MANUAL_PACKET", "MODULE_RACKING_TORQUE",
    "GROUNDING_BONDING_CONTINUITY", "INVERTER_COMMISSIONING", "LABELS_AND_SIGNAGE",
]
MOUNT_GROUPS = [
    {"ROOF_FLASHING_SEALANT", "FIRE_SETBACK_PATHWAYS"},
    {"GROUND_FOUNDATION_FENCING"},
    {"CARPORT_FOOTING_CLEARANCE"},
]


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only one JSON object, no extra text."


def _runtime(case_input: Any, output: str):
    obj, err = _parse(output)
    if err:
        return None, [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with keys project_id, site_name, purpose, checklist."]
    for k in KEYS:
        if k not in obj:
            fixes.append("FIX: Missing key " + k + ".")
    for k in obj:
        if k not in KEYS:
            fixes.append("FIX: Remove unknown key " + str(k) + ".")
    if fixes:
        return None, fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("project_id", "site_name"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: " + k + " must be a non-empty string copied from the input.")
        elif v not in text:
            fixes.append("FIX: " + k + " '" + v + "' is not written that way in the input; copy it character for character.")
    if obj["purpose"] not in PURPOSES:
        fixes.append("FIX: purpose must be one of document_review, field_inspection, combined.")
    cl = obj["checklist"]
    if not isinstance(cl, list) or not cl:
        fixes.append("FIX: checklist must be a non-empty array of item codes.")
        return obj, fixes
    bad = [x for x in cl if not isinstance(x, str) or x not in KIND]
    if bad:
        fixes.append("FIX: Unknown checklist codes: " + ", ".join(str(b) for b in bad) + ". Use only codes from the table.")
        return obj, fixes
    if len(set(cl)) != len(cl):
        fixes.append("FIX: checklist has a repeated code; list each code once.")
    idx = [CODES.index(x) for x in cl]
    if idx != sorted(idx):
        fixes.append("FIX: checklist codes must follow table order (item 1 first, item 22 last).")
    purpose = obj["purpose"]
    if purpose == "document_review":
        if any(KIND[x] == "field" for x in cl):
            fixes.append("FIX: document_review lists only items 1-8 (document items); remove field items.")
        need = [c for c in ALWAYS if KIND[c] == "doc"]
    elif purpose == "field_inspection":
        if any(KIND[x] == "doc" for x in cl):
            fixes.append("FIX: field_inspection lists only items 9-22 (field items); remove document items.")
        need = [c for c in ALWAYS if KIND[c] == "field"]
    else:
        need = list(ALWAYS)
    for c in need:
        if c not in cl:
            fixes.append("FIX: " + c + " applies to every project of this purpose; add it.")
    groups = sum(1 for g in MOUNT_GROUPS if any(x in g for x in cl))
    if groups > 1:
        fixes.append("FIX: Mount items conflict: a project is only rooftop, ground or carport. Keep one mount type's items.")
    if "STRING_VOC_IV_TEST" in cl and "MICROINVERTER_COMM_CHECK" in cl:
        fixes.append("FIX: STRING_VOC_IV_TEST and MICROINVERTER_COMM_CHECK cannot both apply.")
    if "OFFGRID_AUTONOMY_TEST" in cl and "UTILITY_PTO_LETTER" in cl:
        fixes.append("FIX: UTILITY_PTO_LETTER (grid-tied) and OFFGRID_AUTONOMY_TEST (off-grid) cannot both apply.")
    if "GROUND_FOUNDATION_FENCING" in cl and "RAPID_SHUTDOWN_TEST" in cl:
        fixes.append("FIX: RAPID_SHUTDOWN_TEST is only for rooftop or carport projects.")
    return obj, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    return _runtime(case_input, output)[1]


def _same(a: Any, b: Any) -> bool:
    if isinstance(b, bool):
        return isinstance(a, bool) and a == b
    if isinstance(b, str):
        return isinstance(a, str) and a == b
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(b, dict):
        return isinstance(a, dict) and set(a) == set(b) and all(_same(a[k], b[k]) for k in b)
    if isinstance(b, (int, float)):
        return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) < 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, errors = _runtime(case.get("input"), output)
    if obj is None:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    if not isinstance(expected, dict):
        return errors + ["FAIL: expected answer is not an object."]
    for k in expected:
        if k not in obj:
            errors.append("FAIL: missing " + k)
        elif not _same(obj[k], expected[k]):
            errors.append("FAIL: field " + k + " differs from expected.")
    for k in obj:
        if k not in expected:
            errors.append("FAIL: unexpected key " + str(k))
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
