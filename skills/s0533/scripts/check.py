from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["dataset_type", "samples_retained", "features_retained", "mean_signal"]
TYPES = {"dataset_type": str, "samples_retained": int, "features_retained": int, "mean_signal": float}


def _parse(output: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys dataset_type, samples_retained, features_retained, mean_signal.")
    for k in KEYS:
        if k in obj:
            v = obj[k]
            if k == "mean_signal":
                ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            elif TYPES[k] is int:
                ok = isinstance(v, int) and not isinstance(v, bool)
            else:
                ok = isinstance(v, TYPES[k])
            if not ok:
                fixes.append(f"FIX: {k} has the wrong JSON type.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k == "mean_signal":
            if not (isinstance(obj[k], (int, float)) and not isinstance(obj[k], bool)):
                errors.append(f"FAIL: {k} wrong type")
            elif abs(float(obj[k]) - float(exp[k])) > 1e-6:
                errors.append(f"FAIL: {k} mismatch")
        elif type(obj[k]) is not type(exp[k]) or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch")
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
