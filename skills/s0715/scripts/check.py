#!/usr/bin/env python3
"""Two-layer checker for s0715 (compile a game score sheet).

Layer 1 (runtime): sees only the input text and the student's answer.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

POINTS = {
    "two_point_basket": 2,
    "three_point_basket": 3,
    "free_throw": 1,
    "touchdown": 6,
    "field_goal": 3,
    "extra_point": 1,
    "two_point_conversion": 2,
    "safety": 2,
    "foul": 0,
}
TOP_KEYS = ["home_team", "away_team", "events", "home_points", "away_points",
            "home_fouls", "away_fouls", "winner"]
EVENT_KEYS = ["player", "side", "play", "points"]


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON text."
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty."
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Answer with one JSON object only, no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys " + ", ".join(TOP_KEYS) + "."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Unknown key '{k}'. Remove it.")
    if fixes:
        return fixes
    text = _input_text(case_input)
    for k in ("home_team", "away_team"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append(f"FIX: '{k}' must be text.")
        elif v not in text:
            fixes.append(f"FIX: '{k}' value '{v}' is not written that way in the sheet. Copy the team name exactly.")
    for k in ("home_points", "away_points", "home_fouls", "away_fouls"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: '{k}' must be a whole number 0 or more (no quotes).")
    if obj["winner"] not in ("home", "away", "tie") or not isinstance(obj["winner"], str):
        fixes.append("FIX: 'winner' must be exactly home, away or tie.")
    events = obj["events"]
    if not isinstance(events, list) or not events:
        fixes.append("FIX: 'events' must be a non-empty list with one object per play line.")
        return fixes
    sums = {"home": 0, "away": 0}
    fouls = {"home": 0, "away": 0}
    ok = True
    for i, ev in enumerate(events, 1):
        if not isinstance(ev, dict):
            fixes.append(f"FIX: events[{i}] must be an object.")
            ok = False
            continue
        miss = [k for k in EVENT_KEYS if k not in ev]
        extra = [k for k in ev if k not in EVENT_KEYS]
        if miss or extra:
            fixes.append(f"FIX: events[{i}] must have exactly keys player, side, play, points.")
            ok = False
            continue
        if not isinstance(ev["player"], str) or ev["player"] not in text:
            fixes.append(f"FIX: events[{i}] player {ev['player']!r} is not written that way in the sheet. Copy the name exactly, without jersey number.")
            ok = False
        if ev["side"] not in ("home", "away") or not isinstance(ev["side"], str):
            fixes.append(f"FIX: events[{i}] side must be home or away.")
            ok = False
            continue
        if not isinstance(ev["play"], str) or ev["play"] not in POINTS:
            fixes.append(f"FIX: events[{i}] play must be one of: " + ", ".join(POINTS) + ".")
            ok = False
            continue
        if not _is_int(ev["points"]):
            fixes.append(f"FIX: events[{i}] points must be a whole number.")
            ok = False
            continue
        if ev["points"] != POINTS[ev["play"]]:
            fixes.append(f"FIX: events[{i}] play {ev['play']} is worth {POINTS[ev['play']]} points, not {ev['points']}.")
        sums[ev["side"]] += int(ev["points"])
        if ev["play"] == "foul":
            fouls[ev["side"]] += 1
    if ok:
        for side in ("home", "away"):
            if _is_int(obj[side + "_points"]) and obj[side + "_points"] != sums[side]:
                fixes.append(f"FIX: {side}_points should be {sums[side]} (sum of the {side} events), not {obj[side + '_points']}.")
            if _is_int(obj[side + "_fouls"]) and obj[side + "_fouls"] != fouls[side]:
                fixes.append(f"FIX: {side}_fouls should be {fouls[side]} (count of {side} foul events), not {obj[side + '_fouls']}.")
        if sums["home"] > sums["away"]:
            w = "home"
        elif sums["away"] > sums["home"]:
            w = "away"
        else:
            w = "tie"
        if obj["winner"] in ("home", "away", "tie") and obj["winner"] != w:
            fixes.append(f"FIX: winner should be {w} for totals {sums['home']} to {sums['away']}.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if len(errs) >= 8:
        return
    if isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)) or abs(act - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, dict):
        if not isinstance(act, dict) or set(act.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], act[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append(f"FAIL: {path} should have {len(exp)} items.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", errs)
    else:
        if act != exp:
            errs.append(f"FAIL: {path} differs from the expected value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output)
    if err:
        if err not in errors:
            errors.append(err)
        return errors
    cmp_errs: list[str] = []
    _cmp(expected, obj, "answer", cmp_errs)
    errors.extend(cmp_errs)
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
