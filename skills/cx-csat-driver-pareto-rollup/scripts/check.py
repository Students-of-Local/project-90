#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-csat-driver-pareto-rollup skill.

Layer 1 (runtime) reads only the brief and the candidate card. It verifies the
brief task_id against its cue and key signature, recomputes every answer row
from the brief, requires an exact case-sensitive match on every copied and
computed value, and grounds each echoed identity value in the brief text. It
prints rule-only FIX lines and never names an expected value. Layer 2 (grade)
runs Layer 1, requires the candidate task_id to match the expected card and
dispatches on task_id to twenty task-specific graders with domain tie-outs.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TOP_KEYS = {"task_id", "lines"}


TASK_IDS = (
    "cx-csat-driver-pareto-rollup",
    "cx-csm-ndr-bonus-gate-calc",
    "cx-cuped-variance-red-calc",
    "cx-custom-bill-schedule-tie",
    "cx-customer-cert-credit-track",
    "cx-customer-health-score-calc",
    "cx-customs-invoice-line-tieout",
    "cx-cwv-lcp-inp-cls-audit",
    "cx-cx-translation-glossary-qa",
    "cx-d1-d7-d30-retention-calc",
    "cx-dam-asset-taxonomy-lint",
    "cx-data-residency-region-qa",
    "cx-dau-mau-stickiness-calc",
    "cx-deal-desk-margin-floor-qa",
    "cx-deal-ghost-inactivity-flag",
    "cx-dealroom-buyer-engage-log",
    "cx-deferred-rev-amort-table",
    "cx-delivery-promise-eta-calc",
    "cx-demandgen-pipeline-roi-calc",
    "cx-demo-router-owner-mismatch",
)

CUES = {
    "cx-csat-driver-pareto-rollup": "CSAT top-2 pareto",
    "cx-csm-ndr-bonus-gate-calc": "NDR bonus gate",
    "cx-cuped-variance-red-calc": "CUPED theta variance",
    "cx-custom-bill-schedule-tie": "Milestone bill tie",
    "cx-customer-cert-credit-track": "Training credit ledger",
    "cx-customer-health-score-calc": "Health score bands",
    "cx-customs-invoice-line-tieout": "Customs invoice tie",
    "cx-cwv-lcp-inp-cls-audit": "Core web vitals audit",
    "cx-cx-translation-glossary-qa": "Glossary translation QA",
    "cx-d1-d7-d30-retention-calc": "D1 D7 D30 retention",
    "cx-dam-asset-taxonomy-lint": "DAM naming lint",
    "cx-data-residency-region-qa": "Data residency pins",
    "cx-dau-mau-stickiness-calc": "DAU MAU stickiness",
    "cx-deal-desk-margin-floor-qa": "Deal margin floor",
    "cx-deal-ghost-inactivity-flag": "Dark deal flags",
    "cx-dealroom-buyer-engage-log": "Dealroom buyer views",
    "cx-deferred-rev-amort-table": "Deferred rev roll",
    "cx-delivery-promise-eta-calc": "Delivery ETA math",
    "cx-demandgen-pipeline-roi-calc": "Program pipe ROI",
    "cx-demo-router-owner-mismatch": "Demo owner drift",
}

