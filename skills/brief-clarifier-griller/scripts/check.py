"""Verbatim-grounded, zero-oracle P vs NP verifier for brief-clarifier-griller."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"status", "artifact_type", "supplied_facts", "missing_fields", "questions"}
VALID_TYPES = {"poster", "presentation", "letter", "document", "website", "spreadsheet", "cad"}
UNIVERSAL_SLOTS = frozenset({"subject_title", "date_or_spec", "location_or_facts"})

_BANNED_GENERIC_Q = re.compile(r"^\s*(any\s+other\s+details|anything\s+else|tell\s+me\s+more)\??\s*$", re.I)
_BANNED_PLACEHOLDER_OFFER = re.compile(
    r"\b(make\s+up|placeholder|fake\s+(?:numbers?|data)|dummy\s+(?:numbers?|data)|sample\s+data)\b",
    re.I,
)
_MONTH_OR_DIGIT_RE = re.compile(
    r"\d|\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b",
    re.I,
)
_DOMAIN_VAL_RE = re.compile(r"\b[a-z0-9-]+\.(?:com|org|net|edu|io|gov|dev)\b", re.I)
_FILAMENT_VAL_RE = re.compile(r"\b(?:pla|petg|asa|abs|tpu|nylon)\b", re.I)
_DIM_VAL_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:mm|x\d+)", re.I)
_NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_PROPER_WORD_RE = re.compile(r"\b[A-Z][a-zA-Z0-9-]{1,}\b")
_VENUE_HINT_RE = re.compile(
    r"\d+\s+[A-Z]|\b(?:Hall|Chapel|Center|Centre|Theater|Theatre|Park|Plaza|Street|St\.|Ave|Avenue|Road|Rd\.|Way|Blvd|Drive|Dr\.|Auditorium|Library|Church|Museum|Civic|Square|Building|Room|Suite)\b",
    re.I,
)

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


def _norm_ws(s: str) -> str:
    return " ".join(s.lower().split())


def _norm_ws_exact(s: str) -> str:
    return " ".join(s.split())


def _infer_type(text: str) -> str | None:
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

    sf = obj["supplied_facts"]
    mf = obj["missing_fields"]
    qs = obj["questions"]

    if not isinstance(sf, list):
        return ["FIX: supplied_facts must be a list of {field, quote} objects."]
    seen_sf: set[str] = set()
    for item in sf:
        if not isinstance(item, dict) or set(item.keys()) != {"field", "quote"}:
            return ["FIX: Each supplied_facts item must have exact keys field and quote."]
        if not isinstance(item["field"], str) or item["field"] not in UNIVERSAL_SLOTS:
            return [f"FIX: supplied_facts field {item['field']!r} must be one of the 3 universal slots in SKILL.md."]
        if item["field"] in seen_sf:
            return [f"FIX: Duplicate field {item['field']!r} in supplied_facts."]
        seen_sf.add(item["field"])
        if not isinstance(item["quote"], str) or len(item["quote"].strip()) < 2:
            return [f"FIX: supplied_facts quote for {item['field']!r} must be a non-empty verbatim substring from the input."]

    if not isinstance(mf, list) or not all(isinstance(x, str) for x in mf):
        return ["FIX: missing_fields must be a list of canonical slot names."]
    if len(set(mf)) != len(mf):
        return ["FIX: missing_fields must not contain duplicates."]
    bad_mf = [f for f in mf if f not in UNIVERSAL_SLOTS]
    if bad_mf:
        return [f"FIX: Invalid missing_fields {bad_mf}; use only the 3 universal slots in SKILL.md."]

    expected_mf = UNIVERSAL_SLOTS - seen_sf
    if set(mf) != expected_mf:
        return ["FIX: missing_fields must equal the exact complement of supplied_facts across the 3 universal slots."]

    if not isinstance(qs, list) or not all(isinstance(x, str) and len(x.strip()) >= 12 for x in qs):
        return ["FIX: questions must be a list of substantive strings."]

    if len(expected_mf) == 0:
        if obj["status"] != "ready" or qs != []:
            return ["FIX: All 3 universal slots are supplied; set status='ready' and questions=[]."]
        return []

    if obj["status"] != "needs_clarification":
        return ["FIX: Some required slots are missing; set status='needs_clarification' and ask targeted '?' questions."]
    min_q = 1 if len(expected_mf) == 1 else 2
    if not (min_q <= len(qs) <= 4):
        return [f"FIX: Emit between {min_q} and 4 concise direct '?' questions for the missing slots."]
    for q in qs:
        qs_clean = q.strip()
        if not qs_clean.endswith("?"):
            return ["FIX: Every grilling question must be a direct question ending with '?'."]
        if _BANNED_GENERIC_Q.match(qs_clean):
            return ["FIX: Replace generic filler questions with specific questions about the missing slots."]
        if _BANNED_PLACEHOLDER_OFFER.search(qs_clean):
            return ["FIX: Never offer to invent placeholder, fake, or sample data; ask for the user's real facts."]
    return []


def _quote_type_check(artifact_type: str, field: str, quote: str) -> str | None:
    q = quote.strip()
    if artifact_type in {"poster", "presentation", "document", "website", "spreadsheet"} and field == "subject_title":
        if not any(ch.isupper() or ch.isdigit() for ch in q):
            return "FIX: quoted_or_proper_title must be an official capitalized/quoted title, not a lowercase generic topic; set it to \"\" if absent."
    if artifact_type == "letter" and field == "subject_title":
        if len(_PROPER_WORD_RE.findall(q)) < 2:
            return "FIX: sender_and_recipient must include explicit proper names (not generic roles like 'our landlord'); set it to \"\" if absent."
    if artifact_type == "poster" and field == "location_or_facts":
        if not (_VENUE_HINT_RE.search(q) or len(_PROPER_WORD_RE.findall(q)) >= 2):
            return "FIX: venue_or_address must be a concrete venue name or street address (not event activities); set it to \"\" if absent."
    if artifact_type == "website" and field == "date_or_spec" and not _DOMAIN_VAL_RE.search(q):
        return "FIX: domain_name must contain a real domain hostname, or set domain_name to \"\"."
    if artifact_type == "spreadsheet" and field == "date_or_spec" and "," not in q:
        return "FIX: spreadsheet_columns must list explicit comma-separated column headers, or set spreadsheet_columns to \"\"."
    if artifact_type == "cad" and field == "date_or_spec" and not _FILAMENT_VAL_RE.search(q):
        return "FIX: cad_material must name a real 3D printing filament (PLA, PETG, ASA, ABS, TPU, or Nylon), or set cad_material to \"\"."
    if artifact_type == "cad" and field == "subject_title" and not _DIM_VAL_RE.search(q):
        return "FIX: cad_dimensions_mm must include numeric millimeter dimensions, or set cad_dimensions_mm to \"\"."
    if artifact_type == "spreadsheet" and field == "location_or_facts" and len(_NUM_RE.findall(q)) < 2:
        return "FIX: concrete_details_or_metrics for a spreadsheet must contain concrete numeric row values, or set it to \"\"."
    if artifact_type in {"presentation", "letter", "document", "cad"} and field == "location_or_facts":
        if not _NUM_RE.search(q):
            return "FIX: concrete_details_or_metrics must include concrete numeric metrics, dates/times, or specs (not vague complaints); set it to \"\" if absent."
    if artifact_type in {"poster", "presentation", "letter", "document"} and field == "date_or_spec":
        if not _MONTH_OR_DIGIT_RE.search(q):
            return "FIX: date_or_time must contain an explicit calendar date or time, or set date_or_time to \"\"."
    return None


_CANONICAL_TO_RAW: dict[str, dict[str, str]] = {
    "poster": {"subject_title": "quoted_or_proper_title", "date_or_spec": "date_or_time", "location_or_facts": "venue_or_address"},
    "presentation": {"subject_title": "quoted_or_proper_title", "date_or_spec": "date_or_time", "location_or_facts": "concrete_details_or_metrics"},
    "letter": {"subject_title": "sender_and_recipient", "date_or_spec": "date_or_time", "location_or_facts": "concrete_details_or_metrics"},
    "document": {"subject_title": "quoted_or_proper_title", "date_or_spec": "date_or_time", "location_or_facts": "concrete_details_or_metrics"},
    "website": {"subject_title": "quoted_or_proper_title", "date_or_spec": "domain_name", "location_or_facts": "concrete_details_or_metrics"},
    "spreadsheet": {"subject_title": "quoted_or_proper_title", "date_or_spec": "spreadsheet_columns", "location_or_facts": "concrete_details_or_metrics"},
    "cad": {"subject_title": "cad_dimensions_mm", "date_or_spec": "cad_material", "location_or_facts": "concrete_details_or_metrics"},
}


def _tokens_grounded(quote: str, text: str) -> bool:
    """For multi-clause concrete_details_or_metrics, verify every alphanumeric/numeric token appears in the prompt."""
    q_toks = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", quote.lower())
    if not q_toks:
        return False
    t_toks = set(re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower()))
    return all(tok in t_toks for tok in q_toks)


def _tokens_grounded_case(quote: str, text: str) -> bool:
    """Case-sensitive token grounding for sender_and_recipient so middle titles/orgs can be elided without fabricating names."""
    q_toks = re.findall(r"[A-Za-z0-9]+", quote)
    if not q_toks:
        return False
    t_toks = set(re.findall(r"[A-Za-z0-9]+", text))
    return all(tok in t_toks for tok in q_toks)


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    """Pure P vs NP runtime verification: verbatim quote grounding and deliverable classification only."""
    text = str(case.get("input") or "")
    norm_text = _norm_ws(text)
    exact_text = _norm_ws_exact(text)
    atype = obj["artifact_type"]
    inferred = _infer_type(text)
    if inferred and atype != inferred:
        return ["FIX: artifact_type does not match the primary deliverable requested in the brief."]

    raw_map = _CANONICAL_TO_RAW[atype]
    for item in obj["supplied_facts"]:
        field = item["field"]
        raw_key = raw_map[field]
        q_exact = _norm_ws_exact(item["quote"])
        q_norm = _norm_ws(item["quote"])
        if atype == "letter" and field == "subject_title":
            if not _tokens_grounded_case(item["quote"], text):
                return [
                    f"FIX: Set '{raw_key}' to \"\" (empty string) unless real proper names from the prompt appear verbatim with matching capitalization."
                ]
        elif field == "subject_title" or (atype == "poster" and field == "location_or_facts"):
            if q_exact not in exact_text:
                return [
                    f"FIX: Set '{raw_key}' to \"\" (empty string) because no exact matching capitalized title/name/venue appears verbatim in the prompt; never capitalize generic words."
                ]
        elif field == "location_or_facts":
            if not _tokens_grounded(item["quote"], text):
                return [
                    f"FIX: Set '{raw_key}' to \"\" (empty string) because it contains words or numbers not present in the prompt."
                ]
        elif q_norm not in norm_text:
            return [
                f"FIX: Set '{raw_key}' to \"\" (empty string) because that value does not appear verbatim in the prompt."
            ]
        t_err = _quote_type_check(atype, field, item["quote"])
        if t_err:
            return [t_err]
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
    exp_mf = set(exp.get("missing_fields") or [])
    got_mf = set(obj["missing_fields"])
    if got_mf != exp_mf:
        return [f"FIX: missing_fields {sorted(got_mf)} does not match expected {sorted(exp_mf)}."]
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

    # Always validate schema BEFORE inspecting nested lists/dicts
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
