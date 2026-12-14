#!/usr/bin/env python3
"""Deterministic renderer for the benefits-plan-compare Project 90 skill.

The model reads one short labeled brief, chooses one of twenty task ids from the
cue table, and copies the brief into a flat JSON card with task_id and lines.
This renderer parses the copied lines tolerantly, proves the card signature
matches the claimed task, dispatches to one of twenty dedicated solvers, applies
exact Decimal arithmetic with ROUND_HALF_UP, and prints one canonical compact
JSON result. A bad card exits 1 with a rule-only FIX line.

The twenty solvers cover health plan worst-case cost, CAM utility splits,
marginal commission, contractor bid normalization, board minutes quorum,
sub-processor tables, DSAR deadlines, HOA rule cards, certificate of insurance
checks, interview rubric matrices, job description compliance, lease notice
windows, maintenance dispatch, MLS normalization, MSA liability terms, offer
letter parity, onboarding dates, org chart validation, patent deadlines, and
escrow analysis.
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "benefits-plan-compare",
    "cam-utility-split",
    "commission-tier-reconcile",
    "contractor-bid-compare",
    "corporate-minutes-format",
    "dpa-subprocessor-table",
    "gdpr-dsar-checklist",
    "hoa-bylaw-rule-card",
    "insurance-coi-verify",
    "interview-rubric-matrix",
    "jd-compliance-checklist",
    "lease-renewal-notice-calc",
    "maintenance-ticket-route",
    "mls-listing-normalize",
    "msa-liability-cap-extract",
    "offer-letter-field-check",
    "onboarding-day-plan",
    "org-chart-cycle-check",
    "patent-deadline-calc",
    "property-tax-escrow-check",
)

HEADER_KEYS = {"entity", "as_of", "records"}
IGNORE_KEYS = {"task", "task_id", "task id"}
MONEY_RE = re.compile(r"^\d+(?:\.\d{1,2})?$")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
INT_RE = re.compile(r"^\d+$")
TEXT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .&'()/_-]*$")
TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _.-]*?)\s*[:=]\s*(.+)$")
TRADES = ("plumbing", "hvac", "electrical", "appliance", "pest")
LOCATIONS = ("onsite", "hybrid", "remote")
OWNERS = ("IT", "HR", "Manager")


class CardError(ValueError):
    """A copied card the renderer cannot accept."""


def _fail(message: str) -> None:
    raise CardError("FIX: " + message)


def _norm(text: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "_", text.strip().lower())
    return out.strip("_")


def _money(text: str, where: str) -> int:
    raw = (text or "").strip().replace(",", "").replace("$", "")
    if MONEY_RE.fullmatch(raw) is None:
        _fail(where + " needs a plain amount with at most two decimals.")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        _fail(where + " needs a plain amount.")
    if not value.is_finite():
        _fail(where + " needs a finite amount.")
    return int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))


def _whole(text: str, where: str, low: int = 0, high: int | None = None) -> int:
    raw = (text or "").strip().replace(",", "")
    if INT_RE.fullmatch(raw) is None:
        _fail(where + " needs a whole number.")
    value = int(raw)
    if value < low or (high is not None and value > high):
        _fail(where + " is outside the allowed range.")
    return value


def _pct(text: str, where: str) -> Decimal:
    raw = (text or "").strip()
    if raw.endswith("%"):
        raw = raw[:-1].strip()
    if NUM_RE.fullmatch(raw) is None:
        _fail(where + " needs a plain percentage.")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        _fail(where + " needs a plain percentage.")
    if not value.is_finite() or value < 0 or value > 100:
        _fail(where + " must be a percentage from 0 to 100.")
    return value


def _pct_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _qc(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def _date(text: str, where: str) -> datetime.date:
    raw = (text or "").strip()
    try:
        value = datetime.date.fromisoformat(raw)
    except ValueError:
        _fail(where + " needs an ISO date like 2026-03-01.")
    return value


def _text(text: str, where: str) -> str:
    raw = (text or "").strip()
    if not raw or any(ord(ch) > 127 for ch in raw) or TEXT_RE.fullmatch(raw) is None:
        _fail(where + " needs a plain ASCII name.")
    return raw


def _token(text: str, where: str) -> str:
    raw = (text or "").strip()
    if not raw or any(ord(ch) > 127 for ch in raw) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", raw) is None:
        _fail(where + " needs one plain token.")
    return raw


def _fields(value: str, where: str, names: tuple[str, ...]) -> dict[str, str]:
    got: dict[str, str] = {}
    for part in value.split("|"):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            _fail(where + " uses key=value fields.")
        key, text = part.split("=", 1)
        key = _norm(key)
        if key not in names:
            _fail(where + " carries a field this task does not use.")
        if key in got:
            _fail(where + " repeats a field.")
        got[key] = text.strip()
    for key in names:
        if key not in got or not got[key]:
            _fail(where + " is missing a field.")
    return got


def _parse_card(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        _fail("reply must hold one complete JSON object.")
    try:
        card = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        _fail("reply must hold valid JSON.")
    if not isinstance(card, dict):
        _fail("reply must hold one JSON object.")
    return card


def _resolve_task(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        _fail("task_id must be one of the twenty supported ids.")
    norm = raw.strip().lower().replace("_", "-")
    for task_id in TASK_IDS:
        if norm == task_id:
            return task_id
    _fail("task_id must be one of the twenty supported ids.")


def _split_lines(card: dict[str, Any]) -> list[str]:
    raw = card.get("lines")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        _fail("lines must be a JSON array of copied card lines.")
    lines: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            _fail("every lines entry must be text.")
        for part in item.splitlines():
            part = part.strip()
            if part[:2] in {"- ", "* "}:
                part = part[2:].strip()
            if part:
                lines.append(part)
    if not lines:
        _fail("lines must hold at least one copied card line.")
    return lines


def _parse_items(lines: list[str]) -> list[tuple[str, str, str]]:
    items: list[tuple[str, str, str]] = []
    for line in lines:
        colon = line.find(":")
        equals = line.find("=")
        cuts = [pos for pos in (colon, equals) if pos > 0]
        if not cuts:
            continue
        cut = min(cuts)
        label = line[:cut].strip()
        value = line[cut + 1 :].strip()
        if not label or not value:
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9 _.-]*", label) is None:
            _fail("every copied data line needs a plain label before the colon.")
        key = _norm(label)
        if key in IGNORE_KEYS:
            continue
        items.append((key, label, value))
    if not items:
        _fail("lines must hold at least one copied data line with a label and a value.")
    return items


def _signature(keys: set[str]) -> str | None:
    def has(prefix: str) -> bool:
        return any(key.startswith(prefix) for key in keys)

    if has("plan_"):
        return "benefits-plan-compare"
    if has("unit_") and "bill" in keys:
        return "cam-utility-split"
    if has("tier_") and has("rep_"):
        return "commission-tier-reconcile"
    if has("bid_"):
        return "contractor-bid-compare"
    if "meeting" in keys and has("motion_"):
        return "corporate-minutes-format"
    if has("processor_"):
        return "dpa-subprocessor-table"
    if "request" in keys and has("system_"):
        return "gdpr-dsar-checklist"
    if {"pets", "parking", "rental"} <= keys:
        return "hoa-bylaw-rule-card"
    if has("policy_"):
        return "insurance-coi-verify"
    if has("note_") and {"rubric", "panel"} <= keys:
        return "interview-rubric-matrix"
    if has("draft_"):
        return "jd-compliance-checklist"
    if has("lease_"):
        return "lease-renewal-notice-calc"
    if has("ticket_"):
        return "maintenance-ticket-route"
    if has("listing_"):
        return "mls-listing-normalize"
    if has("msa_"):
        return "msa-liability-cap-extract"
    if {"approved", "letter"} <= keys:
        return "offer-letter-field-check"
    if has("hire_") and has("task_"):
        return "onboarding-day-plan"
    if has("emp_"):
        return "org-chart-cycle-check"
    if has("filing_"):
        return "patent-deadline-calc"
    if has("escrow_"):
        return "property-tax-escrow-check"
    return None


def _header(items: list[tuple[str, str, str]], key: str) -> str:
    values = [value for item_key, _, value in items if item_key == key]
    if len(values) != 1:
        _fail("the card must copy exactly one " + key + " line.")
    return values[0]


def _only(items: list[tuple[str, str, str]], prefixes: tuple[str, ...]) -> None:
    for key, _, _ in items:
        if key in HEADER_KEYS:
            continue
        if not any(key.startswith(prefix) for prefix in prefixes):
            _fail("a copied line carries a label this task does not use.")


def _rows_of(items: list[tuple[str, str, str]], prefixes: tuple[str, ...]) -> list[tuple[str, str, str]]:
    rows = [item for item in items if item[0] not in HEADER_KEYS and any(item[0].startswith(prefix) for prefix in prefixes)]
    if not rows:
        _fail("the card must copy at least one data row.")
    return rows


def _echo(items: list[tuple[str, str, str]]) -> list[str]:
    tokens: list[str] = []
    for key, _, value in items:
        if key in HEADER_KEYS:
            continue
        tokens.extend(NUM_RE.findall(value))
    return tokens


def _add_months(start: datetime.date, months: int) -> datetime.date:
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def _add_business_days(start: datetime.date, days: int) -> datetime.date:
    current = start
    while current.weekday() >= 5:
        current = current + datetime.timedelta(days=1)
    added = 0
    while added < days:
        current = current + datetime.timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def _solve_benefits(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("plan_",))
    rows: list[dict[str, Any]] = []
    for _, label, value in _rows_of(items, ("plan_",)):
        fields = _fields(value, "a plan line", ("premium", "deductible", "oop", "hsa"))
        premium = _money(fields["premium"], "a monthly premium")
        deductible = _money(fields["deductible"], "a deductible")
        oop = _money(fields["oop"], "an out-of-pocket maximum")
        hsa = _money(fields["hsa"], "an HSA contribution")
        if hsa > oop:
            _fail("an employer HSA contribution must not exceed the out-of-pocket maximum.")
        annual = premium * 12
        rows.append(
            {
                "id": label,
                "premium_cents": premium,
                "annual_premium_cents": annual,
                "deductible_cents": deductible,
                "oop_max_cents": oop,
                "hsa_cents": hsa,
                "worst_case_cents": annual + oop - hsa,
            }
        )
    best = min(rows, key=lambda row: (row["worst_case_cents"], row["id"]))
    return {
        "rows": rows,
        "best_plan": best["id"],
        "best_worst_cents": best["worst_case_cents"],
        "spread_cents": max(row["worst_case_cents"] for row in rows) - best["worst_case_cents"],
    }


def _solve_cam(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("unit_", "bill"))
    bill = _fields(_header(items, "bill"), "the bill line", ("total", "basis"))
    basis = bill["basis"].strip().lower()
    if basis not in {"sqft", "headcount"}:
        _fail("the bill basis must be sqft or headcount.")
    total = _money(bill["total"], "the bill total")
    weights: list[tuple[str, int]] = []
    for _, label, value in _rows_of(items, ("unit_",)):
        fields = _fields(value, "a unit line", ("sqft", "head"))
        weight = _whole(fields["sqft"], "a unit square footage", 1) if basis == "sqft" else _whole(fields["head"], "a unit headcount", 1)
        weights.append((label, weight))
    denominator = sum(weight for _, weight in weights)
    if denominator <= 0:
        _fail("the unit weights must add up above zero.")
    floors = []
    fractions = []
    for _, weight in weights:
        numerator = total * weight
        floors.append(numerator // denominator)
        fractions.append(numerator % denominator)
    remainder = total - sum(floors)
    order = sorted(range(len(weights)), key=lambda index: (-fractions[index], index))
    for index in order[:remainder]:
        floors[index] += 1
    rows = [
        {"id": weights[index][0], "weight": weights[index][1], "share_cents": floors[index]}
        for index in range(len(weights))
    ]
    largest = max(rows, key=lambda row: (row["share_cents"], row["id"]))
    return {
        "rows": rows,
        "basis": basis,
        "bill_total_cents": total,
        "sum_shares_cents": sum(row["share_cents"] for row in rows),
        "largest_share_id": largest["id"],
    }


def _solve_commission(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("tier_", "rep_"))
    tiers: list[tuple[int, Decimal]] = []
    for _, _, value in _rows_of(items, ("tier_",)):
        fields = _fields(value, "a tier line", ("upto", "rate"))
        tiers.append((_money(fields["upto"], "a tier ceiling"), _pct(fields["rate"], "a tier rate")))
    tiers.sort(key=lambda pair: pair[0])
    if len({pair[0] for pair in tiers}) != len(tiers) or not tiers:
        _fail("the tier ceilings must be distinct.")
    top = tiers[-1][0]
    rows = []
    for _, label, value in _rows_of(items, ("rep_",)):
        fields = _fields(value, "a rep line", ("closed", "clawback"))
        closed = _money(fields["closed"], "a rep closed amount")
        clawback = _money(fields["clawback"], "a rep clawback")
        if closed > top:
            _fail("a rep closed above the top tier ceiling.")
        gross = 0
        previous = 0
        for ceiling, rate in tiers:
            slice_cents = min(closed, ceiling) - previous
            if slice_cents > 0:
                gross += _qc(Decimal(slice_cents) * rate / Decimal(100))
            previous = ceiling
        payout = gross - clawback
        if payout < 0:
            _fail("a rep clawback exceeds the gross commission.")
        rows.append(
            {
                "id": label,
                "closed_cents": closed,
                "gross_cents": gross,
                "clawback_cents": clawback,
                "payout_cents": payout,
                "attainment_bp": closed * 10000 // top,
            }
        )
    best = max(rows, key=lambda row: (row["payout_cents"], row["id"]))
    return {"rows": rows, "total_payout_cents": sum(row["payout_cents"] for row in rows), "top_rep": best["id"]}


def _solve_bid(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("bid_",))
    rows = []
    for _, label, value in _rows_of(items, ("bid_",)):
        fields = _fields(value, "a bid line", ("labor", "materials", "permit", "warranty_years", "excludes"))
        labor = _money(fields["labor"], "a labor amount")
        materials = _money(fields["materials"], "a materials amount")
        permit = _money(fields["permit"], "a permit amount")
        rows.append(
            {
                "id": label,
                "labor_cents": labor,
                "materials_cents": materials,
                "permit_cents": permit,
                "subtotal_cents": labor + materials + permit,
                "warranty_years": _whole(fields["warranty_years"], "a warranty year count", 0, 50),
                "exclusion_count": _whole(fields["excludes"], "an exclusion count", 0, 50),
            }
        )
    best = min(rows, key=lambda row: (row["subtotal_cents"], row["id"]))
    worst = max(rows, key=lambda row: (row["subtotal_cents"], row["id"]))
    return {
        "rows": rows,
        "best_bid": best["id"],
        "lowest_total_cents": best["subtotal_cents"],
        "highest_total_cents": worst["subtotal_cents"],
        "spread_cents": worst["subtotal_cents"] - best["subtotal_cents"],
    }


def _solve_minutes(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("motion_", "meeting"))
    meeting = _fields(_header(items, "meeting"), "the meeting line", ("present", "threshold"))
    present = _whole(meeting["present"], "a present count")
    threshold = _whole(meeting["threshold"], "a quorum threshold", 1)
    rows = []
    for _, label, value in _rows_of(items, ("motion_",)):
        fields = _fields(value, "a motion line", ("yea", "nay", "abstain"))
        yea = _whole(fields["yea"], "a yea count")
        nay = _whole(fields["nay"], "a nay count")
        abstain = _whole(fields["abstain"], "an abstain count")
        rows.append({"id": label, "yea": yea, "nay": nay, "abstain": abstain, "passed": yea > nay})
    passed = sum(1 for row in rows if row["passed"])
    quorum = present >= threshold
    return {
        "rows": rows,
        "present": present,
        "threshold": threshold,
        "quorum": quorum,
        "motions_total": len(rows),
        "motions_passed": passed,
        "status": "VALID" if quorum and passed == len(rows) else "INVALID",
    }


def _solve_dpa(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("processor_",))
    rows = []
    for _, label, value in _rows_of(items, ("processor_",)):
        fields = _fields(value, "a processor line", ("country", "scc", "breach_hours", "delete_days", "clause"))
        country = _token(fields["country"], "a processor country")
        if len(country) != 2:
            _fail("a processor country must be a two letter code.")
        rows.append(
            {
                "id": label,
                "country": country.upper(),
                "scc": _token(fields["scc"], "an SCC mechanism"),
                "breach_hours": _whole(fields["breach_hours"], "a breach notification hour count", 1, 720),
                "delete_days": _whole(fields["delete_days"], "a deletion day count", 1, 365),
                "clause": _token(fields["clause"], "a clause reference"),
            }
        )
    strictest = max(rows, key=lambda row: (row["breach_hours"], row["id"]))
    return {
        "rows": rows,
        "processors": len(rows),
        "scc_count": sum(1 for row in rows if row["scc"] != "NONE"),
        "max_breach_hours": strictest["breach_hours"],
        "min_delete_days": min(row["delete_days"] for row in rows),
        "strictest_processor": strictest["id"],
    }


def _solve_dsar(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("system_", "request"))
    request = _fields(_header(items, "request"), "the request line", ("id", "received", "systems"))
    received = _date(request["received"], "the request date")
    declared = _whole(request["systems"], "a system count", 1)
    rows = []
    for _, label, value in _rows_of(items, ("system_",)):
        fields = _fields(value, "a system line", ("name", "scope"))
        scope = fields["scope"].strip().lower()
        if scope not in {"export", "delete"}:
            _fail("a system scope must be export or delete.")
        rows.append({"id": label, "name": _text(fields["name"], "a system name"), "scope": scope, "action": "export_copy" if scope == "export" else "erase"})
    if len(rows) != declared:
        _fail("the request system count must equal the copied system lines.")
    deadline = received + datetime.timedelta(days=30)
    return {
        "rows": rows,
        "request_id": _token(request["id"], "a request id"),
        "received": received.isoformat(),
        "deadline": deadline.isoformat(),
        "statutory_days": 30,
        "export_count": sum(1 for row in rows if row["scope"] == "export"),
        "delete_count": sum(1 for row in rows if row["scope"] == "delete"),
    }


def _solve_hoa(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("pets", "parking", "rental", "quiet", "fine"))
    pets = _fields(_header(items, "pets"), "the pets line", ("count", "weight"))
    parking = _fields(_header(items, "parking"), "the parking line", ("spaces",))
    rental = _fields(_header(items, "rental"), "the rental line", ("min_days",))
    quiet = _fields(_header(items, "quiet"), "the quiet line", ("start", "end"))
    fine = _fields(_header(items, "fine"), "the fine line", ("first",))
    start = quiet["start"].strip()
    end = quiet["end"].strip()
    if TIME_RE.fullmatch(start) is None or TIME_RE.fullmatch(end) is None or start == end:
        _fail("the quiet hours need two different HH:MM times.")
    pet_count = _whole(pets["count"], "a pet count", 0)
    pet_weight = _whole(pets["weight"], "a pet weight limit", 1)
    spaces = _whole(parking["spaces"], "a parking space count", 0)
    min_days = _whole(rental["min_days"], "a minimum lease term", 1)
    first_fine = _money(fine["first"], "a first fine amount")
    labels = {key: label for key, label, _ in items if key in {"pets", "parking", "rental", "quiet", "fine"}}
    rows = [
        {"id": labels["pets"], "pet_count": pet_count, "pet_weight_lb": pet_weight},
        {"id": labels["parking"], "parking_spaces": spaces},
        {"id": labels["rental"], "rental_min_days": min_days},
        {"id": labels["quiet"], "quiet_start": start, "quiet_end": end},
        {"id": labels["fine"], "fine_cents": first_fine},
    ]
    return {
        "rows": rows,
        "pet_limit": pet_count,
        "pet_weight_lb": pet_weight,
        "parking_spaces": spaces,
        "rental_min_days": min_days,
        "quiet_start": start,
        "quiet_end": end,
        "fine_cents": first_fine,
    }


def _solve_coi(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("policy_",))
    rows = []
    for _, label, value in _rows_of(items, ("policy_",)):
        fields = _fields(value, "a policy line", ("limit", "minimum", "expires"))
        limit = _money(fields["limit"], "a policy limit")
        minimum = _money(fields["minimum"], "a contract minimum")
        expires = _date(fields["expires"], "a policy expiry")
        limit_ok = limit >= minimum
        expiry_ok = expires >= as_of
        rows.append(
            {
                "id": label,
                "limit_cents": limit,
                "minimum_cents": minimum,
                "expires": expires.isoformat(),
                "limit_ok": limit_ok,
                "expiry_ok": expiry_ok,
                "passed": limit_ok and expiry_ok,
            }
        )
    passing = sum(1 for row in rows if row["passed"])
    return {
        "rows": rows,
        "policies": len(rows),
        "passing": passing,
        "failing": len(rows) - passing,
        "verdict": "PASS" if passing == len(rows) else "FAIL",
    }


def _solve_interview(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("note_", "rubric", "panel"))
    rubric = _fields(_header(items, "rubric"), "the rubric line", ("competencies",))
    panel = _fields(_header(items, "panel"), "the panel line", ("interviewers",))
    competencies = [_text(part.strip(), "a competency") for part in rubric["competencies"].split(",") if part.strip()]
    interviewers = [_token(part.strip(), "an interviewer id") for part in panel["interviewers"].split(",") if part.strip()]
    if not competencies or not interviewers:
        _fail("the rubric and panel lines must name at least one value.")
    rows = []
    for _, label, value in _rows_of(items, ("note_",)):
        fields = _fields(value, "a note line", ("competency", "interviewer", "rating", "evidence"))
        competency = _text(fields["competency"], "a note competency")
        interviewer = _token(fields["interviewer"], "a note interviewer")
        if competency not in competencies:
            _fail("a note names a competency outside the rubric.")
        if interviewer not in interviewers:
            _fail("a note names an interviewer outside the panel.")
        rows.append(
            {
                "id": label,
                "competency": competency,
                "interviewer": interviewer,
                "rating": _whole(fields["rating"], "a note rating", 1, 5),
                "evidence": _text(fields["evidence"], "note evidence"),
            }
        )
    covered = [name for name in competencies if any(row["competency"] == name for row in rows)]
    return {
        "rows": rows,
        "competencies": competencies,
        "covered": covered,
        "missing": [name for name in competencies if name not in covered],
        "notes": len(rows),
        "unlisted_interviewers": 0,
        "matrix_ok": True,
    }


def _solve_jd(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("draft_",))
    values = [value for key, _, value in items if key.startswith("draft_")]
    if len(values) != 1:
        _fail("the card must copy exactly one draft line.")
    draft = _fields(values[0], "the draft line", ("salary_min", "salary_max", "location", "eeo", "years_min", "years_max"))
    low = _money(draft["salary_min"], "a salary minimum")
    high = _money(draft["salary_max"], "a salary maximum")
    location = draft["location"].strip().lower()
    eeo = draft["eeo"].strip().lower()
    years_low = _whole(draft["years_min"], "a minimum year count", 0)
    years_high = _whole(draft["years_max"], "a maximum year count", 0)
    checks = [
        {"id": "salary_bounds", "passed": low <= high},
        {"id": "location", "passed": location in LOCATIONS},
        {"id": "eeo", "passed": eeo == "yes"},
        {"id": "years_bounds", "passed": years_low <= years_high},
    ]
    failing = sum(1 for row in checks if not row["passed"])
    return {
        "rows": checks,
        "salary_min_cents": low,
        "salary_max_cents": high,
        "location": location,
        "eeo_ok": eeo == "yes",
        "years_min": years_low,
        "years_max": years_high,
        "fail_count": failing,
        "verdict": "PASS" if failing == 0 else "FAIL",
    }


def _solve_lease(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("lease_",))
    rows = []
    summary: dict[str, Any] = {}
    for _, label, value in _rows_of(items, ("lease_",)):
        fields = _fields(value, "a lease line", ("end", "notice_days", "increase", "cap", "rent"))
        end = _date(fields["end"], "a lease end date")
        notice_days = _whole(fields["notice_days"], "a notice day count", 30, 365)
        increase = _pct(fields["increase"], "a requested increase")
        cap = _pct(fields["cap"], "an increase cap")
        rent = _money(fields["rent"], "a monthly rent")
        capped = increase if increase < cap else cap
        new_rent = _qc(Decimal(rent) * (Decimal(100) + capped) / Decimal(100))
        earliest = end - datetime.timedelta(days=notice_days)
        latest = end - datetime.timedelta(days=30)
        rows.append(
            {
                "id": label,
                "end": end.isoformat(),
                "earliest_notice": earliest.isoformat(),
                "latest_notice": latest.isoformat(),
                "notice_days": notice_days,
                "rent_cents": rent,
                "requested_increase_pct": _pct_text(increase),
                "cap_pct": _pct_text(cap),
                "capped_increase_pct": _pct_text(capped),
                "new_rent_cents": new_rent,
            }
        )
        if not summary:
            summary = {
                "notice_days": notice_days,
                "window_days": (latest - earliest).days,
                "capped_increase_pct": _pct_text(capped),
                "cap_applied": increase > cap,
                "new_rent_cents": new_rent,
            }
    return {"rows": rows, **summary}


def _solve_ticket(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("ticket_",))
    rows = []
    for _, label, value in _rows_of(items, ("ticket_",)):
        fields = _fields(value, "a ticket line", ("unit", "trade", "symptom", "emergency"))
        trade = fields["trade"].strip().lower()
        if trade not in TRADES:
            _fail("a ticket trade is outside the allowed trades.")
        emergency = fields["emergency"].strip().lower()
        if emergency not in {"yes", "no"}:
            _fail("a ticket emergency flag must be yes or no.")
        rows.append(
            {
                "id": label,
                "unit": _token(fields["unit"], "a ticket unit"),
                "trade": trade,
                "symptom": _text(fields["symptom"], "a ticket symptom"),
                "priority": "emergency" if emergency == "yes" else "routine",
                "sla_hours": 4 if emergency == "yes" else 72,
            }
        )
    emergency_count = sum(1 for row in rows if row["priority"] == "emergency")
    return {
        "rows": rows,
        "tickets": len(rows),
        "emergency_count": emergency_count,
        "routine_count": len(rows) - emergency_count,
        "trades": sorted({row["trade"] for row in rows}),
        "max_sla_hours": max(row["sla_hours"] for row in rows),
    }


def _solve_mls(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("listing_",))
    rows = []
    for _, label, value in _rows_of(items, ("listing_",)):
        fields = _fields(value, "a listing line", ("price", "beds", "baths", "sqft", "lot", "year", "hoa", "tax"))
        price = _money(fields["price"], "a listing price")
        sqft = _whole(fields["sqft"], "a listing square footage", 1)
        rows.append(
            {
                "id": label,
                "price_cents": price,
                "beds": _whole(fields["beds"], "a bedroom count", 0),
                "baths": _token(fields["baths"], "a bathroom count"),
                "sqft": sqft,
                "lot_acres": _token(fields["lot"], "a lot size"),
                "year_built": _whole(fields["year"], "a year built", 1800, 2100),
                "hoa_monthly_cents": _money(fields["hoa"], "an HOA fee"),
                "tax_annual_cents": _money(fields["tax"], "an annual tax"),
                "price_per_sqft_cents": _qc(Decimal(price) / Decimal(sqft)),
            }
        )
    best = min(rows, key=lambda row: (row["price_per_sqft_cents"], row["id"]))
    return {
        "rows": rows,
        "listings": len(rows),
        "best_value_id": best["id"],
        "min_price_per_sqft_cents": best["price_per_sqft_cents"],
        "max_price_per_sqft_cents": max(row["price_per_sqft_cents"] for row in rows),
    }


def _solve_msa(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("msa_",))
    rows = []
    for _, label, value in _rows_of(items, ("msa_",)):
        fields = _fields(value, "an MSA line", ("cap_months", "carveouts", "law", "notice_days"))
        rows.append(
            {
                "id": label,
                "cap_months": _whole(fields["cap_months"], "a cap month count", 1, 120),
                "carveout_count": _whole(fields["carveouts"], "a carve-out count", 0, 20),
                "governing_law": _text(fields["law"], "a governing law"),
                "termination_notice_days": _whole(fields["notice_days"], "a termination notice day count", 1, 365),
            }
        )
    return {
        "rows": rows,
        "contracts": len(rows),
        "max_cap_months": max(row["cap_months"] for row in rows),
        "governing_laws": sorted({row["governing_law"] for row in rows}),
        "min_notice_days": min(row["termination_notice_days"] for row in rows),
    }


_FIELD_NAMES = ("name", "title", "start", "base", "equity", "signon")


def _offer_fields(value: str, where: str) -> dict[str, str]:
    fields = _fields(value, where, _FIELD_NAMES)
    _text(fields["name"], "an offer name")
    _text(fields["title"], "an offer title")
    _date(fields["start"], "an offer start date")
    _money(fields["base"], "an offer base salary")
    _whole(fields["equity"], "an offer equity count")
    _money(fields["signon"], "an offer sign-on bonus")
    return fields


def _solve_offer(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("approved", "letter"))
    approved = _offer_fields(_header(items, "approved"), "the approved line")
    letter = _offer_fields(_header(items, "letter"), "the letter line")
    rows = []
    for name in _FIELD_NAMES:
        rows.append({"id": name, "approved": approved[name], "letter": letter[name], "match": approved[name].strip() == letter[name].strip()})
    mismatches = [row["id"] for row in rows if not row["match"]]
    return {
        "rows": rows,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "verdict": "PASS" if not mismatches else "FAIL",
    }


def _solve_onboarding(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("hire_", "task_"))
    hire_label = ""
    hire: dict[str, str] = {}
    for key, label, value in items:
        if key.startswith("hire_"):
            hire = _fields(value, "the hire line", ("start", "role"))
            hire_label = label
    start = _date(hire["start"], "a hire start date")
    rows = []
    for _, label, value in _rows_of(items, ("task_",)):
        fields = _fields(value, "an onboarding task line", ("owner", "day"))
        owner = fields["owner"].strip()
        if owner not in OWNERS:
            _fail("an onboarding owner must be IT, HR, or Manager.")
        day = _whole(fields["day"], "an onboarding day offset", 0, 90)
        rows.append({"id": label, "owner": owner, "day": day, "due": _add_business_days(start, day).isoformat()})
    rows.sort(key=lambda row: (row["due"], row["day"], row["id"]))
    return {
        "rows": rows,
        "hire": hire_label,
        "role": _text(hire["role"], "a hire role"),
        "start": start.isoformat(),
        "tasks": len(rows),
        "last_due": rows[-1]["due"],
        "zero_weekend": all(datetime.date.fromisoformat(row["due"]).weekday() < 5 for row in rows),
    }


def _solve_org(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("emp_",))
    managers: list[tuple[str, str]] = []
    for _, label, value in _rows_of(items, ("emp_",)):
        fields = _fields(value, "an employee line", ("manager",))
        managers.append((label, fields["manager"].strip()))
    ids = [label for label, _ in managers]
    known = {_norm(label) for label in ids}
    roots = 0
    dangling = 0
    by_key = {}
    for label, manager in managers:
        key = _norm(label)
        by_key[key] = manager
        if manager.upper() == "NONE":
            roots += 1
        elif _norm(manager) not in known:
            dangling += 1
    cycle_ids = []
    for label in ids:
        seen = set()
        current = _norm(label)
        while current in by_key and by_key[current].upper() != "NONE":
            if current in seen:
                cycle_ids.append(label)
                break
            seen.add(current)
            current = _norm(by_key[current])
    spans: dict[str, int] = {}
    depths: dict[str, int] = {}
    for label in ids:
        current = _norm(label)
        depth = 0
        seen = set()
        while current in by_key and by_key[current].upper() != "NONE":
            if current in seen:
                depth = -1
                break
            seen.add(current)
            current = _norm(by_key[current])
            depth += 1
        depths[label] = depth
    for _, manager in managers:
        if manager.upper() != "NONE":
            key = _norm(manager)
            if key in known:
                spans[key] = spans.get(key, 0) + 1
    rows = [{"id": label, "manager": manager, "depth": depths.get(label, -1)} for label, manager in managers]
    top = [label for label, manager in managers if manager.upper() == "NONE"]
    verdict = "VALID" if roots == 1 and dangling == 0 and not cycle_ids else "INVALID"
    return {
        "rows": rows,
        "employees": len(rows),
        "roots": roots,
        "dangling": dangling,
        "cycles": len(cycle_ids),
        "max_depth": max(depths.values()),
        "max_span": max(spans.values()) if spans else 0,
        "top_manager": top[0] if len(top) == 1 else "",
        "verdict": verdict,
    }


def _solve_patent(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("filing_",))
    rows = []
    summary: dict[str, Any] = {}
    for _, label, value in _rows_of(items, ("filing_",)):
        fields = _fields(value, "a filing line", ("priority", "type"))
        priority = _date(fields["priority"], "a priority date")
        kind = fields["type"].strip().upper()
        if kind not in {"PCT", "NATIONAL"}:
            _fail("a filing type must be PCT or NATIONAL.")
        events = [
            ("paris_12m", _add_months(priority, 12)),
            ("pct_30m", _add_months(priority, 30)),
            ("maintenance_3_5y", _add_months(priority, 42)),
            ("maintenance_7_5y", _add_months(priority, 90)),
            ("maintenance_11_5y", _add_months(priority, 138)),
        ]
        for event, when in events:
            rows.append({"id": label, "event": event, "date": when.isoformat(), "type": kind})
        if not summary:
            summary = {
                "priority": priority.isoformat(),
                "paris_date": events[0][1].isoformat(),
                "pct_date": events[1][1].isoformat(),
                "national_phase_date": events[1][1].isoformat(),
                "maintenance_dates": [when.isoformat() for _, when in events[2:]],
                "event_count": len(events),
                "ics": ["DTSTART;VALUE=DATE:" + when.isoformat().replace("-", "") + " SUMMARY:" + event for event, when in events],
            }
    return {"rows": rows, **summary}


def _solve_escrow(items: list[tuple[str, str, str]], as_of: datetime.date) -> dict[str, Any]:
    _only(items, ("escrow_",))
    rows = []
    summary: dict[str, Any] = {}
    for _, label, value in _rows_of(items, ("escrow_",)):
        fields = _fields(value, "an escrow line", ("tax", "insurance", "cushion", "payment"))
        tax = _money(fields["tax"], "an annual tax")
        insurance = _money(fields["insurance"], "an annual insurance premium")
        cushion = _whole(fields["cushion"], "a cushion month count", 0, 12)
        payment = _money(fields["payment"], "a current monthly payment")
        annual = tax + insurance
        monthly = _qc(Decimal(annual) / Decimal(12))
        used = cushion if cushion < 2 else 2
        cap = monthly * used
        paid = payment * 12
        surplus = paid - annual if paid > annual else 0
        shortage = annual - paid if annual > paid else 0
        rows.append(
            {
                "id": label,
                "tax_cents": tax,
                "insurance_cents": insurance,
                "cushion_months": cushion,
                "payment_cents": payment,
                "annual_cents": annual,
                "monthly_target_cents": monthly,
                "cushion_cap_cents": cap,
                "shortage_cents": shortage,
                "surplus_cents": surplus,
                "new_monthly_cents": monthly,
            }
        )
        if not summary:
            status = "SHORTAGE" if shortage > 0 else ("SURPLUS" if surplus > 0 else "BALANCED")
            summary = {
                "annual_disbursements_cents": annual,
                "cushion_months_used": used,
                "cushion_cap_cents": cap,
                "shortage_cents": shortage,
                "surplus_cents": surplus,
                "current_monthly_cents": payment,
                "new_monthly_cents": monthly,
                "status": status,
            }
    return {"rows": rows, **summary}


_SOLVERS = {
    "benefits-plan-compare": _solve_benefits,
    "cam-utility-split": _solve_cam,
    "commission-tier-reconcile": _solve_commission,
    "contractor-bid-compare": _solve_bid,
    "corporate-minutes-format": _solve_minutes,
    "dpa-subprocessor-table": _solve_dpa,
    "gdpr-dsar-checklist": _solve_dsar,
    "hoa-bylaw-rule-card": _solve_hoa,
    "insurance-coi-verify": _solve_coi,
    "interview-rubric-matrix": _solve_interview,
    "jd-compliance-checklist": _solve_jd,
    "lease-renewal-notice-calc": _solve_lease,
    "maintenance-ticket-route": _solve_ticket,
    "mls-listing-normalize": _solve_mls,
    "msa-liability-cap-extract": _solve_msa,
    "offer-letter-field-check": _solve_offer,
    "onboarding-day-plan": _solve_onboarding,
    "org-chart-cycle-check": _solve_org,
    "patent-deadline-calc": _solve_patent,
    "property-tax-escrow-check": _solve_escrow,
}


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    task_id = _resolve_task(card.get("task_id"))
    items = _parse_items(_split_lines(card))
    signature = _signature({key for key, _, _ in items})
    if signature is None:
        _fail("the copied lines do not match any supported task signature.")
    if signature != task_id:
        _fail("copied lines match " + signature + " keys, set task_id to " + signature)
    entity = _text(_header(items, "entity"), "the entity")
    as_of = _date(_header(items, "as_of"), "the as-of date")
    records = _whole(_header(items, "records"), "the record count", 1)
    data = [item for item in items if item[0] not in HEADER_KEYS]
    if len(data) != records:
        _fail("the record count must equal the number of copied data lines.")
    counts: dict[str, int] = {}
    for key, _, _ in data:
        counts[key] = counts.get(key, 0) + 1
    result = _SOLVERS[task_id](items, as_of)
    return {
        "task_id": task_id,
        "entity": entity,
        "as_of": as_of.isoformat(),
        "records": records,
        "counts": counts,
        "echo": _echo(items),
        "result": result,
        "tie_out": True,
    }


def _read_input(path: str | None) -> str:
    if path:
        return Path(path).read_text(encoding="utf-8")
    return sys.stdin.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--input", default=None)
    args = parser.parse_args(argv)
    try:
        card = _parse_card(_read_input(args.input))
        out = render_card(card)
    except CardError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print("FIX: the card could not be read and rendered: " + type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
