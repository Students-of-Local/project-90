#!/usr/bin/env python3
"""Deterministic two-layer checker for the intent-router Project 90 skill.

Layer 1 (`runtime`) inspects only the case input and the candidate output: one JSON object with
exactly route, primary and multi_step; route entries name skills from the input CHOICES card, are
unique, keep CHOICES order, and carry a confidence from 0 to 1; primary is a CHOICES skill present
in route with the highest confidence; multi_step matches the route length.
Layer 2 (`grade`) runs Layer 1, then compares the route skill sequence, primary and multi_step
against the hidden expected object.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

OUTPUT_KEYS = {"route", "primary", "multi_step"}
ROUTE_KEYS = {"skill", "confidence"}


def _choice_skills(input_value: Any) -> tuple[list[str] | None, list[str]]:
    """The skill ids of the input CHOICES card, or FIX lines when the card itself is unreadable."""
    if isinstance(input_value, str):
        try:
            payload = json.loads(input_value)
        except ValueError:
            return None, ["FIX: the case input is not JSON, so CHOICES cannot be read."]
    else:
        payload = input_value
    if not isinstance(payload, dict):
        return None, [
            "FIX: the case input must be one JSON object with REQUEST and CHOICES."
        ]
    choices = payload.get("CHOICES")
    if not isinstance(choices, list) or not choices:
        return None, ["FIX: the case input has no non-empty CHOICES array."]
    skills: list[str] = []
    for index, entry in enumerate(choices, start=1):
        if not isinstance(entry, dict):
            return None, [f"FIX: CHOICES entry {index} is not an object."]
        skill = entry.get("skill")
        when = entry.get("when")
        if not isinstance(skill, str) or not skill.strip():
            return None, [f"FIX: CHOICES entry {index} has no skill string."]
        if not isinstance(when, str) or not when.strip():
            return None, [f"FIX: CHOICES entry {index} has no when string."]
        if skill.strip() in skills:
            return None, [f"FIX: CHOICES lists skill {skill.strip()!r} twice."]
        skills.append(skill.strip())
    return skills, []


def parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one JSON object with route, primary and multi_step."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object."
        ]
    try:
        obj = json.loads(raw)
    except ValueError:
        return None, [
            "FIX: Output is not valid JSON. Output one raw JSON object and no other text."
        ]
    if not isinstance(obj, dict):
        return None, [
            "FIX: Output must be one JSON object with route, primary and multi_step."
        ]
    keys = set(obj)
    missing = sorted(OUTPUT_KEYS - keys)
    extra = sorted(keys - OUTPUT_KEYS)
    if missing:
        return None, ["FIX: Missing required keys: " + ", ".join(missing) + "."]
    if extra:
        return None, ["FIX: Extra keys not allowed: " + ", ".join(extra) + "."]
    return obj, []


def _is_confidence(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0.0 <= float(value) <= 1.0
    )


def check_runtime(input_value: Any, output: str) -> list[str]:
    choice_skills, fixes = _choice_skills(input_value)
    if fixes:
        return fixes
    obj, fixes = parse_output(output)
    if fixes:
        return fixes
    assert obj is not None and choice_skills is not None

    route = obj["route"]
    if not isinstance(route, list) or not route:
        return ["FIX: route must be a non-empty list with one entry per matched skill."]
    skills: list[str] = []
    confidence: dict[str, float] = {}
    for index, entry in enumerate(route, start=1):
        if not isinstance(entry, dict):
            return [
                f"FIX: route entry {index} must be an object with skill and confidence."
            ]
        if set(entry) != ROUTE_KEYS:
            return [f"FIX: route entry {index} must have exactly skill and confidence."]
        skill = entry["skill"]
        if not isinstance(skill, str) or not skill.strip():
            return [f"FIX: route entry {index} has no skill string."]
        skill = skill.strip()
        if skill not in choice_skills:
            return [
                f"FIX: route entry {index} names {skill!r}, which is not in CHOICES."
            ]
        if skill in confidence:
            return [
                f"FIX: route lists skill {skill!r} more than once; one entry per skill."
            ]
        if not _is_confidence(entry["confidence"]):
            return [
                f"FIX: route entry {index} confidence must be a number from 0 to 1."
            ]
        confidence[skill] = float(entry["confidence"])
        skills.append(skill)

    order = [choice_skills.index(skill) for skill in skills]
    if order != sorted(order):
        return ["FIX: route must keep the CHOICES order."]

    primary = obj["primary"]
    if not isinstance(primary, str) or primary.strip() not in choice_skills:
        return ["FIX: primary must be one skill id from CHOICES."]
    primary = primary.strip()
    if primary not in confidence:
        return ["FIX: primary must also appear in route."]
    if confidence[primary] < max(confidence.values()):
        return ["FIX: primary must be a highest-confidence route entry."]

    multi_step = obj["multi_step"]
    if not isinstance(multi_step, bool):
        return ["FIX: multi_step must be true or false, not a string or number."]
    if multi_step != (len(skills) >= 2):
        return [
            "FIX: multi_step must be true exactly when route holds two or more skills."
        ]
    return []


def _expected_route(expected: Any) -> list[str] | None:
    if not isinstance(expected, dict) or not isinstance(expected.get("route"), list):
        return None
    skills: list[str] = []
    for entry in expected["route"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("skill"), str):
            return None
        skills.append(entry["skill"])
    return skills


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    expected = case.get("expected")
    expected_skills = _expected_route(expected)
    if expected_skills is None:
        return ["FAIL: expected has no route list to compare against."]
    got_skills = [entry["skill"] for entry in obj["route"]]
    if got_skills != expected_skills:
        return [f"FAIL: route skills are {got_skills!r}, expected {expected_skills!r}."]
    if obj["primary"] != expected.get("primary"):
        return [
            f"FAIL: primary is {obj['primary']!r}, expected {expected.get('primary')!r}."
        ]
    if obj["multi_step"] is not expected.get("multi_step"):
        return [
            f"FAIL: multi_step is {obj['multi_step']!r}, expected {expected.get('multi_step')!r}."
        ]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(case.get("input"), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
