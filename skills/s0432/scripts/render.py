#!/usr/bin/env python3
"""Rebuild the six-row solar checklist from the reply's project and grounding status."""
from __future__ import annotations

import argparse
import json
import sys

STATUSES = {"pass", "fail", "not_applicable"}

# Five rows are invariant. Only the grounding status comes from the reply.
ROWS = (
    ("array", "verify_panel_count", "pass"),
    ("mounting", "verify_torque", "not_applicable"),
    ("grounding", "verify_grounding", None),
    ("documentation", "verify_labels", "not_applicable"),
    ("inverter", "verify_inverter_commissioned", "not_applicable"),
    ("documentation", "verify_permits", "not_applicable"),
)


def fail(message: str) -> int:
    sys.stdout.write("FIX: " + message + "\n")
    return 1


def parse_object(raw: str):
    text = raw.strip()
    if not text:
        return None, "Reply is empty. Output one JSON object with project and items."
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None, "Output one JSON object with project and six items, and no other prose."
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None, "JSON did not parse. Use one object, double quotes, and no trailing commas."
    if not isinstance(data, dict):
        return None, "The reply must be a JSON object with project and items."
    return data, None


def grounding_status(items: object):
    if not isinstance(items, list):
        return None
    found = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if item.get("area") != "grounding" or item.get("check") != "verify_grounding":
            continue
        status = item.get("status")
        if status in STATUSES:
            found.append(status)
    for status in found:
        if status in ("pass", "fail"):
            return status
    if found:
        return found[0]
    return None


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--input")
    try:
        args, _unknown = parser.parse_known_args()
    except SystemExit:
        return fail("Output one JSON object with project and items.")
    if not args.input:
        return fail("Output one JSON object with project and items.")
    try:
        with open(args.input, encoding="utf-8") as handle:
            raw = handle.read()
    except OSError:
        return fail("Output one JSON object with project and items.")
    data, error = parse_object(raw)
    if error:
        return fail(error)
    project = data.get("project")
    if not isinstance(project, str) or project.strip() == "":
        return fail("Set project to the site name, copied with its original capitals, such as Harbor Supply Co.")
    status = grounding_status(data.get("items"))
    if status is None:
        return fail(
            "Include one grounding row: area grounding, check verify_grounding, "
            "status fail for grounding not verified or grounding failed, "
            "status pass for grounding verified or grounding passed. "
            "grounding not verified is fail, not pass. Do not add a wiring row."
        )
    items = []
    for area, check, fixed in ROWS:
        items.append({"area": area, "check": check, "status": status if fixed is None else fixed})
    sys.stdout.write(json.dumps({"project": project.strip(), "items": items}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.stdout.write(
            "FIX: Output one JSON object with project and a grounding row "
            "(area grounding, check verify_grounding, status pass or fail).\n"
        )
        sys.exit(1)
