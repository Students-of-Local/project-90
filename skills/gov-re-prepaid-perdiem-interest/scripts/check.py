#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-re real-estate closing card skill.

Layer 1 (runtime) reads only the case input brief, parses it independently,
recomputes every grounded entity, date, record identifier and value with
Decimal math, and compares the candidate result rows against that
recomputation with rule-only FIX lines. It never reads expected output or a
case id.

Layer 2 (grade) runs layer 1, requires the candidate card to equal the case
expected card, and then runs one dedicated grader per task that proves the
expected tie-outs and domain invariants again from the brief.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "gov-re-prepaid-perdiem-interest",
    "gov-re-prepaid-unearned-rent-tie",
    "gov-re-radon-sewer-wdo-extract",
    "gov-re-rent-control-cap-audit",
    "gov-re-rentroll-bank-deposit-tie",
    "gov-re-repair-credit-addendum",
    "gov-re-res-disclosure-checklist",
    "gov-re-reso-mls-schema-lint",
    "gov-re-retail-pct-rent-breakpoint",
    "gov-re-roof-rul-hail-extract",
    "gov-re-rubs-water-trash-alloc",
    "gov-re-seller-finance-note-audit",
    "gov-re-septic-perc-capacity-chk",
    "gov-re-smoke-co-unit-inspect",
    "gov-re-snda-lender-term-match",
    "gov-re-solar-ucc1-payoff-audit",
    "gov-re-special-assessment-split",
    "gov-re-str-municipal-night-cap",
    "gov-re-sublease-profit-split",
    "gov-re-submeter-electric-tie",
)

CUES: dict[str, str] = {
    "prepaid per diem interest": TASK_IDS[0],
    "prepaid rent liability tie": TASK_IDS[1],
    "radon sewer wdo extract": TASK_IDS[2],
    "rent control cap audit": TASK_IDS[3],
    "rentroll deposit batch tie": TASK_IDS[4],
    "repair credit addendum": TASK_IDS[5],
    "lease disclosure checklist": TASK_IDS[6],
    "reso mls schema lint": TASK_IDS[7],
    "retail percentage rent break": TASK_IDS[8],
    "roof rul hail extract": TASK_IDS[9],
    "rubs utility allocation": TASK_IDS[10],
    "seller finance note audit": TASK_IDS[11],
    "septic capacity check": TASK_IDS[12],
    "smoke co unit inspect": TASK_IDS[13],
    "snda lender term match": TASK_IDS[14],
    "solar ucc1 payoff audit": TASK_IDS[15],
    "special assessment split": TASK_IDS[16],
    "str night cap audit": TASK_IDS[17],
    "sublease profit split": TASK_IDS[18],
    "submeter electric tie": TASK_IDS[19],
}

SIGNATURES: dict[str, frozenset[str]] = {
    TASK_IDS[0]: frozenset({"tag:terms", "principal", "rate", "basis", "tag:closings", "closings"}),
    TASK_IDS[1]: frozenset({"tag:tie", "month", "gl", "tag:advances", "advances"}),
    TASK_IDS[2]: frozenset({"tag:limits", "radon", "wdo", "sewer", "tag:reports", "reports"}),
    TASK_IDS[3]: frozenset({"tag:ordinance", "cpi", "base", "max", "exempt", "tag:rentals", "rentals"}),
    TASK_IDS[4]: frozenset({"tag:batch", "expected", "fee", "cutoff", "tag:ledger", "ledger"}),
    TASK_IDS[5]: frozenset({"tag:credit", "price", "ipc", "requested", "tag:bids", "bids"}),
    TASK_IDS[6]: frozenset({"tag:packet", "year", "pages", "state", "tag:docs", "docs"}),
    TASK_IDS[7]: frozenset({"tag:schema", "photos", "interior", "tag:listings", "listings"}),
    TASK_IDS[8]: frozenset({"tag:retail", "rentbase", "overage", "salesyear", "tag:months", "months"}),
    TASK_IDS[9]: frozenset({"tag:roof", "install", "life", "minrul", "tag:slopes", "slopes"}),
    TASK_IDS[10]: frozenset({"tag:utility", "water", "trash", "common", "tag:suites", "suites"}),
    TASK_IDS[11]: frozenset({"tag:note", "balance", "apr", "payment", "start", "tag:payments", "payments"}),
    TASK_IDS[12]: frozenset({"tag:permit", "bedrooms", "gallons", "pumped", "tag:marketers", "marketers"}),
    TASK_IDS[13]: frozenset({"tag:safety", "units", "maxage", "hall", "tag:devices", "devices"}),
    TASK_IDS[14]: frozenset({"tag:abstract", "lndr", "apn", "cure", "lease", "tag:clauses", "clauses"}),
    TASK_IDS[15]: frozenset({"tag:solar", "term", "pmt", "escalate", "ucc", "income", "tag:quotes", "quotes"}),
    TASK_IDS[16]: frozenset({"tag:assessment", "total", "intrate", "installments", "method", "tag:owners", "owners"}),
    TASK_IDS[17]: frozenset({"tag:city", "nightcap", "tot", "stayyear", "tag:stays", "stays"}),
    TASK_IDS[18]: frozenset({"tag:prime", "prime", "ti", "ti_months", "broker", "tag:receipts", "receipts"}),
    TASK_IDS[19]: frozenset({"tag:tariff", "rate1", "rate2", "tier", "common_kwh", "bill", "tag:meters", "meters"}),
}

LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*:\s*(.*)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
PAIR_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _/.-]*?)\s*=\s*(.*)$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
MONTH_DAY_RE = re.compile(r"^\d{2}-\d{2}$")

RESO_STATUS = frozenset({"Active", "Pending", "Closed", "Expired"})
RESO_TYPES = frozenset({"Res", "Land", "Com", "Mfr"})
DOC_TYPES = frozenset({"lead", "radon", "smoke", "co", "flood"})
LEDGER_KINDS = frozenset({"cleared", "nsf", "fee"})
CLAUSE_NAMES = frozenset({"lender", "parcel", "cure", "notice", "lease"})
QUOTE_OPTIONS = frozenset({"buyout", "prepay", "assume"})
STAY_KINDS = frozenset({"nonhost", "hosted"})
METER_DEVICES = frozenset({"smoke", "co"})


