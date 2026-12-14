#!/usr/bin/env python3
"""Deterministic renderer for the gov-re real-estate closing card skill.

The model copies one four-line brief into a two-key JSON card: task_id and
lines. This renderer parses the copied lines, verifies the Task cue and the
line-key signature, dispatches to one of twenty dedicated solvers, and prints
canonical compact JSON with the grounded result rows and a short proof digest.

The twenty solvers cover:
1.  prepaid per-diem mortgage interest and odd-day credits
2.  prepaid rent liability tie-out
3.  radon, sewer and WDO inspection extraction
4.  rent-control renewal cap with banked increases
5.  rent-roll and bank deposit batch tie-out
6.  repair credit addendum against the lender IPC cap
7.  residential lease disclosure checklist
8.  RESO Data Dictionary listing lint
9.  retail percentage-rent natural breakpoint
10. roof remaining useful life and hail hits per square
11. RUBS water and trash allocation with penny rounding
12. seller-finance note payment waterfall and payoff
13. septic permit bedroom and gallon capacity audit
14. smoke and CO detector unit inspection
15. SNDA draft against lease and loan abstract
16. solar lease buyout and UCC-1 payoff audit
17. HOA special assessment split and installment
18. short-term rental night cap and occupancy tax
19. sublease net profit and landlord split
20. submeter electric reconciliation to the master bill

Every invalid card exits 1 with a rule-only FIX line. The renderer never reads
eval data and never invents a value the model did not copy.
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import hashlib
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

CARD_KEYS = frozenset({"task_id", "lines"})
GENERIC_TAGS = frozenset({"entity", "task", "task_id"})

CUES: dict[str, str] = {
    TASK_IDS[0]: "prepaid per diem interest",
    TASK_IDS[1]: "prepaid rent liability tie",
    TASK_IDS[2]: "radon sewer wdo extract",
    TASK_IDS[3]: "rent control cap audit",
    TASK_IDS[4]: "rentroll deposit batch tie",
    TASK_IDS[5]: "repair credit addendum",
    TASK_IDS[6]: "lease disclosure checklist",
    TASK_IDS[7]: "reso mls schema lint",
    TASK_IDS[8]: "retail percentage rent break",
    TASK_IDS[9]: "roof rul hail extract",
    TASK_IDS[10]: "rubs utility allocation",
    TASK_IDS[11]: "seller finance note audit",
    TASK_IDS[12]: "septic capacity check",
    TASK_IDS[13]: "smoke co unit inspect",
    TASK_IDS[14]: "snda lender term match",
    TASK_IDS[15]: "solar ucc1 payoff audit",
    TASK_IDS[16]: "special assessment split",
    TASK_IDS[17]: "str night cap audit",
    TASK_IDS[18]: "sublease profit split",
    TASK_IDS[19]: "submeter electric tie",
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


class CardError(Exception):
    """A rule-only card fault."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _clean(line: str) -> str:
    return re.sub(r"^[-*\u2022]\s+", "", line.strip())


