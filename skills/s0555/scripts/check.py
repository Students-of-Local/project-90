#!/usr/bin/env python3
"""Two-layer checker for s0555 (coordinates from world file + GPS log)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUS = {"confirmed", "offset", "unusable_fix"}
TOL = 5e-7
TOP = {"site_name", "image_id", "zones"}
ZKEYS = {"zone_id", "image_lat", "image_lon", "gps_lat", "gps_lon", "max_offset_deg", "status"}
NUMK = ["image_lat", "image_lon", "gps_lat", "gps_lon", "max_offset_deg"]


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except ValueError as exc:
        return None, str(exc)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with only one JSON object."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with site_name, image_id, zones."]
    if set(obj.keys()) != TOP:
        fixes.append("FIX: Top-level keys must be exactly site_name, image_id, zones.")
        return fixes
    text = _text(case_input)
    for k in ("site_name", "image_id"):
        if not isinstance(obj[k], str):
            fixes.append("FIX: %s must be a string." % k)
        elif obj[k] not in text:
            fixes.append("FIX: %s '%s' is not found in the input; copy it exactly." % (k, obj[k]))
    zones = obj["zones"]
    if not isinstance(zones, list) or not zones:
        fixes.append("FIX: zones must be a non-empty list, one entry per zone in input order.")
        return fixes
    for i, z in enumerate(zones):
        tag = "zones[%d]" % i
        if not isinstance(z, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(z.keys()) != ZKEYS:
            fixes.append("FIX: %s keys must be exactly: zone_id, image_lat, image_lon, gps_lat, gps_lon, max_offset_deg, status." % tag)
            continue
        if not isinstance(z["zone_id"], str):
            fixes.append("FIX: %s.zone_id must be a string." % tag)
        elif z["zone_id"] not in text:
            fixes.append("FIX: %s.zone_id '%s' is not in the input; copy it exactly." % (tag, z["zone_id"]))
        bad = False
        for k in NUMK:
            if not _isnum(z[k]):
                fixes.append("FIX: %s.%s must be a plain number, not text." % (tag, k))
                bad = True
        if z["status"] not in STATUS:
            fixes.append("FIX: %s.status must be confirmed, offset or unusable_fix." % tag)
        if bad:
            continue
        for k in ("image_lat", "gps_lat"):
            if abs(z[k]) > 90:
                fixes.append("FIX: %s.%s must be between -90 and 90." % (tag, k))
        for k in ("image_lon", "gps_lon"):
            if abs(z[k]) > 180:
                fixes.append("FIX: %s.%s must be between -180 and 180." % (tag, k))
        if z["max_offset_deg"] < 0:
            fixes.append("FIX: %s.max_offset_deg cannot be negative." % tag)
        want = max(abs(z["image_lat"] - z["gps_lat"]), abs(z["image_lon"] - z["gps_lon"]))
        if abs(want - z["max_offset_deg"]) > 2e-6:
            fixes.append("FIX: %s.max_offset_deg must be the larger of |image_lat-gps_lat| and |image_lon-gps_lon| (about %.6f)." % (tag, want))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got, _ = _parse(output)
    out: list[str] = []
    if not isinstance(exp, dict):
        return ["FAIL: expected answer is not an object."]
    if set(got.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    for k in ("site_name", "image_id"):
        if not isinstance(got[k], str) or got[k] != exp[k]:
            out.append("FAIL: %s differs from expected (%r)" % (k, exp[k]))
    gz, ez = got["zones"], exp["zones"]
    if len(gz) != len(ez):
        out.append("FAIL: expected %d zones, got %d." % (len(ez), len(gz)))
        return out
    for i, (g, e) in enumerate(zip(gz, ez)):
        if set(g.keys()) != set(e.keys()):
            out.append("FAIL: zones[%d] keys differ." % i)
            continue
        if not isinstance(g["zone_id"], str) or g["zone_id"] != e["zone_id"]:
            out.append("FAIL: zones[%d].zone_id differs (expected %r)." % (i, e["zone_id"]))
        if not isinstance(g["status"], str) or g["status"] != e["status"]:
            out.append("FAIL: zones[%d].status differs (expected %r)." % (i, e["status"]))
        for k in NUMK:
            if not _isnum(g[k]) or abs(float(g[k]) - float(e[k])) > TOL:
                out.append("FAIL: zones[%d].%s differs (expected %s)." % (i, k, e[k]))
    return out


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
