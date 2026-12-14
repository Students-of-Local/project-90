#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-internal-301-href-rewrite skill.

Layer 1 (`runtime`) reads only the case input and the candidate card. It proves
the card holds exactly task_id and lines, reparses the brief rows with a
tolerant parser, rejects a key set that belongs to another task, recomputes the
answer with an independent solver copy, and compares every row. Entity and date
rows must copy the brief text case for case, and every listed id must appear
verbatim in the brief, so a copy slip fails on the first attempt. Diagnostics
name a rule or a row label and never a computed answer.

Layer 2 (`grade`) runs Layer 1, requires the card task_id to match the expected
task, compares every expected row, and dispatches on task_id to twenty graders
that prove the domain tie-outs (sums, counts, class conservation, verdicts).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "cx-internal-301-href-rewrite",
    "cx-internal-link-depth-audit",
    "cx-internal-tool-roi-tie",
    "cx-intl-rep-fx-comm-tieout",
    "cx-intl-switcher-crawl-audit",
    "cx-inventory-doh-writedown-calc",
    "cx-ip-warmup-30pct-cap-check",
    "cx-isbn10-to-isbn13-convert",
    "cx-issue-cycle-lead-time-pct",
    "cx-issue-dup-cluster-map",
    "cx-jira-linear-status-sync",
    "cx-jira-zendesk-status-map-qa",
    "cx-jsonld-article-schema-lint",
    "cx-jsonld-breadcrumb-seq-lint",
    "cx-jsonld-faq-dom-parity",
    "cx-jsonld-localbiz-nap-lint",
    "cx-jsonld-product-offer-lint",
    "cx-jsonld-videoobject-lint",
    "cx-kanban-wip-limit-audit",
    "cx-kano-survey-matrix-class",
)

REQUIRED = {
    "cx-internal-301-href-rewrite": ("Entity", "Date", "Redirects", "Crawlrows"),
    "cx-internal-link-depth-audit": ("Entity", "Date", "Depth", "Edgerows"),
    "cx-internal-tool-roi-tie": ("Entity", "Date", "Telemetry", "Roirows"),
    "cx-intl-rep-fx-comm-tieout": ("Entity", "Date", "Fxrule", "Dealrows"),
    "cx-intl-switcher-crawl-audit": ("Entity", "Date", "Crawl", "Switchrows"),
    "cx-inventory-doh-writedown-calc": ("Entity", "Date", "Downtier", "Stockrows"),
    "cx-ip-warmup-30pct-cap-check": ("Entity", "Date", "Warmup", "Volrows"),
    "cx-isbn10-to-isbn13-convert": ("Entity", "Date", "Isbnrule", "Isbnrows"),
    "cx-issue-cycle-lead-time-pct": ("Entity", "Date", "Metric", "Issuerows"),
    "cx-issue-dup-cluster-map": ("Entity", "Date", "Duprule", "Ticketrows"),
    "cx-jira-linear-status-sync": ("Entity", "Date", "Syncmap", "Pairrows"),
    "cx-jira-zendesk-status-map-qa": ("Entity", "Date", "Driftrule", "Zdrows"),
    "cx-jsonld-article-schema-lint": ("Entity", "Date", "Article", "Articlerows"),
    "cx-jsonld-breadcrumb-seq-lint": ("Entity", "Date", "Bread", "Crumbrows"),
    "cx-jsonld-faq-dom-parity": ("Entity", "Date", "Faq", "Faqrows"),
    "cx-jsonld-localbiz-nap-lint": ("Entity", "Date", "Nap", "Storerows"),
    "cx-jsonld-product-offer-lint": ("Entity", "Date", "Offer", "Skurows"),
    "cx-jsonld-videoobject-lint": ("Entity", "Date", "Video", "Videorows"),
    "cx-kanban-wip-limit-audit": ("Entity", "Date", "Wip", "Cardrows"),
    "cx-kano-survey-matrix-class": ("Entity", "Date", "Kano", "Kanoanswers"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*+][ ]+")
SKIP_LABELS = {"task", "task id", "task_id"}
JIRA_STATUS = {"To Do": "Backlog", "In Progress": "In Progress", "In Review": "In Review", "Done": "Done"}
JIRA_PRIORITY = {"P0": "Urgent", "P1": "High", "P2": "Medium", "P3": "Low"}
ZD_MAP = {"To Do": "Open", "In Progress": "Open", "Done": "Solved"}
LINEAR_STATUS = {"Backlog", "In Progress", "In Review", "Done"}
LINEAR_PRIORITY = {"Urgent", "High", "Medium", "Low"}
ZD_STATUS = {"Open", "Pending", "On-hold", "Solved"}
AVAILABILITY = {"InStock", "OutOfStock", "PreOrder", "BackOrder"}
KANO_FU = ("like", "expect", "neutral", "tolerate", "dislike")
KANO = {
    ("like", "like"): "Q", ("like", "expect"): "A", ("like", "neutral"): "A", ("like", "tolerate"): "A",
    ("like", "dislike"): "O",
    ("expect", "like"): "R", ("expect", "expect"): "Q", ("expect", "neutral"): "I", ("expect", "tolerate"): "I",
    ("expect", "dislike"): "M",
    ("neutral", "like"): "R", ("neutral", "expect"): "I", ("neutral", "neutral"): "Q", ("neutral", "tolerate"): "I",
    ("neutral", "dislike"): "M",
    ("tolerate", "like"): "R", ("tolerate", "expect"): "I", ("tolerate", "neutral"): "I",
    ("tolerate", "tolerate"): "Q", ("tolerate", "dislike"): "M",
    ("dislike", "like"): "R", ("dislike", "expect"): "R", ("dislike", "neutral"): "R",
    ("dislike", "tolerate"): "R", ("dislike", "dislike"): "Q",
}
PHONE_RE = re.compile(r"^\+\d{8,15}$")
HOURS_RE = re.compile(r"^(MO|TU|WE|TH|FR|SA|SU)-(MO|TU|WE|TH|FR|SA|SU)(\d{2})-(\d{2})$")
WEEKDAY = {"MO": 1, "TU": 2, "WE": 3, "TH": 4, "FR": 5, "SA": 6, "SU": 7}
DURATION_RE = re.compile(r"^PT(?:(\d+)M)?(?:(\d+)S)?$")
UPLOAD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})$")


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(str(text).strip())
    except ValueError as exc:
        raise CardError(f"{label} must be an integer") from exc


