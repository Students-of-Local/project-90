#!/usr/bin/env python3
"""Two-layer checker for s0512 (locate and obtain geographic databases)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MATCH = ("match", "no_match")
ACTION = ("download", "submit_request", "buy_license", "none")


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object only, with no fences or extra words."]
    if set(data.keys()) != {"datasets", "match_count"}:
        return ["FIX: Top-level keys must be exactly datasets and match_count."]
    ds = data["datasets"]
    if not isinstance(ds, list) or not ds:
        return ["FIX: datasets must be a non-empty list, one object per catalog entry."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    n_match = 0
    for i, d in enumerate(ds):
        tag = f"datasets[{i}]"
        if not isinstance(d, dict) or set(d.keys()) != {"name", "match", "action"}:
            fixes.append(f"FIX: {tag} must have exactly name, match, action.")
            continue
        if not isinstance(d["name"], str) or not d["name"]:
            fixes.append(f"FIX: {tag}.name must be the catalog title as text.")
        elif d["name"] not in text:
            fixes.append(f"FIX: {tag}.name must be copied exactly from the catalog.")
        if d["match"] not in MATCH or not isinstance(d["match"], str):
            fixes.append(f"FIX: {tag}.match must be match or no_match.")
            continue
        if not isinstance(d["action"], str) or d["action"] not in ACTION:
            fixes.append(f"FIX: {tag}.action must be download, submit_request, buy_license or none.")
            continue
        if d["match"] == "match":
            n_match += 1
        elif d["action"] != "none":
            fixes.append(f"FIX: {tag} is no_match so action must be none.")
    mc = data["match_count"]
    if not _is_int(mc):
        fixes.append("FIX: match_count must be a whole number.")
    elif int(mc) != n_match:
        fixes.append(f"FIX: match_count must equal the number of match entries ({n_match}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            exp = None
    if not isinstance(exp, dict):
        return ["FAIL: case has no usable expected answer."]
    got = _parse(output)
    errs: list[str] = []
    if set(got.keys()) != set(exp.keys()):
        return ["FAIL: top-level keys differ from expected."]
    gd, ed = got["datasets"], exp["datasets"]
    if len(gd) != len(ed):
        errs.append(f"FAIL: expected {len(ed)} entries, got {len(gd)}.")
    else:
        for i, (g, e) in enumerate(zip(gd, ed)):
            for k in ("name", "match", "action"):
                if not isinstance(g.get(k), str) or g.get(k) != e.get(k):
                    errs.append(f"FAIL: datasets[{i}].{k} expected {e.get(k)!r}, got {g.get(k)!r}.")
    if not _is_int(got["match_count"]) or int(got["match_count"]) != exp["match_count"]:
        errs.append(f"FAIL: match_count expected {exp['match_count']}.")
    return errs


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
