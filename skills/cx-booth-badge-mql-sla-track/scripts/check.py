#!/usr/bin/env python3
"""Two-layer checker for the twenty-brief commerce CX copier engine.

Layer 1, runtime: reads only the case brief, recomputes the whole result with the same Decimal
rules, and compares every copied field, count, id, entity and date. It never reads the expected
answer. Layer 2, grade: one dedicated strict comparison per task against the case expected card.
Pure standard library, read-only.
"""
import argparse
import json
import math
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

# === SHARED-CORE-START ===
TASK_IDS = (
    "cx-booth-badge-mql-sla-track",
    "cx-bopis-pickup-sla-audit",
    "cx-bot-containment-funnel-tie",
    "cx-bot-flow-fsm-deadend",
    "cx-bpo-vendor-invoice-tieout",
    "cx-brand-domain-ssl-renewal",
    "cx-brand-palette-wcag-check",
    "cx-brand-ppc-seo-overlap-calc",
    "cx-brand-sov-competitor-rollup",
    "cx-brand-style-glossary-lint",
    "cx-burner-email-lead-filter",
    "cx-buy-vs-build-3yr-tco-calc",
    "cx-buybox-landed-price-rank",
    "cx-buying-committee-gap-check",
    "cx-bxgy-cheapest-prorate-calc",
    "cx-cab-invite-eligibility-qa",
    "cx-cab-ranked-choice-tally",
    "cx-cadence-holiday-skip-check",
    "cx-call-coaching-sla-audit",
    "cx-call-competitor-mention-log",
)

CUE = {
    "cx-booth-badge-mql-sla-track": "Booth badge followup SLA",
    "cx-bopis-pickup-sla-audit": "BOPIS ready expiry audit",
    "cx-bot-containment-funnel-tie": "Bot containment partition tie",
    "cx-bot-flow-fsm-deadend": "Chatbot FSM reachability audit",
    "cx-bpo-vendor-invoice-tieout": "BPO invoice CDR tieout",
    "cx-brand-domain-ssl-renewal": "Domain SSL renewal alerts",
    "cx-brand-palette-wcag-check": "Brand palette WCAG contrast",
    "cx-brand-ppc-seo-overlap-calc": "Brand PPC pause incrementality",
    "cx-brand-sov-competitor-rollup": "Share of voice dedupe",
    "cx-brand-style-glossary-lint": "Style glossary banned phrases",
    "cx-burner-email-lead-filter": "Disposable lead quarantine",
    "cx-buy-vs-build-3yr-tco-calc": "Buy versus build TCO",
    "cx-buybox-landed-price-rank": "Buybox landed price rank",
    "cx-buying-committee-gap-check": "Committee role gap check",
    "cx-bxgy-cheapest-prorate-calc": "BXGY cheapest proration",
    "cx-cab-invite-eligibility-qa": "CAB invite eligibility",
    "cx-cab-ranked-choice-tally": "CAB ranked choice tally",
    "cx-cadence-holiday-skip-check": "Cadence holiday skip shift",
    "cx-call-coaching-sla-audit": "Call coaching SLA audit",
    "cx-call-competitor-mention-log": "Competitor mention quote log",
}

PARAM_LABEL = {
    "cx-booth-badge-mql-sla-track": "sla",
    "cx-bopis-pickup-sla-audit": "clock",
    "cx-bot-containment-funnel-tie": "window",
    "cx-bot-flow-fsm-deadend": "flow",
    "cx-bpo-vendor-invoice-tieout": "rates",
    "cx-brand-domain-ssl-renewal": "horizon",
    "cx-brand-palette-wcag-check": "levels",
    "cx-brand-ppc-seo-overlap-calc": "cycle",
    "cx-brand-sov-competitor-rollup": "canon",
    "cx-brand-style-glossary-lint": "bans",
    "cx-burner-email-lead-filter": "lists",
    "cx-buy-vs-build-3yr-tco-calc": "build",
    "cx-buybox-landed-price-rank": "basis",
    "cx-buying-committee-gap-check": "gate",
    "cx-bxgy-cheapest-prorate-calc": "promo",
    "cx-cab-invite-eligibility-qa": "cohort",
    "cx-cab-ranked-choice-tally": "tally",
    "cx-cadence-holiday-skip-check": "calendar",
    "cx-call-coaching-sla-audit": "cadence",
    "cx-call-competitor-mention-log": "aliases",
}

DATA_LABEL = {
    "cx-booth-badge-mql-sla-track": "scans",
    "cx-bopis-pickup-sla-audit": "orders",
    "cx-bot-containment-funnel-tie": "batches",
    "cx-bot-flow-fsm-deadend": "edges",
    "cx-bpo-vendor-invoice-tieout": "lines",
    "cx-brand-domain-ssl-renewal": "domains",
    "cx-brand-palette-wcag-check": "pairs",
    "cx-brand-ppc-seo-overlap-calc": "periods",
    "cx-brand-sov-competitor-rollup": "mentions",
    "cx-brand-style-glossary-lint": "copy",
    "cx-burner-email-lead-filter": "leads",
    "cx-buy-vs-build-3yr-tco-calc": "vendor",
    "cx-buybox-landed-price-rank": "offers",
    "cx-buying-committee-gap-check": "deals",
    "cx-bxgy-cheapest-prorate-calc": "cart",
    "cx-cab-invite-eligibility-qa": "accounts",
    "cx-cab-ranked-choice-tally": "ballots",
    "cx-cadence-holiday-skip-check": "queue",
    "cx-call-coaching-sla-audit": "calls",
    "cx-call-competitor-mention-log": "hits",
}

PARAM_NAMES = {
    "cx-booth-badge-mql-sla-track": ("hours",),
    "cx-bopis-pickup-sla-audit": ("ready_min", "hold_days"),
    "cx-bot-containment-funnel-tie": ("days",),
    "cx-bot-flow-fsm-deadend": ("start", "terminals"),
    "cx-bpo-vendor-invoice-tieout": ("hour_cents", "res_cents", "target_pct"),
    "cx-brand-domain-ssl-renewal": ("horizon_days", "tls_days"),
    "cx-brand-palette-wcag-check": ("aa", "aaa"),
    "cx-brand-ppc-seo-overlap-calc": ("pause_paid", "rival_min"),
    "cx-brand-sov-competitor-rollup": ("dedupe",),
    "cx-brand-style-glossary-lint": ("bans", "brand"),
    "cx-burner-email-lead-filter": ("disposable", "test"),
    "cx-buy-vs-build-3yr-tco-calc": ("weeks", "week_cents", "fte", "fte_cents", "cloud_mo"),
    "cx-buybox-landed-price-rank": ("basis",),
    "cx-buying-committee-gap-check": ("stage_min",),
    "cx-bxgy-cheapest-prorate-calc": ("buy", "get", "pct"),
    "cx-cab-invite-eligibility-qa": ("arr_min", "nps_min", "tenure_mo"),
    "cx-cab-ranked-choice-tally": ("seats", "method"),
    "cx-cadence-holiday-skip-check": ("country", "send"),
    "cx-call-coaching-sla-audit": ("reviews", "days"),
    "cx-call-competitor-mention-log": ("aliases",),
}

DATA_WIDTH = {
    "cx-booth-badge-mql-sla-track": 4,
    "cx-bopis-pickup-sla-audit": 5,
    "cx-bot-containment-funnel-tie": 5,
    "cx-bot-flow-fsm-deadend": 1,
    "cx-bpo-vendor-invoice-tieout": 4,
    "cx-brand-domain-ssl-renewal": 5,
    "cx-brand-palette-wcag-check": 3,
    "cx-brand-ppc-seo-overlap-calc": 5,
    "cx-brand-sov-competitor-rollup": 3,
    "cx-brand-style-glossary-lint": 2,
    "cx-burner-email-lead-filter": 3,
    "cx-buy-vs-build-3yr-tco-calc": 4,
    "cx-buybox-landed-price-rank": 5,
    "cx-buying-committee-gap-check": 5,
    "cx-bxgy-cheapest-prorate-calc": 3,
    "cx-cab-invite-eligibility-qa": 5,
    "cx-cab-ranked-choice-tally": 1,
    "cx-cadence-holiday-skip-check": 2,
    "cx-call-coaching-sla-audit": 4,
    "cx-call-competitor-mention-log": 4,
}

