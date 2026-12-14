#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-ticket-sev-priority-score skill.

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
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

# ==== shared core begin ====
TASK_IDS = (
    "cx-ticket-sev-priority-score",
    "cx-ticket-transfer-pingpong",
    "cx-tier-cap-upgrade-trigger",
    "cx-tier-feature-adoption-pct",
    "cx-tier-gm-cac-payback-calc",
    "cx-tiered-promo-monotonic-check",
    "cx-tiktok-shop-feed-lint",
    "cx-title-persona-level-map",
    "cx-tradein-grade-payout-calc",
    "cx-triage-sla-latency-audit",
    "cx-trial-extend-bill-date",
    "cx-trial-promo-workspace-abuse",
    "cx-ttfi-integration-drop-calc",
    "cx-ttv-signup-to-aha-calc",
    "cx-ugc-rights-expiry-tracker",
    "cx-ui-state-matrix-prd-qa",
    "cx-unit-price-per-pack-calc",
    "cx-upc-e-expand-verify",
    "cx-upsell-compat-rule-verify",
    "cx-url-slash-case-canon-audit",
)

CUES = {
    "cx-ticket-sev-priority-score": "Ticket severity tier",
    "cx-ticket-transfer-pingpong": "Transfer ping-pong audit",
    "cx-tier-cap-upgrade-trigger": "Cap hit upgrade CVR",
    "cx-tier-feature-adoption-pct": "Tier feature adoption",
    "cx-tier-gm-cac-payback-calc": "GM CAC payback",
    "cx-tiered-promo-monotonic-check": "Tiered promo monotonic",
    "cx-tiktok-shop-feed-lint": "TikTok feed lint",
    "cx-title-persona-level-map": "Title persona mapping",
    "cx-tradein-grade-payout-calc": "Trade-in grade payout",
    "cx-triage-sla-latency-audit": "Triage SLA latency",
    "cx-trial-extend-bill-date": "Trial bill date shift",
    "cx-trial-promo-workspace-abuse": "Trial promo abuse",
    "cx-ttfi-integration-drop-calc": "OAuth TTFI drop",
    "cx-ttv-signup-to-aha-calc": "Signup to aha TTV",
    "cx-ugc-rights-expiry-tracker": "UGC rights expiry",
    "cx-ui-state-matrix-prd-qa": "UI state matrix audit",
    "cx-unit-price-per-pack-calc": "Unit price per pack",
    "cx-upc-e-expand-verify": "UPC-E barcode expand",
    "cx-upsell-compat-rule-verify": "Upsell compat audit",
    "cx-url-slash-case-canon-audit": "URL slash case canon",
}

