"""Artifact-aware, zero-filler verifier for brief-clarifier-griller."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"status", "artifact_type", "missing_fields", "questions"}
VALID_TYPES = {"poster", "presentation", "letter", "document", "website", "spreadsheet", "cad"}

ALLOWED_FIELDS: dict[str, frozenset[str]] = {
    "poster": frozenset({"cta", "subject", "lineup", "venue", "date_time", "event_title"}),
    "presentation": frozenset({"goal", "presenter", "metrics", "topics", "audience", "deck_title"}),
    "letter": frozenset({"facts", "address", "purpose", "date", "sender", "recipient"}),
    "document": frozenset({"budget", "sections", "facts", "author_date", "doc_title"}),
    "website": frozenset({"hours", "sections", "tagline_cta", "domain", "site_title"}),
    "spreadsheet": frozenset({"rates", "period", "rows", "columns", "sheet_title"}),
    "cad": frozenset({"nozzle", "material", "wall_load", "mount_mm", "dims_mm"}),
}

_SNAKE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_BANNED_GENERIC_Q = re.compile(r"^\s*(any\s+other\s+details|anything\s+else|tell\s+me\s+more)\??\s*$", re.I)
_BANNED_PLACEHOLDER_OFFER = re.compile(
    r"\b(make\s+up|placeholder|fake\s+(?:numbers?|data)|dummy\s+(?:numbers?|data)|sample\s+data)\b",
    re.I,
)
_USER_ASKS_PLACEHOLDER = re.compile(
    r"\b(make\s+up\s+(?:some\s+)?(?:numbers?|data|details|facts)|fill\s+in\s+the\s+rest|invent\s+placeholder|placeholder\s+numbers?)\b",
    re.I,
)

# Deliverable noun patterns matched against the requested deliverable clause first
_DELIVERABLE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("letter", re.compile(r"\b(?:cover\s+letter|notice\s+letter|formal\s+letter|executive\s+letter|letter)\b", re.I)),
    ("presentation", re.compile(r"\b(?:pitch\s+deck|slide\s+deck|keynote\s+deck|presentation|powerpoint|pptx)\b", re.I)),
    ("spreadsheet", re.compile(r"\b(?:excel\s+workbook|excel\s+spreadsheet|spreadsheet|workbook|budget\s+sheet|inventory\s+ledger)\b", re.I)),
    ("website", re.compile(r"\b(?:landing\s+page|web\s+portal|web\s+page|website)\b", re.I)),
    ("document", re.compile(r"\b(?:grant\s+proposal|technical\s+report|executive\s+report|whitepaper|study\s+notes|runbook|document)\b", re.I)),
    ("poster", re.compile(r"\b(?:event\s+poster|print\s+poster|promotional\s+poster|poster|flyer|billboard)\b", re.I)),
    ("cad", re.compile(r"\b(?:3d[\s-]?printable|smoothstone\s+cad|openscad|stl\s+model|cad\s+(?:model|part|fan\s+guard|box|bracket))\b", re.I)),
]
_CREATION_CLAUSE_RE = re.compile(
    r"\b(?:make|create|design|build|draft|write|put\s+together|prepare|produce|need)\b[^.!?\n]{0,90}",
    re.I,
)

_TITLE_RE = re.compile(r"(?:titled|called)\s+['\"][^'\"]{3,}['\"]|['\"][A-Z][^'\"]{4,}['\"]")
_DATE_RE = re.compile(
    r"\b20\d{2}-\d{2}-\d{2}\b|\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}\b|\b\d{1,2}:\d{2}\s*(?:AM|PM)\b",
    re.I,
)
_VENUE_RE = re.compile(
    r"\b\d{1,5}\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}\s+(?:St(?:reet)?|Ave(?:nue)?|Way|Rd|Road|Blvd|Ln|Lane|Dr|Drive|Hall|Center|Centre|Plaza)\b|\b(?:Hall|Auditorium|Theater|Theatre|Suite\s+\d+)\b",
)
_DOMAIN_RE = re.compile(r"\b[a-z0-9-]+\.(?:com|org|net|edu|io|gov|dev)\b", re.I)
_MM_RE = re.compile(r"\b\d+(?:\.\d+)?\s*mm\b", re.I)
_FILAMENT_RE = re.compile(r"\b(?:PLA|PETG|ASA|ABS|TPU|Nylon)\b")
_NUM_RE = re.compile(r"\b\d+(?:,\d{3})*(?:\.\d+)?%?")
_FROM_TO_RE = re.compile(r"\bfrom\s+[A-Z][^\n]{2,120}?\bto\s+[A-Z]", re.S)
_BY_AUTHOR_RE = re.compile(r"\b(?:by|authored\s+by)\s+[A-Z][a-z]+\s+[A-Z][a-z]+")


def _strip_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _infer_type(text: str) -> str | None:
    # Check earliest deliverable noun inside the creation request clause first
    best: tuple[int, str] | None = None
    clause_m = _CREATION_CLAUSE_RE.search(text)
    scope = clause_m.group(0) if clause_m else text[:120]
    for kind, rx in _DELIVERABLE_PATTERNS:
        m = rx.search(scope)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), kind)
    if best is not None:
        return best[1]
    for kind, rx in _DELIVERABLE_PATTERNS:
        m = rx.search(text)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), kind)
    return best[1] if best is not None else None


def _is_brief_complete(text: str, artifact_type: str) -> bool:
    """Artifact-aware earned-fact completeness check (independent of word count)."""
    if _USER_ASKS_PLACEHOLDER.search(text):
        return False
    has_title = bool(_TITLE_RE.search(text))
    has_date = bool(_DATE_RE.search(text))
    nums = _NUM_RE.findall(text)

    if artifact_type == "poster":
        return has_title and has_date and bool(_VENUE_RE.search(text))
    if artifact_type == "presentation":
        has_slides = bool(re.search(r"\bSlide\s+1\b", text, re.I)) or len(nums) >= 4
        return has_title and has_date and bool(_BY_AUTHOR_RE.search(text)) and has_slides
    if artifact_type == "letter":
        return has_date and bool(_FROM_TO_RE.search(text))
    if artifact_type == "website":
        has_sections = bool(re.search(r"\bsections?\b", text, re.I)) and len(nums) >= 1
        return has_title and bool(_DOMAIN_RE.search(text)) and has_sections
    if artifact_type == "spreadsheet":
        has_cols = bool(re.search(r"\bcolumns?\b", text, re.I))
        return has_title and has_cols and len(nums) >= 4
    if artifact_type == "document":
        return has_title and has_date and bool(_BY_AUTHOR_RE.search(text)) and len(nums) >= 2
    if artifact_type == "cad":
        return len(_MM_RE.findall(text)) >= 2 and bool(_FILAMENT_RE.search(text))
    return False


def _validate_schema(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - REQUIRED_KEYS)
        return [f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."]
    if obj["status"] not in ("ready", "needs_clarification"):
        return ["FIX: status must be ready or needs_clarification."]
    atype = obj["artifact_type"]
    if atype not in VALID_TYPES:
        return ["FIX: artifact_type must be poster, presentation, letter, document, website, spreadsheet, or cad."]
    mf = obj["missing_fields"]
    qs = obj["questions"]
    if not isinstance(mf, list) or not all(isinstance(x, str) and _SNAKE_RE.fullmatch(x.strip()) for x in mf):
        return ["FIX: missing_fields must be a list of snake_case field names."]
    if not isinstance(qs, list) or not all(isinstance(x, str) and len(x.strip()) >= 12 for x in qs):
        return ["FIX: questions must be a list of substantive questions."]
    if obj["status"] == "ready":
        if mf != [] or qs != []:
            return ["FIX: A complete brief must set missing_fields to [] and questions to []."]
        return []
    if not (1 <= len(mf) <= 5):
        return [
            f"FIX: You emitted {len(mf)} missing_fields; emit between 1 and 5 canonical snake_case fields for this artifact type."
        ]
    allowed = ALLOWED_FIELDS[atype]
    bad_fields = [f for f in mf if f not in allowed]
    if bad_fields:
        return [
            f"FIX: Invalid missing_fields {bad_fields} for artifact_type='{atype}'; choose 1 to 5 canonical fields listed in SKILL.md for this artifact."
        ]
    if len(set(mf)) != len(mf):
        return ["FIX: missing_fields must not contain duplicates."]
    if not (2 <= len(qs) <= 4):
        return [
            f"FIX: You emitted {len(qs)} questions; emit between 2 and 4 concise direct questions, each ending with '?'."
        ]
    for q in qs:
        qs_clean = q.strip()
        if not qs_clean.endswith("?"):
            return [
                f"FIX: Question {qs_clean!r} does not end with '?'; rewrite every item in questions as a direct question ending with '?'."
            ]
        if _BANNED_GENERIC_Q.match(qs_clean):
            return ["FIX: Replace generic filler questions with specific questions about the missing facts."]
        if _BANNED_PLACEHOLDER_OFFER.search(qs_clean):
            return ["FIX: Never offer to invent placeholder, fake, or sample data; ask for the user's real facts."]
    return []


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    text = str(case.get("input") or "")
    inferred = _infer_type(text)
    if inferred and obj["artifact_type"] != inferred:
        return ["FIX: artifact_type does not match the primary deliverable requested in the brief."]
    effective_type = inferred or obj["artifact_type"]
    complete = _is_brief_complete(text, effective_type)
    if not complete and obj["status"] != "needs_clarification":
        return [
            "FIX: Brief is missing required earned details (or requests placeholder data); ask 2 to 4 '?' grilling questions with 1 to 5 canonical missing_fields."
        ]
    if complete and obj["status"] != "ready":
        return ["FIX: Brief already supplies all required earned details; pass it through with empty missing_fields and questions."]
    if obj["status"] == "needs_clarification":
        mf = set(obj["missing_fields"])
        if effective_type == "poster":
            if _TITLE_RE.search(text) and "event_title" in mf:
                return ["FIX: The brief already specifies an explicit title; remove already-supplied fields from missing_fields."]
            if _DATE_RE.search(text) and "date_time" in mf:
                return ["FIX: The brief already specifies a date and time; remove already-supplied fields from missing_fields."]
    return []


def _check_grade(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    rt_errs = _ground_runtime(obj, case)
    if rt_errs:
        return rt_errs
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return ["FIX: Missing expected grade."]
    if obj["status"] != exp["status"]:
        return ["FIX: Ready vs clarification status does not match expected."]
    if obj["artifact_type"] != exp["artifact_type"]:
        return ["FIX: artifact_type does not match expected."]
    if exp["status"] == "needs_clarification":
        exp_fields = set(exp.get("missing_fields") or [])
        got_fields = set(obj["missing_fields"])
        if exp_fields and not (got_fields & exp_fields):
            return [f"FIX: missing_fields {sorted(got_fields)} missed all expected missing slots {sorted(exp_fields)}."]
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    raw = _strip_fences(Path(args.output).read_text(encoding="utf-8"))
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: Output must be valid JSON.")
        return 1
    if args.phase == "runtime" and isinstance(obj, dict) and set(obj.keys()) == REQUIRED_KEYS:
        if obj.get("status") in ("ready", "needs_clarification") and obj.get("artifact_type") in VALID_TYPES:
            pre_errs = _ground_runtime(obj, case)
            if pre_errs:
                print("\n".join(pre_errs))
                return 1
    errs = _validate_schema(obj)
    if errs:
        print("\n".join(errs))
        return 1
    if args.phase == "runtime":
        errs = _ground_runtime(obj, case)
        if errs:
            print("\n".join(errs))
            return 1
        print("PASS")
        return 0
    errs = _check_grade(obj, case)
    if errs:
        print("\n".join(errs))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