class CardFault(Exception):
    """A rule-only card fault."""


def _fault(message: str) -> None:
    raise CardFault(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _clean(line: str) -> str:
    return re.sub(r"^[-*\u2022]\s+", "", line.strip())


def _records(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in text.splitlines():
        line = _clean(raw)
        if not line:
            continue
        if "<" in line or ">" in line:
            _fault("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        if ":" not in line and "=" not in line:
            continue
        if "|" in line and ":" not in line.split("|", 1)[0]:
            left, right = line.split("|", 1)
            match = LABEL_RE.match(right.strip())
            if match is not None and _norm(match.group(1)) == "date":
                out.append({"tag": "entity", "pairs": {"date": match.group(2).strip()}, "scalar": left.strip()})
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


def _signature(records: list[dict[str, Any]]) -> set[str]:
    keys: set[str] = set()
    for record in records:
        tag = str(record["tag"])
        if not tag or tag in {"entity", "task", "task_id"}:
            continue
        keys.add(tag)
        keys.add("tag:" + tag)
        keys.update(str(key) for key in record["pairs"])
    return keys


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


def _month(text: str) -> tuple[int, int]:
    if not MONTH_RE.match(text.strip()):
        _fault("FIX: the month must be written YYYY-MM.")
    year, month = text.strip().split("-")
    number = int(month, 10)
    if number < 1 or number > 12:
        _fault("FIX: the copied month is not a real calendar month.")
    return int(year, 10), number


def _month_day(text: str, year: int) -> dt.date:
    if not MONTH_DAY_RE.match(text.strip()):
        _fault("FIX: every stay date must be written MM-DD.")
    month, day = text.strip().split("-")
    try:
        return dt.date(year, int(month, 10), int(day, 10))
    except ValueError:
        _fault("FIX: a copied stay date is not a real calendar date.")


def _q(value: Decimal, places: int = 2) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int = 2) -> str:
    out = _q(value, places)
    if out == 0:
        out = out.copy_abs()
    return format(out, "f")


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


def _ids(rows: list[list[str]], width: int) -> list[str]:
    out: list[str] = []
    for row in rows:
        if len(row) != width:
            _fault("FIX: every record row must carry the exact field count.")
        if not row[0]:
            _fault("FIX: every record row must carry its identifier.")
        if row[0] in out:
            _fault("FIX: every record identifier must be unique.")
        out.append(row[0])
    return out


def _money(text: str) -> Decimal:
    value = _dec(text)
    if value < 0:
        _fault("FIX: money amounts must not be negative.")
    return value


def _tier_cost(usage: Decimal, rate1: Decimal, rate2: Decimal, tier: Decimal) -> Decimal:
    first = usage if usage < tier else tier
    rest = usage - first
    return first * rate1 + rest * rate2


def _allocate(cents: int, weights: list[Decimal]) -> list[int]:
    total = sum(weights)
    if total <= 0:
        _fault("FIX: the allocation weights must sum above zero.")
    raw = [Decimal(cents) * weight / total for weight in weights]
    parts = [int(value) for value in raw]
    remainder = cents - sum(parts)
    order = sorted(range(len(raw)), key=lambda index: (-(raw[index] - parts[index]), index))
    for index in order[:remainder]:
        parts[index] += 1
    return parts


# --- independent recomputation ---


def _rows_perdiem(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    terms = _pairs(records, "terms")
    principal = _money(_get(terms, "principal"))
    rate = _dec(_get(terms, "rate"))
    basis = _whole(_get(terms, "basis"))
    if principal <= 0 or rate <= 0 or basis not in {360, 365}:
        _fault("FIX: the loan terms are outside their allowed range.")
    daily = principal * rate / 100 / Decimal(basis)
    rows = _atoms(records, "closings")
    _ids(rows, 3)
    total = Decimal(0)
    out = [f"Daily: {_s(daily, 6)}"]
    for ident, date_text, credit_text in rows:
        close = _date(date_text)
        credit = _whole(credit_text)
        if close.day == 1:
            amount = _q(-daily * credit)
        else:
            first_next = (close.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
            amount = _q(daily * (first_next - close).days)
        total += amount
        out.append(f"{ident}: {_s(amount)}")
    out.append(f"Total: {_s(total)}")
    out.append("Verdict: PASS")
    return out


def _rows_prepaid_rent(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    tie = _pairs(records, "tie")
    year, month = _month(_get(tie, "month"))
    gl = _money(_get(tie, "gl"))
    month_end = dt.date(year, month, calendar.monthrange(year, month)[1])
    rows = _atoms(records, "advances")
    _ids(rows, 4)
    total = Decimal(0)
    out: list[str] = []
    for ident, paid_text, amount_text, months_text in rows:
        paid = _date(paid_text)
        amount = _money(amount_text)
        months = _whole(months_text, 1)
        if paid > month_end:
            _fault("FIX: an advance paid date must not fall after the tie month.")
        prepaid = amount - _q(amount / Decimal(months))
        total += prepaid
        out.append(f"{ident}: {_s(prepaid)}")
    out.append(f"GL: {_s(gl)}")
    out.append(f"Subledger: {_s(total)}")
    out.append(f"Variance: {_s(gl - total)}")
    out.append("Verdict: " + ("PASS" if gl == total else "FAIL"))
    return out


def _rows_inspections(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    radon_limit = _dec(_get(limits, "radon"))
    wdo_limit = _whole(_get(limits, "wdo"))
    sewer_limit = _whole(_get(limits, "sewer"))
    rows = _atoms(records, "reports")
    _ids(rows, 4)
    readings: list[Decimal] = []
    actions = 0
    out: list[str] = []
    for ident, system, value_text, section in rows:
        if not re.fullmatch(r"S\d+", section):
            _fault("FIX: every report row must cite a section such as S2.")
        if system == "radon":
            value = _dec(value_text)
            readings.append(value)
            active = value >= radon_limit
        elif system == "wdo":
            active = _whole(value_text) > wdo_limit
        elif system == "sewer":
            active = _whole(value_text) > sewer_limit
        else:
            _fault("FIX: every report system must be radon, wdo or sewer.")
        if active:
            actions += 1
        out.append(f"{ident}: " + ("action" if active else "ok"))
    if not readings:
        _fault("FIX: at least one radon reading is required.")
    out.append(f"Radon: {_s(sum(readings) / Decimal(len(readings)))}")
    out.append(f"Actions: {actions}")
    out.append("Verdict: " + ("FAIL" if actions else "PASS"))
    return out


def _rows_rent_cap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ordinance = _pairs(records, "ordinance")
    cpi = _dec(_get(ordinance, "cpi"))
    base = _dec(_get(ordinance, "base"))
    cap_max = _dec(_get(ordinance, "max"))
    exempt = _whole(_get(ordinance, "exempt"))
    rows = _atoms(records, "rentals")
    _ids(rows, 5)
    violations = 0
    out: list[str] = []
    for ident, year_text, current_text, proposed_text, banked_text in rows:
        built = _whole(year_text)
        current = _money(current_text)
        proposed = _money(proposed_text)
        banked = _dec(banked_text)
        if built < exempt:
            out.append(f"{ident}: exempt")
            continue
        allowed = _q(current * (Decimal(1) + (min(base + cpi, cap_max) + banked) / 100))
        status = "ok" if proposed <= allowed else "fail"
        if status == "fail":
            violations += 1
        out.append(f"{ident}: {_s(allowed)},{status}")
    out.append(f"Violations: {violations}")
    out.append("Verdict: " + ("FAIL" if violations else "PASS"))
    return out


def _rows_deposit_tie(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    batch = _pairs(records, "batch")
    expected = _money(_get(batch, "expected"))
    _money(_get(batch, "fee"))
    cutoff = _date(_get(batch, "cutoff"))
    rows = _atoms(records, "ledger")
    _ids(rows, 4)
    net = Decimal(0)
    unmatched = 0
    out: list[str] = []
    for ident, kind, amount_text, date_text in rows:
        if kind not in LEDGER_KINDS:
            _fault("FIX: every ledger kind must be cleared, nsf or fee.")
        amount = _dec(amount_text)
        _month_day(date_text, cutoff.year)
        if kind == "nsf":
            unmatched += 1
        net += amount
        out.append(f"{ident}: {kind}")
    out.append(f"Net: {_s(net)}")
    out.append(f"Expected: {_s(expected)}")
    out.append(f"Variance: {_s(net - expected)}")
    out.append(f"Unmatched: {unmatched}")
    out.append("Verdict: " + ("PASS" if net == expected and unmatched == 0 else "FAIL"))
    return out


def _rows_repair_credit(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    credit = _pairs(records, "credit")
    price = _money(_get(credit, "price"))
    ipc = _whole(_get(credit, "ipc"))
    requested = _money(_get(credit, "requested"))
    if ipc not in {3, 6, 9}:
        _fault("FIX: the lender IPC cap must be 3, 6 or 9 percent.")
    rows = _atoms(records, "bids")
    _ids(rows, 3)
    total = Decimal(0)
    out: list[str] = []
    for ident, amount_text, ref in rows:
        amount = _money(amount_text)
        if not re.fullmatch(r"R\d+", ref):
            _fault("FIX: every bid must cite an inspection reference such as R1.")
        total += amount
        out.append(f"{ident}: {_s(amount)}")
    cap = _q(price * Decimal(ipc) / 100)
    allowable = min(requested, cap, total)
    overage = requested - allowable
    if overage < 0:
        overage = Decimal(0)
    out.append(f"Bids: {_s(total)}")
    out.append(f"Cap: {_s(cap)}")
    out.append(f"Allowable: {_s(allowable)}")
    out.append(f"Overage: {_s(overage)}")
    out.append("Verdict: " + ("PASS" if requested <= cap and requested <= total else "FAIL"))
    return out


def _rows_disclosures(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    packet = _pairs(records, "packet")
    year = _whole(_get(packet, "year"))
    pages = _whole(_get(packet, "pages"), 1)
    state = _get(packet, "state").upper()
    required = {"radon", "smoke"}
    if year < 1978:
        required.add("lead")
    if state in {"CA", "IL", "NJ"}:
        required.add("radon")
    rows = _atoms(records, "docs")
    _ids(rows, 4)
    seen: set[str] = set()
    failures = 0
    out: list[str] = []
    for ident, doc, page_text, signed in rows:
        if doc not in DOC_TYPES:
            _fault("FIX: every document type must be lead, radon, smoke, co or flood.")
        page = _whole(page_text, 1)
        if page > pages:
            _fault("FIX: a cited disclosure page must not exceed the packet page count.")
        seen.add(doc)
        ok = signed == "signed"
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("ok" if ok else "fail"))
    missing = len(required - seen)
    out.append(f"Required: {len(required)}")
    out.append(f"Missing: {missing}")
    out.append("Verdict: " + ("PASS" if not failures and missing == 0 else "FAIL"))
    return out


def _rows_reso(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    schema = _pairs(records, "schema")
    photos = _whole(_get(schema, "photos"), 1)
    interior_min = _whole(_get(schema, "interior"), 1)
    rows = _atoms(records, "listings")
    _ids(rows, 8)
    valid = 0
    issues = 0
    out: list[str] = []
    for ident, status, ptype, subdivision, lat_text, lon_text, inside_text, outside_text in rows:
        count = 0
        if status not in RESO_STATUS:
            count += 1
        if ptype not in RESO_TYPES:
            count += 1
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]*", subdivision):
            count += 1
        lat = _dec(lat_text)
        lon = _dec(lon_text)
        if lat < 18 or lat > 72:
            count += 1
        if lon < -180 or lon > -66:
            count += 1
        inside = _whole(inside_text)
        outside = _whole(outside_text)
        if inside < interior_min:
            count += 1
        if outside < 4:
            count += 1
        if inside + outside < photos:
            count += 1
        issues += count
        if count == 0:
            valid += 1
        out.append(f"{ident}: " + ("valid" if count == 0 else "fail"))
    out.append(f"Valid: {valid}")
    out.append(f"Issues: {issues}")
    out.append("Verdict: " + ("PASS" if issues == 0 else "FAIL"))
    return out


def _rows_percentage_rent(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    retail = _pairs(records, "retail")
    rentbase = _money(_get(retail, "rentbase"))
    overage_pct = _dec(_get(retail, "overage"))
    year = _whole(_get(retail, "salesyear"))
    if year != as_of.year:
        _fault("FIX: the sales year must match the brief date year.")
    break_month = _q(rentbase / (overage_pct / 100) / 12)
    rows = _atoms(records, "months")
    _ids(rows, 3)
    annual = Decimal(0)
    out: list[str] = []
    for ident, sales_text, exclusions_text in rows:
        sales = _money(sales_text)
        exclusions = _money(exclusions_text)
        if exclusions > sales:
            _fault("FIX: permitted exclusions must not exceed gross sales.")
        taxable = sales - exclusions
        overage = _q((taxable - break_month) * overage_pct / 100) if taxable > break_month else Decimal(0)
        annual += overage
        out.append(f"{ident}: {_s(overage)}")
    out.append(f"Break: {_s(break_month)}")
    out.append(f"Annual: {_s(annual)}")
    out.append("Verdict: PASS")
    return out


def _rows_roof(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    roof = _pairs(records, "roof")
    install = _whole(_get(roof, "install"), 1900)
    life = _whole(_get(roof, "life"), 1)
    min_rul = _whole(_get(roof, "minrul"))
    if install > as_of.year:
        _fault("FIX: the roof install year must not be after the brief date.")
    rul = life - (as_of.year - install)
    rows = _atoms(records, "slopes")
    _ids(rows, 3)
    hits_total = 0
    actions = 0
    out: list[str] = []
    for ident, squares_text, hits_text in rows:
        squares = _whole(squares_text, 1)
        hits = _whole(hits_text)
        ratio = _q(Decimal(hits) / Decimal(squares))
        if ratio >= Decimal("2.0"):
            actions += 1
        hits_total += hits
        out.append(f"{ident}: {_s(ratio)}")
    out.append(f"Rul: {rul}")
    out.append(f"Hits: {hits_total}")
    out.append(f"Action: {actions}")
    out.append("Verdict: " + ("FAIL" if rul < min_rul or actions else "PASS"))
    return out


def _rows_rubs(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    utility = _pairs(records, "utility")
    water = _money(_get(utility, "water"))
    trash = _money(_get(utility, "trash"))
    common_pct = _dec(_get(utility, "common"))
    if common_pct < 0 or common_pct > 100:
        _fault("FIX: the common-area percentage must be between 0 and 100.")
    net = _q((water + trash) * (Decimal(100) - common_pct) / 100)
    rows = _atoms(records, "suites")
    _ids(rows, 3)
    weights: list[Decimal] = []
    for ident, sqft_text, occupants_text in rows:
        weights.append(Decimal(_whole(sqft_text, 1) * _whole(occupants_text, 1)))
    cents = int(net * 100)
    parts = _allocate(cents, weights)
    out: list[str] = []
    for ident, part in zip(_ids(rows, 3), parts):
        out.append(f"{ident}: {_s(Decimal(part) / 100)}")
    out.append(f"Net: {_s(net)}")
    out.append(f"Allocated: {_s(Decimal(sum(parts)) / 100)}")
    out.append("Verdict: " + ("PASS" if sum(parts) == cents else "FAIL"))
    return out


def _rows_note(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    note = _pairs(records, "note")
    balance = _money(_get(note, "balance"))
    apr = _dec(_get(note, "apr"))
    payment = _money(_get(note, "payment"))
    start = _date(_get(note, "start"))
    rows = _atoms(records, "payments")
    _ids(rows, 4)
    entries: list[tuple[dt.date, str, Decimal, Decimal]] = []
    for ident, date_text, amount_text, fee_text in rows:
        paid = _month_day(date_text, start.year)
        amount = _money(amount_text)
        fee = _money(fee_text)
        if paid < start:
            _fault("FIX: a payment date must not fall before the note start.")
        entries.append((paid, ident, amount, fee))
    entries.sort(key=lambda item: item[0])
    if len({entry[0] for entry in entries}) != len(entries):
        _fault("FIX: every payment date must be unique.")
    interest_total = Decimal(0)
    fee_total = Decimal(0)
    out: list[str] = []
    for paid, ident, amount, fee in entries:
        interest = _q(balance * apr / 100 / 12)
        if amount < fee + interest:
            _fault("FIX: every payment must cover its fee and accrued interest.")
        principal = amount - fee - interest
        if principal > balance:
            _fault("FIX: a payment must not overpay the remaining principal.")
        balance -= principal
        interest_total += interest
        fee_total += fee
        out.append(f"{ident}: {_s(principal)}")
    out.append(f"Interest: {_s(interest_total)}")
    out.append(f"Fees: {_s(fee_total)}")
    out.append(f"Payoff: {_s(balance)}")
    out.append("Verdict: PASS")
    return out


def _rows_septic(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    permit = _pairs(records, "permit")
    bedrooms = _whole(_get(permit, "bedrooms"), 1)
    gallons = _whole(_get(permit, "gallons"), 1)
    pumped = _date(_get(permit, "pumped"))
    if gallons < 250 * bedrooms + 500:
        _fault("FIX: the permitted tank must meet the minimum gallon rating.")
    age = (as_of - pumped).days
    if age < 0:
        _fault("FIX: the pump-out date must not fall after the brief date.")
    pump_ok = age <= 1095
    rows = _atoms(records, "marketers")
    _ids(rows, 2)
    failures = 0
    out: list[str] = []
    for ident, beds_text in rows:
        ok = _whole(beds_text, 1) <= bedrooms and pump_ok
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("pass" if ok else "fail"))
    out.append(f"Capacity: {bedrooms}")
    out.append(f"Gallons: {gallons}")
    out.append(f"PumpAge: {age}")
    out.append("Verdict: " + ("FAIL" if failures else "PASS"))
    return out


def _rows_safety(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    safety = _pairs(records, "safety")
    expected_units = _whole(_get(safety, "units"), 1)
    max_age = _whole(_get(safety, "maxage"), 1)
    hall = _whole(_get(safety, "hall"))
    rows = _atoms(records, "devices")
    _ids(rows, 5)
    expired = 0
    failures = 0
    out: list[str] = []
    for ident, device, year_text, required_text, placed_text in rows:
        if device not in METER_DEVICES:
            _fault("FIX: every detector device must be smoke or co.")
        made = _whole(year_text, 1900)
        age = as_of.year - made
        if made > as_of.year:
            _fault("FIX: a detector year must not be after the brief date.")
        required = _whole(required_text, 1)
        placed = _whole(placed_text)
        if age > max_age:
            expired += 1
        ok = age <= max_age and placed >= required and required >= hall
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("pass" if ok else "fail"))
    missing = expected_units - len(rows)
    if missing < 0:
        _fault("FIX: the device rows must not exceed the expected unit count.")
    out.append(f"Missing: {missing}")
    out.append(f"Expired: {expired}")
    out.append("Verdict: " + ("FAIL" if failures or missing or expired else "PASS"))
    return out


def _rows_snda(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    abstract = _pairs(records, "abstract")
    source = {
        "lender": _get(abstract, "lndr"),
        "parcel": _get(abstract, "apn"),
        "cure": _get(abstract, "cure"),
        "lease": _get(abstract, "lease"),
    }
    _whole(source["cure"])
    _date(source["lease"])
    rows = _atoms(records, "clauses")
    _ids(rows, 4)
    mismatches = 0
    out: list[str] = []
    for ident, clause, draft, cited in rows:
        if clause not in CLAUSE_NAMES:
            _fault("FIX: every clause must be lender, parcel, cure, notice or lease.")
        ok = draft == cited
        if clause in source:
            ok = ok and cited == source[clause]
        if clause == "cure":
            ok = ok and _whole(draft) == _whole(cited)
        if not ok:
            mismatches += 1
        out.append(f"{ident}: " + ("match" if ok else "mismatch"))
    out.append(f"Mismatch: {mismatches}")
    out.append("Verdict: " + ("FAIL" if mismatches else "PASS"))
    return out


def _rows_solar(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    solar = _pairs(records, "solar")
    term = _whole(_get(solar, "term"), 1)
    pmt = _money(_get(solar, "pmt"))
    escalate = _dec(_get(solar, "escalate"))
    ucc = _money(_get(solar, "ucc"))
    income = _money(_get(solar, "income"))
    remaining = Decimal(0)
    factor = Decimal(1) + escalate / 100
    for index in range(term):
        remaining += pmt * (factor ** (index // 12))
    rows = _atoms(records, "quotes")
    _ids(rows, 3)
    out: list[str] = []
    best_id = ""
    best_cash: Decimal | None = None
    for ident, option, amount_text in rows:
        if option not in QUOTE_OPTIONS:
            _fault("FIX: every solar option must be buyout, prepay or assume.")
        cash = _money(amount_text) + (Decimal(0) if option == "assume" else ucc)
        if best_cash is None or cash < best_cash:
            best_cash = cash
            best_id = ident
        out.append(f"{ident}: {_s(cash)}")
    out.append(f"Remaining: {_s(remaining)}")
    out.append(f"Dti: {_s(pmt / income * 100)}")
    out.append(f"Best: {best_id}")
    out.append("Verdict: " + ("PASS" if best_cash is not None and best_cash <= remaining else "FAIL"))
    return out


def _rows_assessment(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    assessment = _pairs(records, "assessment")
    total = _money(_get(assessment, "total"))
    intrate = _dec(_get(assessment, "intrate"))
    installments = _whole(_get(assessment, "installments"), 1)
    method = _get(assessment, "method")
    if method not in {"share", "equal"}:
        _fault("FIX: the assessment method must be share or equal.")
    rows = _atoms(records, "owners")
    _ids(rows, 2)
    weights = [_dec(share_text) for ident, share_text in rows]
    if method == "share":
        if sum(weights) != 100:
            _fault("FIX: owner shares must sum to 100 percent.")
    else:
        weights = [Decimal(1) for _ in rows]
    cents = int(total * 100)
    parts = _allocate(cents, weights)
    monthly_rate = intrate / 100 / 12
    installment_total = Decimal(0)
    out: list[str] = []
    for ident, part in zip(_ids(rows, 2), parts):
        amount = Decimal(part) / 100
        if monthly_rate == 0:
            monthly = _q(amount / Decimal(installments))
        else:
            monthly = _q(amount * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-installments)))
        installment_total += monthly * installments
        out.append(f"{ident}: {_s(amount)}")
    out.append(f"Lump: {_s(total)}")
    out.append(f"Installment: {_s(installment_total)}")
    out.append(f"Interest: {_s(installment_total - Decimal(cents) / 100)}")
    out.append("Verdict: " + ("PASS" if sum(parts) == cents else "FAIL"))
    return out


def _rows_str_cap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    city = _pairs(records, "city")
    cap = _whole(_get(city, "nightcap"), 1)
    tax_rate = _dec(_get(city, "tot"))
    year = _whole(_get(city, "stayyear"))
    if year != as_of.year:
        _fault("FIX: the permit year must match the brief date year.")
    rows = _atoms(records, "stays")
    _ids(rows, 5)
    nights_total = 0
    revenue = Decimal(0)
    out: list[str] = []
    for ident, start_text, end_text, rate_text, kind in rows:
        if kind not in STAY_KINDS:
            _fault("FIX: every stay kind must be nonhost or hosted.")
        start = _month_day(start_text, year)
        end = _month_day(end_text, year)
        nights = (end - start).days
        if nights <= 0:
            _fault("FIX: every stay must end after it starts.")
        revenue += _money(rate_text) * nights
        if kind == "nonhost":
            nights_total += nights
        out.append(f"{ident}: {nights}")
    over = nights_total - cap
    if over < 0:
        over = 0
    out.append(f"Nights: {nights_total}")
    out.append(f"Over: {over}")
    out.append(f"Tax: {_s(revenue * tax_rate / 100)}")
    out.append("Verdict: " + ("PASS" if nights_total <= cap else "FAIL"))
    return out


def _rows_sublease(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    prime = _pairs(records, "prime")
    rent = _money(_get(prime, "prime"))
    ti = _money(_get(prime, "ti"))
    ti_months = _whole(_get(prime, "ti_months"), 1)
    broker = _money(_get(prime, "broker"))
    rows = _atoms(records, "receipts")
    _ids(rows, 2)
    gross = Decimal(0)
    out: list[str] = []
    for ident, amount_text in rows:
        amount = _money(amount_text)
        gross += amount
        out.append(f"{ident}: {_s(amount)}")
    count = Decimal(len(rows))
    costs = rent * count + _q(ti * count / Decimal(ti_months)) + broker
    net = gross - costs
    landlord = _q(net / 2)
    tenant = net - landlord
    out.append(f"Gross: {_s(gross)}")
    out.append(f"Costs: {_s(costs)}")
    out.append(f"Net: {_s(net)}")
    out.append(f"Landlord: {_s(landlord)}")
    out.append(f"Tenant: {_s(tenant)}")
    out.append("Verdict: " + ("PASS" if landlord + tenant == net else "FAIL"))
    return out


def _rows_submeter(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    tariff = _pairs(records, "tariff")
    rate1 = _dec(_get(tariff, "rate1"))
    rate2 = _dec(_get(tariff, "rate2"))
    tier = _dec(_get(tariff, "tier"))
    common_kwh = _dec(_get(tariff, "common_kwh"))
    bill = _money(_get(tariff, "bill"))
    rows = _atoms(records, "meters")
    _ids(rows, 3)
    unit_kwh = Decimal(0)
    expected = Decimal(0)
    out: list[str] = []
    for ident, start_text, end_text in rows:
        start = _dec(start_text)
        end = _dec(end_text)
        if end < start:
            _fault("FIX: every meter reading must be monotonic.")
        usage = end - start
        cost = _q(_tier_cost(usage, rate1, rate2, tier))
        unit_kwh += usage
        expected += cost
        out.append(f"{ident}: {_s(usage, 0)},{_s(cost)}")
    expected += _q(common_kwh * rate2)
    out.append(f"Kwh: {_s(unit_kwh + common_kwh, 0)}")
    out.append(f"Expected: {_s(expected)}")
    out.append(f"Variance: {_s(bill - expected)}")
    out.append("Verdict: " + ("PASS" if bill == expected else "FAIL"))
    return out


ROWS: dict[str, Any] = {
    TASK_IDS[0]: _rows_perdiem,
    TASK_IDS[1]: _rows_prepaid_rent,
    TASK_IDS[2]: _rows_inspections,
    TASK_IDS[3]: _rows_rent_cap,
    TASK_IDS[4]: _rows_deposit_tie,
    TASK_IDS[5]: _rows_repair_credit,
    TASK_IDS[6]: _rows_disclosures,
    TASK_IDS[7]: _rows_reso,
    TASK_IDS[8]: _rows_percentage_rent,
    TASK_IDS[9]: _rows_roof,
    TASK_IDS[10]: _rows_rubs,
    TASK_IDS[11]: _rows_note,
    TASK_IDS[12]: _rows_septic,
    TASK_IDS[13]: _rows_safety,
    TASK_IDS[14]: _rows_snda,
    TASK_IDS[15]: _rows_solar,
    TASK_IDS[16]: _rows_assessment,
    TASK_IDS[17]: _rows_str_cap,
    TASK_IDS[18]: _rows_sublease,
    TASK_IDS[19]: _rows_submeter,
}


def cue_task(records: list[dict[str, Any]]) -> str:
    for record in records:
        if record["tag"] == "task":
            cue = record["scalar"] or next(iter(record["pairs"].values()), "")
            text = _norm(cue).replace("_", " ")
            if text in CUES:
                return CUES[text]
            compact = _norm(cue)
            for task in TASK_IDS:
                if compact == _norm(task):
                    return task
    keys = _signature(records)
    matches = [task for task in TASK_IDS if SIGNATURES[task] <= keys]
    if len(matches) == 1:
        return matches[0]
    _fault("FIX: the first copied line must carry a known Task cue.")


def expected_rows(text: str) -> tuple[str, list[str]]:
    records = _records(text)
    task = cue_task(records)
    entity, as_of = _entity(records)
    lines = [f"Entity: {entity}", f"Date: {as_of.isoformat()}", *ROWS[task](records, as_of)]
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
    if not set(card) <= {"task_id", "lines", "proof"}:
        _fault("FIX: use only task_id, lines and the optional proof key.")
    if "proof" in card and not isinstance(card["proof"], str):
        _fault("FIX: the proof value must be a string.")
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
        return ["FIX: task_id does not match the Task cue and line-key signature."]
    entity, as_of = _entity(_records(text))
    if rows.get("entity") != entity:
        return ["FIX: the Entity row does not copy the brief entity exactly."]
    if rows.get("date") != as_of.isoformat():
        return ["FIX: the Date row does not copy the brief date exactly."]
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
    rows = {
        _norm(match.group(1)): match.group(2).strip()
        for line in expected["lines"]
        if (match := LABEL_RE.match(line)) is not None
    }
    task, recomputed = expected_rows(str(case.get("input", "")))
    if task != expected.get("task_id") or recomputed != expected["lines"]:
        return ["FAIL: the expected card does not tie out to the brief."]
    return GRADERS[task](rows, _records(str(case.get("input", ""))), _entity(_records(str(case.get("input", ""))))[1])


def _d(rows: dict[str, str], key: str) -> Decimal:
    return Decimal(rows[key])


def _record_values(rows: dict[str, str], labels: list[str]) -> Decimal:
    total = Decimal(0)
    for label in labels:
        total += Decimal(rows[label])
    return total


def _grade_perdiem(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ids = _ids(_atoms(records, "closings"), 3)
    total = _record_values(rows, [ident.lower() for ident in ids])
    if _d(rows, "total") != total:
        return ["FAIL: the closing amounts do not tie to the total."]
    if _d(rows, "daily") <= 0:
        return ["FAIL: the per-diem amount is not positive."]
    return []


def _grade_prepaid(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ids = _ids(_atoms(records, "advances"), 4)
    total = _record_values(rows, [ident.lower() for ident in ids])
    if _d(rows, "subledger") != total:
        return ["FAIL: the advance rows do not sum to the subledger."]
    if _d(rows, "variance") != _d(rows, "gl") - total:
        return ["FAIL: the variance does not equal GL minus the subledger."]
    if rows["verdict"] != ("PASS" if _d(rows, "variance") == 0 else "FAIL"):
        return ["FAIL: the verdict does not follow the variance."]
    return []


def _grade_inspections(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    actions = sum(1 for key, value in rows.items() if value == "action")
    if actions != int(rows["actions"]):
        return ["FAIL: the action count does not match the flagged reports."]
    if rows["verdict"] != ("FAIL" if actions else "PASS"):
        return ["FAIL: the verdict does not follow the action count."]
    return []


def _grade_rent_cap(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    failures = sum(1 for value in rows.values() if value.endswith(",fail"))
    if failures != int(rows["violations"]):
        return ["FAIL: the violation count does not match the unit rows."]
    if rows["verdict"] != ("FAIL" if failures else "PASS"):
        return ["FAIL: the verdict does not follow the violations."]
    return []


def _grade_deposit(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    net = Decimal(0)
    nsf = 0
    for ident, kind, amount, date_text in _atoms(records, "ledger"):
        net += Decimal(amount)
        if kind == "nsf":
            nsf += 1
    if _d(rows, "net") != net:
        return ["FAIL: the net deposit amount does not tie to the ledger."]
    if _d(rows, "variance") != net - _d(rows, "expected"):
        return ["FAIL: the variance does not equal net minus expected."]
    if int(rows["unmatched"]) != nsf:
        return ["FAIL: the unmatched count does not equal the NSF reversals."]
    return []


def _grade_repair(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    bids = _record_values(rows, [ident.lower() for ident, amount, ref in _atoms(records, "bids")])
    if _d(rows, "bids") != bids:
        return ["FAIL: the bid rows do not sum to the bid total."]
    credit = _pairs(records, "credit")
    cap = _q(_money(_get(credit, "price")) * Decimal(_whole(_get(credit, "ipc"))) / 100)
    if _d(rows, "cap") != cap:
        return ["FAIL: the credit cap does not tie to the price and IPC percent."]
    allowable = min(_money(_get(credit, "requested")), cap, bids)
    if _d(rows, "allowable") != allowable:
        return ["FAIL: the allowable credit is not the least of request, cap and bids."]
    return []


def _grade_disclosures(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    seen = {doc for ident, doc, page, signed in _atoms(records, "docs")}
    packet = _pairs(records, "packet")
    required = {"radon", "smoke"}
    if _whole(_get(packet, "year")) < 1978:
        required.add("lead")
    if _get(packet, "state").upper() in {"CA", "IL", "NJ"}:
        required.add("radon")
    if int(rows["required"]) != len(required):
        return ["FAIL: the required document count does not follow the packet rules."]
    if int(rows["missing"]) != len(required - seen):
        return ["FAIL: the missing document count does not match the packet."]
    return []


def _grade_reso(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    fails = sum(1 for value in rows.values() if value == "fail")
    if fails != len(_atoms(records, "listings")) - int(rows["valid"]):
        return ["FAIL: the valid count does not tie to the listing rows."]
    if int(rows["issues"]) < fails:
        return ["FAIL: the issue count is below the failing listing count."]
    return []


def _grade_percentage(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    months = _ids(_atoms(records, "months"), 3)
    annual = _record_values(rows, [ident.lower() for ident in months])
    if _d(rows, "annual") != annual:
        return ["FAIL: the month overages do not sum to the annual overage."]
    retail = _pairs(records, "retail")
    expected_break = _q(_money(_get(retail, "rentbase")) / (_dec(_get(retail, "overage")) / 100) / 12)
    if _d(rows, "break") != expected_break:
        return ["FAIL: the breakpoint does not tie to base rent and overage percent."]
    return []


def _grade_roof(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    hits = sum(_whole(item[2]) for item in _atoms(records, "slopes"))
    if int(rows["hits"]) != hits:
        return ["FAIL: the hail hit total does not tie to the slope rows."]
    actions = sum(1 for key, value in rows.items() if key in {item[0].lower() for item in _atoms(records, "slopes")} and _d(rows, key) >= Decimal("2.0"))
    if int(rows["action"]) != actions:
        return ["FAIL: the action count does not match slopes at two hits per square."]
    return []


def _grade_rubs(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    utility = _pairs(records, "utility")
    net = _q((_money(_get(utility, "water")) + _money(_get(utility, "trash"))) * (Decimal(100) - _dec(_get(utility, "common"))) / 100)
    if _d(rows, "net") != net:
        return ["FAIL: the net utility amount does not tie to the master bill."]
    ids = _ids(_atoms(records, "suites"), 3)
    allocated = _record_values(rows, [ident.lower() for ident in ids])
    if allocated != _d(rows, "allocated") or allocated != net:
        return ["FAIL: the unit allocations do not sum to the net utility amount."]
    return []


def _grade_note(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    note = _pairs(records, "note")
    balance = _money(_get(note, "balance"))
    ids = _ids(_atoms(records, "payments"), 4)
    principal = _record_values(rows, [ident.lower() for ident in ids])
    if _d(rows, "payoff") != balance - principal:
        return ["FAIL: the payoff does not equal the note balance less principal paid."]
    if _d(rows, "interest") < 0 or _d(rows, "fees") < 0:
        return ["FAIL: the interest or fee total is negative."]
    return []


def _grade_septic(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    permit = _pairs(records, "permit")
    bedrooms = _whole(_get(permit, "bedrooms"))
    if int(rows["capacity"]) != bedrooms:
        return ["FAIL: the capacity does not copy the permitted bedroom rating."]
    if _whole(_get(permit, "gallons")) < 250 * bedrooms + 500:
        return ["FAIL: the permitted tank is below the minimum gallon rating."]
    age = (as_of - _date(_get(permit, "pumped"))).days
    if int(rows["pumpage"]) != age:
        return ["FAIL: the pump age does not tie to the pump-out date."]
    return []


def _grade_safety(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    devices = _atoms(records, "devices")
    safety = _pairs(records, "safety")
    if int(rows["missing"]) != _whole(_get(safety, "units")) - len(devices):
        return ["FAIL: the missing unit count does not match the device rows."]
    expired = sum(1 for item in devices if as_of.year - _whole(item[2], 1900) > _whole(_get(safety, "maxage")))
    if int(rows["expired"]) != expired:
        return ["FAIL: the expired detector count does not tie to the manufacture years."]
    return []


def _grade_snda(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    mismatches = sum(1 for value in rows.values() if value == "mismatch")
    if mismatches != int(rows["mismatch"]):
        return ["FAIL: the mismatch count does not match the clause rows."]
    if rows["verdict"] != ("FAIL" if mismatches else "PASS"):
        return ["FAIL: the verdict does not follow the mismatch count."]
    return []


def _grade_solar(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    solar = _pairs(records, "solar")
    term = _whole(_get(solar, "term"))
    pmt = _money(_get(solar, "pmt"))
    factor = Decimal(1) + _dec(_get(solar, "escalate")) / 100
    remaining = sum((pmt * (factor ** (index // 12)) for index in range(term)), Decimal(0))
    if _d(rows, "remaining") != _q(remaining):
        return ["FAIL: the remaining payments do not tie to the escalated schedule."]
    if _d(rows, "dti") != _q(pmt / _money(_get(solar, "income")) * 100):
        return ["FAIL: the DTI impact does not tie to payment over income."]
    return []


def _grade_assessment(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ids = _ids(_atoms(records, "owners"), 2)
    allocated = _record_values(rows, [ident.lower() for ident in ids])
    if allocated != _d(rows, "lump"):
        return ["FAIL: the unit allocations do not sum to the assessment total."]
    if _d(rows, "interest") != _d(rows, "installment") - _d(rows, "lump"):
        return ["FAIL: the installment interest does not tie to the payment schedule."]
    return []


def _grade_str(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    city = _pairs(records, "city")
    year = _whole(_get(city, "stayyear"))
    nights = 0
    revenue = Decimal(0)
    for ident, start_text, end_text, rate_text, kind in _atoms(records, "stays"):
        count = (_month_day(end_text, year) - _month_day(start_text, year)).days
        revenue += _money(rate_text) * count
        if kind == "nonhost":
            nights += count
    if int(rows["nights"]) != nights:
        return ["FAIL: the non-hosted night count does not tie to the stays."]
    if int(rows["over"]) != max(0, nights - _whole(_get(city, "nightcap"))):
        return ["FAIL: the over-cap night count does not follow the permit cap."]
    if _d(rows, "tax") != _q(revenue * _dec(_get(city, "tot")) / 100):
        return ["FAIL: the occupancy tax does not tie to stay revenue."]
    return []


def _grade_sublease(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ids = _ids(_atoms(records, "receipts"), 2)
    gross = _record_values(rows, [ident.lower() for ident in ids])
    if _d(rows, "gross") != gross:
        return ["FAIL: the receipt rows do not sum to gross receipts."]
    if _d(rows, "net") != gross - _d(rows, "costs"):
        return ["FAIL: net profit does not equal gross less costs."]
    if _d(rows, "landlord") + _d(rows, "tenant") != _d(rows, "net"):
        return ["FAIL: the profit shares do not sum to net profit."]
    if _d(rows, "landlord") != _q(_d(rows, "net") / 2):
        return ["FAIL: the landlord share is not one half of net profit."]
    return []


def _grade_submeter(rows: dict[str, str], records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    meters = _atoms(records, "meters")
    total = Decimal(0)
    for ident, start_text, end_text in meters:
        usage = _dec(end_text) - _dec(start_text)
        total += usage
        if Decimal(rows[ident.lower()].split(",")[-1]) < 0:
            return ["FAIL: a meter cost is negative."]
    tariff = _pairs(records, "tariff")
    total += _dec(_get(tariff, "common_kwh"))
    if _d(rows, "kwh") != total:
        return ["FAIL: the total kWh does not tie to the meters and common usage."]
    if _d(rows, "variance") != _money(_get(tariff, "bill")) - _d(rows, "expected"):
        return ["FAIL: the variance does not equal the bill less expected cost."]
    return []


GRADERS: dict[str, Any] = {
    TASK_IDS[0]: _grade_perdiem,
    TASK_IDS[1]: _grade_prepaid,
    TASK_IDS[2]: _grade_inspections,
    TASK_IDS[3]: _grade_rent_cap,
    TASK_IDS[4]: _grade_deposit,
    TASK_IDS[5]: _grade_repair,
    TASK_IDS[6]: _grade_disclosures,
    TASK_IDS[7]: _grade_reso,
    TASK_IDS[8]: _grade_percentage,
    TASK_IDS[9]: _grade_roof,
    TASK_IDS[10]: _grade_rubs,
    TASK_IDS[11]: _grade_note,
    TASK_IDS[12]: _grade_septic,
    TASK_IDS[13]: _grade_safety,
    TASK_IDS[14]: _grade_snda,
    TASK_IDS[15]: _grade_solar,
    TASK_IDS[16]: _grade_assessment,
    TASK_IDS[17]: _grade_str,
    TASK_IDS[18]: _grade_sublease,
    TASK_IDS[19]: _grade_submeter,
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
