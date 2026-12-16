#!/usr/bin/env python3
"""Deterministic renderer for gov-edu-waitlist-priority-order (4 education-study standards)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "gov-edu-waitlist-priority-order": "waitlist_order",
    "gov-edu-ap-ib-clep-credit-map": "exam_credits",
    "rubric-score-tally": "rubric_tally",
    "gov-edu-anki-tag-leech-triage": "anki_leech",
}


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


# --- Strict RFC-4180 single-line-per-row CSV parser (independent of csv module) ---
def _parse_csv_line(line: str) -> list[str] | None:
    fields: list[str] = []
    i = 0
    n = len(line)
    while True:
        if i < n and line[i] == '"':
            i += 1
            buf: list[str] = []
            closed = False
            while i < n:
                ch = line[i]
                if ch == '"':
                    if i + 1 < n and line[i + 1] == '"':
                        buf.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    buf.append(ch)
                    i += 1
            if not closed:
                return None
            fields.append("".join(buf))
            if i == n:
                break
            if line[i] != ",":
                return None
            i += 1
        else:
            start = i
            while i < n and line[i] != ",":
                if line[i] == '"':
                    return None
                i += 1
            fields.append(line[start:i])
            if i == n:
                break
            i += 1
    return fields


def _parse_csv_table(text: Any) -> tuple[list[str], list[list[str]]] | None:
    if type(text) is not str or not text or len(text) > 65536 or "\x00" in text:
        return None
    if "\r" in text and "\r\n" not in text:
        return None
    norm = text.replace("\r\n", "\n")
    if "\r" in norm:
        return None
    lines = norm.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not (2 <= len(lines) <= 201):
        return None
    hdr = _parse_csv_line(lines[0])
    if not hdr:
        return None
    rows: list[list[str]] = []
    for ln in lines[1:]:
        row = _parse_csv_line(ln)
        if row is None or len(row) != len(hdr):
            return None
        rows.append(row)
    return hdr, rows


def _p_bool(s: str) -> bool:
    if s == "true":
        return True
    if s == "false":
        return False
    raise ValueError("bad csv bool")


def _p_int(s: str) -> int:
    if not s or len(s) > 12 or not s.isascii():
        raise ValueError("bad csv int")
    if s[0] == "-":
        if len(s) == 1 or not s[1:].isdigit() or (len(s) > 2 and s[1] == "0"):
            raise ValueError("bad csv int")
    elif not s.isdigit() or (len(s) > 1 and s[0] == "0"):
        raise ValueError("bad csv int")
    return int(s)


# =====================================================================
# Solver 1: gov-edu-waitlist-priority-order (from verified edu-wait.artifact)
# =====================================================================
def wait_is_int(value: Any) -> bool:
    return type(value) is int


def wait_is_bool(value: Any) -> bool:
    return type(value) is bool


def wait_is_id(value: Any) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 64 and value == value.strip()


def wait_check_keys(obj: Any, expected: set[str]) -> None:
    if type(obj) is not dict or set(obj.keys()) != expected:
        raise ValueError("wrong keys")


def wait_solve(p: dict[str, Any]) -> dict[str, Any]:
    wait_check_keys(p, {"seats", "applicants"})
    seats = p["seats"]
    if not wait_is_int(seats) or not (0 <= seats <= 200):
        raise ValueError("bad seats")
    applicants = p["applicants"]
    if type(applicants) is not list or not (1 <= len(applicants) <= 200):
        raise ValueError("bad applicants")
    expected = {"id", "senior", "major", "applied", "conflict", "eligible"}
    seen: set[str] = set()
    ranked: list[tuple[bool, bool, int, str]] = []
    skipped: list[str] = []
    for row in applicants:
        wait_check_keys(row, expected)
        ident = row["id"]
        if not wait_is_id(ident) or ident in seen:
            raise ValueError("bad id")
        seen.add(ident)
        for key in ("senior", "major", "conflict", "eligible"):
            if not wait_is_bool(row[key]):
                raise ValueError("bad bool")
        applied = row["applied"]
        if not wait_is_int(applied) or not (0 <= applied <= 1000000):
            raise ValueError("bad applied")
        if row["conflict"] or not row["eligible"]:
            skipped.append(ident)
        else:
            ranked.append((not row["senior"], not row["major"], applied, ident))
    ranked.sort()
    ordered = [item[3] for item in ranked]
    skipped.sort()
    return {
        "offers": ordered[:seats],
        "waiting": ordered[seats:],
        "skipped": skipped,
        "unfilled": max(0, seats - len(ordered)),
    }


# =====================================================================
# Solver 2: gov-edu-ap-ib-clep-credit-map (from verified edu-exam.artifact)
# =====================================================================
_EXAM_KINDS = ("AP", "IB_HL", "CLEP")


def exam_is_int(value: Any) -> bool:
    return type(value) is int


def exam_is_text(value: Any) -> bool:
    return type(value) is str and 0 < len(value) <= 64 and value == value.strip()


def exam_check_kind(value: Any) -> str:
    if type(value) is not str or value not in _EXAM_KINDS:
        raise ValueError("invalid kind")
    return value


def exam_check_score(kind: str, value: Any) -> int:
    if not exam_is_int(value):
        raise ValueError("invalid score")
    if kind == "AP" and not (1 <= value <= 5):
        raise ValueError("invalid AP score")
    if kind == "IB_HL" and not (1 <= value <= 7):
        raise ValueError("invalid IB_HL score")
    if kind == "CLEP" and not (20 <= value <= 80):
        raise ValueError("invalid CLEP score")
    return value


def exam_check_minimum(kind: str, value: Any) -> int:
    if not exam_is_int(value):
        raise ValueError("invalid minimum")
    if kind == "AP" and not (3 <= value <= 5):
        raise ValueError("invalid AP minimum")
    if kind == "IB_HL" and not (5 <= value <= 7):
        raise ValueError("invalid IB_HL minimum")
    if kind == "CLEP" and not (20 <= value <= 80):
        raise ValueError("invalid CLEP minimum")
    return value


def exam_check_credits(value: Any) -> int:
    if not exam_is_int(value) or not (1 <= value <= 30):
        raise ValueError("invalid credits")
    return value


def exam_check_rows(container: Any, required_keys: set[str]) -> None:
    if type(container) is not dict or set(container.keys()) != required_keys:
        raise ValueError("invalid keys")


def exam_solve(p: dict[str, Any]) -> dict[str, Any]:
    if type(p) is not dict or set(p.keys()) != {"results", "rules"}:
        raise ValueError("invalid payload keys")
    results, rules = p["results"], p["rules"]
    if type(results) is not list or not (1 <= len(results) <= 200):
        raise ValueError("invalid results")
    if type(rules) is not list or not (1 <= len(rules) <= 200):
        raise ValueError("invalid rules")
    parsed_results: list[tuple[str, str, int]] = []
    for row in results:
        exam_check_rows(row, {"kind", "exam", "score"})
        kind = exam_check_kind(row["kind"])
        exam = row["exam"]
        if not exam_is_text(exam):
            raise ValueError("invalid exam id")
        parsed_results.append((kind, exam, exam_check_score(kind, row["score"])))
    parsed_rules: list[tuple[str, str, int, str, int]] = []
    seen_rules: set[tuple[str, str, int, str]] = set()
    course_credits: dict[str, int] = {}
    for row in rules:
        exam_check_rows(row, {"kind", "exam", "minimum", "course", "credits"})
        kind = exam_check_kind(row["kind"])
        exam = row["exam"]
        if not exam_is_text(exam):
            raise ValueError("invalid exam id")
        minimum = exam_check_minimum(kind, row["minimum"])
        course = row["course"]
        if not exam_is_text(course):
            raise ValueError("invalid course id")
        credits = exam_check_credits(row["credits"])
        rule_key = (kind, exam, minimum, course)
        if rule_key in seen_rules:
            raise ValueError("duplicate rule")
        seen_rules.add(rule_key)
        if course in course_credits and course_credits[course] != credits:
            raise ValueError("credits disagree for course")
        course_credits[course] = credits
        parsed_rules.append((kind, exam, minimum, course, credits))
    awarded: dict[str, int] = {}
    for kind, exam, score in parsed_results:
        for rk, rex, rmn, course, credits in parsed_rules:
            if rk == kind and rex == exam and score >= rmn:
                awarded[course] = credits
    awards = [{"course": c, "credits": awarded[c]} for c in sorted(awarded)]
    return {"awards": awards, "total_credits": sum(awarded.values())}


# =====================================================================
# Solver 3: rubric-score-tally (from verified edu-rubric.artifact)
# =====================================================================
def rubric_number(value: Any) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("expected number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("number must be finite")
    if abs(value) > 1000000:
        raise ValueError("number out of range")
    return Fraction(str(value))


def rubric_name(value: Any) -> str:
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 64:
        raise ValueError("invalid name")
    return value


def rubric_round6(value: Fraction) -> float:
    numerator = value.numerator * 1000000
    denominator = value.denominator
    sign = -1 if numerator < 0 else 1
    numerator = abs(numerator)
    quotient, remainder = divmod(numerator, denominator)
    twice = remainder * 2
    if twice > denominator or (twice == denominator and quotient % 2 == 1):
        quotient += 1
    return 0.0 if quotient == 0 else float(Fraction(sign * quotient, 1000000))


def rubric_solve(p: dict[str, Any]) -> dict[str, Any]:
    if type(p) is not dict or set(p.keys()) != {"criteria", "penalty", "bands"}:
        raise ValueError("invalid payload keys")
    criteria = p["criteria"]
    if type(criteria) is not list or not (1 <= len(criteria) <= 200):
        raise ValueError("invalid criteria list")
    earned = Fraction(0)
    possible = Fraction(0)
    seen_ids: set[str] = set()
    for row in criteria:
        if type(row) is not dict or set(row.keys()) != {"id", "score", "maximum"}:
            raise ValueError("invalid criterion")
        ident = rubric_name(row["id"])
        if ident in seen_ids:
            raise ValueError("duplicate criterion id")
        seen_ids.add(ident)
        maximum = rubric_number(row["maximum"])
        if maximum <= 0:
            raise ValueError("maximum must be positive")
        score = rubric_number(row["score"])
        if score < 0 or score > maximum:
            raise ValueError("score out of range")
        earned += score
        possible += maximum
    penalty = rubric_number(p["penalty"])
    if penalty < 0 or penalty > 100:
        raise ValueError("penalty out of range")
    bands = p["bands"]
    if type(bands) is not list or not (1 <= len(bands) <= 200):
        raise ValueError("invalid bands list")
    parsed_bands: list[tuple[str, Fraction]] = []
    seen_grades: set[str] = set()
    seen_floors: set[Fraction] = set()
    has_zero_floor = False
    for band in bands:
        if type(band) is not dict or set(band.keys()) != {"grade", "floor"}:
            raise ValueError("invalid band")
        grade = rubric_name(band["grade"])
        if grade in seen_grades:
            raise ValueError("duplicate grade")
        seen_grades.add(grade)
        floor = rubric_number(band["floor"])
        if floor < 0 or floor > 100 or floor in seen_floors:
            raise ValueError("invalid floor")
        seen_floors.add(floor)
        if floor == 0:
            has_zero_floor = True
        parsed_bands.append((grade, floor))
    if not has_zero_floor:
        raise ValueError("missing zero floor")
    adjusted = earned * (100 - penalty) / 100
    percent = 100 * adjusted / possible
    grade = None
    best_floor = None
    for band_grade, floor in parsed_bands:
        if floor <= percent and (best_floor is None or floor > best_floor):
            best_floor = floor
            grade = band_grade
    return {
        "earned": rubric_round6(earned),
        "possible": rubric_round6(possible),
        "adjusted": rubric_round6(adjusted),
        "percent": rubric_round6(percent),
        "grade": grade,
    }


# =====================================================================
# Solver 4: gov-edu-anki-tag-leech-triage (from verified edu-tags.artifact)
# =====================================================================
def tags_is_ascii_alnum(ch: str) -> bool:
    code = ord(ch)
    return 48 <= code <= 57 or 65 <= code <= 90 or 97 <= code <= 122


def tags_canonicalize_tag(raw: Any) -> str:
    if type(raw) is not str or not (1 <= len(raw) <= 128):
        raise ValueError("invalid tag")
    parts = raw.split("::")
    canonical_parts: list[str] = []
    for part in parts:
        has_alnum = False
        for ch in part:
            if tags_is_ascii_alnum(ch):
                has_alnum = True
            elif ch not in (" ", "-", "_"):
                raise ValueError("invalid tag character")
        if not has_alnum:
            raise ValueError("tag component needs alnum")
        out: list[str] = []
        in_sep = False
        for ch in part.lower():
            if tags_is_ascii_alnum(ch):
                out.append(ch)
                in_sep = False
            elif not in_sep:
                out.append("-")
                in_sep = True
        slug = "".join(out).strip("-")
        if not slug:
            raise ValueError("empty slug")
        canonical_parts.append(slug)
    return "::".join(canonical_parts)


def tags_solve(p: dict[str, Any]) -> dict[str, Any]:
    if type(p) is not dict or set(p.keys()) != {"threshold", "cards"}:
        raise ValueError("invalid keys")
    threshold = p["threshold"]
    if type(threshold) is not int or not (0 <= threshold <= 1000000):
        raise ValueError("invalid threshold")
    cards = p["cards"]
    if type(cards) is not list or not (1 <= len(cards) <= 200):
        raise ValueError("invalid cards")
    tags_by_id: dict[str, list[str]] = {}
    mastered_count = 0
    suspended_count = 0
    leeches: list[str] = []
    for card in cards:
        if type(card) is not dict or set(card.keys()) != {"id", "tags", "lapses", "mastered", "suspended"}:
            raise ValueError("invalid card")
        card_id = card["id"]
        if type(card_id) is not str or not (1 <= len(card_id) <= 64) or card_id.strip() != card_id or card_id in tags_by_id:
            raise ValueError("invalid card id")
        raw_tags = card["tags"]
        if type(raw_tags) is not list or len(raw_tags) > 200:
            raise ValueError("invalid tags list")
        tags_by_id[card_id] = sorted({tags_canonicalize_tag(t) for t in raw_tags})
        lapses = card["lapses"]
        if type(lapses) is not int or not (0 <= lapses <= 1000000):
            raise ValueError("invalid lapses")
        mastered, suspended = card["mastered"], card["suspended"]
        if type(mastered) is not bool or type(suspended) is not bool:
            raise ValueError("invalid bool")
        if mastered:
            mastered_count += 1
        if suspended:
            suspended_count += 1
        if lapses > threshold:
            leeches.append(card_id)
    return {
        "tags_by_id": dict(sorted(tags_by_id.items())),
        "leeches": sorted(leeches),
        "mastered_count": mastered_count,
        "suspended_count": suspended_count,
        "total": len(cards),
    }


# =====================================================================
# Explicit CSV & option adapters calling the verified solvers
# =====================================================================
def _adapt_waitlist(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"seats", "applicants", "applicants_csv"}):
        return _inv(tid, "bad_shape")
    has_a = "applicants" in d and d["applicants"] is not None
    has_c = "applicants_csv" in d and d["applicants_csv"] is not None
    if "seats" not in d or d["seats"] is None:
        miss = ["seats"] + ([] if (has_a or has_c) else ["applicants"])
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if not has_a and not has_c:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["applicants"]}
    if "applicants" in d and "applicants_csv" in d:
        return _inv(tid, "bad_shape")
    if has_a and type(d["applicants"]) is list:
        for a in d["applicants"]:
            if type(a) is not dict or not {"id", "senior", "major", "applied", "conflict", "eligible"}.issubset(a) or not set(a).issubset({"id", "senior", "major", "applied", "conflict", "eligible", "credit_hold"}):
                return _inv(tid, "bad_shape")
    seats = d["seats"]
    if type(seats) is not int or not (0 <= seats <= 200):
        return _inv(tid, "bad_value")
    apps: list[dict[str, Any]] = []
    if has_a:
        raw_apps = d["applicants"]
        if type(raw_apps) is not list or not (1 <= len(raw_apps) <= 200):
            return _inv(tid, "bad_value")
        for a in raw_apps:
            ch = a.get("credit_hold", False)
            if type(ch) is not bool or type(a["eligible"]) is not bool:
                return _inv(tid, "bad_value")
            apps.append({
                "id": a["id"], "senior": a["senior"], "major": a["major"],
                "applied": a["applied"], "conflict": a["conflict"],
                "eligible": a["eligible"] and (not ch),
            })
    else:
        parsed = _parse_csv_table(d["applicants_csv"])
        if parsed is None:
            return _inv(tid, "bad_value")
        hdr, body = parsed
        if hdr not in (["id", "senior", "major", "applied", "conflict", "eligible"], ["id", "senior", "major", "applied", "conflict", "eligible", "credit_hold"]):
            return _inv(tid, "bad_shape")
        try:
            for r in body:
                ch = _p_bool(r[6]) if len(r) == 7 else False
                apps.append({
                    "id": r[0], "senior": _p_bool(r[1]), "major": _p_bool(r[2]),
                    "applied": _p_int(r[3]), "conflict": _p_bool(r[4]),
                    "eligible": _p_bool(r[5]) and (not ch),
                })
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = wait_solve({"seats": d["seats"], "applicants": apps})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _adapt_exam(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"results", "results_csv", "rules", "rules_csv"}):
        return _inv(tid, "bad_shape")
    has_res = "results" in d and d["results"] is not None
    has_resc = "results_csv" in d and d["results_csv"] is not None
    has_rul = "rules" in d and d["rules"] is not None
    has_rulc = "rules_csv" in d and d["rules_csv"] is not None
    miss = []
    if not has_res and not has_resc:
        miss.append("results")
    if not has_rul and not has_rulc:
        miss.append("rules")
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}
    if ("results" in d and "results_csv" in d) or ("rules" in d and "rules_csv" in d):
        return _inv(tid, "bad_shape")
    if has_res and type(d["results"]) is list:
        for row in d["results"]:
            if type(row) is not dict or set(row.keys()) != {"kind", "exam", "score"}:
                return _inv(tid, "bad_shape")
    if has_rul and type(d["rules"]) is list:
        for row in d["rules"]:
            if type(row) is not dict or set(row.keys()) != {"kind", "exam", "minimum", "course", "credits"}:
                return _inv(tid, "bad_shape")
    if has_res:
        results = d["results"]
        if type(results) is not list or not (1 <= len(results) <= 200):
            return _inv(tid, "bad_value")
    else:
        parsed = _parse_csv_table(d["results_csv"])
        if parsed is None or parsed[0] != ["kind", "exam", "score"]:
            return _inv(tid, "bad_value")
        try:
            results = [{"kind": r[0], "exam": r[1], "score": _p_int(r[2])} for r in parsed[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    if has_rul:
        rules = d["rules"]
        if type(rules) is not list or not (1 <= len(rules) <= 200):
            return _inv(tid, "bad_value")
    else:
        parsed = _parse_csv_table(d["rules_csv"])
        if parsed is None or parsed[0] != ["kind", "exam", "minimum", "course", "credits"]:
            return _inv(tid, "bad_value")
        try:
            rules = [{"kind": r[0], "exam": r[1], "minimum": _p_int(r[2]), "course": r[3], "credits": _p_int(r[4])} for r in parsed[1]]
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = exam_solve({"results": results, "rules": rules})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _adapt_rubric(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    req = ("criteria", "penalty", "bands")
    if not set(d).issubset(req):
        return _inv(tid, "bad_shape")
    miss = sorted(k for k in req if k not in d or d[k] is None)
    if miss:
        return {"task_id": tid, "status": "needs_more_data", "missing": miss}
    if type(d["criteria"]) is list:
        for c in d["criteria"]:
            if type(c) is not dict or set(c.keys()) != {"id", "score", "maximum"}:
                return _inv(tid, "bad_shape")
    if type(d["bands"]) is list:
        for b in d["bands"]:
            if type(b) is not dict or set(b.keys()) != {"grade", "floor"}:
                return _inv(tid, "bad_shape")
    try:
        pen = rubric_number(d["penalty"])
    except ValueError:
        return _inv(tid, "bad_value")
    if pen < 0 or pen > 100 or type(d["criteria"]) is not list or type(d["bands"]) is not list or not (1 <= len(d["criteria"]) <= 200) or not (1 <= len(d["bands"]) <= 200):
        return _inv(tid, "bad_value")
    try:
        res = rubric_solve({"criteria": d["criteria"], "penalty": d["penalty"], "bands": d["bands"]})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _adapt_anki(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    if not set(d).issubset({"threshold", "cards", "cards_csv"}):
        return _inv(tid, "bad_shape")
    has_c = "cards" in d and d["cards"] is not None
    has_csv = "cards_csv" in d and d["cards_csv"] is not None
    if not has_c and not has_csv:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["cards"]}
    if "cards" in d and "cards_csv" in d:
        return _inv(tid, "bad_shape")
    if has_c and type(d["cards"]) is list:
        for card in d["cards"]:
            if type(card) is not dict or set(card.keys()) != {"id", "tags", "lapses", "mastered", "suspended"}:
                return _inv(tid, "bad_shape")
    threshold = d["threshold"] if "threshold" in d else 7
    if type(threshold) is not int or not (0 <= threshold <= 1000000):
        return _inv(tid, "bad_value")
    if has_c:
        cards = d["cards"]
        if type(cards) is not list or not (1 <= len(cards) <= 200):
            return _inv(tid, "bad_value")
    else:
        parsed = _parse_csv_table(d["cards_csv"])
        if parsed is None or parsed[0] != ["id", "tags", "lapses", "mastered", "suspended"]:
            return _inv(tid, "bad_value")
        cards = []
        try:
            for r in parsed[1]:
                raw_tg = r[1]
                tag_list = [] if raw_tg == "" else [part.strip() for part in raw_tg.split(";")]
                cards.append({
                    "id": r[0], "tags": tag_list,
                    "lapses": _p_int(r[2]), "mastered": _p_bool(r[3]), "suspended": _p_bool(r[4]),
                })
        except ValueError:
            return _inv(tid, "bad_value")
    try:
        res = tags_solve({"threshold": threshold, "cards": cards})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


HANDLERS = {
    "gov-edu-waitlist-priority-order": _adapt_waitlist,
    "gov-edu-ap-ib-clep-credit-map": _adapt_exam,
    "rubric-score-tally": _adapt_rubric,
    "gov-edu-anki-tag-leech-triage": _adapt_anki,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    if payload is None:
        req = {
            "gov-edu-waitlist-priority-order": ["applicants", "seats"],
            "gov-edu-ap-ib-clep-credit-map": ["results", "rules"],
            "rubric-score-tally": ["bands", "criteria", "penalty"],
            "gov-edu-anki-tag-leech-triage": ["cards"],
        }[tid]
        return json.dumps({"task_id": tid, "status": "needs_more_data", "missing": req}, sort_keys=True, separators=(",", ":"))
    if type(payload) is not dict:
        return json.dumps(_inv(tid, "bad_shape"), sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for gov-edu-waitlist-priority-order")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
