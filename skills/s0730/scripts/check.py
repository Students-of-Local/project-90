#!/usr/bin/env python3
"""Two-layer checker for s0730 (verify key numbers and time codes)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NL = chr(10)
KEY = ["match", "mismatch"]
TC = ["match", "mismatch", "invalid"]
VERD = ["verified", "fix_key_number", "fix_timecode", "fix_both"]


def _load(output: str) -> Any:
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = NL.join(lines).strip()
    return json.loads(text)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _verdict(k: str, t: str) -> str:
    if k == "match" and t == "match":
        return "verified"
    if k == "mismatch" and t == "match":
        return "fix_key_number"
    if k == "match":
        return "fix_timecode"
    return "fix_both"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        data = _load(output)
    except Exception:
        return ["FIX: Output must be exactly one JSON object with no extra text."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(data.keys()) != {"reel", "clips", "verified_count"}:
        fixes.append("FIX: Keys must be exactly reel, clips, verified_count.")
        return fixes
    if not isinstance(data["reel"], str):
        fixes.append("FIX: reel must be a string.")
    elif data["reel"] not in text:
        fixes.append("FIX: reel must be copied exactly from the sheet header.")
    clips = data["clips"]
    if not isinstance(clips, list) or not clips:
        fixes.append("FIX: clips must be a non-empty list, one object per clip.")
        return fixes
    verified = 0
    for i, c in enumerate(clips):
        tag = "clips[%d]" % i
        if not isinstance(c, dict) or set(c.keys()) != {"clip_id", "key_status", "timecode_status", "verdict"}:
            fixes.append("FIX: %s needs exactly clip_id, key_status, timecode_status, verdict." % tag)
            continue
        if not isinstance(c["clip_id"], str) or c["clip_id"] not in text:
            fixes.append("FIX: %s clip_id must be copied exactly from the sheet." % tag)
        ok = True
        if c["key_status"] not in KEY or not isinstance(c["key_status"], str):
            fixes.append("FIX: %s key_status must be match or mismatch." % tag)
            ok = False
        if c["timecode_status"] not in TC or not isinstance(c["timecode_status"], str):
            fixes.append("FIX: %s timecode_status must be match, mismatch or invalid." % tag)
            ok = False
        if c["verdict"] not in VERD or not isinstance(c["verdict"], str):
            fixes.append("FIX: %s verdict must be verified, fix_key_number, fix_timecode or fix_both." % tag)
            ok = False
        if ok and _verdict(c["key_status"], c["timecode_status"]) != c["verdict"]:
            fixes.append("FIX: %s verdict does not follow from key_status and timecode_status." % tag)
        if c["verdict"] == "verified":
            verified += 1
    vc = data["verified_count"]
    if not _is_int(vc):
        fixes.append("FIX: verified_count must be a whole number.")
    elif int(vc) != verified:
        fixes.append("FIX: verified_count must equal the number of clips with verdict verified (%d)." % verified)
    return fixes


def _diff(a: Any, b: Any, path: str, out: list[str]) -> None:
    if isinstance(b, bool):
        if a is not b:
            out.append("FAIL: %s differs." % path)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            out.append("FAIL: %s keys differ." % path)
            return
        for k in b:
            _diff(a[k], b[k], path + "." + k, out)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            out.append("FAIL: %s list differs." % path)
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, "%s[%d]" % (path, i), out)
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            out.append("FAIL: %s expected %r." % (path, b))
    elif isinstance(b, int):
        if not _is_int(a) or int(a) != b:
            out.append("FAIL: %s expected %r." % (path, b))
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            out.append("FAIL: %s expected %r." % (path, b))
    else:
        if a != b:
            out.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    try:
        data = _load(output)
    except Exception:
        return errors or ["FAIL: output is not JSON."]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _diff(data, expected, "answer", errors)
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
