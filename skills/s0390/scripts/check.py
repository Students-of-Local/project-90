#!/usr/bin/env python3
"""Two-layer checker for s0390 (drawing tolerance dispositions)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["drawing_number", "part_name", "features", "lot_decision", "nonconforming_count"]
DISP = ["accept", "rework", "scrap"]
LOT = ["release", "rework", "scrap"]


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s)
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output or not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Reply with exactly one JSON object and nothing else."]
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove keys not in the format: " + ", ".join(extra) + ".")
    if missing:
        return fixes
    text = _text(case_input)
    for k in ("drawing_number", "part_name"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append("FIX: %s must be a string." % k)
        elif v not in text:
            fixes.append("FIX: %s must be copied exactly from the input title block." % k)
    feats = obj["features"]
    disps = []
    if not isinstance(feats, list) or not feats:
        fixes.append("FIX: features must be a non-empty list, one entry per feature-table row.")
    else:
        for i, f in enumerate(feats):
            if not isinstance(f, dict) or set(f.keys()) != {"feature_id", "disposition"}:
                fixes.append("FIX: features[%d] must have exactly feature_id and disposition." % i)
                continue
            if not isinstance(f["feature_id"], str) or f["feature_id"] not in text:
                fixes.append("FIX: features[%d].feature_id must be copied exactly from the feature table." % i)
            if f["disposition"] not in DISP or not isinstance(f["disposition"], str):
                fixes.append("FIX: features[%d].disposition must be accept, rework or scrap." % i)
            else:
                disps.append(f["disposition"])
    lot = obj["lot_decision"]
    if not isinstance(lot, str) or lot not in LOT:
        fixes.append("FIX: lot_decision must be release, rework or scrap.")
    cnt = obj["nonconforming_count"]
    if not _is_int(cnt):
        fixes.append("FIX: nonconforming_count must be a whole number.")
    if not fixes and disps and len(disps) == len(feats):
        if "scrap" in disps:
            want = "scrap"
        elif "rework" in disps:
            want = "rework"
        else:
            want = "release"
        if lot != want:
            fixes.append("FIX: lot_decision must be %s given the feature dispositions." % want)
        n = sum(1 for d in disps if d != "accept")
        if int(cnt) != n:
            fixes.append("FIX: nonconforming_count must be %d (features that are not accept)." % n)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer unreadable."]
    obj = _parse(output)
    out: list[str] = []
    if not isinstance(exp, dict):
        return ["FAIL: expected answer missing."]
    for k in ("drawing_number", "part_name", "lot_decision"):
        if not isinstance(obj[k], str) or obj[k] != exp[k]:
            out.append("FAIL: %s is %r, expected %r." % (k, obj[k], exp[k]))
    if not _is_int(obj["nonconforming_count"]) or int(obj["nonconforming_count"]) != exp["nonconforming_count"]:
        out.append("FAIL: nonconforming_count differs from expected.")
    ef = exp["features"]
    of = obj["features"]
    if len(ef) != len(of):
        out.append("FAIL: expected %d features, got %d." % (len(ef), len(of)))
    else:
        for i, (a, b) in enumerate(zip(ef, of)):
            if b["feature_id"] != a["feature_id"]:
                out.append("FAIL: features[%d].feature_id is %r, expected %r." % (i, b["feature_id"], a["feature_id"]))
            if b["disposition"] != a["disposition"]:
                out.append("FAIL: features[%d].disposition is %r, expected %r." % (i, b["disposition"], a["disposition"]))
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