TASK_SIGNATURES = {
    task: frozenset({"entity", "date", PARAM_LABEL[task], DATA_LABEL[task]})
    for task in TASK_IDS
}
SIGNATURE = TASK_SIGNATURES

_LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,31})\s*[:=]\s*(.*)$")
_ENTITY_RE = re.compile(r"^Entity\s*[:=]\s*(.+?)\s*\|\s*Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.I)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_RE = re.compile(r"^-?\d+$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_TIER_ORDER = ("Hot", "Warm", "Cold")
_ROLE_ORDER = ("EB", "CH", "TE")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def _clean(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    return line


def _dec(raw, label):
    try:
        return Decimal(str(raw).strip())
    except Exception:
        _fail("bad " + label)


def _int(raw, label):
    text = str(raw).strip()
    if not _INT_RE.fullmatch(text):
        _fail("bad " + label)
    return int(text)


def _q(value, places=4):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return out


def _fmt(value, places=4):
    return format(_q(value, places), "f")


def _pct(numerator, denominator, places=2):
    if denominator == 0:
        _fail("a percentage needs a nonzero count")
    return _fmt(Decimal(numerator) * Decimal(100) / Decimal(denominator), places)


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("bad " + label)


def _flex_day(text, base, label):
    raw = str(text).strip()
    if _DATE_RE.fullmatch(raw):
        return _iso(raw, label)
    match = re.fullmatch(r"(\d{2})-(\d{2})", raw)
    if match is None:
        _fail("bad " + label)
    try:
        return date(base.year, int(match.group(1)), int(match.group(2)))
    except ValueError:
        _fail("bad " + label)


def _true_flag(raw):
    text = str(raw).strip().lower()
    if text in ("1", "yes", "y", "true"):
        return True
    if text in ("0", "no", "n", "false"):
        return False
    _fail("bad flag")


def _sections(lines):
    found = {}
    for raw in lines:
        text = _clean(raw)
        if not text:
            continue
        match = _ENTITY_RE.match(text)
        if match is not None:
            if "entity" in found or "date" in found:
                _fail("remove the duplicate Entity or Date label")
            found["entity"] = match.group(1).strip()
            found["date"] = match.group(2).strip()
            continue
        match = _LABEL_RE.match(text)
        if match is None:
            continue
        label = _norm(match.group(1))
        value = match.group(2).strip()
        if not value:
            continue
        if label in ("task id", "taskid"):
            continue
        if label in found:
            _fail("remove the duplicate " + label + " label")
        found[label] = value
    return found


def parse_brief(task, lines):
    sections = _sections(lines)
    cue = sections.pop("task", None)
    if cue is None:
        _fail("copy the Task cue line from the brief")
    if cue != CUE[task]:
        others = [other for other in TASK_IDS if CUE[other] == cue and other != task]
        if len(others) == 1:
            _fail("copied lines match " + others[0] + " keys, set task_id to " + others[0])
        _fail("the Task cue does not match this task's table row")
    signature = frozenset(sections)
    if signature != TASK_SIGNATURES[task]:
        others = [other for other in TASK_IDS if other != task and TASK_SIGNATURES[other] == signature]
        if len(others) == 1:
            _fail("copied lines match " + others[0] + " keys, set task_id to " + others[0])
        _fail("the copied lines do not match this task's key signature")
    entity = sections["entity"]
    if not 1 <= len(entity) <= 64 or "|" in entity:
        _fail("every entity must be one short name")
    if not all(32 <= ord(ch) < 127 for ch in entity):
        _fail("every copied value must be plain ASCII")
    stamp = _iso(sections["date"], "date")
    params = _parse_params(sections[PARAM_LABEL[task]], task)
    records = _parse_records(sections[DATA_LABEL[task]], DATA_WIDTH[task])
    return {
        "task": task,
        "entity": entity,
        "date": stamp.isoformat(),
        "params": params,
        "records": records,
        "cue": cue,
    }


def _parse_params(text, task):
    params = {}
    for token in str(text).split():
        if "=" not in token:
            _fail("every parameter must be name=value")
        name, value = token.split("=", 1)
        name = name.strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in params:
            _fail("remove the duplicate parameter name")
        params[name] = int(value) if _INT_RE.fullmatch(value) else value
    if set(params) != set(PARAM_NAMES[task]):
        _fail("use exactly the parameter names this task declares")
    return params


def _parse_records(text, width):
    records = []
    for part in str(text).split(";"):
        piece = part.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) != width or any(not field for field in fields):
            _fail("every data record must hold exactly " + str(width) + " fields")
        records.append(tuple(fields))
    if not 1 <= len(records) <= 12:
        _fail("the brief data line must hold between one and twelve records")
    return records


# ---------------------------------------------------------------- 1. booth


def _solve_booth(doc):
    hours = _dec(doc["params"]["hours"], "sla hours")
    if hours <= 0:
        _fail("sla hours must be positive")
    buckets = {tier: {"scans": 0, "followed": 0, "within": 0} for tier in _TIER_ORDER}
    missing = 0
    late = 0
    breaches = []
    for badge, tier, scan_raw, reply_raw in doc["records"]:
        if tier not in buckets:
            _fail("every scan tier must be Hot, Warm or Cold")
        scan = _dec(scan_raw, "scan hour")
        if scan < 0:
            _fail("scan hour must not be negative")
        bucket = buckets[tier]
        bucket["scans"] += 1
        if reply_raw.lower() == "none":
            missing += 1
            breaches.append(badge)
            continue
        reply = _dec(reply_raw, "reply hour")
        if reply < scan:
            _fail("a reply hour must not precede its scan hour")
        bucket["followed"] += 1
        if reply - scan <= hours:
            bucket["within"] += 1
        else:
            late += 1
            breaches.append(badge)
    tiers = [
        {
            "tier": tier,
            "scans": buckets[tier]["scans"],
            "followed": buckets[tier]["followed"],
            "within": buckets[tier]["within"],
            "pct": _pct(buckets[tier]["within"], buckets[tier]["scans"], 1) if buckets[tier]["scans"] else "0.0",
        }
        for tier in _TIER_ORDER
    ]
    scans = sum(bucket["scans"] for bucket in buckets.values())
    followed = sum(bucket["followed"] for bucket in buckets.values())
    within = sum(bucket["within"] for bucket in buckets.values())
    result = {
        "tiers": tiers,
        "counts": {"scans": scans, "followed": followed, "within": within, "missing": missing, "late": late},
        "breach_ids": breaches,
        "overall_pct": _pct(within, scans, 1),
    }
    tie = {
        "tier_sum": sum(row["scans"] for row in tiers) == len(doc["records"]),
        "breach_sum": len(breaches) == missing + late,
        "within_sum": within == sum(row["within"] for row in tiers),
    }
    return result, tie


# ---------------------------------------------------------------- 2. bopis


def _solve_bopis(doc):
    ready_sla = _int(doc["params"]["ready_min"], "ready minutes")
    hold_days = _int(doc["params"]["hold_days"], "hold days")
    if ready_sla <= 0 or hold_days <= 0:
        _fail("the ready minutes and hold days must be positive")
    rows = []
    counts = {"orders": 0, "ready_ok": 0, "ready_late": 0, "picked": 0, "open": 0, "due": 0, "expired": 0}
    for order, place_raw, ready_raw, day_raw, picked_raw in doc["records"]:
        place = _dec(place_raw, "placed hour")
        ready = _dec(ready_raw, "ready hour")
        minutes = (ready - place) * 60
        if minutes < 0 or minutes != minutes.to_integral_value():
            _fail("every order needs a whole ready minute count")
        minutes = int(minutes)
        pickup_day = _int(day_raw, "pickup day")
        if pickup_day < 0:
            _fail("pickup day must not be negative")
        picked = picked_raw.lower()
        if picked not in ("yes", "no"):
            _fail("every order picked flag must be yes or no")
        left = hold_days - pickup_day
        if picked == "yes":
            status = "picked"
        elif left < 0:
            status = "expired"
        elif left <= 1:
            status = "due"
        else:
            status = "open"
        counts["orders"] += 1
        counts["ready_ok" if minutes <= ready_sla else "ready_late"] += 1
        counts[status] += 1
        rows.append({
            "id": order,
            "ready_min": minutes,
            "ready_sla": minutes <= ready_sla,
            "pickup_day": pickup_day,
            "days_left": left,
            "status": status,
        })
    result = {"orders": rows, "counts": counts, "ready_pct": _pct(counts["ready_ok"], counts["orders"], 1)}
    tie = {
        "status_partition": counts["picked"] + counts["open"] + counts["due"] + counts["expired"] == counts["orders"],
        "ready_partition": counts["ready_ok"] + counts["ready_late"] == counts["orders"],
        "days_tie": all(row["days_left"] == hold_days - row["pickup_day"] for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 3. containment


def _solve_containment(doc):
    days = _int(doc["params"]["days"], "window days")
    if days <= 0:
        _fail("window days must be positive")
    batches = []
    totals = {"total": 0, "self": 0, "esc": 0, "aban": 0}
    for label, total_raw, self_raw, esc_raw, aban_raw in doc["records"]:
        total = _int(total_raw, "batch total")
        served = _int(self_raw, "self served")
        escalated = _int(esc_raw, "escalated")
        abandoned = _int(aban_raw, "abandoned")
        if min(total, served, escalated, abandoned) < 0:
            _fail("session counts must not be negative")
        if served + escalated + abandoned != total:
            _fail("every batch must prove self plus escalated plus abandoned equals total")
        batches.append({
            "batch": label,
            "total": total,
            "self": served,
            "esc": escalated,
            "aban": abandoned,
            "pct": _pct(served, total, 1),
        })
        totals["total"] += total
        totals["self"] += served
        totals["esc"] += escalated
        totals["aban"] += abandoned
    result = {"batches": batches, "totals": totals, "containment_pct": _pct(totals["self"], totals["total"], 1)}
    tie = {
        "sum_eq_total": all(row["self"] + row["esc"] + row["aban"] == row["total"] for row in batches),
        "parts_sum": totals["self"] + totals["esc"] + totals["aban"] == totals["total"],
        "batch_totals": sum(row["total"] for row in batches) == totals["total"],
    }
    return result, tie


# ---------------------------------------------------------------- 4. fsm


def _solve_fsm(doc):
    start = doc["params"]["start"].strip()
    allowed = {part.strip() for part in str(doc["params"]["terminals"]).split(",") if part.strip()}
    if not start or not allowed:
        _fail("the flow needs a start node and at least one terminal name")
    edges = []
    nodes = {start}
    outgoing = {}
    incoming = {}
    for (record,) in doc["records"]:
        if record.count(":") != 1:
            _fail("every edge must hold one from:to pair")
        source, target = (part.strip() for part in record.split(":"))
        if not source or not target:
            _fail("every edge must name both nodes")
        edges.append((source, target))
        nodes.update((source, target))
        outgoing.setdefault(source, []).append(target)
        incoming.setdefault(target, []).append(source)
    terminal = sorted(node for node in nodes if node not in outgoing)
    seen = {start}
    stack = [start]
    while stack:
        node = stack.pop()
        for target in outgoing.get(node, []):
            if target not in seen:
                seen.add(target)
                stack.append(target)
    reachable = sorted(seen)
    unreachable = sorted(nodes - seen)
    good = seen & allowed
    back = set(good)
    stack = sorted(good)
    while stack:
        node = stack.pop()
        for source in incoming.get(node, []):
            if source not in back:
                back.add(source)
                stack.append(source)
    dead_loops = sorted(node for node in seen if node not in back)
    result = {
        "nodes": len(nodes),
        "edge_count": len(edges),
        "reachable": reachable,
        "unreachable": unreachable,
        "terminals": terminal,
        "terminal_ok": all(node in allowed for node in terminal),
        "dead_loops": dead_loops,
    }
    tie = {
        "node_partition": len(reachable) + len(unreachable) == len(nodes),
        "start_reachable": start in seen,
        "edge_targets_known": all(source in nodes and target in nodes for source, target in edges),
    }
    return result, tie


# ---------------------------------------------------------------- 5. bpo


def _solve_bpo(doc):
    hour_cents = _int(doc["params"]["hour_cents"], "hour rate")
    res_cents = _int(doc["params"]["res_cents"], "resolution rate")
    target = _dec(doc["params"]["target_pct"], "target pct")
    if hour_cents < 0 or res_cents < 0 or not 0 <= target <= 100:
        _fail("the BPO rates or target pct are out of range")
    lines = []
    totals = {"hours": 0, "resolutions": 0, "billing_cents": 0, "credit_cents": 0, "net_cents": 0}
    weighted = Decimal(0)
    for line_id, hours_raw, res_raw, sla_raw in doc["records"]:
        hours = _int(hours_raw, "line hours")
        resolutions = _int(res_raw, "line resolutions")
        attainment = _dec(sla_raw, "line sla pct")
        if hours < 0 or resolutions < 0 or not 0 <= attainment <= 100:
            _fail("every BPO line must hold nonnegative hours and a 0 to 100 sla pct")
        billing = hours * hour_cents + resolutions * res_cents
        shortfall = target - attainment
        credit = int(_q(Decimal(billing) * max(shortfall, Decimal(0)) / Decimal(100), 0))
        if credit > billing:
            credit = billing
        line = {
            "id": line_id,
            "hours": hours,
            "resolutions": resolutions,
            "sla_pct": _fmt(attainment, 1),
            "billing_cents": billing,
            "credit_cents": credit,
            "net_cents": billing - credit,
        }
        lines.append(line)
        totals["hours"] += hours
        totals["resolutions"] += resolutions
        totals["billing_cents"] += billing
        totals["credit_cents"] += credit
        totals["net_cents"] += billing - credit
        weighted += Decimal(hours) * attainment
    result = {
        "lines": lines,
        "totals": totals,
        "weighted_sla_pct": _fmt(weighted / Decimal(totals["hours"]), 2) if totals["hours"] else "0.00",
    }
    tie = {
        "billing_recompute": all(
            row["billing_cents"] == row["hours"] * hour_cents + row["resolutions"] * res_cents for row in lines
        ),
        "net_tie": totals["net_cents"] == totals["billing_cents"] - totals["credit_cents"],
        "line_sums": sum(row["billing_cents"] for row in lines) == totals["billing_cents"],
    }
    return result, tie


# ---------------------------------------------------------------- 6. domains


def _solve_domains(doc):
    horizon = _int(doc["params"]["horizon_days"], "registrar horizon")
    tls_horizon = _int(doc["params"]["tls_days"], "tls horizon")
    if horizon <= 0 or tls_horizon < 0:
        _fail("the renewal horizons are out of range")
    rows = []
    counts = {"domains": 0, "alerts": 0, "registrar": 0, "tls": 0, "autorenew": 0, "redirect": 0}
    for name, reg_raw, tls_raw, auto_raw, redirect in doc["records"]:
        reg_days = _int(reg_raw, "registrar days")
        tls_days = _int(tls_raw, "tls days")
        if tls_days < 0:
            _fail("tls days must not be negative")
        auto = auto_raw.lower()
        if auto not in ("yes", "no"):
            _fail("every autorenew flag must be yes or no")
        flags = []
        if reg_days < horizon:
            flags.append("registrar")
        if tls_days < tls_horizon:
            flags.append("tls")
        if auto == "no":
            flags.append("autorenew")
        if redirect.lower() != "ok":
            flags.append("redirect")
        rows.append({"domain": name, "registrar_days": reg_days, "tls_days": tls_days, "flags": flags})
        counts["domains"] += 1
        for flag in flags:
            counts[flag] += 1
        if flags:
            counts["alerts"] += 1
    result = {"domains": rows, "counts": counts}
    tie = {
        "alerts_union": counts["alerts"] == len([row for row in rows if row["flags"]]),
        "flag_sum": sum(len(row["flags"]) for row in rows)
        == counts["registrar"] + counts["tls"] + counts["autorenew"] + counts["redirect"],
        "domain_count": len(rows) == len(doc["records"]),
    }
    return result, tie


# ---------------------------------------------------------------- 7. wcag


def _luminance(color, label):
    if _HEX_RE.fullmatch(color) is None:
        _fail("every brand color must be a six digit hex value")
    channels = [int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)]

    def linear(value):
        base = value / 255.0
        return base / 12.92 if base <= 0.04045 else ((base + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(channels[0]) + 0.7152 * linear(channels[1]) + 0.0722 * linear(channels[2])


def _solve_wcag(doc):
    aa = _dec(doc["params"]["aa"], "aa level")
    aaa = _dec(doc["params"]["aaa"], "aaa level")
    if not 0 < aa < aaa:
        _fail("the WCAG levels must be positive and ordered")
    pairs = []
    fail_aa = []
    for name, fg, bg in doc["records"]:
        front = _luminance(fg, "foreground")
        back = _luminance(bg, "background")
        ratio = (max(front, back) + 0.05) / (min(front, back) + 0.05)
        value = _q(Decimal(str(ratio)), 2)
        pairs.append({
            "pair": name,
            "fg": fg,
            "bg": bg,
            "fg_lum": _fmt(Decimal(str(front)), 4),
            "bg_lum": _fmt(Decimal(str(back)), 4),
            "ratio": format(value, "f"),
            "pass_aa": value >= aa,
            "pass_aaa": value >= aaa,
        })
        if value < aa:
            fail_aa.append(name)
    result = {
        "pairs": pairs,
        "counts": {"pairs": len(pairs), "pass_aa": len(pairs) - len(fail_aa), "fail_aa": len(fail_aa)},
        "fail_aa": fail_aa,
    }
    tie = {
        "ratio_order": all(Decimal(row["ratio"]) >= 1 for row in pairs),
        "pass_tie": all(row["pass_aa"] == (Decimal(row["ratio"]) >= aa) for row in pairs),
        "counts_sum": result["counts"]["pass_aa"] + result["counts"]["fail_aa"] == len(pairs),
    }
    return result, tie


# ---------------------------------------------------------------- 8. ppc


def _solve_ppc(doc):
    pause_paid = _int(doc["params"]["pause_paid"], "pause paid clicks")
    rival_min = _int(doc["params"]["rival_min"], "rival threshold")
    if pause_paid < 0 or rival_min < 1:
        _fail("the PPC cycle rules are out of range")
    periods = []
    pause_days = active_days = pause_clicks = active_clicks = 0
    rival_clicks = zero_clicks = 0
    for period_id, days_raw, organic_raw, paid_raw, rivals_raw in doc["records"]:
        days = _int(days_raw, "period days")
        organic = _int(organic_raw, "organic clicks")
        paid = _int(paid_raw, "paid clicks")
        rivals = _int(rivals_raw, "rival bidders")
        if min(days, organic, paid, rivals) < 0:
            _fail("period values must not be negative")
        if days == 0:
            _fail("a period needs at least one day")
        clicks = organic + paid
        paused = paid == pause_paid
        if not paused and paid < pause_paid:
            _fail("a paid click count cannot sit below the pause level")
        periods.append({
            "period": period_id,
            "days": days,
            "clicks": clicks,
            "per_day": _fmt(Decimal(clicks) / Decimal(days), 2),
            "pause": paused,
        })
        if paused:
            pause_days += days
            pause_clicks += clicks
            if rivals >= rival_min:
                rival_clicks += clicks
            else:
                zero_clicks += clicks
        else:
            active_days += days
            active_clicks += clicks
    if not pause_days or not active_days:
        _fail("a PPC brief needs both pause and active periods")
    pause_rate = Decimal(pause_clicks) / Decimal(pause_days)
    active_rate = Decimal(active_clicks) / Decimal(active_days)
    result = {
        "periods": periods,
        "pause_days": pause_days,
        "active_days": active_days,
        "pause_per_day": _fmt(pause_rate, 2),
        "active_per_day": _fmt(active_rate, 2),
        "uplift_pct": _fmt((pause_rate - active_rate) * Decimal(100) / active_rate, 2),
        "rival_split": {
            "rival_clicks": rival_clicks,
            "zero_clicks": zero_clicks,
            "rival_share_pct": _pct(rival_clicks, pause_clicks, 1),
        },
    }
    tie = {
        "days_partition": pause_days + active_days == sum(row["days"] for row in periods),
        "clicks_tie": pause_clicks + active_clicks == sum(row["clicks"] for row in periods),
        "split_tie": rival_clicks + zero_clicks == pause_clicks,
    }
    return result, tie


# ---------------------------------------------------------------- 9. sov


def _canon_url(raw):
    text = raw.strip().lower()
    for prefix in ("https://", "http://"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    if text.startswith("www."):
        text = text[4:]
    for mark in ("?", "#"):
        text = text.split(mark, 1)[0]
    return text


def _solve_sov(doc):
    if str(doc["params"]["dedupe"]).lower() != "headline+url":
        _fail("this task dedupes on headline+url")
    seen = set()
    mentions = []
    brands = {}
    duplicates = 0
    for brand, headline, url in doc["records"]:
        canonical = _canon_url(url)
        key = (headline.strip().lower(), canonical)
        duplicate = key in seen
        seen.add(key)
        if duplicate:
            duplicates += 1
            continue
        mentions.append({
            "brand": brand,
            "headline": headline,
            "url": url,
            "canonical_url": canonical,
            "duplicate": False,
        })
        brands[brand] = brands.get(brand, 0) + 1
    unique_total = len(mentions)
    if unique_total == 0:
        _fail("the mention brief needs at most one duplicate per unique item")
    table = [
        {"brand": brand, "mentions": brands[brand], "sov_pct": _pct(brands[brand], unique_total, 2)}
        for brand in sorted(brands)
    ]
    result = {
        "mentions": mentions,
        "brands": table,
        "unique_total": unique_total,
        "duplicate_count": duplicates,
    }
    tie = {
        "dedupe_tie": unique_total + duplicates == len(doc["records"]),
        "brand_sum": sum(row["mentions"] for row in table) == unique_total,
        "unique_positive": unique_total > 0,
    }
    return result, tie


# ---------------------------------------------------------------- 10. style


def _solve_style(doc):
    bans = [part.strip() for part in str(doc["params"]["bans"]).split(",") if part.strip()]
    brand = doc["params"]["brand"].strip()
    if not bans or not brand:
        _fail("the style brief needs banned terms and a brand name")
    brand_re = re.compile(re.escape(brand), re.I)
    rows = []
    counts = {"sections": 0, "banned": 0, "casing": 0, "trademark_missing": 0, "markdown": 0, "mentions": 0, "brand_ok": 0}
    for section, text in doc["records"]:
        hits = []
        for term in bans:
            if re.search(r"(?i)(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None:
                hits.append(term)
        casing = []
        missing = 0
        mentions = 0
        for match in brand_re.finditer(text):
            mentions += 1
            found = match.group(0)
            tagged = text[match.end():match.end() + 4] == "(TM)"
            if found != brand and found not in casing:
                casing.append(found)
            if not tagged:
                missing += 1
        marks = []
        if text.count("**") % 2:
            marks.append("bold")
        if text.count("[") != text.count("]"):
            marks.append("brackets")
        if text.count("`") % 2:
            marks.append("code")
        rows.append({
            "section": section,
            "banned": hits,
            "casing": casing,
            "trademark_missing": missing,
            "markdown": marks,
        })
        counts["sections"] += 1
        counts["banned"] += len(hits)
        counts["casing"] += len(casing)
        counts["trademark_missing"] += missing
        counts["markdown"] += len(marks)
        counts["mentions"] += mentions
        counts["brand_ok"] += mentions - missing
    clean = not (counts["banned"] or counts["casing"] or counts["trademark_missing"] or counts["markdown"])
    result = {"sections": rows, "counts": counts, "clean": clean}
    tie = {
        "brand_tie": counts["brand_ok"] + counts["trademark_missing"] == counts["mentions"],
        "clean_rule": clean == (counts["banned"] == 0 and counts["trademark_missing"] == 0 and counts["markdown"] == 0),
        "section_sum": counts["sections"] == len(doc["records"]),
    }
    return result, tie


# ---------------------------------------------------------------- 11. burner


def _mash(name):
    letters = re.sub(r"[^a-z]", "", name.lower())
    if len(letters) < 3:
        return True
    if not re.search(r"[aeiou]", letters):
        return True
    return re.search(r"(.)\1\1", letters) is not None


def _bogon(ip):
    parts = ip.strip().split(".")
    if len(parts) != 4 or any(not part.isdigit() or int(part) > 255 for part in parts):
        return True
    first, second = int(parts[0]), int(parts[1])
    return (
        first in (0, 10, 127)
        or (first == 169 and second == 254)
        or (first == 172 and 16 <= second <= 31)
        or (first == 192 and second == 168)
        or (first == 100 and 64 <= second <= 127)
    )


def _solve_burner(doc):
    disposable = {part.strip().lower() for part in str(doc["params"]["disposable"]).split(",") if part.strip()}
    test_rule = _int(doc["params"]["test"], "test rule")
    if not disposable or test_rule not in (0, 1):
        _fail("the quarantine rules are out of range")
    rows = []
    counts = {"leads": 0, "quarantined": 0, "routed": 0, "disposable": 0, "test_alias": 0, "mash": 0, "bogon": 0}
    for email, name, ip in doc["records"]:
        if email.count("@") != 1:
            _fail("every lead needs one email address")
        local, domain = email.split("@")
        if not local or not domain:
            _fail("every lead needs a local part and a domain")
        domain = domain.lower()
        flags = []
        if domain in disposable:
            flags.append("disposable")
        words = re.findall(r"[a-z]+", name.lower())
        if test_rule and ("+test" in local.lower() or "test" in words):
            flags.append("test_alias")
        if _mash(name):
            flags.append("mash")
        if _bogon(ip):
            flags.append("bogon")
        verdict = "quarantine" if flags else "route"
        rows.append({"email": email, "domain": domain, "flags": flags, "verdict": verdict})
        counts["leads"] += 1
        counts["quarantined" if verdict == "quarantine" else "routed"] += 1
        for flag in flags:
            counts[flag] += 1
    result = {"leads": rows, "counts": counts}
    tie = {
        "verdict_tie": counts["quarantined"] + counts["routed"] == counts["leads"],
        "flag_sum": sum(len(row["flags"]) for row in rows)
        == counts["disposable"] + counts["test_alias"] + counts["mash"] + counts["bogon"],
        "domain_echo": all(row["domain"] == row["email"].split("@")[1].lower() for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 12. tco


def _solve_tco(doc):
    params = doc["params"]
    weeks = _int(params["weeks"], "build weeks")
    week_cents = _int(params["week_cents"], "week cost")
    fte = _dec(params["fte"], "maintenance fte")
    fte_cents = _int(params["fte_cents"], "fte cost")
    cloud_mo = _int(params["cloud_mo"], "cloud cost")
    if weeks < 0 or week_cents < 0 or fte < 0 or fte_cents < 0 or cloud_mo < 0:
        _fail("the build assumptions must not be negative")
    license_cents, seats_raw, growth_raw, seat_cents_raw = doc["records"][0]
    license_cents = _int(license_cents, "license")
    seats = _int(seats_raw, "seats")
    growth = _dec(growth_raw, "seat growth")
    seat_cents = _int(seat_cents_raw, "seat price")
    if license_cents < 0 or seats < 0 or seat_cents < 0:
        _fail("the vendor quote must not be negative")
    years = []
    for year in range(1, 4):
        grown = int(_q(Decimal(seats) * (Decimal(1) + growth / Decimal(100)) ** (year - 1), 0))
        annual = license_cents + grown * seat_cents
        years.append({"year": year, "seats": grown, "cents": annual})
    vendor_total = sum(row["cents"] for row in years)
    one_time = weeks * week_cents
    annual = int(_q(fte * fte_cents + Decimal(cloud_mo) * Decimal(12), 0))
    build_total = one_time + annual * 3
    diff = vendor_total - build_total
    result = {
        "vendor": {"years": years, "total_cents": vendor_total},
        "build": {"one_time_cents": one_time, "annual_cents": annual, "total_cents": build_total},
        "diff_cents": diff,
        "cheaper": "vendor" if diff < 0 else ("build" if diff > 0 else "tie"),
    }
    tie = {
        "three_years": len(years) == 3,
        "vendor_tie": vendor_total == sum(row["cents"] for row in years),
        "build_tie": build_total == one_time + annual * 3,
    }
    return result, tie


# ---------------------------------------------------------------- 13. buybox


def _solve_buybox(doc):
    if str(doc["params"]["basis"]).lower() != "landed":
        _fail("this task ranks on the landed price")
    order = []
    groups = {}
    for offer, asin, seller, item_raw, ship_raw in doc["records"]:
        item = _int(item_raw, "item cents")
        ship = _int(ship_raw, "shipping cents")
        if item < 0 or ship < 0:
            _fail("offer prices must not be negative")
        if asin not in groups:
            groups[asin] = []
            order.append(asin)
        groups[asin].append((offer, seller, item, ship))
    asins = []
    sellers = {}
    offer_count = 0
    for asin in order:
        ranked = sorted(groups[asin], key=lambda row: (row[2] + row[3], row[2], row[1], row[0]))
        winner = ranked[0][0]
        winner_landed = ranked[0][2] + ranked[0][3]
        offers = []
        for rank, (offer, seller, item, ship) in enumerate(ranked, start=1):
            landed = item + ship
            offers.append({
                "offer": offer,
                "seller": seller,
                "landed_cents": landed,
                "rank": rank,
                "gap_cents": landed - winner_landed,
            })
            stat = sellers.setdefault(seller, {"seller": seller, "offers": 0, "wins": 0})
            stat["offers"] += 1
            if rank == 1:
                stat["wins"] += 1
            offer_count += 1
        asins.append({"asin": asin, "winner": winner, "offers": offers})
    table = [
        {
            "seller": stat["seller"],
            "offers": stat["offers"],
            "wins": stat["wins"],
            "win_pct": _pct(stat["wins"], stat["offers"], 1),
        }
        for stat in sorted(sellers.values(), key=lambda row: row["seller"])
    ]
    result = {"asins": asins, "sellers": table, "offer_count": offer_count}
    tie = {
        "winner_zero_gap": all(row["offers"][0]["gap_cents"] == 0 for row in asins),
        "seller_tie": sum(row["offers"] for row in table) == offer_count,
        "rank_order": all([offer["rank"] for offer in row["offers"]] == list(range(1, len(row["offers"]) + 1)) for row in asins),
    }
    return result, tie


# ---------------------------------------------------------------- 14. committee


def _solve_committee(doc):
    stage_min = _int(doc["params"]["stage_min"], "stage minimum")
    if stage_min < 1:
        _fail("the stage minimum must be positive")
    rows = []
    counts = {"deals": 0, "late_stage": 0, "gaps": 0, "single_threaded": 0}
    for deal, stage_raw, eb_raw, ch_raw, te_raw in doc["records"]:
        stage = _int(stage_raw, "deal stage")
        flags = {"EB": _true_flag(eb_raw), "CH": _true_flag(ch_raw), "TE": _true_flag(te_raw)}
        present = sum(1 for value in flags.values() if value)
        missing = [role for role in _ROLE_ORDER if not flags[role]]
        late = stage >= stage_min
        single = late and present <= 1
        gap = late and bool(missing)
        rows.append({
            "deal": deal,
            "stage": stage,
            "roles": {role: flags[role] for role in _ROLE_ORDER},
            "missing": missing,
            "late_stage": late,
            "single_threaded": single,
            "gap": gap,
        })
        counts["deals"] += 1
        counts["late_stage"] += 1 if late else 0
        counts["gaps"] += 1 if gap else 0
        counts["single_threaded"] += 1 if single else 0
    result = {"deals": rows, "counts": counts}
    tie = {
        "gap_implies_late": all(row["gap"] == (row["late_stage"] and bool(row["missing"])) for row in rows),
        "roles_tie": all(sum(1 for value in row["roles"].values() if value) + len(row["missing"]) == 3 for row in rows),
        "gap_count": counts["gaps"] == len([row for row in rows if row["gap"]]),
    }
    return result, tie


# ---------------------------------------------------------------- 15. bxgy


def _solve_bxgy(doc):
    buy = _int(doc["params"]["buy"], "buy count")
    free = _int(doc["params"]["get"], "get count")
    pct = _dec(doc["params"]["pct"], "discount pct")
    if buy <= 0 or free <= 0 or not 0 <= pct <= 100:
        _fail("the BXGY rule is out of range")
    items = []
    units = []
    total_units = 0
    subtotal = 0
    for index, (item, unit_raw, qty_raw) in enumerate(doc["records"]):
        unit_cents = _int(unit_raw, "unit cents")
        qty = _int(qty_raw, "quantity")
        if unit_cents < 0 or qty <= 0:
            _fail("every cart line needs a price and a positive quantity")
        items.append({"item": item, "unit_cents": unit_cents, "qty": qty, "free": 0})
        subtotal += unit_cents * qty
        total_units += qty
        for _ in range(qty):
            units.append((unit_cents, index))
    free_total = (total_units // buy) * free
    if free_total > total_units:
        free_total = total_units
    for _, index in sorted(units)[:free_total]:
        items[index]["free"] += 1
    lines = []
    discount_total = 0
    for row in items:
        discount = int(_q(Decimal(row["unit_cents"]) * pct / Decimal(100), 0)) * row["free"]
        if discount > row["unit_cents"] * row["qty"]:
            _fail("a line discount cannot exceed its own subtotal")
        lines.append({
            "item": row["item"],
            "unit_cents": row["unit_cents"],
            "qty": row["qty"],
            "line_total_cents": row["unit_cents"] * row["qty"],
            "free_units": row["free"],
            "discount_cents": discount,
        })
        discount_total += discount
    result = {
        "free_units": free_total,
        "lines": lines,
        "subtotal_cents": subtotal,
        "discount_cents": discount_total,
        "total_cents": subtotal - discount_total,
    }
    tie = {
        "units_tie": sum(row["free_units"] for row in lines) == free_total
        and all(row["free_units"] <= row["qty"] for row in lines),
        "discount_tie": sum(row["discount_cents"] for row in lines) == discount_total,
        "cents_tie": subtotal - discount_total == result["total_cents"],
    }
    return result, tie


# ---------------------------------------------------------------- 16. cab


def _solve_cab(doc):
    params = doc["params"]
    arr_min = _int(params["arr_min"], "arr floor")
    nps_min = _int(params["nps_min"], "nps floor")
    tenure_mo = _int(params["tenure_mo"], "tenure floor")
    if arr_min < 0 or not 0 <= nps_min <= 10 or tenure_mo < 0:
        _fail("the CAB rules are out of range")
    rows = []
    invited = []
    counts = {"accounts": 0, "invited": 0, "rejected": 0}
    for account, arr_raw, nps_raw, tenure_raw, sev_raw in doc["records"]:
        arr = _int(arr_raw, "account arr")
        nps = _int(nps_raw, "account nps")
        tenure = _int(tenure_raw, "account tenure")
        sev1 = _int(sev_raw, "sev1 count")
        if arr < 0 or not 0 <= nps <= 10 or tenure < 0 or sev1 < 0:
            _fail("account values are out of range")
        failures = []
        if arr < arr_min:
            failures.append("arr")
        if nps < nps_min:
            failures.append("nps")
        if tenure < tenure_mo:
            failures.append("tenure")
        if sev1 > 0:
            failures.append("sev1")
        rows.append({
            "account": account,
            "arr": arr,
            "nps": nps,
            "tenure_mo": tenure,
            "sev1": sev1,
            "failures": failures,
            "invited": not failures,
        })
        counts["accounts"] += 1
        if failures:
            counts["rejected"] += 1
        else:
            invited.append(account)
            counts["invited"] += 1
    result = {"accounts": rows, "invited": invited, "counts": counts}
    tie = {
        "invite_partition": counts["invited"] + counts["rejected"] == counts["accounts"],
        "failure_tie": counts["rejected"] == len([row for row in rows if row["failures"]]),
        "invited_tie": invited == [row["account"] for row in rows if row["invited"]],
    }
    return result, tie


# ---------------------------------------------------------------- 17. tally


def _solve_tally(doc):
    seats = _int(doc["params"]["seats"], "seat count")
    method = str(doc["params"]["method"]).lower()
    if seats != 1 or method != "borda+irv":
        _fail("this tally runs one seat by Borda then IRV")
    ballots = []
    candidates = set()
    for (record,) in doc["records"]:
        if record.count(":") != 1:
            _fail("every ballot must hold a label and one ranking")
        label, ranking = record.split(":")
        names = [name.strip() for name in ranking.split(",")]
        if len(names) < 2 or len(set(names)) != len(names):
            _fail("every ballot must rank distinct candidates")
        ballots.append((label.strip(), names))
        candidates.update(names)
    ordered = sorted(candidates)
    everyone = set(ordered)
    for _, names in ballots:
        if set(names) != everyone:
            _fail("every ballot must rank every candidate exactly once")
    points = {name: 0 for name in ordered}
    for _, names in ballots:
        for place, name in enumerate(names):
            points[name] += len(ordered) - place
    borda = [{"candidate": name, "points": points[name]} for name in sorted(ordered, key=lambda n: (-points[n], n))]
    eliminated = set()
    rounds = []
    winner = None
    remaining = list(ordered)
    while True:
        if len(remaining) == 1:
            winner = remaining[0]
            break
        tally = {name: 0 for name in remaining}
        for _, names in ballots:
            choice = next((name for name in names if name not in eliminated), None)
            if choice is not None:
                tally[choice] += 1
        leader = max(remaining, key=lambda n: (tally[n], n))
        if tally[leader] * 2 > len(ballots):
            winner = leader
            rounds.append({"round": len(rounds) + 1, "counts": {name: tally[name] for name in sorted(tally)}, "eliminated": None})
            break
        low = min(remaining, key=lambda n: (tally[n], n))
        eliminated.add(low)
        remaining = [name for name in remaining if name != low]
        rounds.append({"round": len(rounds) + 1, "counts": {name: tally[name] for name in sorted(tally)}, "eliminated": low})
    result = {
        "candidates": ordered,
        "borda": borda,
        "irv": {"rounds": rounds, "winner": winner},
        "ballot_count": len(ballots),
    }
    tie = {
        "borda_tie": sum(row["points"] for row in borda) == len(ballots) * len(ordered) * (len(ordered) + 1) // 2,
        "rank_tie": all(sorted(names) == ordered for _, names in ballots),
        "winner_known": winner is not None,
    }
    return result, tie


# ---------------------------------------------------------------- 18. cadence


HOLIDAYS = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-05-25", "2026-06-19",
    "2026-07-03", "2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-05-31", "2027-06-18",
    "2027-07-05", "2027-09-06", "2027-10-11", "2027-11-11", "2027-11-25", "2027-12-24",
}


def _solve_cadence(doc):
    country = str(doc["params"]["country"]).upper()
    send = str(doc["params"]["send"])
    if country != "US":
        _fail("this calendar covers US federal holidays")
    if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", send) is None:
        _fail("the send time must use HH:MM")
    items = []
    shifted = 0
    for queue_id, day_raw in doc["records"]:
        start = _iso(day_raw, "queued date")
        current = start
        reason = "ok"
        while current.weekday() >= 5 or current.isoformat() in HOLIDAYS:
            if reason == "ok":
                reason = "weekend" if current.weekday() >= 5 else "holiday"
            current += timedelta(days=1)
        move = (current - start).days
        if move:
            shifted += 1
        items.append({
            "id": queue_id,
            "original": start.isoformat(),
            "sent": current.isoformat(),
            "days_shifted": move,
            "reason": reason,
        })
    result = {"queue": items, "counts": {"queued": len(items), "shifted": shifted}}
    tie = {
        "weekday_out": all(date.fromisoformat(row["sent"]).weekday() < 5 for row in items),
        "holiday_out": all(row["sent"] not in HOLIDAYS for row in items),
        "monotonic": all(date.fromisoformat(row["sent"]) >= date.fromisoformat(row["original"]) for row in items),
    }
    return result, tie


# ---------------------------------------------------------------- 19. coaching


def _business_days(start, end):
    if end <= start:
        return 0
    total = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() < 5:
            total += 1
    return total


def _solve_coaching(doc):
    reviews = _int(doc["params"]["reviews"], "required reviews")
    days = _int(doc["params"]["days"], "sla days")
    if reviews <= 0 or days <= 0:
        _fail("the coaching rules must be positive")
    rows = []
    counts = {"calls": 0, "on_time": 0, "late": 0, "missing": 0}
    weeks = {}
    base = _iso(doc["date"], "date")
    for call, rep, recorded_raw, reviewed_raw in doc["records"]:
        recorded = _flex_day(recorded_raw, base, "recorded date")
        counts["calls"] += 1
        if reviewed_raw.lower() == "none":
            status = "missing"
            business = None
            reviewed = None
            counts["missing"] += 1
        else:
            reviewed = _flex_day(reviewed_raw, base, "reviewed date")
            business = _business_days(recorded, reviewed)
            status = "on_time" if business <= days else "late"
            counts[status] += 1
        year, week, _ = recorded.isocalendar()
        key = (rep, "%04d-W%02d" % (year, week))
        weeks.setdefault(key, 0)
        if status == "on_time":
            weeks[key] += 1
        rows.append({
            "call": call,
            "rep": rep,
            "recorded": recorded.isoformat(),
            "reviewed": reviewed.isoformat() if reviewed else "none",
            "biz_days": business,
            "status": status,
        })
    table = [
        {"rep": key[0], "week": key[1], "on_time": weeks[key], "met": weeks[key] >= reviews}
        for key in sorted(weeks)
    ]
    result = {"reviews": rows, "rep_weeks": table, "counts": counts}
    tie = {
        "review_tie": counts["on_time"] + counts["late"] + counts["missing"] == counts["calls"],
        "week_tie": sum(row["on_time"] for row in table) == counts["on_time"],
        "met_rule": all(row["met"] == (row["on_time"] >= reviews) for row in table),
    }
    return result, tie


# ---------------------------------------------------------------- 20. competitor


def _solve_competitor(doc):
    aliases = {}
    for group in str(doc["params"]["aliases"]).split(";"):
        piece = group.strip()
        if not piece:
            continue
        if ":" not in piece:
            _fail("every alias group must hold a canonical:alias list pair")
        canonical, rest = piece.split(":", 1)
        canonical = canonical.strip()
        names = [name.strip() for name in rest.split(",") if name.strip()]
        if not canonical or not names:
            _fail("every alias group needs a canonical name and aliases")
        aliases[canonical] = names
    if not aliases:
        _fail("the competitor brief needs at least one alias group")
    mentions = []
    for call, stamp, speaker, quote in doc["records"]:
        found = []
        for canonical in sorted(aliases):
            for alias in aliases[canonical]:
                if re.search(r"(?i)(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", quote) is not None:
                    found.append((canonical, alias))
                    break
        if not found:
            _fail("every hit record must name a competitor alias")
        for canonical, alias in found:
            mentions.append({
                "call": call,
                "ts": stamp,
                "speaker": speaker,
                "competitor": canonical,
                "alias": alias,
                "quote": quote,
            })
    counts = {}
    for row in mentions:
        counts[row["competitor"]] = counts.get(row["competitor"], 0) + 1
    table = [{"name": name, "count": counts[name]} for name in sorted(counts)]
    calls = sorted({row["call"] for row in mentions})
    result = {"mentions": mentions, "competitors": table, "mention_count": len(mentions), "calls": calls}
    tie = {
        "count_tie": sum(row["count"] for row in table) == len(mentions),
        "call_tie": len(calls) == len({row["call"] for row in mentions}),
        "alias_tie": all(row["alias"].lower() in row["quote"].lower() for row in mentions),
    }
    return result, tie


SOLVERS = {
    "cx-booth-badge-mql-sla-track": _solve_booth,
    "cx-bopis-pickup-sla-audit": _solve_bopis,
    "cx-bot-containment-funnel-tie": _solve_containment,
    "cx-bot-flow-fsm-deadend": _solve_fsm,
    "cx-bpo-vendor-invoice-tieout": _solve_bpo,
    "cx-brand-domain-ssl-renewal": _solve_domains,
    "cx-brand-palette-wcag-check": _solve_wcag,
    "cx-brand-ppc-seo-overlap-calc": _solve_ppc,
    "cx-brand-sov-competitor-rollup": _solve_sov,
    "cx-brand-style-glossary-lint": _solve_style,
    "cx-burner-email-lead-filter": _solve_burner,
    "cx-buy-vs-build-3yr-tco-calc": _solve_tco,
    "cx-buybox-landed-price-rank": _solve_buybox,
    "cx-buying-committee-gap-check": _solve_committee,
    "cx-bxgy-cheapest-prorate-calc": _solve_bxgy,
    "cx-cab-invite-eligibility-qa": _solve_cab,
    "cx-cab-ranked-choice-tally": _solve_tally,
    "cx-cadence-holiday-skip-check": _solve_cadence,
    "cx-call-coaching-sla-audit": _solve_coaching,
    "cx-call-competitor-mention-log": _solve_competitor,
}
# === SHARED-CORE-END ===

# === CHECKER-START ===
SECTIONS = {task: ("params", "record_count", "rows", "result") for task in TASK_IDS}

FIX_EMPTY = "FIX: output is empty"
FIX_JSON = "FIX: output is not valid JSON"
FIX_OBJECT = "FIX: output must be one JSON object"
FIX_KEYS = "FIX: output has extra or missing top-level keys"
FIX_BRIEF = "FIX: the case brief is not a readable two-key card"
FIX_BRIEF_TASK = "FIX: the case brief names an unknown task"
FIX_BRIEF_KEYS = "FIX: the case brief does not match its task key signature"
FIX_TASK_MATCH = "FIX: output task_id does not match the brief"
FIX_ENTITY = "FIX: copied entity does not match the brief"
FIX_DATE = "FIX: copied date does not match the brief"
FIX_ECHO = "FIX: this echoed field does not match the brief"
FIX_RESULT = "FIX: this result block does not match the brief"
FIX_EXPECTED_MISSING = "FIX: the case expected result is missing"


def _parse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _same(left, right):
    return json.dumps(left, sort_keys=True, ensure_ascii=False, default=str) == json.dumps(
        right, sort_keys=True, ensure_ascii=False, default=str
    )


def _issue(issues, message):
    if message not in issues:
        issues.append(message)


def _load_brief(case_input):
    """Parse the case brief card into (task_id, lines) or None."""
    if isinstance(case_input, dict):
        card = case_input
    elif isinstance(case_input, str):
        card = _parse(case_input)
    else:
        card = None
    if not isinstance(card, dict) or set(card) != {"task_id", "lines"}:
        return None
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not isinstance(lines, list) or not lines:
        return None
    if not all(isinstance(line, str) for line in lines):
        return None
    return task_id, lines


def _envelope(task, doc, result, tie):
    return {
        "task_id": task,
        "entity": doc["entity"],
        "date": doc["date"],
        "params": doc["params"],
        "record_count": len(doc["records"]),
        "rows": [record[0] for record in doc["records"]],
        "result": result,
        "tie_out": tie,
    }


def check_runtime(case_input, output_text):
    """Return rule-only FIX lines for a result that disagrees with the brief. Empty means pass."""
    text = output_text.strip() if isinstance(output_text, str) else ""
    if not text:
        return [FIX_EMPTY]
    obj = _parse(text)
    if obj is None:
        return [FIX_JSON]
    if not isinstance(obj, dict):
        return [FIX_OBJECT]
    brief = _load_brief(case_input)
    if brief is None:
        return [FIX_BRIEF]
    task_id, lines = brief
    if task_id not in TASK_IDS:
        return [FIX_BRIEF_TASK]
    try:
        doc = parse_brief(task_id, lines)
    except SkillError:
        return [FIX_BRIEF_KEYS]
    if obj.get("task_id") != task_id:
        return [FIX_TASK_MATCH]
    result, tie = SOLVERS[task_id](doc)
    want = _envelope(task_id, doc, result, tie)
    issues = []
    if not _same(obj.get("entity"), doc["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), doc["date"]):
        _issue(issues, FIX_DATE)
    for key in ("params", "record_count", "rows"):
        if not _same(obj.get(key), want[key]):
            _issue(issues, FIX_ECHO)
    for key in ("result", "tie_out"):
        if not _same(obj.get(key), want[key]):
            _issue(issues, FIX_RESULT)
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    return issues


def _grade(task_id, obj, expected, label):
    problems = []
    for key in ("entity", "date") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: " + label + " has extra or missing top-level keys")
    return problems


def _grade_booth(obj, expected):
    return _grade("cx-booth-badge-mql-sla-track", obj, expected, "booth sla")


def _grade_bopis(obj, expected):
    return _grade("cx-bopis-pickup-sla-audit", obj, expected, "bopis pickup")


def _grade_containment(obj, expected):
    return _grade("cx-bot-containment-funnel-tie", obj, expected, "containment")


def _grade_fsm(obj, expected):
    return _grade("cx-bot-flow-fsm-deadend", obj, expected, "chatbot flow")


def _grade_bpo(obj, expected):
    return _grade("cx-bpo-vendor-invoice-tieout", obj, expected, "bpo invoice")


def _grade_domains(obj, expected):
    return _grade("cx-brand-domain-ssl-renewal", obj, expected, "domain renewal")


def _grade_wcag(obj, expected):
    return _grade("cx-brand-palette-wcag-check", obj, expected, "palette contrast")


def _grade_ppc(obj, expected):
    return _grade("cx-brand-ppc-seo-overlap-calc", obj, expected, "brand ppc")


def _grade_sov(obj, expected):
    return _grade("cx-brand-sov-competitor-rollup", obj, expected, "share of voice")


def _grade_style(obj, expected):
    return _grade("cx-brand-style-glossary-lint", obj, expected, "style lint")


def _grade_burner(obj, expected):
    return _grade("cx-burner-email-lead-filter", obj, expected, "lead quarantine")


def _grade_tco(obj, expected):
    return _grade("cx-buy-vs-build-3yr-tco-calc", obj, expected, "buy versus build")


def _grade_buybox(obj, expected):
    return _grade("cx-buybox-landed-price-rank", obj, expected, "buybox rank")


def _grade_committee(obj, expected):
    return _grade("cx-buying-committee-gap-check", obj, expected, "committee gap")


def _grade_bxgy(obj, expected):
    return _grade("cx-bxgy-cheapest-prorate-calc", obj, expected, "bxgy proration")


def _grade_cab(obj, expected):
    return _grade("cx-cab-invite-eligibility-qa", obj, expected, "cab invite")


def _grade_tally(obj, expected):
    return _grade("cx-cab-ranked-choice-tally", obj, expected, "ranked tally")


def _grade_cadence(obj, expected):
    return _grade("cx-cadence-holiday-skip-check", obj, expected, "cadence skip")


def _grade_coaching(obj, expected):
    return _grade("cx-call-coaching-sla-audit", obj, expected, "coaching sla")


def _grade_competitor(obj, expected):
    return _grade("cx-call-competitor-mention-log", obj, expected, "competitor log")


GRADERS = {
    "cx-booth-badge-mql-sla-track": _grade_booth,
    "cx-bopis-pickup-sla-audit": _grade_bopis,
    "cx-bot-containment-funnel-tie": _grade_containment,
    "cx-bot-flow-fsm-deadend": _grade_fsm,
    "cx-bpo-vendor-invoice-tieout": _grade_bpo,
    "cx-brand-domain-ssl-renewal": _grade_domains,
    "cx-brand-palette-wcag-check": _grade_wcag,
    "cx-brand-ppc-seo-overlap-calc": _grade_ppc,
    "cx-brand-sov-competitor-rollup": _grade_sov,
    "cx-brand-style-glossary-lint": _grade_style,
    "cx-burner-email-lead-filter": _grade_burner,
    "cx-buy-vs-build-3yr-tco-calc": _grade_tco,
    "cx-buybox-landed-price-rank": _grade_buybox,
    "cx-buying-committee-gap-check": _grade_committee,
    "cx-bxgy-cheapest-prorate-calc": _grade_bxgy,
    "cx-cab-invite-eligibility-qa": _grade_cab,
    "cx-cab-ranked-choice-tally": _grade_tally,
    "cx-cadence-holiday-skip-check": _grade_cadence,
    "cx-call-coaching-sla-audit": _grade_coaching,
    "cx-call-competitor-mention-log": _grade_competitor,
}


def check_grade(case, output_text):
    """Return FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_EXPECTED_MISSING]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_EXPECTED_MISSING]
    obj = _parse(output_text.strip() if isinstance(output_text, str) else "")
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task_id = expected.get("task_id") if isinstance(expected.get("task_id"), str) else ""
    if task_id not in GRADERS:
        return issues or [FIX_EXPECTED_MISSING]
    for line in GRADERS[task_id](obj, expected):
        _issue(issues, line)
    return issues


def main():
    argv = sys.argv[1:]
    phase = ""
    if argv and not argv[0].startswith("-"):
        phase = argv[0]
        argv = argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if not phase:
        phase = args.mode or ""
    if phase not in ("runtime", "grade"):
        print("FIX: phase must be runtime or grade")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        print("FIX: the case file could not be read")
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the output file could not be read")
        return 1
    try:
        issues = check_runtime(case.get("input"), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: the output cannot be checked")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
