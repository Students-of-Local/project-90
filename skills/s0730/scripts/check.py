#!/usr/bin/env python3
"""Two-layer checker for s0730 (verify key numbers and time codes).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus strict comparison with case["expected"].
FIX/FAIL lines name the rule that failed, never the correct value.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

STATUSES = ["ok", "invalid_timecode", "invalid_key_number", "key_prefix_mismatch", "length_mismatch"]
TOP = {"frames_per_foot", "clips", "flagged_count"}
CLIP_KEYS = {"clip", "tc_frames", "key_frames", "status"}
TC_FIND = re.compile(r"(?<![\d:])\d{1,2}:\d{2}:\d{2}:\d{2}(?![\d:])")
KEY_FIND = re.compile(r"[A-Z]{2} \d{2} \d{4}\+\d{2}")
TC_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2}):(\d{2})$")
KEY_RE = re.compile(r"^([A-Z]{2} \d{2}) (\d{4})\+(\d{2})$")


def _parse(output: str) -> Any:
    t = output.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return json.loads(t)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _tc(s: str, fps: int):
    m = TC_RE.match(s)
    if not m:
        return None
    h, mi, se, fr = (int(x) for x in m.groups())
    if h >= 24 or mi >= 60 or se >= 60 or fr >= fps:
        return None
    return ((h * 60 + mi) * 60 + se) * fps + fr


def _key(s: str, fpf: int):
    m = KEY_RE.match(s)
    if not m:
        return None, None
    fr = int(m.group(3))
    if fr >= fpf:
        return m.group(1), None
    return m.group(1), int(m.group(2)) * fpf + fr


def _row_truth(line: str, fps: int, fpf: int):
    tcs = TC_FIND.findall(line)
    keys = KEY_FIND.findall(line)
    if len(tcs) != 2 or len(keys) != 2:
        return None
    a, b = _tc(tcs[0], fps), _tc(tcs[1], fps)
    tcf = b - a if (a is not None and b is not None and b > a) else -1
    p1, k1 = _key(keys[0], fpf)
    p2, k2 = _key(keys[1], fpf)
    kf = k2 - k1 if (k1 is not None and k2 is not None and k2 > k1) else -1
    if tcf < 0:
        st = "invalid_timecode"
    elif kf < 0:
        st = "invalid_key_number"
    elif p1 != p2:
        st = "key_prefix_mismatch"
    elif tcf != kf:
        st = "length_mismatch"
    else:
        st = "ok"
    return tcf, kf, st


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object only."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with one JSON object and nothing else."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes: list[str] = []
    for k in sorted(TOP - set(obj)):
        fixes.append(f"FIX: Missing top-level key '{k}'.")
    for k in sorted(set(obj) - TOP):
        fixes.append(f"FIX: Unknown top-level key '{k}'; remove it.")
    fpf = obj.get("frames_per_foot")
    if "frames_per_foot" in obj and (not _is_int(fpf) or int(fpf) not in (16, 40)):
        fixes.append("FIX: frames_per_foot must be the integer 16 (35mm) or 40 (16mm).")
    fc = obj.get("flagged_count")
    if "flagged_count" in obj and (not _is_int(fc) or int(fc) < 0):
        fixes.append("FIX: flagged_count must be a whole number, 0 or more.")
    clips = obj.get("clips")
    if "clips" in obj and not isinstance(clips, list):
        fixes.append("FIX: clips must be an array of objects.")
        return fixes
    if clips is None:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    lines = text.splitlines()
    gauge = None
    has35 = re.search(r"35\s*mm", text, re.I) is not None
    has16 = re.search(r"16\s*mm", text, re.I) is not None
    if has35 != has16:
        gauge = 16 if has35 else 40
    fm = re.findall(r"(\d+)\s*fps", text, re.I)
    fps = int(fm[0]) if len(set(fm)) == 1 else None
    if gauge is not None and _is_int(fpf) and int(fpf) != gauge:
        fixes.append("FIX: frames_per_foot does not match the film gauge in the header.")
    flagged = 0
    for i, c in enumerate(clips):
        if not isinstance(c, dict):
            fixes.append(f"FIX: clips[{i}] must be an object.")
            continue
        for k in sorted(CLIP_KEYS - set(c)):
            fixes.append(f"FIX: clips[{i}] is missing key '{k}'.")
        for k in sorted(set(c) - CLIP_KEYS):
            fixes.append(f"FIX: clips[{i}] has unknown key '{k}'; remove it.")
        name = c.get("clip")
        if "clip" in c:
            if not isinstance(name, str):
                fixes.append(f"FIX: clips[{i}].clip must be text.")
                name = None
            elif name not in text:
                fixes.append(f"FIX: clips[{i}].clip is not found in the input; copy the clip name exactly.")
        ok_types = True
        for k in ("tc_frames", "key_frames"):
            if k in c and (not _is_int(c[k]) or int(c[k]) < -1):
                fixes.append(f"FIX: clips[{i}].{k} must be a whole number, -1 or more.")
                ok_types = False
        st = c.get("status")
        if "status" in c:
            if not isinstance(st, str) or st not in STATUSES:
                fixes.append(f"FIX: clips[{i}].status must be one of {', '.join(STATUSES)}.")
                ok_types = False
            elif st != "ok":
                flagged += 1
        if not ok_types or CLIP_KEYS - set(c):
            continue
        tcf, kf = int(c["tc_frames"]), int(c["key_frames"])
        if tcf == -1 and st != "invalid_timecode":
            fixes.append(f"FIX: clips[{i}] has tc_frames -1, so the status rule order gives a different status.")
        elif tcf != -1 and st == "invalid_timecode":
            fixes.append(f"FIX: clips[{i}] status invalid_timecode needs tc_frames -1.")
        elif tcf != -1 and kf == -1 and st != "invalid_key_number":
            fixes.append(f"FIX: clips[{i}] has key_frames -1, so the status rule order gives a different status.")
        elif st == "invalid_key_number" and kf != -1:
            fixes.append(f"FIX: clips[{i}] status invalid_key_number needs key_frames -1.")
        elif st == "ok" and tcf != kf:
            fixes.append(f"FIX: clips[{i}] is ok but tc_frames and key_frames are not equal.")
        elif st == "length_mismatch" and tcf == kf:
            fixes.append(f"FIX: clips[{i}] is length_mismatch but tc_frames and key_frames are equal.")
        if name and fps and gauge:
            pat = re.compile(r"(?<![\w])" + re.escape(name) + r"(?![\w])")
            hits = [ln for ln in lines if pat.search(ln)]
            if len(hits) == 1:
                truth = _row_truth(hits[0], fps, gauge)
                if truth is not None:
                    if tcf != truth[0]:
                        fixes.append(f"FIX: clips[{i}].tc_frames is wrong; recompute timecode out minus in using the frame rate (-1 when invalid).")
                    if kf != truth[1]:
                        fixes.append(f"FIX: clips[{i}].key_frames is wrong; recompute key out minus in using frames per foot (-1 when invalid).")
                    if st != truth[2]:
                        fixes.append(f"FIX: clips[{i}].status does not follow the rule order (timecode, key validity, prefix, length).")
    if _is_int(fc) and int(fc) != flagged:
        fixes.append("FIX: flagged_count must equal the number of clips whose status is not ok.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        obj = _parse(output) if isinstance(output, str) else None
    except Exception:
        obj = None
    if not isinstance(obj, dict) or not isinstance(expected, dict):
        errors.append("FAIL: answer is not a JSON object.")
        return errors
    if set(obj) != set(expected):
        errors.append("FAIL: top-level keys differ from the required set.")
        return errors
    for k in ("frames_per_foot", "flagged_count"):
        if not _is_int(obj[k]) or int(obj[k]) != int(expected[k]):
            errors.append(f"FAIL: field {k} does not match.")
    ec, oc = expected["clips"], obj["clips"]
    if not isinstance(oc, list) or len(oc) != len(ec):
        errors.append("FAIL: clips array length differs from the number of rows.")
        return errors
    for i, (e, o) in enumerate(zip(ec, oc)):
        if not isinstance(o, dict) or set(o) != set(e):
            errors.append(f"FAIL: clips[{i}] keys differ.")
            continue
        if not isinstance(o["clip"], str) or o["clip"] != e["clip"]:
            errors.append(f"FAIL: clips[{i}].clip differs.")
        for k in ("tc_frames", "key_frames"):
            if not _is_int(o[k]) or int(o[k]) != int(e[k]):
                errors.append(f"FAIL: clips[{i}].{k} differs.")
        if not isinstance(o["status"], str) or o["status"] != e["status"]:
            errors.append(f"FAIL: clips[{i}].status differs.")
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