REQUIRED = {
    "cx-ticket-sev-priority-score": ("Task", "Entity", "Scoring", "Signals"),
    "cx-ticket-transfer-pingpong": ("Task", "Entity", "Route", "Hops"),
    "cx-tier-cap-upgrade-trigger": ("Task", "Entity", "Policy", "Accounts"),
    "cx-tier-feature-adoption-pct": ("Task", "Entity", "Scope", "Usage"),
    "cx-tier-gm-cac-payback-calc": ("Task", "Entity", "Inputs", "Bookings"),
    "cx-tiered-promo-monotonic-check": ("Task", "Entity", "Spec", "Tiers"),
    "cx-tiktok-shop-feed-lint": ("Task", "Entity", "Feed", "Products"),
    "cx-title-persona-level-map": ("Task", "Entity", "Naming", "Contacts"),
    "cx-tradein-grade-payout-calc": ("Task", "Entity", "Pricing", "Devices"),
    "cx-triage-sla-latency-audit": ("Task", "Entity", "SLA", "Queue"),
    "cx-trial-extend-bill-date": ("Task", "Entity", "Extension", "Trials"),
    "cx-trial-promo-workspace-abuse": ("Task", "Entity", "Guard", "Signups"),
    "cx-ttfi-integration-drop-calc": ("Task", "Entity", "Flow", "Events"),
    "cx-ttv-signup-to-aha-calc": ("Task", "Entity", "Metric", "Users"),
    "cx-ugc-rights-expiry-tracker": ("Task", "Entity", "Window", "Ledger"),
    "cx-ui-state-matrix-prd-qa": ("Task", "Entity", "States", "Screens"),
    "cx-unit-price-per-pack-calc": ("Task", "Entity", "Units", "Items"),
    "cx-upc-e-expand-verify": ("Task", "Entity", "Barcode", "Codes"),
    "cx-upsell-compat-rule-verify": ("Task", "Entity", "Uplift", "Pairs"),
    "cx-url-slash-case-canon-audit": ("Task", "Entity", "Canon", "Urls"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
SKIP_LABELS = {"task_id", "task id"}

STATES = ("empty", "loading", "error", "offline", "permission")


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


def _stamp(text: str, label: str) -> datetime.datetime:
    match = re.fullmatch(r"([0-9]{2})([0-9]{2})([0-9]{2})-([0-9]{2})", text)
    if match is None:
        raise CardError(f"{label} must be a YYMMDD-HH stamp")
    year, month, day, hour = (int(part) for part in match.groups())
    try:
        return datetime.datetime(2000 + year, month, day, hour)
    except ValueError as exc:
        raise CardError(f"{label} must be a real YYMMDD-HH stamp") from exc


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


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
        if "<" in raw:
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
# ==== shared core end ====


def _solve_sev_tier(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    cfg = _fields(_one(pairs, "Scoring"), ";")
    _need(cfg, ("arr", "seat_cap", "weight"))
    arr = _int(cfg["arr"], "Scoring")
    cap = _int(cfg["seat_cap"], "Scoring")
    weight = _int(cfg["weight"], "Scoring")
    if arr < 0 or cap <= 0 or not 0 <= weight <= 5:
        raise CardError("Scoring needs arr 0 or above, a positive seat_cap and weight 0 to 5")
    signals: list[tuple[str, str, int, int]] = []
    for keyword, present, seats, points in _recs(pairs, "Signals", 4):
        if present not in {"yes", "no"}:
            raise CardError("Signals present must be yes or no")
        seat_n, point_n = _int(seats, "Signals"), _int(points, "Signals")
        if seat_n < 0 or point_n < 0 or point_n > 60:
            raise CardError("Signals seats must be zero or above and points 0 to 60")
        signals.append((keyword, present, seat_n, point_n))
    hits = [row for row in signals if row[1] == "yes"]
    if not hits:
        raise CardError("Signals needs at least one present keyword")
    seat_over = "yes" if any(row[2] >= cap for row in hits) else "no"
    base = 15 if arr >= 100000 else 10 if arr >= 50000 else 5
    score = sum(row[3] for row in hits) + (10 if seat_over == "yes" else 0) + base + 2 * weight
    sev = "Sev1" if score >= 90 else "Sev2" if score >= 60 else "Sev3" if score >= 30 else "Sev4"
    verdict = "PAGE" if sev in {"Sev1", "Sev2"} else "QUEUE"
    return _head(pairs) + [
        ("signals_hit", str(len(hits))),
        ("seat_over", seat_over),
        ("score", str(score)),
        ("sev", sev),
        ("verdict", verdict),
    ]


def _solve_pingpong(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Route"), ";")
    _need(rule, ("hops", "depts", "back"))
    hop_rule = _int(rule["hops"], "Rule")
    dept_rule = _int(rule["depts"], "Rule")
    back_rule = _int(rule["back"], "Rule")
    if hop_rule < 1 or dept_rule < 2 or back_rule < 1:
        raise CardError("Rule needs hops and back one or above and depts two or above")
    rows: list[tuple[str, int, int, int]] = []
    seen: set[str] = set()
    for tid, chain in _recs(pairs, "Hops", 2):
        if tid in seen:
            raise CardError("Hops must use one id per ticket")
        seen.add(tid)
        seq = chain.split("/")
        if len(seq) < 2 or any(not part.isalpha() for part in seq):
            raise CardError("Hops chains need two or more department names joined by slashes")
        hops = len(seq) - 1
        returns = sum(1 for index in range(2, len(seq)) if seq[index] == seq[index - 2])
        rows.append((tid, hops, len(set(seq)), returns))
    flagged = [row for row in rows if row[1] >= hop_rule and row[2] >= dept_rule and row[3] >= back_rule]
    worst = sorted(rows, key=lambda row: (-row[1], row[0]))[0][0]
    verdict = "FLAG" if flagged else "CLEAN"
    return _head(pairs) + [
        ("tickets", str(len(rows))),
        ("flagged", str(len(flagged))),
        ("worst_ticket", worst),
        ("hop_total", str(sum(row[1] for row in rows))),
        ("max_hops", str(max(row[1] for row in rows))),
        ("returns", str(sum(row[3] for row in rows))),
        ("verdict", verdict),
    ]


def _solve_cap_upgrade(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    policy = _fields(_one(pairs, "Policy"), ";")
    _need(policy, ("cap", "window", "min_hits"))
    cap = _int(policy["cap"], "Policy")
    window = _int(policy["window"], "Policy")
    min_hits = _int(policy["min_hits"], "Policy")
    if not 1 <= cap <= 100 or window < 1 or min_hits < 1:
        raise CardError("Policy needs cap 1 to 100, a positive window and min_hits one or above")
    events: list[tuple[str, int, datetime.date, datetime.date | None]] = []
    for acct, pct_text, hit_text, upgrade_text in _recs(pairs, "Accounts", 4):
        pct = _int(pct_text, "Accounts")
        if not 0 <= pct <= 200:
            raise CardError("Accounts pct must be 0 to 200")
        hit = _date(hit_text, "Accounts")
        upgrade = None if upgrade_text == "none" else _date(upgrade_text, "Accounts")
        if upgrade is not None and upgrade < hit:
            raise CardError("Accounts upgrade dates must follow the hit date")
        events.append((acct, pct, hit, upgrade))
    hits: dict[str, int] = {}
    converted: dict[str, int] = {}
    deltas: list[int] = []
    for acct, pct, hit, upgrade in events:
        if pct < cap:
            continue
        hits[acct] = hits.get(acct, 0) + 1
        if upgrade is not None and 0 <= (upgrade - hit).days <= window:
            converted.setdefault(acct, 0)
            converted[acct] += 1
            deltas.append((upgrade - hit).days)
    qualifying = sorted(acct for acct, count in hits.items() if count >= min_hits)
    won = [acct for acct in qualifying if acct in converted]
    cvr = _pct(Decimal(len(won)), Decimal(len(qualifying))) if qualifying else Decimal(0)
    avg = Decimal(sum(deltas)) / Decimal(len(deltas)) if deltas else Decimal(0)
    verdict = "UPGRADE" if won else "FLAT"
    return _head(pairs) + [
        ("accounts", str(len({row[0] for row in events}))),
        ("qualifying", str(len(qualifying))),
        ("converted", str(len(won))),
        ("cvr_pct", _s(cvr, 1)),
        ("avg_days", _s(avg, 1)),
        ("verdict", verdict),
    ]


def _solve_feature_adoption(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    scope = _fields(_one(pairs, "Scope"), ";")
    _need(scope, ("plan", "entitled", "min_active"))
    plan = scope["plan"].lower()
    entitled = _int(scope["entitled"], "Scope")
    min_active = _int(scope["min_active"], "Scope")
    if entitled < 1 or min_active < 0:
        raise CardError("Scope needs a positive entitled count and min_active zero or above")
    usage: list[tuple[str, int, str]] = []
    for workspace, active_text, row_plan in _recs(pairs, "Usage", 3):
        active = _int(active_text, "Usage")
        if active < 0:
            raise CardError("Usage active counts must be zero or above")
        usage.append((workspace, active, row_plan.lower()))
    qualifying = [row for row in usage if row[2] == plan]
    adopted = [row for row in qualifying if min_active <= row[1] <= entitled]
    over = [row for row in qualifying if row[1] > entitled]
    pct = _pct(Decimal(len(adopted)), Decimal(len(qualifying))) if qualifying else Decimal(0)
    verdict = "MEETS" if pct >= 75 else "GAP"
    return _head(pairs) + [
        ("workspaces", str(len(usage))),
        ("qualifying", str(len(qualifying))),
        ("adopted", str(len(adopted))),
        ("adoption_pct", _s(pct, 1)),
        ("over", str(len(over))),
        ("verdict", verdict),
    ]


def _solve_cac_payback(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    inputs = _fields(_one(pairs, "Inputs"), ";")
    _need(inputs, ("spend", "gm", "target"))
    spend = _dec(inputs["spend"], "Inputs")
    gm = _dec(inputs["gm"], "Inputs")
    target = _dec(inputs["target"], "Inputs")
    if spend <= 0 or not 0 < gm <= 100 or target <= 0:
        raise CardError("Inputs needs positive spend and target and gm above 0 up to 100")
    bookings: list[tuple[str, Decimal]] = []
    for segment, arr_text in _recs(pairs, "Bookings", 2):
        arr = _dec(arr_text, "Bookings")
        if arr <= 0:
            raise CardError("Bookings arr must be positive")
        bookings.append((segment, arr))
    total = sum((arr for _seg, arr in bookings), Decimal(0))
    share = spend / Decimal(len(bookings))
    margins = [(seg, share / (arr * gm / Decimal(100)) * Decimal(12)) for seg, arr in bookings]
    blended = spend / (total * gm / Decimal(100)) * Decimal(12)
    best = sorted(margins, key=lambda row: (row[1], row[0]))[0]
    worst = sorted(margins, key=lambda row: (-row[1], row[0]))[0]
    verdict = "WITHIN" if blended <= target else "OVER"
    return _head(pairs) + [
        ("arr_total", _s(total, 0)),
        ("blended_mo", _s(blended, 2)),
        ("best_seg", best[0]),
        ("best_mo", _s(best[1], 2)),
        ("worst_seg", worst[0]),
        ("worst_mo", _s(worst[1], 2)),
        ("verdict", verdict),
    ]


def _solve_promo_monotonic(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    spec = _fields(_one(pairs, "Spec"), ";")
    _need(spec, ("base", "margin", "min_gap"))
    base = _dec(spec["base"], "Spec")
    margin = _dec(spec["margin"], "Spec")
    min_gap = _dec(spec["min_gap"], "Spec")
    if base <= 0 or not 0 < margin <= 100 or min_gap < 0:
        raise CardError("Spec needs positive base, margin above 0 up to 100 and min_gap zero or above")
    tiers: list[tuple[Decimal, Decimal]] = []
    for spend_text, save_text in _recs(pairs, "Tiers", 2):
        spend, save = _dec(spend_text, "Tiers"), _dec(save_text, "Tiers")
        if spend <= 0 or save < 0 or save >= spend:
            raise CardError("Tiers need spend above save and save zero or above")
        tiers.append((spend, save))
    tiers.sort(key=lambda row: row[0])
    if len({row[0] for row in tiers}) != len(tiers):
        raise CardError("Tiers need one row per spend threshold")
    disc = [(_pct(save, spend), spend, save) for spend, save in tiers]
    worst = max(row[0] for row in disc)
    margin_bad = sum(1 for pct, _spend, _save in disc if pct > Decimal(100) - margin)
    gaps = 0
    for index in range(1, len(tiers)):
        prev_net = tiers[index - 1][0] - tiers[index - 1][1]
        net = tiers[index][0] - tiers[index][1]
        if net - prev_net < min_gap:
            gaps += 1
    verdict = "FIX" if gaps or margin_bad else "OK"
    return _head(pairs) + [
        ("tiers", str(len(tiers))),
        ("disc_max", _s(worst, 2)),
        ("mono_gaps", str(gaps)),
        ("margin_bad", str(margin_bad)),
        ("base", _s(base, 2)),
        ("verdict", verdict),
    ]


def _solve_tiktok_feed(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Feed"), ";")
    _need(rules, ("wh", "chart", "terms"))
    wh_len = _int(rules["wh"], "Rules")
    chart = rules["chart"].lower()
    term_cap = _int(rules["terms"], "Rules")
    if not 1 <= wh_len <= 12 or chart not in {"apparel", "none"} or term_cap < 0:
        raise CardError("Rules needs wh 1 to 12, chart apparel or none and terms zero or above")
    products: list[tuple[str, str, str, str]] = []
    for pid, wh, chart_cell, terms in _recs(pairs, "Products", 4):
        if chart_cell not in {"chart", "none"} or terms not in {"clean", "hit"}:
            raise CardError("Products chart must be chart or none and terms clean or hit")
        products.append((pid, wh, chart_cell, terms))
    wh_bad = sum(1 for _pid, wh, _c, _t in products if len(wh) != wh_len or not wh.isalnum())
    chart_missing = sum(1 for _pid, _w, cell, _t in products if chart == "apparel" and cell == "none")
    term_hits = sum(1 for _pid, _w, _c, terms in products if terms == "hit")
    verdict = "FIX" if wh_bad or chart_missing or term_hits > term_cap else "PASS"
    return _head(pairs) + [
        ("products", str(len(products))),
        ("wh_bad", str(wh_bad)),
        ("chart_missing", str(chart_missing)),
        ("term_hits", str(term_hits)),
        ("verdict", verdict),
    ]


def _solve_title_persona(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Naming"), ";")
    _need(rules, ("exec", "dir", "tech"))
    exec_token = rules["exec"].lower()
    dir_token = rules["dir"].lower()
    tech_token = rules["tech"].lower()
    if not all(token.isalpha() for token in (exec_token, dir_token, tech_token)):
        raise CardError("Rules tokens must be plain lowercase words")
    titles: list[tuple[str, str]] = []
    for cid, slug in _recs(pairs, "Contacts", 2):
        titles.append((cid, slug.lower()))
    exec_count = 0
    tech_count = 0
    unmapped = 0
    for _cid, slug in titles:
        senior = False
        if exec_token in slug:
            exec_count += 1
            senior = True
        elif dir_token in slug:
            senior = True
        elif "manager" in slug:
            senior = True
        if tech_token in slug:
            tech_count += 1
        if not senior and tech_token not in slug and "sales" not in slug and "ops" not in slug:
            unmapped += 1
    verdict = "MAPPED" if unmapped == 0 else "GAP"
    return _head(pairs) + [
        ("contacts", str(len(titles))),
        ("exec_count", str(exec_count)),
        ("tech_count", str(tech_count)),
        ("unmapped", str(unmapped)),
        ("verdict", verdict),
    ]


def _solve_tradein(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    pricing = _fields(_one(pairs, "Pricing"), ";")
    _need(pricing, ("base", "ded", "floor"))
    base = _int(pricing["base"], "Pricing")
    ded = _int(pricing["ded"], "Pricing")
    floor = _int(pricing["floor"], "Pricing")
    if base <= 0 or ded <= 0 or not 0 <= floor <= base:
        raise CardError("Pricing needs positive base and ded and floor between 0 and base")
    devices: list[tuple[str, int]] = []
    for did, severity_text, functional_text in _recs(pairs, "Devices", 3):
        severity = _int(severity_text, "Devices")
        functional = _int(functional_text, "Devices")
        if not 0 <= severity <= 3 or functional not in {0, 1}:
            raise CardError("Devices severity must be 0 to 3 and functional 0 or 1")
        p1 = base - severity * ded - functional * 2 * ded
        devices.append((did, max(p1, floor)))
    def grade(payout: int) -> str:
        if payout * 100 >= base * 80:
            return "A"
        if payout * 100 >= base * 50:
            return "B"
        return "C"
    rank = {"A": 2, "B": 1, "C": 0}
    overall = min((grade(p) for _d, p in devices), key=lambda g: rank[g])
    best = sorted(devices, key=lambda row: (-row[1], row[0]))[0][0]
    worst = sorted(devices, key=lambda row: (row[1], row[0]))[0][0]
    verdict = "FLOOR" if any(p == floor and base - 3 * ded - 2 * ded < floor for _d, p in devices) else "PASS"
    return _head(pairs) + [
        ("devices", str(len(devices))),
        ("grade", overall),
        ("payout_total", str(sum(p for _d, p in devices))),
        ("best_dev", best),
        ("worst_dev", worst),
        ("verdict", verdict),
    ]


def _solve_sla_latency(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    sla = _fields(_one(pairs, "SLA"), ";")
    _need(sla, ("hours", "grace", "label"))
    hours = _dec(sla["hours"], "SLA")
    grace = _dec(sla["grace"], "SLA")
    label = sla["label"].lower()
    if hours <= 0 or grace < 0 or not label.isalpha():
        raise CardError("SLA needs positive hours, grace zero or above and a plain label")
    bugs: list[tuple[str, Decimal]] = []
    for bid, opened_text, labeled_text, sev in _recs(pairs, "Queue", 4):
        opened = _stamp(opened_text, "Queue")
        labeled = _stamp(labeled_text, "Queue")
        if labeled < opened:
            raise CardError("Queue label times must follow the open time")
        if not sev.lower().startswith(label) or sev[-1:] not in "1234":
            raise CardError("Queue severity must be the label plus a digit 1 to 4")
        latency = Decimal(int((labeled - opened).total_seconds())) / Decimal(3600)
        bugs.append((bid, latency))
    limit = hours + grace
    breach = sum(1 for _b, latency in bugs if latency > limit)
    worst = sorted(bugs, key=lambda row: (-row[1], row[0]))[0]
    verdict = "BREACH" if breach else "OK"
    return _head(pairs) + [
        ("bugs", str(len(bugs))),
        ("breach", str(breach)),
        ("worst_bug", worst[0]),
        ("worst_hours", _s(worst[1], 1)),
        ("sla_hours", _s(hours, 1)),
        ("verdict", verdict),
    ]


def _solve_bill_date(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    ext = _fields(_one(pairs, "Extension"), ";")
    _need(ext, ("days", "skip", "floor"))
    days = _int(ext["days"], "Extension")
    skip = ext["skip"].lower()
    floor = _int(ext["floor"], "Extension")
    if days < 1 or skip not in {"weekend", "none"} or floor < 0:
        raise CardError("Extension needs days one or above, skip weekend or none and floor zero or above")
    trials: list[tuple[str, datetime.date, int]] = []
    for workspace, end_text, requested_text in _recs(pairs, "Trials", 3):
        end = _date(end_text, "Trials")
        requested = _int(requested_text, "Trials")
        if requested < 0:
            raise CardError("Trials requested days must be zero or above")
        approved = 0 if requested < floor else min(requested, days)
        charge = end + datetime.timedelta(days=approved)
        if skip == "weekend":
            while charge.weekday() >= 5:
                charge += datetime.timedelta(days=1)
        trials.append((workspace, charge, approved))
    first = min(row[1] for row in trials)
    verdict = "SET" if any(row[2] for row in trials) else "HOLD"
    return _head(pairs) + [
        ("trials", str(len(trials))),
        ("approved", str(sum(1 for row in trials if row[2]))),
        ("rejected", str(sum(1 for row in trials if not row[2]))),
        ("max_shift", str(max(row[2] for row in trials))),
        ("first_charge", first.isoformat()),
        ("verdict", verdict),
    ]


def _solve_trial_abuse(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Guard"), ";")
    _need(rule, ("max", "card"))
    max_trials = _int(rule["max"], "Rule")
    card_cap = _int(rule["card"], "Rule")
    if max_trials < 1 or card_cap < 1:
        raise CardError("Rule needs max and card one or above")
    signups: list[tuple[str, str, str]] = []
    for workspace, domain, card in _recs(pairs, "Signups", 3):
        if "." not in domain or not card.isdigit():
            raise CardError("Signups need a dotted domain and a numeric card tail")
        signups.append((workspace, domain, card))
    by_domain: dict[str, set[str]] = {}
    by_card: dict[str, set[str]] = {}
    for workspace, domain, card in signups:
        by_domain.setdefault(domain, set()).add(workspace)
        by_card.setdefault(card, set()).add(workspace)
    repeat_domain = sum(1 for workspaces in by_domain.values() if len(workspaces) > max_trials)
    shared_card = sum(1 for workspaces in by_card.values() if len(workspaces) > card_cap)
    verdict = "ABUSE" if repeat_domain or shared_card else "CLEAR"
    return _head(pairs) + [
        ("signups", str(len(signups))),
        ("domains", str(len(by_domain))),
        ("repeat_domain", str(repeat_domain)),
        ("shared_card", str(shared_card)),
        ("verdict", verdict),
    ]


def _solve_ttfi(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    flow = _fields(_one(pairs, "Flow"), ";")
    _need(flow, ("limit", "err_cap", "grace"))
    limit = _int(flow["limit"], "Flow")
    err_cap = _dec(flow["err_cap"], "Flow")
    grace = _int(flow["grace"], "Flow")
    if limit <= 0 or not 0 <= err_cap <= 100 or grace < 0:
        raise CardError("Flow needs a positive limit, err_cap 0 to 100 and grace zero or above")
    events: list[tuple[str, int, int]] = []
    for _eid, step, minute_text, error_text in _recs(pairs, "Events", 4):
        minute = _int(minute_text, "Events")
        error = _int(error_text, "Events")
        if minute < 0 or error not in {0, 1} or not step.isalpha():
            raise CardError("Events need a plain step name, minute zero or above and error 0 or 1")
        events.append((step, minute, error))
    errors = sum(row[2] for row in events)
    err_pct = _pct(Decimal(errors), Decimal(len(events)))
    ttfi = max(row[1] for row in events) - min(row[1] for row in events)
    verdict = "DROP" if ttfi > limit + grace or err_pct > err_cap else "OK"
    return _head(pairs) + [
        ("steps", str(len(events))),
        ("errors", str(errors)),
        ("err_pct", _s(err_pct, 1)),
        ("ttfi_min", str(ttfi)),
        ("verdict", verdict),
    ]


def _solve_ttv(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    metric = _fields(_one(pairs, "Metric"), ";")
    _need(metric, ("cap", "p90", "min_n"))
    cap = _int(metric["cap"], "Metric")
    p90_cap = _int(metric["p90"], "Metric")
    min_n = _int(metric["min_n"], "Metric")
    if cap <= 0 or p90_cap <= 0 or min_n < 1:
        raise CardError("Metric needs positive cap and p90 and min_n one or above")
    values: list[int] = []
    for _uid, signup_text, aha_text in _recs(pairs, "Users", 3):
        signup = _int(signup_text, "Users")
        aha = _int(aha_text, "Users")
        if signup < 0 or aha < signup:
            raise CardError("Users need signup zero or above and aha at or after signup")
        values.append(aha - signup)
    ordered = sorted(values)

    def rank(pct: int) -> int:
        return ordered[(pct * len(ordered) + 99) // 100 - 1]

    capped = sum(1 for value in values if value > cap)
    base_p90 = rank(90)
    if len(values) < min_n:
        verdict = "THIN"
    else:
        verdict = "TIGHT" if base_p90 <= p90_cap else "SLOW"
    return _head(pairs) + [
        ("users", str(len(values))),
        ("ttv_p25", str(rank(25))),
        ("ttv_p50", str(rank(50))),
        ("ttv_p90", str(base_p90)),
        ("capped", str(capped)),
        ("verdict", verdict),
    ]


def _solve_ugc_expiry(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    window = _fields(_one(pairs, "Window"), ";")
    _need(window, ("days", "asof", "grace"))
    days = _int(window["days"], "Window")
    asof = _date(window["asof"], "Window")
    grace = _int(window["grace"], "Window")
    if days < 0 or grace < 0:
        raise CardError("Window needs days and grace zero or above")
    ledger: list[tuple[str, datetime.date, int]] = []
    for creator, expiry_text, live_text in _recs(pairs, "Ledger", 3):
        expiry = _date(expiry_text, "Ledger")
        live = _int(live_text, "Ledger")
        if live not in {0, 1}:
            raise CardError("Ledger live must be 0 or 1")
        ledger.append((creator, expiry, live))
    live_rows = [row for row in ledger if row[2]]
    takedown = sum(1 for _c, expiry, _l in live_rows if (expiry - asof).days <= days + grace)
    overdue = sum(1 for _c, expiry, _l in live_rows if (expiry - asof).days < 0)
    nxt = min((row[1] for row in live_rows), default=None)
    verdict = "ACT" if takedown else "FINE"
    return _head(pairs) + [
        ("assets", str(len(ledger))),
        ("takedown", str(takedown)),
        ("overdue", str(overdue)),
        ("next_expiry", nxt.isoformat() if nxt else "NONE"),
        ("verdict", verdict),
    ]


def _solve_ui_states(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    spec = _fields(_one(pairs, "States"), ";")
    _need(spec, ("need", "must", "depth"))
    need = _int(spec["need"], "Spec")
    must = spec["must"].lower()
    depth = _int(spec["depth"], "Spec")
    if not 1 <= need <= 5 or must not in STATES or depth < 1:
        raise CardError("Spec needs need 1 to 5, a must state and depth one or above")
    screens: list[tuple[str, list[str]]] = []
    for sid, packed in _recs(pairs, "Screens", 2):
        tokens = packed.split("-")
        if any(token not in STATES for token in tokens):
            raise CardError("Screens states must be empty loading error offline or permission")
        screens.append((sid, tokens))
    missing_total = sum(max(need - len(set(tokens)), 0) for _s, tokens in screens)
    must_missing = sum(1 for _s, tokens in screens if must not in tokens)
    dups = sum(len(tokens) - len(set(tokens)) for _s, tokens in screens)
    worst = sorted(screens, key=lambda row: (-(need - len(set(row[1]))), row[0]))[0][0]
    verdict = "FIX" if missing_total or must_missing or dups else "PASS"
    return _head(pairs) + [
        ("screens", str(len(screens))),
        ("missing_total", str(missing_total)),
        ("must_missing", str(must_missing)),
        ("dups", str(dups)),
        ("worst_screen", worst),
        ("verdict", verdict),
    ]


def _solve_unit_price(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Units"), ";")
    _need(rule, ("basis", "places", "cap"))
    basis = _int(rule["basis"], "Rule")
    places = _int(rule["places"], "Rule")
    cap = _dec(rule["cap"], "Rule")
    if basis <= 0 or not 0 <= places <= 4 or cap <= 0:
        raise CardError("Rule needs positive basis and cap and places 0 to 4")
    items: list[tuple[str, Decimal, str]] = []
    for sku, cents_text, qty_text, unit in _recs(pairs, "Items", 4):
        cents = _dec(cents_text, "Items")
        qty = _dec(qty_text, "Items")
        if unit not in {"g", "ml", "l", "ct"} or cents <= 0 or qty <= 0:
            raise CardError("Items need unit g, ml, l or ct and positive cents and qty")
        qty = qty * 1000 if unit == "l" else qty
        unit = "ml" if unit == "l" else unit
        items.append((sku, cents * Decimal(basis) / qty, unit))
    g_items = sum(1 for row in items if row[2] == "g")
    ml_items = sum(1 for row in items if row[2] == "ml")
    ct_items = sum(1 for row in items if row[2] == "ct")
    worst = sorted(items, key=lambda row: (-row[1], row[0]))[0]
    verdict = "HIGH" if worst[1] > cap else "NORMAL"
    return _head(pairs) + [
        ("items", str(len(items))),
        ("g_items", str(g_items)),
        ("ml_items", str(ml_items)),
        ("ct_items", str(ct_items)),
        ("worst_sku", worst[0]),
        ("worst_per100", _s(worst[1], places)),
        ("verdict", verdict),
    ]


def _upca_check(digits: str) -> int:
    total = sum(int(digit) * (3 if index % 2 == 0 else 1) for index, digit in enumerate(digits))
    return (10 - total % 10) % 10


def _expand_upce(code: str, ns: str) -> tuple[str, int]:
    body = code[1:7]
    last = body[5]
    if last in "012":
        stem = ns + body[0:2] + last + "0000" + body[2:5]
    elif last == "3":
        stem = ns + body[0:3] + "00000" + body[3:5]
    elif last == "4":
        stem = ns + body[0:4] + "00000" + body[4]
    else:
        stem = ns + body[0:5] + "0000" + last
    return stem + str(_upca_check(stem)), int(code[7])


def _solve_upce(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _fields(_one(pairs, "Barcode"), ";")
    _need(rule, ("ns", "check", "cap"))
    ns = rule["ns"]
    check_on = _int(rule["check"], "Rule")
    cap = _int(rule["cap"], "Rule")
    if ns not in {"0", "1"} or check_on not in {0, 1} or not 1 <= cap <= 9:
        raise CardError("Rule needs ns 0 or 1, check 0 or 1 and cap 1 to 9")
    codes: list[str] = []
    for _cid, code in _recs(pairs, "Codes", 2):
        if len(code) != 8 or not code.isdigit() or code[0] != ns:
            raise CardError("Codes need eight digits that start with the number system")
        codes.append(code)
    if len(codes) > cap:
        raise CardError("Codes must not exceed the cap")
    expanded = [_expand_upce(code, ns) for code in codes]
    check_fail = sum(1 for full, given in expanded if check_on and full[-1] != str(given))
    ordered = sorted(full for full, _given in expanded)
    verdict = "VALID" if check_fail == 0 else "FIX"
    return _head(pairs) + [
        ("codes", str(len(codes))),
        ("check_fail", str(check_fail)),
        ("first_upca", ordered[0]),
        ("last_upca", ordered[-1]),
        ("verdict", verdict),
    ]


def _solve_upsell(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _fields(_one(pairs, "Uplift"), ";")
    _need(rules, ("margin", "max", "scope"))
    margin = _dec(rules["margin"], "Rules")
    max_rules = _int(rules["max"], "Rules")
    scope = rules["scope"].lower()
    if not 0 <= margin < 100 or max_rules < 1 or not scope.isalpha():
        raise CardError("Rules needs margin 0 to 99, max one or above and a plain scope")
    pairs_rows: list[tuple[str, Decimal]] = []
    seen: set[str] = set()
    for combo, price_text, cost_text in _recs(pairs, "Pairs", 3):
        if combo.count(">") != 1 or combo in seen:
            raise CardError("Pairs need one A>B combo per row")
        seen.add(combo)
        price = _dec(price_text, "Pairs")
        cost = _dec(cost_text, "Pairs")
        if price <= 0 or cost < 0 or cost >= price:
            raise CardError("Pairs need price above cost and a positive price")
        pairs_rows.append((combo, _pct(price - cost, price)))
    if len(pairs_rows) > max_rules:
        raise CardError("Pairs must not exceed max")
    low = sum(1 for _c, pct in pairs_rows if pct < margin)
    reverse = sum(1 for combo, _p in pairs_rows if ">".join(reversed(combo.split(">"))) in seen) // 2
    avg = sum((pct for _c, pct in pairs_rows), Decimal(0)) / Decimal(len(pairs_rows))
    verdict = "FIX" if low or reverse else "OK"
    return _head(pairs) + [
        ("pairs", str(len(pairs_rows))),
        ("low_margin", str(low)),
        ("reverse_dup", str(reverse)),
        ("avg_margin", _s(avg, 2)),
        ("scope", scope),
        ("verdict", verdict),
    ]


def _solve_url_canon(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    canon = _fields(_one(pairs, "Canon"), ";")
    _need(canon, ("slash", "www", "case"))
    slash_rule = _int(canon["slash"], "Canon")
    www_rule = canon["www"].lower()
    case_rule = canon["case"].lower()
    if slash_rule not in {0, 1} or www_rule not in {"www", "apex"} or case_rule not in {"lower", "keep"}:
        raise CardError("Canon needs slash 0 or 1, www www or apex and case lower or keep")
    rows: list[tuple[str, str, str]] = []
    for uid, url in _recs(pairs, "Urls", 2):
        if not url.startswith("https://") or " " in url:
            raise CardError("Urls need https links without spaces")
        host, _, path = url[8:].partition("/")
        host, path = host.lower(), "/" + path
        rows.append((uid, host, path))
    slash_split = sum(1 for _u, _h, path in rows if len(path) > 1 and path.endswith("/"))
    www_split = sum(1 for _u, host, _p in rows if host.startswith("www."))
    case_split = sum(1 for _u, _h, path in rows if path.lower() != path)
    canon_set = set()
    for _u, host, path in rows:
        host = host[4:] if www_rule == "apex" and host.startswith("www.") else host
        path = path.lower() if case_rule == "lower" else path
        path = path.rstrip("/") if slash_rule == 0 else path
        canon_set.add(host + (path if path else "/"))
    verdict = "FIX" if slash_split or www_split or case_split else "CLEAN"
    return _head(pairs) + [
        ("urls", str(len(rows))),
        ("slash_split", str(slash_split)),
        ("www_split", str(www_split)),
        ("case_split", str(case_split)),
        ("unique_canon", str(len(canon_set))),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-ticket-sev-priority-score": _solve_sev_tier,
    "cx-ticket-transfer-pingpong": _solve_pingpong,
    "cx-tier-cap-upgrade-trigger": _solve_cap_upgrade,
    "cx-tier-feature-adoption-pct": _solve_feature_adoption,
    "cx-tier-gm-cac-payback-calc": _solve_cac_payback,
    "cx-tiered-promo-monotonic-check": _solve_promo_monotonic,
    "cx-tiktok-shop-feed-lint": _solve_tiktok_feed,
    "cx-title-persona-level-map": _solve_title_persona,
    "cx-tradein-grade-payout-calc": _solve_tradein,
    "cx-triage-sla-latency-audit": _solve_sla_latency,
    "cx-trial-extend-bill-date": _solve_bill_date,
    "cx-trial-promo-workspace-abuse": _solve_trial_abuse,
    "cx-ttfi-integration-drop-calc": _solve_ttfi,
    "cx-ttv-signup-to-aha-calc": _solve_ttv,
    "cx-ugc-rights-expiry-tracker": _solve_ugc_expiry,
    "cx-ui-state-matrix-prd-qa": _solve_ui_states,
    "cx-unit-price-per-pack-calc": _solve_unit_price,
    "cx-upc-e-expand-verify": _solve_upce,
    "cx-upsell-compat-rule-verify": _solve_upsell,
    "cx-url-slash-case-canon-audit": _solve_url_canon,
}

TOP_KEYS = {"task_id", "lines"}

GRADE_FIELDS = {
    "cx-ticket-sev-priority-score": ("entity", "date", "signals_hit", "seat_over", "score", "sev", "verdict"),
    "cx-ticket-transfer-pingpong": ("entity", "date", "tickets", "flagged", "worst_ticket", "hop_total", "max_hops", "returns", "verdict"),
    "cx-tier-cap-upgrade-trigger": ("entity", "date", "accounts", "qualifying", "converted", "cvr_pct", "avg_days", "verdict"),
    "cx-tier-feature-adoption-pct": ("entity", "date", "workspaces", "qualifying", "adopted", "adoption_pct", "over", "verdict"),
    "cx-tier-gm-cac-payback-calc": ("entity", "date", "arr_total", "blended_mo", "best_seg", "best_mo", "worst_seg", "worst_mo", "verdict"),
    "cx-tiered-promo-monotonic-check": ("entity", "date", "tiers", "disc_max", "mono_gaps", "margin_bad", "base", "verdict"),
    "cx-tiktok-shop-feed-lint": ("entity", "date", "products", "wh_bad", "chart_missing", "term_hits", "verdict"),
    "cx-title-persona-level-map": ("entity", "date", "contacts", "exec_count", "tech_count", "unmapped", "verdict"),
    "cx-tradein-grade-payout-calc": ("entity", "date", "devices", "grade", "payout_total", "best_dev", "worst_dev", "verdict"),
    "cx-triage-sla-latency-audit": ("entity", "date", "bugs", "breach", "worst_bug", "worst_hours", "sla_hours", "verdict"),
    "cx-trial-extend-bill-date": ("entity", "date", "trials", "approved", "rejected", "max_shift", "first_charge", "verdict"),
    "cx-trial-promo-workspace-abuse": ("entity", "date", "signups", "domains", "repeat_domain", "shared_card", "verdict"),
    "cx-ttfi-integration-drop-calc": ("entity", "date", "steps", "errors", "err_pct", "ttfi_min", "verdict"),
    "cx-ttv-signup-to-aha-calc": ("entity", "date", "users", "ttv_p25", "ttv_p50", "ttv_p90", "capped", "verdict"),
    "cx-ugc-rights-expiry-tracker": ("entity", "date", "assets", "takedown", "overdue", "next_expiry", "verdict"),
    "cx-ui-state-matrix-prd-qa": ("entity", "date", "screens", "missing_total", "must_missing", "dups", "worst_screen", "verdict"),
    "cx-unit-price-per-pack-calc": ("entity", "date", "items", "g_items", "ml_items", "ct_items", "worst_sku", "worst_per100", "verdict"),
    "cx-upc-e-expand-verify": ("entity", "date", "codes", "check_fail", "first_upca", "last_upca", "verdict"),
    "cx-upsell-compat-rule-verify": ("entity", "date", "pairs", "low_margin", "reverse_dup", "avg_margin", "scope", "verdict"),
    "cx-url-slash-case-canon-audit": ("entity", "date", "urls", "slash_split", "www_split", "case_split", "unique_canon", "verdict"),
}

ECHO = {
    "cx-ticket-sev-priority-score": ("entity", "date"),
    "cx-ticket-transfer-pingpong": ("entity", "date", "worst_ticket"),
    "cx-tier-cap-upgrade-trigger": ("entity", "date"),
    "cx-tier-feature-adoption-pct": ("entity", "date"),
    "cx-tier-gm-cac-payback-calc": ("entity", "date", "best_seg", "worst_seg"),
    "cx-tiered-promo-monotonic-check": ("entity", "date"),
    "cx-tiktok-shop-feed-lint": ("entity", "date"),
    "cx-title-persona-level-map": ("entity", "date"),
    "cx-tradein-grade-payout-calc": ("entity", "date", "best_dev", "worst_dev"),
    "cx-triage-sla-latency-audit": ("entity", "date", "worst_bug"),
    "cx-trial-extend-bill-date": ("entity", "date"),
    "cx-trial-promo-workspace-abuse": ("entity", "date"),
    "cx-ttfi-integration-drop-calc": ("entity", "date"),
    "cx-ttv-signup-to-aha-calc": ("entity", "date"),
    "cx-ugc-rights-expiry-tracker": ("entity", "date"),
    "cx-ui-state-matrix-prd-qa": ("entity", "date", "worst_screen"),
    "cx-unit-price-per-pack-calc": ("entity", "date", "worst_sku"),
    "cx-upc-e-expand-verify": ("entity", "date"),
    "cx-upsell-compat-rule-verify": ("entity", "date"),
    "cx-url-slash-case-canon-audit": ("entity", "date"),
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
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(raw_lines)), []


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


def _miss(got: _Card, exp: dict[str, str]) -> list[str] | None:
    fixes = _diff_fields(got, exp)
    return fixes or None


def _grade_sev(got: _Card, exp: dict[str, str]) -> list[str]:
    if _miss(got, exp):
        return _miss(got, exp)
    hits, score = _int_value(got, "signals_hit"), _int_value(got, "score")
    sev, seat = _value(got, "sev"), _value(got, "seat_over")
    if None in (hits, score) or hits < 1 or score < 0 or seat not in {"yes", "no"}:
        return ["FAIL: the signal count, score and seat flag must form a valid severity card."]
    mapped = "Sev1" if score >= 90 else "Sev2" if score >= 60 else "Sev3" if score >= 30 else "Sev4"
    if sev != mapped:
        return ["FAIL: the severity tier must follow the score bands 90, 60 and 30."]
    if (_value(got, "verdict") == "PAGE") != (sev in {"Sev1", "Sev2"}):
        return ["FAIL: the verdict must PAGE on Sev1 or Sev2 and QUEUE otherwise."]
    return []


def _grade_pingpong(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets, flagged = _int_value(got, "tickets"), _int_value(got, "flagged")
    total, high, returns = _int_value(got, "hop_total"), _int_value(got, "max_hops"), _int_value(got, "returns")
    if None in (tickets, flagged, total, high, returns) or tickets < 1 or not 0 <= flagged <= tickets:
        return ["FAIL: the ticket and flagged counts must be valid for this task."]
    if not 0 <= high <= total or not 0 <= returns <= total:
        return ["FAIL: the hop maximum and returns cannot exceed the hop total."]
    if (_value(got, "verdict") == "FLAG") != (flagged > 0):
        return ["FAIL: the verdict must be FLAG exactly when at least one ticket is flagged."]
    return []


def _grade_cap(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    accounts, qualifying = _int_value(got, "accounts"), _int_value(got, "qualifying")
    converted, cvr, days = _int_value(got, "converted"), _dec_value(got, "cvr_pct"), _dec_value(got, "avg_days")
    if None in (accounts, qualifying, converted, cvr, days):
        return ["FAIL: the account, conversion and rate values must be numbers."]
    if not 0 <= converted <= qualifying <= accounts or days < 0:
        return ["FAIL: converted must be at or below qualifying, which must be at or below accounts."]
    want = Decimal(0) if not qualifying else _q(_pct(Decimal(converted), Decimal(qualifying)), 1)
    if cvr != want:
        return ["FAIL: the conversion rate must equal 100 times converted over qualifying."]
    if (_value(got, "verdict") == "UPGRADE") != (converted > 0):
        return ["FAIL: the verdict must be UPGRADE exactly when a qualifying account converted."]
    return []


def _grade_adoption(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    total, qualifying = _int_value(got, "workspaces"), _int_value(got, "qualifying")
    adopted, over, pct = _int_value(got, "adopted"), _int_value(got, "over"), _dec_value(got, "adoption_pct")
    if None in (total, qualifying, adopted, over, pct):
        return ["FAIL: the workspace and adoption values must be numbers."]
    if not adopted <= qualifying <= total or over > qualifying:
        return ["FAIL: adopted and over-entitled workspaces cannot exceed the qualifying count."]
    want = Decimal(0) if not qualifying else _q(_pct(Decimal(adopted), Decimal(qualifying)), 1)
    if pct != want:
        return ["FAIL: the adoption percentage must equal 100 times adopted over qualifying."]
    if (_value(got, "verdict") == "MEETS") != (pct >= 75):
        return ["FAIL: the verdict must be MEETS at 75 percent adoption or above and GAP below."]
    return []


def _grade_cac(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    total, blended = _dec_value(got, "arr_total"), _dec_value(got, "blended_mo")
    if None in (total, blended) or total <= 0 or blended <= 0:
        return ["FAIL: the ARR total and blended payback must be positive numbers."]
    best_mo = _dec_value(got, "best_mo")
    worst_mo = _dec_value(got, "worst_mo")
    if None in (best_mo, worst_mo) or not 0 < best_mo <= worst_mo:
        return ["FAIL: the best payback months must be positive and not above the worst."]
    if _value(got, "verdict") not in {"WITHIN", "OVER"}:
        return ["FAIL: the verdict must be WITHIN or OVER."]
    return []


def _grade_promo(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tiers, disc = _int_value(got, "tiers"), _dec_value(got, "disc_max")
    gaps, margin_bad = _int_value(got, "mono_gaps"), _int_value(got, "margin_bad")
    if None in (tiers, disc, gaps, margin_bad) or tiers < 2:
        return ["FAIL: the tier count and discount values must be valid numbers."]
    if not 0 <= disc < 100 or not 0 <= gaps < tiers or not 0 <= margin_bad <= tiers:
        return ["FAIL: the maximum discount must sit below 100 and the counts within the tier count."]
    if (_value(got, "verdict") == "FIX") != (gaps > 0 or margin_bad > 0):
        return ["FAIL: the verdict must be FIX exactly when a gap or a thin-margin tier exists."]
    return []


def _grade_tiktok(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    products = _int_value(got, "products")
    wh_bad, chart, terms = _int_value(got, "wh_bad"), _int_value(got, "chart_missing"), _int_value(got, "term_hits")
    if None in (products, wh_bad, chart, terms) or products < 1:
        return ["FAIL: the product count and defect counts must be valid numbers."]
    if max(wh_bad, chart, terms) > products:
        return ["FAIL: no defect count can exceed the product count."]
    verdict = _value(got, "verdict")
    if wh_bad + chart > 0 and verdict != "FIX":
        return ["FAIL: a bad warehouse id or a missing size chart must fail the feed."]
    if wh_bad + chart + terms == 0 and verdict != "PASS":
        return ["FAIL: a clean feed must pass when no restricted term is over the cap."]
    if verdict not in {"PASS", "FIX"}:
        return ["FAIL: the verdict must be PASS or FIX."]
    return []


def _grade_title(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    contacts = _int_value(got, "contacts")
    execs, techs, unmapped = (_int_value(got, key) for key in ("exec_count", "tech_count", "unmapped"))
    if None in (contacts, execs, techs, unmapped) or contacts < 1:
        return ["FAIL: the contact and classification counts must be valid numbers."]
    if max(execs, techs, unmapped) > contacts:
        return ["FAIL: no classification count can exceed the contact count."]
    if (_value(got, "verdict") == "MAPPED") != (unmapped == 0):
        return ["FAIL: the verdict must be MAPPED exactly when no title is unmapped."]
    return []


def _grade_tradein(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    devices, total = _int_value(got, "devices"), _int_value(got, "payout_total")
    grade = _value(got, "grade")
    if None in (devices, total) or devices < 1 or total < 0 or grade not in {"A", "B", "C"}:
        return ["FAIL: the device count, payout total and grade must form a valid quote."]
    if _value(got, "verdict") not in {"FLOOR", "PASS"}:
        return ["FAIL: the verdict must be FLOOR or PASS."]
    return []


def _grade_sla(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    bugs, breach = _int_value(got, "bugs"), _int_value(got, "breach")
    worst, sla = _dec_value(got, "worst_hours"), _dec_value(got, "sla_hours")
    if None in (bugs, breach, worst, sla) or bugs < 1 or sla <= 0 or worst < 0:
        return ["FAIL: the ticket count and latency values must be valid numbers."]
    if breach > bugs:
        return ["FAIL: the breach count cannot exceed the ticket count."]
    if (_value(got, "verdict") == "BREACH") != (breach > 0):
        return ["FAIL: the verdict must be BREACH exactly when a ticket missed the SLA."]
    return []


def _grade_bill(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    trials, approved, rejected = (_int_value(got, key) for key in ("trials", "approved", "rejected"))
    shift = _int_value(got, "max_shift")
    if None in (trials, approved, rejected, shift) or trials < 1:
        return ["FAIL: the trial counts must be valid numbers."]
    if approved + rejected != trials or not 0 <= shift:
        return ["FAIL: approved plus rejected must equal the trial count and the shift cannot be negative."]
    try:
        _date(_value(got, "first_charge") or "", "first_charge")
    except CardError:
        return ["FAIL: the first charge date must be an ISO date."]
    if (_value(got, "verdict") == "SET") != (approved > 0):
        return ["FAIL: the verdict must be SET exactly when an extension is approved."]
    return []


def _grade_abuse(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    signups, domains = _int_value(got, "signups"), _int_value(got, "domains")
    repeat, shared = _int_value(got, "repeat_domain"), _int_value(got, "shared_card")
    if None in (signups, domains, repeat, shared) or signups < 1:
        return ["FAIL: the signup and abuse counts must be valid numbers."]
    if not repeat <= domains <= signups or not shared <= signups:
        return ["FAIL: the domain counts must sit within the signup count."]
    if (_value(got, "verdict") == "ABUSE") != (repeat + shared > 0):
        return ["FAIL: the verdict must be ABUSE exactly when a repeat domain or shared card exists."]
    return []


def _grade_ttfi(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    steps, errors = _int_value(got, "steps"), _int_value(got, "errors")
    pct, ttfi = _dec_value(got, "err_pct"), _int_value(got, "ttfi_min")
    if None in (steps, errors, pct, ttfi) or steps < 2 or not 0 <= errors <= steps or ttfi < 0:
        return ["FAIL: the step, error and minute values must be valid numbers."]
    want = _q(_pct(Decimal(errors), Decimal(steps)), 1)
    if pct != want:
        return ["FAIL: the error rate must equal 100 times errors over steps."]
    if _value(got, "verdict") not in {"DROP", "OK"}:
        return ["FAIL: the verdict must be DROP or OK."]
    return []


def _grade_ttv(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    users = _int_value(got, "users")
    p25, p50, p90 = (_int_value(got, key) for key in ("ttv_p25", "ttv_p50", "ttv_p90"))
    capped = _int_value(got, "capped")
    if None in (users, p25, p50, p90, capped) or users < 1:
        return ["FAIL: the user count and percentile values must be valid numbers."]
    if not 0 <= p25 <= p50 <= p90 or not 0 <= capped <= users:
        return ["FAIL: the percentiles must rise from p25 to p90 and capped cannot exceed users."]
    if _value(got, "verdict") not in {"TIGHT", "SLOW", "THIN"}:
        return ["FAIL: the verdict must be TIGHT, SLOW or THIN."]
    return []


def _grade_ugc(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    assets, takedown = _int_value(got, "assets"), _int_value(got, "takedown")
    overdue = _int_value(got, "overdue")
    if None in (assets, takedown, overdue) or assets < 1:
        return ["FAIL: the asset and takedown counts must be valid numbers."]
    if not 0 <= overdue <= takedown <= assets:
        return ["FAIL: overdue cannot exceed takedown and takedown cannot exceed assets."]
    value = _value(got, "next_expiry") or ""
    if value != "NONE":
        try:
            _date(value, "next_expiry")
        except CardError:
            return ["FAIL: the next expiry must be an ISO date or NONE."]
    if (_value(got, "verdict") == "ACT") != (takedown > 0):
        return ["FAIL: the verdict must be ACT exactly when an asset needs takedown."]
    return []


def _grade_ui(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    screens = _int_value(got, "screens")
    missing, must_missing = _int_value(got, "missing_total"), _int_value(got, "must_missing")
    dups = _int_value(got, "dups")
    if None in (screens, missing, must_missing, dups) or screens < 1:
        return ["FAIL: the screen and gap counts must be valid numbers."]
    if not 0 <= must_missing <= screens or not 0 <= missing <= screens * 5 or dups < 0:
        return ["FAIL: the missing and duplicate counts must sit within the screen count."]
    if (_value(got, "verdict") == "PASS") != (missing + must_missing + dups == 0):
        return ["FAIL: the verdict must be PASS exactly when no state gap remains."]
    return []


def _grade_unit(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    items = _int_value(got, "items")
    grams, mls, counts = (_int_value(got, key) for key in ("g_items", "ml_items", "ct_items"))
    worst = _dec_value(got, "worst_per100")
    if None in (items, grams, mls, counts, worst) or items < 1:
        return ["FAIL: the item and unit counts must be valid numbers."]
    if grams + mls + counts != items:
        return ["FAIL: the unit counts must add up to the item count."]
    if worst <= 0:
        return ["FAIL: the worst unit price must be positive."]
    if _value(got, "verdict") not in {"HIGH", "NORMAL"}:
        return ["FAIL: the verdict must be HIGH or NORMAL."]
    return []


def _grade_upce(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    codes, fails = _int_value(got, "codes"), _int_value(got, "check_fail")
    first, last = (_value(got, key) or "" for key in ("first_upca", "last_upca"))
    if None in (codes, fails) or codes < 1 or not 0 <= fails <= codes:
        return ["FAIL: the code and check-failure counts must be valid numbers."]
    for value in (first, last):
        if len(value) != 12 or not value.isdigit():
            return ["FAIL: each expanded barcode must hold twelve digits."]
    if first > last:
        return ["FAIL: the first barcode cannot sit above the last."]
    if (_value(got, "verdict") == "VALID") != (fails == 0):
        return ["FAIL: the verdict must be VALID exactly when every check digit agrees."]
    return []


def _grade_upsell(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    pairs, low, reverse = (_int_value(got, key) for key in ("pairs", "low_margin", "reverse_dup"))
    avg = _dec_value(got, "avg_margin")
    scope = _value(got, "scope") or ""
    if None in (pairs, low, reverse, avg) or pairs < 1 or not scope:
        return ["FAIL: the pair and margin values must be valid."]
    if not 0 <= low <= pairs or not 0 <= reverse * 2 <= pairs:
        return ["FAIL: the low-margin and reverse counts must sit within the pair count."]
    if not 0 <= avg < 100:
        return ["FAIL: the average margin must sit between 0 and 100 percent."]
    if (_value(got, "verdict") == "FIX") != (low + reverse > 0):
        return ["FAIL: the verdict must be FIX exactly when a thin margin or a reverse pair exists."]
    return []


def _grade_url(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    urls = _int_value(got, "urls")
    slash, www, case = (_int_value(got, key) for key in ("slash_split", "www_split", "case_split"))
    unique = _int_value(got, "unique_canon")
    if None in (urls, slash, www, case, unique) or urls < 1:
        return ["FAIL: the URL and split counts must be valid numbers."]
    if max(slash, www, case) > urls or not 1 <= unique <= urls:
        return ["FAIL: no split count can exceed the URL count and one canonical form must survive."]
    if (_value(got, "verdict") == "CLEAN") != (slash + www + case == 0):
        return ["FAIL: the verdict must be CLEAN exactly when no split is found."]
    return []


GRADERS = {
    "cx-ticket-sev-priority-score": _grade_sev,
    "cx-ticket-transfer-pingpong": _grade_pingpong,
    "cx-tier-cap-upgrade-trigger": _grade_cap,
    "cx-tier-feature-adoption-pct": _grade_adoption,
    "cx-tier-gm-cac-payback-calc": _grade_cac,
    "cx-tiered-promo-monotonic-check": _grade_promo,
    "cx-tiktok-shop-feed-lint": _grade_tiktok,
    "cx-title-persona-level-map": _grade_title,
    "cx-tradein-grade-payout-calc": _grade_tradein,
    "cx-triage-sla-latency-audit": _grade_sla,
    "cx-trial-extend-bill-date": _grade_bill,
    "cx-trial-promo-workspace-abuse": _grade_abuse,
    "cx-ttfi-integration-drop-calc": _grade_ttfi,
    "cx-ttv-signup-to-aha-calc": _grade_ttv,
    "cx-ugc-rights-expiry-tracker": _grade_ugc,
    "cx-ui-state-matrix-prd-qa": _grade_ui,
    "cx-unit-price-per-pack-calc": _grade_unit,
    "cx-upc-e-expand-verify": _grade_upce,
    "cx-upsell-compat-rule-verify": _grade_upsell,
    "cx-url-slash-case-canon-audit": _grade_url,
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
