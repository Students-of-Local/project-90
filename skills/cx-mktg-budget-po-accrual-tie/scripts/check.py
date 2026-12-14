#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-mktg-budget-po-accrual-tie skill.

Layer 1 (runtime) reads only the brief and the candidate card, verifies that the
brief task_id matches its cue and key signature, recomputes the answer from the
brief alone, compares every candidate row exactly, and grounds every echoed
identity value in the brief text. It prints rule-only FIX lines and never names
an expected value. Layer 2 (grade) runs Layer 1, requires the candidate task_id
to match the expected card and dispatches on task_id to twenty task graders.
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


GRADE_FIELDS = {
    "cx-mktg-budget-po-accrual-tie": ("entity", "date", "centers", "plan_cents", "po_cents", "ap_cents", "accrual_cents", "over_count", "worst_cc", "verdict"),
    "cx-mobile-rollout-crash-gate": ("entity", "date", "builds", "crash_free_min", "anr_max", "spike_max", "failing", "verdict"),
    "cx-moscow-must-60pct-cap": ("entity", "date", "must_days", "should_days", "could_days", "wont_days", "must_pct", "verdict"),
    "cx-mpn-canonical-normalize": ("entity", "date", "parts", "unique_keys", "dup_groups", "collided", "verdict"),
    "cx-mql-decay-score-calc": ("entity", "date", "events", "decay_score", "top_event", "threshold", "verdict"),
    "cx-mta-attribution-sum-100": ("entity", "date", "touches", "model", "deal_cents", "top_touch", "top_cents", "credit_sum", "verdict"),
    "cx-multi-wh-stock-transfer-plan": ("entity", "date", "warehouses", "surplus_units", "deficit_units", "moved_units", "transfers", "verdict"),
    "cx-multibrand-alias-route": ("entity", "date", "tickets", "brands", "matched", "mismatch", "verdict"),
    "cx-multiproduct-attach-matrix": ("entity", "date", "owners", "a_owners", "t1_pct", "t2_pct", "top_attach", "attach_cents", "verdict"),
    "cx-multiregion-pricebook-parity": ("entity", "date", "books", "base_usd", "max_dev_pct", "violations", "arbitrage", "verdict"),
    "cx-multiyear-comm-uplift-calc": ("entity", "date", "deals", "y1_cents", "kicker_cents", "tcv_cents", "over_cap", "verdict"),
    "cx-mutual-action-plan-dates": ("entity", "date", "tasks", "critical_days", "earliest_start", "late_tasks", "verdict"),
    "cx-named-acct-route-override": ("entity", "date", "leads", "overrides", "matched", "unmatched", "verdict"),
    "cx-ndr-grr-cohort-cent-tie": ("entity", "date", "cohorts", "arr0_cents", "grr_pct", "ndr_pct", "churn_cents", "logo_churn_pct", "verdict"),
    "cx-neg-keyword-conflict-check": ("entity", "date", "keywords", "blocked", "active", "worst_kw", "verdict"),
    "cx-newsletter-ref-reward-tie": ("entity", "date", "subs", "verified", "due_cents", "fulfilled_cents", "overpaid", "verdict"),
    "cx-newsletter-slot-conflict": ("entity", "date", "orders", "collisions", "sends", "cost_cents", "verdict"),
    "cx-nminus1-schema-compat-gate": ("entity", "date", "changes", "breaking", "additive", "first_break", "verdict"),
    "cx-noindex-canonical-conflict": ("entity", "date", "pages", "conflicts", "indexable", "worst", "verdict"),
    "cx-notif-ctr-optout-score": ("entity", "date", "types", "ctr_low", "mute_high", "noisy", "verdict"),
}

ECHO = {
    "cx-mktg-budget-po-accrual-tie": ("entity", "date", "worst_cc"),
    "cx-mobile-rollout-crash-gate": ("entity", "date"),
    "cx-moscow-must-60pct-cap": ("entity", "date"),
    "cx-mpn-canonical-normalize": ("entity", "date"),
    "cx-mql-decay-score-calc": ("entity", "date", "top_event"),
    "cx-mta-attribution-sum-100": ("entity", "date", "model", "top_touch"),
    "cx-multi-wh-stock-transfer-plan": ("entity", "date"),
    "cx-multibrand-alias-route": ("entity", "date"),
    "cx-multiproduct-attach-matrix": ("entity", "date", "top_attach"),
    "cx-multiregion-pricebook-parity": ("entity", "date"),
    "cx-multiyear-comm-uplift-calc": ("entity", "date"),
    "cx-mutual-action-plan-dates": ("entity", "date"),
    "cx-named-acct-route-override": ("entity", "date"),
    "cx-ndr-grr-cohort-cent-tie": ("entity", "date"),
    "cx-neg-keyword-conflict-check": ("entity", "date", "worst_kw"),
    "cx-newsletter-ref-reward-tie": ("entity", "date"),
    "cx-newsletter-slot-conflict": ("entity", "date"),
    "cx-nminus1-schema-compat-gate": ("entity", "date", "first_break"),
    "cx-noindex-canonical-conflict": ("entity", "date", "worst"),
    "cx-notif-ctr-optout-score": ("entity", "date"),
}