def parse_lines(lines: Any) -> list[dict[str, Any]]:
    """Tolerant parse of copied lines into tagged records with key/value pairs."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list):
        return []
    records: list[dict[str, Any]] = []
    for raw in lines:
        if not isinstance(raw, str):
            continue
        line = _clean(raw)
        if not line:
            continue
        if "<" in line or ">" in line:
            _fail("FIX: copy real data lines from the brief, never angle-bracket placeholders.")
        if ":" not in line and "=" not in line:
            continue
        if "|" in line and ":" not in line.split("|", 1)[0]:
            left, right = line.split("|", 1)
            match = LABEL_RE.match(right.strip())
            if match is not None and _norm(match.group(1)) == "date":
                records.append(
                    {
                        "tag": "entity",
                        "pairs": {"date": match.group(2).strip()},
                        "scalar": left.strip(),
                    }
                )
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
        records.append({"tag": tag, "pairs": pairs, "scalar": scalar})
    return records


def signature(records: list[dict[str, Any]]) -> set[str]:
    keys: set[str] = set()
    for record in records:
        tag = str(record["tag"])
        if not tag or tag in GENERIC_TAGS:
            continue
        keys.add(tag)
        keys.add("tag:" + tag)
        keys.update(str(key) for key in record["pairs"])
    return keys


def cue_of(records: list[dict[str, Any]]) -> str:
    for record in records:
        if record["tag"] == "task":
            if record["scalar"]:
                return _norm(record["scalar"])
            if record["pairs"]:
                return _norm(next(iter(record["pairs"].values())))
    return ""


def _record(records: list[dict[str, Any]], tag: str) -> dict[str, Any]:
    for record in records:
        if record["tag"] == tag:
            return record
    _fail("FIX: the card must copy the " + tag.upper() + " line.")


def _pairs(records: list[dict[str, Any]], tag: str) -> dict[str, str]:
    pairs = _record(records, tag)["pairs"]
    if not pairs:
        _fail("FIX: the " + tag.upper() + " line must carry key=value fields.")
    return pairs


def _atoms(records: list[dict[str, Any]], tag: str) -> list[list[str]]:
    text = _record(records, tag)["scalar"] or ""
    chunks = [chunk.strip() for chunk in text.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the " + tag.upper() + " line must carry semicolon-separated rows.")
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


def _month(text: str) -> tuple[int, int]:
    if not MONTH_RE.match(text.strip()):
        _fail("FIX: the month must be written YYYY-MM.")
    year, month = text.strip().split("-")
    number = int(month, 10)
    if number < 1 or number > 12:
        _fail("FIX: the copied month is not a real calendar month.")
    return int(year, 10), number


def _month_day(text: str, year: int) -> dt.date:
    if not MONTH_DAY_RE.match(text.strip()):
        _fail("FIX: every stay date must be written MM-DD.")
    month, day = text.strip().split("-")
    try:
        return dt.date(year, int(month, 10), int(day, 10))
    except ValueError:
        _fail("FIX: a copied stay date is not a real calendar date.")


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
        _fail("FIX: the Entity line must carry the entity name.")
    raw = record["pairs"].get("date")
    if not raw:
        _fail("FIX: the Entity line must carry the Date.")
    return name, _date(raw)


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


def _tier_cost(usage: Decimal, rate1: Decimal, rate2: Decimal, tier: Decimal) -> Decimal:
    first = usage if usage < tier else tier
    rest = usage - first
    return first * rate1 + rest * rate2


def _allocate(cents: int, weights: list[Decimal]) -> list[int]:
    total = sum(weights)
    if total <= 0:
        _fail("FIX: the allocation weights must sum above zero.")
    raw = [Decimal(cents) * weight / total for weight in weights]
    parts = [int(value) for value in raw]
    remainder = cents - sum(parts)
    order = sorted(range(len(raw)), key=lambda index: (-(raw[index] - parts[index]), index))
    for index in order[:remainder]:
        parts[index] += 1
    return parts


# --- solvers ---


def _solve_perdiem(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    terms = _pairs(records, "terms")
    principal = _money(_get(terms, "principal"))
    rate = _dec(_get(terms, "rate"))
    basis = _whole(_get(terms, "basis"))
    if principal <= 0 or rate <= 0:
        _fail("FIX: the principal and note rate must be positive.")
    if basis not in {360, 365}:
        _fail("FIX: the interest basis must be 360 or 365.")
    daily = principal * rate / 100 / Decimal(basis)
    rows = _atoms(records, "closings")
    ids = _ids(rows, 3)
    total = Decimal(0)
    out: list[str] = [f"Daily: {_s(daily, 6)}"]
    for ident, date_text, credit_text in rows:
        close = _date(date_text)
        credit = _whole(credit_text)
        if close.day == 1:
            amount = _q(-daily * credit)
        else:
            first_next = (close.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
            days = (first_next - close).days
            if days <= 0:
                _fail("FIX: a closing date must leave at least one day in its month.")
            amount = _q(daily * days)
        total += amount
        out.append(f"{ident}: {_s(amount)}")
    out.append(f"Total: {_s(total)}")
    out.append("Verdict: PASS")
    return out


def _solve_prepaid_rent(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    tie = _pairs(records, "tie")
    year, month = _month(_get(tie, "month"))
    gl = _money(_get(tie, "gl"))
    last_day = calendar.monthrange(year, month)[1]
    month_end = dt.date(year, month, last_day)
    rows = _atoms(records, "advances")
    ids = _ids(rows, 4)
    total = Decimal(0)
    out: list[str] = []
    for ident, paid_text, amount_text, months_text in rows:
        paid = _date(paid_text)
        amount = _money(amount_text)
        months = _whole(months_text, 1)
        if paid > month_end:
            _fail("FIX: an advance paid date must not fall after the tie month.")
        earned = _q(amount / Decimal(months))
        prepaid = amount - earned
        total += prepaid
        out.append(f"{ident}: {_s(prepaid)}")
    variance = gl - total
    out.append(f"GL: {_s(gl)}")
    out.append(f"Subledger: {_s(total)}")
    out.append(f"Variance: {_s(variance)}")
    out.append("Verdict: " + ("PASS" if variance == 0 else "FAIL"))
    return out


def _solve_inspections(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    limits = _pairs(records, "limits")
    radon_limit = _dec(_get(limits, "radon"))
    wdo_limit = _whole(_get(limits, "wdo"))
    sewer_limit = _whole(_get(limits, "sewer"))
    if radon_limit <= 0:
        _fail("FIX: the radon action level must be positive.")
    rows = _atoms(records, "reports")
    ids = _ids(rows, 4)
    readings: list[Decimal] = []
    actions = 0
    out: list[str] = []
    for ident, system, value_text, section in rows:
        if not re.fullmatch(r"S\d+", section):
            _fail("FIX: every report row must cite a section such as S2.")
        if system == "radon":
            value = _dec(value_text)
            readings.append(value)
            active = value >= radon_limit
        elif system == "wdo":
            active = _whole(value_text) > wdo_limit
        elif system == "sewer":
            active = _whole(value_text) > sewer_limit
        else:
            _fail("FIX: every report system must be radon, wdo or sewer.")
        if active:
            actions += 1
        out.append(f"{ident}: " + ("action" if active else "ok"))
    if not readings:
        _fail("FIX: at least one radon reading is required.")
    average = sum(readings) / Decimal(len(readings))
    out.append(f"Radon: {_s(average)}")
    out.append(f"Actions: {actions}")
    out.append("Verdict: " + ("FAIL" if actions else "PASS"))
    return out


def _solve_rent_cap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    ordinance = _pairs(records, "ordinance")
    cpi = _dec(_get(ordinance, "cpi"))
    base = _dec(_get(ordinance, "base"))
    cap_max = _dec(_get(ordinance, "max"))
    exempt = _whole(_get(ordinance, "exempt"))
    if cpi < 0 or base < 0 or cap_max <= 0:
        _fail("FIX: ordinance percentages must be non-negative and the cap positive.")
    rows = _atoms(records, "rentals")
    ids = _ids(rows, 5)
    violations = 0
    out: list[str] = []
    for ident, year_text, current_text, proposed_text, banked_text in rows:
        built = _whole(year_text)
        current = _money(current_text)
        proposed = _money(proposed_text)
        banked = _dec(banked_text)
        if banked < 0:
            _fail("FIX: a banked increase must not be negative.")
        if built < exempt:
            out.append(f"{ident}: exempt")
            continue
        allowed_pct = min(base + cpi, cap_max) + banked
        allowed = _q(current * (Decimal(1) + allowed_pct / 100))
        status = "ok" if proposed <= allowed else "fail"
        if status == "fail":
            violations += 1
        out.append(f"{ident}: {_s(allowed)},{status}")
    out.append(f"Violations: {violations}")
    out.append("Verdict: " + ("FAIL" if violations else "PASS"))
    return out


def _solve_deposit_tie(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    batch = _pairs(records, "batch")
    expected = _money(_get(batch, "expected"))
    fee = _money(_get(batch, "fee"))
    cutoff = _date(_get(batch, "cutoff"))
    rows = _atoms(records, "ledger")
    ids = _ids(rows, 4)
    net = Decimal(0)
    unmatched = 0
    out: list[str] = []
    for ident, kind, amount_text, date_text in rows:
        if kind not in LEDGER_KINDS:
            _fail("FIX: every ledger kind must be cleared, nsf or fee.")
        amount = _dec(amount_text)
        _month_day(date_text, cutoff.year)
        if kind == "cleared" and amount < 0:
            _fail("FIX: a cleared deposit must not be negative.")
        if kind == "fee":
            if amount > 0:
                _fail("FIX: a bank fee must be copied as a negative amount.")
            if -amount > fee:
                _fail("FIX: a bank fee must not exceed the batch fee.")
        if kind == "nsf":
            unmatched += 1
        net += amount
        out.append(f"{ident}: {kind}")
    variance = net - expected
    verdict = "PASS" if variance == 0 and unmatched == 0 else "FAIL"
    out.append(f"Net: {_s(net)}")
    out.append(f"Expected: {_s(expected)}")
    out.append(f"Variance: {_s(variance)}")
    out.append(f"Unmatched: {unmatched}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_repair_credit(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    credit = _pairs(records, "credit")
    price = _money(_get(credit, "price"))
    ipc = _whole(_get(credit, "ipc"))
    requested = _money(_get(credit, "requested"))
    if ipc not in {3, 6, 9}:
        _fail("FIX: the lender IPC cap must be 3, 6 or 9 percent.")
    if price <= 0:
        _fail("FIX: the purchase price must be positive.")
    rows = _atoms(records, "bids")
    ids = _ids(rows, 3)
    bid_total = Decimal(0)
    out: list[str] = []
    for ident, amount_text, ref in rows:
        amount = _money(amount_text)
        if not re.fullmatch(r"R\d+", ref):
            _fail("FIX: every bid must cite an inspection reference such as R1.")
        bid_total += amount
        out.append(f"{ident}: {_s(amount)}")
    cap = _q(price * Decimal(ipc) / 100)
    allowable = min(requested, cap, bid_total)
    overage = requested - allowable
    if overage < 0:
        overage = Decimal(0)
    verdict = "PASS" if requested <= cap and requested <= bid_total else "FAIL"
    out.append(f"Bids: {_s(bid_total)}")
    out.append(f"Cap: {_s(cap)}")
    out.append(f"Allowable: {_s(allowable)}")
    out.append(f"Overage: {_s(overage)}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_disclosures(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
    ids = _ids(rows, 4)
    seen: set[str] = set()
    failures = 0
    out: list[str] = []
    for ident, doc, page_text, signed in rows:
        if doc not in DOC_TYPES:
            _fail("FIX: every document type must be lead, radon, smoke, co or flood.")
        page = _whole(page_text, 1)
        if page > pages:
            _fail("FIX: a cited disclosure page must not exceed the packet page count.")
        if doc in seen:
            _fail("FIX: every document type must appear once.")
        seen.add(doc)
        ok = signed == "signed"
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("ok" if ok else "fail"))
    missing = len(required - seen)
    verdict = "PASS" if not failures and missing == 0 else "FAIL"
    out.append(f"Required: {len(required)}")
    out.append(f"Missing: {missing}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_reso(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    schema = _pairs(records, "schema")
    photos = _whole(_get(schema, "photos"), 1)
    interior_min = _whole(_get(schema, "interior"), 1)
    rows = _atoms(records, "listings")
    ids = _ids(rows, 8)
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
    verdict = "PASS" if issues == 0 else "FAIL"
    out.append(f"Valid: {valid}")
    out.append(f"Issues: {issues}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_percentage_rent(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    retail = _pairs(records, "retail")
    rentbase = _money(_get(retail, "rentbase"))
    overage_pct = _dec(_get(retail, "overage"))
    year = _whole(_get(retail, "salesyear"))
    if rentbase <= 0 or overage_pct <= 0:
        _fail("FIX: the base rent and overage percentage must be positive.")
    if year != as_of.year:
        _fail("FIX: the sales year must match the brief date year.")
    break_annual = rentbase / (overage_pct / 100)
    break_month = _q(break_annual / 12)
    rows = _atoms(records, "months")
    ids = _ids(rows, 3)
    annual = Decimal(0)
    out: list[str] = []
    for ident, sales_text, exclusions_text in rows:
        sales = _money(sales_text)
        exclusions = _money(exclusions_text)
        if exclusions > sales:
            _fail("FIX: permitted exclusions must not exceed gross sales.")
        taxable = sales - exclusions
        overage = Decimal(0)
        if taxable > break_month:
            overage = _q((taxable - break_month) * overage_pct / 100)
        annual += overage
        out.append(f"{ident}: {_s(overage)}")
    out.append(f"Break: {_s(break_month)}")
    out.append(f"Annual: {_s(annual)}")
    out.append("Verdict: PASS")
    return out


def _solve_roof(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    roof = _pairs(records, "roof")
    install = _whole(_get(roof, "install"), 1900)
    life = _whole(_get(roof, "life"), 1)
    min_rul = _whole(_get(roof, "minrul"))
    if install > as_of.year:
        _fail("FIX: the roof install year must not be after the brief date.")
    rul = life - (as_of.year - install)
    rows = _atoms(records, "slopes")
    ids = _ids(rows, 3)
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
    verdict = "FAIL" if rul < min_rul or actions else "PASS"
    out.append(f"Rul: {rul}")
    out.append(f"Hits: {hits_total}")
    out.append(f"Action: {actions}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_rubs(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    utility = _pairs(records, "utility")
    water = _money(_get(utility, "water"))
    trash = _money(_get(utility, "trash"))
    common_pct = _dec(_get(utility, "common"))
    if common_pct < 0 or common_pct > 100:
        _fail("FIX: the common-area percentage must be between 0 and 100.")
    net = _q((water + trash) * (Decimal(100) - common_pct) / 100)
    rows = _atoms(records, "suites")
    ids = _ids(rows, 3)
    weights: list[Decimal] = []
    for ident, sqft_text, occupants_text in rows:
        sqft = _whole(sqft_text, 1)
        occupants = _whole(occupants_text, 1)
        weights.append(Decimal(sqft * occupants))
    cents = int(net * 100)
    parts = _allocate(cents, weights)
    out: list[str] = []
    allocated = 0
    for ident, part in zip(ids, parts):
        allocated += part
        out.append(f"{ident}: {_s(Decimal(part) / 100)}")
    verdict = "PASS" if allocated == cents else "FAIL"
    out.append(f"Net: {_s(net)}")
    out.append(f"Allocated: {_s(Decimal(allocated) / 100)}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_note(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    note = _pairs(records, "note")
    balance = _money(_get(note, "balance"))
    apr = _dec(_get(note, "apr"))
    payment = _money(_get(note, "payment"))
    start = _date(_get(note, "start"))
    if balance <= 0 or apr <= 0 or payment <= 0:
        _fail("FIX: the note balance, rate and payment must be positive.")
    rows = _atoms(records, "payments")
    ids = _ids(rows, 4)
    entries: list[tuple[dt.date, str, Decimal, Decimal]] = []
    for ident, date_text, amount_text, fee_text in rows:
        paid = _month_day(date_text, start.year)
        amount = _money(amount_text)
        fee = _money(fee_text)
        if paid < start:
            _fail("FIX: a payment date must not fall before the note start.")
        entries.append((paid, ident, amount, fee))
    entries.sort(key=lambda item: item[0])
    if len({entry[0] for entry in entries}) != len(entries):
        _fail("FIX: every payment date must be unique.")
    interest_total = Decimal(0)
    fee_total = Decimal(0)
    out: list[str] = []
    for paid, ident, amount, fee in entries:
        interest = _q(balance * apr / 100 / 12)
        if amount < fee + interest:
            _fail("FIX: every payment must cover its fee and accrued interest.")
        principal = amount - fee - interest
        if principal > balance:
            _fail("FIX: a payment must not overpay the remaining principal.")
        balance -= principal
        interest_total += interest
        fee_total += fee
        out.append(f"{ident}: {_s(principal)}")
    out.append(f"Interest: {_s(interest_total)}")
    out.append(f"Fees: {_s(fee_total)}")
    out.append(f"Payoff: {_s(balance)}")
    out.append("Verdict: PASS")
    return out


def _solve_septic(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    permit = _pairs(records, "permit")
    bedrooms = _whole(_get(permit, "bedrooms"), 1)
    gallons = _whole(_get(permit, "gallons"), 1)
    pumped = _date(_get(permit, "pumped"))
    min_gallons = 250 * bedrooms + 500
    if gallons < min_gallons:
        _fail("FIX: the permitted tank must meet the minimum gallon rating.")
    age = (as_of - pumped).days
    if age < 0:
        _fail("FIX: the pump-out date must not fall after the brief date.")
    pump_ok = age <= 1095
    rows = _atoms(records, "marketers")
    ids = _ids(rows, 2)
    out: list[str] = []
    failures = 0
    for ident, beds_text in rows:
        beds = _whole(beds_text, 1)
        ok = beds <= bedrooms and pump_ok
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("pass" if ok else "fail"))
    verdict = "FAIL" if failures else "PASS"
    out.append(f"Capacity: {bedrooms}")
    out.append(f"Gallons: {gallons}")
    out.append(f"PumpAge: {age}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_safety(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    safety = _pairs(records, "safety")
    expected_units = _whole(_get(safety, "units"), 1)
    max_age = _whole(_get(safety, "maxage"), 1)
    hall = _whole(_get(safety, "hall"))
    rows = _atoms(records, "devices")
    ids = _ids(rows, 5)
    expired = 0
    failures = 0
    out: list[str] = []
    for ident, device, year_text, required_text, placed_text in rows:
        if device not in METER_DEVICES:
            _fail("FIX: every detector device must be smoke or co.")
        made = _whole(year_text, 1900)
        if made > as_of.year:
            _fail("FIX: a detector year must not be after the brief date.")
        required = _whole(required_text, 1)
        placed = _whole(placed_text)
        age = as_of.year - made
        if age > max_age:
            expired += 1
        ok = age <= max_age and placed >= required and required >= hall
        if not ok:
            failures += 1
        out.append(f"{ident}: " + ("pass" if ok else "fail"))
    missing = expected_units - len(ids)
    if missing < 0:
        _fail("FIX: the device rows must not exceed the expected unit count.")
    verdict = "FAIL" if failures or missing or expired else "PASS"
    out.append(f"Missing: {missing}")
    out.append(f"Expired: {expired}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_snda(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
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
    ids = _ids(rows, 4)
    mismatches = 0
    out: list[str] = []
    for ident, clause, draft, cited in rows:
        if clause not in CLAUSE_NAMES:
            _fail("FIX: every clause must be lender, parcel, cure, notice or lease.")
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


def _solve_solar(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    solar = _pairs(records, "solar")
    term = _whole(_get(solar, "term"), 1)
    pmt = _money(_get(solar, "pmt"))
    escalate = _dec(_get(solar, "escalate"))
    ucc = _money(_get(solar, "ucc"))
    income = _money(_get(solar, "income"))
    if escalate < 0:
        _fail("FIX: the escalation rate must not be negative.")
    if income <= 0:
        _fail("FIX: the monthly income must be positive.")
    remaining = Decimal(0)
    factor = Decimal(1) + escalate / 100
    for index in range(term):
        remaining += pmt * (factor ** (index // 12))
    rows = _atoms(records, "quotes")
    ids = _ids(rows, 3)
    out: list[str] = []
    best_id = ""
    best_cash: Decimal | None = None
    for ident, option, amount_text in rows:
        if option not in QUOTE_OPTIONS:
            _fail("FIX: every solar option must be buyout, prepay or assume.")
        quote = _money(amount_text)
        cash = quote + (Decimal(0) if option == "assume" else ucc)
        if best_cash is None or cash < best_cash:
            best_cash = cash
            best_id = ident
        out.append(f"{ident}: {_s(cash)}")
    dti = pmt / income * 100
    verdict = "PASS" if best_cash is not None and best_cash <= remaining else "FAIL"
    out.append(f"Remaining: {_s(remaining)}")
    out.append(f"Dti: {_s(dti)}")
    out.append(f"Best: {best_id}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_assessment(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    assessment = _pairs(records, "assessment")
    total = _money(_get(assessment, "total"))
    intrate = _dec(_get(assessment, "intrate"))
    installments = _whole(_get(assessment, "installments"), 1)
    method = _get(assessment, "method")
    if total <= 0:
        _fail("FIX: the assessment total must be positive.")
    if intrate < 0:
        _fail("FIX: the installment rate must not be negative.")
    if method not in {"share", "equal"}:
        _fail("FIX: the assessment method must be share or equal.")
    rows = _atoms(records, "owners")
    ids = _ids(rows, 2)
    weights: list[Decimal] = []
    for ident, share_text in rows:
        share = _dec(share_text)
        if share <= 0:
            _fail("FIX: every owner share must be positive.")
        weights.append(share)
    if method == "share":
        if sum(weights) != 100:
            _fail("FIX: owner shares must sum to 100 percent.")
    else:
        weights = [Decimal(1) for _ in ids]
    cents = int(total * 100)
    parts = _allocate(cents, weights)
    monthly_rate = intrate / 100 / 12
    installment_total = Decimal(0)
    out: list[str] = []
    for ident, part in zip(ids, parts):
        amount = Decimal(part) / 100
        if monthly_rate == 0:
            monthly = _q(amount / Decimal(installments))
        else:
            monthly = _q(amount * monthly_rate / (Decimal(1) - (Decimal(1) + monthly_rate) ** (-installments)))
        installment_total += monthly * installments
        out.append(f"{ident}: {_s(amount)}")
    interest = installment_total - Decimal(cents) / 100
    verdict = "PASS" if sum(parts) == cents else "FAIL"
    out.append(f"Lump: {_s(total)}")
    out.append(f"Installment: {_s(installment_total)}")
    out.append(f"Interest: {_s(interest)}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_str_cap(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    city = _pairs(records, "city")
    cap = _whole(_get(city, "nightcap"), 1)
    tax_rate = _dec(_get(city, "tot"))
    year = _whole(_get(city, "stayyear"))
    if tax_rate < 0:
        _fail("FIX: the occupancy tax rate must not be negative.")
    if year != as_of.year:
        _fail("FIX: the permit year must match the brief date year.")
    rows = _atoms(records, "stays")
    ids = _ids(rows, 5)
    nights_total = 0
    revenue = Decimal(0)
    out: list[str] = []
    for ident, start_text, end_text, rate_text, kind in rows:
        if kind not in STAY_KINDS:
            _fail("FIX: every stay kind must be nonhost or hosted.")
        start = _month_day(start_text, year)
        end = _month_day(end_text, year)
        nights = (end - start).days
        if nights <= 0:
            _fail("FIX: every stay must end after it starts.")
        nightly = _money(rate_text)
        revenue += nightly * nights
        if kind == "nonhost":
            nights_total += nights
        out.append(f"{ident}: {nights}")
    over = nights_total - cap
    if over < 0:
        over = 0
    tax = _q(revenue * tax_rate / 100)
    verdict = "PASS" if nights_total <= cap else "FAIL"
    out.append(f"Nights: {nights_total}")
    out.append(f"Over: {over}")
    out.append(f"Tax: {_s(tax)}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_sublease(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    prime = _pairs(records, "prime")
    rent = _money(_get(prime, "prime"))
    ti = _money(_get(prime, "ti"))
    ti_months = _whole(_get(prime, "ti_months"), 1)
    broker = _money(_get(prime, "broker"))
    rows = _atoms(records, "receipts")
    ids = _ids(rows, 2)
    gross = Decimal(0)
    out: list[str] = []
    for ident, amount_text in rows:
        amount = _money(amount_text)
        gross += amount
        out.append(f"{ident}: {_s(amount)}")
    count = Decimal(len(ids))
    prime_total = rent * count
    ti_share = _q(ti * count / Decimal(ti_months))
    costs = prime_total + ti_share + broker
    net = gross - costs
    landlord = _q(net / 2)
    tenant = net - landlord
    verdict = "PASS" if landlord + tenant == net else "FAIL"
    out.append(f"Gross: {_s(gross)}")
    out.append(f"Costs: {_s(costs)}")
    out.append(f"Net: {_s(net)}")
    out.append(f"Landlord: {_s(landlord)}")
    out.append(f"Tenant: {_s(tenant)}")
    out.append(f"Verdict: {verdict}")
    return out


def _solve_submeter(records: list[dict[str, Any]], as_of: dt.date) -> list[str]:
    tariff = _pairs(records, "tariff")
    rate1 = _dec(_get(tariff, "rate1"))
    rate2 = _dec(_get(tariff, "rate2"))
    tier = _dec(_get(tariff, "tier"))
    common_kwh = _dec(_get(tariff, "common_kwh"))
    bill = _money(_get(tariff, "bill"))
    if rate1 <= 0 or rate2 <= 0 or tier <= 0:
        _fail("FIX: the tariff rates and tier must be positive.")
    if common_kwh < 0:
        _fail("FIX: the common meter usage must not be negative.")
    rows = _atoms(records, "meters")
    ids = _ids(rows, 3)
    unit_kwh = Decimal(0)
    expected = Decimal(0)
    out: list[str] = []
    for ident, start_text, end_text in rows:
        start = _dec(start_text)
        end = _dec(end_text)
        if end < start:
            _fail("FIX: every meter reading must be monotonic.")
        usage = end - start
        cost = _q(_tier_cost(usage, rate1, rate2, tier))
        unit_kwh += usage
        expected += cost
        out.append(f"{ident}: {_s(usage, 0)},{_s(cost)}")
    expected += _q(common_kwh * rate2)
    total_kwh = unit_kwh + common_kwh
    variance = bill - expected
    verdict = "PASS" if variance == 0 else "FAIL"
    out.append(f"Kwh: {_s(total_kwh, 0)}")
    out.append(f"Expected: {_s(expected)}")
    out.append(f"Variance: {_s(variance)}")
    out.append(f"Verdict: {verdict}")
    return out


SOLVERS: dict[str, Any] = {
    TASK_IDS[0]: _solve_perdiem,
    TASK_IDS[1]: _solve_prepaid_rent,
    TASK_IDS[2]: _solve_inspections,
    TASK_IDS[3]: _solve_rent_cap,
    TASK_IDS[4]: _solve_deposit_tie,
    TASK_IDS[5]: _solve_repair_credit,
    TASK_IDS[6]: _solve_disclosures,
    TASK_IDS[7]: _solve_reso,
    TASK_IDS[8]: _solve_percentage_rent,
    TASK_IDS[9]: _solve_roof,
    TASK_IDS[10]: _solve_rubs,
    TASK_IDS[11]: _solve_note,
    TASK_IDS[12]: _solve_septic,
    TASK_IDS[13]: _solve_safety,
    TASK_IDS[14]: _solve_snda,
    TASK_IDS[15]: _solve_solar,
    TASK_IDS[16]: _solve_assessment,
    TASK_IDS[17]: _solve_str_cap,
    TASK_IDS[18]: _solve_sublease,
    TASK_IDS[19]: _solve_submeter,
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
    payload = json.dumps({"task_id": task_id, "lines": lines}, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    proof = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return {"task_id": task_id, "lines": lines, "proof": proof}


def _route(task_id: str, records: list[dict[str, Any]]) -> None:
    cue = cue_of(records)
    keys = signature(records)
    cue_ok = cue == "" or cue == _norm(CUES[task_id]) or cue == _norm(task_id)
    if cue_ok and SIGNATURES[task_id] <= keys:
        return
    others = [
        other
        for other in TASK_IDS
        if other != task_id
        and (
            (cue != "" and cue in {_norm(CUES[other]), _norm(other)})
            or SIGNATURES[other] <= keys
        )
    ]
    if len(others) == 1:
        _fail("FIX: set task_id to " + others[0])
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
    records = parse_lines(lines)
    if not records:
        _fail("FIX: the card must copy the brief lines.")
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
