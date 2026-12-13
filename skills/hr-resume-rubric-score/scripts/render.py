#!/usr/bin/env python3
"""Deterministic renderer for the hr-resume-rubric-score Project 90 skill.

P vs NP split: the <=3B student only extracts facts (name, years, skills, certifications,
authorization) and copies each rubric line's weight and mandatory flag plus one verbatim
evidence phrase. Every number that a human would otherwise add up by hand is computed here
with decimal.Decimal: the weighted score, the maximum score, the percentage, the mandatory
gate, and the deterministic recommendation.

Input on stdin/stdout only: `--input <raw student text>`. The renderer never sees the case,
so it validates shape only; scripts/check.py re-derives everything from the case input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

CARD_KEYS = (
    "candidate_name",
    "years_experience",
    "required_skills_found",
    "certifications_found",
    "work_auth",
    "rubric_scores",
)
ENTRY_KEYS = {"criterion_id", "weight", "mandatory", "met", "evidence"}
HOLD_BELOW = Decimal("70")
REJECT_BELOW = Decimal("50")
CENT = Decimal("0.01")
CRITERION_RE = re.compile(r"^C(\d+)$")


def _fixes_for_keys(data: dict) -> list[str]:
    missing = [k for k in CARD_KEYS if k not in data]
    extra = sorted(k for k in data if k not in CARD_KEYS)
    out: list[str] = []
    if missing:
        out.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        out.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    return out


def _clean_text(value: object) -> str:
    return " ".join(str(value).split())


def _to_bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "yes", "y", "1"}:
            return True
        if low in {"false", "no", "n", "0"}:
            return False
    return None


def _to_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and re.fullmatch(r"\s*\d+\s*", value):
        return int(value.strip())
    return None


def _to_str_list(value: object) -> list[str] | None:
    if isinstance(value, str):
        value = [part for part in re.split(r"[;\n]", value)]
    if not isinstance(value, list):
        return None
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            return None
        text = _clean_text(item)
        if text:
            out.append(text)
    return out


def _entries(raw: object) -> tuple[list[dict] | None, list[str]]:
    if isinstance(raw, dict):
        pairs = [
            {"criterion_id": key, **val} if isinstance(val, dict) else None
            for key, val in raw.items()
        ]
        if any(item is None for item in pairs):
            return None, [
                "FIX: Every `rubric_scores` value must be an object with weight, mandatory, met, evidence."
            ]
        return pairs, []
    if not isinstance(raw, list):
        return None, [
            "FIX: `rubric_scores` must be a list of criterion objects, one per rubric line."
        ]
    if not raw:
        return None, [
            "FIX: `rubric_scores` is empty. Add one object for every rubric line."
        ]
    return raw, []


def _sort_key(criterion_id: str) -> tuple[int, str]:
    match = CRITERION_RE.match(criterion_id)
    return (int(match.group(1)), criterion_id) if match else (10**6, criterion_id)


def render_card(raw_text: str) -> tuple[str | None, list[str]]:
    """Turn one raw student card into the final scored record, or return FIX lines."""
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the candidate facts and rubric_scores."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    fixes = _fixes_for_keys(data)
    if fixes:
        return None, fixes

    name = _clean_text(data["candidate_name"])
    if not name:
        return None, [
            "FIX: `candidate_name` must be a non-empty string copied from the resume."
        ]

    years = _to_int(data["years_experience"])
    if years is None or years < 0:
        return None, [
            "FIX: `years_experience` must be a whole number of years, for example 6."
        ]

    skills = _to_str_list(data["required_skills_found"])
    if skills is None:
        return None, [
            "FIX: `required_skills_found` must be a JSON list of skill strings."
        ]
    certs = _to_str_list(data["certifications_found"])
    if certs is None:
        return None, [
            "FIX: `certifications_found` must be a JSON list of certification strings."
        ]

    work_auth = _to_bool(data["work_auth"])
    if work_auth is None:
        return None, ["FIX: `work_auth` must be a JSON boolean, true or false."]

    entries, entry_fixes = _entries(data["rubric_scores"])
    if entries is None:
        return None, entry_fixes

    scores: dict[str, dict] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            return None, ["FIX: Every `rubric_scores` entry must be a JSON object."]
        missing = [
            k for k in ("weight", "mandatory", "met", "evidence") if k not in entry
        ]
        if missing:
            return None, [
                f"FIX: A `rubric_scores` entry is missing keys: {', '.join(missing)}."
            ]
        criterion_id = _clean_text(entry.get("criterion_id", ""))
        if not criterion_id:
            return None, [
                "FIX: Every `rubric_scores` entry needs `criterion_id`, for example C1."
            ]
        weight = _to_int(entry["weight"])
        if weight is None or weight <= 0:
            return None, [
                f"FIX: `weight` for {criterion_id} must be the positive number printed on its rubric line."
            ]
        mandatory = _to_bool(entry["mandatory"])
        met = _to_bool(entry["met"])
        if mandatory is None or met is None:
            return None, [
                f"FIX: `mandatory` and `met` for {criterion_id} must be JSON booleans."
            ]
        evidence = (
            _clean_text(entry["evidence"]) if isinstance(entry["evidence"], str) else ""
        )
        if not isinstance(entry["evidence"], str):
            return None, [
                f"FIX: `evidence` for {criterion_id} must be a string copied from the resume."
            ]
        if criterion_id in scores:
            return None, [
                f"FIX: `rubric_scores` lists {criterion_id} more than once. Keep one entry per rubric line."
            ]
        scores[criterion_id] = {
            "weight": weight,
            "mandatory": mandatory,
            "met": met,
            "evidence": evidence,
        }

    max_score = sum(item["weight"] for item in scores.values())
    score = sum(item["weight"] for item in scores.values() if item["met"])
    gate = all(item["met"] for item in scores.values() if item["mandatory"])
    percentage = (Decimal(score) * 100 / Decimal(max_score)).quantize(
        CENT, rounding=ROUND_HALF_UP
    )
    if not gate or percentage < REJECT_BELOW:
        recommendation = "reject"
    elif percentage < HOLD_BELOW:
        recommendation = "hold"
    else:
        recommendation = "advance"

    record = {
        "candidate_name": name,
        "years_experience": years,
        "required_skills_found": skills,
        "certifications_found": certs,
        "work_auth": work_auth,
        "rubric_scores": {key: scores[key] for key in sorted(scores, key=_sort_key)},
        "score": score,
        "max_score": max_score,
        "percentage": float(percentage),
        "mandatory_gate_passed": gate,
        "recommendation": recommendation,
    }
    return json.dumps(record, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    rendered, fixes = render_card(Path(args.input).read_text(encoding="utf-8"))
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
