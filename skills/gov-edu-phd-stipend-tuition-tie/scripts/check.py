#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-edu graduate education card skill.

Layer 1 (runtime) reads only the case input brief, parses it independently,
recomputes every grounded entity, date, record and value with Decimal math,
and compares the candidate result rows against that recomputation with
rule-only FIX lines. It never reads expected output or a case id.

Layer 2 (grade) runs layer 1, requires the candidate card to equal the case
expected card, and then runs one dedicated grader per task that proves the
expected tie-outs and domain invariants again from the brief.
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

CUES: dict[str, str] = {
    "grad stipend tuition tie": TASK_IDS[0],
    "prereq coreq enrol gate": TASK_IDS[1],
    "qti item key audit": TASK_IDS[2],
    "quarter semester gpa norm": TASK_IDS[3],
    "r2t4 withdrawal return": TASK_IDS[4],
    "pool quota draw audit": TASK_IDS[5],
    "reading page quota plan": TASK_IDS[6],
    "visit window deviation log": TASK_IDS[7],
    "repeat forgiveness gpa cap": TASK_IDS[8],
    "dmp retention doi": TASK_IDS[9],
    "rubric level point check": TASK_IDS[10],
    "sap pace gpa status": TASK_IDS[11],
    "mastery decay letter grade": TASK_IDS[12],
    "omr form key score": TASK_IDS[13],
    "bell minutes floor": TASK_IDS[14],
    "sec127 waiver taxable excess": TASK_IDS[15],
    "similarity citation net rate": TASK_IDS[16],
    "sm2 ease interval audit": TASK_IDS[17],
    "state grant credit renewal": TASK_IDS[18],
    "idr pslf loan repay": TASK_IDS[19],
}

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*:\s*(.*)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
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


class CardFault(Exception):
    """A rule-only card fault."""