def _date(text: str, label: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(str(text).strip())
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


def _yes(text: str, label: str) -> bool:
    lowered = str(text).strip().lower()
    if lowered not in ("yes", "no"):
        raise CardError(f"{label} must be yes or no")
    return lowered == "yes"


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _key_value(text: str):
    entry = BULLET_RE.sub("", text.strip())
    match = LINE_RE.match(entry) or EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    if _norm(label) in SKIP_LABELS:
        return None
    return label, match.group(2).strip()


def _parse_lines(lines):
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise CardError("lines must be an array of strings")
    pairs = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        parsed = _key_value(raw)
        if parsed is None or not parsed[1]:
            continue
        label, value = parsed
        if _norm(label) == "entity" and "|" in value:
            head, tail = value.split("|", 1)
            pairs.append(("Entity", head.strip()))
            extra = _key_value(tail.strip())
            if extra is not None:
                pairs.append(extra)
            continue
        pairs.append((label, value))
    if not pairs:
        raise CardError("the card has no KEY: value row")
    return pairs


def _one(pairs, label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _records(pairs, label: str) -> list:
    want = _norm(label)
    out = []
    for value in [value for name, value in pairs if _norm(name) == want]:
        for part in value.split(";"):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _settings(text: str) -> dict:
    out = {}
    for token in str(text).split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise CardError("a setting must hold key=value")
        key, value = token.split("=", 1)
        key = key.strip().lower()
        if not key or key in out:
            raise CardError("a setting row repeats a key")
        out[key] = value.strip()
    return out


def _need(settings: dict, keys) -> None:
    for key in keys:
        if key not in settings or settings[key] == "":
            raise CardError(f"a setting needs a {key} value")


def _split_pipe(text: str, width: int, label: str) -> list:
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != width:
        raise CardError(f"{label} must hold {width} pipe fields")
    return parts


def _signature_of(pairs) -> frozenset:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("the brief keys do not match the task_id, copy every brief key")


def _entity_date(pairs):
    entity = _one(pairs, "Entity")
    stamp = _date(_one(pairs, "Date"), "Date")
    return entity, stamp


def _joined(values) -> str:
    return " ".join(values) if values else "NONE"


def _sorted_int(text: str) -> int:
    match = re.search(r"(\d+)$", text)
    return int(match.group(1)) if match else 10 ** 9


# 1 internal anchor redirect rewrite map


def _solve_href_rewrite(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Redirects"))
    _need(rule, ("hop_max", "min_hits"))
    hop_max = _int(rule["hop_max"], "hop_max")
    min_hits = _int(rule["min_hits"], "min_hits")
    if hop_max < 0 or min_hits < 0:
        raise CardError("hop_max and min_hits must be zero or above")
    rows = _records(pairs, "Crawlrows")
    if not rows:
        raise CardError("Crawlrows must hold at least one record")
    edges = {}
    for record in rows:
        src, dst, status_text, hits_text = _split_pipe(record, 4, "Crawlrows")
        if status_text not in ("200", "301", "302"):
            raise CardError("Crawlrows status must be 200, 301 or 302")
        hits = _int(hits_text, "Crawlrows hits")
        if hits < 0:
            raise CardError("Crawlrows hits must be zero or above")
        if src in edges:
            raise CardError("Crawlrows repeats a source href")
        edges[src] = (dst, status_text, hits)
    redirects = [src for src, (_, status, _) in edges.items() if status != "200"]
    considered = [src for src in redirects if edges[src][2] >= min_hits]
    rewrites = []
    dead = 0
    loops = 0
    deep = 0
    for src in considered:
        node = src
        seen = {src}
        hops = 0
        fault = None
        terminal = None
        while True:
            if node not in edges:
                fault = "dead"
                break
            dst, status, _ = edges[node]
            if status == "200":
                terminal = dst
                break
            hops += 1
            if hops > hop_max:
                fault = "deep"
                break
            if dst in seen:
                fault = "loop"
                break
            seen.add(dst)
            node = dst
        if fault == "dead":
            dead += 1
        elif fault == "loop":
            loops += 1
        elif fault == "deep":
            deep += 1
        else:
            rewrites.append(f"{src}>{terminal}")
    verdict = "PASS" if dead == 0 and loops == 0 and deep == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("crawl_edges", str(len(rows))),
        ("redirects", str(len(redirects))),
        ("rewrite_pairs", str(len(rewrites))),
        ("dead", str(dead)),
        ("loops", str(loops)),
        ("deep", str(deep)),
        ("rewrites", _joined(rewrites)),
        ("verdict", verdict),
    ]


# 2 internal link click depth audit


def _solve_depth_audit(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Depth"))
    _need(rule, ("home", "cap", "priority"))
    home = rule["home"]
    cap = _int(rule["cap"], "cap")
    if cap < 0 or not home.startswith("/"):
        raise CardError("cap must be zero or above and home must be a path")
    priority = [part.strip() for part in rule["priority"].split(",") if part.strip()]
    if not priority:
        raise CardError("priority must name at least one page")
    rows = _records(pairs, "Edgerows")
    if not rows:
        raise CardError("Edgerows must hold at least one record")
    adjacency = {}
    nodes = {home}
    for record in rows:
        src, dst = _split_pipe(record, 2, "Edgerows")
        adjacency.setdefault(src, []).append(dst)
        nodes.add(src)
        nodes.add(dst)
    depth = {home: 0}
    frontier = [home]
    while frontier:
        nxt = []
        for node in frontier:
            for dst in adjacency.get(node, ()):
                if dst not in depth:
                    depth[dst] = depth[node] + 1
                    nxt.append(dst)
        frontier = nxt
    unreachable = sorted(nodes - set(depth))
    deep = sorted(page for page, level in depth.items() if level > cap)
    priority_deep = sorted(page for page in priority if page not in depth or depth[page] > cap)
    verdict = "PASS" if not priority_deep else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("pages", str(len(nodes))),
        ("reachable", str(len(depth))),
        ("unreachable", str(len(unreachable))),
        ("max_depth", str(max(depth.values()))),
        ("deep", str(len(deep))),
        ("deep_pages", _joined(deep)),
        ("priority_deep", _joined(priority_deep)),
        ("verdict", verdict),
    ]


# 3 internal platform tool ROI tie


def _solve_tool_roi(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Telemetry"))
    _need(rule, ("labor_cents_hr", "weeks", "cost_month_cents"))
    rate = _int(rule["labor_cents_hr"], "labor_cents_hr")
    weeks = _dec(rule["weeks"], "weeks")
    cost = _int(rule["cost_month_cents"], "cost_month_cents")
    if rate <= 0 or weeks <= 0 or cost < 0:
        raise CardError("rate and weeks must be positive and cost zero or above")
    rows = _records(pairs, "Roirows")
    if not rows:
        raise CardError("Roirows must hold at least one record")
    runs_week = 0
    saved_week = 0
    for record in rows:
        task, runs_text, base_text, new_text = _split_pipe(record, 4, "Roirows")
        runs = _int(runs_text, "runs_week")
        base = _int(base_text, "baseline_min")
        new = _int(new_text, "new_min")
        if runs < 0 or base < 0 or new < 0 or new > base:
            raise CardError("roi minutes must be zero or above and new minutes must not exceed baseline")
        runs_week += runs
        saved_week += runs * (base - new)
    monthly_min = Decimal(saved_week) * weeks
    hours = monthly_min / Decimal(60)
    savings = monthly_min / Decimal(60) * Decimal(rate)
    net = _q(savings, 0) - cost
    verdict = "PASS" if net >= 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tasks", str(len(rows))),
        ("runs_week", str(runs_week)),
        ("saved_min_week", str(saved_week)),
        ("saved_hours_month", _s(hours, 2)),
        ("labor_savings_cents", _cents(savings)),
        ("cost_cents", str(cost)),
        ("net_cents", str(int(net))),
        ("verdict", verdict),
    ]


# 4 international rep FX commission and quota tie-out


def _solve_fx_comm(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Fxrule"))
    _need(rule, ("comm_pct", "quota_usd"))
    pct = _int(rule["comm_pct"], "comm_pct")
    quota = _int(rule["quota_usd"], "quota_usd")
    if not 0 <= pct <= 100 or quota < 0:
        raise CardError("comm_pct must be 0 to 100 and quota_usd zero or above")
    rows = _records(pairs, "Dealrows")
    if not rows:
        raise CardError("Dealrows must hold at least one record")
    credit = Decimal(0)
    comm_usd = Decimal(0)
    local = {}
    conservative = True
    for record in rows:
        rep, ccy, acv_text, budget_text, payroll_text = _split_pipe(record, 5, "Dealrows")
        if ccy not in ("EUR", "GBP", "AUD"):
            raise CardError("Dealrows currency must be EUR, GBP or AUD")
        acv = _int(acv_text, "acv")
        budget = _dec(budget_text, "budget_fx")
        payroll = _dec(payroll_text, "payroll_fx")
        if acv <= 0 or budget <= 0 or payroll <= 0:
            raise CardError("deal acv and both FX rates must be positive")
        if payroll < budget:
            conservative = False
        credit += Decimal(acv) * budget
        comm_local = Decimal(acv) * Decimal(pct) / Decimal(100)
        comm_usd += comm_local * payroll
        local[ccy] = local.get(ccy, Decimal(0)) + comm_local
    gap = credit - Decimal(quota)
    verdict = "PASS" if conservative and gap >= 0 else "FAIL"
    parts = " ".join(f"{ccy}:{_s(local[ccy], 2)}" for ccy in sorted(local))
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("deals", str(len(rows))),
        ("quota_credit_usd", _s(credit, 2)),
        ("quota_gap_usd", _s(gap, 2)),
        ("comm_usd", _s(comm_usd, 2)),
        ("comm_local", parts),
        ("verdict", verdict),
    ]


# 5 country switcher crawl audit


def _solve_switcher(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Crawl"))
    _need(rule, ("bot_geo", "https_only"))
    bot_geo = rule["bot_geo"].upper()
    https_only = _yes(rule["https_only"], "https_only")
    if len(bot_geo) != 2 or not bot_geo.isalpha():
        raise CardError("bot_geo must hold a two letter country code")
    rows = _records(pairs, "Switchrows")
    if not rows:
        raise CardError("Switchrows must hold at least one record")
    crawlable = 0
    js_only = 0
    geo302 = 0
    us_geo302 = 0
    https_bad = 0
    for record in rows:
        label, kind, target, geo_text = _split_pipe(record, 4, "Switchrows")
        if len(label) != 2 or not label.isupper():
            raise CardError("Switchrows label must hold a two letter upper country code")
        if kind not in ("a", "js"):
            raise CardError("Switchrows kind must be a or js")
        geo = _yes(geo_text, "geo302")
        if kind == "a":
            crawlable += 1
            if https_only and target.startswith("http://"):
                https_bad += 1
        else:
            js_only += 1
        if geo:
            geo302 += 1
            if label == bot_geo:
                us_geo302 += 1
    verdict = "PASS" if js_only == 0 and us_geo302 == 0 and https_bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("selectors", str(len(rows))),
        ("crawlable", str(crawlable)),
        ("js_only", str(js_only)),
        ("geo302", str(geo302)),
        ("us_geo302", str(us_geo302)),
        ("https_bad", str(https_bad)),
        ("verdict", verdict),
    ]


# 6 inventory days on hand and write-down reserve


def _solve_doh(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Downtier"))
    _need(rule, ("t1", "t2", "t3"))
    t1 = _int(rule["t1"], "t1")
    t2 = _int(rule["t2"], "t2")
    t3 = _int(rule["t3"], "t3")
    if not 0 <= t1 <= t2 <= t3 <= 100:
        raise CardError("downtier percentages must increase from 0 to 100")
    rows = _records(pairs, "Stockrows")
    if not rows:
        raise CardError("Stockrows must hold at least one record")
    dohs = []
    counts = {"t1": 0, "t2": 0, "t3": 0}
    reserve = Decimal(0)
    for record in rows:
        sku, on_hand_text, cost_text, units_text = _split_pipe(record, 4, "Stockrows")
        on_hand = _int(on_hand_text, "on_hand")
        cost = _int(cost_text, "cost_cents")
        units = _int(units_text, "units_90d")
        if on_hand < 0 or cost < 0 or units <= 0:
            raise CardError("on_hand and cost must be zero or above with positive 90 day units")
        doh = Decimal(on_hand) * Decimal(90) / Decimal(units)
        dohs.append(f"{sku}:{_s(doh, 2)}")
        if doh >= Decimal(730):
            pct, key = t3, "t3"
        elif doh >= Decimal(365):
            pct, key = t2, "t2"
        elif doh >= Decimal(180):
            pct, key = t1, "t1"
        else:
            pct, key = 0, None
        if key is not None:
            counts[key] += 1
        reserve += Decimal(on_hand) * Decimal(cost) * Decimal(pct) / Decimal(100)
    verdict = "WRITE_DOWN" if reserve > 0 else "CLEAN"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("skus", str(len(rows))),
        ("dohs", _joined(dohs)),
        ("tier1", str(counts["t1"])),
        ("tier2", str(counts["t2"])),
        ("tier3", str(counts["t3"])),
        ("reserve_cents", _cents(reserve)),
        ("verdict", verdict),
    ]


# 7 sending IP daily warmup volume cap


def _solve_warmup(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Warmup"))
    _need(rule, ("max_growth", "day1_max"))
    cap = _int(rule["max_growth"], "max_growth")
    day1_max = _int(rule["day1_max"], "day1_max")
    if cap < 0 or day1_max <= 0:
        raise CardError("max_growth must be zero or above and day1_max positive")
    rows = _records(pairs, "Volrows")
    if len(rows) < 2:
        raise CardError("Volrows must hold at least two days")
    days = []
    volumes = []
    for record in rows:
        day_text, volume_text = _split_pipe(record, 2, "Volrows")
        day = _int(day_text, "day")
        volume = _int(volume_text, "volume")
        if day <= 0 or volume <= 0 or (days and day <= days[-1]):
            raise CardError("days must increase and volumes must be positive")
        days.append(day)
        volumes.append(volume)
    growths = [(Decimal(volumes[i] - volumes[i - 1]) * Decimal(100) / Decimal(volumes[i - 1]))
               for i in range(1, len(volumes))]
    max_growth = max(growths)
    breach_days = [str(days[i + 1]) for i, growth in enumerate(growths) if growth > cap]
    day1_over = volumes[0] > day1_max
    verdict = "PASS" if not breach_days and not day1_over else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("days", str(len(rows))),
        ("day1", str(volumes[0])),
        ("max_growth_pct", _s(max_growth, 2)),
        ("breaches", str(len(breach_days))),
        ("breach_days", _joined(breach_days)),
        ("day1_over", "yes" if day1_over else "no"),
        ("verdict", verdict),
    ]


# 8 ISBN-10 to ISBN-13 conversion


def _isbn10_ok(code: str, allow_x: bool) -> bool:
    if len(code) != 10:
        return False
    if not code[:9].isdigit():
        return False
    last = code[9]
    if last == "X":
        if not allow_x:
            return False
        check = 10
    elif last.isdigit():
        check = int(last)
    else:
        return False
    total = sum((10 - index) * int(digit) for index, digit in enumerate(code[:9])) + check
    return total % 11 == 0


def _isbn13_make(first12: str) -> str:
    total = sum(int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(first12))
    return first12 + str((10 - total % 10) % 10)


def _solve_isbn(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Isbnrule"))
    _need(rule, ("prefix", "allow_x"))
    prefix = rule["prefix"]
    if prefix not in ("978", "979"):
        raise CardError("prefix must be 978 or 979")
    allow_x = _yes(rule["allow_x"], "allow_x")
    rows = _records(pairs, "Isbnrows")
    if not rows:
        raise CardError("Isbnrows must hold at least one record")
    valid = 0
    invalid = []
    converted = []
    for record in rows:
        code = record.replace("-", "").replace(" ", "").upper()
        if _isbn10_ok(code, allow_x):
            valid += 1
            converted.append(f"{code}>{_isbn13_make(prefix + code[:9])}")
        else:
            invalid.append(code)
    verdict = "PASS" if not invalid else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("isbns", str(len(rows))),
        ("valid", str(valid)),
        ("invalid", str(len(invalid))),
        ("invalid_list", _joined(invalid)),
        ("converted", _joined(converted)),
        ("verdict", verdict),
    ]


# 9 issue cycle and lead time percentiles


def _percentile(values, pct: int) -> int:
    ordered = sorted(values)
    rank = int(math.ceil(Decimal(pct) * Decimal(len(ordered)) / Decimal(100)))
    return ordered[max(rank, 1) - 1]


def _solve_cycle(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Metric"))
    _need(rule, ("pcts", "excl"))
    if rule["pcts"] != "3":
        raise CardError("pcts must be 3, the three fixed percentiles")
    if rule["excl"] != "canceled":
        raise CardError("excl must be canceled")
    rows = _records(pairs, "Issuerows")
    if not rows:
        raise CardError("Issuerows must hold at least one record")
    canceled = 0
    lead = []
    cycle = []
    for record in rows:
        created_text, started_text, done_text = _split_pipe(record, 3, "Issuerows")
        created = _date(created_text, "created")
        started = _date(started_text, "started")
        if started < created:
            raise CardError("started must not predate created")
        if done_text == "-":
            canceled += 1
            continue
        done = _date(done_text, "done")
        if done < started:
            raise CardError("done must not predate started")
        lead.append((done - created).days)
        cycle.append((done - started).days)
    if not lead:
        raise CardError("Issuerows must hold at least one completed issue")
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("issues", str(len(rows))),
        ("counted", str(len(lead))),
        ("canceled", str(canceled)),
        ("lead_p50", str(_percentile(lead, 50))),
        ("lead_p85", str(_percentile(lead, 85))),
        ("lead_p95", str(_percentile(lead, 95))),
        ("cycle_p50", str(_percentile(cycle, 50))),
        ("cycle_p85", str(_percentile(cycle, 85))),
        ("cycle_p95", str(_percentile(cycle, 95))),
    ]


# 10 issue duplicate cluster map


def _jaccard(left: set, right: set) -> Decimal:
    union = left | right
    if not union:
        raise CardError("ticket tokens must not be empty")
    return Decimal(len(left & right)) / Decimal(len(union))


def _solve_dup_clusters(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Duprule"))
    _need(rule, ("jaccard", "canon"))
    threshold = _dec(rule["jaccard"], "jaccard")
    if not Decimal(0) < threshold <= Decimal(1) or rule["canon"] not in ("earliest", "lowest"):
        raise CardError("jaccard must be over 0 up to 1 and canon must be earliest or lowest")
    canon_mode = rule["canon"]
    rows = _records(pairs, "Ticketrows")
    if not rows:
        raise CardError("Ticketrows must hold at least one record")
    tickets = []
    seen = set()
    for record in rows:
        key, component, token_text = _split_pipe(record, 3, "Ticketrows")
        if key in seen:
            raise CardError("Ticketrows repeats a ticket id")
        seen.add(key)
        tokens = {token.strip().lower() for token in token_text.split(",") if token.strip()}
        if not tokens:
            raise CardError("Ticketrows must hold at least one token")
        tickets.append((key, component, tokens))
    parent = list(range(len(tickets)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for left in range(len(tickets)):
        for right in range(left + 1, len(tickets)):
            if tickets[left][1] != tickets[right][1]:
                continue
            if _jaccard(tickets[left][2], tickets[right][2]) >= threshold:
                parent[find(right)] = find(left)
    groups = {}
    for index, (key, _, _) in enumerate(tickets):
        groups.setdefault(find(index), []).append(key)
    canonical = []
    for members in groups.values():
        if canon_mode == "earliest":
            canonical.append(min(members, key=lambda key: (_sorted_int(key), key)))
        else:
            canonical.append(min(members))
    if canon_mode == "earliest":
        canonical.sort(key=lambda key: (_sorted_int(key), key))
    else:
        canonical.sort()
    verdict = "CLEAN" if len(canonical) == len(tickets) else "DUPES"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(len(tickets))),
        ("clusters", str(len(groups))),
        ("merged", str(len(tickets) - len(groups))),
        ("canon_list", _joined(canonical)),
        ("verdict", verdict),
    ]


# 11 Jira and Linear mirrored status parity


def _solve_status_sync(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Syncmap"))
    _need(rule, ("mode", "allow_p0"))
    if rule["mode"] not in ("strict", "loose"):
        raise CardError("mode must be strict or loose")
    strict_mode = rule["mode"] == "strict"
    allow_p0 = _yes(rule["allow_p0"], "allow_p0")
    rows = _records(pairs, "Pairrows")
    if not rows:
        raise CardError("Pairrows must hold at least one record")
    status_drift = 0
    pri_drift = 0
    drift_ids = []
    for record in rows:
        key, jira_status, linear_status, jira_pri, linear_pri = _split_pipe(record, 5, "Pairrows")
        if jira_status not in JIRA_STATUS or linear_status not in LINEAR_STATUS:
            raise CardError("Pairrows status must use the mapped Jira and Linear names")
        if jira_pri not in JIRA_PRIORITY or linear_pri not in LINEAR_PRIORITY:
            raise CardError("Pairrows priority must use P0 to P3 and Linear priority names")
        if jira_pri == "P0" and not allow_p0:
            raise CardError("P0 is not allowed under this policy")
        bad_status = JIRA_STATUS[jira_status] != linear_status
        bad_pri = JIRA_PRIORITY[jira_pri] != linear_pri
        status_drift += 1 if bad_status else 0
        pri_drift += 1 if bad_pri else 0
        if bad_status or bad_pri:
            drift_ids.append(key)
    if strict_mode:
        verdict = "PASS" if status_drift == 0 and pri_drift == 0 else "FAIL"
    else:
        verdict = "PASS" if status_drift == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("pairs", str(len(rows))),
        ("status_ok", str(len(rows) - status_drift)),
        ("status_drift", str(status_drift)),
        ("pri_ok", str(len(rows) - pri_drift)),
        ("pri_drift", str(pri_drift)),
        ("drift_ids", _joined(drift_ids)),
        ("verdict", verdict),
    ]


# 12 Jira and Zendesk status map drift


def _solve_zd_drift(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Driftrule"))
    _need(rule, ("stuck", "close"))
    stuck_days = _int(rule["stuck"], "stuck")
    close = rule["close"]
    if stuck_days < 0 or close not in ZD_STATUS:
        raise CardError("stuck_days must be zero or above and close a Zendesk status")
    zd_map = {"To Do": "Open", "In Progress": "Open", "Done": close}
    rows = _records(pairs, "Zdrows")
    if not rows:
        raise CardError("Zdrows must hold at least one record")
    drift = 0
    stuck = []
    for record in rows:
        zd, zd_status, jira_status, fixed_text = _split_pipe(record, 4, "Zdrows")
        if zd_status not in ZD_STATUS:
            raise CardError("Zdrows status must be Open, Pending, On-hold or Solved")
        if jira_status not in zd_map:
            raise CardError("Zdrows jira status must use the mapped Jira names")
        if zd_map[jira_status] != zd_status:
            drift += 1
        if jira_status == "Done" and zd_status == "Pending" and close != "Pending" and fixed_text != "-":
            fixed = _date(fixed_text, "fixed")
            if (asof - fixed).days >= stuck_days:
                stuck.append(zd)
    verdict = "PASS" if drift == 0 and not stuck else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(len(rows))),
        ("mapped", str(len(rows) - drift)),
        ("drift", str(drift)),
        ("stuck", str(len(stuck))),
        ("stuck_ids", _joined(stuck)),
        ("verdict", verdict),
    ]


# 13 article JSON-LD schema lint


def _solve_article(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Article"))
    _need(rule, ("base", "max", "img"))
    base = rule["base"]
    head_max = _int(rule["max"], "max")
    img_min = _int(rule["img"], "img")
    if not base.startswith("https://") or head_max <= 0 or img_min <= 0:
        raise CardError("base must be https, max and img must be positive")
    rows = _records(pairs, "Articlerows")
    if not rows:
        raise CardError("Articlerows must hold at least one record")
    bad_headline = 0
    bad_author = 0
    bad_dates = 0
    bad_image = 0
    for record in rows:
        page, chars_text, author, path, pub_text, mod_text, px_text = _split_pipe(record, 7, "Articlerows")
        chars = _int(chars_text, "headline chars")
        px = _int(px_text, "image width")
        pub = _date(pub_text, "datePublished")
        mod = _date(mod_text, "dateModified")
        if chars <= 0 or chars > head_max:
            bad_headline += 1
        if author not in ("Person", "Organization") or not path.startswith("/"):
            bad_author += 1
        if pub > mod:
            bad_dates += 1
        if px < img_min:
            bad_image += 1
    bad = bad_headline + bad_author + bad_dates + bad_image
    verdict = "PASS" if bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("articles", str(len(rows))),
        ("ok", str(len(rows) if bad == 0 else 0)),
        ("bad_headline", str(bad_headline)),
        ("bad_author", str(bad_author)),
        ("bad_dates", str(bad_dates)),
        ("bad_image", str(bad_image)),
        ("verdict", verdict),
    ]


# 14 breadcrumb sequence lint


def _solve_breadcrumb(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Bread"))
    _need(rule, ("base", "depth"))
    base = rule["base"]
    max_depth = _int(rule["depth"], "depth")
    if not base.startswith("https://") or max_depth <= 0:
        raise CardError("base must be https and depth must be positive")
    rows = _records(pairs, "Crumbrows")
    if not rows:
        raise CardError("Crumbrows must hold at least one record")
    pages = {}
    for record in rows:
        page, pos_text, path = _split_pipe(record, 3, "Crumbrows")
        pos = _int(pos_text, "position")
        if pos <= 0 or not path.startswith("/"):
            raise CardError("crumb position must be positive and path must start with a slash")
        pages.setdefault(page, []).append((pos, path))
    bad_seq = 0
    bad_path = 0
    bad_depth = 0
    clean = 0
    for page, crumbs in pages.items():
        positions = sorted(pos for pos, _ in crumbs)
        page_bad = 0
        if positions != list(range(1, len(crumbs) + 1)):
            bad_seq += 1
            page_bad += 1
        ordered = [path for _, path in sorted(crumbs)]
        path_bad = False
        for left, right in zip(ordered, ordered[1:]):
            if not right.startswith(left + "/") or len(right) <= len(left) + 1:
                path_bad = True
                break
        if path_bad:
            bad_path += 1
            page_bad += 1
        if max(positions) > max_depth:
            bad_depth += 1
            page_bad += 1
        if page_bad == 0:
            clean += 1
    bad = bad_seq + bad_path + bad_depth
    verdict = "PASS" if bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("pages", str(len(pages))),
        ("crumbs", str(len(rows))),
        ("ok", str(clean)),
        ("bad_seq", str(bad_seq)),
        ("bad_path", str(bad_path)),
        ("bad_depth", str(bad_depth)),
        ("verdict", verdict),
    ]


# 15 FAQ JSON-LD and DOM parity


def _solve_faq(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Faq"))
    _need(rule, ("min_q", "min_a"))
    min_q = _int(rule["min_q"], "min_q")
    min_a = _int(rule["min_a"], "min_a")
    if min_q <= 0 or min_a <= 0:
        raise CardError("min_q and min_a must be positive")
    rows = _records(pairs, "Faqrows")
    if not rows:
        raise CardError("Faqrows must hold at least one record")
    hidden = []
    short = 0
    for record in rows:
        faq, q_dom, a_dom, q_chars_text, a_chars_text = _split_pipe(record, 5, "Faqrows")
        q_chars = _int(q_chars_text, "q_chars")
        a_chars = _int(a_chars_text, "a_chars")
        if q_chars < 0 or a_chars < 0:
            raise CardError("faq character counts must be zero or above")
        q_ok = _yes(q_dom, "q_dom")
        a_ok = _yes(a_dom, "a_dom")
        if not (q_ok and a_ok):
            hidden.append(faq)
        if q_chars < min_q or a_chars < min_a:
            short += 1
    verdict = "PASS" if not hidden and short == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("faqs", str(len(rows))),
        ("visible", str(len(rows) - len(hidden))),
        ("hidden", str(len(hidden))),
        ("hidden_ids", _joined(hidden)),
        ("short", str(short)),
        ("verdict", verdict),
    ]


# 16 LocalBusiness NAP lint


def _solve_nap(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Nap"))
    _need(rule, ("country", "tz"))
    country = rule["country"].upper()
    if len(country) != 2 or not country.isalpha() or "/" not in rule["tz"]:
        raise CardError("country must hold a two letter code and tz a zone name")
    rows = _records(pairs, "Storerows")
    if not rows:
        raise CardError("Storerows must hold at least one record")
    bad_country = 0
    bad_geo = 0
    bad_phone = 0
    bad_hours = 0
    for record in rows:
        store, cc, lat_text, lon_text, phone, hours = _split_pipe(record, 6, "Storerows")
        lat = _dec(lat_text, "latitude")
        lon = _dec(lon_text, "longitude")
        if cc != country or len(cc) != 2 or not cc.isalpha():
            bad_country += 1
        if not Decimal(-90) <= lat <= Decimal(90) or not Decimal(-180) <= lon <= Decimal(180):
            bad_geo += 1
        if not PHONE_RE.match(phone):
            bad_phone += 1
        match = HOURS_RE.match(hours)
        if match is None:
            bad_hours += 1
            continue
        first, last, open_text, close_text = match.groups()
        if WEEKDAY[first] > WEEKDAY[last] or not 0 <= int(open_text) < int(close_text) <= 24:
            bad_hours += 1
    bad = bad_country + bad_geo + bad_phone + bad_hours
    verdict = "PASS" if bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("stores", str(len(rows))),
        ("ok", str(len(rows) if bad == 0 else 0)),
        ("bad_country", str(bad_country)),
        ("bad_geo", str(bad_geo)),
        ("bad_phone", str(bad_phone)),
        ("bad_hours", str(bad_hours)),
        ("verdict", verdict),
    ]


# 17 Product offer JSON-LD lint


def _gtin_ok(code: str, lengths) -> bool:
    if len(code) not in lengths or not code.isdigit():
        return False
    if len(code) == 12:
        total = sum(int(digit) * (3 if index % 2 == 0 else 1) for index, digit in enumerate(code))
        return total % 10 == 0
    total = sum(int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(code[:12]))
    return code[12] == str((10 - total % 10) % 10)


def _solve_offer(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Offer"))
    _need(rule, ("currency", "gtin"))
    currency = rule["currency"].upper()
    lengths = {int(token) for token in rule["gtin"].split(",") if token.strip()}
    if len(currency) != 3 or not currency.isalpha() or not lengths <= {8, 12, 13, 14}:
        raise CardError("currency must hold a three letter code and gtin supported lengths")
    rows = _records(pairs, "Skurows")
    if not rows:
        raise CardError("Skurows must hold at least one record")
    bad_price = 0
    bad_ccy = 0
    bad_avail = 0
    bad_gtin = 0
    for record in rows:
        sku, price_text, ccy, avail, gtin = _split_pipe(record, 5, "Skurows")
        price = _dec(price_text, "price")
        if price <= 0:
            bad_price += 1
        if ccy != currency:
            bad_ccy += 1
        if avail not in AVAILABILITY:
            bad_avail += 1
        if not _gtin_ok(gtin, lengths):
            bad_gtin += 1
    bad = bad_price + bad_ccy + bad_avail + bad_gtin
    verdict = "PASS" if bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("skus", str(len(rows))),
        ("ok", str(len(rows) if bad == 0 else 0)),
        ("bad_price", str(bad_price)),
        ("bad_ccy", str(bad_ccy)),
        ("bad_avail", str(bad_avail)),
        ("bad_gtin", str(bad_gtin)),
        ("verdict", verdict),
    ]


# 18 VideoObject JSON-LD lint


def _solve_video(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Video"))
    _need(rule, ("min", "tz"))
    min_sec = _int(rule["min"], "min")
    tz_required = _yes(rule["tz"], "tz")
    if min_sec <= 0:
        raise CardError("min must be positive")
    rows = _records(pairs, "Videorows")
    if not rows:
        raise CardError("Videorows must hold at least one record")
    bad_duration = 0
    bad_url = 0
    bad_date = 0
    for record in rows:
        video, duration, thumb, embed, upload = _split_pipe(record, 5, "Videorows")
        match = DURATION_RE.match(duration)
        if match is None or not (match.group(1) or match.group(2)):
            bad_duration += 1
        else:
            minutes = int(match.group(1) or 0)
            seconds = int(match.group(2) or 0)
            if seconds > 59 or minutes * 60 + seconds < min_sec:
                bad_duration += 1
        if not thumb.startswith("https://") or not embed.startswith("https://"):
            bad_url += 1
        if not UPLOAD_RE.match(upload):
            bad_date += 1
        elif tz_required and upload.endswith("Z"):
            bad_date += 1
    bad = bad_duration + bad_url + bad_date
    verdict = "PASS" if bad == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("videos", str(len(rows))),
        ("ok", str(len(rows) if bad == 0 else 0)),
        ("bad_duration", str(bad_duration)),
        ("bad_url", str(bad_url)),
        ("bad_date", str(bad_date)),
        ("verdict", verdict),
    ]


# 19 Kanban WIP limit audit


def _solve_wip(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Wip"))
    _need(rule, ("progress", "review", "qa", "person"))
    caps = {name: _int(rule[name], name) for name in ("progress", "review", "qa", "person")}
    if any(value < 0 for value in caps.values()):
        raise CardError("WIP caps must be zero or above")
    rows = _records(pairs, "Cardrows")
    if not rows:
        raise CardError("Cardrows must hold at least one record")
    columns = {"progress": 0, "review": 0, "qa": 0}
    people = {}
    for record in rows:
        card, column, person = _split_pipe(record, 3, "Cardrows")
        if column not in columns:
            raise CardError("Cardrows column must be progress, review or qa")
        columns[column] += 1
        people[person] = people.get(person, 0) + 1
    col_breaches = sum(1 for name, count in columns.items() if count > caps[name])
    over_people = sorted(name for name, count in people.items() if count > caps["person"])
    verdict = "PASS" if col_breaches == 0 and not over_people else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("cards", str(len(rows))),
        ("progress", str(columns["progress"])),
        ("review", str(columns["review"])),
        ("qa", str(columns["qa"])),
        ("col_breaches", str(col_breaches)),
        ("person_breaches", str(len(over_people))),
        ("over_people", _joined(over_people)),
        ("verdict", verdict),
    ]


# 20 Kano survey 5x5 matrix class


def _solve_kano(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Kano"))
    _need(rule, ("tie", "quorum"))
    tie = rule["tie"]
    quorum = _int(rule["quorum"], "quorum")
    if tie not in ("A", "O", "M", "I") or quorum < 0:
        raise CardError("tie must be A, O, M or I and quorum zero or above")
    rows = _records(pairs, "Kanoanswers")
    if not rows:
        raise CardError("Kanoanswers must hold at least one record")
    counts = {"A": 0, "O": 0, "M": 0, "I": 0, "R": 0, "Q": 0}
    for record in rows:
        respondent, functional, dysfunctional = _split_pipe(record, 3, "Kanoanswers")
        f = functional.strip().lower()
        d = dysfunctional.strip().lower()
        if f not in KANO_FU or d not in KANO_FU:
            raise CardError("Kanoanswers must use like, expect, neutral, tolerate or dislike")
        counts[KANO[(f, d)]] += 1
    if sum(counts.values()) != len(rows):
        raise CardError("Kano tally must conserve every response")
    order = [tie] + [name for name in ("O", "M", "A", "I") if name != tie]
    winner = max(order, key=lambda name: (counts[name], -order.index(name)))
    majority = counts[winner] * 2 > len(rows) and counts[winner] >= quorum
    verdict = "PASS" if majority else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("responses", str(len(rows))),
        ("attractive", str(counts["A"])),
        ("one_dim", str(counts["O"])),
        ("must_be", str(counts["M"])),
        ("indifferent", str(counts["I"])),
        ("reverse", str(counts["R"])),
        ("questionable", str(counts["Q"])),
        ("class", winner),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-internal-301-href-rewrite": _solve_href_rewrite,
    "cx-internal-link-depth-audit": _solve_depth_audit,
    "cx-internal-tool-roi-tie": _solve_tool_roi,
    "cx-intl-rep-fx-comm-tieout": _solve_fx_comm,
    "cx-intl-switcher-crawl-audit": _solve_switcher,
    "cx-inventory-doh-writedown-calc": _solve_doh,
    "cx-ip-warmup-30pct-cap-check": _solve_warmup,
    "cx-isbn10-to-isbn13-convert": _solve_isbn,
    "cx-issue-cycle-lead-time-pct": _solve_cycle,
    "cx-issue-dup-cluster-map": _solve_dup_clusters,
    "cx-jira-linear-status-sync": _solve_status_sync,
    "cx-jira-zendesk-status-map-qa": _solve_zd_drift,
    "cx-jsonld-article-schema-lint": _solve_article,
    "cx-jsonld-breadcrumb-seq-lint": _solve_breadcrumb,
    "cx-jsonld-faq-dom-parity": _solve_faq,
    "cx-jsonld-localbiz-nap-lint": _solve_nap,
    "cx-jsonld-product-offer-lint": _solve_offer,
    "cx-jsonld-videoobject-lint": _solve_video,
    "cx-kanban-wip-limit-audit": _solve_wip,
    "cx-kano-survey-matrix-class": _solve_kano,
}



TOP_KEYS = {"task_id", "lines"}
FAIL_JSON = "FIX: reply must be one JSON object with task_id and lines, nothing else."
FAIL_LINES = "FIX: lines must hold two to sixteen real answer strings."
ECHO_LISTS = {
    "cx-internal-link-depth-audit": ("deep_pages", "priority_deep"),
    "cx-isbn10-to-isbn13-convert": ("invalid_list",),
    "cx-issue-dup-cluster-map": ("canon_list",),
    "cx-jira-linear-status-sync": ("drift_ids",),
    "cx-jira-zendesk-status-map-qa": ("stuck_ids",),
    "cx-jsonld-faq-dom-parity": ("hidden_ids",),
    "cx-kanban-wip-limit-audit": ("over_people",),
}


def proof_of(task_id: str, lines) -> str:
    body = task_id + "\n" + "\n".join(lines)
    return hashlib.sha256(body.encode("ascii")).hexdigest()[:16]


def _card(raw):
    text = (raw or "").strip()
    if not text:
        return None
    try:
        card = json.loads(text)
    except ValueError:
        return None
    if not isinstance(card, dict) or set(card) != TOP_KEYS:
        return None
    task_id = card["task_id"]
    lines = card["lines"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        return None
    for line in lines:
        if not isinstance(line, str) or not line.strip() or not line.isascii():
            return None
    return card


def _split_row(line: str):
    if ": " in line:
        label, value = line.split(": ", 1)
        return label.strip(), value.strip()
    if ":" in line:
        label, value = line.split(":", 1)
        return label.strip(), value.strip()
    if "=" in line:
        label, value = line.split("=", 1)
        return label.strip(), value.strip()
    return None


def _source(raw):
    try:
        card = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(card, dict) or set(card) != TOP_KEYS:
        return None
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None
    try:
        return task_id, _parse_lines(card.get("lines"))
    except CardError:
        return None


def _same(want: str, got: str) -> bool:
    if want == got:
        return True
    try:
        return Decimal(want) == Decimal(got)
    except InvalidOperation:
        return False


def _signature_fix(task_id: str, pairs):
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return None
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            return f"FIX: set task_id to {other}"
    return "FIX: the brief keys do not match the task_id, copy every brief key."


def _ground(task_id: str, pairs, card) -> list:
    entity = _one(pairs, "Entity")
    stamp = _one(pairs, "Date")
    values = {}
    for line in card["lines"]:
        parsed = _split_row(line)
        if parsed is None:
            return ["FIX: every lines entry must be a label and a value."]
        values[parsed[0].casefold()] = parsed[1]
    if values.get("entity") != entity:
        return ["FIX: entity must copy the Entity value exactly."]
    if values.get("date") != stamp:
        return ["FIX: date must copy the Date value exactly."]
    brief_text = "\n".join(value for _, value in pairs)
    for label in ECHO_LISTS.get(task_id, ()):
        for token in values.get(label, "").split():
            if token == "NONE":
                continue
            if token not in brief_text:
                return [f"FIX: {label} must list ids copied from the brief rows."]
    return []


def check_runtime(input_text, output) -> list:
    card = _card(output)
    if card is None:
        return [FAIL_JSON]
    source = _source(str(input_text))
    if source is None:
        return [FAIL_JSON]
    task_id, pairs = source
    if card["task_id"] != task_id:
        return ["FIX: task_id must equal the brief task_id."]
    mismatch = _signature_fix(task_id, pairs)
    if mismatch:
        return [mismatch]
    try:
        want = SOLVERS[task_id](pairs)
    except CardError:
        return ["FIX: the brief rows could not be solved, copy every brief row exactly."]
    want_lines = [f"{label}: {value}" for label, value in want]
    want_lines.append(f"proof: {proof_of(task_id, want_lines)}")
    if len(card["lines"]) != len(want_lines):
        return ["FIX: lines must hold exactly one row per answer field for this task."]
    fixes = []
    for index, line in enumerate(card["lines"]):
        parsed = _split_row(line)
        if parsed is None:
            return ["FIX: every lines entry must be a label and a value."]
        label, value = parsed
        want_label, want_value = want_lines[index].split(": ", 1)
        if label.casefold() != want_label.casefold():
            fixes.append(f"FIX: lines[{index}] must be the {want_label} row.")
        elif not _same(want_value, value):
            fixes.append(f"FIX: {want_label} does not match the recomputed answer.")
    if fixes:
        return fixes
    return _ground(task_id, pairs, card)


def _values(card) -> dict:
    out = {}
    for line in card["lines"]:
        parsed = _split_row(line)
        if parsed is not None:
            out[parsed[0].casefold()] = parsed[1]
    return out


def _counts(values, names) -> list:
    try:
        return [int(values[name]) for name in names]
    except (KeyError, ValueError):
        raise CardError("the answer rows must hold integers")


def _tokens(text: str) -> list:
    return [token for token in str(text).split() if token and token != "NONE"]


def _grade_href(values, pairs):
    try:
        edges, redirects, rewrites, dead, loops, deep = _counts(
            values, ("crawl_edges", "redirects", "rewrite_pairs", "dead", "loops", "deep"))
    except CardError:
        return ["FAIL: the redirect counts must be integers."]
    if min(edges, redirects, rewrites, dead, loops, deep) < 0 or redirects > edges:
        return ["FAIL: the redirect counts must fit inside the crawl edge count."]
    if rewrites + dead + loops + deep > redirects:
        return ["FAIL: resolved, dead, loop and deep rewrites cannot exceed the redirect count."]
    if len(_tokens(values.get("rewrites", ""))) != rewrites:
        return ["FAIL: the rewrites list must hold one pair per rewrite count."]
    want = "PASS" if dead == 0 and loops == 0 and deep == 0 else "FAIL"
    if values.get("verdict") != want:
        return ["FAIL: the redirect verdict must fail exactly on a dead, loop or deep chain."]
    return []


def _grade_depth(values, pairs):
    try:
        pages, reachable, unreachable, deep = _counts(values, ("pages", "reachable", "unreachable", "deep"))
        max_depth = int(values.get("max_depth", "-1"))
    except (CardError, ValueError):
        return ["FAIL: the depth counts must be integers."]
    if min(pages, reachable, unreachable, deep, max_depth) < 0 or reachable > pages:
        return ["FAIL: reachable pages must fit inside the page count."]
    if reachable + unreachable != pages:
        return ["FAIL: reachable and unreachable pages must sum to the page count."]
    if len(_tokens(values.get("deep_pages", ""))) != deep:
        return ["FAIL: the deep page list must hold one page per deep count."]
    if deep and max_depth < 1:
        return ["FAIL: a deep page needs a depth above zero."]
    want = "PASS" if _tokens(values.get("priority_deep", "")) == [] else "FAIL"
    if values.get("verdict") != want:
        return ["FAIL: the depth verdict must fail exactly when a priority page is deep or unreachable."]
    return []


def _grade_roi(values, pairs):
    try:
        saved = int(values["labor_savings_cents"])
        cost = int(values["cost_cents"])
        net = int(values["net_cents"])
        hours = Decimal(values["saved_hours_month"])
        minutes = Decimal(values["saved_min_week"])
    except (KeyError, ValueError, InvalidOperation):
        return ["FAIL: the ROI rows must hold integers and two decimal rates."]
    if net != saved - cost:
        return ["FAIL: net cents must equal labor savings cents minus cost cents."]
    rule = _settings(_one(pairs, "Telemetry"))
    weeks = _dec(rule["weeks"], "weeks")
    if abs(hours * Decimal(60) - minutes * weeks) > Decimal("0.01"):
        return ["FAIL: saved hours must equal weekly saved minutes times the week count."]
    if (values.get("verdict") == "PASS") != (net >= 0):
        return ["FAIL: the ROI verdict must pass exactly when net cents are zero or above."]
    return []


def _grade_fx(values, pairs):
    try:
        credit = Decimal(values["quota_credit_usd"])
        gap = Decimal(values["quota_gap_usd"])
        comm = Decimal(values["comm_usd"])
    except (KeyError, InvalidOperation):
        return ["FAIL: the FX rows must hold decimal amounts."]
    rule = _settings(_one(pairs, "Fxrule"))
    quota = _dec(rule["quota_usd"], "quota_usd")
    if abs(gap - (credit - quota)) > Decimal("0.01"):
        return ["FAIL: the quota gap must equal quota credit minus the quota target."]
    if comm < 0:
        return ["FAIL: commission dollars cannot be negative."]
    local = _tokens(values.get("comm_local", ""))
    deals = _records(pairs, "Dealrows")
    currencies = {record.split("|")[1] for record in deals}
    if len(local) != len(currencies):
        return ["FAIL: comm_local must hold one total per deal currency."]
    return []


def _grade_switcher(values, pairs):
    try:
        selectors, crawlable, js_only, geo302, us_geo302, https_bad = _counts(
            values, ("selectors", "crawlable", "js_only", "geo302", "us_geo302", "https_bad"))
    except CardError:
        return ["FAIL: the selector counts must be integers."]
    if min(selectors, crawlable, js_only, geo302, us_geo302, https_bad) < 0:
        return ["FAIL: the selector counts must be zero or above."]
    if crawlable + js_only != selectors:
        return ["FAIL: crawlable anchors and JS-only selectors must sum to the selector count."]
    if us_geo302 > geo302 or https_bad > crawlable:
        return ["FAIL: geo redirects and https faults must fit inside their totals."]
    want = "PASS" if js_only == 0 and us_geo302 == 0 and https_bad == 0 else "FAIL"
    if values.get("verdict") != want:
        return ["FAIL: the switcher verdict must fail exactly on a JS-only or geo redirect fault."]
    return []


def _grade_doh(values, pairs):
    try:
        skus, t1, t2, t3 = _counts(values, ("skus", "tier1", "tier2", "tier3"))
        reserve = int(values["reserve_cents"])
    except (CardError, KeyError, ValueError):
        return ["FAIL: the inventory rows must hold integers."]
    if min(skus, t1, t2, t3, reserve) < 0 or t1 + t2 + t3 > skus:
        return ["FAIL: tiered SKU counts must fit inside the SKU count."]
    if len(_tokens(values.get("dohs", ""))) != skus:
        return ["FAIL: the dohs list must hold one days-on-hand value per SKU."]
    if (values.get("verdict") == "WRITE_DOWN") != (reserve > 0):
        return ["FAIL: the inventory verdict must write down exactly when a reserve is positive."]
    return []


def _grade_warmup(values, pairs):
    try:
        days, day1, breaches = _counts(values, ("days", "day1", "breaches"))
        growth = Decimal(values["max_growth_pct"])
    except (CardError, KeyError, InvalidOperation):
        return ["FAIL: the warmup rows must hold integers and a two decimal rate."]
    rows = _records(pairs, "Volrows")
    if days != len(rows):
        return ["FAIL: the day count must equal the volume row count."]
    if day1 != int(rows[0].split("|")[1]):
        return ["FAIL: day1 must copy the first scheduled volume from the brief."]
    if breaches != len(_tokens(values.get("breach_days", ""))):
        return ["FAIL: the breach day list must hold one day per breach."]
    if growth < 0:
        return ["FAIL: the maximum growth rate cannot be negative."]
    return []


def _grade_isbn(values, pairs):
    try:
        total, valid, invalid = _counts(values, ("isbns", "valid", "invalid"))
    except CardError:
        return ["FAIL: the ISBN counts must be integers."]
    if min(total, valid, invalid) < 0 or valid + invalid != total:
        return ["FAIL: valid and invalid ISBNs must sum to the ISBN count."]
    converted = _tokens(values.get("converted", ""))
    if len(converted) != valid:
        return ["FAIL: the converted list must hold one ISBN-13 per valid ISBN-10."]
    rule = _settings(_one(pairs, "Isbnrule"))
    for pair in converted:
        if ">" not in pair:
            return ["FAIL: a converted pair must join the ISBN-10 and ISBN-13 with a greater sign."]
        source, target = pair.split(">", 1)
        if len(target) != 13 or not target.startswith(rule["prefix"]) or not target.isdigit():
            return ["FAIL: every converted ISBN-13 must hold thirteen digits with the stated prefix."]
        if target[:12] != rule["prefix"] + source[:9]:
            return ["FAIL: a converted ISBN-13 must carry the ISBN-10 body after the prefix."]
    if (values.get("verdict") == "PASS") != (invalid == 0):
        return ["FAIL: the ISBN verdict must pass exactly when no row is invalid."]
    return []


def _grade_cycle(values, pairs):
    try:
        issues, counted, canceled = _counts(values, ("issues", "counted", "canceled"))
        lead = _counts(values, ("lead_p50", "lead_p85", "lead_p95"))
        cycle = _counts(values, ("cycle_p50", "cycle_p85", "cycle_p95"))
    except CardError:
        return ["FAIL: the cycle rows must hold integers."]
    if min(issues, counted, canceled) < 0 or counted + canceled != issues:
        return ["FAIL: counted and canceled issues must sum to the issue count."]
    if counted < 1:
        return ["FAIL: at least one completed issue is needed for percentiles."]
    for series in (lead, cycle):
        if any(value < 0 for value in series) or series != sorted(series):
            return ["FAIL: p50, p85 and p95 must not decrease."]
    if any(cycle[i] > lead[i] for i in range(3)):
        return ["FAIL: cycle time can never exceed lead time at the same percentile."]
    return []


def _grade_dup(values, pairs):
    try:
        tickets, clusters, merged = _counts(values, ("tickets", "clusters", "merged"))
    except CardError:
        return ["FAIL: the cluster counts must be integers."]
    if min(tickets, clusters, merged) < 0 or clusters > tickets:
        return ["FAIL: clusters must fit inside the ticket count."]
    if clusters + merged != tickets:
        return ["FAIL: cluster canonicals and merged tickets must sum to the ticket count."]
    canon = _tokens(values.get("canon_list", ""))
    if len(canon) != clusters:
        return ["FAIL: the canonical list must hold one id per cluster."]
    if len(set(canon)) != len(canon):
        return ["FAIL: a canonical id may appear only once."]
    if (values.get("verdict") == "CLEAN") != (merged == 0):
        return ["FAIL: the duplicate verdict must be clean exactly when nothing merged."]
    return []


def _grade_sync(values, pairs):
    try:
        total, status_ok, status_drift, pri_ok, pri_drift = _counts(
            values, ("pairs", "status_ok", "status_drift", "pri_ok", "pri_drift"))
    except CardError:
        return ["FAIL: the sync counts must be integers."]
    if min(total, status_ok, status_drift, pri_ok, pri_drift) < 0:
        return ["FAIL: the sync counts must be zero or above."]
    if status_ok + status_drift != total or pri_ok + pri_drift != total:
        return ["FAIL: ok and drift counts must each sum to the pair count."]
    if len(_tokens(values.get("drift_ids", ""))) > total:
        return ["FAIL: the drift id list cannot exceed the pair count."]
    return []


def _grade_zd(values, pairs):
    try:
        tickets, mapped, drift, stuck = _counts(values, ("tickets", "mapped", "drift", "stuck"))
    except CardError:
        return ["FAIL: the drift counts must be integers."]
    if min(tickets, mapped, drift, stuck) < 0 or mapped + drift != tickets:
        return ["FAIL: mapped and drifted tickets must sum to the ticket count."]
    if stuck > drift:
        return ["FAIL: stuck tickets must be a subset of drifted tickets."]
    if len(_tokens(values.get("stuck_ids", ""))) != stuck:
        return ["FAIL: the stuck id list must hold one id per stuck ticket."]
    if (values.get("verdict") == "PASS") != (drift == 0 and stuck == 0):
        return ["FAIL: the drift verdict must pass exactly when no ticket drifts and none is stuck."]
    return []


def _grade_article(values, pairs):
    try:
        articles, ok, head, author, dates, image = _counts(
            values, ("articles", "ok", "bad_headline", "bad_author", "bad_dates", "bad_image"))
    except CardError:
        return ["FAIL: the article counts must be integers."]
    if min(articles, ok, head, author, dates, image) < 0:
        return ["FAIL: the article counts must be zero or above."]
    if max(head, author, dates, image) > articles:
        return ["FAIL: an article fault count cannot exceed the article count."]
    if ok > articles:
        return ["FAIL: passing articles cannot exceed the article count."]
    if (values.get("verdict") == "PASS") != (head + author + dates + image == 0):
        return ["FAIL: the article verdict must pass exactly when no fault is found."]
    return []


def _grade_breadcrumb(values, pairs):
    try:
        pages, crumbs, ok, seq, path, depth = _counts(
            values, ("pages", "crumbs", "ok", "bad_seq", "bad_path", "bad_depth"))
    except CardError:
        return ["FAIL: the breadcrumb counts must be integers."]
    if min(pages, crumbs, ok, seq, path, depth) < 0:
        return ["FAIL: the breadcrumb counts must be zero or above."]
    if ok + max(seq, path, depth) > pages or max(seq, path, depth) > pages:
        return ["FAIL: breadcrumb fault counts must fit inside the page count."]
    if (values.get("verdict") == "PASS") != (seq + path + depth == 0):
        return ["FAIL: the breadcrumb verdict must pass exactly when every page is clean."]
    return []


def _grade_faq(values, pairs):
    try:
        faqs, visible, hidden, short = _counts(values, ("faqs", "visible", "hidden", "short"))
    except CardError:
        return ["FAIL: the FAQ counts must be integers."]
    if min(faqs, visible, hidden, short) < 0 or visible + hidden != faqs:
        return ["FAIL: visible and hidden FAQ entries must sum to the FAQ count."]
    if len(_tokens(values.get("hidden_ids", ""))) != hidden:
        return ["FAIL: the hidden id list must hold one id per hidden entry."]
    if short > faqs:
        return ["FAIL: short entries cannot exceed the FAQ count."]
    return []


def _grade_nap(values, pairs):
    try:
        stores, ok, country, geo, phone, hours = _counts(
            values, ("stores", "ok", "bad_country", "bad_geo", "bad_phone", "bad_hours"))
    except CardError:
        return ["FAIL: the NAP counts must be integers."]
    if min(stores, ok, country, geo, phone, hours) < 0:
        return ["FAIL: the NAP counts must be zero or above."]
    if max(country, geo, phone, hours) > stores:
        return ["FAIL: a store fault count cannot exceed the store count."]
    if (values.get("verdict") == "PASS") != (country + geo + phone + hours == 0):
        return ["FAIL: the NAP verdict must pass exactly when no store fault is found."]
    return []


def _grade_offer(values, pairs):
    try:
        skus, ok, price, ccy, avail, gtin = _counts(
            values, ("skus", "ok", "bad_price", "bad_ccy", "bad_avail", "bad_gtin"))
    except CardError:
        return ["FAIL: the offer counts must be integers."]
    if min(skus, ok, price, ccy, avail, gtin) < 0:
        return ["FAIL: the offer counts must be zero or above."]
    if max(price, ccy, avail, gtin) > skus:
        return ["FAIL: a SKU fault count cannot exceed the SKU count."]
    if (values.get("verdict") == "PASS") != (price + ccy + avail + gtin == 0):
        return ["FAIL: the offer verdict must pass exactly when no SKU fault is found."]
    return []


def _grade_video(values, pairs):
    try:
        videos, ok, duration, url, date = _counts(
            values, ("videos", "ok", "bad_duration", "bad_url", "bad_date"))
    except CardError:
        return ["FAIL: the video counts must be integers."]
    if min(videos, ok, duration, url, date) < 0:
        return ["FAIL: the video counts must be zero or above."]
    if max(duration, url, date) > videos:
        return ["FAIL: a video fault count cannot exceed the video count."]
    if (values.get("verdict") == "PASS") != (duration + url + date == 0):
        return ["FAIL: the video verdict must pass exactly when no video fault is found."]
    return []


def _grade_wip(values, pairs):
    try:
        cards, progress, review, qa, col, person = _counts(
            values, ("cards", "progress", "review", "qa", "col_breaches", "person_breaches"))
    except CardError:
        return ["FAIL: the WIP counts must be integers."]
    if min(cards, progress, review, qa, col, person) < 0:
        return ["FAIL: the WIP counts must be zero or above."]
    if progress + review + qa != cards:
        return ["FAIL: progress, review and qa cards must sum to the card count."]
    if col > 3:
        return ["FAIL: at most three columns can breach a WIP cap."]
    if len(_tokens(values.get("over_people", ""))) != person:
        return ["FAIL: the over-cap people list must hold one name per person breach."]
    if (values.get("verdict") == "PASS") != (col == 0 and person == 0):
        return ["FAIL: the WIP verdict must pass exactly when no column or person breaches."]
    return []


def _grade_kano(values, pairs):
    try:
        responses, attractive, one_dim, must_be, indifferent, reverse, questionable = _counts(
            values, ("responses", "attractive", "one_dim", "must_be", "indifferent", "reverse", "questionable"))
    except CardError:
        return ["FAIL: the Kano tallies must be integers."]
    if min(responses, attractive, one_dim, must_be, indifferent, reverse, questionable) < 0:
        return ["FAIL: the Kano tallies must be zero or above."]
    if attractive + one_dim + must_be + indifferent + reverse + questionable != responses:
        return ["FAIL: the six Kano tallies must conserve every response."]
    rule = _settings(_one(pairs, "Kano"))
    quorum = _int(rule["quorum"], "quorum")
    winner = values.get("class")
    if winner not in ("A", "O", "M", "I"):
        return ["FAIL: the Kano class must be A, O, M or I."]
    count = {"A": attractive, "O": one_dim, "M": must_be, "I": indifferent}[winner]
    want = "PASS" if count * 2 > responses and count >= quorum else "FAIL"
    if values.get("verdict") != want:
        return ["FAIL: the Kano verdict must pass exactly on a strict majority above quorum."]
    return []


GRADERS = {
    "cx-internal-301-href-rewrite": _grade_href,
    "cx-internal-link-depth-audit": _grade_depth,
    "cx-internal-tool-roi-tie": _grade_roi,
    "cx-intl-rep-fx-comm-tieout": _grade_fx,
    "cx-intl-switcher-crawl-audit": _grade_switcher,
    "cx-inventory-doh-writedown-calc": _grade_doh,
    "cx-ip-warmup-30pct-cap-check": _grade_warmup,
    "cx-isbn10-to-isbn13-convert": _grade_isbn,
    "cx-issue-cycle-lead-time-pct": _grade_cycle,
    "cx-issue-dup-cluster-map": _grade_dup,
    "cx-jira-linear-status-sync": _grade_sync,
    "cx-jira-zendesk-status-map-qa": _grade_zd,
    "cx-jsonld-article-schema-lint": _grade_article,
    "cx-jsonld-breadcrumb-seq-lint": _grade_breadcrumb,
    "cx-jsonld-faq-dom-parity": _grade_faq,
    "cx-jsonld-localbiz-nap-lint": _grade_nap,
    "cx-jsonld-product-offer-lint": _grade_offer,
    "cx-jsonld-videoobject-lint": _grade_video,
    "cx-kanban-wip-limit-audit": _grade_wip,
    "cx-kano-survey-matrix-class": _grade_kano,
}


def _exact(want: str, got: str) -> bool:
    return want == got


def check_grade(case, output) -> list:
    if not isinstance(case, dict):
        return ["FAIL: the case must hold an input and an expected answer."]
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card = _card(output)
    if card is None:
        return [FAIL_JSON]
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != card["task_id"]:
        return ["FAIL: the card task_id does not match the expected task."]
    exp_lines = expected.get("lines")
    if not isinstance(exp_lines, list) or len(exp_lines) != len(card["lines"]):
        return ["FAIL: lines must hold exactly one row per expected row."]
    for index, exp_line in enumerate(exp_lines):
        exp = _split_row(exp_line)
        got = _split_row(card["lines"][index])
        if exp is None or got is None:
            return ["FAIL: every expected line must be a label and a value."]
        if exp[0].casefold() != got[0].casefold():
            return [f"FAIL: lines[{index}] must be the {exp[0]} row."]
        if not _exact(exp[1], got[1]):
            return [f"FAIL: {exp[0]} does not match the expected answer."]
    source = _source(str(case.get("input", "")))
    if source is None:
        return ["FAIL: the case input must hold one readable brief card."]
    task_id, pairs = source
    try:
        _values(card)
        return GRADERS[task_id](_values(card), pairs)
    except CardError:
        return ["FAIL: the answer rows could not be audited."]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: pass the phase runtime or grade.")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: could not read the case or the candidate output file.")
        return 1
    try:
        if phase == "runtime":
            fixes = check_runtime(str(case.get("input", "")), output)
        else:
            fixes = check_grade(case, output)
    except Exception:
        print("FIX: the candidate card could not be checked. Output one JSON card with task_id and lines.")
        return 1
    if fixes:
        print("\n".join(fixes))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
