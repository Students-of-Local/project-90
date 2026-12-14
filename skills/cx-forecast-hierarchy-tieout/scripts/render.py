#!/usr/bin/env python3
"""Deterministic solver for the cx-forecast-hierarchy-tieout Project 90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of four short brief rows. Dispatches on task_id to twenty dedicated solvers:
forecast hierarchy overrides, form-field friction, forum 48h queues, free-ship
thresholds, freemium unit cost, session clock order, FX price books, FX refund
diffs, review feature trends, GA4 purchase ties, gallery alt text, interchange
fees, GBP store uploads, erasure deadlines, geo holdout balance, gift note
printing, gift receipt masks, registry fulfillment, gift card ledgers and GMC
conditional attributes. Money and ratio math uses Decimal ROUND_HALF_UP.
Prints one compact JSON card with task_id and answer lines.
"""
from __future__ import annotations

import argparse
import calendar
import datetime
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "cx-forecast-hierarchy-tieout",
    "cx-form-step-abandon-audit",
    "cx-forum-unanswered-48h-queue",
    "cx-free-ship-threshold-margin",
    "cx-freemium-unit-cost-guard",
    "cx-funnel-step-ts-order-qa",
    "cx-fx-price-rounding-audit",
    "cx-fx-refund-diff-audit",
    "cx-g2-review-feature-trend",
    "cx-ga4-purchase-dedup-tie",
    "cx-gallery-alt-text-a11y-qa",
    "cx-gateway-interchange-fee-audit",
    "cx-gbp-bulk-csv-schema-lint",
    "cx-gdpr-erasure-30day-ledger",
    "cx-geo-holdout-balance-check",
    "cx-gift-message-print-lint",
    "cx-gift-receipt-mask-verify",
    "cx-gift-registry-fulfill-audit",
    "cx-giftcard-ledger-cent-tieout",
    "cx-gmc-conditional-attr-check",
)