def _fault(message: str) -> None:
    raise CardFault(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _records(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in text.splitlines():
        line = re.sub(r"^[-*\u2022]\s+", "", raw.strip())
        if not line or ("<" in line or ">" in line):
            continue
        match = LABEL_RE.match(line)
        if match is not None:
            tag = _norm(match.group(1))
            rest = match.group(2).strip()
        else:
            pair = EQ_RE.match(line)
            if pair is None:
                continue
            tag = _norm(pair.group(1))
            rest = pair.group(2).strip()
        parts = [part.strip() for part in rest.split("|") if part.strip()]
        pairs: dict[str, str] = {}
        scalar: str | None = None
        for index, part in enumerate(parts):
            if ";" in part:
                fields = [field.strip() for field in part.split(";") if field.strip()]
                if fields and all(PAIR_RE.match(field) for field in fields):
                    for field in fields:
                        found = PAIR_RE.match(field)
                        if found is not None:
                            pairs[_norm(found.group(1))] = found.group(2).strip()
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
            if index == 0 and scalar is None:
                scalar = part
        out.append({"tag": tag, "pairs": pairs, "scalar": scalar})
    return out


def _record(records: list[dict[str, Any]], tag: str) -> dict[str, Any]:
    for record in records:
        if record["tag"] == tag:
            return record
    _fault("FIX: the copied brief is missing its " + tag.upper() + " line.")


def _pairs(records: list[dict[str, Any]], tag: str) -> dict[str, str]:
    pairs = _record(records, tag)["pairs"]
    if not pairs:
        _fault("FIX: the " + tag.upper() + " line must carry key=value fields.")
    return pairs


def _atoms(records: list[dict[str, Any]], tag: str) -> list[list[str]]:
    text = _record(records, tag)["scalar"] or ""
    chunks = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not chunks:
        _fault("FIX: the " + tag.upper() + " line must carry semicolon-separated rows.")
    return [[item.strip() for item in chunk.split(",")] for chunk in chunks]


def _get(pairs: dict[str, str], key: str) -> str:
    value = pairs.get(key)
    if value is None or not value.strip():
        _fault("FIX: the " + key.upper() + " field must be copied from the brief.")
    return value.strip()


def _dec(text: str) -> Decimal:
    try:
        value = Decimal(text.strip())
    except (InvalidOperation, ValueError):
        _fault("FIX: a copied value is not a number.")
    if not value.is_finite():
        _fault("FIX: a copied value is not a finite number.")
    return value


def _whole(text: str, low: int = 0) -> int:
    if not re.fullmatch(r"-?\d+", text.strip()):
        _fault("FIX: a copied count is not a whole number.")
    number = int(text, 10)
    if number < low:
        _fault("FIX: a copied count is below its allowed floor.")
    return number


def _date(text: str) -> dt.date:
    if not DATE_RE.match(text.strip()):
        _fault("FIX: every date must be written YYYY-MM-DD.")
    try:
        return dt.date.fromisoformat(text.strip())
    except ValueError:
        _fault("FIX: a copied date is not a real calendar date.")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    return format(_q(value, places), "f")


def _split(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _entity(records: list[dict[str, Any]]) -> tuple[str, dt.date]:
    record = _record(records, "entity")
    name = record["scalar"]
    if not name:
        _fault("FIX: the Entity line must carry the entity name.")
    raw = record["pairs"].get("date")
    if not raw:
        _fault("FIX: the Entity line must carry the Date.")
    return name, _date(raw)


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fault("FIX: money amounts must not be negative.")
    return value


def _course(text: str) -> tuple[str, str]:
    parts = text.split(":")
    if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
        _fault("FIX: every prerequisite must be written COURSE:GRADE.")
    return parts[0].strip(), parts[1].strip()


def _grade_rank(text: str) -> tuple[int, Decimal]:
    letter = text.strip().upper()
    if letter not in GRADE_POINTS:
        _fault("FIX: every copied grade must be a standard letter grade.")
    order = list(GRADE_POINTS)
    return len(order) - order.index(letter), GRADE_POINTS[letter]


def _hhmm(text: str) -> int:
    match = HHMM_RE.match(text.strip())
    if match is None:
        _fault("FIX: bell times must be 24-hour HH:MM values.")
    return int(match.group(1), 10) * 60 + int(match.group(2), 10)


# --- independent recomputation ---


def _rows_stipend(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    split = _pairs(records, "split")
    dept_pct = _dec(_get(split, "dept"))
    grant_pct = _dec(_get(split, "grant"))
    resident = _money(_get(split, "res"))
    nonresident = _money(_get(split, "nonres"))
    if dept_pct < 0 or grant_pct < 0 or dept_pct + grant_pct != 100:
        _fault("FIX: the department and grant shares must sum to 100 percent.")
    rows = _atoms(records, "apts")
    ids: list[str] = []
    monthly = Decimal(0)
    waiver = Decimal(0)
    count = 0
    per: list[str] = []
    for row in rows:
        if len(row) != 4:
            _fault("FIX: every appointment row must carry the exact field count.")
        aid, kind, stipend_text, residency = row
        if aid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(aid)
        if kind not in {"RA", "TA", "FEL"}:
            _fault("FIX: every appointment kind must be RA, TA or FEL.")
        stipend = _money(stipend_text)
        monthly += stipend
        if residency == "nonresident":
            waiver += nonresident
            count += 1
        elif residency == "resident":
            waiver += resident
        else:
            _fault("FIX: every appointment residency must be resident or nonresident.")
        per.append(f"{aid}: {_s(stipend)}")
    dept = monthly * dept_pct / 100
    grant = monthly * grant_pct / 100
    return [
        *per,
        f"Monthly: {_s(monthly)}",
        f"Dept: {_s(dept)}",
        f"Grant: {_s(grant)}",
        f"Waiver: {_s(waiver)}",
        f"Nonresident: {count}",
        f"Verdict: {'PASS' if dept + grant == monthly else 'FAIL'}",
    ]


def _rows_prereq(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    req = _pairs(records, "req")
    min_rank, _ = _grade_rank(_get(req, "min"))
    required = _split(_get(req, "all"))
    coreq = _get(req, "coreq")
    if not required:
        _fault("FIX: the prerequisite list must name at least one course.")
    rows = _atoms(records, "cart")
    ids: list[str] = []
    per: list[str] = []
    blocked = 0
    for row in rows:
        if len(row) != 4:
            _fault("FIX: every cart row must carry the exact field count.")
        sid, first, second, seen_coreq = row
        if sid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(sid)
        pairs = [_course(first), _course(second)]
        if len(pairs) != len(required):
            _fault("FIX: every cart row must list one grade per required course.")
        ok = True
        for (course, letter), expected in zip(pairs, required):
            if course != expected:
                _fault("FIX: every cart row must list the required courses in order.")
            if _grade_rank(letter)[0] < min_rank:
                ok = False
        if coreq != "none" and seen_coreq != coreq:
            ok = False
        if not ok:
            blocked += 1
        per.append(f"{sid}: {'pass' if ok else 'block'}")
    return [*per, f"Blocked: {blocked}", f"Verdict: {'FAIL' if blocked else 'PASS'}"]


def _rows_qti(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    spec = _pairs(records, "spec")
    _get(spec, "version")
    max_choices = _whole(_get(spec, "max"))
    outcomes = _whole(_get(spec, "outcomes"))
    rows = _atoms(records, "items")
    seen: list[str] = []
    per: list[str] = []
    duplicates = over = key_off = outcomes_off = 0
    for row in rows:
        if len(row) != 5:
            _fault("FIX: every item row must carry id, type, choices, key and outcomes.")
        item_id, kind, choices_text, key_text, outcomes_text = row
        repeated = item_id in seen
        if repeated:
            duplicates += 1
        else:
            seen.append(item_id)
        if kind not in {"choice", "multi"}:
            _fault("FIX: every item type must be choice or multi.")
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
            per.append(f"{item_id}: {'fail' if bad else 'ok'}")
    verdict = "PASS" if not (duplicates or over or key_off or outcomes_off) else "FAIL"
    return [
        *per,
        f"Items: {len(rows)}",
        f"Dup ids: {duplicates}",
        f"Over max: {over}",
        f"Key off: {key_off}",
        f"Outcomes off: {outcomes_off}",
        f"Verdict: {verdict}",
    ]


def _rows_quarter(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    rules = _pairs(records, "rules")
    factor = _dec(_get(rules, "factor"))
    cap = _dec(_get(rules, "cap"))
    if factor <= 0 or cap <= 0:
        _fault("FIX: the credit factor and grade cap must be positive.")
    rows = _atoms(records, "courses")
    ids: list[str] = []
    per: list[str] = []
    credits = Decimal(0)
    points = Decimal(0)
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every course row must carry the exact field count.")
        cid, credits_text, letter = row
        if cid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(cid)
        raw = _money(credits_text)
        if raw <= 0:
            _fault("FIX: every course must carry positive credits.")
        semester = raw * factor
        awarded = min(_grade_rank(letter)[1], cap)
        credits += semester
        points += semester * awarded
        per.append(f"{cid}: {_s(semester)}")
    gpa = points / credits if credits else Decimal(0)
    return [
        *per,
        f"Credits: {_s(credits)}",
        f"Points: {_s(points)}",
        f"Gpa: {_s(gpa)}",
        f"Verdict: {'PASS' if credits > 0 and gpa <= cap else 'FAIL'}",
    ]


def _rows_r2t4(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    term = _pairs(records, "term")
    start = _date(_get(term, "start"))
    withdrawn = _date(_get(term, "wd"))
    end = _date(_get(term, "end"))
    if not (start <= withdrawn <= end):
        _fault("FIX: the withdrawal date must fall inside the term.")
    parts = _split(_get(term, "break"))
    if len(parts) != 2:
        _fault("FIX: the break field must carry a start and an end date.")
    break_start, break_end = _date(parts[0]), _date(parts[1])
    if break_end < break_start:
        _fault("FIX: the break must end on or after it starts.")
    break_days = (break_end - break_start).days + 1
    total_days = (end - start).days + 1
    excluded = break_days if break_days >= 5 and start <= break_start and break_end <= end else 0
    total_days -= excluded
    completed = (withdrawn - start).days + 1
    overlap_start = max(start, break_start)
    overlap_end = min(withdrawn, break_end)
    if excluded and overlap_end >= overlap_start:
        completed -= (overlap_end - overlap_start).days + 1
    if total_days <= 0 or completed < 0:
        _fault("FIX: the term dates must leave a positive instructional span.")
    percent = _q(Decimal(completed) * 100 / Decimal(total_days))
    rows = _atoms(records, "aid")
    ids: list[str] = []
    aid_total = Decimal(0)
    per: list[str] = []
    for row in rows:
        if len(row) != 2:
            _fault("FIX: every aid row must carry the exact field count.")
        code, amount_text = row
        if code in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(code)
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


def _rows_pool(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    quota_pairs = _pairs(records, "quota")
    quota = {level: _whole(_get(quota_pairs, level)) for level in ("easy", "medium", "hard")}
    rows = _atoms(records, "pool")
    seen: list[str] = []
    shortfalls = 0
    points = Decimal(0)
    per: list[str] = []
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every pool row must carry the exact field count.")
        level, available_text, points_text = row
        if level not in quota:
            _fault("FIX: every pool difficulty must be easy, medium or hard.")
        if level in seen:
            _fault("FIX: every pool difficulty must appear once.")
        seen.append(level)
        available = _whole(available_text)
        if available < quota[level]:
            shortfalls += 1
        points += quota[level] * _money(points_text)
        per.append(f"{level}: {available}")
    if set(seen) != set(quota):
        _fault("FIX: the pool line must cover easy, medium and hard.")
    return [
        *per,
        f"Rows: {len(rows)}",
        f"Shortfalls: {shortfalls}",
        f"Points: {_s(points)}",
        f"Verdict: {'FAIL' if shortfalls else 'PASS'}",
    ]


def _rows_reading(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    plan = _pairs(records, "plan")
    start = _date(_get(plan, "start"))
    days = _whole(_get(plan, "days"), 1)
    exam = _date(_get(plan, "exam"))
    if (exam - start).days != days:
        _fault("FIX: the study days must equal the span from start to exam.")
    rows = _atoms(records, "chapters")
    ids: list[str] = []
    pages = 0
    previous: int | None = None
    per: list[str] = []
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every chapter row must carry the exact field count.")
        cid, first_text, last_text = row
        if cid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(cid)
        first = _whole(first_text)
        last = _whole(last_text)
        if last <= first:
            _fault("FIX: every chapter must end after it starts.")
        if previous is not None and first != previous:
            _fault("FIX: chapter ranges must be contiguous and ascending.")
        previous = last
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


def _rows_visits(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    window_pairs = _pairs(records, "window")
    windows = {visit: _whole(_get(window_pairs, visit)) for visit in ("w4", "w12", "w24")}
    rows = _atoms(records, "visits")
    ids: list[str] = []
    per: list[str] = []
    deviations = 0
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every visit row must carry the exact field count.")
        pid, visit, actual_text = row
        if pid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(pid)
        if visit not in windows:
            _fault("FIX: every visit must be w4, w12 or w24.")
        delta = abs(_whole(actual_text) - VISIT_TARGET[visit])
        ok = delta <= windows[visit]
        if not ok:
            deviations += 1
        per.append(f"{pid}: {'ok' if ok else 'out'}")
    return [*per, f"Deviations: {deviations}", f"Verdict: {'FAIL' if deviations else 'PASS'}"]


def _rows_repeat(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "policy")
    cap = _whole(_get(policy, "cap"))
    rule = _get(policy, "rule")
    if rule not in {"recent", "highest"}:
        _fault("FIX: the forgiveness rule must be recent or highest.")
    rows = _atoms(records, "tries")
    groups: dict[str, list[tuple[int, Decimal, Decimal]]] = {}
    for row in rows:
        if len(row) != 4:
            _fault("FIX: every attempt row must carry the exact field count.")
        course, credits_text, points_text, attempt_text = row
        credits = _money(credits_text)
        if credits <= 0:
            _fault("FIX: every attempt must carry positive credits.")
        attempt = _whole(attempt_text, 1)
        entries = groups.setdefault(course, [])
        if any(item[0] == attempt for item in entries):
            _fault("FIX: attempt numbers must be unique per course.")
        entries.append((attempt, credits, _dec(points_text)))
    requested = Decimal(0)
    counted_credits = Decimal(0)
    counted_points = Decimal(0)
    per: list[str] = []
    for course, entries in groups.items():
        keep = max(entries, key=lambda item: item[0]) if rule == "recent" else max(entries, key=lambda item: item[2])
        requested += sum(item[1] for item in entries if item is not keep)
        counted_credits += keep[1]
        counted_points += keep[2] * keep[1]
        per.append(f"{course}: {_s(keep[2])}")
    allowed = Decimal(cap)
    used = Decimal(0)
    for course, entries in groups.items():
        keep = max(entries, key=lambda item: item[0]) if rule == "recent" else max(entries, key=lambda item: item[2])
        for item in sorted(entries, key=lambda entry: entry[0], reverse=True):
            if item is keep:
                continue
            if used + item[1] <= allowed:
                used += item[1]
            else:
                counted_credits += item[1]
                counted_points += item[2] * item[1]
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


def _rows_dmp(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    plan = _pairs(records, "retain")
    years = _whole(_get(plan, "years"), 1)
    _whole(_get(plan, "embargo"))
    fair = {item.lower() for item in _split(_get(plan, "fair"))}
    if not fair:
        _fault("FIX: the fair repository list must name at least one repository.")
    rows = _atoms(records, "sets")
    ids: list[str] = []
    problems = 0
    per: list[str] = []
    for row in rows:
        if len(row) != 5:
            _fault("FIX: every dataset row must carry the exact field count.")
        dataset, repo, pid, years_text, embargo_text = row
        if dataset in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(dataset)
        kept = _whole(years_text)
        hold = _whole(embargo_text)
        issues = []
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
    return [*per, f"Fail: {problems}", f"Verdict: {'FAIL' if problems else 'PASS'}"]


def _rows_rubric(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
            _fault("FIX: every rubric row must carry the criterion and one point per level.")
        if row[0] in seen:
            _fault("FIX: every rubric criterion must be unique.")
        seen.append(row[0])
        points = [_whole(item) for item in row[1:]]
        if any(points[index] <= points[index + 1] for index in range(len(points) - 1)):
            breaks += 1
        max_sum += points[0]
        per.append(f"{row[0]}: {points[0]}")
    return [
        *per,
        f"Rows: {len(rows)}",
        f"Breaks: {breaks}",
        f"Max: {max_sum}",
        f"Total: {total}",
        f"Verdict: {'PASS' if breaks == 0 and max_sum == total else 'FAIL'}",
    ]


def _rows_sap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    pace_limit = _dec(_get(limits, "pace"))
    gpa_limit = _dec(_get(limits, "gpa"))
    program = _whole(_get(limits, "program"), 1)
    rows = _atoms(records, "terms")
    ids: list[str] = []
    attempted = earned = 0
    weighted = Decimal(0)
    per: list[str] = []
    for row in rows:
        if len(row) != 4:
            _fault("FIX: every term row must carry the exact field count.")
        term, attempted_text, earned_text, gpa_text = row
        if term in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(term)
        tried = _whole(attempted_text)
        got = _whole(earned_text)
        if got > tried:
            _fault("FIX: earned credits cannot exceed attempted credits.")
        attempted += tried
        earned += got
        weighted += Decimal(tried) * _dec(gpa_text)
        per.append(f"{term}: {got}")
    if attempted <= 0:
        _fault("FIX: the terms must attempt at least one credit.")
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


def _rows_sbg(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    policy = _pairs(records, "grade")
    decay = _dec(_get(policy, "decay"))
    minimum = _dec(_get(policy, "min"))
    cuts = [_dec(item) for item in _split(_get(policy, "cut"))]
    if len(cuts) != 3 or decay <= 0 or decay >= 1:
        _fault("FIX: the decay must be between zero and one and three cutoffs are required.")
    rows = _atoms(records, "scores")
    seen: list[str] = []
    means: list[Decimal] = []
    per: list[str] = []
    for row in rows:
        if len(row) < 3:
            _fault("FIX: every standard row needs an id and at least two scores.")
        if row[0] in seen:
            _fault("FIX: every standard must be unique.")
        seen.append(row[0])
        weight = Decimal(1)
        total = Decimal(0)
        divisor = Decimal(0)
        for score in reversed([_dec(item) for item in row[1:]]):
            total += score * weight
            divisor += weight
            weight *= decay
        mean = total / divisor
        means.append(mean)
        per.append(f"{row[0]}: {_s(mean)}")
    average = sum(means) / len(means)
    letter = "A" if average >= cuts[0] else "B" if average >= cuts[1] else "C" if average >= cuts[2] else "F"
    return [
        *per,
        f"Avg: {_s(average)}",
        f"Grade: {letter}",
        f"Verdict: {'PASS' if average >= minimum else 'FAIL'}",
    ]


def _rows_omr(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    key_pairs = _pairs(records, "keys")
    keys = {"a": _get(key_pairs, "a").upper(), "b": _get(key_pairs, "b").upper()}
    rows = _atoms(records, "sheets")
    ids: list[str] = []
    per: list[str] = []
    unanswered = 0
    percentages: list[Decimal] = []
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every sheet row must carry the exact field count.")
        sid, form, answers = row
        if sid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(sid)
        version = form.strip().lower()
        if version not in keys:
            _fault("FIX: every sheet form must be A or B.")
        key = keys[version]
        if len(answers) != len(key):
            _fault("FIX: every sheet answers string must match the key length.")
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
    return [*per, f"Unanswered: {unanswered}", f"Avg: {_s(average)}", f"Verdict: {'PASS' if ok else 'FAIL'}"]


def _rows_bell(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bell = _pairs(records, "bell")
    start = _hhmm(_get(bell, "start"))
    end = _hhmm(_get(bell, "end"))
    net = end - start - _whole(_get(bell, "lunch")) - _whole(_get(bell, "pass")) * (_whole(_get(bell, "periods"), 1) - 1)
    days = _whole(_get(bell, "days"), 1)
    floor = _whole(_get(bell, "floor"))
    if net <= 0:
        _fault("FIX: the bell schedule must leave positive instructional minutes.")
    closures = 0
    for row in _atoms(records, "cal"):
        if len(row) != 2:
            _fault("FIX: every calendar row must carry a date and a status.")
        _date(row[0])
        if row[1] not in {"normal", "snow", "pd"}:
            _fault("FIX: every calendar status must be normal, snow or pd.")
        if row[1] != "normal":
            closures += 1
    instructional = days - closures
    if instructional < 0:
        _fault("FIX: closures cannot exceed the scheduled school days.")
    annual = net * instructional
    return [
        f"Net: {net}",
        f"Closures: {closures}",
        f"Days: {instructional}",
        f"Annual: {annual}",
        f"Floor: {floor}",
        f"Verdict: {'PASS' if annual >= floor else 'FAIL'}",
    ]


def _rows_sec127(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    exclusion = _money(_get(_pairs(records, "limit"), "exclusion"))
    rows = _atoms(records, "benefits")
    ids: list[str] = []
    per: list[str] = []
    total = 0
    for row in rows:
        if len(row) != 2:
            _fault("FIX: every benefit row must carry the exact field count.")
        employee, amount_text = row
        if employee in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(employee)
        taxable = _money(amount_text) - exclusion
        cents = int(_q((taxable if taxable > 0 else Decimal(0)) * 100, 0))
        total += cents
        per.append(f"{employee}: {cents}")
    return [*per, f"Taxable: {total}", "Verdict: PASS"]


def _rows_similarity(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    share = _pairs(records, "share")
    cap = _dec(_get(share, "cap"))
    words = _whole(_get(share, "words"), 1)
    rows = _atoms(records, "matches")
    ids: list[str] = []
    raw = excluded = 0
    per: list[str] = []
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every match row must carry the exact field count.")
        mid, matched_text, excluded_text = row
        if mid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(mid)
        matched = _whole(matched_text)
        removed = _whole(excluded_text)
        if removed > matched:
            _fault("FIX: excluded words cannot exceed matched words.")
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


def _rows_sm2(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    card = _pairs(records, "card")
    ease = _dec(_get(card, "ease"))
    interval = _whole(_get(card, "interval"), 1)
    reps = _whole(_get(card, "reps"))
    if ease < Decimal("1.3"):
        _fault("FIX: the starting ease factor must be at least 1.30.")
    lapses = 0
    last = as_of
    for row in _atoms(records, "reviews"):
        if len(row) != 2:
            _fault("FIX: every review row must carry a date and a rating.")
        last = _date(row[0])
        rating = _whole(row[1])
        if rating > 5:
            _fault("FIX: every review rating must be zero through five.")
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
            interval = max(1, int(_q(Decimal(interval) * ease, 0)))
    due = last + dt.timedelta(days=interval)
    return [
        f"Ease: {_s(ease)}",
        f"Interval: {interval}",
        f"Due: {due.isoformat()}",
        f"Lapses: {lapses}",
        f"Verdict: {'PASS' if ease >= Decimal('1.3') and interval >= 1 else 'FAIL'}",
    ]


def _rows_grant(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    award = _pairs(records, "award")
    credits = _whole(_get(award, "credits"), 1)
    gpa = _dec(_get(award, "gpa"))
    residency = _get(award, "resid").lower()
    if residency not in {"yes", "no"}:
        _fault("FIX: the residency requirement must be yes or no.")
    rows = _atoms(records, "recips")
    ids: list[str] = []
    per: list[str] = []
    renewed = 0
    for row in rows:
        if len(row) != 4:
            _fault("FIX: every recipient row must carry the exact field count.")
        rid, credits_text, gpa_text, resid = row
        if rid in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(rid)
        if resid not in {"yes", "no"}:
            _fault("FIX: every recipient residency must be yes or no.")
        ok = _whole(credits_text) >= credits and _dec(gpa_text) >= gpa
        if residency == "yes":
            ok = ok and resid == "yes"
        if ok:
            renewed += 1
        per.append(f"{rid}: {'renew' if ok else 'deny'}")
    denied = len(rows) - renewed
    return [*per, f"Renewed: {renewed}", f"Denied: {denied}", f"Verdict: {'PASS' if denied == 0 else 'FAIL'}"]


def _rows_loan(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    loan = _pairs(records, "loan")
    balance = _money(_get(loan, "balance"))
    agi = _money(_get(loan, "agi"))
    fpl = _money(_get(loan, "fpl"))
    rate = _dec(_get(loan, "rate"))
    if balance <= 0 or fpl <= 0 or rate < 0:
        _fault("FIX: the loan balance, poverty line and rate must be valid.")
    rows = _atoms(records, "tranches")
    ids: list[str] = []
    total = Decimal(0)
    weighted = Decimal(0)
    per: list[str] = []
    for row in rows:
        if len(row) != 3:
            _fault("FIX: every tranche row must carry the exact field count.")
        tranche, amount_text, rate_text = row
        if tranche in ids:
            _fault("FIX: every record identifier must be unique.")
        ids.append(tranche)
        amount = _money(amount_text)
        tranche_rate = _dec(rate_text)
        if amount <= 0 or tranche_rate < 0:
            _fault("FIX: every tranche amount and rate must be valid.")
        total += amount
        weighted += amount * tranche_rate
        per.append(f"{tranche}: {_s(amount)}")
    if total != balance:
        _fault("FIX: the tranche balances must sum to the loan balance.")
    blended = weighted / total
    idr = (agi - fpl * Decimal("2.25")) * Decimal("0.10") / 12
    idr = _q(idr if idr > 0 else Decimal(0))
    monthly_rate = blended / 1200
    if monthly_rate == 0:
        standard = balance / 120
    else:
        factor = (Decimal(1) + monthly_rate) ** 120
        standard = balance * monthly_rate * factor / (factor - 1)
    standard = _q(standard)
    pslf = _q(idr * 120)
    return [
        *per,
        f"Balance: {_s(balance)}",
        f"Rate: {_s(blended)}",
        f"Idr: {_s(idr)}",
        f"Std: {_s(standard)}",
        f"Pslf: {_s(pslf)}",
        f"Verdict: {'PASS' if idr < standard else 'FAIL'}",
    ]


ROWS: dict[str, Any] = {
    TASK_IDS[0]: _rows_stipend,
    TASK_IDS[1]: _rows_prereq,
    TASK_IDS[2]: _rows_qti,
    TASK_IDS[3]: _rows_quarter,
    TASK_IDS[4]: _rows_r2t4,
    TASK_IDS[5]: _rows_pool,
    TASK_IDS[6]: _rows_reading,
    TASK_IDS[7]: _rows_visits,
    TASK_IDS[8]: _rows_repeat,
    TASK_IDS[9]: _rows_dmp,
    TASK_IDS[10]: _rows_rubric,
    TASK_IDS[11]: _rows_sap,
    TASK_IDS[12]: _rows_sbg,
    TASK_IDS[13]: _rows_omr,
    TASK_IDS[14]: _rows_bell,
    TASK_IDS[15]: _rows_sec127,
    TASK_IDS[16]: _rows_similarity,
    TASK_IDS[17]: _rows_sm2,
    TASK_IDS[18]: _rows_grant,
    TASK_IDS[19]: _rows_loan,
}


def cue_task(text: str) -> str:
    records = _records(text)
    for record in records:
        if record["tag"] == "task":
            cue = record["scalar"] or next(iter(record["pairs"].values()), "")
            task = CUES.get(_norm(cue).replace("_", " "))
            if task is not None:
                return task
    _fault("FIX: the first copied line must carry a known Task cue.")


def expected_rows(text: str) -> tuple[str, list[str]]:
    records = _records(text)
    task = cue_task(text)
    entity, as_of = _entity(records)
    lines = [f"Entity: {entity}", f"Date: {as_of.isoformat()}", *ROWS[task](records, as_of)]
    digest = hashlib.sha256(
        json.dumps({"task_id": task, "lines": lines}, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    lines.append(f"Proof: {digest}")
    return task, lines


def _parse_output(output: str) -> tuple[str, dict[str, str]]:
    if not output.strip():
        _fault("FIX: the output is empty; print the whole card again.")
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        _fault("FIX: the output must be one JSON object.")
    if not isinstance(card, dict):
        _fault("FIX: the output must be one JSON object.")
    if set(card) != {"task_id", "lines"}:
        _fault("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or task_id not in ROWS:
        _fault("FIX: task_id must be one of the twenty listed task IDs.")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, str) for line in lines):
        _fault("FIX: lines must be a non-empty array of strings.")
    if len(lines) < 2 or len(lines) > 16:
        _fault("FIX: lines must hold between 2 and 16 rows.")
    rows: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line.strip())
        if match is None:
            _fault("FIX: every output row must be written Label: value.")
        label = _norm(match.group(1))
        if label in rows:
            _fault("FIX: every output row label must appear once.")
        rows[label] = match.group(2).strip()
    if "entity" not in rows or "date" not in rows:
        _fault("FIX: copy the Entity line and the Date row from the brief.")
    return task_id, rows


def check_runtime(text: str, output: str) -> list[str]:
    try:
        task, lines = expected_rows(text)
    except CardFault as exc:
        return [str(exc)]
    try:
        task_id, rows = _parse_output(output)
    except CardFault as exc:
        return [str(exc)]
    if task_id != task:
        return ["FIX: task_id does not match the Task cue."]
    entity, as_of = _entity(_records(text))
    if rows.get("entity") != entity:
        return ["FIX: the Entity row does not copy the brief entity."]
    if rows.get("date") != as_of.isoformat():
        return ["FIX: the Date row does not copy the brief date."]
    expected: dict[str, str] = {}
    for line in lines:
        match = LABEL_RE.match(line)
        if match is not None:
            expected[_norm(match.group(1))] = match.group(2).strip()
    if set(rows) != set(expected):
        return ["FIX: the result rows do not match the brief's recomputed rule."]
    for label, value in expected.items():
        if rows[label] != value:
            return ["FIX: the " + label + " row does not tie out to the brief."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or set(expected) != {"task_id", "lines"}:
        return ["FAIL: the case expected card is missing or malformed."]
    if not isinstance(expected.get("lines"), list):
        return ["FAIL: the case expected card has no lines array."]
    try:
        card = json.loads(output)
    except json.JSONDecodeError:
        return ["FAIL: the output is not a JSON object."]
    if card.get("task_id") != expected.get("task_id"):
        return ["FAIL: task_id does not match the expected card."]
    if list(card.get("lines") or []) != list(expected["lines"]):
        return ["FAIL: the output rows do not match the expected card."]
    rows = {_norm(match.group(1)): match.group(2).strip() for line in expected["lines"] if (match := LABEL_RE.match(line)) is not None}
    task, recomputed = expected_rows(str(case.get("input", "")))
    if task != expected.get("task_id") or recomputed != expected["lines"]:
        return ["FAIL: the expected card does not tie out to the brief."]
    return GRADERS[task](rows, _records(str(case.get("input", ""))), _entity(_records(str(case.get("input", ""))))[1])


def _d(rows: dict[str, str], key: str) -> Decimal:
    return Decimal(rows[key])


def _grade_stipend(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if _d(rows, "dept") + _d(rows, "grant") != _d(rows, "monthly"):
        return ["FAIL: department and grant shares do not tie to the monthly stipend."]
    if _d(rows, "waiver") < 0 or int(rows["nonresident"]) < 0:
        return ["FAIL: the waiver allocation is negative."]
    return []


def _grade_prereq(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    blocked = sum(1 for key, value in rows.items() if value == "block")
    if blocked != int(rows["blocked"]):
        return ["FAIL: the blocked count does not match the blocked rows."]
    if rows["verdict"] != ("FAIL" if blocked else "PASS"):
        return ["FAIL: the verdict does not follow the blocked count."]
    return []


def _grade_qti(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bad = sum(int(rows[key]) for key in ("dup_ids", "over_max", "key_off", "outcomes_off"))
    if rows["verdict"] != ("FAIL" if bad else "PASS"):
        return ["FAIL: the verdict does not follow the QTI defect counts."]
    return []


def _grade_quarter(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    credits, points, gpa = _d(rows, "credits"), _d(rows, "points"), _d(rows, "gpa")
    if credits <= 0 or abs(points - credits * gpa) > Decimal("0.06"):
        return ["FAIL: quality points do not tie to credits times GPA."]
    return []


def _grade_r2t4(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if _d(rows, "school") + _d(rows, "student") != _d(rows, "return"):
        return ["FAIL: school and student returns do not sum to the total return."]
    if _d(rows, "return") > _d(rows, "total"):
        return ["FAIL: the return exceeds the disbursed aid."]
    if rows["verdict"] == "PASS" and _d(rows, "return") != 0:
        return ["FAIL: a PASS verdict must return zero aid."]
    return []


def _grade_pool(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    quota_pairs = _pairs(records, "quota")
    pool_points = {row[0]: _money(row[2]) for row in _atoms(records, "pool")}
    points = sum(Decimal(_whole(_get(quota_pairs, level))) * pool_points[level] for level in ("easy", "medium", "hard"))
    if _d(rows, "points") != _q(points):
        return ["FAIL: the maximum point sum does not follow the quotas."]
    if rows["verdict"] != ("FAIL" if int(rows["shortfalls"]) else "PASS"):
        return ["FAIL: the verdict does not follow the shortfalls."]
    return []


def _grade_reading(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    pages, days = int(rows["pages"]), int(rows["days"])
    if int(rows["min"]) * days > pages or int(rows["max"]) * days < pages:
        return ["FAIL: the daily quota does not cover the page total."]
    return []


def _grade_visits(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    out = sum(1 for key, value in rows.items() if value == "out")
    if out != int(rows["deviations"]):
        return ["FAIL: the deviation count does not match the out rows."]
    return []


def _grade_repeat(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if _d(rows, "credits") <= 0 or _d(rows, "points") <= 0:
        return ["FAIL: the counted attempts must carry positive credits and points."]
    if rows["capped"] == "yes" and rows["verdict"] != "FAIL":
        return ["FAIL: a capped forgiveness must fail the policy."]
    return []


def _grade_dmp(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bad = sum(
        1
        for key, value in rows.items()
        if key not in {"entity", "date", "proof", "fail", "verdict"} and value != "ok"
    )
    if bad != int(rows["fail"]):
        return ["FAIL: the failure count does not match the dataset rows."]
    return []


def _grade_rubric(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if int(rows["max"]) != int(rows["total"]) and rows["verdict"] == "PASS":
        return ["FAIL: a PASS rubric must sum to its stated total."]
    return []


def _grade_sap(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    attempted, earned = int(rows["attempted"]), int(rows["earned"])
    if earned > attempted:
        return ["FAIL: earned credits exceed attempted credits."]
    limits = _pairs(records, "limits")
    if rows["status"] == "PASS" and (_d(rows, "pace") < _dec(_get(limits, "pace")) or _d(rows, "gpa") < _dec(_get(limits, "gpa"))):
        return ["FAIL: a PASS SAP status must clear both standards."]
    return []


def _grade_sbg(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if rows["grade"] not in {"A", "B", "C", "F"}:
        return ["FAIL: the final letter must be A, B, C or F."]
    return []


def _grade_omr(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    percents = [_d(rows, key) for key in rows if key not in {"entity", "date", "proof", "unanswered", "avg", "verdict"}]
    if any(value < 0 or value > 100 for value in percents):
        return ["FAIL: every scored percentage must sit between 0 and 100."]
    if rows["verdict"] == "PASS" and int(rows["unanswered"]) != 0:
        return ["FAIL: a PASS OMR sheet set must have no unanswered items."]
    return []


def _grade_bell(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if int(rows["annual"]) != int(rows["net"]) * int(rows["days"]):
        return ["FAIL: annual minutes do not equal net minutes times days."]
    return []


def _grade_sec127(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    taxable = sum(int(value) for key, value in rows.items() if key not in {"entity", "date", "proof", "taxable", "verdict"})
    if taxable != int(rows["taxable"]):
        return ["FAIL: the taxable total does not sum the employee rows."]
    return []


def _grade_similarity(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    net = _d(rows, "net")
    if net < 0 or net > 100:
        return ["FAIL: the net similarity must sit between 0 and 100."]
    if rows["verdict"] != ("PASS" if net <= _d(rows, "cap") else "FAIL"):
        return ["FAIL: the verdict does not follow the policy cap."]
    return []


def _grade_sm2(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if _d(rows, "ease") < Decimal("1.30"):
        return ["FAIL: the SM-2 ease factor breached its 1.30 floor."]
    if int(rows["interval"]) < 1:
        return ["FAIL: the next interval must be at least one day."]
    return []


def _grade_grant(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    renewed = sum(1 for key, value in rows.items() if value == "renew")
    if renewed != int(rows["renewed"]):
        return ["FAIL: the renewed count does not match the renew rows."]
    return []


def _grade_loan(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    if _d(rows, "idr") > _d(rows, "std"):
        return ["FAIL: the income-driven payment must not exceed the standard plan."]
    if _d(rows, "pslf") != _q(_d(rows, "idr") * 120):
        return ["FAIL: the PSLF nominal total must equal 120 monthly payments."]
    return []


GRADERS: dict[str, Any] = {
    TASK_IDS[0]: _grade_stipend,
    TASK_IDS[1]: _grade_prereq,
    TASK_IDS[2]: _grade_qti,
    TASK_IDS[3]: _grade_quarter,
    TASK_IDS[4]: _grade_r2t4,
    TASK_IDS[5]: _grade_pool,
    TASK_IDS[6]: _grade_reading,
    TASK_IDS[7]: _grade_visits,
    TASK_IDS[8]: _grade_repeat,
    TASK_IDS[9]: _grade_dmp,
    TASK_IDS[10]: _grade_rubric,
    TASK_IDS[11]: _grade_sap,
    TASK_IDS[12]: _grade_sbg,
    TASK_IDS[13]: _grade_omr,
    TASK_IDS[14]: _grade_bell,
    TASK_IDS[15]: _grade_sec127,
    TASK_IDS[16]: _grade_similarity,
    TASK_IDS[17]: _grade_sm2,
    TASK_IDS[18]: _grade_grant,
    TASK_IDS[19]: _grade_loan,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: the checker could not read the case or the output file.")
        return 1
    try:
        if phase == "runtime":
            issues = check_runtime(str(case.get("input", "")), output)
        else:
            issues = check_grade(case, output)
    except CardFault as exc:
        issues = [str(exc)]
    except Exception:
        print("FIX: the checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
