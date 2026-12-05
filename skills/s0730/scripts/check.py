#!/usr/bin/env python3
"""Two-layer checker for s0730 (verify key numbers and time codes)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEY_STATUS = ("match", "mismatch", "malformed")
TC_STATUS = ("ok", "invalid_code", "out_before_in", "duration_error")
CLIP_KEYS = {"clip_name", "key_number_status", "timecode_status"}


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Reply with the JSON object only." % exc


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {"clips"}:
        return ['FIX: Output must be an object with exactly one key "clips".']
    clips = obj["clips"]
    if not isinstance(clips, list) or not clips:
        return ['FIX: "clips" must be a non-empty list, one entry per cut-list clip.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, c in enumerate(clips):
        tag = "clips[%d]" % i
        if not isinstance(c, dict) or set(c.keys()) != CLIP_KEYS:
            fixes.append("FIX: %s must have exactly clip_name, key_number_status, timecode_status." % tag)
            continue
        if not isinstance(c["clip_name"], str):
            fixes.append("FIX: %s clip_name must be text." % tag)
        elif c["clip_name"] not in text:
            fixes.append("FIX: %s clip_name %r is not in the input; copy it exactly." % (tag, c["clip_name"]))
        if c["key_number_status"] not in KEY_STATUS or not isinstance(c["key_number_status"], str):
            fixes.append("FIX: %s key_number_status must be one of %s." % (tag, ", ".join(KEY_STATUS)))
        if c["timecode_status"] not in TC_STATUS or not isinstance(c["timecode_status"], str):
            fixes.append("FIX: %s timecode_status must be one of %s." % (tag, ", ".join(TC_STATUS)))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    exp_clips = expected["clips"]
    got = obj["clips"]
    if len(got) != len(exp_clips):
        return ["FAIL: expected %d clips, got %d." % (len(exp_clips), len(got))]
    for i, (g, e) in enumerate(zip(got, exp_clips)):
        for k in ("clip_name", "key_number_status", "timecode_status"):
            gv, ev = g.get(k), e[k]
            if type(gv) is not type(ev) or gv != ev:
                errors.append("FAIL: clips[%d].%s expected %r, got %r." % (i, k, ev, gv))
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
