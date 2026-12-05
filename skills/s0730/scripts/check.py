#!/usr/bin/env python3
"""Two-layer checker for s0730 (key numbers and time codes verification).

Layer 1 (runtime): sees only the input text and the candidate answer.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"reel", "items", "items_to_fix", "release"}
ITEM_KEYS = {"clip", "key_status", "key_offset_frames", "tc_status", "duration_frames", "verdict"}
KEY_ENUM = {"match", "prefix_differs", "count_differs", "bad_frame_count"}
TC_ENUM = {"ok", "duration_mismatch", "invalid_code", "out_before_in"}
VERDICT_ENUM = {"pass", "fix"}
RELEASE_ENUM = {"release", "hold"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[A-Za-z]*\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _validate(obj: Any, case_input: Any) -> list[str]:
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj, dict):
        return ["FIX: Answer must be one JSON object."]
    keys = set(obj.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing top-level keys: %s." % ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove unknown top-level keys: %s." % ", ".join(extra))
        return fixes
    if not isinstance(obj["reel"], str):
        fixes.append("FIX: reel must be a string.")
    elif obj["reel"] not in text:
        fixes.append("FIX: reel must be copied exactly from the sheet.")
    if not _is_int(obj["items_to_fix"]) or obj["items_to_fix"] < 0:
        fixes.append("FIX: items_to_fix must be a whole number 0 or more.")
    if obj["release"] not in RELEASE_ENUM or not isinstance(obj["release"], str):
        fixes.append("FIX: release must be release or hold.")
    items = obj["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list, one entry per clip row.")
        return fixes
    fix_count = 0
    for i, it in enumerate(items):
        tag = "items[%d]" % i
        if not isinstance(it, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(it.keys()) != ITEM_KEYS:
            fixes.append("FIX: %s must have exactly the keys %s." % (tag, ", ".join(sorted(ITEM_KEYS))))
            continue
        ok_types = True
        if not isinstance(it["clip"], str):
            fixes.append("FIX: %s clip must be a string." % tag)
            ok_types = False
        elif it["clip"] not in text:
            fixes.append("FIX: %s clip must be copied exactly from the sheet." % tag)
        if not isinstance(it["key_status"], str) or it["key_status"] not in KEY_ENUM:
            fixes.append("FIX: %s key_status must be one of %s." % (tag, ", ".join(sorted(KEY_ENUM))))
            ok_types = False
        if not isinstance(it["tc_status"], str) or it["tc_status"] not in TC_ENUM:
            fixes.append("FIX: %s tc_status must be one of %s." % (tag, ", ".join(sorted(TC_ENUM))))
            ok_types = False
        if not isinstance(it["verdict"], str) or it["verdict"] not in VERDICT_ENUM:
            fixes.append("FIX: %s verdict must be pass or fix." % tag)
            ok_types = False
        if not _is_int(it["key_offset_frames"]):
            fixes.append("FIX: %s key_offset_frames must be a whole number." % tag)
            ok_types = False
        if not _is_int(it["duration_frames"]) or it["duration_frames"] < 0:
            fixes.append("FIX: %s duration_frames must be a whole number 0 or more." % tag)
            ok_types = False
        if not ok_types:
            continue
        if it["key_status"] != "count_differs" and it["key_offset_frames"] != 0:
            fixes.append("FIX: %s key_offset_frames must be 0 unless key_status is count_differs." % tag)
        if it["key_status"] == "count_differs" and it["key_offset_frames"] == 0:
            fixes.append("FIX: %s count_differs needs a non-zero key_offset_frames." % tag)
        if it["tc_status"] in ("invalid_code", "out_before_in") and it["duration_frames"] != 0:
            fixes.append("FIX: %s duration_frames must be 0 for %s." % (tag, it["tc_status"]))
        if it["tc_status"] in ("ok", "duration_mismatch") and it["duration_frames"] <= 0:
            fixes.append("FIX: %s duration_frames must be out minus in, above 0." % tag)
        want = "pass" if (it["key_status"] == "match" and it["tc_status"] == "ok") else "fix"
        if it["verdict"] != want:
            fixes.append("FIX: %s verdict must be %s (pass only when key_status is match and tc_status is ok)." % (tag, want))
        if want == "fix":
            fix_count += 1
    if _is_int(obj["items_to_fix"]) and obj["items_to_fix"] != fix_count:
        fixes.append("FIX: items_to_fix must equal the number of items with verdict fix (%d)." % fix_count)
    want_rel = "release" if fix_count == 0 else "hold"
    if obj["release"] in RELEASE_ENUM and obj["release"] != want_rel:
        fixes.append("FIX: release must be %s when %d clips need fixing." % (want_rel, fix_count))
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output must be a single valid JSON object with no extra text (%s)." % err]
    return _validate(obj, case_input)


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, (int, float)):
        if not _is_int(got) or int(got) != int(exp):
            errs.append("FAIL: %s expected %s." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    obj, err = _parse(output) if isinstance(output, str) else (None, "not text")
    if err is not None:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp(expected, obj, "answer", errors)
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