REQUIRED = {
    "cx-forecast-hierarchy-tieout": ("Entity", "Rollups", "Nodes"),
    "cx-form-step-abandon-audit": ("Entity", "Funnel", "Fields"),
    "cx-forum-unanswered-48h-queue": ("Entity", "Sla", "Threads"),
    "cx-free-ship-threshold-margin": ("Entity", "Basket", "Bands"),
    "cx-freemium-unit-cost-guard": ("Entity", "Rates", "Workspaces"),
    "cx-funnel-step-ts-order-qa": ("Entity", "Clock", "Sessions"),
    "cx-fx-price-rounding-audit": ("Entity", "Fx", "Book"),
    "cx-fx-refund-diff-audit": ("Entity", "Policy", "Charges"),
    "cx-g2-review-feature-trend": ("Entity", "Releases", "Reviews"),
    "cx-ga4-purchase-dedup-tie": ("Entity", "Ledger", "Events"),
    "cx-gallery-alt-text-a11y-qa": ("Entity", "Limit", "Images"),
    "cx-gateway-interchange-fee-audit": ("Entity", "Contract", "Txns"),
    "cx-gbp-bulk-csv-schema-lint": ("Entity", "Catalog", "Stores"),
    "cx-gdpr-erasure-30day-ledger": ("Entity", "Statute", "Requests"),
    "cx-geo-holdout-balance-check": ("Entity", "Groups", "Series"),
    "cx-gift-message-print-lint": ("Entity", "Printer", "Notes"),
    "cx-gift-receipt-mask-verify": ("Entity", "Window", "Receipts"),
    "cx-gift-registry-fulfill-audit": ("Entity", "Registry", "Items"),
    "cx-giftcard-ledger-cent-tieout": ("Entity", "Gl", "Cards"),
    "cx-gmc-conditional-attr-check": ("Entity", "Rules", "Products"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
HOURS_RE = re.compile(r"^([01]\d|2[0-3])([0-5]\d)-([01]\d|2[0-3])([0-5]\d)$")
SKIP_LABELS = {"task", "task id", "task_id"}
ALT_FILLER = ("amazing", "best", "great", "image", "nice", "perfect", "photo", "picture")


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
    return Decimal(100) * part / whole


def _avg(total: int, count: int) -> str:
    if count == 0:
        return "NONE"
    return _s(Decimal(total) / Decimal(count), 2)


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
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        parsed = _key_value(raw)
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


def _fields(text: str, label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in text.split():
        if "=" not in token:
            raise CardError(f"{label} must hold key=value pairs")
        key, value = token.split("=", 1)
        if not key or not value or key in out:
            raise CardError(f"{label} must hold unique key=value pairs")
        out[key] = value
    if not out:
        raise CardError(f"{label} must hold at least one key=value pair")
    return out


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    raw = _one(pairs, "Entity")
    match = ENTITY_RE.match(raw)
    if match is None:
        raise CardError("the Entity line must hold a name and a Date: YYYY-MM-DD")
    name = match.group(1).strip()
    if not name:
        raise CardError("the Entity line needs a name")
    day = _date(match.group(2), "Date")
    return name, day.isoformat()


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _tokens_two(text: str, label: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for token in text.split():
        if ":" not in token:
            raise CardError(f"{label} tokens must hold two parts")
        first, second = token.split(":", 1)
        if not first or not second:
            raise CardError(f"{label} tokens must hold two parts")
        out.append((first, second))
    if not out:
        raise CardError(f"{label} must hold at least one token")
    return out


def _solve_forecast_override(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    forecasts: dict[str, int] = {}
    cro: int | None = None
    for token in _one(pairs, "Rollups").split():
        if "=" not in token:
            raise CardError("Rollups must hold NODE=cents tokens")
        node, value = token.split("=", 1)
        cents = _int(value, "Rollups")
        if cents < 0:
            raise CardError("Rollups cents must be zero or above")
        if node == "CRO":
            cro = cents
        else:
            if node in forecasts:
                raise CardError("Rollups must not repeat a manager")
            forecasts[node] = cents
    if cro is None:
        raise CardError("Rollups must name the CRO forecast")
    if not forecasts:
        raise CardError("Rollups must name at least one manager")
    commits: dict[str, int] = {node: 0 for node in forecasts}
    reps = 0
    for token in _one(pairs, "Nodes").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Nodes tokens must hold rep:manager:cents")
        rep, manager, value = parts
        cents = _int(value, "Nodes")
        if cents < 0:
            raise CardError("Nodes cents must be zero or above")
        if manager not in commits:
            raise CardError("Nodes must name a manager from Rollups")
        commits[manager] += cents
        reps += 1
    rep_total = sum(commits.values())
    mgr_total = sum(forecasts.values())
    overrides = [forecasts[node] - commits[node] for node in forecasts]
    nonzero = sum(1 for value in overrides if value != 0)
    gap = cro - mgr_total
    verdict = "TIE" if gap == 0 else "DELTA"
    return [
        ("entity", name),
        ("date", day),
        ("reps", str(reps)),
        ("rep_commit_cents", str(rep_total)),
        ("mgr_forecast_cents", str(mgr_total)),
        ("override_cents", str(mgr_total - rep_total)),
        ("mgr_overrides", str(nonzero)),
        ("cro_gap_cents", str(gap)),
        ("verdict", verdict),
    ]


def _solve_form_abandon(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    funnel = _fields(_one(pairs, "Funnel"), "Funnel")
    for key in ("starts", "submits"):
        if key not in funnel:
            raise CardError("Funnel needs starts and submits")
    starts = _int(funnel["starts"], "Funnel starts")
    submits = _int(funnel["submits"], "Funnel submits")
    if starts <= 0 or submits < 0 or submits > starts:
        raise CardError("Funnel needs starts above zero and submits within starts")
    fields: list[tuple[str, int, int, int]] = []
    for token in _one(pairs, "Fields").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Fields tokens must hold name:focus:errors:abandons")
        focus, errors, abandons = (_int(part, "Fields") for part in parts[1:])
        if focus <= 0 or errors < 0 or abandons < 0 or errors + abandons > focus:
            raise CardError("Fields needs a positive focus and counts within it")
        fields.append((parts[0], focus, errors, abandons))
    if not fields:
        raise CardError("Fields must hold at least one field")
    rates = [(100.0 * abandons / focus, field) for field, focus, _, abandons in fields]
    worst_rate, worst_field = sorted(rates, key=lambda item: (-item[0], item[1]))[0]
    worst = _s(Decimal(str(worst_rate)), 2)
    submit_pct = _pct(Decimal(submits), Decimal(starts))
    verdict = "FIX" if submit_pct < Decimal(60) or Decimal(worst) >= Decimal(15) else "OK"
    return [
        ("entity", name),
        ("date", day),
        ("starts", str(starts)),
        ("submits", str(submits)),
        ("submit_pct", _s(submit_pct, 2)),
        ("worst_field", worst_field),
        ("worst_abandon_pct", worst),
        ("verdict", verdict),
    ]


def _solve_forum_queue(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    as_of = _date(day, "Date")
    sla = _fields(_one(pairs, "Sla"), "Sla")
    if "hours" not in sla:
        raise CardError("Sla needs hours")
    hours = _int(sla["hours"], "Sla hours")
    if hours <= 0:
        raise CardError("Sla hours must be above zero")
    threads: list[tuple[str, datetime.date, str, int]] = []
    seen: set[str] = set()
    for token in _one(pairs, "Threads").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Threads tokens must hold id:created:reply:accepted")
        ident = parts[0]
        if ident in seen:
            raise CardError("Threads must not repeat a thread id")
        seen.add(ident)
        created = _date(parts[1], "Threads")
        if created > as_of:
            raise CardError("Threads created dates must be on or before the Date")
        accepted = _int(parts[3], "Threads accepted")
        if accepted not in (0, 1):
            raise CardError("Threads accepted must be 0 or 1")
        if parts[2] != "0":
            reply = _date(parts[2], "Threads")
            if reply < created or reply > as_of:
                raise CardError("Threads reply dates must fall between created and the Date")
        threads.append((ident, created, parts[2], accepted))
    if not threads:
        raise CardError("Threads must hold at least one thread")
    pending = [ident for ident, created, reply, _ in threads if reply == "0" and (as_of - created).days * 24 > hours]
    answered = sum(1 for _, _, reply, _ in threads if reply != "0")
    accepted_total = sum(item[3] for item in threads)
    oldest = "NONE"
    if pending:
        oldest = min(created for ident, created, _, _ in threads if ident in pending).isoformat()
    verdict = "CLEAR" if not pending else "ESCALATE"
    return [
        ("entity", name),
        ("date", day),
        ("threads", str(len(threads))),
        ("answered", str(answered)),
        ("pending48", str(len(pending))),
        ("solution_pct", _s(_pct(Decimal(accepted_total), Decimal(len(threads))), 2)),
        ("oldest_open", oldest),
        ("verdict", verdict),
    ]


def _solve_free_ship(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basket = _fields(_one(pairs, "Basket"), "Basket")
    for key in ("aov", "margin", "uplift"):
        if key not in basket:
            raise CardError("Basket needs aov, margin and uplift")
    aov = _int(basket["aov"], "Basket aov")
    margin = _int(basket["margin"], "Basket margin")
    uplift = _int(basket["uplift"], "Basket uplift")
    if aov <= 0 or not 0 < margin <= 100 or uplift < 0:
        raise CardError("Basket needs a positive aov, margin within 100 and uplift zero or above")
    bands: list[tuple[int, int, int]] = []
    last = 0
    for token in _one(pairs, "Bands").split():
        parts = token.split(":")
        if len(parts) != 3:
            raise CardError("Bands tokens must hold threshold:orders:ship")
        threshold, orders, ship = (_int(part, "Bands") for part in parts)
        if threshold <= last or orders < 0 or ship < 0:
            raise CardError("Bands needs rising thresholds and counts zero or above")
        last = threshold
        bands.append((threshold, orders, ship))
    if not bands:
        raise CardError("Bands must hold at least one band")
    best: tuple[int, int, int] | None = None
    subsidy = 0
    for threshold, orders, ship in bands:
        revenue = Decimal(orders) * Decimal(aov) * Decimal(margin) * Decimal(uplift) / Decimal(10000)
        net = int(_q(revenue - Decimal(orders) * Decimal(ship), 0))
        subsidy += orders * ship
        if best is None or net > best[1]:
            best = (threshold, net, orders * ship)
    assert best is not None
    verdict = "PASS" if best[1] > 0 else "HOLD"
    return [
        ("entity", name),
        ("date", day),
        ("aov_cents", str(aov)),
        ("margin_pct", str(margin)),
        ("best_threshold", str(best[0])),
        ("best_net_cents", str(best[1])),
        ("subsidy_cents", str(subsidy)),
        ("verdict", verdict),
    ]


def _solve_freemium(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rates = _fields(_one(pairs, "Rates"), "Rates")
    for key in ("compute", "storage", "cap"):
        if key not in rates:
            raise CardError("Rates needs compute, storage and cap")
    compute_rate = _int(rates["compute"], "Rates compute")
    storage_rate = _int(rates["storage"], "Rates storage")
    cap = _int(rates["cap"], "Rates cap")
    if compute_rate < 0 or storage_rate < 0 or cap < 0:
        raise CardError("Rates values must be zero or above")
    day_date = _date(day, "Date")
    days = calendar.monthrange(day_date.year, day_date.month)[1]
    costs: list[tuple[str, int]] = []
    seen: set[str] = set()
    for token in _one(pairs, "Workspaces").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Workspaces tokens must hold id:compute:storage")
        if parts[0] in seen:
            raise CardError("Workspaces must not repeat an id")
        seen.add(parts[0])
        units = _int(parts[1], "Workspaces compute")
        storage = _int(parts[2], "Workspaces storage")
        if units < 0 or storage < 0:
            raise CardError("Workspaces units must be zero or above")
        costs.append((parts[0], days * (units * compute_rate + storage * storage_rate)))
    if not costs:
        raise CardError("Workspaces must hold at least one workspace")
    over = [ident for ident, cost in costs if cost > cap]
    top = sorted(costs, key=lambda item: (-item[1], item[0]))[0]
    verdict = "WATCH" if over else "OK"
    return [
        ("entity", name),
        ("date", day),
        ("workspaces", str(len(costs))),
        ("over_cap", str(len(over))),
        ("flagged", _joined(over)),
        ("top_ws", top[0]),
        ("top_cost_cents", str(top[1])),
        ("verdict", verdict),
    ]


def _solve_session_order(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    clock = _fields(_one(pairs, "Clock"), "Clock")
    for key in ("steps", "maxgap"):
        if key not in clock:
            raise CardError("Clock needs steps and maxgap")
    steps = _int(clock["steps"], "Clock steps")
    maxgap = _int(clock["maxgap"], "Clock maxgap")
    if steps < 2 or maxgap < 0:
        raise CardError("Clock needs at least two steps and a gap zero or above")
    out_of_order = 0
    gap_breach = 0
    first_bad = "NONE"
    seen: set[str] = set()
    total = 0
    for token in _one(pairs, "Sessions").split():
        parts = token.split(":")
        if len(parts) != 2 or not parts[0]:
            raise CardError("Sessions tokens must hold id:ts,ts,ts")
        if parts[0] in seen:
            raise CardError("Sessions must not repeat a session id")
        seen.add(parts[0])
        stamps = [_int(part, "Sessions") for part in parts[1].split(",")]
        if len(stamps) != steps or any(stamp < 0 for stamp in stamps):
            raise CardError("Sessions must hold one timestamp per step")
        total += 1
        bad_order = any(later <= earlier for earlier, later in zip(stamps, stamps[1:]))
        bad_gap = any(later - earlier > maxgap for earlier, later in zip(stamps, stamps[1:]))
        if bad_order:
            out_of_order += 1
        if bad_gap:
            gap_breach += 1
        if first_bad == "NONE" and (bad_order or bad_gap):
            first_bad = parts[0]
    if total == 0:
        raise CardError("Sessions must hold at least one session")
    verdict = "PASS" if out_of_order == 0 and gap_breach == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("sessions", str(total)),
        ("out_of_order", str(out_of_order)),
        ("gap_breach", str(gap_breach)),
        ("first_bad", first_bad),
        ("verdict", verdict),
    ]


def _round_ending(base: int, rate: Decimal, ending: int) -> int:
    raw = Decimal(base) * rate
    units = int(raw // 100)
    price = units * 100 + ending
    if Decimal(price) < raw:
        price += 100
    return price


def _solve_fx_book(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    markets: dict[str, tuple[Decimal, int]] = {}
    floor = 100
    for token in _one(pairs, "Fx").split():
        if "=" not in token:
            raise CardError("Fx must hold MARKET=rate:ending tokens")
        market, value = token.split("=", 1)
        if market == "floor":
            floor = _int(value, "Fx floor")
            if not 0 < floor <= 100:
                raise CardError("Fx floor must be within 100")
            continue
        if ":" not in value:
            raise CardError("Fx must hold MARKET=rate:ending tokens")
        rate_text, ending_text = value.split(":", 1)
        rate = _dec(rate_text, "Fx rate")
        ending = _int(ending_text, "Fx ending")
        if rate <= 0 or ending not in (0, 95, 99):
            raise CardError("Fx needs a positive rate and an ending of 0, 95 or 99")
        if market in markets:
            raise CardError("Fx must not repeat a market")
        markets[market] = (rate, ending)
    if not markets:
        raise CardError("Fx must name at least one market")
    bad: list[str] = []
    floors = 0
    drift = 0
    total = 0
    for token in _one(pairs, "Book").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Book tokens must hold sku:market:base:published")
        sku, market = parts[0], parts[1]
        base = _int(parts[2], "Book base")
        published = _int(parts[3], "Book published")
        if market not in markets:
            raise CardError("Book must use a market from Fx")
        if base <= 0 or published <= 0:
            raise CardError("Book prices must be above zero")
        rate, ending = markets[market]
        required = _round_ending(base, rate, ending)
        total += 1
        if published != required:
            bad.append(f"{sku}-{market}")
        raw = Decimal(base) * rate
        if Decimal(published) * 100 < raw * floor:
            floors += 1
        drift += published - required
    if total == 0:
        raise CardError("Book must hold at least one price row")
    verdict = "PASS" if not bad and floors == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("rows", str(total)),
        ("ok_rows", str(total - len(bad))),
        ("bad_rows", str(len(bad))),
        ("bad_ids", _joined(bad)),
        ("drift_cents", str(drift)),
        ("floor_breaches", str(floors)),
        ("verdict", verdict),
    ]


def _solve_fx_refund(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    policy = _fields(_one(pairs, "Policy"), "Policy")
    if "full" not in policy:
        raise CardError("Policy needs full")
    full = _int(policy["full"], "Policy full")
    if full != 100:
        raise CardError("Policy full must be 100 for a full refund")
    charges: list[tuple[str, int]] = []
    seen: set[str] = set()
    for token in _one(pairs, "Charges").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Charges tokens must hold id:ccy:paid:refunded")
        if parts[0] in seen:
            raise CardError("Charges must not repeat an id")
        seen.add(parts[0])
        paid = _int(parts[2], "Charges paid")
        refunded = _int(parts[3], "Charges refunded")
        if paid <= 0 or refunded < 0:
            raise CardError("Charges needs a positive paid amount and a refund zero or above")
        gap = paid - refunded
        charges.append((parts[0], gap if gap > 0 else 0))
    if not charges:
        raise CardError("Charges must hold at least one charge")
    gaps = [item for item in charges if item[1] > 0]
    worst = sorted(gaps, key=lambda item: (-item[1], item[0]))[0] if gaps else ("NONE", 0)
    verdict = "CLEAR" if not gaps else "CREDIT"
    return [
        ("entity", name),
        ("date", day),
        ("charges", str(len(charges))),
        ("shortfalls", str(len(gaps))),
        ("total_shortfall_cents", str(sum(value for _, value in gaps))),
        ("worst_id", worst[0]),
        ("worst_gap_cents", str(worst[1])),
        ("verdict", verdict),
    ]


def _solve_review_trend(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    releases: dict[str, datetime.date] = {}
    for token in _one(pairs, "Releases").split():
        if "=" not in token:
            raise CardError("Releases must hold FEATURE=date tokens")
        feature, value = token.split("=", 1)
        if feature in releases:
            raise CardError("Releases must not repeat a feature")
        releases[feature] = _date(value, "Releases")
    if not releases:
        raise CardError("Releases must name at least one feature")
    buckets: dict[str, list[tuple[int, int]]] = {feature: [] for feature in releases}
    total = 0
    for token in _one(pairs, "Reviews").split():
        parts = token.split(":")
        if len(parts) != 3:
            raise CardError("Reviews tokens must hold feature:stars:date")
        feature = parts[0]
        stars = _int(parts[1], "Reviews stars")
        when = _date(parts[2], "Reviews")
        if feature not in buckets:
            raise CardError("Reviews must name a feature from Releases")
        if not 1 <= stars <= 5:
            raise CardError("Reviews stars must be within 5")
        post = 1 if when >= releases[feature] else 0
        buckets[feature].append((post, stars))
        total += 1
    if total == 0:
        raise CardError("Reviews must hold at least one review")
    pre_sum = post_sum = 0
    pre_n = post_n = 0
    improved = regressed = 0
    for feature in releases:
        rows = buckets[feature]
        pre = [stars for post, stars in rows if post == 0]
        post = [stars for post, stars in rows if post == 1]
        pre_sum += sum(pre)
        post_sum += sum(post)
        pre_n += len(pre)
        post_n += len(post)
        if pre and post:
            pre_avg = sum(pre) / len(pre)
            post_avg = sum(post) / len(post)
            if post_avg > pre_avg:
                improved += 1
            elif post_avg < pre_avg:
                regressed += 1
    verdict = "UP" if improved > regressed else "DOWN" if regressed > improved else "FLAT"
    return [
        ("entity", name),
        ("date", day),
        ("reviews", str(total)),
        ("features", str(len(releases))),
        ("pre_avg", _avg(pre_sum, pre_n)),
        ("post_avg", _avg(post_sum, post_n)),
        ("improved", str(improved)),
        ("regressed", str(regressed)),
        ("verdict", verdict),
    ]


def _solve_ga4_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    ledger = _fields(_one(pairs, "Ledger"), "Ledger")
    for key in ("paid", "orders"):
        if key not in ledger:
            raise CardError("Ledger needs paid and orders")
    paid = _int(ledger["paid"], "Ledger paid")
    orders = _int(ledger["orders"], "Ledger orders")
    if paid < 0 or orders < 0:
        raise CardError("Ledger values must be zero or above")
    counts: dict[str, int] = {}
    total = 0
    for token in _one(pairs, "Events").split():
        if ":" not in token:
            raise CardError("Events tokens must hold tx:cents")
        tx, value = token.split(":", 1)
        cents = _int(value, "Events")
        if cents < 0:
            raise CardError("Events cents must be zero or above")
        counts[tx] = counts.get(tx, 0) + 1
        total += cents
    if not counts:
        raise CardError("Events must hold at least one purchase event")
    dup = sorted(tx for tx, count in counts.items() if count > 1)
    gap = total - paid
    verdict = "TIE" if not dup and gap == 0 else "DELTA"
    return [
        ("entity", name),
        ("date", day),
        ("events", str(sum(counts.values()))),
        ("dup_ids", _joined(dup)),
        ("ga4_sum_cents", str(total)),
        ("backend_cents", str(paid)),
        ("gap_cents", str(gap)),
        ("verdict", verdict),
    ]


def _solve_alt_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    limit = _fields(_one(pairs, "Limit"), "Limit")
    if "maxlen" not in limit:
        raise CardError("Limit needs maxlen")
    maxlen = _int(limit["maxlen"], "Limit maxlen")
    if maxlen <= 0:
        raise CardError("Limit maxlen must be above zero")
    alts: list[tuple[str, str]] = []
    seen: set[str] = set()
    for token in _one(pairs, "Images").split():
        if ":" not in token:
            raise CardError("Images tokens must hold id:alt")
        ident, alt = token.split(":", 1)
        if not ident or not alt:
            raise CardError("Images tokens must hold id:alt")
        if ident in seen:
            raise CardError("Images must not repeat an id")
        seen.add(ident)
        alts.append((ident, alt))
    if not alts:
        raise CardError("Images must hold at least one image")
    empty = [ident for ident, alt in alts if alt == "none"]
    long = [ident for ident, alt in alts if alt != "none" and len(alt) > maxlen]
    folded: dict[str, list[str]] = {}
    for ident, alt in alts:
        if alt != "none":
            folded.setdefault(alt.casefold(), []).append(ident)
    dupes = [ids[1] for ids in folded.values() if len(ids) > 1]
    filler = []
    for ident, alt in alts:
        if alt == "none":
            continue
        words = [word for word in alt.casefold().split("-") if word]
        if any(word in ALT_FILLER for word in words):
            filler.append(ident)
    verdict = "PASS" if not (empty or long or dupes or filler) else "FIX"
    return [
        ("entity", name),
        ("date", day),
        ("images", str(len(alts))),
        ("empty", str(len(empty))),
        ("long", str(len(long))),
        ("dupes", str(len(dupes))),
        ("filler", str(len(filler))),
        ("verdict", verdict),
    ]


def _solve_interchange(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    contract = _fields(_one(pairs, "Contract"), "Contract")
    for key in ("bps", "fixed"):
        if key not in contract:
            raise CardError("Contract needs bps and fixed")
    bps = _int(contract["bps"], "Contract bps")
    fixed = _int(contract["fixed"], "Contract fixed")
    if bps < 0 or fixed < 0:
        raise CardError("Contract values must be zero or above")
    over_rows: list[tuple[str, int]] = []
    total = 0
    seen: set[str] = set()
    for token in _one(pairs, "Txns").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Txns tokens must hold id:amount:actual")
        if parts[0] in seen:
            raise CardError("Txns must not repeat an id")
        seen.add(parts[0])
        amount = _int(parts[1], "Txns amount")
        actual = _int(parts[2], "Txns actual")
        if amount <= 0 or actual < 0:
            raise CardError("Txns needs a positive amount and a fee zero or above")
        expected = Decimal(amount) * Decimal(bps) / Decimal(10000) + Decimal(fixed)
        over = actual - int(_q(expected, 0))
        total += 1
        if over > 0:
            over_rows.append((parts[0], over))
    if total == 0:
        raise CardError("Txns must hold at least one transaction")
    worst = sorted(over_rows, key=lambda item: (-item[1], item[0]))[0] if over_rows else ("NONE", 0)
    verdict = "PASS" if not over_rows else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("txns", str(total)),
        ("overbilled", str(len(over_rows))),
        ("total_over_cents", str(sum(value for _, value in over_rows))),
        ("worst_id", worst[0]),
        ("worst_over_cents", str(worst[1])),
        ("verdict", verdict),
    ]


def _solve_gbp_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    catalog = _fields(_one(pairs, "Catalog"), "Catalog")
    if "cat" not in catalog:
        raise CardError("Catalog needs cat")
    cats = {part for part in catalog["cat"].split(",") if part}
    if not cats:
        raise CardError("Catalog cat must list at least one category")
    codes: dict[str, int] = {}
    bad_category = 0
    bad_hours = 0
    total = 0
    for token in _one(pairs, "Stores").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Stores tokens must hold code:category:hours")
        code, category, hours = parts
        if not code:
            raise CardError("Stores needs a store code")
        codes[code] = codes.get(code, 0) + 1
        total += 1
        if category not in cats:
            bad_category += 1
        match = HOURS_RE.match(hours)
        if match is None or int(match.group(1) + match.group(2)) >= int(match.group(3) + match.group(4)):
            bad_hours += 1
    if total == 0:
        raise CardError("Stores must hold at least one store")
    dup = sum(1 for count in codes.values() if count > 1)
    verdict = "PASS" if dup == 0 and bad_category == 0 and bad_hours == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("stores", str(total)),
        ("dup_codes", str(dup)),
        ("bad_category", str(bad_category)),
        ("bad_hours", str(bad_hours)),
        ("verdict", verdict),
    ]


def _solve_gdpr_sla(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    statute = _fields(_one(pairs, "Statute"), "Statute")
    for key in ("gdpr", "ccpa"):
        if key not in statute:
            raise CardError("Statute needs gdpr and ccpa")
    limits = {"gdpr": _int(statute["gdpr"], "Statute gdpr"), "ccpa": _int(statute["ccpa"], "Statute ccpa")}
    if any(value <= 0 for value in limits.values()):
        raise CardError("Statute days must be above zero")
    on_time = 0
    breaches = 0
    unverified = 0
    pending = 0
    total = 0
    seen: set[str] = set()
    for token in _one(pairs, "Requests").split():
        parts = token.split(":")
        if len(parts) != 5 or not parts[0]:
            raise CardError("Requests tokens must hold id:law:received:purged:verified")
        if parts[0] in seen:
            raise CardError("Requests must not repeat an id")
        seen.add(parts[0])
        law = parts[1]
        if law not in limits:
            raise CardError("Requests law must be gdpr or ccpa")
        received = _date(parts[2], "Requests")
        verified = _int(parts[4], "Requests verified")
        if verified not in (0, 1):
            raise CardError("Requests verified must be 0 or 1")
        deadline = received + datetime.timedelta(days=limits[law])
        total += 1
        if verified == 0:
            unverified += 1
        if parts[3] == "0":
            pending += 1
            continue
        purged = _date(parts[3], "Requests")
        if purged > deadline:
            breaches += 1
        else:
            on_time += 1
    if total == 0:
        raise CardError("Requests must hold at least one request")
    verdict = "PASS" if breaches == 0 and unverified == 0 and pending == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("requests", str(total)),
        ("on_time", str(on_time)),
        ("breaches", str(breaches)),
        ("unverified", str(unverified)),
        ("pending", str(pending)),
        ("verdict", verdict),
    ]


def _pearson(pairs_x: list[float], pairs_y: list[float]) -> float:
    n = len(pairs_x)
    if n < 2:
        return 0.0
    mx = sum(pairs_x) / n
    my = sum(pairs_y) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(pairs_x, pairs_y))
    sxx = sum((x - mx) ** 2 for x in pairs_x)
    syy = sum((y - my) ** 2 for y in pairs_y)
    if sxx <= 0 or syy <= 0:
        return 0.0
    return sxy / math.sqrt(sxx * syy)


def _solve_geo_balance(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    groups = _fields(_one(pairs, "Groups"), "Groups")
    for key in ("treat", "hold"):
        if key not in groups:
            raise CardError("Groups needs treat and hold")
    treat = [part for part in groups["treat"].split(",") if part]
    hold = [part for part in groups["hold"].split(",") if part]
    if not treat or not hold:
        raise CardError("Groups needs at least one region per side")
    if set(treat) & set(hold):
        raise CardError("Groups must not overlap")
    series: dict[str, list[int]] = {}
    for token in _one(pairs, "Series").split():
        if ":" not in token:
            raise CardError("Series tokens must hold region:v,v,v")
        region, raw = token.split(":", 1)
        if region in series:
            raise CardError("Series must not repeat a region")
        values = [_int(part, "Series") for part in raw.split(",")]
        if len(values) < 2 or any(value < 0 for value in values):
            raise CardError("Series needs two or more daily values zero or above")
        series[region] = values
    if set(series) != set(treat) | set(hold):
        raise CardError("Series must name every region from Groups")
    width = len(series[treat[0]])
    if any(len(values) != width for values in series.values()):
        raise CardError("Series regions must hold the same number of days")
    treat_values = [sum(series[region][index] for region in treat) for index in range(width)]
    hold_values = [sum(series[region][index] for region in hold) for index in range(width)]
    corr_value = _pearson([float(v) for v in treat_values], [float(v) for v in hold_values])
    corr = Decimal(repr(corr_value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    treat_total = sum(treat_values)
    hold_total = sum(hold_values)
    if treat_total <= 0:
        raise CardError("Series treatment total must be above zero")
    parity = _pct(Decimal(hold_total), Decimal(treat_total))
    verdict = "PASS" if corr >= Decimal("0.950") and Decimal(90) <= parity <= Decimal(110) else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("regions", str(len(series))),
        ("treat_total", str(treat_total)),
        ("hold_total", str(hold_total)),
        ("corr", format(corr, "f")),
        ("parity_pct", _s(parity, 2)),
        ("verdict", verdict),
    ]


def _solve_gift_note(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    printer = _fields(_one(pairs, "Printer"), "Printer")
    for key in ("width", "lines", "block"):
        if key not in printer:
            raise CardError("Printer needs width, lines and block")
    width = _int(printer["width"], "Printer width")
    lines = _int(printer["lines"], "Printer lines")
    if width <= 0 or lines <= 0:
        raise CardError("Printer width and lines must be above zero")
    blocked_terms = [part.casefold() for part in printer["block"].split(",") if part]
    notes = _fields(_one(pairs, "Notes"), "Notes")
    overlong = 0
    blocked = 0
    max_lines = 0
    for note in notes.values():
        text = note.replace("-", " ")
        wrapped = (len(text) + width - 1) // width
        max_lines = max(max_lines, wrapped)
        if wrapped > lines:
            overlong += 1
        flat = text.casefold()
        if any(term in flat for term in blocked_terms):
            blocked += 1
    verdict = "PASS" if overlong == 0 and blocked == 0 else "HOLD"
    return [
        ("entity", name),
        ("date", day),
        ("notes", str(len(notes))),
        ("overlong", str(overlong)),
        ("blocked", str(blocked)),
        ("max_lines", str(max_lines)),
        ("verdict", verdict),
    ]


def _solve_gift_receipt(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    window = _fields(_one(pairs, "Window"), "Window")
    if "days" not in window:
        raise CardError("Window needs days")
    days = _int(window["days"], "Window days")
    if days <= 0:
        raise CardError("Window days must be above zero")
    leaks = 0
    mismatches = 0
    returns: list[datetime.date] = []
    total = 0
    seen: set[str] = set()
    for token in _one(pairs, "Receipts").split():
        parts = token.split(":")
        if len(parts) != 5 or not parts[0]:
            raise CardError("Receipts tokens must hold id:sku:qty:date:receipt")
        if parts[0] in seen:
            raise CardError("Receipts must not repeat an id")
        seen.add(parts[0])
        sku, qty_text, date_text, receipt = parts[1], parts[2], parts[3], parts[4]
        qty = _int(qty_text, "Receipts qty")
        ordered = _date(date_text, "Receipts")
        if qty <= 0:
            raise CardError("Receipts qty must be above zero")
        shown = receipt.split("*")
        if len(shown) < 2 or not shown[0] or not shown[1]:
            raise CardError("Receipts payload must hold sku*qty")
        total += 1
        if len(shown) > 2:
            leaks += 1
        if shown[0] != sku or shown[1] != qty_text:
            mismatches += 1
        returns.append(ordered + datetime.timedelta(days=days))
    if total == 0:
        raise CardError("Receipts must hold at least one order")
    verdict = "PASS" if leaks == 0 and mismatches == 0 else "FIX"
    return [
        ("entity", name),
        ("date", day),
        ("orders", str(total)),
        ("leaks", str(leaks)),
        ("mismatches", str(mismatches)),
        ("min_return_by", min(returns).isoformat()),
        ("verdict", verdict),
    ]


def _solve_registry(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    registry = _fields(_one(pairs, "Registry"), "Registry")
    for key in ("id", "hold"):
        if key not in registry:
            raise CardError("Registry needs id and hold")
    _int(registry["hold"], "Registry hold")
    requested = purchased = over_items = pending = 0
    seen: set[str] = set()
    for token in _one(pairs, "Items").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Items tokens must hold item:requested:purchased:thanked")
        if parts[0] in seen:
            raise CardError("Items must not repeat an item")
        seen.add(parts[0])
        want = _int(parts[1], "Items requested")
        got = _int(parts[2], "Items purchased")
        thanked = _int(parts[3], "Items thanked")
        if want < 0 or got < 0 or thanked not in (0, 1):
            raise CardError("Items needs counts zero or above and a thanked flag")
        requested += want
        purchased += got
        if got > want:
            over_items += 1
        if got > 0 and thanked == 0:
            pending += 1
    if not seen:
        raise CardError("Items must hold at least one item")
    verdict = "PASS" if over_items == 0 and pending == 0 else "FIX"
    return [
        ("entity", name),
        ("date", day),
        ("requested", str(requested)),
        ("purchased", str(purchased)),
        ("over_items", str(over_items)),
        ("pending_thanks", str(pending)),
        ("verdict", verdict),
    ]


def _solve_giftcard(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    gl_map = _fields(_one(pairs, "Gl"), "Gl")
    if "liability" not in gl_map:
        raise CardError("Gl needs liability")
    liability = _int(gl_map["liability"], "Gl liability")
    if liability < 0:
        raise CardError("Gl liability must be zero or above")
    negative = 0
    bad_voids = 0
    balance = 0
    total = 0
    seen: set[str] = set()
    for token in _one(pairs, "Cards").split():
        if ":" not in token:
            raise CardError("Cards tokens must hold id:event,event")
        ident, raw = token.split(":", 1)
        if not ident or ident in seen:
            raise CardError("Cards must hold unique card ids")
        seen.add(ident)
        events = [part for part in raw.split(",") if part]
        if not events:
            raise CardError("Cards needs at least one event")
        running = 0
        previous = 0
        card_negative = False
        for index, event in enumerate(events):
            if len(event) < 2 or event[0] not in ("I", "R", "V"):
                raise CardError("Cards events must start with I, R or V")
            amount = _int(event[1:], "Cards")
            if event[0] == "I":
                if amount <= 0:
                    raise CardError("Cards issue amounts must be positive")
            elif event[0] == "R":
                if amount >= 0:
                    raise CardError("Cards redeem amounts must be negative")
            else:
                if index == 0 or amount != -previous:
                    bad_voids += 1
            running += amount
            if running < 0:
                card_negative = True
            previous = amount
        if card_negative:
            negative += 1
        balance += running
        total += 1
    if total == 0:
        raise CardError("Cards must hold at least one card")
    gap = balance - liability
    verdict = "TIE" if negative == 0 and bad_voids == 0 and gap == 0 else "BREAK"
    return [
        ("entity", name),
        ("date", day),
        ("cards", str(total)),
        ("negative_cards", str(negative)),
        ("bad_voids", str(bad_voids)),
        ("balance_cents", str(balance)),
        ("gl_cents", str(liability)),
        ("gl_gap_cents", str(gap)),
        ("verdict", verdict),
    ]


def _solve_gmc(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rules = _fields(_one(pairs, "Rules"), "Rules")
    if "apparel" not in rules:
        raise CardError("Rules needs apparel")
    needed = {part for part in rules["apparel"].split(",") if part}
    if not needed:
        raise CardError("Rules apparel must list required attributes")
    missing = 0
    flags = 0
    total = 0
    seen: set[str] = set()
    for token in _one(pairs, "Products").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Products tokens must hold id:kind:attrs:ident")
        if parts[0] in seen:
            raise CardError("Products must not repeat an id")
        seen.add(parts[0])
        kind, attrs, ident = parts[1], parts[2], parts[3]
        if ident not in ("gtin", "mpn", "none"):
            raise CardError("Products ident must be gtin, mpn or none")
        present = set() if attrs == "none" else {part for part in attrs.split(",") if part}
        total += 1
        if kind == "apparel" and not needed.issubset(present):
            missing += 1
        if ident == "none":
            flags += 1
    if total == 0:
        raise CardError("Products must hold at least one product")
    verdict = "PASS" if missing == 0 and flags == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("products", str(total)),
        ("apparel_missing", str(missing)),
        ("ident_flags", str(flags)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-forecast-hierarchy-tieout": _solve_forecast_override,
    "cx-form-step-abandon-audit": _solve_form_abandon,
    "cx-forum-unanswered-48h-queue": _solve_forum_queue,
    "cx-free-ship-threshold-margin": _solve_free_ship,
    "cx-freemium-unit-cost-guard": _solve_freemium,
    "cx-funnel-step-ts-order-qa": _solve_session_order,
    "cx-fx-price-rounding-audit": _solve_fx_book,
    "cx-fx-refund-diff-audit": _solve_fx_refund,
    "cx-g2-review-feature-trend": _solve_review_trend,
    "cx-ga4-purchase-dedup-tie": _solve_ga4_tie,
    "cx-gallery-alt-text-a11y-qa": _solve_alt_lint,
    "cx-gateway-interchange-fee-audit": _solve_interchange,
    "cx-gbp-bulk-csv-schema-lint": _solve_gbp_lint,
    "cx-gdpr-erasure-30day-ledger": _solve_gdpr_sla,
    "cx-geo-holdout-balance-check": _solve_geo_balance,
    "cx-gift-message-print-lint": _solve_gift_note,
    "cx-gift-receipt-mask-verify": _solve_gift_receipt,
    "cx-gift-registry-fulfill-audit": _solve_registry,
    "cx-giftcard-ledger-cent-tieout": _solve_giftcard,
    "cx-gmc-conditional-attr-check": _solve_gmc,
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
    answer = SOLVERS[task_id](pairs)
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
