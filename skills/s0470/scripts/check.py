#!/usr/bin/env python3
"""Two-layer checker for s0470 (photoplot tape job)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["board_name", "release", "tape_format", "film_stock", "layers", "media_total", "tape_records_total", "reels"]
LAYER_KEYS = ["file_name", "action", "polarity", "mirror", "plot_order"]
ENUMS = {
    "release": ["write_tapes", "hold"],
    "tape_format": ["rs274x", "rs274d_with_aperture_file"],
    "film_stock": ["film_12x18", "film_18x24", "film_24x36", "mask_5x5", "mask_7x7", "mask_9x9", "oversize"],
}
LAYER_ENUMS = {
    "action": ["plot", "skip"],
    "polarity": ["positive", "negative", "none"],
    "mirror": ["mirrored", "right_reading", "none"],
}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception:
        return None, "FIX: Output must be exactly one JSON object with no ``` fences and no extra text."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Unknown key {k}; remove it.")
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["board_name"], str) or obj["board_name"] not in text:
        fixes.append("FIX: board_name must be copied exactly from the sheet.")
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed or not isinstance(obj[k], str):
            fixes.append(f"FIX: {k} must be one of {allowed}.")
    for k in ("media_total", "tape_records_total", "reels"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: {k} must be a whole number >= 0 without quotes or commas.")
    layers = obj["layers"]
    if not isinstance(layers, list) or not layers:
        fixes.append("FIX: layers must be a non-empty list, one entry per table row.")
        return fixes
    plotted = 0
    orders = []
    for i, l in enumerate(layers):
        tag = f"layers[{i}]"
        if not isinstance(l, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        miss = [k for k in LAYER_KEYS if k not in l]
        extra = [k for k in l if k not in LAYER_KEYS]
        if miss or extra:
            fixes.append(f"FIX: {tag} keys must be exactly {LAYER_KEYS}.")
            continue
        if not isinstance(l["file_name"], str) or l["file_name"] not in text:
            fixes.append(f"FIX: {tag}.file_name must be copied exactly from the table.")
        bad = False
        for k, allowed in LAYER_ENUMS.items():
            if not isinstance(l[k], str) or l[k] not in allowed:
                fixes.append(f"FIX: {tag}.{k} must be one of {allowed}.")
                bad = True
        if not _is_int(l["plot_order"]) or l["plot_order"] < 0:
            fixes.append(f"FIX: {tag}.plot_order must be a whole number >= 0.")
            bad = True
        if bad:
            continue
        if l["action"] == "skip":
            if l["polarity"] != "none" or l["mirror"] != "none" or int(l["plot_order"]) != 0:
                fixes.append(f"FIX: {tag} is skipped, so polarity none, mirror none, plot_order 0.")
        else:
            plotted += 1
            orders.append(int(l["plot_order"]))
            if l["polarity"] == "none" or l["mirror"] == "none":
                fixes.append(f"FIX: {tag} is plotted, so polarity and mirror cannot be none.")
    if sorted(orders) != list(range(1, plotted + 1)):
        fixes.append("FIX: plot_order of plotted layers must use each number 1..n exactly once.")
    if _is_int(obj["media_total"]):
        m = int(obj["media_total"])
        if plotted == 0 and m != 0:
            fixes.append("FIX: media_total must be 0 when no layer is plotted.")
        if plotted > 0 and m % plotted != 0:
            fixes.append("FIX: media_total must be plotted layers x film sets.")
    if _is_int(obj["tape_records_total"]) and _is_int(obj["reels"]):
        if obj["tape_records_total"] > 0 and obj["reels"] < 1:
            fixes.append("FIX: reels must be at least 1 when there are records.")
        if obj["tape_records_total"] == 0 and obj["reels"] != 0:
            fixes.append("FIX: reels must be 0 when there are no records.")
    return fixes


def _diff(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(act, bool):
        if exp is not act:
            errs.append(f"FAIL: {path} differs.")
        return
    if isinstance(exp, dict):
        if not isinstance(act, dict) or set(exp) != set(act):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _diff(exp[k], act[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            errs.append(f"FAIL: {path} length differs.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _diff(e, a, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if isinstance(act, str) or not isinstance(act, (int, float)) or abs(act - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif exp != act:
        errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    if isinstance(exp, dict) and "answer" in exp and "release" not in exp:
        exp = exp["answer"]
    act = json.loads(output)
    _diff(exp, act, "$", errors)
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
