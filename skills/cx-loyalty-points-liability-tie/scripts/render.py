#!/usr/bin/env python3
"""Deterministic solver for the cx-loyalty-points-liability-tie Project 90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of four short brief rows. Dispatches on task_id to twenty dedicated solvers:
loyalty points liability ties, LCP speed-tier lift, bandit traffic floors,
macro field drift, macro KB URL status, macro locale parity, macro stale usage,
MAP seller violations, markdown cadence margins, markdown contribution floors,
market launch gates, marketplace tax remittance, martech contact tiers, media
list opt-out cleaning, sitemap schema lint, Meta commerce feed lint, title and
description duplicates, metric glossary drift, migration progress and missing
loyalty points. Money and ratio math uses Decimal ROUND_HALF_UP.
Prints one compact JSON card with task_id and answer lines.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "cx-loyalty-points-liability-tie",
    "cx-lp-speed-bounce-corr-calc",
    "cx-mab-traffic-floor-audit",
    "cx-macro-crm-field-drift-audit",
    "cx-macro-kb-url-status-audit",
    "cx-macro-locale-var-parity",
    "cx-macro-usage-stale-audit",
    "cx-map-violation-seller-log",
    "cx-markdown-cadence-margin-sim",
    "cx-markdown-margin-floor-check",
    "cx-market-launch-readiness-qa",
    "cx-marketplace-tax-remit-tie",
    "cx-martech-contact-tier-audit",
    "cx-media-list-optout-clean",
    "cx-media-sitemap-schema-lint",
    "cx-meta-commerce-feed-lint",
    "cx-meta-title-desc-dup-audit",
    "cx-metric-glossary-sql-lint",
    "cx-migration-progress-tracker",
    "cx-missing-loyalty-points-audit",
)

REQUIRED = {
    "cx-loyalty-points-liability-tie": ("Entity", "Ledger", "Accounts"),
    "cx-lp-speed-bounce-corr-calc": ("Entity", "Tiers", "Pages"),
    "cx-mab-traffic-floor-audit": ("Entity", "Weights", "Snapshots"),
    "cx-macro-crm-field-drift-audit": ("Entity", "Dictionary", "Macros"),
    "cx-macro-kb-url-status-audit": ("Entity", "Sitemap", "Links"),
    "cx-macro-locale-var-parity": ("Entity", "Master", "Locales"),
    "cx-macro-usage-stale-audit": ("Entity", "Catalog", "Usage"),
    "cx-map-violation-seller-log": ("Entity", "BrandMap", "Offers"),
    "cx-markdown-cadence-margin-sim": ("Entity", "Basis", "Stages"),
    "cx-markdown-margin-floor-check": ("Entity", "SkuCosts", "Promos"),
    "cx-market-launch-readiness-qa": ("Entity", "Gates", "Markets"),
    "cx-marketplace-tax-remit-tie": ("Entity", "Channels", "Jurisdictions"),
    "cx-martech-contact-tier-audit": ("Entity", "Contract", "Tools"),
    "cx-media-list-optout-clean": ("Entity", "Pitch", "Journalists"),
    "cx-media-sitemap-schema-lint": ("Entity", "Files", "Entries"),
    "cx-meta-commerce-feed-lint": ("Entity", "Columns", "Items"),
    "cx-meta-title-desc-dup-audit": ("Entity", "Crawl", "Urls"),
    "cx-metric-glossary-sql-lint": ("Entity", "Glossary", "Models"),
    "cx-migration-progress-tracker": ("Entity", "Cohort", "States"),
    "cx-missing-loyalty-points-audit": ("Entity", "Claims", "Orders"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
VAR_RE = re.compile(r"\{\{([^{}]+)\}\}")
DURATION_RE = re.compile(r"^PT(\d+)S$")
LOCALE_RE = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$")
SKIP_LABELS = {"task", "task id", "task_id"}
META_CONDITIONS = {"new", "used", "refurbished"}
META_AVAILABILITY = {"in-stock", "out-of-stock", "preorder"}
MIGRATION_STATES = {"not_started", "in_progress", "blocked", "migrated"}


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


def _mixed_fields(text: str, order: tuple[str, ...], label: str) -> tuple[str, ...]:
    parts = text.split("|")
    if len(parts) != len(order):
        raise CardError(f"{label} tokens must hold {'|'.join(order)}")
    if any(not part for part in parts):
        raise CardError(f"{label} tokens must not hold an empty field")
    return tuple(parts)


def _solve_loyalty_liability(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    ledger = _fields(_one(pairs, "Ledger"), "Ledger")
    if "rate" not in ledger:
        raise CardError("Ledger needs a points per dollar rate")
    rate = _dec(ledger["rate"], "Ledger")
    if rate <= 0:
        raise CardError("Ledger rate must be above zero")
    accounts = 0
    breaks = 0
    close_pts = 0
    expire_pts = 0
    seen: set[str] = set()
    for token in _one(pairs, "Accounts").split():
        parts = token.split(":")
        if len(parts) != 6 or not parts[0]:
            raise CardError("Accounts tokens must hold id:open:earn:redeem:expire:close")
        if parts[0] in seen:
            raise CardError("Accounts must not repeat an id")
        seen.add(parts[0])
        opening = _int(parts[1], "Accounts")
        earned = _int(parts[2], "Accounts")
        redeemed = _int(parts[3], "Accounts")
        expired = _int(parts[4], "Accounts")
        closing = _int(parts[5], "Accounts")
        if min(opening, earned, redeemed, expired, closing) < 0:
            raise CardError("Accounts points must be zero or above")
        accounts += 1
        if opening + earned - redeemed - expired != closing:
            breaks += 1
        close_pts += closing
        expire_pts += expired
    if accounts == 0:
        raise CardError("Accounts must hold at least one account")
    liability = int(_q(Decimal(close_pts) * 100 / rate, 0))
    breakage = int(_q(Decimal(expire_pts) * 100 / rate, 0))
    verdict = "PASS" if breaks == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("accounts", str(accounts)),
        ("breaks", str(breaks)),
        ("close_pts", str(close_pts)),
        ("expire_pts", str(expire_pts)),
        ("liability_cents", str(liability)),
        ("breakage_cents", str(breakage)),
        ("verdict", verdict),
    ]


def _solve_speed_tiers(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    tiers = _fields(_one(pairs, "Tiers"), "Tiers")
    if "fast" not in tiers or "slow" not in tiers:
        raise CardError("Tiers needs fast and slow millisecond bounds")
    fast = _int(tiers["fast"], "Tiers")
    slow = _int(tiers["slow"], "Tiers")
    if fast <= 0 or slow <= fast:
        raise CardError("Tiers needs fast above zero and slow above fast")
    pages = 0
    fast_sessions = fast_bounces = fast_conversions = 0
    slow_sessions = slow_bounces = slow_conversions = 0
    seen: set[str] = set()
    for token in _one(pairs, "Pages").split():
        parts = token.split(":")
        if len(parts) != 6 or not parts[0]:
            raise CardError("Pages tokens must hold page:campaign:lcp_ms:sessions:bounces:conversions")
        if parts[0] in seen:
            raise CardError("Pages must not repeat a page")
        seen.add(parts[0])
        lcp = _int(parts[2], "Pages")
        sessions = _int(parts[3], "Pages")
        bounces = _int(parts[4], "Pages")
        conversions = _int(parts[5], "Pages")
        if min(lcp, sessions, bounces, conversions) < 0:
            raise CardError("Pages values must be zero or above")
        if bounces > sessions or conversions > sessions:
            raise CardError("Pages bounces and conversions must stay within sessions")
        pages += 1
        if lcp < fast:
            fast_sessions += sessions
            fast_bounces += bounces
            fast_conversions += conversions
        elif lcp > slow:
            slow_sessions += sessions
            slow_bounces += bounces
            slow_conversions += conversions
    if fast_sessions == 0 or slow_sessions == 0:
        raise CardError("Pages must hold a fast page and a slow page")
    fast_rate = Decimal(100) * fast_bounces / fast_sessions
    fast_cvr = Decimal(100) * fast_conversions / fast_sessions
    slow_rate = Decimal(100) * slow_bounces / slow_sessions
    slow_cvr = Decimal(100) * slow_conversions / slow_sessions
    lift = fast_cvr - slow_cvr
    verdict = "PASS" if lift > 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("pages", str(pages)),
        ("fast_bounce", _s(fast_rate, 2)),
        ("fast_cvr", _s(fast_cvr, 2)),
        ("slow_bounce", _s(slow_rate, 2)),
        ("slow_cvr", _s(slow_cvr, 2)),
        ("lift_pp", _s(lift, 2)),
        ("verdict", verdict),
    ]


def _solve_bandit_floor(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    weights = _fields(_one(pairs, "Weights"), "Weights")
    if "floor" not in weights:
        raise CardError("Weights needs a floor percentage")
    floor = _dec(weights["floor"], "Weights")
    if floor < 0 or floor > 100:
        raise CardError("Weights floor must be between 0 and 100")
    snapshots = 0
    sum_breaches = 0
    floor_breaches = 0
    lowest: Decimal | None = None
    highest: Decimal | None = None
    worst = "NONE"
    seen: set[str] = set()
    for token in _one(pairs, "Snapshots").split():
        if ":" not in token:
            raise CardError("Snapshots tokens must hold a timestamp and arm weights")
        stamp, rest = token.split(":", 1)
        if not stamp or stamp in seen:
            raise CardError("Snapshots must hold unique timestamps")
        seen.add(stamp)
        total = Decimal(0)
        starved = False
        arms = 0
        for arm in rest.split(","):
            if "=" not in arm:
                raise CardError("Snapshots arms must hold name=weight")
            arm_name, raw = arm.split("=", 1)
            if not arm_name:
                raise CardError("Snapshots arms must hold a name")
            weight = _dec(raw, "Snapshots")
            if weight < 0 or weight > 100:
                raise CardError("Snapshots weights must be between 0 and 100")
            arms += 1
            total += weight
            if lowest is None or weight < lowest:
                lowest = weight
            if highest is None or weight > highest:
                highest = weight
            if weight < floor:
                starved = True
        if arms < 2:
            raise CardError("Snapshots must hold at least two arms")
        snapshots += 1
        bad_sum = abs(total - Decimal(100)) > Decimal("0.05")
        if bad_sum:
            sum_breaches += 1
        if starved:
            floor_breaches += 1
        if (bad_sum or starved) and worst == "NONE":
            worst = stamp
    if snapshots == 0:
        raise CardError("Snapshots must hold at least one snapshot")
    verdict = "PASS" if sum_breaches == 0 and floor_breaches == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("snapshots", str(snapshots)),
        ("sum_breaches", str(sum_breaches)),
        ("floor_breaches", str(floor_breaches)),
        ("min_weight", _s(lowest if lowest is not None else Decimal(0), 1)),
        ("max_weight", _s(highest if highest is not None else Decimal(0), 1)),
        ("worst_ts", worst),
        ("verdict", verdict),
    ]


def _solve_macro_drift(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    live_fields = _fields(_one(pairs, "Dictionary"), "Dictionary")
    macros = 0
    variables: set[str] = set()
    affected = 0
    seen: set[str] = set()
    for token in _one(pairs, "Macros").split():
        if ":" not in token:
            raise CardError("Macros tokens must hold a macro id and its variables")
        macro_id, blob = token.split(":", 1)
        if not macro_id or macro_id in seen:
            raise CardError("Macros must hold unique ids")
        seen.add(macro_id)
        found = VAR_RE.findall(blob)
        if not found:
            raise CardError("Macros tokens must hold at least one variable")
        macros += 1
        variables.update(found)
        if any(item not in live_fields for item in found):
            affected += 1
    if macros == 0:
        raise CardError("Macros must hold at least one macro")
    missing = sum(1 for item in variables if item not in live_fields)
    verdict = "PASS" if missing == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("macros", str(macros)),
        ("vars", str(len(variables))),
        ("live", str(len(variables) - missing)),
        ("missing", str(missing)),
        ("affected", str(affected)),
        ("verdict", verdict),
    ]


def _solve_macro_urls(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    sitemap: dict[str, int] = {}
    for token in _one(pairs, "Sitemap").split():
        if ":" not in token:
            raise CardError("Sitemap tokens must hold a path and an HTTP status")
        path, raw = token.split(":", 1)
        if not path or path in sitemap:
            raise CardError("Sitemap must hold unique paths")
        status = _int(raw, "Sitemap")
        if status < 100 or status > 599:
            raise CardError("Sitemap status must be an HTTP code")
        sitemap[path] = status
    if not sitemap:
        raise CardError("Sitemap must hold at least one path")
    links = 0
    ok = 0
    redirect = 0
    broken = 0
    missing_anchor = 0
    seen: set[str] = set()
    for token in _one(pairs, "Links").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Links tokens must hold macro:path:anchor")
        if parts[0] in seen:
            raise CardError("Links must not repeat a macro")
        seen.add(parts[0])
        path = parts[1]
        anchor = parts[2]
        if not path or anchor not in ("0", "1"):
            raise CardError("Links tokens must hold a path and a 0 or 1 anchor")
        links += 1
        status = sitemap.get(path)
        if status is None or status >= 400:
            broken += 1
        elif status in (301, 302):
            redirect += 1
        elif status == 200 and anchor == "1":
            ok += 1
        if anchor == "0":
            missing_anchor += 1
    verdict = "PASS" if ok == links else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("links", str(links)),
        ("ok", str(ok)),
        ("redirect", str(redirect)),
        ("broken", str(broken)),
        ("missing_anchor", str(missing_anchor)),
        ("verdict", verdict),
    ]


def _solve_locale_parity(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    master = set(VAR_RE.findall(_one(pairs, "Master")))
    if not master:
        raise CardError("Master must hold at least one variable")
    locales = 0
    parity = 0
    extra = 0
    missing = 0
    seen: set[str] = set()
    for token in _one(pairs, "Locales").split():
        if ":" not in token:
            raise CardError("Locales tokens must hold a locale code and its variables")
        code, blob = token.split(":", 1)
        if not code or code in seen:
            raise CardError("Locales must hold unique codes")
        seen.add(code)
        found = set(VAR_RE.findall(blob))
        if not found:
            raise CardError("Locales tokens must hold at least one variable")
        locales += 1
        if found == master:
            parity += 1
        extra += len(found - master)
        missing += len(master - found)
    if locales == 0:
        raise CardError("Locales must hold at least one locale")
    verdict = "PASS" if parity == locales else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("locales", str(locales)),
        ("expected", str(len(master))),
        ("parity", str(parity)),
        ("extra", str(extra)),
        ("missing", str(missing)),
        ("verdict", verdict),
    ]


def _solve_macro_stale(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    policy = _fields(_one(pairs, "Catalog"), "Catalog")
    if "zero" not in policy or "dup" not in policy:
        raise CardError("Catalog needs zero and dup thresholds")
    zero = _int(policy["zero"], "Catalog")
    dup = _int(policy["dup"], "Catalog")
    if zero < 0 or not 1 <= dup <= 100:
        raise CardError("Catalog thresholds must be zero or above and dup within 1 to 100")
    macros = 0
    zero_use = 0
    dup_pairs = 0
    retired_refs = 0
    seen: set[str] = set()
    for token in _one(pairs, "Usage").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Usage tokens must hold id:uses:similarity:retired")
        if parts[0] in seen:
            raise CardError("Usage must not repeat an id")
        seen.add(parts[0])
        uses = _int(parts[1], "Usage")
        similarity = _int(parts[2], "Usage")
        retired = parts[3]
        if uses < 0 or not 0 <= similarity <= 100:
            raise CardError("Usage uses must be zero or above and similarity within 0 to 100")
        macros += 1
        if uses <= zero:
            zero_use += 1
        if dup <= similarity < 100:
            dup_pairs += 1
        if retired not in ("-", "none"):
            retired_refs += 1
    if macros == 0:
        raise CardError("Usage must hold at least one macro")
    verdict = "PASS" if zero_use == 0 and dup_pairs == 0 and retired_refs == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("macros", str(macros)),
        ("zero_use", str(zero_use)),
        ("dup_pairs", str(dup_pairs)),
        ("retired_refs", str(retired_refs)),
        ("verdict", verdict),
    ]


def _solve_map_violations(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    map_cents: dict[str, int] = {}
    for token in _one(pairs, "BrandMap").split():
        if "=" not in token:
            raise CardError("BrandMap tokens must hold sku=cents")
        sku, raw = token.split("=", 1)
        if not sku or sku in map_cents:
            raise CardError("BrandMap must hold unique skus")
        cents = _int(raw, "BrandMap")
        if cents < 0:
            raise CardError("BrandMap cents must be zero or above")
        map_cents[sku] = cents
    if not map_cents:
        raise CardError("BrandMap must hold at least one sku")
    offers = 0
    violations = 0
    shortfall = 0
    worst = 0
    seen: set[str] = set()
    for token in _one(pairs, "Offers").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Offers tokens must hold seller:sku:price:ship")
        if parts[0] in seen:
            raise CardError("Offers must not repeat a seller")
        seen.add(parts[0])
        if parts[1] not in map_cents:
            raise CardError("Offers sku must appear in BrandMap")
        price = _int(parts[2], "Offers")
        shipping = _int(parts[3], "Offers")
        if price < 0 or shipping < 0:
            raise CardError("Offers price and shipping must be zero or above")
        offers += 1
        gap = map_cents[parts[1]] - (price + shipping)
        if gap > 0:
            violations += 1
            shortfall += gap
            if gap > worst:
                worst = gap
    if offers == 0:
        raise CardError("Offers must hold at least one offer")
    verdict = "PASS" if violations == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("offers", str(offers)),
        ("violations", str(violations)),
        ("shortfall_cents", str(shortfall)),
        ("max_shortfall_cents", str(worst)),
        ("verdict", verdict),
    ]


def _solve_markdown_sim(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basis = _fields(_one(pairs, "Basis"), "Basis")
    for key in ("units", "cost", "retail"):
        if key not in basis:
            raise CardError("Basis needs units, cost and retail")
    units = _int(basis["units"], "Basis")
    cost = _int(basis["cost"], "Basis")
    retail = _int(basis["retail"], "Basis")
    if units <= 0 or cost < 0 or retail <= 0:
        raise CardError("Basis units and retail must be above zero")
    remaining = units
    sold = 0
    revenue = Decimal(0)
    stages = 0
    seen: set[str] = set()
    unit_price = Decimal(retail) / Decimal(units)
    for token in _one(pairs, "Stages").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Stages tokens must hold id:discount:take")
        discount = _int(parts[1], "Stages")
        take = _int(parts[2], "Stages")
        if not 0 <= discount <= 100 or not 0 <= take <= 100:
            raise CardError("Stages discount and take must be within 0 to 100")
        if parts[0] in seen:
            raise CardError("Stages must hold unique ids")
        seen.add(parts[0])
        sold_now = int(_q(Decimal(remaining) * Decimal(take) / Decimal(100), 0))
        if sold_now > remaining:
            raise CardError("Stages sell more units than remain")
        revenue += Decimal(sold_now) * unit_price * (Decimal(100 - discount) / Decimal(100))
        remaining -= sold_now
        sold += sold_now
        stages += 1
    if stages == 0:
        raise CardError("Stages must hold at least one stage")
    if sold == 0:
        raise CardError("Stages must sell at least one unit")
    revenue_cents = int(_q(revenue, 0))
    full_cents = int(_q(unit_price * Decimal(sold), 0))
    markdown_cents = full_cents - revenue_cents
    cost_of_sold = Decimal(cost) * Decimal(sold) / Decimal(units)
    margin = Decimal(100) * (revenue - cost_of_sold) / revenue
    verdict = "PASS" if margin > 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("units_sold", str(sold)),
        ("salvage_units", str(remaining)),
        ("revenue_cents", str(revenue_cents)),
        ("markdown_cents", str(markdown_cents)),
        ("margin_pct", _s(margin, 2)),
        ("verdict", verdict),
    ]


def _solve_markdown_floor(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    floor: Decimal | None = None
    costs: dict[str, tuple[int, int, int]] = {}
    for token in _one(pairs, "SkuCosts").split():
        if "=" in token:
            key, raw = token.split("=", 1)
            if key != "floor" or floor is not None:
                raise CardError("SkuCosts may hold one floor value")
            floor = _dec(raw, "SkuCosts")
            if floor < 0 or floor > 100:
                raise CardError("SkuCosts floor must be between 0 and 100")
            continue
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("SkuCosts tokens must hold sku:cogs:fee_bps:pick")
        if parts[0] in costs:
            raise CardError("SkuCosts must hold unique skus")
        cogs = _int(parts[1], "SkuCosts")
        fee = _int(parts[2], "SkuCosts")
        pick = _int(parts[3], "SkuCosts")
        if min(cogs, fee, pick) < 0 or fee > 10000:
            raise CardError("SkuCosts cogs and pick must be zero or above and fee within 10000 bps")
        costs[parts[0]] = (cogs, fee, pick)
    if floor is None:
        raise CardError("SkuCosts needs a floor value")
    if not costs:
        raise CardError("SkuCosts must hold at least one sku")
    skus = 0
    breaches = 0
    worst: Decimal | None = None
    seen: set[str] = set()
    for token in _one(pairs, "Promos").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Promos tokens must hold sku:price:discount")
        if parts[0] in seen:
            raise CardError("Promos must not repeat a sku")
        seen.add(parts[0])
        if parts[0] not in costs:
            raise CardError("Promos sku must appear in SkuCosts")
        price = _int(parts[1], "Promos")
        discount = _int(parts[2], "Promos")
        if price <= 0 or not 0 <= discount < 100:
            raise CardError("Promos price must be above zero and discount within 0 to 99")
        cogs, fee, pick = costs[parts[0]]
        revenue = Decimal(price) * (Decimal(100 - discount) / Decimal(100))
        fee_cents = revenue * Decimal(fee) / Decimal(10000)
        contribution = revenue - fee_cents - Decimal(cogs) - Decimal(pick)
        margin = Decimal(100) * contribution / revenue
        skus += 1
        if margin < floor:
            breaches += 1
        if worst is None or margin < worst:
            worst = margin
    if skus == 0:
        raise CardError("Promos must hold at least one sku")
    verdict = "PASS" if breaches == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("skus", str(skus)),
        ("breaches", str(breaches)),
        ("worst_cm_pct", _s(worst if worst is not None else Decimal(0), 2)),
        ("verdict", verdict),
    ]


def _solve_launch_gates(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    gates = _fields(_one(pairs, "Gates"), "Gates")
    if "required" not in gates:
        raise CardError("Gates needs a required count")
    required = _int(gates["required"], "Gates")
    if required != 4:
        raise CardError("Gates required must be four")
    locales = 0
    ready = 0
    blocked = 0
    missing = 0
    seen: set[str] = set()
    for token in _one(pairs, "Markets").split():
        parts = token.split(":")
        if len(parts) != 2 or not parts[0]:
            raise CardError("Markets tokens must hold a code and four flags")
        if parts[0] in seen:
            raise CardError("Markets must hold unique codes")
        seen.add(parts[0])
        if LOCALE_RE.match(parts[0]) is None:
            raise CardError("Markets codes must be a BCP-47 tag")
        mask = parts[1]
        if len(mask) != 4 or any(char not in "01" for char in mask):
            raise CardError("Markets flags must be four 0 or 1 characters")
        locales += 1
        if mask == "1111":
            ready += 1
        else:
            blocked += 1
        missing += mask.count("0")
    if locales == 0:
        raise CardError("Markets must hold at least one market")
    verdict = "PASS" if blocked == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("locales", str(locales)),
        ("ready", str(ready)),
        ("blocked", str(blocked)),
        ("missing_gates", str(missing)),
        ("verdict", verdict),
    ]


def _solve_tax_remit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    channels = _fields(_one(pairs, "Channels"), "Channels")
    if "direct" not in channels or "facilitator" not in channels:
        raise CardError("Channels needs direct and facilitator flags")
    direct_flag = _int(channels["direct"], "Channels")
    facilitator_flag = _int(channels["facilitator"], "Channels")
    if direct_flag not in (0, 1) or facilitator_flag not in (0, 1):
        raise CardError("Channels flags must be 0 or 1")
    jurisdictions = 0
    collected_total = 0
    facilitator_total = 0
    drift = 0
    seen: set[str] = set()
    for token in _one(pairs, "Jurisdictions").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("Jurisdictions tokens must hold state:collected:facilitator")
        if parts[0] in seen:
            raise CardError("Jurisdictions must not repeat a state")
        seen.add(parts[0])
        collected = _int(parts[1], "Jurisdictions")
        withheld = _int(parts[2], "Jurisdictions")
        if collected < 0 or withheld < 0:
            raise CardError("Jurisdictions cents must be zero or above")
        jurisdictions += 1
        collected_total += collected
        facilitator_total += withheld
        if withheld > collected:
            drift += 1
    if jurisdictions == 0:
        raise CardError("Jurisdictions must hold at least one state")
    remitted = facilitator_total if facilitator_flag == 1 else 0
    direct_cents = 0 if direct_flag == 0 else collected_total - remitted
    verdict = "PASS" if drift == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("jurisdictions", str(jurisdictions)),
        ("remitted_cents", str(remitted)),
        ("direct_cents", str(direct_cents)),
        ("payable_cents", str(collected_total)),
        ("drift_states", str(drift)),
        ("verdict", verdict),
    ]


def _solve_martech_tiers(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    contract = _fields(_one(pairs, "Contract"), "Contract")
    if "overage" not in contract:
        raise CardError("Contract needs an overage flag")
    overage = _int(contract["overage"], "Contract")
    if overage not in (0, 1):
        raise CardError("Contract overage flag must be 0 or 1")
    tools = 0
    contact_over = 0
    seat_over = 0
    tools_over = 0
    seen: set[str] = set()
    for token in _one(pairs, "Tools").split():
        parts = token.split(":")
        if len(parts) != 5 or not parts[0]:
            raise CardError("Tools tokens must hold tool:billable:ceiling:seats:seat_cap")
        if parts[0] in seen:
            raise CardError("Tools must not repeat a tool")
        seen.add(parts[0])
        billable = _int(parts[1], "Tools")
        ceiling = _int(parts[2], "Tools")
        seats = _int(parts[3], "Tools")
        seat_cap = _int(parts[4], "Tools")
        if min(billable, ceiling, seats, seat_cap) < 0:
            raise CardError("Tools values must be zero or above")
        tools += 1
        gap = billable - ceiling if billable > ceiling else 0
        seat_gap = seats - seat_cap if seats > seat_cap else 0
        contact_over += gap
        seat_over += seat_gap
        if overage == 1 and (gap > 0 or seat_gap > 0):
            tools_over += 1
    if tools == 0:
        raise CardError("Tools must hold at least one tool")
    verdict = "PASS" if tools_over == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("tools", str(tools)),
        ("overage_contacts", str(contact_over)),
        ("overage_seats", str(seat_over)),
        ("tools_over", str(tools_over)),
        ("verdict", verdict),
    ]


def _solve_media_clean(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    pitch = _fields(_one(pairs, "Pitch"), "Pitch")
    if "outlet" not in pitch or "beat" not in pitch:
        raise CardError("Pitch needs outlet and beat")
    rows = 0
    keys: set[tuple[str, str]] = set()
    blocked = 0
    mismatch = 0
    for token in _one(pairs, "Journalists").split():
        parts = token.split(":")
        if len(parts) != 4 or not parts[0]:
            raise CardError("Journalists tokens must hold outlet:email:beat:status")
        outlet, email, beat, status = parts
        if not email or status not in ("active", "bounced", "unsubscribed"):
            raise CardError("Journalists status must be active, bounced or unsubscribed")
        rows += 1
        key = (outlet, email)
        if key in keys:
            continue
        keys.add(key)
        if status in ("bounced", "unsubscribed"):
            blocked += 1
            continue
        if beat != pitch["beat"]:
            mismatch += 1
    if rows == 0:
        raise CardError("Journalists must hold at least one contact")
    unique = len(keys)
    clean = unique - blocked - mismatch
    verdict = "PASS" if clean == unique and unique > 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("rows", str(rows)),
        ("unique", str(unique)),
        ("blocked", str(blocked)),
        ("beat_mismatch", str(mismatch)),
        ("clean", str(clean)),
        ("verdict", verdict),
    ]


def _solve_sitemap_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    files = _fields(_one(pairs, "Files"), "Files")
    if "max" not in files or "req" not in files:
        raise CardError("Files needs max and req")
    max_seconds = _int(files["max"], "Files")
    required = [part for part in files["req"].split(",") if part]
    if max_seconds <= 0 or not required:
        raise CardError("Files max must be above zero and req must list tags")
    if any(tag not in ("title", "desc", "thumb", "content") for tag in required):
        raise CardError("Files req must name title, desc, thumb or content")
    entries = 0
    bad_tags = 0
    bad_duration = 0
    bad_https = 0
    for token in _one(pairs, "Entries").split():
        parts = token.split("|")
        if len(parts) != 6:
            raise CardError("Entries tokens must hold url|title|desc|thumb|content|duration")
        url, title, desc, thumb, body, duration = parts
        entries += 1
        present = {"title": title, "desc": desc, "thumb": thumb, "content": body}
        if any(present.get(tag, "-") == "-" for tag in required):
            bad_tags += 1
        match = DURATION_RE.match(duration)
        if match is None or int(match.group(1)) > max_seconds:
            bad_duration += 1
        if not url.startswith("https://"):
            bad_https += 1
    if entries == 0:
        raise CardError("Entries must hold at least one entry")
    verdict = "PASS" if bad_tags == 0 and bad_duration == 0 and bad_https == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("entries", str(entries)),
        ("bad_tags", str(bad_tags)),
        ("bad_duration", str(bad_duration)),
        ("bad_https", str(bad_https)),
        ("verdict", verdict),
    ]


def _solve_meta_feed(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    columns = _fields(_one(pairs, "Columns"), "Columns")
    if "req" not in columns:
        raise CardError("Columns needs a req list")
    required = [part for part in columns["req"].split(",") if part]
    if len(required) != 5:
        raise CardError("Columns req must list five columns")
    items = 0
    missing_cols = 0
    bad_enum = 0
    orphan_groups = 0
    bad_urls = 0
    for token in _one(pairs, "Items").split():
        parts = token.split("|")
        if len(parts) != 5:
            raise CardError("Items tokens must hold id|condition|availability|link|group")
        item_id, condition, availability, link, group = parts
        if not item_id:
            raise CardError("Items tokens need an id")
        items += 1
        if any(part == "-" for part in parts):
            missing_cols += 1
        if condition not in META_CONDITIONS or availability not in META_AVAILABILITY:
            bad_enum += 1
        if not link.startswith("https://"):
            bad_urls += 1
        if group == "-":
            pass
        elif group == "0":
            orphan_groups += 1
        elif group != "1":
            raise CardError("Items group must be 0 or 1")
    if items == 0:
        raise CardError("Items must hold at least one item")
    verdict = (
        "PASS"
        if missing_cols == 0 and bad_enum == 0 and orphan_groups == 0 and bad_urls == 0
        else "FAIL"
    )
    return [
        ("entity", name),
        ("date", day),
        ("items", str(items)),
        ("missing_cols", str(missing_cols)),
        ("bad_enum", str(bad_enum)),
        ("orphan_groups", str(orphan_groups)),
        ("bad_urls", str(bad_urls)),
        ("verdict", verdict),
    ]


def _solve_title_dups(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    crawl = _fields(_one(pairs, "Crawl"), "Crawl")
    for key in ("tmin", "tmax", "dmin", "dmax"):
        if key not in crawl:
            raise CardError("Crawl needs tmin, tmax, dmin and dmax")
    min_title = _int(crawl["tmin"], "Crawl")
    max_title = _int(crawl["tmax"], "Crawl")
    min_desc = _int(crawl["dmin"], "Crawl")
    max_desc = _int(crawl["dmax"], "Crawl")
    if not 0 <= min_title < max_title or not 0 <= min_desc < max_desc:
        raise CardError("Crawl bounds must be ordered and zero or above")
    urls = 0
    title_dups = 0
    desc_dups = 0
    blank = 0
    out_of_bounds = 0
    title_seen: set[str] = set()
    desc_seen: set[str] = set()
    for token in _one(pairs, "Urls").split():
        parts = token.split(":")
        if len(parts) != 6 or not parts[0]:
            raise CardError("Urls tokens must hold path:status:tlen:dlen:thash:dhash")
        status = _int(parts[1], "Urls")
        title_len = _int(parts[2], "Urls")
        desc_len = _int(parts[3], "Urls")
        title_hash, desc_hash = parts[4], parts[5]
        if status < 100 or status > 599 or title_len < 0 or desc_len < 0:
            raise CardError("Urls values must hold an HTTP code and zero or above lengths")
        urls += 1
        if status != 200:
            continue
        if title_len == 0 or desc_len == 0:
            blank += 1
            continue
        if (
            title_len < min_title
            or title_len > max_title
            or desc_len < min_desc
            or desc_len > max_desc
        ):
            out_of_bounds += 1
        if title_hash in title_seen:
            title_dups += 1
        else:
            title_seen.add(title_hash)
        if desc_hash in desc_seen:
            desc_dups += 1
        else:
            desc_seen.add(desc_hash)
    if urls == 0:
        raise CardError("Urls must hold at least one url")
    verdict = (
        "PASS" if title_dups == 0 and desc_dups == 0 and blank == 0 and out_of_bounds == 0 else "FAIL"
    )
    return [
        ("entity", name),
        ("date", day),
        ("urls", str(urls)),
        ("title_dups", str(title_dups)),
        ("desc_dups", str(desc_dups)),
        ("blank", str(blank)),
        ("out_of_bounds", str(out_of_bounds)),
        ("verdict", verdict),
    ]


def _metric_map(text: str, label: str) -> dict[str, tuple[str, str, str, str]]:
    out: dict[str, tuple[str, str, str, str]] = {}
    for token in text.split():
        if ":" not in token:
            raise CardError(f"{label} tokens must hold a metric and four parts")
        metric, blob = token.split(":", 1)
        parts = blob.split("|")
        if not metric or len(parts) != 4 or any(not part for part in parts):
            raise CardError(f"{label} tokens must hold a metric and four parts")
        if metric in out:
            raise CardError(f"{label} must hold unique metrics")
        out[metric] = (parts[0], parts[1], parts[2], parts[3])
    if not out:
        raise CardError(f"{label} must hold at least one metric")
    return out


def _solve_metric_drift(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    glossary = _metric_map(_one(pairs, "Glossary"), "Glossary")
    models = _metric_map(_one(pairs, "Models"), "Models")
    drift = 0
    numerator = 0
    denominator = 0
    filters = 0
    grain = 0
    for metric, spec in glossary.items():
        if metric not in models:
            raise CardError("Models must hold every glossary metric")
        other = models[metric]
        diff = (
            spec[0] != other[0],
            spec[1] != other[1],
            spec[2] != other[2],
            spec[3] != other[3],
        )
        if any(diff):
            drift += 1
        numerator += 1 if diff[0] else 0
        denominator += 1 if diff[1] else 0
        filters += 1 if diff[2] else 0
        grain += 1 if diff[3] else 0
    verdict = "PASS" if drift == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("metrics", str(len(glossary))),
        ("drift", str(drift)),
        ("num_drift", str(numerator)),
        ("den_drift", str(denominator)),
        ("filter_drift", str(filters)),
        ("grain_drift", str(grain)),
        ("verdict", verdict),
    ]


def _solve_migration(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    cohort = _fields(_one(pairs, "Cohort"), "Cohort")
    if "floor" not in cohort:
        raise CardError("Cohort needs a floor percentage")
    floor = _dec(cohort["floor"], "Cohort")
    if floor < 0 or floor > 100:
        raise CardError("Cohort floor must be between 0 and 100")
    states: dict[str, tuple[int, int]] = {}
    for token in _one(pairs, "States").split():
        parts = token.split(":")
        if len(parts) != 3 or not parts[0]:
            raise CardError("States tokens must hold state:customers:arr")
        if parts[0] not in MIGRATION_STATES:
            raise CardError("States names must be the four migration states")
        if parts[0] in states:
            raise CardError("States must not repeat a state")
        customers = _int(parts[1], "States")
        arr = _int(parts[2], "States")
        if customers < 0 or arr < 0:
            raise CardError("States customers and arr must be zero or above")
        states[parts[0]] = (customers, arr)
    if set(states) != MIGRATION_STATES:
        raise CardError("States must hold all four migration states")
    customers = sum(item[0] for item in states.values())
    arr_total = sum(item[1] for item in states.values())
    if customers == 0:
        raise CardError("States must hold at least one customer")
    migrated_customers, migrated_arr = states["migrated"]
    pct = Decimal(100) * migrated_customers / customers
    arr_left = arr_total - migrated_arr
    verdict = "PASS" if pct >= floor else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("customers", str(customers)),
        ("migrated_pct", _s(pct, 2)),
        ("arr_total_cents", str(arr_total)),
        ("arr_left_cents", str(arr_left)),
        ("blocked_customers", str(states["blocked"][0])),
        ("verdict", verdict),
    ]


def _solve_missing_points(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    claims_cfg = _fields(_one(pairs, "Claims"), "Claims")
    if "window" not in claims_cfg or "tier" not in claims_cfg:
        raise CardError("Claims needs window and tier")
    window = _int(claims_cfg["window"], "Claims")
    tier = _int(claims_cfg["tier"], "Claims")
    if window <= 0 or tier <= 0:
        raise CardError("Claims window and tier must be above zero")
    claims = 0
    eligible = 0
    points_owed = 0
    seen: set[str] = set()
    for token in _one(pairs, "Orders").split():
        parts = token.split(":")
        if len(parts) != 6 or not parts[0]:
            raise CardError("Orders tokens must hold claim:claim_date:order_date:credited:returned:subtotal")
        if parts[0] in seen:
            raise CardError("Orders must not repeat a claim")
        seen.add(parts[0])
        claim_day = _date(parts[1], "Orders")
        order_day = _date(parts[2], "Orders")
        credited = _int(parts[3], "Orders")
        returned = _int(parts[4], "Orders")
        subtotal = _int(parts[5], "Orders")
        if credited not in (0, 1) or returned not in (0, 1) or subtotal < 0:
            raise CardError("Orders flags must be 0 or 1 and subtotal zero or above")
        claims += 1
        delta = (claim_day - order_day).days
        if 0 <= delta <= window and credited == 0 and returned == 0:
            eligible += 1
            points_owed += int(_q(Decimal(subtotal) * Decimal(tier) / Decimal(100), 0))
    if claims == 0:
        raise CardError("Orders must hold at least one claim")
    rejected = claims - eligible
    verdict = "PASS" if rejected == 0 else "FAIL"
    return [
        ("entity", name),
        ("date", day),
        ("claims", str(claims)),
        ("eligible", str(eligible)),
        ("points_owed", str(points_owed)),
        ("rejected", str(rejected)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-loyalty-points-liability-tie": _solve_loyalty_liability,
    "cx-lp-speed-bounce-corr-calc": _solve_speed_tiers,
    "cx-mab-traffic-floor-audit": _solve_bandit_floor,
    "cx-macro-crm-field-drift-audit": _solve_macro_drift,
    "cx-macro-kb-url-status-audit": _solve_macro_urls,
    "cx-macro-locale-var-parity": _solve_locale_parity,
    "cx-macro-usage-stale-audit": _solve_macro_stale,
    "cx-map-violation-seller-log": _solve_map_violations,
    "cx-markdown-cadence-margin-sim": _solve_markdown_sim,
    "cx-markdown-margin-floor-check": _solve_markdown_floor,
    "cx-market-launch-readiness-qa": _solve_launch_gates,
    "cx-marketplace-tax-remit-tie": _solve_tax_remit,
    "cx-martech-contact-tier-audit": _solve_martech_tiers,
    "cx-media-list-optout-clean": _solve_media_clean,
    "cx-media-sitemap-schema-lint": _solve_sitemap_lint,
    "cx-meta-commerce-feed-lint": _solve_meta_feed,
    "cx-meta-title-desc-dup-audit": _solve_title_dups,
    "cx-metric-glossary-sql-lint": _solve_metric_drift,
    "cx-migration-progress-tracker": _solve_migration,
    "cx-missing-loyalty-points-audit": _solve_missing_points,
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
