#!/usr/bin/env python3
"""Deterministic renderer for intent-router.

The <=3B student only reads the request, copies the CHOICES card, lists the skills the request
asks for, and lets the decision model (d1-2B) answer `primary` and `multi_step`. This script does
the mechanical rest: validate the card, validate and dedupe the matched skills, order the route by
the card, keep one route entry per matched skill, and write the final JSON object.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

# The routing card: every skill id the router may route, in card order for membership checks.
CARD = (
    "chart-builder",
    "spreadsheet-builder",
    "csv-table-normalize",
    "invoice-extract",
    "json-repair-validate",
    "datetime-normalize",
    "shipping-tracking-extract",
    "branch-name-gen",
    "conventional-commit",
    "ssh-config-entry",
)


class Bad(Exception):
    """A reply the renderer cannot render."""


def _fail(message: str) -> None:
    print("FIX: " + message)
    sys.exit(1)


def _parse(raw_text: str) -> dict[str, Any]:
    raw = raw_text.strip()
    if not raw:
        raise Bad(
            "the reply is empty; reply with one JSON object with keys choices, matched, primary, multi_step."
        )
    if "```" in raw:
        raise Bad(
            "remove markdown code fences; reply with one raw JSON object and no other text."
        )
    try:
        obj = json.loads(raw)
    except ValueError:
        raise Bad(
            "the reply is not valid JSON; reply with one raw JSON object and no other text."
        )
    if not isinstance(obj, dict):
        raise Bad("the reply must be one JSON object.")
    return obj


def _valid_choices(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        raise Bad(
            "choices must be a non-empty list copied from the input CHOICES array."
        )
    if len(value) > 16:
        raise Bad("choices has more entries than a routing card can hold (max 16).")
    seen: set[str] = set()
    cleaned: list[dict[str, str]] = []
    for index, entry in enumerate(value, start=1):
        if not isinstance(entry, dict):
            raise Bad(f"choices entry {index} must be an object with skill and when.")
        skill = entry.get("skill")
        when = entry.get("when")
        if not isinstance(skill, str) or not skill.strip():
            raise Bad(f"choices entry {index} has no skill string.")
        if not isinstance(when, str) or not when.strip():
            raise Bad(f"choices entry {index} has no when string.")
        skill = skill.strip()
        if skill not in CARD:
            raise Bad(
                f"skill {skill!r} is not on the routing card; the router cannot route it."
            )
        if skill in seen:
            raise Bad(f"choices lists skill {skill!r} twice; copy CHOICES once each.")
        seen.add(skill)
        cleaned.append({"skill": skill, "when": when.strip()})
    return cleaned


def _valid_matched(value: Any, choice_skills: list[str]) -> list[str]:
    if not isinstance(value, list) or not value:
        raise Bad("matched must be a non-empty list of skill ids from choices.")
    matched: list[str] = []
    for index, skill in enumerate(value, start=1):
        if not isinstance(skill, str) or not skill.strip():
            raise Bad(f"matched entry {index} must be one skill id string.")
        skill = skill.strip()
        if skill not in choice_skills:
            raise Bad(
                f"matched entry {index} names {skill!r}, which is not in choices."
            )
        if skill not in matched:
            matched.append(skill)
    return matched


def _primary_skill(value: Any, choice_skills: list[str]) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Bad("primary must be one skill id string from choices.")
    skill = value.strip()
    if skill not in choice_skills:
        raise Bad(f"primary {skill!r} is not a skill in choices.")
    return skill


def render(raw_text: str) -> str:
    obj = _parse(raw_text)
    choices = _valid_choices(obj.get("choices"))
    choice_skills = [entry["skill"] for entry in choices]
    matched = _valid_matched(obj.get("matched"), choice_skills)
    primary = _primary_skill(obj.get("primary"), choice_skills)
    multi_step = obj.get("multi_step")
    if not isinstance(multi_step, bool):
        raise Bad("multi_step must be true or false, not a string or number.")

    # The decision model says whether the request is multi-step. A one-skill request routes only
    # the primary; a multi-step request routes every matched skill. Dedupe keeps one entry each.
    route_skills = list(matched)
    if multi_step:
        if primary not in route_skills:
            route_skills.append(primary)
    else:
        route_skills = [primary]
    route_skills = [skill for skill in choice_skills if skill in route_skills]

    # The primary is the highest-confidence entry; the other matched skills rank below it.
    other_confidence = 0.90
    route: list[dict[str, Any]] = []
    for skill in route_skills:
        if skill == primary:
            value = 0.95
        else:
            value = round(max(0.5, other_confidence), 2)
            other_confidence = max(0.5, other_confidence - 0.05)
        route.append({"skill": skill, "confidence": value})

    return json.dumps(
        {"route": route, "primary": primary, "multi_step": len(route) >= 2},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render an intent-router reply into the final route object."
    )
    parser.add_argument(
        "--input", required=True, help="File holding the student's raw reply."
    )
    args = parser.parse_args()
    try:
        raw_text = open(args.input, encoding="utf-8").read()
        print(render(raw_text))
        return 0
    except Bad as exc:
        _fail(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
