#!/usr/bin/env python3
"""Deterministic solver for the cx-mktg-budget-po-accrual-tie Project 90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of four short brief rows. Dispatches on task_id to twenty dedicated solvers
covering marketing budget accruals, mobile crash gates, MoSCoW caps, MPN
canonical keys, MQL decay, multi-touch credit, warehouse transfers, brand
aliasing, attach matrices, FX parity, multi-year kickers, MAP dates, named
account overrides, NDR and GRR cohorts, negative keywords, referral rewards,
newsletter slots, N-1 schema gates, noindex conflicts and notification noise.
Money and ratio math uses Decimal with ROUND_HALF_UP. Prints one compact JSON
card with task_id and answer lines.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
from pathlib import Path

# ==== shared core begin ====
TASK_IDS = (
    "cx-mktg-budget-po-accrual-tie",
    "cx-mobile-rollout-crash-gate",
    "cx-moscow-must-60pct-cap",
    "cx-mpn-canonical-normalize",
    "cx-mql-decay-score-calc",
    "cx-mta-attribution-sum-100",
    "cx-multi-wh-stock-transfer-plan",
    "cx-multibrand-alias-route",
    "cx-multiproduct-attach-matrix",
    "cx-multiregion-pricebook-parity",
    "cx-multiyear-comm-uplift-calc",
    "cx-mutual-action-plan-dates",
    "cx-named-acct-route-override",
    "cx-ndr-grr-cohort-cent-tie",
    "cx-neg-keyword-conflict-check",
    "cx-newsletter-ref-reward-tie",
    "cx-newsletter-slot-conflict",
    "cx-nminus1-schema-compat-gate",
    "cx-noindex-canonical-conflict",
    "cx-notif-ctr-optout-score",
)

CUES = {
    "cx-mktg-budget-po-accrual-tie": "Marketing budget accrual",
    "cx-mobile-rollout-crash-gate": "Mobile crash gate",
    "cx-moscow-must-60pct-cap": "MoSCoW 60 percent cap",
    "cx-mpn-canonical-normalize": "MPN canonical dedupe",
    "cx-mql-decay-score-calc": "MQL decay score",
    "cx-mta-attribution-sum-100": "Multi-touch credit tie",
    "cx-multi-wh-stock-transfer-plan": "Stock transfer plan",
    "cx-multibrand-alias-route": "Multi-brand alias route",
    "cx-multiproduct-attach-matrix": "Sequential attach matrix",
    "cx-multiregion-pricebook-parity": "Price parity FX",
    "cx-multiyear-comm-uplift-calc": "Multi-year uplift",
    "cx-mutual-action-plan-dates": "MAP backward dates",
    "cx-named-acct-route-override": "Named account override",
    "cx-ndr-grr-cohort-cent-tie": "NDR GRR cohort tie",
    "cx-neg-keyword-conflict-check": "Negative keyword block",
    "cx-newsletter-ref-reward-tie": "Referral reward tie",
    "cx-newsletter-slot-conflict": "Newsletter slot conflict",
    "cx-nminus1-schema-compat-gate": "N-1 schema gate",
    "cx-noindex-canonical-conflict": "Noindex canonical QA",
    "cx-notif-ctr-optout-score": "Notification noise audit",
}

REQUIRED = {
    "cx-mktg-budget-po-accrual-tie": ("Task", "Entity", "Tolerance", "Centers"),
    "cx-mobile-rollout-crash-gate": ("Task", "Entity", "Policy", "Builds"),
    "cx-moscow-must-60pct-cap": ("Task", "Entity", "Cap", "Items"),
    "cx-mpn-canonical-normalize": ("Task", "Entity", "Rule", "Parts"),
    "cx-mql-decay-score-calc": ("Task", "Entity", "Rule", "Events"),
    "cx-mta-attribution-sum-100": ("Task", "Entity", "Deal", "Touches"),
    "cx-multi-wh-stock-transfer-plan": ("Task", "Entity", "Buffer", "Warehouses"),
    "cx-multibrand-alias-route": ("Task", "Entity", "Brands", "Tickets"),
    "cx-multiproduct-attach-matrix": ("Task", "Entity", "Rule", "Owners"),
    "cx-multiregion-pricebook-parity": ("Task", "Entity", "Base", "Books"),
    "cx-multiyear-comm-uplift-calc": ("Task", "Entity", "Kicker", "Deals"),
    "cx-mutual-action-plan-dates": ("Task", "Entity", "Go", "Tasks"),
    "cx-named-acct-route-override": ("Task", "Entity", "Targets", "Leads"),
    "cx-ndr-grr-cohort-cent-tie": ("Task", "Entity", "Rule", "Cohorts"),
    "cx-neg-keyword-conflict-check": ("Task", "Entity", "Neg", "Keywords"),
    "cx-newsletter-ref-reward-tie": ("Task", "Entity", "Tiers", "Subs"),
    "cx-newsletter-slot-conflict": ("Task", "Entity", "Cpm", "Orders"),
    "cx-nminus1-schema-compat-gate": ("Task", "Entity", "Spec", "Changes"),
    "cx-noindex-canonical-conflict": ("Task", "Entity", "Need", "Pages"),
    "cx-notif-ctr-optout-score": ("Task", "Entity", "Rule", "Types"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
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


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _cents(value: Decimal) -> str:
    return str(int(_q(value, 0)))


def _ratio(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a percentage needs a positive total")
    with localcontext() as ctx:
        ctx.prec = 40
        return Decimal(100) * part / whole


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


def _fields(text: str, sep: str = " ") -> dict[str, str]:
    tokens = text.split(sep) if sep != " " else text.split()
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


def _rows(pairs: list[tuple[str, str]], label: str) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        out.append(chunk.split())
    if not out:
        raise CardError(f"{label} must hold at least one row")
    return out


def _recs(pairs: list[tuple[str, str]], label: str, width: int) -> list[list[str]]:
    out: list[list[str]] = []
    for tokens in _rows(pairs, label):
        if len(tokens) != width:
            raise CardError(f"{label} rows must hold {width} fields")
        out.append(tokens)
    return out


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, datetime.date]:
    raw = _one(pairs, "Entity")
    if " | Date: " not in raw:
        raise CardError("the Entity line must hold Entity: name | Date: YYYY-MM-DD")
    name, date_text = raw.split(" | Date: ", 1)
    name = name.strip()
    if not name or "|" in name:
        raise CardError("the Entity line must hold a name before the date")
    return name, _date(date_text.strip(), "Date")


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
                    raise CardError(f"copied lines match {other} keys, set task_id to {other}")
            raise CardError("the Task line must repeat the cue printed in the brief")
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _pct_text(value: Decimal, places: int) -> str:
    return _s(value, places)


def _bday(day: datetime.date, step: int) -> datetime.date:
    cur = day
    while True:
        cur = cur + datetime.timedelta(days=step)
        if cur.weekday() < 5:
            return cur


def _bdays_back(day: datetime.date, count: int) -> datetime.date:
    cur = day
    for _ in range(count):
        cur = _bday(cur, -1)
    return cur


def _apportion(total: int, weights: list[Decimal]) -> list[int]:
    if total < 0:
        raise CardError("the apportioned total must be zero or above")
    size = len(weights)
    pooled = sum(weights)
    if size == 0 or pooled <= 0:
        raise CardError("an apportionment needs a positive weight")
    with localcontext() as ctx:
        ctx.prec = 40
        exact = [Decimal(total) * weight / pooled for weight in weights]
    base = [int(value) for value in exact]
    rest = total - sum(base)
    order = sorted(range(size), key=lambda index: (-(exact[index] - base[index]), index))
    for slot in range(rest):
        base[order[slot % size]] += 1
    return base


# ==== shared core end ====


def _solve_budget_accrual(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    tolerance = _fields(_one(pairs, "Tolerance"), ";")
    _need(tolerance, ("pct",))
    limit = _dec(tolerance["pct"], "Tolerance")
    if limit < 0:
        raise CardError("Tolerance pct must be zero or above")
    centers: list[tuple[str, int, int, int]] = []
    seen: set[str] = set()
    for name, plan, po, ap in _recs(pairs, "Centers", 4):
        if name in seen:
            raise CardError("Centers must use one name per cost center")
        seen.add(name)
        planned, committed, paid = _int(plan, "Centers"), _int(po, "Centers"), _int(ap, "Centers")
        if planned <= 0 or committed < 0 or paid < 0:
            raise CardError("Centers need a positive plan and non-negative amounts")
        centers.append((name, planned, committed, paid))
    plan_total = sum(row[1] for row in centers)
    po_total = sum(row[2] for row in centers)
    ap_total = sum(row[3] for row in centers)
    accrual = sum(max(0, row[2] - row[3]) for row in centers)
    over = 0
    worst = centers[0][0]
    worst_pct = _ratio(Decimal(centers[0][2] - centers[0][1]), Decimal(centers[0][1]))
    for name, planned, committed, _paid in centers:
        pct = _ratio(Decimal(committed - planned), Decimal(planned))
        if pct > limit:
            over += 1
        if pct > worst_pct or (pct == worst_pct and name < worst):
            worst, worst_pct = name, pct
    verdict = "REVIEW" if over else "OK"
    return _head(pairs) + [
        ("centers", str(len(centers))),
        ("plan_cents", str(plan_total)),
        ("po_cents", str(po_total)),
        ("ap_cents", str(ap_total)),
        ("accrual_cents", str(accrual)),
        ("over_count", str(over)),
        ("worst_cc", worst),
        ("verdict", verdict),
    ]


def _solve_crash_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    policy = _fields(_one(pairs, "Policy"), ";")
    _need(policy, ("free", "anr", "spike"))
    free_floor = _dec(policy["free"], "Policy")
    anr_cap = _dec(policy["anr"], "Policy")
    spike_cap = _dec(policy["spike"], "Policy")
    if not Decimal(0) < free_floor < Decimal(100) or anr_cap < 0 or spike_cap < 0:
        raise CardError("Policy needs a free floor under 100 and caps at zero or above")
    builds: list[tuple[str, int, int, int, Decimal]] = []
    seen: set[str] = set()
    for build, sessions, crashes, anrs, spike in _recs(pairs, "Builds", 5):
        if build in seen:
            raise CardError("Builds must use one row per build")
        seen.add(build)
        total, bad, noise = _int(sessions, "Builds"), _int(crashes, "Builds"), _int(anrs, "Builds")
        if total <= 0 or not 0 <= bad <= total or not 0 <= noise <= total:
            raise CardError("Builds need positive sessions and crashes within the session count")
        ratio = _dec(spike, "Builds")
        if ratio < 0:
            raise CardError("Builds spike ratio must be zero or above")
        builds.append((build, total, bad, noise, ratio))
    free_min = min(_ratio(Decimal(total - bad), Decimal(total)) for _b, total, bad, _n, _s in builds)
    anr_max = max(_ratio(Decimal(noise), Decimal(total)) for _b, total, _bad, noise, _s in builds)
    spike_max = max(row[4] for row in builds)
    failing = 0
    for _build, total, bad, noise, ratio in builds:
        free = _ratio(Decimal(total - bad), Decimal(total))
        anr = _ratio(Decimal(noise), Decimal(total))
        if free < free_floor or anr > anr_cap or ratio > spike_cap:
            failing += 1
    verdict = "HALT" if failing else "STEP"
    return _head(pairs) + [
        ("builds", str(len(builds))),
        ("crash_free_min", _pct_text(free_min, 4)),
        ("anr_max", _pct_text(anr_max, 4)),
        ("spike_max", _s(spike_max, 2)),
        ("failing", str(failing)),
        ("verdict", verdict),
    ]


def _solve_moscow_cap(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    cap = _fields(_one(pairs, "Cap"), ";")
    _need(cap, ("pct",))
    limit = _dec(cap["pct"], "Cap")
    if not Decimal(0) <= limit <= Decimal(100):
        raise CardError("Cap pct must fall between zero and one hundred")
    days: dict[str, int] = {}
    for bucket, amount in _recs(pairs, "Items", 2):
        key = bucket.upper()
        if key not in {"MUST", "SHOULD", "COULD", "WONT"} or key in days:
            raise CardError("Items must hold MUST, SHOULD, COULD and WONT once each")
        value = _int(amount, "Items")
        if value < 0:
            raise CardError("Items engineering days must be zero or above")
        days[key] = value
    if set(days) != {"MUST", "SHOULD", "COULD", "WONT"}:
        raise CardError("Items must hold MUST, SHOULD, COULD and WONT once each")
    committed = days["MUST"] + days["SHOULD"] + days["COULD"]
    if committed <= 0:
        raise CardError("Items need a positive committed day total")
    must_pct = _ratio(Decimal(days["MUST"]), Decimal(committed))
    verdict = "OVER" if must_pct > limit else "PASS"
    return _head(pairs) + [
        ("must_days", str(days["MUST"])),
        ("should_days", str(days["SHOULD"])),
        ("could_days", str(days["COULD"])),
        ("wont_days", str(days["WONT"])),
        ("must_pct", _pct_text(must_pct, 2)),
        ("verdict", verdict),
    ]


def _solve_mpn_canon(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Rule"), ";")
    _need(rule, ("brand",))
    if rule["brand"] != "strip":
        raise CardError("Rule brand must be strip")
    rows: list[tuple[str, str, str]] = []
    for brand, mpn in _recs(pairs, "Parts", 2):
        if not brand.strip() or not mpn.strip():
            raise CardError("Parts need a brand and a part number")
        letters = "".join(ch for ch in mpn.upper() if ch.isalnum())
        brand_key = "".join(ch for ch in brand.upper() if ch.isalnum())
        if not letters or not brand_key:
            raise CardError("Parts need alphanumeric brand and part tokens")
        core = letters[len(brand_key):] if letters.startswith(brand_key) else letters
        if not core:
            raise CardError("Parts must keep a part token after the brand prefix")
        rows.append((brand_key + "-" + core, mpn.upper(), brand))
    keys: dict[str, list[str]] = {}
    for canon, mpn, _brand in rows:
        keys.setdefault(canon, []).append(mpn)
    dup_keys = [canon for canon, members in keys.items() if len(set(members)) >= 2]
    collided = sum(len(keys[canon]) for canon in dup_keys)
    verdict = "DUPES" if dup_keys else "UNIQUE"
    return _head(pairs) + [
        ("parts", str(len(rows))),
        ("unique_keys", str(len(keys))),
        ("dup_groups", str(len(dup_keys))),
        ("collided", str(collided)),
        ("verdict", verdict),
    ]


def _solve_mql_decay(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Rule"), ";")
    _need(rule, ("half", "mql"))
    half = _dec(rule["half"], "Rule")
    threshold = _dec(rule["mql"], "Rule")
    if half <= 0 or threshold < 0:
        raise CardError("Rule needs a positive half life and a threshold at zero or above")
    events: list[tuple[str, int, int]] = []
    seen: set[str] = set()
    for kind, points, days in _recs(pairs, "Events", 3):
        if kind in seen:
            raise CardError("Events must use one row per event kind")
        seen.add(kind)
        weight, age = _int(points, "Events"), _int(days, "Events")
        if weight <= 0 or age < 0:
            raise CardError("Events need positive points and zero or above days")
        events.append((kind, weight, age))
    with localcontext() as ctx:
        ctx.prec = 40
        decay = [Decimal(weight) * (Decimal("0.5") ** (Decimal(age) / half)) for _k, weight, age in events]
    score = _q(sum(decay), 4)
    best = 0
    for index in range(1, len(events)):
        if decay[index] > decay[best]:
            best = index
    verdict = "MQL" if score >= threshold else "NURTURE"
    return _head(pairs) + [
        ("events", str(len(events))),
        ("decay_score", _s(score, 4)),
        ("top_event", events[best][0]),
        ("threshold", _s(threshold, 4)),
        ("verdict", verdict),
    ]


def _solve_mta_credit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    deal = _fields(_one(pairs, "Deal"), ";")
    _need(deal, ("cents", "model"))
    total = _int(deal["cents"], "Deal")
    model = deal["model"].lower()
    if total <= 0:
        raise CardError("Deal cents must be positive")
    if model not in {"linear", "first", "last", "wshape"}:
        raise CardError("Deal model must be linear, first, last or wshape")
    touches = [token[0] for token in _recs(pairs, "Touches", 1)]
    if len(touches) != len(set(touches)):
        raise CardError("Touches must use one name per touch")
    count = len(touches)
    if model == "linear":
        weights = [Decimal(1) for _ in touches]
    elif model == "first":
        weights = [Decimal(1) if index == 0 else Decimal(0) for index in range(count)]
    elif model == "last":
        weights = [Decimal(1) if index == count - 1 else Decimal(0) for index in range(count)]
    elif count == 1:
        weights = [Decimal(1)]
    elif count == 2:
        weights = [Decimal("0.5"), Decimal("0.5")]
    else:
        middle = Decimal("0.4") / Decimal(count - 2)
        weights = [Decimal("0.3")] + [middle] * (count - 2) + [Decimal("0.3")]
    credits = _apportion(total, weights)
    top = 0
    for index in range(1, count):
        if credits[index] > credits[top]:
            top = index
    verdict = "TIE" if sum(credits) == total else "DELTA"
    return _head(pairs) + [
        ("touches", str(count)),
        ("model", model),
        ("deal_cents", str(total)),
        ("top_touch", touches[top]),
        ("top_cents", str(credits[top])),
        ("credit_sum", str(sum(credits))),
        ("verdict", verdict),
    ]


def _solve_stock_transfer(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    buffer = _fields(_one(pairs, "Buffer"), ";")
    _need(buffer, ("pct",))
    pct = _dec(buffer["pct"], "Buffer")
    if pct < 0:
        raise CardError("Buffer pct must be zero or above")
    rows: list[tuple[str, int, int]] = []
    seen: set[str] = set()
    for name, stock, demand in _recs(pairs, "Warehouses", 3):
        if name in seen:
            raise CardError("Warehouses must use one name per site")
        seen.add(name)
        have, need = _int(stock, "Warehouses"), _int(demand, "Warehouses")
        if have < 0 or need < 0:
            raise CardError("Warehouses need stock and demand at zero or above")
        rows.append((name, have, need))
    factor = Decimal(1) + pct / Decimal(100)
    surplus: dict[str, int] = {}
    deficit: dict[str, int] = {}
    for name, have, need in rows:
        target = int((Decimal(need) * factor).to_integral_value(rounding=ROUND_CEILING))
        surplus[name] = max(0, have - target)
        deficit[name] = max(0, target - have)
    supply = sum(surplus.values())
    demand = sum(deficit.values())
    moved = min(supply, demand)
    sources = [[name, surplus[name]] for name in sorted(surplus) if surplus[name] > 0]
    sinks = [[name, deficit[name]] for name in sorted(deficit) if deficit[name] > 0]
    transfers = 0
    cursor = 0
    for sink_name, sink_need in sinks:
        need = sink_need
        while need > 0 and cursor < len(sources):
            src_name, src_have = sources[cursor]
            take = min(need, src_have)
            if take > 0:
                transfers += 1
                need -= take
                sources[cursor][1] -= take
            if sources[cursor][1] == 0:
                cursor += 1
    verdict = "PLAN" if moved else "BALANCED"
    return _head(pairs) + [
        ("warehouses", str(len(rows))),
        ("surplus_units", str(supply)),
        ("deficit_units", str(demand)),
        ("moved_units", str(moved)),
        ("transfers", str(transfers)),
        ("verdict", verdict),
    ]


def _solve_brand_alias(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    brands = _fields(_one(pairs, "Brands"), ";")
    if not brands:
        raise CardError("Brands needs at least one domain brand pair")
    tickets: list[tuple[str, str, str]] = []
    for email, order in _recs(pairs, "Tickets", 2):
        if "@" not in email or "-" not in order:
            raise CardError("Tickets need an email and a prefixed order id")
        domain = email.split("@", 1)[1].lower()
        if domain not in brands:
            raise CardError("Tickets domains must appear in Brands")
        prefix = order.split("-", 1)[0]
        tickets.append((domain, prefix, brands[domain]))
    resolved = {brand.upper() for _d, _p, brand in tickets}
    matched = sum(1 for _d, prefix, brand in tickets if prefix == brand)
    mismatch = len(tickets) - matched
    verdict = "FIX" if mismatch else "OK"
    return _head(pairs) + [
        ("tickets", str(len(tickets))),
        ("brands", str(len(resolved))),
        ("matched", str(matched)),
        ("mismatch", str(mismatch)),
        ("verdict", verdict),
    ]


def _solve_attach_matrix(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Rule"), ";")
    _need(rule, ("base", "min", "arr"))
    base = rule["base"].upper()
    floor = _dec(rule["min"], "Rule")
    arr = _int(rule["arr"], "Rule")
    if arr < 0 or floor < 0:
        raise CardError("Rule needs arr and min at zero or above")
    owners: list[tuple[str, set[str]]] = []
    seen: set[str] = set()
    products: set[str] = set()
    for tokens in _rows(pairs, "Owners"):
        if len(tokens) < 2:
            raise CardError("Owners rows need a customer and at least one product")
        name = tokens[0]
        if name in seen:
            raise CardError("Owners must use one row per customer")
        seen.add(name)
        held = {token.upper() for token in tokens[1:]}
        if len(held) != len(tokens) - 1:
            raise CardError("Owners rows must not repeat a product")
        products |= held
        owners.append((name, held))
    base_owners = sum(1 for _n, held in owners if base in held)
    if base_owners == 0:
        raise CardError("Owners must hold at least one base product owner")
    targets = sorted(products - {base})
    if len(targets) < 2:
        raise CardError("Owners must hold at least two non-base products")
    first, second = targets[0], targets[1]
    first_pct = _ratio(Decimal(sum(1 for _n, held in owners if base in held and first in held)), Decimal(base_owners))
    second_pct = _ratio(Decimal(sum(1 for _n, held in owners if base in held and second in held)), Decimal(base_owners))
    if first_pct >= second_pct:
        top, top_pct = first, first_pct
    else:
        top, top_pct = second, second_pct
    attach = _cents(Decimal(arr) * top_pct / Decimal(100))
    verdict = "SELL" if top_pct >= floor else "HOLD"
    return _head(pairs) + [
        ("owners", str(len(owners))),
        ("a_owners", str(base_owners)),
        ("t1_pct", _pct_text(first_pct, 2)),
        ("t2_pct", _pct_text(second_pct, 2)),
        ("top_attach", top),
        ("attach_cents", attach),
        ("verdict", verdict),
    ]


def _solve_price_parity(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    base = _fields(_one(pairs, "Base"), ";")
    _need(base, ("usd", "tol"))
    anchor = _dec(base["usd"], "Base")
    tol = _dec(base["tol"], "Base")
    if anchor <= 0 or tol < 0:
        raise CardError("Base needs a positive usd price and a tolerance at zero or above")
    books: list[tuple[str, Decimal, Decimal]] = []
    seen: set[str] = set()
    for ccy, price, fx in _recs(pairs, "Books", 3):
        if ccy in seen:
            raise CardError("Books must use one currency per row")
        seen.add(ccy)
        amount, rate = _dec(price, "Books"), _dec(fx, "Books")
        if amount <= 0 or rate <= 0:
            raise CardError("Books need a positive price and FX rate")
        books.append((ccy, amount, rate))
    devs: list[Decimal] = []
    for _ccy, amount, rate in books:
        usd = amount * rate
        devs.append((usd - anchor) * Decimal(100) / anchor)
    worst = max(abs(dev) for dev in devs)
    violations = sum(1 for dev in devs if abs(dev) > tol)
    arbitrage = sum(1 for dev in devs if dev < -tol)
    verdict = "PARITY" if violations == 0 else "DRIFT"
    return _head(pairs) + [
        ("books", str(len(books))),
        ("base_usd", _s(anchor, 2)),
        ("max_dev_pct", _s(worst, 4)),
        ("violations", str(violations)),
        ("arbitrage", str(arbitrage)),
        ("verdict", verdict),
    ]


def _solve_multiyear_uplift(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    kicker = _fields(_one(pairs, "Kicker"), ";")
    _need(kicker, ("y2", "y3", "cap"))
    y2 = _dec(kicker["y2"], "Kicker")
    y3 = _dec(kicker["y3"], "Kicker")
    cap = _dec(kicker["cap"], "Kicker")
    if min(y2, y3, cap) < 0:
        raise CardError("Kicker values must be zero or above")
    deals: list[tuple[str, int, int]] = []
    seen: set[str] = set()
    for deal, arr, years in _recs(pairs, "Deals", 3):
        if deal in seen:
            raise CardError("Deals must use one id per deal")
        seen.add(deal)
        value, term = _int(arr, "Deals"), _int(years, "Deals")
        if value <= 0 or term not in {2, 3}:
            raise CardError("Deals need a positive ARR and a two or three year term")
        deals.append((deal, value, term))
    base_cents = sum(row[1] for row in deals)
    kicker_cents = 0
    over = 0
    for _deal, value, term in deals:
        pct = y2 + (y3 if term == 3 else Decimal(0))
        kicker_cents += int(_q(Decimal(value) * pct / Decimal(100), 0))
        if pct > cap:
            over += 1
    verdict = "CAP" if over else "OK"
    return _head(pairs) + [
        ("deals", str(len(deals))),
        ("y1_cents", str(base_cents)),
        ("kicker_cents", str(kicker_cents)),
        ("tcv_cents", str(base_cents + kicker_cents)),
        ("over_cap", str(over)),
        ("verdict", verdict),
    ]


def _solve_map_dates(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    go = _fields(_one(pairs, "Go"), ";")
    _need(go, ("date", "floor"))
    finish_day = _date(go["date"], "Go")
    floor = _date(go["floor"], "Go")
    if finish_day.weekday() >= 5:
        raise CardError("Go date must be a weekday")
    rows: list[tuple[str, int, str]] = []
    names: set[str] = set()
    for task, dur, pred in _recs(pairs, "Tasks", 3):
        if task in names:
            raise CardError("Tasks must use one name per task")
        names.add(task)
        span = _int(dur, "Tasks")
        if span <= 0:
            raise CardError("Tasks durations must be positive")
        rows.append((task, span, pred))
    preds: dict[str, str | None] = {}
    for task, _span, pred in rows:
        if pred != "none" and pred not in names:
            raise CardError("Tasks predecessors must name a listed task")
        if pred == task:
            raise CardError("Tasks must not depend on themselves")
        preds[task] = None if pred == "none" else pred
    succs: dict[str, list[str]] = {task: [] for task in names}
    for task, pred in preds.items():
        if pred is not None:
            succs[pred].append(task)
    state: dict[str, int] = {}

    def walk(task: str) -> int:
        if state.get(task) == 1:
            raise CardError("Tasks must form an acyclic plan")
        if state.get(task) == 2:
            return 1
        state[task] = 1
        for nxt in succs[task]:
            walk(nxt)
        state[task] = 2
        return 1

    for task in sorted(names):
        walk(task)
    spans: dict[str, int] = {task: span for task, span, _pred in rows}
    starts: dict[str, datetime.date] = {}

    def resolve(task: str) -> datetime.date:
        if task in starts:
            return starts[task]
        if not succs[task]:
            finish = finish_day
        else:
            latest = min(resolve(nxt) for nxt in succs[task])
            finish = _bdays_back(latest, 1)
        starts[task] = _bdays_back(finish, spans[task] - 1)
        return starts[task]

    for task, _span, _pred in rows:
        resolve(task)
    memo: dict[str, int] = {}

    def longest(task: str) -> int:
        if task in memo:
            return memo[task]
        best = 0
        for nxt in succs[task]:
            best = max(best, longest(nxt))
        memo[task] = spans[task] + best
        return memo[task]

    critical = max(longest(task) for task in names)
    earliest = min(starts.values())
    late = sum(1 for day in starts.values() if day < floor)
    verdict = "LATE" if late else "FITS"
    return _head(pairs) + [
        ("tasks", str(len(rows))),
        ("critical_days", str(critical)),
        ("earliest_start", earliest.isoformat()),
        ("late_tasks", str(late)),
        ("verdict", verdict),
    ]


def _solve_named_acct(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    targets = _fields(_one(pairs, "Targets"), ";")
    if not targets:
        raise CardError("Targets needs at least one domain owner pair")
    rows: list[tuple[str, str, str | None]] = []
    for lead, email, owner in _recs(pairs, "Leads", 3):
        if "@" not in email:
            raise CardError("Leads must hold an email address")
        domain = email.split("@", 1)[1].lower()
        rows.append((lead, owner, targets.get(domain)))
    overrides = sum(1 for _l, owner, target in rows if target is not None and target != owner)
    matched = sum(1 for _l, owner, target in rows if target is not None and target == owner)
    unmatched = sum(1 for _l, _o, target in rows if target is None)
    verdict = "FIX" if overrides else "OK"
    return _head(pairs) + [
        ("leads", str(len(rows))),
        ("overrides", str(overrides)),
        ("matched", str(matched)),
        ("unmatched", str(unmatched)),
        ("verdict", verdict),
    ]


def _solve_ndr_cohort(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Rule"), ";")
    _need(rule, ("base",))
    if rule["base"] != "t0":
        raise CardError("Rule base must be t0")
    rows: list[tuple[str, int, int, int, int, int]] = []
    seen: set[str] = set()
    for year, arr0, retained, expansion, logos0, logos_now in _recs(pairs, "Cohorts", 6):
        if year in seen or len(year) != 4 or not year.isdigit():
            raise CardError("Cohorts must use one four digit year per row")
        seen.add(year)
        start, keep, grow = _int(arr0, "Cohorts"), _int(retained, "Cohorts"), _int(expansion, "Cohorts")
        before, after = _int(logos0, "Cohorts"), _int(logos_now, "Cohorts")
        if start <= 0 or keep < 0 or grow < 0 or keep > start or before <= 0 or not 0 <= after <= before:
            raise CardError("Cohorts need positive start ARR, retained within start and month end logos within start")
        rows.append((year, start, keep, grow, before, after))
    arr0 = sum(row[1] for row in rows)
    retained = sum(row[2] for row in rows)
    expansion = sum(row[3] for row in rows)
    logos0 = sum(row[4] for row in rows)
    logos_now = sum(row[5] for row in rows)
    grr = _ratio(Decimal(retained), Decimal(arr0))
    ndr = _ratio(Decimal(retained + expansion), Decimal(arr0))
    logo_churn = _ratio(Decimal(logos0 - logos_now), Decimal(logos0))
    verdict = "CONTRACTION" if ndr < Decimal(100) else "STABLE"
    return _head(pairs) + [
        ("cohorts", str(len(rows))),
        ("arr0_cents", str(arr0)),
        ("grr_pct", _pct_text(grr, 4)),
        ("ndr_pct", _pct_text(ndr, 4)),
        ("churn_cents", str(arr0 - retained)),
        ("logo_churn_pct", _pct_text(logo_churn, 4)),
        ("verdict", verdict),
    ]


def _solve_negative_keywords(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    negatives: list[tuple[str, str]] = []
    for term, match in _recs(pairs, "Neg", 2):
        kind = match.lower()
        if kind not in {"broad", "phrase", "exact"}:
            raise CardError("Neg match must be broad, phrase or exact")
        negatives.append((term.replace("-", " ").lower(), kind))
    keywords: list[tuple[str, str]] = []
    seen: set[str] = set()
    for word, match in _recs(pairs, "Keywords", 2):
        kind = match.lower()
        if kind not in {"broad", "phrase", "exact"}:
            raise CardError("Keywords match must be broad, phrase or exact")
        if word in seen:
            raise CardError("Keywords must use one row per keyword")
        seen.add(word)
        keywords.append((word, kind))
    blocked: list[str] = []
    for word, _kind in keywords:
        text = word.replace("-", " ").lower()
        words = text.split()
        hit = False
        for term, kind in negatives:
            pieces = term.split()
            spans = [words[i:i + len(pieces)] == pieces for i in range(len(words) - len(pieces) + 1)]
            if kind == "broad" and all(piece in words for piece in pieces):
                hit = True
            elif kind == "phrase" and any(spans):
                hit = True
            elif kind == "exact" and term == text:
                hit = True
            if hit:
                break
        if hit:
            blocked.append(word)
    worst = min(blocked) if blocked else "NONE"
    verdict = "BLOCKED" if blocked else "CLEAR"
    return _head(pairs) + [
        ("keywords", str(len(keywords))),
        ("blocked", str(len(blocked))),
        ("active", str(len(keywords) - len(blocked))),
        ("worst_kw", worst),
        ("verdict", verdict),
    ]


def _solve_referral_reward(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    tiers: dict[int, int] = {}
    for need, reward in _fields(_one(pairs, "Tiers"), ";").items():
        try:
            count, amount = int(need), int(reward)
        except ValueError as exc:
            raise CardError("Tiers must hold one positive referral count and reward per row") from exc
        if count <= 0 or amount <= 0 or count in tiers:
            raise CardError("Tiers must hold one positive referral count and reward per row")
        tiers[count] = amount
    ladder = sorted(tiers.items())
    subs: list[tuple[str, int, int]] = []
    seen: set[str] = set()
    for sub, refs, paid in _recs(pairs, "Subs", 3):
        if sub in seen:
            raise CardError("Subs must use one id per subscriber")
        seen.add(sub)
        verified, fulfilled = _int(refs, "Subs"), _int(paid, "Subs")
        if verified < 0 or fulfilled < 0:
            raise CardError("Subs need referral and fulfilled amounts at zero or above")
        subs.append((sub, verified, fulfilled))
    due = 0
    fulfilled = 0
    overpaid = 0
    for _sub, refs, paid in subs:
        reward = 0
        for need, amount in ladder:
            if refs >= need:
                reward = amount
        due += reward
        fulfilled += paid
        if paid > reward:
            overpaid += 1
    verdict = "TIE" if due == fulfilled else "DELTA"
    return _head(pairs) + [
        ("subs", str(len(subs))),
        ("verified", str(sum(row[1] for row in subs))),
        ("due_cents", str(due * 100)),
        ("fulfilled_cents", str(fulfilled * 100)),
        ("overpaid", str(overpaid)),
        ("verdict", verdict),
    ]


def _solve_slot_conflict(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    cpm = _fields(_one(pairs, "Cpm"), ";")
    _need(cpm, ("cap",))
    cap = _int(cpm["cap"], "Cpm")
    if cap != 1:
        raise CardError("Cpm cap must be one")
    orders: list[tuple[str, datetime.date, datetime.date, int, Decimal]] = []
    seen: set[str] = set()
    for oid, start, end, sends, rate in _recs(pairs, "Orders", 5):
        if oid in seen:
            raise CardError("Orders must use one id per insertion")
        seen.add(oid)
        first, last = _date(start, "Orders"), _date(end, "Orders")
        volume, price = _int(sends, "Orders"), _dec(rate, "Orders")
        if first > last or volume < 0 or price <= 0:
            raise CardError("Orders need start on or before end, sends at zero or above and a positive CPM")
        orders.append((oid, first, last, volume, price))
    collisions = 0
    for index, left in enumerate(orders):
        for right in orders[index + 1:]:
            if left[1] <= right[2] and right[1] <= left[2]:
                collisions += 1
    sends = sum(row[3] for row in orders)
    cost = sum((_q(Decimal(row[3]) * row[4] / Decimal(100), 0) for row in orders), Decimal(0))
    verdict = "CONFLICT" if collisions else "CLEAR"
    return _head(pairs) + [
        ("orders", str(len(orders))),
        ("collisions", str(collisions)),
        ("sends", str(sends)),
        ("cost_cents", _cents(cost)),
        ("verdict", verdict),
    ]


def _solve_nminus1(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    spec = _fields(_one(pairs, "Spec"), ";")
    _need(spec, ("n1",))
    if spec["n1"] != "add_opt":
        raise CardError("Spec n1 must be add_opt")
    rows: list[tuple[str, str, str, str]] = []
    for table, change, name, detail in _recs(pairs, "Changes", 4):
        kind = change.lower()
        if kind not in {"add", "drop", "retype", "rename"}:
            raise CardError("Changes kind must be add, drop, retype or rename")
        rows.append((table, kind, name, detail))
    breaking = 0
    first_break = "NONE"
    for table, kind, _name, detail in rows:
        allowed = kind == "add" and detail == "opt"
        if not allowed:
            breaking += 1
            if first_break == "NONE":
                first_break = table
    verdict = "BREAK" if breaking else "COMPAT"
    return _head(pairs) + [
        ("changes", str(len(rows))),
        ("breaking", str(breaking)),
        ("additive", str(len(rows) - breaking)),
        ("first_break", first_break),
        ("verdict", verdict),
    ]


def _solve_noindex(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    need = _fields(_one(pairs, "Need"), ";")
    _need(need, ("sitemap", "canonical"))
    if need["sitemap"] != "1" or need["canonical"] != "self":
        raise CardError("Need must hold sitemap=1 and canonical=self")
    rows: list[tuple[str, str, str, str, str]] = []
    seen: set[str] = set()
    for path, canonical, meta, sitemap, xrobots in _recs(pairs, "Pages", 5):
        if path in seen:
            raise CardError("Pages must use one row per path")
        seen.add(path)
        if meta not in {"index", "noindex"} or xrobots not in {"index", "noindex"}:
            raise CardError("Pages robotics values must be index or noindex")
        if sitemap not in {"in", "out"}:
            raise CardError("Pages sitemap values must be in or out")
        rows.append((path, canonical, meta, sitemap, xrobots))
    conflicts = 0
    worst = "NONE"
    bad_paths: list[str] = []
    for path, canonical, meta, sitemap, xrobots in rows:
        broken = sitemap == "in" and (canonical != "self" or meta != "index" or xrobots != "index")
        if broken:
            conflicts += 1
            bad_paths.append(path)
    indexable = sum(
        1 for _p, canonical, meta, sitemap, xrobots in rows
        if sitemap == "in" and canonical == "self" and meta == "index" and xrobots == "index"
    )
    if bad_paths:
        worst = min(bad_paths)
    verdict = "CONFLICT" if conflicts else "OK"
    return _head(pairs) + [
        ("pages", str(len(rows))),
        ("conflicts", str(conflicts)),
        ("indexable", str(indexable)),
        ("worst", worst),
        ("verdict", verdict),
    ]


def _solve_notification_noise(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Rule"), ";")
    _need(rule, ("ctr", "mute"))
    ctr_min = _dec(rule["ctr"], "Rule")
    mute_max = _dec(rule["mute"], "Rule")
    if ctr_min < 0 or mute_max < 0:
        raise CardError("Rule values must be zero or above")
    rows: list[tuple[str, int, int, int]] = []
    seen: set[str] = set()
    for kind, sends, clicks, mutes in _recs(pairs, "Types", 4):
        if kind in seen:
            raise CardError("Types must use one row per notification type")
        seen.add(kind)
        total, hit, mute = _int(sends, "Types"), _int(clicks, "Types"), _int(mutes, "Types")
        if total <= 0 or not 0 <= hit <= total or not 0 <= mute <= total:
            raise CardError("Types need positive sends with clicks and mutes within sends")
        rows.append((kind, total, hit, mute))
    ctrs = [_ratio(Decimal(hit), Decimal(total)) for _k, total, hit, _m in rows]
    mutes = [_ratio(Decimal(mute), Decimal(total)) for _k, total, _c, mute in rows]
    noisy = sum(1 for ctr, mute in zip(ctrs, mutes) if ctr < ctr_min or mute > mute_max)
    verdict = "NOISY" if noisy else "QUIET"
    return _head(pairs) + [
        ("types", str(len(rows))),
        ("ctr_low", _pct_text(min(ctrs), 4)),
        ("mute_high", _pct_text(max(mutes), 4)),
        ("noisy", str(noisy)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-mktg-budget-po-accrual-tie": _solve_budget_accrual,
    "cx-mobile-rollout-crash-gate": _solve_crash_gate,
    "cx-moscow-must-60pct-cap": _solve_moscow_cap,
    "cx-mpn-canonical-normalize": _solve_mpn_canon,
    "cx-mql-decay-score-calc": _solve_mql_decay,
    "cx-mta-attribution-sum-100": _solve_mta_credit,
    "cx-multi-wh-stock-transfer-plan": _solve_stock_transfer,
    "cx-multibrand-alias-route": _solve_brand_alias,
    "cx-multiproduct-attach-matrix": _solve_attach_matrix,
    "cx-multiregion-pricebook-parity": _solve_price_parity,
    "cx-multiyear-comm-uplift-calc": _solve_multiyear_uplift,
    "cx-mutual-action-plan-dates": _solve_map_dates,
    "cx-named-acct-route-override": _solve_named_acct,
    "cx-ndr-grr-cohort-cent-tie": _solve_ndr_cohort,
    "cx-neg-keyword-conflict-check": _solve_negative_keywords,
    "cx-newsletter-ref-reward-tie": _solve_referral_reward,
    "cx-newsletter-slot-conflict": _solve_slot_conflict,
    "cx-nminus1-schema-compat-gate": _solve_nminus1,
    "cx-noindex-canonical-conflict": _solve_noindex,
    "cx-notif-ctr-optout-score": _solve_notification_noise,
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
