#!/usr/bin/env python3
"""Deterministic renderer for the gov-edu graduate and financial-aid card skill.

The model copies one four-line education brief into a two-key JSON card:
task_id and lines. This renderer owns every mechanical step. It parses the
copied lines, verifies the Task cue and the line-key signature, dispatches on
task_id to one of twenty dedicated solvers, and prints one canonical compact
JSON object whose lines are the grounded result rows.

The twenty solvers cover:
1.  graduate stipend, grant split and tuition remission
2.  prerequisite and corequisite enrollment gate
3.  QTI item identifier and response-key audit
4.  quarter-credit to semester-credit GPA normalization
5.  Return of Title IV (R2T4) withdrawal math
6.  question pool quota and constant point draws
7.  reading page quota across study days
8.  clinical visit window deviation audit
9.  repeat forgiveness credit cap and GPA
10. data management plan repository and retention audit
11. rubric level monotonicity and point sum
12. Title IV SAP pace, GPA and 150 percent ceiling
13. standards-based decaying mastery letter grade
14. OMR form key scoring
15. bell schedule net minutes against an annual floor
16. Section 127 tuition waiver taxable excess
17. net similarity after quoted and bibliographic exclusion
18. SM-2 ease factor and interval replay
19. state grant credit and GPA renewal gate
20. IDR against standard repayment with PSLF months

Every invalid card exits 1 with a rule-only FIX line. The renderer never reads
eval data and never invents a value the model did not copy.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "gov-edu-phd-stipend-tuition-tie",
    "gov-edu-prereq-coreq-enrol-gate",
    "gov-edu-qti-xml-schema-validate",
    "gov-edu-quarter-to-semester-norm",
    "gov-edu-r2t4-withdrawal-calc",
    "gov-edu-random-pool-blueprint",
    "gov-edu-reading-page-quota-ics",
    "gov-edu-redcap-visit-window-audit",
    "gov-edu-repeat-forgiveness-cap",
    "gov-edu-research-dmp-retention",
    "gov-edu-rubric-point-monotonic",
    "gov-edu-sap-pace-gpa-150pct",
    "gov-edu-sbg-mastery-to-letter",
    "gov-edu-scantron-omr-key-score",
    "gov-edu-school-instructional-mins",
    "gov-edu-sec127-tuition-waiver-tax",
    "gov-edu-similarity-citation-triage",
    "gov-edu-sm2-fsrs-interval-audit",
    "gov-edu-state-grant-30cr-renewal",
    "gov-edu-student-loan-repay-sim",
)

CARD_KEYS = frozenset({"task_id", "lines"})
GENERIC_TAGS = frozenset({"entity", "task", "task_id", "cue", "date"})

CUES: dict[str, str] = {
    TASK_IDS[0]: "grad_stipend_tuition_tie",
    TASK_IDS[1]: "prereq_coreq_enrol_gate",
    TASK_IDS[2]: "qti_item_key_audit",
    TASK_IDS[3]: "quarter_semester_gpa_norm",
    TASK_IDS[4]: "r2t4_withdrawal_return",
    TASK_IDS[5]: "pool_quota_draw_audit",
    TASK_IDS[6]: "reading_page_quota_plan",
    TASK_IDS[7]: "visit_window_deviation_log",
    TASK_IDS[8]: "repeat_forgiveness_gpa_cap",
    TASK_IDS[9]: "dmp_retention_doi",
    TASK_IDS[10]: "rubric_level_point_check",
    TASK_IDS[11]: "sap_pace_gpa_status",
    TASK_IDS[12]: "mastery_decay_letter_grade",
    TASK_IDS[13]: "omr_form_key_score",
    TASK_IDS[14]: "bell_minutes_floor",
    TASK_IDS[15]: "sec127_waiver_taxable_excess",
    TASK_IDS[16]: "similarity_citation_net_rate",
    TASK_IDS[17]: "sm2_ease_interval_audit",
    TASK_IDS[18]: "state_grant_credit_renewal",
    TASK_IDS[19]: "idr_pslf_loan_repay",
}

SIGNATURES: dict[str, frozenset[str]] = {
    TASK_IDS[0]: frozenset({"tag:split", "dept", "grant", "res", "nonres", "tag:apts", "apts"}),
    TASK_IDS[1]: frozenset({"tag:req", "min", "all", "coreq", "tag:cart", "cart"}),
    TASK_IDS[2]: frozenset({"tag:spec", "version", "max", "outcomes", "tag:items", "items"}),
    TASK_IDS[3]: frozenset({"tag:rules", "factor", "cap", "tag:courses", "courses"}),
    TASK_IDS[4]: frozenset({"tag:term", "start", "wd", "end", "break", "tag:aid", "aid"}),
    TASK_IDS[5]: frozenset({"tag:quota", "easy", "medium", "hard", "tag:pool", "pool"}),
    TASK_IDS[6]: frozenset({"tag:plan", "start", "days", "exam", "tag:chapters", "chapters"}),
    TASK_IDS[7]: frozenset({"tag:window", "w4", "w12", "w24", "tag:visits", "visits"}),
    TASK_IDS[8]: frozenset({"tag:policy", "cap", "rule", "tag:tries", "tries"}),
    TASK_IDS[9]: frozenset({"tag:retain", "years", "embargo", "fair", "tag:sets", "sets"}),
    TASK_IDS[10]: frozenset({"tag:scale", "levels", "total", "tag:rows", "rows"}),
    TASK_IDS[11]: frozenset({"tag:limits", "pace", "gpa", "program", "tag:terms", "terms"}),
    TASK_IDS[12]: frozenset({"tag:grade", "decay", "min", "cut", "tag:scores", "scores"}),
    TASK_IDS[13]: frozenset({"tag:keys", "a", "b", "tag:sheets", "sheets"}),
    TASK_IDS[14]: frozenset({"tag:bell", "start", "end", "lunch", "pass", "periods", "days", "floor", "tag:cal", "cal"}),
    TASK_IDS[15]: frozenset({"tag:limit", "exclusion", "tag:benefits", "benefits"}),
    TASK_IDS[16]: frozenset({"tag:share", "cap", "words", "tag:matches", "matches"}),
    TASK_IDS[17]: frozenset({"tag:card", "ease", "interval", "reps", "tag:reviews", "reviews"}),
    TASK_IDS[18]: frozenset({"tag:award", "credits", "gpa", "resid", "tag:recips", "recips"}),
    TASK_IDS[19]: frozenset({"tag:loan", "balance", "agi", "fpl", "rate", "tag:tranches", "tranches"}),
}

TASK_TAGS: dict[str, tuple[str, str]] = {
    TASK_IDS[0]: ("split", "apts"),
    TASK_IDS[1]: ("req", "cart"),
    TASK_IDS[2]: ("spec", "items"),
    TASK_IDS[3]: ("rules", "courses"),
    TASK_IDS[4]: ("term", "aid"),
    TASK_IDS[5]: ("quota", "pool"),
    TASK_IDS[6]: ("plan", "chapters"),
    TASK_IDS[7]: ("window", "visits"),
    TASK_IDS[8]: ("policy", "tries"),
    TASK_IDS[9]: ("retain", "sets"),
    TASK_IDS[10]: ("scale", "rows"),
    TASK_IDS[11]: ("limits", "terms"),
    TASK_IDS[12]: ("grade", "scores"),
    TASK_IDS[13]: ("keys", "sheets"),
    TASK_IDS[14]: ("bell", "cal"),
    TASK_IDS[15]: ("limit", "benefits"),
    TASK_IDS[16]: ("share", "matches"),
    TASK_IDS[17]: ("card", "reviews"),
    TASK_IDS[18]: ("award", "recips"),
    TASK_IDS[19]: ("loan", "tranches"),
}

KNOWN_TAGS = frozenset({tag for pair in TASK_TAGS.values() for tag in pair}) | GENERIC_TAGS
ALL_PAIR_KEYS = frozenset(
    key for sig in SIGNATURES.values() for key in sig if not key.startswith("tag:")
) - KNOWN_TAGS

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*:\s*(.*)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
FIELD_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*[:=]\s*(.*)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

GRADE_POINTS: dict[str, Decimal] = {
    "A+": Decimal("4.33"),
    "A": Decimal("4.00"),
    "A-": Decimal("3.70"),
    "B+": Decimal("3.30"),
    "B": Decimal("3.00"),
    "B-": Decimal("2.70"),
    "C+": Decimal("2.30"),
    "C": Decimal("2.00"),
    "C-": Decimal("1.70"),
    "D+": Decimal("1.30"),
    "D": Decimal("1.00"),
    "D-": Decimal("0.70"),
    "F": Decimal("0.00"),
}

VISIT_TARGET: dict[str, int] = {"w4": 28, "w12": 84, "w24": 168}


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


CUE_TASK: dict[str, str] = {cue: task for task, cue in CUES.items()}
CUE_TASK.update({_norm(task): task for task in TASK_IDS})


def _cue_task(text: str) -> str | None:
    return CUE_TASK.get(_norm(text))


def _bare_pairs(text: str) -> dict[str, str] | None:
    """Return key=value fields when every semicolon chunk is one, else None."""
    fields = [field.strip() for field in text.split(";") if field.strip()]
    if not fields:
        return None
    pairs: dict[str, str] = {}
    for field in fields:
        match = PAIR_RE.match(field)
        if match is None:
            return None
        pairs[_norm(match.group(1))] = match.group(2).strip()
    return pairs


def _top_tag(line: str) -> str | None:
    match = FIELD_RE.match(line)
    if match is None:
        return None
    tag = _norm(match.group(1))
    return tag if tag in KNOWN_TAGS else None


def _param_shaped(line: str) -> bool:
    pairs = _bare_pairs(line)
    return pairs is not None and any(key in ALL_PAIR_KEYS for key in pairs)


def _continues_param(previous: str, line: str) -> bool:
    match = FIELD_RE.match(line)
    if match is None or "=" not in previous:
        return False
    return _norm(match.group(1)) in ALL_PAIR_KEYS


def _stitch(raw_lines: list[str]) -> list[str]:
    """Gut bullets and rejoin lines the model wrapped after a separator."""
    out: list[str] = []
    for raw in raw_lines:
        line = re.sub(r"^[-*\u2022]\s+", "", raw.strip())
        if not line:
            continue
        if out and _top_tag(line) is None:
            previous = out[-1]
            if previous.rstrip().endswith((";", ",", "|")) or _continues_param(previous, line):
                out[-1] = previous.rstrip() + " " + line
                continue
        out.append(line)
    return out


def _record_from(tag: str, rest: str) -> dict[str, Any]:
    parts = [part.strip() for part in rest.split("|") if part.strip()]
    pairs: dict[str, str] = {}
    scalar: str | None = None
    for index, part in enumerate(parts):
        fields = _bare_pairs(part)
        if fields is not None:
            pairs.update(fields)
            continue
        pair = PAIR_RE.match(part)
        if pair is not None:
            pairs[_norm(pair.group(1))] = pair.group(2).strip()
            continue
        label = LABEL_RE.match(part)
        if label is not None:
            value = label.group(2).strip()
            if value:
                pairs[_norm(label.group(1))] = value
            continue
        if DATE_RE.match(part):
            pairs.setdefault("date", part)
            if index == 0 and scalar is None:
                scalar = part
            continue
        if index == 0 and scalar is None:
            scalar = part
    return {"tag": tag, "pairs": pairs, "scalar": scalar}


def parse_lines(lines: Any) -> list[dict[str, Any]]:
    """Tolerant parse of copied lines into tagged records with key/value pairs."""
    if isinstance(lines, str):
        lines = [lines]
    if not isinstance(lines, list):
        return []
    raw_lines: list[str] = []
    for raw in lines:
        if isinstance(raw, str):
            raw_lines.extend(part for part in re.split(r"[\r\n]+", raw))
    records: list[dict[str, Any]] = []
    for line in _stitch(raw_lines):
        if "<" in line or ">" in line:
            continue
        match = FIELD_RE.match(line)
        if match is not None:
            tag = _norm(match.group(1))
            rest = match.group(2).strip()
            if tag in KNOWN_TAGS:
                records.append(_record_from(tag, rest))
                continue
            if _param_shaped(rest):
                records.append({"tag": "", "pairs": _bare_pairs(rest) or {}, "scalar": None})
                continue
        if _param_shaped(line):
            records.append({"tag": "", "pairs": _bare_pairs(line) or {}, "scalar": None})
            continue
        if not any(ch in line for ch in "|;,"):
            if DATE_RE.match(line):
                records.append({"tag": "date", "pairs": {"date": line}, "scalar": line})
            elif _cue_task(line) is not None:
                records.append({"tag": "task", "pairs": {}, "scalar": line})
            continue
        records.append(_record_from("", line))
    return records


def _record(records: list[dict[str, Any]], tag: str) -> dict[str, Any]:
    for record in records:
        if record["tag"] == tag:
            return record
    _fail("FIX: the card must copy the " + tag.upper() + " line.")


def _pairs(records: list[dict[str, Any]], tag: str) -> dict[str, str]:
    record = _record(records, tag)
    pairs = record["pairs"]
    if not pairs:
        _fail("FIX: the " + tag.upper() + " line must carry key=value fields.")
    return pairs


def _atoms(records: list[dict[str, Any]], tag: str) -> list[list[str]]:
    record = _record(records, tag)
    text = record["scalar"] or ""
    chunks = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the " + tag.upper() + " line must carry semicolon-separated records.")
    return [[item.strip() for item in chunk.split(",")] for chunk in chunks]


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fail("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        _fail("FIX: a copied value is not a number.")
    if not value.is_finite():
        _fail("FIX: a copied value is not a finite number.")
    return value


def _whole(text: str, low: int = 0) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fail("FIX: a copied count is not a whole number.")
    number = int(text, 10)
    if number < low:
        _fail("FIX: a copied count is below its allowed floor.")
    return number


def _date(text: str) -> dt.date:
    if not DATE_RE.match(text.strip()):
        _fail("FIX: every date must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(text.strip())
    except ValueError:
        _fail("FIX: a copied date is not a real calendar date.")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _split(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _date_field(record: dict[str, Any]) -> str:
    pairs = record["pairs"]
    for key in ("date", "release_date", "as_of"):
        value = pairs.get(key)
        if value:
            return value
    for key, value in pairs.items():
        if key.endswith("date") and value:
            return value
    return ""


def _data_shaped(text: str) -> bool:
    return ";" in text or "," in text


def _entity(records: list[dict[str, Any]]) -> tuple[str, dt.date]:
    for record in records:
        if record["tag"] == "entity" and record["scalar"] and _date_field(record):
            return record["scalar"].strip(), _date(_date_field(record))
    for record in records:
        if record["tag"] == "" and record["scalar"] and _date_field(record):
            return record["scalar"].strip(), _date(_date_field(record))
    name = ""
    for record in records:
        if record["tag"] == "entity" and record["scalar"]:
            name = record["scalar"].strip()
            break
    if not name:
        _fail("FIX: the card must copy the ENTITY line.")
    for record in records:
        if record["tag"] == "date" and record["scalar"]:
            return name, _date(record["scalar"].strip())
    for record in records:
        if _date_field(record):
            return name, _date(_date_field(record))
    _fail("FIX: the card must copy the DATE line.")


def _ids(rows: list[list[str]], width: int) -> list[str]:
    out: list[str] = []
    for row in rows:
        if len(row) != width:
            _fail("FIX: every record row must carry the exact field count.")
        if not row[0]:
            _fail("FIX: every record row must carry its identifier.")
        if row[0] in out:
            _fail("FIX: every record identifier must be unique.")
        out.append(row[0])
    return out


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fail("FIX: money amounts must not be negative.")
    return value


# --- solvers ---


def _solve_stipend(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    split = _pairs(records, "split")
    dept_pct = _dec(_get(split, "dept"))
    grant_pct = _dec(_get(split, "grant"))
    resident = _money(_get(split, "res"))
    nonresident = _money(_get(split, "nonres"))
    if dept_pct < 0 or grant_pct < 0 or dept_pct + grant_pct != 100:
        _fail("FIX: the department and grant shares must sum to 100 percent.")
    rows = _atoms(records, "apts")
    ids = _ids(rows, 4)
    monthly = Decimal(0)
    waiver = Decimal(0)
    nonresident_count = 0
    deposits: list[str] = []
    for aid, kind, stipend_text, residency in rows:
        if kind not in {"RA", "TA", "FEL"}:
            _fail("FIX: every appointment kind must be RA, TA or FEL.")
        stipend = _money(stipend_text)
        monthly += stipend
        if residency == "nonresident":
            waiver += nonresident
            nonresident_count += 1
        elif residency == "resident":
            waiver += resident
        else:
            _fail("FIX: every appointment residency must be resident or nonresident.")
        deposits.append(f"{aid}: {_s(stipend)}")
    dept_share = monthly * dept_pct / 100
    grant_share = monthly * grant_pct / 100
    verdict = "PASS" if dept_share + grant_share == monthly else "FAIL"
    return [
        *deposits,
        f"Monthly: {_s(monthly)}",
        f"Dept: {_s(dept_share)}",
        f"Grant: {_s(grant_share)}",
        f"Waiver: {_s(waiver)}",
        f"Nonresident: {nonresident_count}",
        f"Verdict: {verdict}",
    ]


def _grade_rank(text: str) -> tuple[int, Decimal]:
    letter = text.strip().upper()
    if letter not in GRADE_POINTS:
        _fail("FIX: every copied grade must be a standard letter grade.")
    order = list(GRADE_POINTS)
    return len(order) - order.index(letter), GRADE_POINTS[letter]


def _solve_prereq(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    req = _pairs(records, "req")
    min_letter = _get(req, "min")
    required = _split(_get(req, "all"))
    coreq = _get(req, "coreq")
    if not required:
        _fail("FIX: the prerequisite list must name at least one course.")
    min_rank, _ = _grade_rank(min_letter)
    rows = _atoms(records, "cart")
    ids = _ids(rows, 4)
    results: list[str] = []
    blocked = 0
    for sid, first, second, coreq_seen in rows:
        pairs = [_split_course(first), _split_course(second)]
        if len(pairs) != len(required):
            _fail("FIX: every cart row must list one grade per required course.")
        ok = True
        for (course, grade), expected in zip(pairs, required):
            if course != expected:
                _fail("FIX: every cart row must list the required courses in order.")
            rank, _ = _grade_rank(grade)
            if rank < min_rank:
                ok = False
        if coreq != "none" and coreq_seen != coreq:
            ok = False
        if not ok:
            blocked += 1
        results.append(f"{sid}: {'pass' if ok else 'block'}")
    return [
        *results,
        f"Blocked: {blocked}",
        f"Verdict: {'FAIL' if blocked else 'PASS'}",
    ]


def _split_course(text: str) -> tuple[str, str]:
    parts = text.split(":")
    if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
        _fail("FIX: every prerequisite must be written COURSE:GRADE.")
    return parts[0].strip(), parts[1].strip()


def _solve_qti(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    spec = _pairs(records, "spec")
    _get(spec, "version")
    max_choices = _whole(_get(spec, "max"))
    outcomes = _whole(_get(spec, "outcomes"))
    rows = _atoms(records, "items")
    seen: list[str] = []
    results: list[str] = []
    duplicates = 0
    over = 0
    key_off = 0
    outcomes_off = 0
    for row in rows:
        if len(row) != 5:
            _fail("FIX: every item row must carry id, type, choices, key and outcomes.")
        item_id, kind, choices_text, key_text, outcomes_text = row
        repeated = item_id in seen
        if repeated:
            duplicates += 1
        else:
            seen.append(item_id)
        if kind not in {"choice", "multi"}:
            _fail("FIX: every item type must be choice or multi.")
        choices = _whole(choices_text, 1)
        key = _whole(key_text, 1)
        declared = _whole(outcomes_text)
        bad = False
        if choices > max_choices:
            over += 1
            bad = True
        if key > choices:
            key_off += 1
            bad = True
        if declared != outcomes:
            outcomes_off += 1
            bad = True
        if not repeated:
            results.append(f"{item_id}: {'fail' if bad else 'ok'}")
    verdict = "PASS" if not (duplicates or over or key_off or outcomes_off) else "FAIL"
    return [
        *results,
        f"Items: {len(rows)}",
        f"Dup ids: {duplicates}",
        f"Over max: {over}",
        f"Key off: {key_off}",
        f"Outcomes off: {outcomes_off}",
        f"Verdict: {verdict}",
    ]


def _solve_quarter(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rules = _pairs(records, "rules")
    factor = _dec(_get(rules, "factor"))
    cap = _dec(_get(rules, "cap"))
    if factor <= 0 or cap <= 0:
        _fail("FIX: the credit factor and grade cap must be positive.")
    rows = _atoms(records, "courses")
    ids = _ids(rows, 3)
    per: list[str] = []
    credits = Decimal(0)
    points = Decimal(0)
    for cid, credits_text, letter in rows:
        raw = _money(credits_text)
        if raw <= 0:
            _fail("FIX: every course must carry positive credits.")
        _, grade_points = _grade_rank(letter)
        semester = raw * factor
        awarded = grade_points if grade_points <= cap else cap
        credits += semester
        points += semester * awarded
        per.append(f"{cid}: {_s(semester)}")
    gpa = points / credits if credits else Decimal(0)
    return [
        *per,
        f"Credits: {_s(credits)}",
        f"Points: {_s(points)}",
        f"Gpa: {_s(gpa, 2)}",
        f"Verdict: {'PASS' if credits > 0 and gpa <= cap else 'FAIL'}",
    ]


def _solve_r2t4(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    term = _pairs(records, "term")
    start = _date(_get(term, "start"))
    withdrawn = _date(_get(term, "wd"))
    end = _date(_get(term, "end"))
    if not (start <= withdrawn <= end):
        _fail("FIX: the withdrawal date must fall inside the term.")
    break_parts = _split(_get(term, "break"))
    excluded = 0
    if len(break_parts) != 2:
        _fail("FIX: the break field must carry a start and an end date.")
    break_start, break_end = _date(break_parts[0]), _date(break_parts[1])
    if break_end < break_start:
        _fail("FIX: the break must end on or after it starts.")
    break_days = (break_end - break_start).days + 1
    total_days = (end - start).days + 1
    if break_days >= 5 and start <= break_start and break_end <= end:
        excluded = break_days
    total_days -= excluded
    completed = (withdrawn - start).days + 1
    overlap_start = max(start, break_start)
    overlap_end = min(withdrawn, break_end)
    if excluded and overlap_end >= overlap_start:
        completed -= (overlap_end - overlap_start).days + 1
    if total_days <= 0 or completed < 0:
        _fail("FIX: the term dates must leave a positive instructional span.")
    percent = _q(Decimal(completed) * 100 / Decimal(total_days))
    rows = _atoms(records, "aid")
    ids = _ids(rows, 2)
    aid_total = Decimal(0)
    per: list[str] = []
    for code, amount_text in rows:
        amount = _money(amount_text)
        aid_total += amount
        per.append(f"{code}: {_s(amount)}")
    if percent > 60:
        returned = Decimal(0)
        verdict = "PASS"
    else:
        returned = _q(aid_total * (Decimal(100) - percent) / 100)
        verdict = "FAIL"
    school = _q(returned / 2)
    student = returned - school
    return [
        *per,
        f"Total: {_s(aid_total)}",
        f"Pct: {_s(percent)}",
        f"Return: {_s(returned)}",
        f"School: {_s(school)}",
        f"Student: {_s(student)}",
        f"Verdict: {verdict}",
    ]


def _solve_pool(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    quota_pairs = _pairs(records, "quota")
    quota: dict[str, int] = {}
    for level in ("easy", "medium", "hard"):
        quota[level] = _whole(_get(quota_pairs, level))
    rows = _atoms(records, "pool")
    seen: list[str] = []
    shortfalls = 0
    points = Decimal(0)
    per: list[str] = []
    for row in rows:
        if len(row) != 3:
            _fail("FIX: every pool row must carry difficulty, available and points.")
        level, available_text, points_text = row
        if level not in quota:
            _fail("FIX: every pool difficulty must be easy, medium or hard.")
        if level in seen:
            _fail("FIX: every pool difficulty must appear once.")
        seen.append(level)
        available = _whole(available_text)
        item_points = _money(points_text)
        if available < quota[level]:
            shortfalls += 1
        points += quota[level] * item_points
        per.append(f"{level}: {available}")
    if set(seen) != set(quota):
        _fail("FIX: the pool line must cover easy, medium and hard.")
    return [
        *per,
        f"Rows: {len(rows)}",
        f"Shortfalls: {shortfalls}",
        f"Points: {_s(points)}",
        f"Verdict: {'FAIL' if shortfalls else 'PASS'}",
    ]


def _solve_reading(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    plan = _pairs(records, "plan")
    start = _date(_get(plan, "start"))
    days = _whole(_get(plan, "days"), 1)
    exam = _date(_get(plan, "exam"))
    if (exam - start).days != days:
        _fail("FIX: the study days must equal the span from start to exam.")
    rows = _atoms(records, "chapters")
    ids = _ids(rows, 3)
    pages = 0
    previous_end: int | None = None
    per: list[str] = []
    for cid, first_text, last_text in rows:
        first = _whole(first_text)
        last = _whole(last_text)
        if last <= first:
            _fail("FIX: every chapter must end after it starts.")
        if previous_end is not None and first != previous_end:
            _fail("FIX: chapter ranges must be contiguous and ascending.")
        previous_end = last
        count = last - first
        pages += count
        per.append(f"{cid}: {count}")
    low = pages // days
    high = -(-pages // days)
    return [
        *per,
        f"Pages: {pages}",
        f"Days: {days}",
        f"Min: {low}",
        f"Max: {high}",
        f"Verdict: {'PASS' if pages > 0 else 'FAIL'}",
    ]


def _solve_visits(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    window_pairs = _pairs(records, "window")
    windows: dict[str, int] = {}
    for visit in ("w4", "w12", "w24"):
        windows[visit] = _whole(_get(window_pairs, visit))
    rows = _atoms(records, "visits")
    ids = _ids(rows, 3)
    per: list[str] = []
    deviations = 0
    for pid, visit, actual_text in rows:
        if visit not in windows:
            _fail("FIX: every visit must be w4, w12 or w24.")
        actual = _whole(actual_text)
        delta = actual - VISIT_TARGET[visit]
        if delta < 0:
            delta = -delta
        ok = delta <= windows[visit]
        if not ok:
            deviations += 1
        per.append(f"{pid}: {'ok' if ok else 'out'}")
    return [
        *per,
        f"Deviations: {deviations}",
        f"Verdict: {'FAIL' if deviations else 'PASS'}",
    ]


def _solve_repeat(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "policy")
    cap = _whole(_get(policy, "cap"))
    rule = _get(policy, "rule")
    if rule not in {"recent", "highest"}:
        _fail("FIX: the forgiveness rule must be recent or highest.")
    rows = _atoms(records, "tries")
    groups: dict[str, list[tuple[int, Decimal, Decimal]]] = {}
    for course, credits_text, points_text, attempt_text in rows:
        credits = _money(credits_text)
        if credits <= 0:
            _fail("FIX: every attempt must carry positive credits.")
        points = _dec(points_text)
        attempt = _whole(attempt_text, 1)
        entries = groups.setdefault(course, [])
        if any(existing[0] == attempt for existing in entries):
            _fail("FIX: attempt numbers must be unique per course.")
        entries.append((attempt, credits, points))
    requested = Decimal(0)
    counted_credits = Decimal(0)
    counted_points = Decimal(0)
    per: list[str] = []
    for course in groups:
        entries = groups[course]
        if rule == "recent":
            keep = max(entries, key=lambda item: item[0])
        else:
            keep = max(entries, key=lambda item: item[2])
        superseded = [item for item in entries if item is not keep]
        requested += sum(item[1] for item in superseded)
        counted_credits += keep[1]
        counted_points += keep[2] * keep[1]
        per.append(f"{course}: {_s(keep[2])}")
    allowed = Decimal(cap)
    used = Decimal(0)
    for course in groups:
        entries = sorted(groups[course], key=lambda item: item[0], reverse=True)
        keep = max(entries, key=lambda item: item[0]) if rule == "recent" else max(entries, key=lambda item: item[2])
        for attempt, credits, points in entries:
            if attempt == keep[0]:
                continue
            if used + credits <= allowed:
                used += credits
            else:
                counted_credits += credits
                counted_points += points * credits
    gpa = counted_points / counted_credits if counted_credits else Decimal(0)
    capped = requested > allowed
    return [
        *per,
        f"Forgiven: {_s(used)}",
        f"Credits: {_s(counted_credits)}",
        f"Points: {_s(counted_points)}",
        f"Gpa: {_s(gpa)}",
        f"Capped: {'yes' if capped else 'no'}",
        f"Verdict: {'FAIL' if capped else 'PASS'}",
    ]


def _solve_dmp(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    plan = _pairs(records, "retain")
    years = _whole(_get(plan, "years"), 1)
    embargo = _whole(_get(plan, "embargo"))
    fair = {item.lower() for item in _split(_get(plan, "fair"))}
    if not fair:
        _fail("FIX: the fair repository list must name at least one repository.")
    rows = _atoms(records, "sets")
    ids = _ids(rows, 5)
    problems = 0
    per: list[str] = []
    for dataset, repo, pid, years_text, embargo_text in rows:
        kept = _whole(years_text)
        hold = _whole(embargo_text)
        issues: list[str] = []
        if repo.lower() not in fair:
            issues.append("repo")
        if pid.lower() == "none":
            issues.append("pid")
        if kept < years:
            issues.append("short")
        if hold > kept * 12:
            issues.append("emb")
        if issues:
            problems += 1
        per.append(f"{dataset}: {'+'.join(issues) if issues else 'ok'}")
    return [
        *per,
        f"Fail: {problems}",
        f"Verdict: {'FAIL' if problems else 'PASS'}",
    ]


def _solve_rubric(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    scale = _pairs(records, "scale")
    levels = _whole(_get(scale, "levels"), 2)
    total = _whole(_get(scale, "total"))
    rows = _atoms(records, "rows")
    seen: list[str] = []
    breaks = 0
    max_sum = 0
    per: list[str] = []
    for row in rows:
        if len(row) != levels + 1:
            _fail("FIX: every rubric row must carry the criterion and one point per level.")
        criterion = row[0]
        if criterion in seen:
            _fail("FIX: every rubric criterion must be unique.")
        seen.append(criterion)
        points = [_whole(item) for item in row[1:]]
        if any(points[index] <= points[index + 1] for index in range(len(points) - 1)):
            breaks += 1
        max_sum += points[0]
        per.append(f"{criterion}: {points[0]}")
    return [
        *per,
        f"Rows: {len(rows)}",
        f"Breaks: {breaks}",
        f"Max: {max_sum}",
        f"Total: {total}",
        f"Verdict: {'PASS' if breaks == 0 and max_sum == total else 'FAIL'}",
    ]


def _solve_sap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    pace_limit = _dec(_get(limits, "pace"))
    gpa_limit = _dec(_get(limits, "gpa"))
    program = _whole(_get(limits, "program"), 1)
    rows = _atoms(records, "terms")
    ids = _ids(rows, 4)
    attempted = 0
    earned = 0
    weighted = Decimal(0)
    per: list[str] = []
    for term, attempted_text, earned_text, gpa_text in rows:
        tried = _whole(attempted_text)
        got = _whole(earned_text)
        if got > tried:
            _fail("FIX: earned credits cannot exceed attempted credits.")
        term_gpa = _dec(gpa_text)
        attempted += tried
        earned += got
        weighted += Decimal(tried) * term_gpa
        per.append(f"{term}: {got}")
    if attempted <= 0:
        _fail("FIX: the terms must attempt at least one credit.")
    pace = _q(Decimal(earned) * 100 / Decimal(attempted))
    gpa = weighted / attempted
    ceiling = Decimal(program) * Decimal("1.5")
    ok = pace >= pace_limit and gpa >= gpa_limit and Decimal(attempted) <= ceiling
    return [
        *per,
        f"Attempted: {attempted}",
        f"Earned: {earned}",
        f"Pace: {_s(pace)}",
        f"Gpa: {_s(gpa)}",
        f"Ceiling: {_s(ceiling)}",
        f"Status: {'PASS' if ok else 'FAIL'}",
    ]


def _solve_sbg(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "grade")
    decay = _dec(_get(policy, "decay"))
    minimum = _dec(_get(policy, "min"))
    cuts = [_dec(item) for item in _split(_get(policy, "cut"))]
    if len(cuts) != 3 or decay <= 0 or decay >= 1:
        _fail("FIX: the decay must be between zero and one and three cutoffs are required.")
    rows = _atoms(records, "scores")
    seen: list[str] = []
    means: list[Decimal] = []
    per: list[str] = []
    for row in rows:
        if len(row) < 3:
            _fail("FIX: every standard row needs an id and at least two scores.")
        standard = row[0]
        if standard in seen:
            _fail("FIX: every standard must be unique.")
        seen.append(standard)
        scores = [_dec(item) for item in row[1:]]
        weight = Decimal(1)
        total = Decimal(0)
        divisor = Decimal(0)
        for score in reversed(scores):
            total += score * weight
            divisor += weight
            weight *= decay
        mean = total / divisor
        means.append(mean)
        per.append(f"{standard}: {_s(mean)}")
    average = sum(means) / len(means)
    if average >= cuts[0]:
        letter = "A"
    elif average >= cuts[1]:
        letter = "B"
    elif average >= cuts[2]:
        letter = "C"
    else:
        letter = "F"
    return [
        *per,
        f"Avg: {_s(average)}",
        f"Grade: {letter}",
        f"Verdict: {'PASS' if average >= minimum else 'FAIL'}",
    ]


def _solve_omr(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    key_pairs = _pairs(records, "keys")
    keys = {"a": _get(key_pairs, "a").upper(), "b": _get(key_pairs, "b").upper()}
    rows = _atoms(records, "sheets")
    ids = _ids(rows, 3)
    per: list[str] = []
    unanswered = 0
    percentages: list[Decimal] = []
    for sid, form, answers in rows:
        version = form.strip().lower()
        if version not in keys:
            _fail("FIX: every sheet form must be A or B.")
        key = keys[version]
        if len(answers) != len(key):
            _fail("FIX: every sheet answers string must match the key length.")
        score = 0
        for mark, correct in zip(answers.upper(), key):
            if mark == correct:
                score += 1
            elif mark == "?":
                unanswered += 1
        percent = _q(Decimal(score) * 100 / len(key))
        percentages.append(percent)
        per.append(f"{sid}: {_s(percent)}")
    average = _q(sum(percentages) / len(percentages))
    ok = unanswered == 0 and all(value >= 70 for value in percentages)
    return [
        *per,
        f"Unanswered: {unanswered}",
        f"Avg: {_s(average)}",
        f"Verdict: {'PASS' if ok else 'FAIL'}",
    ]


def _hhmm(text: str) -> int:
    match = HHMM_RE.match(text.strip())
    if match is None:
        _fail("FIX: bell times must be 24-hour HH:MM values.")
    return int(match.group(1), 10) * 60 + int(match.group(2), 10)


def _solve_bell(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bell = _pairs(records, "bell")
    start = _hhmm(_get(bell, "start"))
    end = _hhmm(_get(bell, "end"))
    lunch = _whole(_get(bell, "lunch"))
    passing = _whole(_get(bell, "pass"))
    periods = _whole(_get(bell, "periods"), 1)
    days = _whole(_get(bell, "days"), 1)
    floor = _whole(_get(bell, "floor"))
    net = end - start - lunch - passing * (periods - 1)
    if net <= 0:
        _fail("FIX: the bell schedule must leave positive instructional minutes.")
    rows = _atoms(records, "cal")
    closures = 0
    for row in rows:
        if len(row) != 2:
            _fail("FIX: every calendar row must carry a date and a status.")
        _date(row[0])
        if row[1] not in {"normal", "snow", "pd"}:
            _fail("FIX: every calendar status must be normal, snow or pd.")
        if row[1] != "normal":
            closures += 1
    instructional = days - closures
    if instructional < 0:
        _fail("FIX: closures cannot exceed the scheduled school days.")
    annual = net * instructional
    return [
        f"Net: {net}",
        f"Closures: {closures}",
        f"Days: {instructional}",
        f"Annual: {annual}",
        f"Floor: {floor}",
        f"Verdict: {'PASS' if annual >= floor else 'FAIL'}",
    ]


def _solve_sec127(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limit = _pairs(records, "limit")
    exclusion = _money(_get(limit, "exclusion"))
    rows = _atoms(records, "benefits")
    ids = _ids(rows, 2)
    per: list[str] = []
    taxable_total = Decimal(0)
    for employee, amount_text in rows:
        amount = _money(amount_text)
        taxable = amount - exclusion
        if taxable < 0:
            taxable = Decimal(0)
        cents = int(_q(taxable * 100, 0))
        taxable_total += Decimal(cents)
        per.append(f"{employee}: {cents}")
    return [
        *per,
        f"Taxable: {int(taxable_total)}",
        f"Verdict: PASS",
    ]


def _solve_similarity(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    share = _pairs(records, "share")
    cap = _dec(_get(share, "cap"))
    words = _whole(_get(share, "words"), 1)
    rows = _atoms(records, "matches")
    ids = _ids(rows, 3)
    raw = 0
    excluded = 0
    per: list[str] = []
    for mid, matched_text, excluded_text in rows:
        matched = _whole(matched_text)
        removed = _whole(excluded_text)
        if removed > matched:
            _fail("FIX: excluded words cannot exceed matched words.")
        raw += matched
        excluded += removed
        per.append(f"{mid}: {matched - removed}")
    net = _q(Decimal(raw - excluded) * 100 / Decimal(words))
    return [
        *per,
        f"Raw: {raw}",
        f"Excluded: {excluded}",
        f"Net: {_s(net)}",
        f"Cap: {_s(cap)}",
        f"Verdict: {'PASS' if net <= cap else 'FAIL'}",
    ]


def _solve_sm2(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    card = _pairs(records, "card")
    ease = _dec(_get(card, "ease"))
    interval = _whole(_get(card, "interval"), 1)
    reps = _whole(_get(card, "reps"))
    if ease < Decimal("1.3"):
        _fail("FIX: the starting ease factor must be at least 1.30.")
    rows = _atoms(records, "reviews")
    lapses = 0
    last = as_of
    for row in rows:
        if len(row) != 2:
            _fail("FIX: every review row must carry a date and a rating.")
        last = _date(row[0])
        rating = _whole(row[1])
        if rating > 5:
            _fail("FIX: every review rating must be zero through five.")
        if rating < 3:
            lapses += 1
            reps = 0
            interval = 1
            continue
        ease = ease + Decimal("0.1") - Decimal(5 - rating) * (Decimal("0.08") + Decimal(5 - rating) * Decimal("0.02"))
        if ease < Decimal("1.3"):
            ease = Decimal("1.3")
        reps += 1
        if reps == 1:
            interval = 1
        elif reps == 2:
            interval = 6
        else:
            interval = int(_q(Decimal(interval) * ease, 0))
            if interval < 1:
                interval = 1
    due = last + dt.timedelta(days=interval)
    return [
        f"Ease: {_s(ease)}",
        f"Interval: {interval}",
        f"Due: {due.isoformat()}",
        f"Lapses: {lapses}",
        f"Verdict: {'PASS' if ease >= Decimal('1.3') and interval >= 1 else 'FAIL'}",
    ]


def _solve_grant(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    award = _pairs(records, "award")
    credits = _whole(_get(award, "credits"), 1)
    gpa = _dec(_get(award, "gpa"))
    residency = _get(award, "resid").lower()
    if residency not in {"yes", "no"}:
        _fail("FIX: the residency requirement must be yes or no.")
    rows = _atoms(records, "recips")
    ids = _ids(rows, 4)
    per: list[str] = []
    renewed = 0
    for rid, credits_text, gpa_text, resid in rows:
        got_credits = _whole(credits_text)
        got_gpa = _dec(gpa_text)
        if resid not in {"yes", "no"}:
            _fail("FIX: every recipient residency must be yes or no.")
        ok = got_credits >= credits and got_gpa >= gpa
        if residency == "yes":
            ok = ok and resid == "yes"
        if ok:
            renewed += 1
        per.append(f"{rid}: {'renew' if ok else 'deny'}")
    denied = len(rows) - renewed
    return [
        *per,
        f"Renewed: {renewed}",
        f"Denied: {denied}",
        f"Verdict: {'PASS' if denied == 0 else 'FAIL'}",
    ]


def _solve_loan(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    loan = _pairs(records, "loan")
    balance = _money(_get(loan, "balance"))
    agi = _money(_get(loan, "agi"))
    fpl = _money(_get(loan, "fpl"))
    rate = _dec(_get(loan, "rate"))
    if balance <= 0 or fpl <= 0 or rate < 0:
        _fail("FIX: the loan balance, poverty line and rate must be valid.")
    rows = _atoms(records, "tranches")
    ids = _ids(rows, 3)
    total = Decimal(0)
    weighted = Decimal(0)
    per: list[str] = []
    for tranche, amount_text, rate_text in rows:
        amount = _money(amount_text)
        tranche_rate = _dec(rate_text)
        if amount <= 0 or tranche_rate < 0:
            _fail("FIX: every tranche amount and rate must be valid.")
        total += amount
        weighted += amount * tranche_rate
        per.append(f"{tranche}: {_s(amount)}")
    if total != balance:
        _fail("FIX: the tranche balances must sum to the loan balance.")
    blended = weighted / total
    idr = (agi - fpl * Decimal("2.25")) * Decimal("0.10") / 12
    if idr < 0:
        idr = Decimal(0)
    monthly_rate = blended / 1200
    if monthly_rate == 0:
        standard = balance / 120
    else:
        factor = (Decimal(1) + monthly_rate) ** 120
        standard = balance * monthly_rate * factor / (factor - 1)
    idr = _q(idr)
    standard = _q(standard)
    pslf = _q(idr * 120)
    ok = idr < standard
    return [
        *per,
        f"Balance: {_s(balance)}",
        f"Rate: {_s(blended)}",
        f"Idr: {_s(idr)}",
        f"Std: {_s(standard)}",
        f"Pslf: {_s(pslf)}",
        f"Verdict: {'PASS' if ok else 'FAIL'}",
    ]


SOLVERS: dict[str, Any] = {
    TASK_IDS[0]: _solve_stipend,
    TASK_IDS[1]: _solve_prereq,
    TASK_IDS[2]: _solve_qti,
    TASK_IDS[3]: _solve_quarter,
    TASK_IDS[4]: _solve_r2t4,
    TASK_IDS[5]: _solve_pool,
    TASK_IDS[6]: _solve_reading,
    TASK_IDS[7]: _solve_visits,
    TASK_IDS[8]: _solve_repeat,
    TASK_IDS[9]: _solve_dmp,
    TASK_IDS[10]: _solve_rubric,
    TASK_IDS[11]: _solve_sap,
    TASK_IDS[12]: _solve_sbg,
    TASK_IDS[13]: _solve_omr,
    TASK_IDS[14]: _solve_bell,
    TASK_IDS[15]: _solve_sec127,
    TASK_IDS[16]: _solve_similarity,
    TASK_IDS[17]: _solve_sm2,
    TASK_IDS[18]: _solve_grant,
    TASK_IDS[19]: _solve_loan,
}


def build_result(task_id: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    entity, as_of = _entity(records)
    lines = [f"Entity: {entity}", f"Date: {as_of.isoformat()}"]
    try:
        lines.extend(SOLVERS[task_id](records, as_of))
    except CardError:
        raise
    except (ValueError, KeyError, ArithmeticError, InvalidOperation):
        _fail("FIX: the copied lines do not satisfy this task's rule.")
    digest = hashlib.sha256(
        json.dumps({"task_id": task_id, "lines": lines}, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    lines.append(f"Proof: {digest}")
    return {"task_id": task_id, "lines": lines}


def _cued_tasks(records: list[dict[str, Any]]) -> set[str]:
    found: set[str] = set()
    for record in records:
        if record["tag"] not in {"task", "task_id", "cue"}:
            continue
        values = list(record["pairs"].values())
        if record["scalar"]:
            values.append(record["scalar"])
        for value in values:
            task = _cue_task(value)
            if task is not None:
                found.add(task)
    return found


def _adopt_unlabelled(task_id: str, records: list[dict[str, Any]]) -> None:
    """Route prefix-free parameter and record lines to the active task."""
    tags = {record["tag"] for record in records}
    param_tag, data_tag = TASK_TAGS[task_id]
    loose = [record for record in records if record["tag"] == ""]
    if param_tag not in tags:
        merged: dict[str, str] = {}
        for record in loose:
            if record["scalar"] is None:
                merged.update(record["pairs"])
        if merged:
            records.append({"tag": param_tag, "pairs": merged, "scalar": None})
    if data_tag not in tags:
        chunks = [
            record["scalar"] for record in loose
            if record["scalar"] and not _date_field(record) and _data_shaped(record["scalar"])
        ]
        if chunks:
            records.append({"tag": data_tag, "pairs": {}, "scalar": ";".join(chunks)})


def _route(task_id: str, records: list[dict[str, Any]]) -> None:
    tags = {record["tag"] for record in records if record["tag"]}
    cued = _cued_tasks(records)
    if cued and task_id not in cued:
        _fail("FIX: set task_id to " + sorted(cued)[0])
    others = [
        other for other in TASK_IDS
        if other != task_id and (TASK_TAGS[other][0] in tags or TASK_TAGS[other][1] in tags)
    ]
    if others:
        _fail("FIX: set task_id to " + others[0])
    param_tag, data_tag = TASK_TAGS[task_id]
    if param_tag not in tags or data_tag not in tags:
        _fail("FIX: the copied lines do not match this task_id")


def read_card(text: str) -> dict[str, Any]:
    if not text.strip():
        _fail("FIX: the reply is empty; output the whole card as one JSON object.")
    stripped = text.strip()
    if not stripped.startswith("{") or not stripped.endswith("}"):
        _fail("FIX: output must be one JSON object starting with { and ending with }.")
    try:
        card = json.loads(stripped)
    except json.JSONDecodeError:
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(card, dict):
        _fail("FIX: the top-level JSON value must be an object.")
    return card


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(card, dict):
        _fail("FIX: the card must be one JSON object.")
    if set(card) != CARD_KEYS:
        _fail("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings.")
    if not any(line.strip() for line in lines):
        _fail("FIX: copy every non-empty brief line into lines.")
    for line in lines:
        if "<" in line or ">" in line:
            _fail("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
    records = parse_lines(lines)
    if not records:
        _fail("FIX: the card must copy the brief lines.")
    _adopt_unlabelled(task_id, records)
    _entity(records)
    _route(task_id, records)
    return build_result(task_id, records)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        text = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the card file could not be read.")
        return 1
    try:
        result = render_card(read_card(text))
    except CardError as exc:
        print(str(exc))
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
