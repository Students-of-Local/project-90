"""Input-grounded verifier for brief-clarifier-griller (grilling vs ready gate with zero filler)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"status", "artifact_type", "missing_fields", "questions"}
VALID_TYPES = {"poster", "presentation", "letter", "document", "website", "spreadsheet", "cad"}
_BANNED_GENERIC_Q = re.compile(r"^\s*(any\s+other\s+details|anything\s+else|tell\s+me\s+more)\??\s*$", re.I)

_TYPE_PATTERNS = [
    ("cad", re.compile(r"\b(3d[\s-]?print\w*|stl|smoothstone|cad|openscad|enclosure|bracket|gridfinity|fan\s+guard|cable\s+comb|wall\s+hook|filament)\b", re.I)),
    ("spreadsheet", re.compile(r"\b(spreadsheet|excel|xlsx|workbook|budget\s+sheet|gradebook|commission\s+sheet|ledger\s+table)\b", re.I)),
    ("presentation", re.compile(r"\b(presentation|slide\s+deck|pitch\s+deck|pptx|powerpoint|keynote\s+deck|slides?)\b", re.I)),
    ("poster", re.compile(r"\b(poster|flyer|print\s+plate|billboard)\b", re.I)),
    ("letter", re.compile(r"\b(letter|cover\s+letter|notice\s+letter|correspondence)\b", re.I)),
    ("website", re.compile(r"\b(website|landing\s+page|web\s+portal|web\s+page|site\s+at)\b", re.I)),
    ("document", re.compile(r"\b(document|report|grant\s+proposal|whitepaper|study\s+notes|runbook|api\s+reference|documentation)\b", re.I)),
]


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


def _validate_schema(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - REQUIRED_KEYS)
        return [f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."]
    if obj["status"] not in ("ready", "needs_clarification"):
        return ["FIX: status must be ready or needs_clarification."]
    if obj["artifact_type"] not in VALID_TYPES:
        return ["FIX: artifact_type must be poster, presentation, letter, document, website, spreadsheet, or cad."]
    mf = obj["missing_fields"]
    qs = obj["questions"]
    if not isinstance(mf, list) or not all(isinstance(x, str) and len(x.strip()) >= 2 for x in mf):
        return ["FIX: missing_fields must be a list of short non-empty field names."]
    if not isinstance(qs, list) or not all(isinstance(x, str) and len(x.strip()) >= 10 for x in qs):
        return ["FIX: questions must be a list of substantive questions."]
    if obj["status"] == "ready":
        if mf != [] or qs != []:
            return ["FIX: A complete brief must set missing_fields to [] and questions to []."]
        return []
    if not (1 <= len(mf) <= 10):
        return ["FIX: Clarification output must list at least 1 missing_field (up to 10)."]
    if not (2 <= len(qs) <= 6):
        return ["FIX: Clarification output must ask 2 to 6 concrete grilling questions."]
    for q in qs:
        if len(q.strip()) < 12:
            return ["FIX: Each grilling question must be a substantive sentence asking for missing facts."]
        if _BANNED_GENERIC_Q.match(q):
            return ["FIX: Replace generic filler questions with specific questions about the missing facts."]
    return []


def _infer_type(text: str) -> str | None:
    for kind, rx in _TYPE_PATTERNS:
        if rx.search(text):
            return kind
    return None


def _is_sparse_brief(text: str, facts: dict[str, Any]) -> bool:
    """General heuristic: detect vague under-specified briefs lacking earned details (no task-specific memorization)."""
    words = text.split()
    te = facts.get("text_extract") if isinstance(facts.get("text_extract"), dict) else {}
    has_numbers = bool(re.search(r"\b\d+", text))
    has_quotes_or_colon = (":" in text) or ("'" in text) or ('"' in text)
    has_domain = bool(re.search(r"\b[a-z0-9-]+\.(?:com|org|net|edu|io|gov|dev)\b", text, re.I))
    has_dates = bool(te.get("dates"))
    has_amounts = bool(te.get("amounts"))
    explicit_vague = bool(re.search(r"\b(make\s+something\s+cool|not\s+sure\s+yet|fill\s+in\s+the\s+rest|make\s+up\s+some|haven't\s+decided|whatever\s+looks\s+good|just\s+a\s+quick)\b", text, re.I))
    if explicit_vague:
        return True
    if len(words) < 16 and not (has_quotes_or_colon and (has_numbers or has_domain or has_dates or has_amounts)):
        return True
    return False


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    facts = case.get("facts")
    if not isinstance(facts, dict):
        return []
    text = str(case.get("input") or "")
    inferred = _infer_type(text)
    if inferred and obj["artifact_type"] != inferred:
        return ["FIX: artifact_type does not match the deliverable type named in the user request."]
    sparse = _is_sparse_brief(text, facts)
    if sparse and obj["status"] != "needs_clarification":
        return ["FIX: Brief is under-specified and lacks required earned details; ask 2 to 4 concrete grilling questions instead of guessing."]
    if not sparse and len(text.split()) >= 28 and obj["status"] != "ready":
        return ["FIX: Brief already supplies complete earned details; emit the build-ready status with empty lists."]
    return []


def _check_grade(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return ["FIX: Missing expected grade."]
    if obj["status"] != exp["status"]:
        return ["FIX: Ready vs clarification status does not match expected."]
    if obj["artifact_type"] != exp["artifact_type"]:
        return ["FIX: artifact_type does not match expected."]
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
    if args.phase == "runtime":
        if isinstance(obj, dict) and set(obj.keys()) == REQUIRED_KEYS:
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
