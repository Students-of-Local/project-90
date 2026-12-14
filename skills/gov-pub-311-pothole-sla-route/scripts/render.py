#!/usr/bin/env python3
"""Deterministic solver for the twenty public-administration briefs.

The model copies one four line brief into a two key JSON card. This renderer
parses the lines tolerantly, identifies the task from the unique params key on
line three, and dispatches to one of twenty dedicated solvers. Money and percent
math uses Decimal with ROUND_HALF_UP; dates use the stdlib datetime calendar.
Output is one canonical compact JSON object with exactly two keys: task_id and
lines, with a deterministic proof digest as the final answer row.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "gov-pub-311-pothole-sla-route",
    "gov-pub-ada-curbramp-slope-audit",
    "gov-pub-ada-paratransit-otp-qa",
    "gov-pub-aia-g702-g703-payapp",
    "gov-pub-animal-control-quarantine",
    "gov-pub-backflow-test-compliance",
    "gov-pub-bail-bond-forfeit-ledger",
    "gov-pub-bid-responsive-sam-gate",
    "gov-pub-biz-license-zoning-gate",
    "gov-pub-bldg-permit-fee-schedule",
    "gov-pub-budget-encumbrance-tie",
    "gov-pub-bwc-audio-redact-intervals",
    "gov-pub-campaign-bank-sched-tie",
    "gov-pub-campaign-contrib-cap-chk",
    "gov-pub-cdbg-home-lmi-cap-audit",
    "gov-pub-child-support-guideline",
    "gov-pub-cip-5yr-funding-balance",
    "gov-pub-citation-nibrs-statute-qa",
    "gov-pub-civil-service-vet-rank",
    "gov-pub-co-final-inspect-gate",
)

CUES = {
    "gov-pub-311-pothole-sla-route": "Pothole SLA route",
    "gov-pub-ada-curbramp-slope-audit": "Curb ramp slope audit",
    "gov-pub-ada-paratransit-otp-qa": "Paratransit OTP audit",
    "gov-pub-aia-g702-g703-payapp": "AIA pay app retainage",
    "gov-pub-animal-control-quarantine": "Rabies quarantine clock",
    "gov-pub-backflow-test-compliance": "Backflow test compliance",
    "gov-pub-bail-bond-forfeit-ledger": "Bail forfeiture ledger",
    "gov-pub-bid-responsive-sam-gate": "Bid responsiveness gate",
    "gov-pub-biz-license-zoning-gate": "Biz license zoning gate",
    "gov-pub-bldg-permit-fee-schedule": "Permit fee schedule",
    "gov-pub-budget-encumbrance-tie": "Budget encumbrance tie",
    "gov-pub-bwc-audio-redact-intervals": "BWC redaction intervals",
    "gov-pub-campaign-bank-sched-tie": "Campaign bank tieout",
    "gov-pub-campaign-contrib-cap-chk": "Campaign contribution caps",
    "gov-pub-cdbg-home-lmi-cap-audit": "CDBG LMI cap audit",
    "gov-pub-child-support-guideline": "Child support guideline",
    "gov-pub-cip-5yr-funding-balance": "CIP funding balance",
    "gov-pub-citation-nibrs-statute-qa": "Citation statute QA",
    "gov-pub-civil-service-vet-rank": "Civil service vet rank",
    "gov-pub-co-final-inspect-gate": "CO inspection gate",
}

REQUIRED = {
    "gov-pub-311-pothole-sla-route": ("Task", "Entity", "Route", "Tickets"),
    "gov-pub-ada-curbramp-slope-audit": ("Task", "Entity", "Prowag", "Ramps"),
    "gov-pub-ada-paratransit-otp-qa": ("Task", "Entity", "Window", "Trips"),
    "gov-pub-aia-g702-g703-payapp": ("Task", "Entity", "Retain", "PayLines"),
    "gov-pub-animal-control-quarantine": ("Task", "Entity", "Rabies", "Bites"),
    "gov-pub-backflow-test-compliance": ("Task", "Entity", "Backflow", "Assets"),
    "gov-pub-bail-bond-forfeit-ledger": ("Task", "Entity", "Grace", "Bonds"),
    "gov-pub-bid-responsive-sam-gate": ("Task", "Entity", "Bid", "Bids"),
    "gov-pub-biz-license-zoning-gate": ("Task", "Entity", "Zoning", "Apps"),
    "gov-pub-bldg-permit-fee-schedule": ("Task", "Entity", "Permit", "Permits"),
    "gov-pub-budget-encumbrance-tie": ("Task", "Entity", "Budget", "BudgetLines"),
    "gov-pub-bwc-audio-redact-intervals": ("Task", "Entity", "Media", "Cues"),
    "gov-pub-campaign-bank-sched-tie": ("Task", "Entity", "Cash", "Ledger"),
    "gov-pub-campaign-contrib-cap-chk": ("Task", "Entity", "Cap", "Donors"),
    "gov-pub-cdbg-home-lmi-cap-audit": ("Task", "Entity", "Cdbg", "Funds"),
    "gov-pub-child-support-guideline": ("Task", "Entity", "Support", "Parents"),
    "gov-pub-cip-5yr-funding-balance": ("Task", "Entity", "Cip", "Projects"),
    "gov-pub-citation-nibrs-statute-qa": ("Task", "Entity", "Citation", "Cites"),
    "gov-pub-civil-service-vet-rank": ("Task", "Entity", "Exam", "Scores"),
    "gov-pub-co-final-inspect-gate": ("Task", "Entity", "Trades", "Checks"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*\u2022][ ]+")
DATE_SPLIT_RE = re.compile(r"\s*\|\s*Date\s*[:=]\s*", re.IGNORECASE)
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
STATUTE_RE = re.compile(r"^\d{2}-\d{4}$")
SHORT_DATE_RE = re.compile(r"^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")
SKIP_LABELS = {"task_id", "task id"}


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(text)
    except ValueError as exc:
        raise CardError(f"{label} must be an integer") from exc


def _date(text: str, label: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise CardError(f"{label} must be an ISO date") from exc


def _time_minutes(text: str, label: str) -> int:
    match = TIME_RE.match(text)
    if match is None:
        raise CardError(f"{label} must be HH:MM on a 24 hour clock")
    return int(match.group(1)) * 60 + int(match.group(2))


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _cents(value: Decimal) -> str:
    return str(int(_q(value, 0)))


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a percentage needs a positive total")
    return _q(Decimal(100) * part / whole, 1)


def _yn(text: str, label: str) -> bool:
    if text not in ("yes", "no"):
        raise CardError(f"{label} must be yes or no")
    return text == "yes"


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _key_value(text: str) -> tuple[str, str] | None:
    entry = BULLET_RE.sub("", text.strip())
    match = LINE_RE.match(entry) or EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    if _norm(label) in SKIP_LABELS:
        return None
    return label, match.group(2).strip()


def _parse_lines(lines: object) -> list[tuple[str, str]]:
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise CardError("lines must be an array of strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str):
            raise CardError("every lines entry must be a string")
        entry = BULLET_RE.sub("", raw.strip())
        if not entry.isascii():
            raise CardError("every lines entry must be ASCII text")
        if "<" in entry or ">" in entry:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        if DATE_SPLIT_RE.search(entry):
            head = DATE_SPLIT_RE.split(entry, 1)[0]
            if ":" not in head and "=" not in head:
                entry = "Entity: " + entry
        parsed = _key_value(entry)
        if parsed is None or not parsed[1]:
            continue
        pairs.append(parsed)
    if not pairs:
        raise CardError("the card has no KEY: value row")
    return pairs


def _one(pairs: list[tuple[str, str]], label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _fields(text: str, sep: str = ";") -> dict[str, str]:
    tokens = text.split(sep)
    out: dict[str, str] = {}
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise CardError("a row must hold key=value pairs")
        key, value = token.split("=", 1)
        key = key.strip().lower()
        if not key or not value.strip() or key in out:
            raise CardError("a row needs one non-empty key=value pair per field")
        out[key] = value.strip()
    if not out:
        raise CardError("a row needs at least one key=value pair")
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _recs(pairs: list[tuple[str, str]], label: str, width: int) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        tokens = chunk.split()
        if len(tokens) != width:
            raise CardError(f"{label} rows must hold {width} fields")
        out.append(tokens)
    if not out:
        raise CardError(f"{label} must hold at least one row")
    return out


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, datetime.date]:
    raw = _one(pairs, "Entity")
    match = DATE_SPLIT_RE.search(raw)
    if match is None:
        raise CardError("the Entity line must hold Entity: name | Date: YYYY-MM-DD")
    name = raw[: match.start()].strip()
    date_text = raw[match.end():].strip()
    if not name or "|" in name:
        raise CardError("the Entity line must hold a name before the date")
    return name, _date(date_text, "Date")


def _head(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    return [("entity", name), ("date", day.isoformat())]


def _cue(pairs: list[tuple[str, str]]) -> str:
    return _one(pairs, "Task")


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        if _cue(pairs) != CUES[task_id]:
            for other in TASK_IDS:
                if other != task_id and _cue(pairs) == CUES[other]:
                    raise CardError(f"set task_id to {other}")
            raise CardError("the Task line must repeat the cue printed in the brief")
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def proof_of(task_id: str, rows: list[tuple[str, str]]) -> str:
    payload = json.dumps(
        {"task_id": task_id, "lines": [f"{label}: {value}" for label, value in rows]},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def answer_rows(task_id: str, rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [*rows, ("proof", proof_of(task_id, rows))]


def _solve_311(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Route"))
    _need(rules, ("ph", "lt", "dd"))
    sla = {"ph": _int(rules["ph"], "Route"), "lt": _int(rules["lt"], "Route")}
    gap = _int(rules["dd"], "Route")
    rows = _recs(pairs, "Tickets", 5)
    parsed = []
    for ticket, ward, kind, start_text, end_text in rows:
        if kind not in sla:
            raise CardError("Tickets kind must be ph or lt")
        start = _date(start_text, "Tickets")
        end = _date(end_text, "Tickets")
        hours = (end - start).days * 24
        if hours < 0:
            raise CardError("Tickets close date cannot precede the report date")
        parsed.append((ticket, ward, kind, start, hours))
    breaches = [item for item in parsed if item[4] > sla[item[2]]]
    pairs_count = 0
    for index, left in enumerate(parsed):
        for right in parsed[index + 1:]:
            if left[1] == right[1] and left[2] == right[2] and abs((left[3] - right[3]).days) <= gap:
                pairs_count += 1
    worst = "NONE"
    if breaches:
        worst = sorted(breaches, key=lambda item: (-item[4], item[0]))[0][0]
    verdict = "OK" if not breaches and pairs_count == 0 else "FIX"
    return _head(pairs) + [
        ("tickets", str(len(parsed))),
        ("within", str(len(parsed) - len(breaches))),
        ("breaches", str(len(breaches))),
        ("duplicate_pairs", str(pairs_count)),
        ("worst_id", worst),
        ("verdict", verdict),
    ]


def _solve_ramp(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Prowag"))
    _need(rules, ("run", "cross", "landing", "warning"))
    run_max = _dec(rules["run"], "Prowag")
    cross_max = _dec(rules["cross"], "Prowag")
    landing_min = _dec(rules["landing"], "Prowag")
    warning_min = _dec(rules["warning"], "Prowag")
    rows = _recs(pairs, "Ramps", 6)
    slope_fail = 0
    landing_fail = 0
    warning_fail = 0
    pass_count = 0
    worst = "NONE"
    worst_score = -1
    for ramp, run_text, cross_text, length_text, width_text, warning_text in rows:
        run = _dec(run_text, "Ramps")
        cross = _dec(cross_text, "Ramps")
        length = _dec(length_text, "Ramps")
        width = _dec(width_text, "Ramps")
        warning = _dec(warning_text, "Ramps")
        bad_slope = run > run_max or cross > cross_max
        bad_landing = length < landing_min or width < landing_min
        bad_warning = warning < warning_min
        score = int(bad_slope) + int(bad_landing) + int(bad_warning)
        if score == 0:
            pass_count += 1
        if bad_slope:
            slope_fail += 1
        if bad_landing:
            landing_fail += 1
        if bad_warning:
            warning_fail += 1
        if score > worst_score or (score == worst_score and ramp < worst):
            worst_score = score
            worst = ramp
    if worst_score == 0:
        worst = "NONE"
    verdict = "OK" if pass_count == len(rows) else "FIX"
    return _head(pairs) + [
        ("ramps", str(len(rows))),
        ("pass", str(pass_count)),
        ("slope_fail", str(slope_fail)),
        ("landing_fail", str(landing_fail)),
        ("warning_fail", str(warning_fail)),
        ("worst_id", worst),
        ("verdict", verdict),
    ]


def _solve_paratransit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Window"))
    _need(rules, ("early", "late"))
    early = _int(rules["early"], "Window")
    late = _int(rules["late"], "Window")
    rows = _recs(pairs, "Trips", 4)
    ontime = 0
    lates = 0
    earlies = 0
    denials = 0
    for trip, scheduled, actual, denied_text in rows:
        denied = _yn(denied_text, "Trips")
        if denied:
            denials += 1
            continue
        diff = _time_minutes(actual, "Trips") - _time_minutes(scheduled, "Trips")
        if diff > late:
            lates += 1
        elif diff < -early:
            earlies += 1
        else:
            ontime += 1
    verdict = "OK" if lates == 0 and earlies == 0 and denials == 0 else "FIX"
    return _head(pairs) + [
        ("trips", str(len(rows))),
        ("ontime", str(ontime)),
        ("ontime_pct", _s(_pct(Decimal(ontime), Decimal(len(rows))), 1)),
        ("denials", str(denials)),
        ("lates", str(lates)),
        ("earlies", str(earlies)),
        ("verdict", verdict),
    ]


def _solve_aia(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Retain"))
    _need(rules, ("rate", "step"))
    full_rate = _dec(rules["rate"], "Retain")
    step_rate = _dec(rules["step"], "Retain")
    rows = _recs(pairs, "PayLines", 4)
    over = 0
    earned_total = Decimal(0)
    retain_total = Decimal(0)
    for line, scheduled_text, completed_text, stored_text in rows:
        scheduled = _dec(scheduled_text, "PayLines")
        completed = _dec(completed_text, "PayLines")
        stored = _dec(stored_text, "PayLines")
        if scheduled <= 0 or completed < 0 or stored < 0:
            raise CardError("PayLines values must be positive scheduled and non-negative work")
        earned = completed + stored
        if earned > scheduled:
            over += 1
        rate = step_rate if _pct(earned, scheduled) >= Decimal(50) else full_rate
        earned_total += earned
        retain_total += earned * rate / 100
    due = earned_total - retain_total
    verdict = "OK" if over == 0 else "FIX"
    return _head(pairs) + [
        ("lines", str(len(rows))),
        ("over", str(over)),
        ("earned_cents", _cents(earned_total * 100)),
        ("retainage_cents", _cents(retain_total * 100)),
        ("due_cents", _cents(due * 100)),
        ("verdict", verdict),
    ]


def _solve_quarantine(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Rabies"))
    _need(rules, ("days", "board", "chip", "license"))
    days = _int(rules["days"], "Rabies")
    board = _dec(rules["board"], "Rabies")
    chip_fee = _dec(rules["chip"], "Rabies")
    license_fee = _dec(rules["license"], "Rabies")
    rows = _recs(pairs, "Bites", 4)
    releases = []
    board_total = Decimal(0)
    penalty_total = Decimal(0)
    for animal, bite_text, chipped_text, licensed_text in rows:
        bite = _date(bite_text, "Bites")
        chipped = _yn(chipped_text, "Bites")
        licensed = _yn(licensed_text, "Bites")
        releases.append(bite + datetime.timedelta(days=days))
        board_total += board * days
        if not chipped:
            penalty_total += chip_fee
        if not licensed:
            penalty_total += license_fee
    return _head(pairs) + [
        ("animals", str(len(rows))),
        ("earliest_release", min(releases).isoformat()),
        ("latest_release", max(releases).isoformat()),
        ("board_cents", _cents(board_total * 100)),
        ("penalty_cents", _cents(penalty_total * 100)),
        ("total_cents", _cents((board_total + penalty_total) * 100)),
    ]


def _solve_backflow(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Backflow"))
    _need(rules, ("days", "notice"))
    days = _int(rules["days"], "Backflow")
    notice = _int(rules["notice"], "Backflow")
    _, today = _entity_date(pairs)
    rows = _recs(pairs, "Assets", 4)
    overdue = 0
    cert_bad = 0
    notices = 0
    earliest = None
    for assembly, kind, last_text, expiry_text in rows:
        if kind not in ("rpz", "dcva"):
            raise CardError("Assets kind must be rpz or dcva")
        last = _date(last_text, "Assets")
        expiry = _date(expiry_text, "Assets")
        age = (today - last).days
        is_overdue = age > days
        is_cert_bad = expiry < today
        if is_overdue:
            overdue += 1
        if is_cert_bad:
            cert_bad += 1
        if is_overdue or is_cert_bad:
            notices += 1
            due = max(last + datetime.timedelta(days=days + notice), expiry + datetime.timedelta(days=notice))
            earliest = due if earliest is None or due < earliest else earliest
    verdict = "OK" if notices == 0 else "FIX"
    return _head(pairs) + [
        ("assets", str(len(rows))),
        ("overdue", str(overdue)),
        ("cert_bad", str(cert_bad)),
        ("notices", str(notices)),
        ("earliest_notice", earliest.isoformat() if earliest else "NONE"),
        ("verdict", verdict),
    ]


def _solve_bail(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Grace"))
    _need(rules, ("days", "extend"))
    days = _int(rules["days"], "Grace")
    extend = _int(rules["extend"], "Grace")
    _, today = _entity_date(pairs)
    rows = _recs(pairs, "Bonds", 5)
    judgment_total = 0
    due_now = 0
    exonerated = 0
    next_deadline = None
    for bond, amount_text, fta_text, stayed_text, paid_text in rows:
        amount = _int(amount_text, "Bonds")
        paid = _int(paid_text, "Bonds")
        if amount <= 0 or paid < 0:
            raise CardError("Bonds amount must be positive and payment non-negative")
        stayed = _yn(stayed_text, "Bonds")
        fta = _date(fta_text, "Bonds")
        deadline = fta + datetime.timedelta(days=extend if stayed else days)
        judgment = max(0, amount - paid)
        judgment_total += judgment
        if paid >= amount:
            exonerated += 1
        elif today > deadline:
            due_now += 1
        if judgment > 0 and (next_deadline is None or deadline < next_deadline):
            next_deadline = deadline
    verdict = "OK" if due_now == 0 else "FIX"
    return _head(pairs) + [
        ("bonds", str(len(rows))),
        ("judgment_cents", str(judgment_total * 100)),
        ("due_now", str(due_now)),
        ("exonerated", str(exonerated)),
        ("next_deadline", next_deadline.isoformat() if next_deadline else "NONE"),
        ("verdict", verdict),
    ]


def _solve_bid(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Bid"))
    _need(rules, ("bond", "addenda"))
    bond_pct = _int(rules["bond"], "Bid")
    addenda = _int(rules["addenda"], "Bid")
    rows = _recs(pairs, "Bids", 5)
    responsive = 0
    bond_fail = 0
    addenda_fail = 0
    affidavit_fail = 0
    sam_fail = 0
    for bidder, bond_text, signed_text, notary_text, sam_text in rows:
        bond = _yn(bond_text, "Bids")
        signed = _int(signed_text, "Bids")
        notary = _yn(notary_text, "Bids")
        sam = _int(sam_text, "Bids")
        if bond_pct < 0 or addenda < 0 or signed < 0 or sam < 0:
            raise CardError("Bids counts must be zero or above")
        bad_bond = not bond
        bad_addenda = signed != addenda
        bad_notary = not notary
        bad_sam = sam != 0
        if bad_bond:
            bond_fail += 1
        if bad_addenda:
            addenda_fail += 1
        if bad_notary:
            affidavit_fail += 1
        if bad_sam:
            sam_fail += 1
        if not (bad_bond or bad_addenda or bad_notary or bad_sam):
            responsive += 1
    verdict = "OK" if responsive == len(rows) else "FIX"
    return _head(pairs) + [
        ("bids", str(len(rows))),
        ("responsive", str(responsive)),
        ("bond_fail", str(bond_fail)),
        ("addenda_fail", str(addenda_fail)),
        ("affidavit_fail", str(affidavit_fail)),
        ("sam_fail", str(sam_fail)),
        ("verdict", verdict),
    ]


def _solve_zoning(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Zoning"))
    _need(rules, ("home", "retail", "base", "rate"))
    home_zone = rules["home"]
    retail_zone = rules["retail"]
    base = _dec(rules["base"], "Zoning")
    rate = _dec(rules["rate"], "Zoning")
    rows = _recs(pairs, "Apps", 5)
    allowed = 0
    fee_total = Decimal(0)
    fire_missing = 0
    for app, use, district, gross_text, fire_text in rows:
        if use not in ("home", "retail"):
            raise CardError("Apps use must be home or retail")
        gross = _dec(gross_text, "Apps")
        fire = _yn(fire_text, "Apps")
        if gross < 0:
            raise CardError("Apps gross receipts cannot be negative")
        want = home_zone if use == "home" else retail_zone
        if district != want:
            continue
        allowed += 1
        fee_total += base + gross * rate / 100
        if not fire:
            fire_missing += 1
    verdict = "OK" if allowed == len(rows) and fire_missing == 0 else "FIX"
    return _head(pairs) + [
        ("apps", str(len(rows))),
        ("allowed", str(allowed)),
        ("fee_cents", _cents(fee_total * 100)),
        ("fire_missing", str(fire_missing)),
        ("verdict", verdict),
    ]


def _solve_permit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Permit"))
    _need(rules, ("rate", "review", "tech"))
    rate = _dec(rules["rate"], "Permit")
    review = _dec(rules["review"], "Permit")
    tech = _dec(rules["tech"], "Permit")
    rows = _recs(pairs, "Permits", 4)
    permit_total = Decimal(0)
    review_total = Decimal(0)
    tech_total = Decimal(0)
    for permit, valuation_text, occupancy, sqft_text in rows:
        valuation = _dec(valuation_text, "Permits")
        sqft = _dec(sqft_text, "Permits")
        if valuation < 0 or sqft < 0 or not occupancy:
            raise CardError("Permits need a non-negative valuation and sqft")
        fee = valuation / 1000 * rate
        permit_total += fee
        review_total += fee * review / 100
        tech_total += sqft * tech
    total = permit_total + review_total + tech_total
    return _head(pairs) + [
        ("permits", str(len(rows))),
        ("permit_cents", _cents(permit_total * 100)),
        ("review_cents", _cents(review_total * 100)),
        ("tech_cents", _cents(tech_total * 100)),
        ("total_cents", _cents(total * 100)),
    ]


def _solve_budget(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Budget"))
    _need(rules, ("tol",))
    tol = _int(rules["tol"], "Budget")
    rows = _recs(pairs, "BudgetLines", 6)
    ties = 0
    mismatches = 0
    over_budget = 0
    variance_total = 0
    for fund, adopted_text, amend_text, enc_text, ytd_text, reported_text in rows:
        adopted = _int(adopted_text, "BudgetLines")
        amend = _int(amend_text, "BudgetLines")
        enc = _int(enc_text, "BudgetLines")
        ytd = _int(ytd_text, "BudgetLines")
        reported = _int(reported_text, "BudgetLines")
        expected = adopted + amend - enc - ytd
        variance = reported - expected
        variance_total += variance
        if abs(variance) <= tol:
            ties += 1
        else:
            mismatches += 1
        if expected < 0:
            over_budget += 1
    verdict = "TIE" if mismatches == 0 else "FIX"
    return _head(pairs) + [
        ("lines", str(len(rows))),
        ("ties", str(ties)),
        ("mismatches", str(mismatches)),
        ("over_budget", str(over_budget)),
        ("variance_cents", str(variance_total * 100)),
        ("verdict", verdict),
    ]


def _solve_redact(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Media"))
    _need(rules, ("duration", "codes"))
    duration = _int(rules["duration"], "Media")
    codes = {part.strip() for part in rules["codes"].split(",") if part.strip()}
    if duration <= 0 or not codes:
        raise CardError("Media needs a positive duration and at least one code")
    rows = _recs(pairs, "Cues", 4)
    intervals = []
    invalid = 0
    out_of_range = 0
    for cue, start_text, end_text, code in rows:
        start = _int(start_text, "Cues")
        end = _int(end_text, "Cues")
        if start < 0 or end <= start or end > duration:
            out_of_range += 1
        if code not in codes:
            invalid += 1
        intervals.append((start, end))
    ordered = sorted(intervals)
    overlaps = 0
    covered = 0
    cursor = 0
    for start, end in ordered:
        if start < cursor:
            overlaps += 1
        if end > cursor:
            covered += end - max(start, cursor)
            cursor = end
    verdict = "OK" if overlaps == 0 and invalid == 0 and out_of_range == 0 else "FIX"
    return _head(pairs) + [
        ("cues", str(len(rows))),
        ("covered_sec", str(covered)),
        ("overlaps", str(overlaps)),
        ("invalid", str(invalid)),
        ("out_of_range", str(out_of_range)),
        ("verdict", verdict),
    ]


def _solve_campaign_bank(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Cash"))
    _need(rules, ("begin", "ending"))
    begin = _int(rules["begin"], "Cash")
    ending = _int(rules["ending"], "Cash")
    rows = _recs(pairs, "Ledger", 3)
    receipts = 0
    expenses = 0
    for entry, kind, amount_text in rows:
        amount = _int(amount_text, "Ledger")
        if amount < 0:
            raise CardError("Ledger amounts must be zero or above")
        if kind == "receipt":
            receipts += amount
        elif kind == "expense":
            expenses += amount
        else:
            raise CardError("Ledger kind must be receipt or expense")
    computed = begin + receipts - expenses
    residual = computed - ending
    verdict = "TIE" if residual == 0 else "FIX"
    return _head(pairs) + [
        ("entries", str(len(rows))),
        ("receipts_cents", str(receipts * 100)),
        ("expenses_cents", str(expenses * 100)),
        ("computed_cents", str(computed * 100)),
        ("ending_cents", str(ending * 100)),
        ("residual_cents", str(residual * 100)),
        ("verdict", verdict),
    ]


def _solve_contrib(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Cap"))
    _need(rules, ("limit",))
    limit = _int(rules["limit"], "Cap")
    if limit <= 0:
        raise CardError("Cap limit must be positive")
    rows = _recs(pairs, "Donors", 3)
    totals: dict[str, int] = {}
    order: list[str] = []
    prohibited = 0
    for donor, kind, amount_text in rows:
        amount = _int(amount_text, "Donors")
        if amount < 0:
            raise CardError("Donors amounts must be zero or above")
        if kind not in ("person", "corp", "foreign"):
            raise CardError("Donors kind must be person, corp or foreign")
        if kind != "person":
            prohibited += 1
        if donor not in totals:
            order.append(donor)
            totals[donor] = 0
        totals[donor] += amount
    over_cap = sum(1 for value in totals.values() if value > limit)
    refund = sum(max(0, value - limit) for value in totals.values())
    verdict = "OK" if over_cap == 0 and prohibited == 0 else "FIX"
    return _head(pairs) + [
        ("donors", str(len(order))),
        ("contributions", str(len(rows))),
        ("over_cap", str(over_cap)),
        ("prohibited", str(prohibited)),
        ("refund_cents", str(refund * 100)),
        ("verdict", verdict),
    ]


def _solve_cdbg(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Cdbg"))
    _need(rules, ("lmi", "admin", "service"))
    lmi_cap = _dec(rules["lmi"], "Cdbg")
    admin_cap = _dec(rules["admin"], "Cdbg")
    service_cap = _dec(rules["service"], "Cdbg")
    rows = _recs(pairs, "Funds", 5)
    lmi_bad = 0
    admin_bad = 0
    service_bad = 0
    total = 0
    for fund, total_text, lmi_text, admin_text, service_text in rows:
        amount = _dec(total_text, "Funds")
        lmi = _dec(lmi_text, "Funds")
        admin = _dec(admin_text, "Funds")
        service = _dec(service_text, "Funds")
        if amount <= 0 or min(lmi, admin, service) < 0:
            raise CardError("Funds need a positive total and non-negative components")
        total += amount
        if _pct(lmi, amount) < lmi_cap:
            lmi_bad += 1
        if _pct(admin, amount) > admin_cap:
            admin_bad += 1
        if _pct(service, amount) > service_cap:
            service_bad += 1
    verdict = "OK" if lmi_bad == 0 and admin_bad == 0 and service_bad == 0 else "FIX"
    return _head(pairs) + [
        ("funds", str(len(rows))),
        ("lmi_bad", str(lmi_bad)),
        ("admin_bad", str(admin_bad)),
        ("service_bad", str(service_bad)),
        ("total_cents", _cents(total * 100)),
        ("verdict", verdict),
    ]


def _solve_support(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Support"))
    _need(rules, ("basic", "insurance", "nights"))
    basic = _dec(rules["basic"], "Support")
    insurance = _dec(rules["insurance"], "Support")
    nights = _int(rules["nights"], "Support")
    if basic < 0 or insurance < 0 or nights <= 0:
        raise CardError("Support needs non-negative money and positive nights")
    rows = _recs(pairs, "Parents", 5)
    parsed = []
    combined = Decimal(0)
    for parent, gross_text, net_text, overnight_text, childcare_text in rows:
        gross = _dec(gross_text, "Parents")
        net = _dec(net_text, "Parents")
        overnight = _int(overnight_text, "Parents")
        childcare = _dec(childcare_text, "Parents")
        if gross < 0 or net < 0 or childcare < 0 or not 0 <= overnight <= nights:
            raise CardError("Parents need non-negative income and overnights within the year")
        parsed.append((parent, net, overnight, childcare))
        combined += net
    if combined <= 0:
        raise CardError("Parents must hold a positive combined net income")
    payer = sorted(parsed, key=lambda item: (item[2], item[0]))[0]
    share = payer[1] / combined
    obligation = (
        basic * share
        - basic * Decimal(payer[2]) / Decimal(nights)
        + insurance * share
        + payer[3] * share
    )
    return _head(pairs) + [
        ("parents", str(len(parsed))),
        ("combined_cents", _cents(combined * 100)),
        ("payer", payer[0]),
        ("support_cents", _cents(obligation * 100)),
    ]


def _solve_cip(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Cip"))
    _need(rules, ("years", "tol"))
    years = _int(rules["years"], "Cip")
    tol = _int(rules["tol"], "Cip")
    if years <= 0 or tol < 0:
        raise CardError("Cip needs positive years and a non-negative tolerance")
    rows = _recs(pairs, "Projects", 5)
    unfunded = 0
    deficit = 0
    funded_total = 0
    for project, year_text, cost_text, bond_text, grant_text in rows:
        year = _int(year_text, "Projects")
        cost = _int(cost_text, "Projects")
        bonds = _int(bond_text, "Projects")
        grants = _int(grant_text, "Projects")
        if cost < 0 or bonds < 0 or grants < 0:
            raise CardError("Projects values cannot be negative")
        funded = bonds + grants
        funded_total += funded
        gap = cost - funded
        if gap > tol:
            unfunded += 1
            deficit += gap
    verdict = "OK" if unfunded == 0 else "FIX"
    return _head(pairs) + [
        ("projects", str(len(rows))),
        ("unfunded", str(unfunded)),
        ("deficit_cents", str(deficit * 100)),
        ("funded_cents", str(funded_total * 100)),
        ("verdict", verdict),
    ]


def _solve_citation(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Citation"))
    _need(rules, ("finea", "fineb"))
    fine_a = _int(rules["finea"], "Citation")
    fine_b = _int(rules["fineb"], "Citation")
    rows = _recs(pairs, "Cites", 6)
    bad_statute = 0
    bad_class = 0
    bad_fine = 0
    missing = 0
    total = 0
    for cite, statute, klass, fine_text, badge, court in rows:
        fine = _int(fine_text, "Cites")
        if not STATUTE_RE.match(statute):
            bad_statute += 1
        if klass not in ("A", "B"):
            bad_class += 1
            expected = None
        else:
            expected = fine_a if klass == "A" else fine_b
        if expected is not None and fine != expected:
            bad_fine += 1
        if badge == "-" or court == "-":
            missing += 1
        elif not SHORT_DATE_RE.match(court):
            missing += 1
        if fine < 0:
            raise CardError("Cites fine cannot be negative")
        total += fine
    verdict = "OK" if bad_statute == 0 and bad_class == 0 and bad_fine == 0 and missing == 0 else "FIX"
    return _head(pairs) + [
        ("cites", str(len(rows))),
        ("bad_statute", str(bad_statute)),
        ("bad_class", str(bad_class)),
        ("bad_fine", str(bad_fine)),
        ("missing_fields", str(missing)),
        ("total_fines", str(total)),
        ("verdict", verdict),
    ]


def _solve_rank(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Exam"))
    _need(rules, ("pass",))
    pass_mark = _int(rules["pass"], "Exam")
    rows = _recs(pairs, "Scores", 3)
    scored = []
    for candidate, raw_text, points_text in rows:
        raw = _int(raw_text, "Scores")
        points = _int(points_text, "Scores")
        if raw < 0 or points < 0:
            raise CardError("Scores cannot be negative")
        if points not in (0, 5, 10):
            raise CardError("Scores points must be zero, five or ten")
        if raw >= pass_mark:
            scored.append((candidate, raw, points))
    scored.sort(key=lambda item: (-(item[1] + item[2]), -item[1], item[0]))
    top = scored[0] if scored else ("NONE", 0, 0)
    return _head(pairs) + [
        ("candidates", str(len(rows))),
        ("passing", str(len(scored))),
        ("top_id", top[0]),
        ("top_score", str(top[1] + top[2])),
        ("order", " ".join(item[0] for item in scored) if scored else "NONE"),
        ("verdict", "OK" if scored else "FIX"),
    ]


def _solve_co(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Trades"))
    _need(rules, ("required",))
    required = [part.strip() for part in rules["required"].split(",") if part.strip()]
    if not required:
        raise CardError("Trades needs at least one required trade")
    rows = _recs(pairs, "Checks", 3)
    permits: dict[str, dict[str, str]] = {}
    order: list[str] = []
    for permit, trade, status in rows:
        if trade not in required:
            raise CardError("Checks trade must be one of the required trades")
        if status not in ("pass", "fail"):
            raise CardError("Checks status must be pass or fail")
        if permit not in permits:
            order.append(permit)
            permits[permit] = {}
        permits[permit][trade] = status
    missing = 0
    failed = 0
    for permit in order:
        seen = permits[permit]
        missing += sum(1 for trade in required if trade not in seen)
        failed += sum(1 for status in seen.values() if status == "fail")
    verdict = "OK" if missing == 0 and failed == 0 else "FIX"
    return _head(pairs) + [
        ("permits", str(len(order))),
        ("checks", str(len(rows))),
        ("missing", str(missing)),
        ("failed", str(failed)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "gov-pub-311-pothole-sla-route": _solve_311,
    "gov-pub-ada-curbramp-slope-audit": _solve_ramp,
    "gov-pub-ada-paratransit-otp-qa": _solve_paratransit,
    "gov-pub-aia-g702-g703-payapp": _solve_aia,
    "gov-pub-animal-control-quarantine": _solve_quarantine,
    "gov-pub-backflow-test-compliance": _solve_backflow,
    "gov-pub-bail-bond-forfeit-ledger": _solve_bail,
    "gov-pub-bid-responsive-sam-gate": _solve_bid,
    "gov-pub-biz-license-zoning-gate": _solve_zoning,
    "gov-pub-bldg-permit-fee-schedule": _solve_permit,
    "gov-pub-budget-encumbrance-tie": _solve_budget,
    "gov-pub-bwc-audio-redact-intervals": _solve_redact,
    "gov-pub-campaign-bank-sched-tie": _solve_campaign_bank,
    "gov-pub-campaign-contrib-cap-chk": _solve_contrib,
    "gov-pub-cdbg-home-lmi-cap-audit": _solve_cdbg,
    "gov-pub-child-support-guideline": _solve_support,
    "gov-pub-cip-5yr-funding-balance": _solve_cip,
    "gov-pub-citation-nibrs-statute-qa": _solve_citation,
    "gov-pub-civil-service-vet-rank": _solve_rank,
    "gov-pub-co-final-inspect-gate": _solve_co,
}


def render(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise CardError("the card is empty")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("the card is not valid JSON") from exc
    if not isinstance(card, dict):
        raise CardError("the card must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        raise CardError("the card must have exactly task_id and lines")
    task_id = card["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        raise CardError("task_id must be one of the twenty supported task ids")
    pairs = _parse_lines(card["lines"])
    _check_signature(task_id, pairs)
    answer = answer_rows(task_id, SOLVERS[task_id](pairs))
    lines = [f"{label}: {value}" for label, value in answer]
    return json.dumps({"task_id": task_id, "lines": lines}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file. Output the card as one file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one JSON card with task_id and a lines array.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