REQUIRED = {
    "cx-csat-driver-pareto-rollup": ("Task", "Entity", "Survey counts", "Drivers"),
    "cx-csm-ndr-bonus-gate-calc": ("Task", "Entity", "Portfolio cents", "Policy"),
    "cx-cuped-variance-red-calc": ("Task", "Entity", "Pooled stats", "Group means"),
    "cx-custom-bill-schedule-tie": ("Task", "Entity", "Tcv cents", "Bills"),
    "cx-customer-cert-credit-track": ("Task", "Entity", "Seats", "Exams"),
    "cx-customer-health-score-calc": ("Task", "Entity", "Weights", "Scores"),
    "cx-customs-invoice-line-tieout": ("Task", "Entity", "Origin", "Lines"),
    "cx-cwv-lcp-inp-cls-audit": ("Task", "Entity", "Pages", "Sessions"),
    "cx-cx-translation-glossary-qa": ("Task", "Entity", "Glossary", "Replies"),
    "cx-d1-d7-d30-retention-calc": ("Task", "Entity", "Cohort", "Actives"),
    "cx-dam-asset-taxonomy-lint": ("Task", "Entity", "Rules", "Assets"),
    "cx-data-residency-region-qa": ("Task", "Entity", "Region", "Pins"),
    "cx-dau-mau-stickiness-calc": ("Task", "Entity", "Counts", "Bands"),
    "cx-deal-desk-margin-floor-qa": ("Task", "Entity", "Quote cents", "Costs"),
    "cx-deal-ghost-inactivity-flag": ("Task", "Entity", "Opps", "Rule"),
    "cx-dealroom-buyer-engage-log": ("Task", "Entity", "Domain", "Views"),
    "cx-deferred-rev-amort-table": ("Task", "Entity", "Ledger", "Roll"),
    "cx-delivery-promise-eta-calc": ("Task", "Entity", "Ship", "Transit"),
    "cx-demandgen-pipeline-roi-calc": ("Task", "Entity", "Spend cents", "Pipeline cents"),
    "cx-demo-router-owner-mismatch": ("Task", "Entity", "Owners", "Bookings"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
SKIP_LABELS = {"task_id"}
ENTITY_RE = re.compile(r"^Date:[ ]*(\d{4}-\d{2}-\d{2})$")
ORIGIN_RE = re.compile(r"^[A-Z]{2}$")
HS_RE = re.compile(r"^\d{6}$")
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")

REGION_PREFIX = {"US": "us", "EU": "eu", "UK": "uk", "AP": "ap"}
BAND_LABELS = ("1-4", "5-9", "10-19", "20-29", "30")
CWV_GOOD = (Decimal("2.5"), Decimal("200"), Decimal("0.1"))
CWV_POOR = (Decimal("4.0"), Decimal("500"), Decimal("0.25"))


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


def _fields(text: str) -> dict[str, str]:
    tokens = text.split()
    if len(tokens) % 2:
        raise CardError("a row must hold key value pairs")
    out: dict[str, str] = {}
    for index in range(0, len(tokens), 2):
        key = tokens[index].lower()
        if key in out:
            raise CardError("a row repeats a field")
        out[key] = tokens[index + 1]
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _pairs_ws(text: str, label: str) -> list[tuple[str, int]]:
    tokens = text.split()
    if not tokens or len(tokens) % 2:
        raise CardError(f"{label} must hold name count pairs")
    out: list[tuple[str, int]] = []
    seen: set[str] = set()
    for index in range(0, len(tokens), 2):
        name = tokens[index]
        if name in seen:
            raise CardError(f"{label} must not repeat a name")
        seen.add(name)
        out.append((name, _int(tokens[index + 1], label)))
    return out


def _score_pairs(text: str, label: str) -> list[tuple[str, int]]:
    tokens = text.split()
    if not tokens:
        raise CardError(f"{label} must hold at least one id:score token")
    out: list[tuple[str, int]] = []
    seen: set[str] = set()
    for token in tokens:
        if ":" not in token:
            raise CardError(f"{label} must hold id:score tokens")
        key, value = token.split(":", 1)
        if not key or not value or key in seen:
            raise CardError(f"{label} must hold unique id:score tokens")
        seen.add(key)
        out.append((key, _int(value, label)))
    return out

def _pairs_colon(text: str, label: str) -> list[tuple[str, str]]:
    tokens = text.split()
    if not tokens:
        raise CardError(f"{label} must hold key:value tokens")
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for token in tokens:
        if ":" not in token:
            raise CardError(f"{label} must hold key:value tokens")
        key, value = token.split(":", 1)
        if not key or not value:
            raise CardError(f"{label} must hold key:value tokens")
        if key in seen:
            raise CardError(f"{label} must not repeat a key")
        seen.add(key)
        out.append((key, value))
    return out


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_cue(task_id: str, pairs: list[tuple[str, str]]) -> None:
    cue = _one(pairs, "Task")
    if cue == CUES[task_id]:
        return
    for other in TASK_IDS:
        if other != task_id and cue == CUES[other]:
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("the Task line must copy the brief cue exactly")


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    _check_cue(task_id, pairs)
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _entity(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    text = _one(pairs, "Entity")
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != 2 or not parts[0] or not parts[0].isascii():
        raise CardError("the Entity line must hold a name | Date: YYYY-MM-DD")
    match = ENTITY_RE.match(parts[1])
    if match is None:
        raise CardError("the Entity line must hold a name | Date: YYYY-MM-DD")
    iso = match.group(1)
    _date(iso, "Date")
    return parts[0], iso


def _pareto_text(records: list[tuple[str, int]], total: int) -> str:
    if total <= 0:
        return "NONE"
    scaled = [count * 10000 for _, count in records]
    parts = [value // total for value in scaled]
    remainders = [value % total for value in scaled]
    gap = 10000 - sum(parts)
    order = sorted(range(len(records)), key=lambda index: (-remainders[index], index))
    for index in order[:gap]:
        parts[index] += 1
    return " ".join(
        f"{records[index][0]}:{parts[index] // 100}.{parts[index] % 100:02d}"
        for index in range(len(records))
    )


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _solve_csat_pareto(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    counts = _one(pairs, "Survey counts").split()
    if len(counts) != 7:
        raise CardError("Survey counts must hold seven integers")
    invited, responded, s5, s4, s3, s2, s1 = (_int(token, "Survey counts") for token in counts)
    ratings = (s5, s4, s3, s2, s1)
    if invited <= 0 or responded < 0 or responded > invited or any(value < 0 for value in ratings):
        raise CardError("Survey counts must be non-negative and fit the invited total")
    if sum(ratings) != responded:
        raise CardError("Survey counts ratings must sum to the responded count")
    drivers = _pairs_ws(_one(pairs, "Drivers"), "Drivers")
    if any(count < 0 for _, count in drivers):
        raise CardError("Drivers counts must be zero or above")
    dsat = s1 + s2
    total = sum(count for _, count in drivers)
    return [
        ("program", name),
        ("date", iso),
        ("top2_pct", _s(_pct(Decimal(s4 + s5), Decimal(responded)), 2)),
        ("response_pct", _s(_pct(Decimal(responded), Decimal(invited)), 2)),
        ("dsat_count", str(dsat)),
        ("driver_total", str(total)),
        ("shares", _pareto_text(drivers, total)),
        ("verdict", "TIE" if total == dsat else "GAP"),
    ]


def _solve_ndr_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    values = _one(pairs, "Portfolio cents").split()
    if len(values) != 3:
        raise CardError("Portfolio cents must hold opening retained expansion")
    opening, retained, expansion = (_int(token, "Portfolio cents") for token in values)
    policy = _fields(_one(pairs, "Policy"))
    _need(policy, ("floor_pct", "mult_pct", "cap_cents"))
    floor = _dec(policy["floor_pct"], "Policy floor_pct")
    mult = _dec(policy["mult_pct"], "Policy mult_pct")
    cap = _int(policy["cap_cents"], "Policy cap_cents")
    if opening <= 0 or retained < 0 or expansion < 0:
        raise CardError("Portfolio cents must be zero or above with a positive opening")
    if not Decimal(0) <= floor <= Decimal(100) or mult < 0 or cap < 0:
        raise CardError("Policy must hold a 0 to 100 floor and non-negative rates")
    grr = _pct(Decimal(retained), Decimal(opening))
    ndr = _pct(Decimal(retained + expansion), Decimal(opening))
    gate = "PASS" if _q(grr, 2) >= floor else "FAIL"
    bonus = int(_q(Decimal(expansion) * mult / Decimal(100), 0))
    payout = min(bonus, cap) if gate == "PASS" else 0
    return [
        ("csm", name),
        ("date", iso),
        ("opening_cents", str(opening)),
        ("retained_cents", str(retained)),
        ("grr_pct", _s(grr, 2)),
        ("ndr_pct", _s(ndr, 2)),
        ("gate", gate),
        ("bonus_cents", str(bonus)),
        ("payout_cents", str(payout)),
    ]


def _solve_cuped(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    pooled = _fields(_one(pairs, "Pooled stats"))
    _need(pooled, ("n", "var_x", "var_y", "cov"))
    users = _int(pooled["n"], "Pooled n")
    var_x = _dec(pooled["var_x"], "Pooled var_x")
    var_y = _dec(pooled["var_y"], "Pooled var_y")
    cov = _dec(pooled["cov"], "Pooled cov")
    means = _fields(_one(pairs, "Group means"))
    _need(means, ("cx", "cy", "tx", "ty"))
    cx = _dec(means["cx"], "Group means cx")
    cy = _dec(means["cy"], "Group means cy")
    tx = _dec(means["tx"], "Group means tx")
    ty = _dec(means["ty"], "Group means ty")
    if users <= 0 or var_x <= 0 or var_y <= 0:
        raise CardError("Pooled stats need a positive n and positive variances")
    theta = _q(cov / var_x, 4)
    naive = ty - cy
    adjusted = naive - theta * (tx - cx)
    reduction = Decimal(100) * theta * theta * var_x / var_y
    return [
        ("experiment", name),
        ("date", iso),
        ("n", str(users)),
        ("theta", format(theta, "f")),
        ("var_red_pct", _s(reduction, 2)),
        ("naive_lift", _s(naive, 4)),
        ("adj_lift", _s(adjusted, 4)),
        ("verdict", "WIN" if adjusted > 0 else "LOSS"),
    ]


def _solve_bill_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    tcv = _int(_one(pairs, "Tcv cents"), "Tcv cents")
    tokens = _one(pairs, "Bills").split()
    if not tokens:
        raise CardError("Bills must hold at least one date:cents token")
    bills: list[tuple[str, int]] = []
    for token in tokens:
        if ":" not in token:
            raise CardError("Bills must hold date:cents tokens")
        day, cents = token.split(":", 1)
        _date(day, "Bills")
        bills.append((day, _int(cents, "Bills")))
    if tcv < 0 or any(cents < 0 for _, cents in bills):
        raise CardError("Bills and Tcv cents must be zero or above")
    total = sum(cents for _, cents in bills)
    best_day, best_cents = bills[0]
    for day, cents in bills:
        if cents > best_cents:
            best_day, best_cents = day, cents
    return [
        ("account", name),
        ("date", iso),
        ("tcv_cents", str(tcv)),
        ("bills", str(len(bills))),
        ("billed_cents", str(total)),
        ("delta_cents", str(total - tcv)),
        ("max_bill", best_day),
        ("verdict", "TIE" if total == tcv else "DELTA"),
    ]


def _solve_credit_ledger(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    tokens = _one(pairs, "Seats").split()
    if not tokens or len(tokens) % 3:
        raise CardError("Seats must hold type purchased redeemed triples")
    seen: set[str] = set()
    negative = 0
    for index in range(0, len(tokens), 3):
        kind = tokens[index]
        if kind in seen:
            raise CardError("Seats must not repeat a type")
        seen.add(kind)
        purchased = _int(tokens[index + 1], "Seats")
        redeemed = _int(tokens[index + 2], "Seats")
        if purchased < 0 or redeemed < 0:
            raise CardError("Seats counts must be zero or above")
        if purchased - redeemed < 0:
            negative += 1
    exams = _score_pairs(_one(pairs, "Exams"), "Exams")
    if any(not 0 <= score <= 100 for _, score in exams):
        raise CardError("Exams scores must be 0 to 100")
    passes = sum(1 for _, score in exams if score >= 80)
    minimum = min(score for _, score in exams)
    verdict = "PASS" if negative == 0 and passes > 0 else "FAIL"
    return [
        ("account", name),
        ("date", iso),
        ("seat_types", str(len(seen))),
        ("negative", str(negative)),
        ("exam_passes", str(passes)),
        ("exam_fails", str(len(exams) - passes)),
        ("min_score", str(minimum)),
        ("verdict", verdict),
    ]


def _solve_health(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    weights = _pairs_ws(_one(pairs, "Weights"), "Weights")
    scores = _pairs_ws(_one(pairs, "Scores"), "Scores")
    if [pillar for pillar, _ in weights] != [pillar for pillar, _ in scores]:
        raise CardError("Scores must list the Weights pillars in order")
    if any(weight < 0 for _, weight in weights):
        raise CardError("Weights must be zero or above")
    if any(not 0 <= score <= 100 for _, score in scores):
        raise CardError("Scores must be 0 to 100")
    total = sum(weight for _, weight in weights)
    blend = sum(Decimal(weight) * Decimal(score) for (_, weight), (_, score) in zip(weights, scores))
    score = _q(blend / Decimal(100), 2)
    if score >= 80:
        band = "Green"
    elif score >= 60:
        band = "Yellow"
    else:
        band = "Red"
    weakest_pillar, weakest_score = scores[0]
    for pillar, value in scores:
        if value < weakest_score:
            weakest_pillar, weakest_score = pillar, value
    return [
        ("account", name),
        ("date", iso),
        ("weights_sum", str(total)),
        ("score", format(score, "f")),
        ("band", band),
        ("weakest", weakest_pillar),
        ("verdict", "PASS" if total == 100 else "FAIL"),
    ]


def _solve_customs(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    origin_tokens = _one(pairs, "Origin").split()
    if len(origin_tokens) != 3:
        raise CardError("Origin must hold the country code, gross kg and declared cents")
    origin, gross_text, declared_text = origin_tokens
    gross = _dec(gross_text, "Origin")
    declared = _int(declared_text, "Origin")
    if gross <= 0 or declared < 0:
        raise CardError("Origin needs a positive gross weight and non-negative declared cents")
    lines = _one(pairs, "Lines").split()
    if not lines:
        raise CardError("Lines must hold at least one HS:net:value token")
    net = Decimal(0)
    value = 0
    hs_ok = True
    for token in lines:
        parts = token.split(":")
        if len(parts) != 3:
            raise CardError("Lines must hold HS:net:value tokens")
        code, weight_text, cents_text = parts
        if HS_RE.match(code) is None:
            hs_ok = False
        weight = _dec(weight_text, "Lines")
        if weight < 0:
            raise CardError("Lines weights must be zero or above")
        net += weight
        value += _int(cents_text, "Lines")
    origin_ok = ORIGIN_RE.match(origin) is not None
    verdict = "TIE" if net <= gross and value == declared and hs_ok and origin_ok else "DELTA"
    return [
        ("consignee", name),
        ("date", iso),
        ("origin", origin),
        ("lines", str(len(lines))),
        ("net_kg", _s(net, 3)),
        ("gross_kg", _s(gross, 3)),
        ("value_cents", str(value)),
        ("declared_cents", str(declared)),
        ("hs_ok", "YES" if hs_ok else "NO"),
        ("verdict", verdict),
    ]


def _cwv_level(lcp: Decimal, inp: Decimal, cls: Decimal) -> tuple[int, int]:
    levels = 0
    poor = 0
    for value, good, bad in ((lcp, CWV_GOOD[0], CWV_POOR[0]), (inp, CWV_GOOD[1], CWV_POOR[1]), (cls, CWV_GOOD[2], CWV_POOR[2])):
        if value > bad:
            poor += 1
            levels = max(levels, 2)
        elif value > good:
            levels = max(levels, 1)
    return levels, poor


def _solve_cwv(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    pages: list[tuple[str, Decimal, Decimal, Decimal]] = []
    for token in _one(pairs, "Pages").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Pages must hold name:lcp:inp:cls tokens")
        pages.append((parts[0], _dec(parts[1], "Pages"), _dec(parts[2], "Pages"), _dec(parts[3], "Pages")))
    if not pages:
        raise CardError("Pages must hold at least one template")
    sessions = _pairs_ws(_one(pairs, "Sessions"), "Sessions")
    if any(count < 0 for _, count in sessions):
        raise CardError("Sessions counts must be zero or above")
    traffic = {page: count for page, count in sessions}
    if set(traffic) != {page for page, _, _, _ in pages}:
        raise CardError("Sessions must name every Pages template once")
    good = needs = poor = 0
    poor_traffic = 0
    worst = "NONE"
    worst_poor = 0
    for page, lcp, inp, cls in pages:
        level, poor_metrics = _cwv_level(lcp, inp, cls)
        if level == 0:
            good += 1
        elif level == 1:
            needs += 1
        else:
            poor += 1
            poor_traffic += traffic[page]
        if poor_metrics > worst_poor:
            worst, worst_poor = page, poor_metrics
    total = sum(traffic.values())
    poor_pct = _pct(Decimal(poor_traffic), Decimal(total)) if total > 0 else Decimal(0)
    return [
        ("site", name),
        ("date", iso),
        ("pages", str(len(pages))),
        ("good", str(good)),
        ("needs", str(needs)),
        ("poor", str(poor)),
        ("poor_traffic_pct", _s(poor_pct, 2)),
        ("worst", worst),
        ("verdict", "PASS" if poor == 0 else "FAIL"),
    ]


def _solve_glossary(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    glossary = dict(_pairs_colon(_one(pairs, "Glossary"), "Glossary"))
    replies = _one(pairs, "Replies").split()
    if not replies:
        raise CardError("Replies must hold at least one reply token")
    mismatches = 0
    bad: list[str] = []
    sent: set[str] = set()
    for token in replies:
        parts = token.split(":", 2)
        if len(parts) != 3 or not all(parts):
            raise CardError("Replies must hold id:term:used tokens")
        reply_id, term, used = parts
        if reply_id in sent:
            raise CardError("Replies must not repeat a reply id")
        sent.add(reply_id)
        if term not in glossary:
            bad.append(term)
        elif glossary[term] != used:
            mismatches += 1
    return [
        ("locale", name),
        ("date", iso),
        ("terms", str(len(glossary))),
        ("replies", str(len(sent))),
        ("mismatches", str(mismatches)),
        ("bad_terms", _joined(sorted(set(bad)))),
        ("verdict", "CLEAN" if not mismatches and not bad else "FIX"),
    ]


def _solve_retention(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    cohort = _int(_one(pairs, "Cohort"), "Cohort")
    if cohort <= 0:
        raise CardError("Cohort must be positive")
    tokens = _one(pairs, "Actives").split()
    if len(tokens) != 3:
        raise CardError("Actives must hold d1, d7 and d30 tokens")
    found: dict[str, tuple[int, int]] = {}
    for token, label in zip(tokens, ("d1", "d7", "d30")):
        parts = token.split(":")
        if len(parts) != 3 or parts[0] != label:
            raise CardError("Actives must hold d1, d7 and d30 tokens in order")
        exact = _int(parts[1], "Actives")
        rolling = _int(parts[2], "Actives")
        if exact < 0 or rolling < 0 or exact > rolling or rolling > cohort:
            raise CardError("Actives counts must be bounded by the cohort and the rolling count")
        found[label] = (exact, rolling)
    rows: list[tuple[str, str]] = [("product", name), ("date", iso), ("cohort", str(cohort))]
    bounded = True
    for label in ("d1", "d7", "d30"):
        exact, rolling = found[label]
        classic_pct = _pct(Decimal(exact), Decimal(cohort))
        rolling_pct = _pct(Decimal(rolling), Decimal(cohort))
        if classic_pct > 100 or rolling_pct > 100:
            bounded = False
        rows.append((f"{label}_classic", _s(classic_pct, 2)))
        rows.append((f"{label}_rolling", _s(rolling_pct, 2)))
    rows.append(("bounded", "YES" if bounded else "NO"))
    return rows


def _solve_dam(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    rules = _one(pairs, "Rules").split()
    if len(rules) < 2 or rules[0] != "channels":
        raise CardError("Rules must hold channels and the allowed channel names")
    channels = rules[1:]
    if len(set(channels)) != len(channels):
        raise CardError("Rules must not repeat a channel")
    pattern = re.compile(
        r"^\d{4}Q[1-4]_(" + "|".join(re.escape(channel) for channel in channels)
        + r")_[a-z]+_[a-z]{2}-[A-Z]{2}_[a-z0-9-]+\.(png|jpg|svg)$"
    )
    assets = _one(pairs, "Assets").split()
    if not assets:
        raise CardError("Assets must hold at least one file token")
    bad_names = missing_alt = missing_rights = 0
    for token in assets:
        parts = token.split(":")
        if len(parts) != 3:
            raise CardError("Assets must hold filename:alt:rights tokens")
        filename, alt, rights = parts
        if alt not in {"yes", "no"} or rights not in {"yes", "no"}:
            raise CardError("Assets alt and rights must be yes or no")
        if pattern.match(filename) is None:
            bad_names += 1
        missing_alt += alt == "no"
        missing_rights += rights == "no"
    verdict = "PASS" if not bad_names and not missing_alt and not missing_rights else "FAIL"
    return [
        ("campaign", name),
        ("date", iso),
        ("assets", str(len(assets))),
        ("bad_names", str(bad_names)),
        ("missing_alt", str(missing_alt)),
        ("missing_rights", str(missing_rights)),
        ("verdict", verdict),
    ]


def _solve_residency(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    region = _one(pairs, "Region")
    if region not in REGION_PREFIX:
        raise CardError("Region must be US, EU, UK or AP")
    pins = _pairs_colon(_one(pairs, "Pins"), "Pins")
    prefix = REGION_PREFIX[region]
    bad: list[str] = []
    for service, endpoint in pins:
        if not endpoint.startswith(prefix):
            bad.append(service)
    return [
        ("tenant", name),
        ("date", iso),
        ("region", region),
        ("pins", str(len(pins))),
        ("violations", str(len(bad))),
        ("bad_services", _joined(bad)),
        ("verdict", "PASS" if not bad else "FAIL"),
    ]


def _solve_stickiness(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    counts = _fields(_one(pairs, "Counts"))
    _need(counts, ("dau", "wau", "mau"))
    dau = _int(counts["dau"], "Counts dau")
    wau = _int(counts["wau"], "Counts wau")
    mau = _int(counts["mau"], "Counts mau")
    if not 0 <= dau <= wau <= mau or mau <= 0:
        raise CardError("Counts must satisfy dau <= wau <= mau with a positive mau")
    bands = _score_pairs(_one(pairs, "Bands"), "Bands")
    if [label for label, _ in bands] != list(BAND_LABELS):
        raise CardError("Bands must list the 1-4, 5-9, 10-19, 20-29 and 30 labels in order")
    if any(count < 0 for _, count in bands):
        raise CardError("Bands counts must be zero or above")
    total = sum(count for _, count in bands)
    power = sum(count for label, count in bands if label != "1-4")
    return [
        ("product", name),
        ("date", iso),
        ("dau", str(dau)),
        ("wau", str(wau)),
        ("mau", str(mau)),
        ("stickiness_pct", _s(_pct(Decimal(dau), Decimal(mau)), 2)),
        ("wau_mau_pct", _s(_pct(Decimal(wau), Decimal(mau)), 2)),
        ("power_users", str(power)),
        ("power_pct", _s(_pct(Decimal(power), Decimal(mau)), 2)),
        ("verdict", "TIE" if total == mau else "GAP"),
    ]


def _solve_margin(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    quote = _pairs_colon(_one(pairs, "Quote cents"), "Quote cents")
    costs = dict(_pairs_colon(_one(pairs, "Costs"), "Costs"))
    if set(dict(quote)) != set(costs) - {"floor"}:
        raise CardError("Costs must name every Quote cents product once")
    if "floor" not in costs:
        raise CardError("Costs must hold the floor percent")
    floor = _dec(costs["floor"], "Costs floor")
    revenue = 0
    for product, text in quote:
        revenue += _int(text, "Quote cents")
    cogs = 0
    for product, text in quote:
        cogs += _int(costs[product], "Costs")
    if revenue <= 0 or cogs < 0 or not Decimal(0) <= floor <= Decimal(100):
        raise CardError("Quote cents must be positive and Costs non-negative")
    gm = _pct(Decimal(revenue - cogs), Decimal(revenue))
    return [
        ("opp", name),
        ("date", iso),
        ("revenue_cents", str(revenue)),
        ("cogs_cents", str(cogs)),
        ("gm_pct", _s(gm, 2)),
        ("floor_pct", _s(floor, 2)),
        ("delta_pts", _s(gm - floor, 2)),
        ("verdict", "PASS" if _q(gm, 2) >= floor else "FAIL"),
    ]


def _solve_dark_deals(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    opps = _one(pairs, "Opps").split()
    if not opps:
        raise CardError("Opps must hold at least one deal token")
    deals: list[tuple[str, int, int, int]] = []
    for token in opps:
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Opps must hold name:stage:days:arr tokens")
        deals.append((parts[0], _int(parts[1], "Opps"), _int(parts[2], "Opps"), _int(parts[3], "Opps")))
    rule = _fields(_one(pairs, "Rule"))
    _need(rule, ("stage_min", "days_max"))
    stage_min = _int(rule["stage_min"], "Rule stage_min")
    days_max = _int(rule["days_max"], "Rule days_max")
    if any(stage < 1 or days < 0 or arr < 0 for _, stage, days, arr in deals):
        raise CardError("Opps stages and counts must be zero or above")
    flagged = [deal for deal in deals if deal[1] >= stage_min and deal[2] > days_max]
    return [
        ("pipeline", name),
        ("date", iso),
        ("open", str(len(deals))),
        ("flagged", str(len(flagged))),
        ("dark_arr_cents", str(sum(arr for _, _, _, arr in flagged))),
        ("total_arr_cents", str(sum(arr for _, _, _, arr in deals))),
        ("worst_days", str(max(days for _, _, days, _ in deals))),
        ("verdict", "ALERT" if flagged else "CLEAN"),
    ]


def _solve_dealroom(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    domain = _one(pairs, "Domain")
    if "@" in domain or "." not in domain or domain != domain.casefold():
        raise CardError("Domain must hold one lowercase email domain")
    views = _one(pairs, "Views").split()
    if not views:
        raise CardError("Views must hold at least one event token")
    order: list[str] = []
    totals: dict[str, list[int]] = {}
    external = internal = dwell = security = 0
    suffix = "@" + domain
    for token in views:
        parts = token.split(":")
        if len(parts) != 4 or "@" not in parts[0] or not parts[1]:
            raise CardError("Views must hold email:asset:events:dwell tokens")
        email, asset = parts[0], parts[1]
        events = _int(parts[2], "Views")
        seconds = _int(parts[3], "Views")
        if events <= 0 or seconds < 0:
            raise CardError("Views events must be positive and dwell zero or above")
        if not email.casefold().endswith(suffix):
            internal += 1
            continue
        external += 1
        dwell += seconds
        if asset.startswith("security"):
            security += 1
        if email not in totals:
            order.append(email)
            totals[email] = [0, 0]
        totals[email][0] += events
        totals[email][1] += seconds
    stakeholders = " ".join(f"{email}:{totals[email][0]}:{totals[email][1]}" for email in order) or "NONE"
    return [
        ("opp", name),
        ("date", iso),
        ("domain", domain),
        ("external", str(external)),
        ("internal", str(internal)),
        ("stakeholders", stakeholders),
        ("dwell_sec", str(dwell)),
        ("security_downloads", str(security)),
        ("verdict", "PASS" if order else "EMPTY"),
    ]


def _solve_deferred(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    ledger = _fields(_one(pairs, "Ledger"))
    _need(ledger, ("opening_cents", "claim_cents"))
    opening = _int(ledger["opening_cents"], "Ledger")
    claim = _int(ledger["claim_cents"], "Ledger")
    roll = _one(pairs, "Roll").split()
    if not roll:
        raise CardError("Roll must hold at least one month token")
    billings = 0
    recognized = 0
    seen: set[str] = set()
    for token in roll:
        parts = token.split(":")
        if len(parts) != 3 or MONTH_RE.match(parts[0]) is None:
            raise CardError("Roll must hold YYYY-MM:billings:recognized tokens")
        if parts[0] in seen:
            raise CardError("Roll must not repeat a month")
        seen.add(parts[0])
        billed = _int(parts[1], "Roll")
        used = _int(parts[2], "Roll")
        if billed < 0 or used < 0:
            raise CardError("Roll cents must be zero or above")
        billings += billed
        recognized += used
    ending = opening + billings - recognized
    return [
        ("contract", name),
        ("date", iso),
        ("opening_cents", str(opening)),
        ("billings_cents", str(billings)),
        ("recognized_cents", str(recognized)),
        ("ending_cents", str(ending)),
        ("claim_cents", str(claim)),
        ("verdict", "TIE" if ending == claim else "DELTA"),
    ]


def _is_business(day: datetime.date, holidays: set[datetime.date]) -> bool:
    return day.weekday() < 5 and day not in holidays


def _next_business(day: datetime.date, holidays: set[datetime.date]) -> datetime.date:
    day = day + datetime.timedelta(days=1)
    while not _is_business(day, holidays):
        day = day + datetime.timedelta(days=1)
    return day


def _add_business(start: datetime.date, days: int, holidays: set[datetime.date]) -> datetime.date:
    day = start
    added = 0
    while added < days:
        day = _next_business(day, holidays)
        added += 1
    return day


def _solve_eta(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    ship_fields = _fields(_one(pairs, "Ship"))
    _need(ship_fields, ("ship", "cutoff"))
    try:
        ordered = datetime.datetime.fromisoformat(ship_fields["ship"])
        cutoff = datetime.time.fromisoformat(ship_fields["cutoff"])
    except ValueError as exc:
        raise CardError("Ship must hold an ISO datetime and an HH:MM cutoff") from exc
    transit = dict(_pairs_colon(_one(pairs, "Transit"), "Transit"))
    _need(transit, ("min", "max", "holidays"))
    minimum = _int(transit["min"], "Transit")
    maximum = _int(transit["max"], "Transit")
    if minimum < 0 or maximum < minimum:
        raise CardError("Transit must hold a non-negative min and a max of at least min")
    holidays: set[datetime.date] = set()
    if transit["holidays"] != "NONE":
        for token in transit["holidays"].split(","):
            holidays.add(_date(token, "Transit holidays"))
    order_day = ordered.date()
    same_day = _is_business(order_day, holidays) and ordered.time() <= cutoff
    ship_day = order_day if same_day else _next_business(order_day, holidays)
    eta_from = _add_business(ship_day, minimum, holidays)
    eta_to = _add_business(ship_day, maximum, holidays)
    if eta_to < eta_from:
        raise CardError("Transit max must not precede min")
    return [
        ("order", name),
        ("date", iso),
        ("ship_date", ship_day.isoformat()),
        ("eta_from", eta_from.isoformat()),
        ("eta_to", eta_to.isoformat()),
        ("mode", "SAME_DAY" if same_day else "NEXT_DAY"),
        ("holidays", str(len(holidays))),
    ]


def _solve_pipeline_roi(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    spend = dict(_pairs_colon(_one(pairs, "Spend cents"), "Spend cents"))
    pipe = dict(_pairs_colon(_one(pairs, "Pipeline cents"), "Pipeline cents"))
    if set(spend) != set(pipe):
        raise CardError("Pipeline cents must name every Spend cents channel once")
    spend_total = 0
    pipe_total = 0
    multipliers: list[tuple[str, Decimal]] = []
    for channel, text in spend.items():
        spent = _int(text, "Spend cents")
        won = _int(pipe[channel], "Pipeline cents")
        if spent <= 0 or won < 0:
            raise CardError("Spend cents must be positive and Pipeline cents zero or above")
        spend_total += spent
        pipe_total += won
        multipliers.append((channel, Decimal(won) / Decimal(spent)))
    blended = Decimal(pipe_total) / Decimal(spend_total)
    best_channel, best_x = multipliers[0]
    for channel, value in multipliers[1:]:
        if value > best_x:
            best_channel, best_x = channel, value
    worst_channel, worst_x = multipliers[0]
    for channel, value in multipliers[1:]:
        if value < worst_x:
            worst_channel, worst_x = channel, value
    return [
        ("program", name),
        ("date", iso),
        ("spend_cents", str(spend_total)),
        ("pipe_cents", str(pipe_total)),
        ("blended_x", _s(blended, 2)),
        ("best_channel", best_channel),
        ("best_x", _s(best_x, 2)),
        ("worst_channel", worst_channel),
        ("verdict", "OK" if blended >= 1 else "WATCH"),
    ]


def _solve_demo_drift(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, iso = _entity(pairs)
    owners = dict(_pairs_colon(_one(pairs, "Owners"), "Owners"))
    bookings = _pairs_colon(_one(pairs, "Bookings"), "Bookings")
    if len(bookings) != len(dict(bookings)):
        raise CardError("Bookings must not repeat an account")
    matched = mismatched = unowned = 0
    booked: set[str] = set()
    for account, email in bookings:
        booked.add(account)
        if account not in owners:
            unowned += 1
        elif owners[account] == email:
            matched += 1
        else:
            mismatched += 1
    unbooked = sum(1 for account in owners if account not in booked)
    drift = mismatched + unowned + unbooked
    return [
        ("round", name),
        ("date", iso),
        ("bookings", str(len(bookings))),
        ("matched", str(matched)),
        ("mismatched", str(mismatched)),
        ("unowned", str(unowned)),
        ("unbooked", str(unbooked)),
        ("verdict", "CLEAN" if drift == 0 else "DRIFT"),
    ]


SOLVERS = {
    "cx-csat-driver-pareto-rollup": _solve_csat_pareto,
    "cx-csm-ndr-bonus-gate-calc": _solve_ndr_gate,
    "cx-cuped-variance-red-calc": _solve_cuped,
    "cx-custom-bill-schedule-tie": _solve_bill_tie,
    "cx-customer-cert-credit-track": _solve_credit_ledger,
    "cx-customer-health-score-calc": _solve_health,
    "cx-customs-invoice-line-tieout": _solve_customs,
    "cx-cwv-lcp-inp-cls-audit": _solve_cwv,
    "cx-cx-translation-glossary-qa": _solve_glossary,
    "cx-d1-d7-d30-retention-calc": _solve_retention,
    "cx-dam-asset-taxonomy-lint": _solve_dam,
    "cx-data-residency-region-qa": _solve_residency,
    "cx-dau-mau-stickiness-calc": _solve_stickiness,
    "cx-deal-desk-margin-floor-qa": _solve_margin,
    "cx-deal-ghost-inactivity-flag": _solve_dark_deals,
    "cx-dealroom-buyer-engage-log": _solve_dealroom,
    "cx-deferred-rev-amort-table": _solve_deferred,
    "cx-delivery-promise-eta-calc": _solve_eta,
    "cx-demandgen-pipeline-roi-calc": _solve_pipeline_roi,
    "cx-demo-router-owner-mismatch": _solve_demo_drift,
}


GRADE_FIELDS = {
    "cx-csat-driver-pareto-rollup": ("program", "date", "top2_pct", "response_pct", "dsat_count", "driver_total", "shares", "verdict"),
    "cx-csm-ndr-bonus-gate-calc": ("csm", "date", "opening_cents", "retained_cents", "grr_pct", "ndr_pct", "gate", "bonus_cents", "payout_cents"),
    "cx-cuped-variance-red-calc": ("experiment", "date", "n", "theta", "var_red_pct", "naive_lift", "adj_lift", "verdict"),
    "cx-custom-bill-schedule-tie": ("account", "date", "tcv_cents", "bills", "billed_cents", "delta_cents", "max_bill", "verdict"),
    "cx-customer-cert-credit-track": ("account", "date", "seat_types", "negative", "exam_passes", "exam_fails", "min_score", "verdict"),
    "cx-customer-health-score-calc": ("account", "date", "weights_sum", "score", "band", "weakest", "verdict"),
    "cx-customs-invoice-line-tieout": ("consignee", "date", "origin", "lines", "net_kg", "gross_kg", "value_cents", "declared_cents", "hs_ok", "verdict"),
    "cx-cwv-lcp-inp-cls-audit": ("site", "date", "pages", "good", "needs", "poor", "poor_traffic_pct", "worst", "verdict"),
    "cx-cx-translation-glossary-qa": ("locale", "date", "terms", "replies", "mismatches", "bad_terms", "verdict"),
    "cx-d1-d7-d30-retention-calc": ("product", "date", "cohort", "d1_classic", "d1_rolling", "d7_classic", "d7_rolling", "d30_classic", "d30_rolling", "bounded"),
    "cx-dam-asset-taxonomy-lint": ("campaign", "date", "assets", "bad_names", "missing_alt", "missing_rights", "verdict"),
    "cx-data-residency-region-qa": ("tenant", "date", "region", "pins", "violations", "bad_services", "verdict"),
    "cx-dau-mau-stickiness-calc": ("product", "date", "dau", "wau", "mau", "stickiness_pct", "wau_mau_pct", "power_users", "power_pct", "verdict"),
    "cx-deal-desk-margin-floor-qa": ("opp", "date", "revenue_cents", "cogs_cents", "gm_pct", "floor_pct", "delta_pts", "verdict"),
    "cx-deal-ghost-inactivity-flag": ("pipeline", "date", "open", "flagged", "dark_arr_cents", "total_arr_cents", "worst_days", "verdict"),
    "cx-dealroom-buyer-engage-log": ("opp", "date", "domain", "external", "internal", "stakeholders", "dwell_sec", "security_downloads", "verdict"),
    "cx-deferred-rev-amort-table": ("contract", "date", "opening_cents", "billings_cents", "recognized_cents", "ending_cents", "claim_cents", "verdict"),
    "cx-delivery-promise-eta-calc": ("order", "date", "ship_date", "eta_from", "eta_to", "mode", "holidays"),
    "cx-demandgen-pipeline-roi-calc": ("program", "date", "spend_cents", "pipe_cents", "blended_x", "best_channel", "best_x", "worst_channel", "verdict"),
    "cx-demo-router-owner-mismatch": ("round", "date", "bookings", "matched", "mismatched", "unowned", "unbooked", "verdict"),
}

ECHO = {
    "cx-csat-driver-pareto-rollup": ("program", "date"),
    "cx-csm-ndr-bonus-gate-calc": ("csm", "date"),
    "cx-cuped-variance-red-calc": ("experiment", "date"),
    "cx-custom-bill-schedule-tie": ("account", "date", "max_bill"),
    "cx-customer-cert-credit-track": ("account", "date"),
    "cx-customer-health-score-calc": ("account", "date", "weakest"),
    "cx-customs-invoice-line-tieout": ("consignee", "date", "origin"),
    "cx-cwv-lcp-inp-cls-audit": ("site", "date", "worst"),
    "cx-cx-translation-glossary-qa": ("locale", "date"),
    "cx-d1-d7-d30-retention-calc": ("product", "date"),
    "cx-dam-asset-taxonomy-lint": ("campaign", "date"),
    "cx-data-residency-region-qa": ("tenant", "date", "region"),
    "cx-dau-mau-stickiness-calc": ("product", "date"),
    "cx-deal-desk-margin-floor-qa": ("opp", "date"),
    "cx-deal-ghost-inactivity-flag": ("pipeline", "date"),
    "cx-dealroom-buyer-engage-log": ("opp", "date", "domain"),
    "cx-deferred-rev-amort-table": ("contract", "date"),
    "cx-delivery-promise-eta-calc": ("order", "date"),
    "cx-demandgen-pipeline-roi-calc": ("program", "date"),
    "cx-demo-router-owner-mismatch": ("round", "date"),
}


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
        return None, ["FIX: Output must have exactly two keys: task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if isinstance(raw_lines, str):
        raw_lines = raw_lines.splitlines()
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 10:
        return None, ["FIX: lines must be an array of 2 to 10 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in raw_lines)), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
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
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    fixes: list[str] = []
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
    try:
        _check_signature(source.task_id, source.pairs)
    except CardError:
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    got = _signature_of(card.pairs)
    for other in TASK_IDS:
        if other != source.task_id and got == _required_signature(other):
            return [f"FIX: copied lines match {other} keys, set task_id to {other}"]
    try:
        cue = _one(card.pairs, "Task")
    except CardError:
        cue = None
    if cue is not None:
        for other in TASK_IDS:
            if other != source.task_id and cue == CUES[other]:
                return [f"FIX: copied lines match {other} keys, set task_id to {other}"]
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


def _tokens(value: str | None) -> list[str]:
    if value is None or value.strip().upper() == "NONE":
        return []
    return value.split()


def _grade_csat(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    driver_total = _int_value(got, "driver_total")
    shares = _tokens(_value(got, "shares"))
    if driver_total is None or driver_total < 0:
        return ["FAIL: driver_total must be a count."]
    if driver_total > 0:
        total = Decimal(0)
        for token in shares:
            if ":" not in token:
                return ["FAIL: shares must hold tag:percent tokens."]
            total += _dec(token.split(":", 1)[1], "shares")
        if total != Decimal(100):
            return ["FAIL: driver shares must sum to 100.00 percent of the driver total."]
    elif shares:
        return ["FAIL: shares must be NONE when the driver total is zero."]
    return []


def _grade_ndr(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    grr, ndr = _dec_value(got, "grr_pct"), _dec_value(got, "ndr_pct")
    bonus, payout = _int_value(got, "bonus_cents"), _int_value(got, "payout_cents")
    if None in (grr, ndr, bonus, payout):
        return ["FAIL: the percent and cents rows must be numbers."]
    if ndr < grr:
        return ["FAIL: NDR cannot fall below GRR on a non-negative expansion."]
    if _value(got, "gate") == "FAIL" and payout != 0:
        return ["FAIL: a failed retention gate pays zero bonus."]
    if payout > bonus:
        return ["FAIL: payout cannot exceed the uncapped bonus."]
    return []


def _grade_cuped(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    theta, reduction = _dec_value(got, "theta"), _dec_value(got, "var_red_pct")
    adjusted = _dec_value(got, "adj_lift")
    if None in (theta, reduction, adjusted):
        return ["FAIL: theta, variance reduction and adjusted lift must be numbers."]
    if reduction < 0:
        return ["FAIL: variance reduction cannot be negative."]
    if (_value(got, "verdict") == "WIN") != (adjusted > 0):
        return ["FAIL: the verdict must follow the sign of the adjusted lift."]
    return []


def _grade_bill(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    billed, delta = _int_value(got, "billed_cents"), _int_value(got, "delta_cents")
    tcv = _int_value(got, "tcv_cents")
    if None in (billed, delta, tcv):
        return ["FAIL: the billing cards must be integers."]
    if billed - tcv != delta:
        return ["FAIL: delta_cents must equal billed minus TCV."]
    if (_value(got, "verdict") == "TIE") != (delta == 0):
        return ["FAIL: a TIE verdict needs a zero delta."]
    return []


def _grade_credit(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    negative, passes, fails = (_int_value(got, "negative"), _int_value(got, "exam_passes"), _int_value(got, "exam_fails"))
    if None in (negative, passes, fails):
        return ["FAIL: the ledger counters must be integers."]
    if negative < 0 or passes < 0 or fails < 0:
        return ["FAIL: the ledger counters cannot be negative."]
    if _value(got, "verdict") == "PASS" and (negative != 0 or passes == 0):
        return ["FAIL: PASS needs zero negative balances and at least one exam pass."]
    return []


def _grade_health(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    total, score = _int_value(got, "weights_sum"), _dec_value(got, "score")
    band = _value(got, "band")
    if total is None or score is None:
        return ["FAIL: the weight sum and health score must be numbers."]
    if not Decimal(0) <= score <= Decimal(100):
        return ["FAIL: the health score must stay inside 0 to 100."]
    expected_band = "Green" if score >= 80 else ("Yellow" if score >= 60 else "Red")
    if band != expected_band:
        return ["FAIL: the band must follow the 80 and 60 score thresholds."]
    if (_value(got, "verdict") == "PASS") != (total == 100):
        return ["FAIL: PASS needs weights that sum to 100."]
    return []


def _grade_customs(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    net, gross = _dec_value(got, "net_kg"), _dec_value(got, "gross_kg")
    value, declared = _int_value(got, "value_cents"), _int_value(got, "declared_cents")
    if None in (net, gross, value, declared):
        return ["FAIL: the weight and value rows must be numbers."]
    if _value(got, "verdict") == "TIE" and (net > gross or value != declared or _value(got, "hs_ok") != "YES"):
        return ["FAIL: a TIE needs net weight at or below gross, matching values and valid HS codes."]
    return []


def _grade_cwv(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    pages, good, needs, poor = (_int_value(got, "pages"), _int_value(got, "good"), _int_value(got, "needs"), _int_value(got, "poor"))
    if None in (pages, good, needs, poor):
        return ["FAIL: the template counters must be integers."]
    if good + needs + poor != pages:
        return ["FAIL: the Good, Needs and Poor counts must sum to the page count."]
    if (_value(got, "verdict") == "PASS") != (poor == 0):
        return ["FAIL: PASS needs zero Poor templates."]
    return []


def _grade_glossary(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    mismatches = _int_value(got, "mismatches")
    if mismatches is None or mismatches < 0:
        return ["FAIL: mismatches must be a count."]
    clean = mismatches == 0 and _value(got, "bad_terms") == "NONE"
    if (_value(got, "verdict") == "CLEAN") != clean:
        return ["FAIL: CLEAN needs zero mismatches and no unknown terms."]
    return []


def _grade_retention(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    for day in ("d1", "d7", "d30"):
        classic, rolling = _dec_value(got, f"{day}_classic"), _dec_value(got, f"{day}_rolling")
        if classic is None or rolling is None:
            return [f"FAIL: the {day} retention rows must be numbers."]
        if not (Decimal(0) <= classic <= rolling <= Decimal(100)):
            return [f"FAIL: the {day} classic and rolling retention must stay bounded at 100."]
    return []


def _grade_dam(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    counts = [_int_value(got, "bad_names"), _int_value(got, "missing_alt"), _int_value(got, "missing_rights")]
    if None in counts:
        return ["FAIL: the lint counters must be integers."]
    if (_value(got, "verdict") == "PASS") != (all(count == 0 for count in counts)):
        return ["FAIL: PASS needs zero naming and metadata faults."]
    return []


def _grade_residency(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    pins, violations = _int_value(got, "pins"), _int_value(got, "violations")
    if pins is None or violations is None:
        return ["FAIL: the pin counters must be integers."]
    if not 0 <= violations <= pins:
        return ["FAIL: violations must stay between zero and the pin count."]
    if (_value(got, "verdict") == "PASS") != (violations == 0):
        return ["FAIL: PASS needs zero off-region pins."]
    return []


def _grade_stickiness(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    dau, wau, mau = (_int_value(got, "dau"), _int_value(got, "wau"), _int_value(got, "mau"))
    stick, wau_pct = _dec_value(got, "stickiness_pct"), _dec_value(got, "wau_mau_pct")
    if None in (dau, wau, mau, stick, wau_pct):
        return ["FAIL: the activity counts and ratios must be numbers."]
    if not 0 <= dau <= wau <= mau:
        return ["FAIL: DAU must not exceed WAU, and WAU must not exceed MAU."]
    if stick > wau_pct:
        return ["FAIL: DAU over MAU cannot exceed WAU over MAU."]
    return []


def _grade_margin(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    gm, floor, delta = _dec_value(got, "gm_pct"), _dec_value(got, "floor_pct"), _dec_value(got, "delta_pts")
    if None in (gm, floor, delta):
        return ["FAIL: the margin rows must be numbers."]
    if delta != gm - floor:
        return ["FAIL: delta_pts must equal gross margin minus the floor."]
    if (_value(got, "verdict") == "PASS") != (gm >= floor):
        return ["FAIL: PASS needs a margin at or above the floor."]
    return []


def _grade_dark(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    opened, flagged = _int_value(got, "open"), _int_value(got, "flagged")
    dark, total = _int_value(got, "dark_arr_cents"), _int_value(got, "total_arr_cents")
    if None in (opened, flagged, dark, total):
        return ["FAIL: the deal counters must be integers."]
    if flagged > opened or dark > total:
        return ["FAIL: flagged deals and dark ARR cannot exceed their totals."]
    return []


def _grade_dealroom(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    external, internal = _int_value(got, "external"), _int_value(got, "internal")
    if external is None or internal is None:
        return ["FAIL: the view counters must be integers."]
    if external < 0 or internal < 0:
        return ["FAIL: the view counters cannot be negative."]
    if _value(got, "stakeholders") == "NONE" and _value(got, "verdict") != "EMPTY":
        return ["FAIL: an empty stakeholder rollup needs the EMPTY verdict."]
    return []


def _grade_deferred(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    opening = _int_value(got, "opening_cents")
    billings = _int_value(got, "billings_cents")
    recognized = _int_value(got, "recognized_cents")
    ending, claim = _int_value(got, "ending_cents"), _int_value(got, "claim_cents")
    if None in (opening, billings, recognized, ending, claim):
        return ["FAIL: the deferred revenue rows must be integers."]
    if opening + billings - recognized != ending:
        return ["FAIL: opening plus billings minus recognized must equal ending."]
    if (_value(got, "verdict") == "TIE") != (ending == claim):
        return ["FAIL: a TIE verdict needs ending equal to the claim."]
    return []


def _grade_eta(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    try:
        ship = _date(_value(got, "ship_date") or "", "ship_date")
        eta_from = _date(_value(got, "eta_from") or "", "eta_from")
        eta_to = _date(_value(got, "eta_to") or "", "eta_to")
    except CardError:
        return ["FAIL: the ship and ETA dates must be ISO dates."]
    if eta_from < ship or eta_to < eta_from:
        return ["FAIL: the ETA window must start at or after ship day and end at or after it starts."]
    return []


def _grade_roi(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    spend, pipe = _int_value(got, "spend_cents"), _int_value(got, "pipe_cents")
    blended, best = _dec_value(got, "blended_x"), _dec_value(got, "best_x")
    if None in (spend, pipe, blended, best):
        return ["FAIL: the spend, pipeline and ratio rows must be numbers."]
    if spend <= 0 or pipe < 0:
        return ["FAIL: spend must be positive and pipeline zero or above."]
    if blended > best:
        return ["FAIL: the blended multiplier cannot exceed the best channel multiplier."]
    if (_value(got, "verdict") == "OK") != (blended >= 1):
        return ["FAIL: OK needs a blended multiplier of at least 1.00."]
    return []


def _grade_demo(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    bookings, matched, mismatched, unowned = (
        _int_value(got, "bookings"), _int_value(got, "matched"), _int_value(got, "mismatched"), _int_value(got, "unowned"),
    )
    unbooked = _int_value(got, "unbooked")
    if None in (bookings, matched, mismatched, unowned, unbooked):
        return ["FAIL: the routing counters must be integers."]
    if matched + mismatched + unowned != bookings:
        return ["FAIL: the booking outcomes must sum to the booking count."]
    drift = mismatched + unowned + unbooked
    if (_value(got, "verdict") == "CLEAN") != (drift == 0):
        return ["FAIL: CLEAN needs zero mismatched, unowned and unbooked accounts."]
    return []


GRADERS = {
    "cx-csat-driver-pareto-rollup": _grade_csat,
    "cx-csm-ndr-bonus-gate-calc": _grade_ndr,
    "cx-cuped-variance-red-calc": _grade_cuped,
    "cx-custom-bill-schedule-tie": _grade_bill,
    "cx-customer-cert-credit-track": _grade_credit,
    "cx-customer-health-score-calc": _grade_health,
    "cx-customs-invoice-line-tieout": _grade_customs,
    "cx-cwv-lcp-inp-cls-audit": _grade_cwv,
    "cx-cx-translation-glossary-qa": _grade_glossary,
    "cx-d1-d7-d30-retention-calc": _grade_retention,
    "cx-dam-asset-taxonomy-lint": _grade_dam,
    "cx-data-residency-region-qa": _grade_residency,
    "cx-dau-mau-stickiness-calc": _grade_stickiness,
    "cx-deal-desk-margin-floor-qa": _grade_margin,
    "cx-deal-ghost-inactivity-flag": _grade_dark,
    "cx-dealroom-buyer-engage-log": _grade_dealroom,
    "cx-deferred-rev-amort-table": _grade_deferred,
    "cx-delivery-promise-eta-calc": _grade_eta,
    "cx-demandgen-pipeline-roi-calc": _grade_roi,
    "cx-demo-router-owner-mismatch": _grade_demo,
}


def _expected_rows(case: dict) -> tuple[dict[str, str] | None, list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return None, ["FAIL: the case has no expected card."]
    task_id = expected.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FAIL: the expected card task_id is not supported."]
    try:
        pairs = _parse_lines(expected.get("lines"))
    except CardError:
        return None, ["FAIL: the expected card lines are invalid."]
    return dict(pairs), []


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    exp, fixes = _expected_rows(case)
    if exp is None:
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
