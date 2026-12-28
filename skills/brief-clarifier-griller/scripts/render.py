"""Deterministic per-artifact slot compiler for brief-clarifier-griller."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {
    "artifact_type",
    "quoted_or_proper_title",
    "sender_and_recipient",
    "date_or_time",
    "venue_or_address",
    "domain_name",
    "spreadsheet_columns",
    "cad_dimensions_mm",
    "cad_material",
    "concrete_details_or_metrics",
    "questions",
}
VALID_TYPES = {"poster", "presentation", "letter", "document", "website", "spreadsheet", "cad"}

# Exact mapping from each artifact_type to its 3 literal source keys -> canonical slot names
ARTIFACT_SLOT_MAP: dict[str, tuple[tuple[str, str], tuple[str, str], tuple[str, str]]] = {
    "poster": (
        ("quoted_or_proper_title", "subject_title"),
        ("date_or_time", "date_or_spec"),
        ("venue_or_address", "location_or_facts"),
    ),
    "presentation": (
        ("quoted_or_proper_title", "subject_title"),
        ("date_or_time", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
    "letter": (
        ("sender_and_recipient", "subject_title"),
        ("date_or_time", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
    "document": (
        ("quoted_or_proper_title", "subject_title"),
        ("date_or_time", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
    "website": (
        ("quoted_or_proper_title", "subject_title"),
        ("domain_name", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
    "spreadsheet": (
        ("quoted_or_proper_title", "subject_title"),
        ("spreadsheet_columns", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
    "cad": (
        ("cad_dimensions_mm", "subject_title"),
        ("cad_material", "date_or_spec"),
        ("concrete_details_or_metrics", "location_or_facts"),
    ),
}

_STRING_FIELDS = tuple(sorted(REQUIRED_KEYS - {"artifact_type", "questions"}))


def render_gate(spec: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(spec, dict):
        return None, "FIX: Output must be a JSON object."
    if set(spec.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(spec.keys()))
        extra = sorted(set(spec.keys()) - REQUIRED_KEYS)
        return None, f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."
    atype = spec["artifact_type"]
    if not isinstance(atype, str) or atype not in VALID_TYPES:
        return None, "FIX: artifact_type must be poster, presentation, letter, document, website, spreadsheet, or cad."
    for key in _STRING_FIELDS:
        if not isinstance(spec[key], str):
            return None, f"FIX: '{key}' must be a string (exact verbatim quote from prompt, or \"\" if absent)."
    qs = spec["questions"]
    if not isinstance(qs, list) or not all(isinstance(q, str) for q in qs):
        return None, "FIX: questions must be a list of strings."

    supplied_facts: list[dict[str, str]] = []
    missing_fields: list[str] = []
    for raw_key, canonical_slot in ARTIFACT_SLOT_MAP[atype]:
        val = spec[raw_key].strip()
        if val:
            supplied_facts.append({"field": canonical_slot, "quote": val})
        else:
            missing_fields.append(canonical_slot)

    status = "ready" if not missing_fields else "needs_clarification"
    questions = [] if status == "ready" else [q.strip() for q in qs if q.strip()]
    return {
        "status": status,
        "artifact_type": atype,
        "supplied_facts": supplied_facts,
        "missing_fields": missing_fields,
        "questions": questions,
    }, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    try:
        spec = json.loads(Path(args.input).read_text(encoding="utf-8").strip())
    except Exception:
        print("FIX: Input is not valid JSON.")
        return 1
    rendered, err = render_gate(spec)
    if err or rendered is None:
        print(err or "FIX: Invalid clarification spec.")
        return 1
    print(json.dumps(rendered, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