TOP_KEYS = {"task_id", "lines"}


class _Card:
    __slots__ = ("task_id", "pairs", "text")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]], text: str) -> None:
        self.task_id = task_id
        self.pairs = pairs
        self.text = text


def _parse_candidate(text: str) -> tuple[_Card | None, list[str]]:
    raw = (text or "").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with task_id and lines."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output one raw JSON object with task_id and lines."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object with task_id and lines."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The output card is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    raw = str(text or "").strip()
    if not raw:
        return None, ["FIX: The brief is empty."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The brief must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The brief is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str) -> list[str]:
    fixes: list[str] = []
    wanted = set(ECHO[task_id])
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key not in wanted or value.strip().upper() == "NONE":
            continue
        if value not in source.text:
            fixes.append(f"FIX: lines[{index}] must copy the {key} value from the brief verbatim.")
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task_id."]
    got = _signature_of(card.pairs)
    if got != _required_signature(source.task_id):
        for other in TASK_IDS:
            if other != source.task_id and got == _required_signature(other):
                return [f"FIX: copied lines match {other} keys, set task_id to {other}"]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    if _cue(source.pairs) != CUES[source.task_id]:
        return ["FIX: The brief Task line does not match its task_id. Copy the brief rows exactly."]
    try:
        want = SOLVERS[source.task_id](source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    return _ground(source, card, source.task_id)


def _value(got: _Card, label: str) -> str | None:
    key = _label_key(label)
    for name, value in got.pairs:
        if _label_key(name) == key:
            return value
    return None


def _int_value(got: _Card, label: str) -> int | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _dec_value(got: _Card, label: str) -> Decimal | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _tokens(value: str | None) -> list[str]:
    if value is None or value.strip().upper() == "NONE":
        return []
    return value.split()


def _diff_fields(got: _Card, exp: dict[str, str]) -> list[str]:
    fields = GRADE_FIELDS.get(got.task_id, ())
    fixes: list[str] = []
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and exp[label] != got_value:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _grade_accrual(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    centers, over = _int_value(got, "centers"), _int_value(got, "over_count")
    plan, po, ap, accrual = (_int_value(got, key) for key in ("plan_cents", "po_cents", "ap_cents", "accrual_cents"))
    if None in (centers, over, plan, po, ap, accrual) or centers < 1 or accrual < 0:
        return ["FAIL: the cost center count must be positive and the accrual zero or above."]
    if not 0 <= over <= centers:
        return ["FAIL: the overspend count must stay within the cost center count."]
    if (over > 0) != (_value(got, "verdict") == "REVIEW"):
        return ["FAIL: the verdict must be REVIEW exactly when an overspend line exists."]
    return []


def _grade_crash(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    builds, failing = _int_value(got, "builds"), _int_value(got, "failing")
    free, anr, spike = (_dec_value(got, key) for key in ("crash_free_min", "anr_max", "spike_max"))
    if None in (builds, failing, free, anr, spike) or builds < 1:
        return ["FAIL: the build count must be positive and the rate rows numeric."]
    if not 0 <= free <= 100 or not 0 <= anr <= 100 or spike < 0:
        return ["FAIL: the crash-free and ANR rates must fall between zero and one hundred."]
    if not 0 <= failing <= builds:
        return ["FAIL: the failing build count must stay within the build count."]
    if (failing == 0) != (_value(got, "verdict") == "STEP"):
        return ["FAIL: the verdict must be STEP exactly when every build clears the gate."]
    return []


def _grade_moscow(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    must, should, could, wont = (_int_value(got, key) for key in ("must_days", "should_days", "could_days", "wont_days"))
    pct = _dec_value(got, "must_pct")
    if None in (must, should, could, wont, pct) or min(must, should, could, wont) < 0:
        return ["FAIL: the MoSCoW day counts must be zero or above."]
    if not 0 <= pct <= 100:
        return ["FAIL: the Must percentage must fall between zero and one hundred."]
    committed = must + should + could
    if committed <= 0:
        return ["FAIL: the committed day total must be positive."]
    if _q(_ratio(Decimal(must), Decimal(committed)), 2) != _q(pct, 2):
        return ["FAIL: the Must percentage must equal Must days over Must plus Should plus Could days."]
    return []


def _grade_mpn(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    parts, keys, groups = (_int_value(got, key) for key in ("parts", "unique_keys", "dup_groups"))
    collided = _int_value(got, "collided")
    if None in (parts, keys, groups, collided) or not 0 < keys <= parts or collided < 0:
        return ["FAIL: the canonical key count must be positive and no larger than the part count."]
    if not 0 <= groups <= keys:
        return ["FAIL: the duplicate group count must stay within the canonical key count."]
    if (groups > 0) != (_value(got, "verdict") == "DUPES"):
        return ["FAIL: the verdict must be DUPES exactly when a duplicate canonical group exists."]
    return []


def _grade_mql(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    events = _int_value(got, "events")
    score, threshold = _dec_value(got, "decay_score"), _dec_value(got, "threshold")
    if None in (events, score, threshold) or events < 1 or score < 0:
        return ["FAIL: the event count must be positive and the decay score zero or above."]
    if (score >= threshold) != (_value(got, "verdict") == "MQL"):
        return ["FAIL: the verdict must be MQL exactly when the decay score reaches the threshold."]
    return []


def _grade_mta(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    touches, deal, top, total = (_int_value(got, key) for key in ("touches", "deal_cents", "top_cents", "credit_sum"))
    if None in (touches, deal, top, total) or touches < 1 or deal <= 0:
        return ["FAIL: the touch count must be positive and the deal cents above zero."]
    if not 0 <= top <= deal or total != deal:
        return ["FAIL: the top credit must stay within the deal and the credits must sum to the deal cents."]
    if _value(got, "verdict") != "TIE":
        return ["FAIL: the verdict must be TIE when the credits tie out to the deal."]
    return []


def _grade_stock(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    sites, surplus, deficit, moved = (_int_value(got, key) for key in ("warehouses", "surplus_units", "deficit_units", "moved_units"))
    transfers = _int_value(got, "transfers")
    if None in (sites, surplus, deficit, moved, transfers) or min(sites, surplus, deficit, moved, transfers) < 0 or sites < 1:
        return ["FAIL: the warehouse counts must be zero or above with at least one site."]
    if moved > min(surplus, deficit):
        return ["FAIL: the moved units cannot exceed either the surplus or the deficit pool."]
    if (moved > 0) != (_value(got, "verdict") == "PLAN"):
        return ["FAIL: the verdict must be PLAN exactly when units move between warehouses."]
    return []


def _grade_alias(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets, brands, matched = (_int_value(got, key) for key in ("tickets", "brands", "matched"))
    mismatch = _int_value(got, "mismatch")
    if None in (tickets, brands, matched, mismatch) or tickets < 1 or not 0 <= brands <= tickets:
        return ["FAIL: the ticket count must be positive and the brand count cannot exceed it."]
    if matched + mismatch != tickets:
        return ["FAIL: the matched and mismatch counts must add up to the ticket count."]
    if (mismatch > 0) != (_value(got, "verdict") == "FIX"):
        return ["FAIL: the verdict must be FIX exactly when a ticket routes to the wrong brand."]
    return []


def _grade_attach(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    owners, base = _int_value(got, "owners"), _int_value(got, "a_owners")
    first, second = _dec_value(got, "t1_pct"), _dec_value(got, "t2_pct")
    cents = _int_value(got, "attach_cents")
    if None in (owners, base, first, second, cents) or owners < 1 or not 0 < base <= owners:
        return ["FAIL: the base owner count must be positive and within the owner count."]
    if not 0 <= first <= 100 or not 0 <= second <= 100 or cents < 0:
        return ["FAIL: the attach percentages must fall between zero and one hundred."]
    if _tokens(_value(got, "top_attach")) == []:
        return ["FAIL: the top attach product must be one product token."]
    return []


def _grade_parity(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    books = _int_value(got, "books")
    base = _dec_value(got, "base_usd")
    dev = _dec_value(got, "max_dev_pct")
    violations, arbitrage = _int_value(got, "violations"), _int_value(got, "arbitrage")
    if None in (books, base, dev, violations, arbitrage) or books < 1 or base <= 0 or dev < 0:
        return ["FAIL: the book count and base price must be positive and the deviation zero or above."]
    if not 0 <= arbitrage <= violations <= books:
        return ["FAIL: the arbitrage count must stay within violations and violations within the book count."]
    if (violations == 0) != (_value(got, "verdict") == "PARITY"):
        return ["FAIL: the verdict must be PARITY exactly when no regional book drifts past the tolerance."]
    return []


def _grade_uplift(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    deals, y1, kicker, tcv = (_int_value(got, key) for key in ("deals", "y1_cents", "kicker_cents", "tcv_cents"))
    over = _int_value(got, "over_cap")
    if None in (deals, y1, kicker, tcv, over) or deals < 1 or y1 <= 0 or kicker < 0:
        return ["FAIL: the deal count and base cents must be positive with the kicker at zero or above."]
    if tcv != y1 + kicker or not 0 <= over <= deals:
        return ["FAIL: the total contract value must equal the base plus kicker cents and the cap count stay within the deal count."]
    if (over > 0) != (_value(got, "verdict") == "CAP"):
        return ["FAIL: the verdict must be CAP exactly when a deal kicker passes the cap."]
    return []


def _grade_map(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tasks, critical, late = (_int_value(got, key) for key in ("tasks", "critical_days", "late_tasks"))
    start = _value(got, "earliest_start")
    if None in (tasks, critical, late) or tasks < 1 or critical < 1:
        return ["FAIL: the task count and critical days must be positive."]
    try:
        datetime.date.fromisoformat(str(start))
    except ValueError:
        return ["FAIL: the earliest start must be an ISO date."]
    if not 0 <= late <= tasks:
        return ["FAIL: the late task count must stay within the task count."]
    if (late == 0) != (_value(got, "verdict") == "FITS"):
        return ["FAIL: the verdict must be FITS exactly when no task starts before the floor date."]
    return []


def _grade_named(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    leads, over, matched = (_int_value(got, key) for key in ("leads", "overrides", "matched"))
    unmatched = _int_value(got, "unmatched")
    if None in (leads, over, matched, unmatched) or leads < 1:
        return ["FAIL: the lead count must be positive."]
    if over + matched + unmatched != leads:
        return ["FAIL: the override, matched and unmatched counts must add up to the lead count."]
    if (over > 0) != (_value(got, "verdict") == "FIX"):
        return ["FAIL: the verdict must be FIX exactly when a lead overrides the named account owner."]
    return []


def _grade_ndr(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    cohorts, arr0, churn = (_int_value(got, key) for key in ("cohorts", "arr0_cents", "churn_cents"))
    grr, ndr, logo = (_dec_value(got, key) for key in ("grr_pct", "ndr_pct", "logo_churn_pct"))
    if None in (cohorts, arr0, churn, grr, ndr, logo) or cohorts < 1 or arr0 <= 0 or churn < 0:
        return ["FAIL: the cohort count and start ARR must be positive with churn at zero or above."]
    if not 0 <= grr <= 100 or ndr <= 0 or not 0 <= logo <= 100:
        return ["FAIL: GRR and logo churn must fall between zero and one hundred and NDR above zero."]
    if (ndr < 100) != (_value(got, "verdict") == "CONTRACTION"):
        return ["FAIL: the verdict must be CONTRACTION exactly when NDR falls under one hundred percent."]
    return []


def _grade_neg(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    keywords, blocked, active = (_int_value(got, key) for key in ("keywords", "blocked", "active"))
    if None in (keywords, blocked, active) or keywords < 1 or min(blocked, active) < 0:
        return ["FAIL: the keyword count must be positive with blocked and active at zero or above."]
    if blocked + active != keywords:
        return ["FAIL: the blocked and active counts must add up to the keyword count."]
    if (blocked > 0) != (_value(got, "verdict") == "BLOCKED"):
        return ["FAIL: the verdict must be BLOCKED exactly when a negative blocks an active keyword."]
    return []


def _grade_referral(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    subs, verified = _int_value(got, "subs"), _int_value(got, "verified")
    due, paid, over = (_int_value(got, key) for key in ("due_cents", "fulfilled_cents", "overpaid"))
    if None in (subs, verified, due, paid, over) or subs < 1 or min(verified, due, paid, over) < 0:
        return ["FAIL: the subscriber count must be positive and the reward amounts zero or above."]
    if (due == paid) != (_value(got, "verdict") == "TIE"):
        return ["FAIL: the verdict must be TIE exactly when the due and fulfilled cents match."]
    return []


def _grade_slot(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    orders, collisions, sends, cost = (_int_value(got, key) for key in ("orders", "collisions", "sends", "cost_cents"))
    if None in (orders, collisions, sends, cost) or orders < 1 or min(collisions, sends, cost) < 0:
        return ["FAIL: the order count must be positive and the slot totals zero or above."]
    if collisions > orders * (orders - 1) // 2:
        return ["FAIL: the collision count cannot exceed the number of order pairs."]
    if (collisions > 0) != (_value(got, "verdict") == "CONFLICT"):
        return ["FAIL: the verdict must be CONFLICT exactly when two insertion orders overlap."]
    return []


def _grade_nminus1(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    changes, breaking, additive = (_int_value(got, key) for key in ("changes", "breaking", "additive"))
    if None in (changes, breaking, additive) or changes < 1 or min(breaking, additive) < 0:
        return ["FAIL: the change count must be positive with breaking and additive at zero or above."]
    if breaking + additive != changes:
        return ["FAIL: the breaking and additive counts must add up to the change count."]
    if (breaking == 0) != (_value(got, "verdict") == "COMPAT"):
        return ["FAIL: the verdict must be COMPAT exactly when no change breaks the N-1 release."]
    return []


def _grade_noindex(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    pages, conflicts, indexable = (_int_value(got, key) for key in ("pages", "conflicts", "indexable"))
    if None in (pages, conflicts, indexable) or pages < 1 or min(conflicts, indexable) < 0:
        return ["FAIL: the page count must be positive with conflicts and indexable at zero or above."]
    if conflicts > pages or indexable > pages:
        return ["FAIL: the conflict and indexable counts cannot exceed the page count."]
    if (conflicts == 0) != (_value(got, "verdict") == "OK"):
        return ["FAIL: the verdict must be OK exactly when no page carries a signal conflict."]
    return []


def _grade_notif(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    types, noisy = _int_value(got, "types"), _int_value(got, "noisy")
    ctr, mute = _dec_value(got, "ctr_low"), _dec_value(got, "mute_high")
    if None in (types, noisy, ctr, mute) or types < 1 or not 0 <= noisy <= types:
        return ["FAIL: the type count must be positive and the noisy count stay within it."]
    if not 0 <= ctr <= 100 or not 0 <= mute <= 100:
        return ["FAIL: the click-through and mute rates must fall between zero and one hundred."]
    if (noisy == 0) != (_value(got, "verdict") == "QUIET"):
        return ["FAIL: the verdict must be QUIET exactly when no notification type is noisy."]
    return []


GRADERS = {
    "cx-mktg-budget-po-accrual-tie": _grade_accrual,
    "cx-mobile-rollout-crash-gate": _grade_crash,
    "cx-moscow-must-60pct-cap": _grade_moscow,
    "cx-mpn-canonical-normalize": _grade_mpn,
    "cx-mql-decay-score-calc": _grade_mql,
    "cx-mta-attribution-sum-100": _grade_mta,
    "cx-multi-wh-stock-transfer-plan": _grade_stock,
    "cx-multibrand-alias-route": _grade_alias,
    "cx-multiproduct-attach-matrix": _grade_attach,
    "cx-multiregion-pricebook-parity": _grade_parity,
    "cx-multiyear-comm-uplift-calc": _grade_uplift,
    "cx-mutual-action-plan-dates": _grade_map,
    "cx-named-acct-route-override": _grade_named,
    "cx-ndr-grr-cohort-cent-tie": _grade_ndr,
    "cx-neg-keyword-conflict-check": _grade_neg,
    "cx-newsletter-ref-reward-tie": _grade_referral,
    "cx-newsletter-slot-conflict": _grade_slot,
    "cx-nminus1-schema-compat-gate": _grade_nminus1,
    "cx-noindex-canonical-conflict": _grade_noindex,
    "cx-notif-ctr-optout-score": _grade_notif,
}


def _expected_rows(case: dict) -> tuple[list[tuple[str, str]] | None, dict[str, str], list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return None, {}, ["FAIL: the case has no expected card."]
    task_id = expected.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, {}, ["FAIL: the expected card task_id is not supported."]
    try:
        pairs = _parse_lines(expected.get("lines"))
    except CardError:
        return None, {}, ["FAIL: the expected card lines are invalid."]
    return pairs, dict(pairs), []


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    rows, exp, fixes = _expected_rows(case)
    if rows is None:
        return fixes
    if case["expected"].get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    return GRADERS[card.task_id](card, exp)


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
        print("FIX: The checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: The checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
