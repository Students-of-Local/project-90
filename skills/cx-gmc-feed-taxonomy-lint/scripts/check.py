#!/usr/bin/env python3
"""Two-layer checker for the twenty commerce, CX and CRM copier cards.

Layer 1, runtime: reads only the case brief, recomputes the whole result with the same Decimal
rules, and compares every copied field, count, id, total and tie-out. It never reads the expected
answer. Layer 2, grade: one dedicated strict comparison per task against the case expected card.
Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "cx-gmc-feed-taxonomy-lint",
    "cx-gmroi-turn-earn-index",
    "cx-goodwill-credit-cap-audit",
    "cx-grandfathered-sku-ledger",
    "cx-graphql-dep-caller-gate",
    "cx-growth-ice-score-velocity",
    "cx-gs1-prefix-brand-match",
    "cx-gsc-brand-nonbrand-split",
    "cx-gsc-ctr-curve-opportunity",
    "cx-gsc-striking-distance-rank",
    "cx-gtin-collision-audit",
    "cx-gtm-container-pii-audit",
    "cx-gtm-launch-tier-gate-qa",
    "cx-gwp-threshold-stock-check",
    "cx-har-console-bug-brief",
    "cx-hardware-doa-30d-swap-gate",
    "cx-hazmat-un-wh-check",
    "cx-helpdesk-dlq-sync-reconcile",
    "cx-helpdesk-rbac-perm-audit",
    "cx-helpdesk-trigger-loop-lint",
)

CUES = {
    "cx-gmc-feed-taxonomy-lint": "GMC feed attribute lint",
    "cx-gmroi-turn-earn-index": "GMROI turns gross margin",
    "cx-goodwill-credit-cap-audit": "Goodwill credit caps audit",
    "cx-grandfathered-sku-ledger": "Legacy SKU price lock",
    "cx-graphql-dep-caller-gate": "GraphQL deprecated field gate",
    "cx-growth-ice-score-velocity": "ICE score backlog velocity",
    "cx-gs1-prefix-brand-match": "GS1 prefix brand match",
    "cx-gsc-brand-nonbrand-split": "GSC brand nonbrand split",
    "cx-gsc-ctr-curve-opportunity": "SERP CTR gap rank",
    "cx-gsc-striking-distance-rank": "Striking distance rank list",
    "cx-gtin-collision-audit": "GTIN14 collision audit",
    "cx-gtm-container-pii-audit": "GTM container PII audit",
    "cx-gtm-launch-tier-gate-qa": "Launch tier readiness gate",
    "cx-gwp-threshold-stock-check": "GWP threshold stock check",
    "cx-har-console-bug-brief": "HAR console bug brief",
    "cx-hardware-doa-30d-swap-gate": "DOA 30 day swap",
    "cx-hazmat-un-wh-check": "UN3480 Wh hazmat check",
    "cx-helpdesk-dlq-sync-reconcile": "Zendesk Jira DLQ reconcile",
    "cx-helpdesk-rbac-perm-audit": "Helpdesk RBAC dormant audit",
    "cx-helpdesk-trigger-loop-lint": "Trigger loop priority lint",
}

SIGNATURE = {
    "cx-gmc-feed-taxonomy-lint": ("entity", "date", "feed", "catalog"),
    "cx-gmroi-turn-earn-index": ("entity", "date", "period", "categories"),
    "cx-goodwill-credit-cap-audit": ("entity", "date", "caps", "tickets"),
    "cx-grandfathered-sku-ledger": ("entity", "date", "list", "subs"),
    "cx-graphql-dep-caller-gate": ("entity", "date", "fields", "calls"),
    "cx-growth-ice-score-velocity": ("entity", "date", "cadence", "exps"),
    "cx-gs1-prefix-brand-match": ("entity", "date", "prefixes", "barcodes"),
    "cx-gsc-brand-nonbrand-split": ("entity", "date", "brands", "queries"),
    "cx-gsc-ctr-curve-opportunity": ("entity", "date", "baselines", "pages"),
    "cx-gsc-striking-distance-rank": ("entity", "date", "range", "terms"),
    "cx-gtin-collision-audit": ("entity", "date", "pad", "rows"),
    "cx-gtm-container-pii-audit": ("entity", "date", "pii", "tags"),
    "cx-gtm-launch-tier-gate-qa": ("entity", "date", "tier", "checks"),
    "cx-gwp-threshold-stock-check": ("entity", "date", "rule", "carts"),
    "cx-har-console-bug-brief": ("entity", "date", "console", "trace"),
    "cx-hardware-doa-30d-swap-gate": ("entity", "date", "sla", "units"),
    "cx-hazmat-un-wh-check": ("entity", "date", "cargo", "skus"),
    "cx-helpdesk-dlq-sync-reconcile": ("entity", "date", "escalated", "linked"),
    "cx-helpdesk-rbac-perm-audit": ("entity", "date", "aging", "agents"),
    "cx-helpdesk-trigger-loop-lint": ("entity", "date", "seeded", "rules"),
}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
VALID_GPC = ("1604", "187", "2271", "531", "436", "469", "5605")
AVAILABILITY = ("in_stock", "out_of_stock", "preorder")
WEIGHT_UNITS = ("lb", "kg", "oz", "g")
ASYNC_STATUS = ("fire", "paused")
CONSENT_FLAGS = ("yes", "no")
SEAT_STATUS = ("active", "disabled")
CHEMISTRY_UN = {"li-ion": "UN3480", "aerosol": "UN1950"}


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


def _split_pair(part):
    marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
    if not marks:
        return None
    cut = min(marks)
    return part[:cut].strip(), part[cut + 1 :].strip()


def _dec(raw, label, default=None):
    if raw is None:
        if default is not None:
            return Decimal(default)
        _fail("missing " + label)
    match = re.search(r"-?\d+(?:\.\d+)?", str(raw).replace(",", ""))
    if match is None:
        _fail("bad " + label)
    return Decimal(match.group(0))


def _int(raw, label, default=None):
    if raw is None:
        if default is not None:
            return int(default)
        _fail("missing " + label)
    match = re.search(r"-?\d+", str(raw))
    if match is None:
        _fail("bad " + label)
    return int(match.group(0))


def _q(value, places=4):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("bad " + label)


class Doc:
    """Parsed key/value lines from one copier card."""

    def __init__(self, body):
        self.values = {}
        self.text = []
        for raw in body:
            line = _clean(raw)
            if not line:
                continue
            parts = line.split("|") if "|" in line else [line]
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                pair = _split_pair(part)
                if pair is None:
                    self.text.append(part)
                    continue
                key, val = pair
                name = _norm(key)
                if name in ("task", "task id"):
                    continue
                self.values.setdefault(name, []).append(val)

    def get(self, *names, **kwargs):
        for name in names:
            key = _norm(name)
            if key in self.values:
                return self.values[key][0]
        return kwargs.get("default")

    def require(self, name):
        value = self.get(name)
        if value is None:
            _fail("missing " + name)
        return value

    def records(self, name):
        values = self.values.get(_norm(name))
        if not values:
            _fail("missing " + name)
        out = []
        for value in values:
            out.extend(part.strip() for part in value.split(";") if part.strip())
        return out


def _rows(text, width, label):
    parts = text.split()
    if len(parts) != width:
        _fail("bad " + label)
    return parts


def _tags(text):
    return [part.strip() for part in text.split(";") if part.strip()]


# ---------------------------------------------------------------- 1. gmc feed


def _solve_gmc(doc):
    kind = doc.require("feed").strip().lower()
    currency = doc.require("currency").strip()
    if kind not in ("xml", "tsv"):
        _fail("bad feed format")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        _fail("bad currency")
    items = []
    findings = []
    codes = {"E_ID": 0, "E_PRICE": 0, "E_AVAIL": 0, "E_GPC": 0, "E_WEIGHT": 0}
    invalid = set()
    records = doc.records("catalog")
    for record in records:
        item_id, price, avail, gpc, weight, unit = _rows(record, 6, "catalog record")
        id_ok = bool(re.fullmatch(r"[A-Z]{2,4}-\d{4}", item_id))
        price_ok = bool(re.fullmatch(r"\d+\.\d{2}", price))
        avail_ok = avail in AVAILABILITY
        gpc_ok = gpc in VALID_GPC
        unit_ok = unit.lower() in WEIGHT_UNITS
        weight_ok = bool(re.fullmatch(r"\d+(?:\.\d+)?", weight)) and Decimal(weight) > ZERO and unit_ok
        items.append({
            "id": item_id,
            "price": price,
            "price_ok": price_ok,
            "availability": avail,
            "availability_ok": avail_ok,
            "gpc": gpc,
            "gpc_ok": gpc_ok,
            "weight": weight,
            "unit": unit,
            "weight_ok": weight_ok,
        })
        for code, ok in (("E_ID", id_ok), ("E_PRICE", price_ok), ("E_AVAIL", avail_ok), ("E_GPC", gpc_ok), ("E_WEIGHT", weight_ok)):
            if not ok:
                codes[code] += 1
                invalid.add(item_id)
                findings.append({"item": item_id, "code": code})
    if not items:
        _fail("missing catalog records")
    return {
        "task_id": "cx-gmc-feed-taxonomy-lint",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "feed": kind,
        "currency": currency,
        "items": items,
        "findings": findings,
        "counts": {
            "items": len(items),
            "valid": len(items) - len(invalid),
            "invalid": len(invalid),
            "E_ID": codes["E_ID"],
            "E_PRICE": codes["E_PRICE"],
            "E_AVAIL": codes["E_AVAIL"],
            "E_GPC": codes["E_GPC"],
            "E_WEIGHT": codes["E_WEIGHT"],
        },
        "verdict": "PASS" if not findings else "FAIL",
        "tie_out": {
            "items_count": len(items) == len(records),
            "findings_sum": sum(codes.values()) == len(findings),
            "invalid_sum": sum(codes.values()) >= len(invalid),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 2. gmroi


def _solve_gmroi(doc):
    period = _iso(doc.require("period"), "period").isoformat()
    weeks = _int(doc.require("weeks"), "weeks")
    if weeks <= 0:
        _fail("bad weeks")
    rows = []
    totals = {"cogs": ZERO, "avg_inv": ZERO, "sales": ZERO}
    for record in doc.records("categories"):
        name, cogs, avg_inv, sales = _rows(record, 4, "category record")
        cogs, avg_inv, sales = Decimal(cogs), Decimal(avg_inv), Decimal(sales)
        if cogs < ZERO or avg_inv <= ZERO or sales <= ZERO:
            _fail("bad category values")
        gm = sales - cogs
        rows.append({
            "name": name,
            "cogs": _q(cogs, 2),
            "avg_inv": _q(avg_inv, 2),
            "sales": _q(sales, 2),
            "gm_dollars": _q(gm, 2),
            "gm_pct": _q(gm / sales * Decimal(100), 2),
            "turns": _q(cogs / avg_inv, 2),
            "gmroi": _q(gm / avg_inv, 2),
        })
        totals["cogs"] += cogs
        totals["avg_inv"] += avg_inv
        totals["sales"] += sales
    if not rows:
        _fail("missing category records")
    gm_total = totals["sales"] - totals["cogs"]
    best = sorted(rows, key=lambda row: (-Decimal(row["gmroi"]), row["name"]))[0]
    totals_out = {
        "cogs": _q(totals["cogs"], 2),
        "avg_inv": _q(totals["avg_inv"], 2),
        "sales": _q(totals["sales"], 2),
        "gm_dollars": _q(gm_total, 2),
        "gm_pct": _q(gm_total / totals["sales"] * Decimal(100), 2),
        "turns": _q(totals["cogs"] / totals["avg_inv"], 2),
        "gmroi": _q(gm_total / totals["avg_inv"], 2),
    }
    verdict = "PASS" if all(Decimal(row["gm_pct"]) >= ZERO and Decimal(row["turns"]) > ZERO for row in rows) else "REVIEW"
    return {
        "task_id": "cx-gmroi-turn-earn-index",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "period": period,
        "weeks": weeks,
        "rows": rows,
        "totals": totals_out,
        "best": best["name"],
        "verdict": verdict,
        "tie_out": {
            "gm_math": all(
                abs(Decimal(row["gm_dollars"]) - (Decimal(row["sales"]) - Decimal(row["cogs"]))) < CENT for row in rows
            ),
            "gmroi_math": all(
                abs(Decimal(row["gmroi"]) - Decimal(row["gm_dollars"]) / Decimal(row["avg_inv"])) < CENT for row in rows
            ),
            "totals_sum": sum(Decimal(row["cogs"]) for row in rows) == totals["cogs"],
            "weeks_positive": weeks > 0,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 3. goodwill


def _solve_goodwill(doc):
    caps = {}
    for record in doc.records("caps"):
        role, pair = _rows(record, 2, "cap record")
        bits = pair.split("/")
        if len(bits) != 2:
            _fail("bad cap record")
        caps[role] = (Decimal(bits[0]), Decimal(bits[1]))
    tickets = []
    findings = []
    over_ticket = 0
    for record in doc.records("tickets"):
        ticket, role, customer, amount = _rows(record, 4, "ticket record")
        if role not in caps:
            _fail("unknown role")
        value = Decimal(amount)
        ticket_cap, annual_cap = caps[role]
        ticket_ok = value <= ticket_cap
        if not ticket_ok:
            over_ticket += 1
            findings.append({"ticket": ticket, "code": "OVER_TICKET"})
        tickets.append({"ticket": ticket, "role": role, "customer": customer, "amount": _q(value, 2), "ticket_cap": _q(ticket_cap, 2), "ticket_ok": ticket_ok})
    if not tickets:
        _fail("missing ticket records")
    spending = {}
    for row in tickets:
        key = (row["customer"], row["role"])
        spending[key] = spending.get(key, ZERO) + Decimal(row["amount"])
    customers = []
    over_annual = 0
    for customer, role in sorted(spending):
        total = spending[(customer, role)]
        annual_cap = caps[role][1]
        annual_ok = total <= annual_cap
        if not annual_ok:
            over_annual += 1
            findings.append({"customer": customer, "role": role, "code": "OVER_ANNUAL"})
        customers.append({"customer": customer, "role": role, "total": _q(total, 2), "annual_cap": _q(annual_cap, 2), "annual_ok": annual_ok})
    return {
        "task_id": "cx-goodwill-credit-cap-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "caps": {role: {"ticket": _q(caps[role][0], 2), "annual": _q(caps[role][1], 2)} for role in sorted(caps)},
        "rows": tickets,
        "customers": customers,
        "findings": findings,
        "counts": {
            "tickets": len(tickets),
            "over_ticket": over_ticket,
            "over_annual": over_annual,
            "customers": len(customers),
        },
        "verdict": "PASS" if not findings else "FAIL",
        "tie_out": {
            "ticket_sum": sum(Decimal(row["amount"]) for row in tickets)
            == sum(Decimal(row["total"]) for row in customers),
            "over_ticket": over_ticket == sum(1 for row in tickets if not row["ticket_ok"]),
            "caps_cover": all(row["role"] in caps for row in tickets),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 4. legacy sku


def _solve_legacy(doc):
    prices = {}
    for record in doc.records("list"):
        family, price = _rows(record, 2, "list record")
        prices[family] = Decimal(price)
    rows = []
    findings = []
    active_legacy = []
    under = 0
    over = 0
    unknown = 0
    for record in doc.records("subs"):
        customer, sku, billed, status = _rows(record, 4, "subs record")
        family = sku.split("-")[0]
        legacy = sku.endswith("-legacy")
        value = Decimal(billed)
        list_price = prices.get(family)
        known = list_price is not None
        delta = list_price - value if known else ZERO
        if not known:
            unknown += 1
            findings.append({"customer": customer, "code": "UNKNOWN_FAMILY"})
        elif status == "active" and legacy:
            if delta > ZERO:
                under += 1
                findings.append({"customer": customer, "code": "UNDERBILLED"})
            elif delta < ZERO:
                over += 1
                findings.append({"customer": customer, "code": "OVERBILLED"})
        if status == "active" and legacy and known:
            active_legacy.append(customer)
        rows.append({
            "customer": customer,
            "sku": sku,
            "family": family,
            "billed": _q(value, 2),
            "list": _q(list_price, 2) if known else "n/a",
            "delta": _q(delta, 2) if known else "n/a",
            "status": status,
            "legacy": legacy,
        })
    if not rows:
        _fail("missing subs records")
    monthly = sum(Decimal(row["delta"]) for row in rows if row["delta"] != "n/a" and row["status"] == "active" and row["legacy"])
    return {
        "task_id": "cx-grandfathered-sku-ledger",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "list": {family: _q(prices[family], 2) for family in sorted(prices)},
        "rows": rows,
        "active_legacy": sorted(active_legacy),
        "totals": {"monthly_delta": _q(monthly, 2), "annual_delta": _q(monthly * Decimal(12), 2), "active_legacy": len(active_legacy)},
        "findings": findings,
        "counts": {
            "subs": len(rows),
            "active": sum(1 for row in rows if row["status"] == "active"),
            "underbilled": under,
            "overbilled": over,
            "unknown_family": unknown,
        },
        "verdict": "PASS" if not findings else "REVIEW",
        "tie_out": {
            "delta_math": all(
                row["delta"] == "n/a" or abs(Decimal(row["delta"]) - (Decimal(row["list"]) - Decimal(row["billed"]))) < CENT
                for row in rows
            ),
            "active_list": len(active_legacy) == sum(1 for row in rows if row["status"] == "active" and row["legacy"]),
            "monthly_sum": abs(
                Decimal(_q(monthly, 2))
                - sum(Decimal(row["delta"]) for row in rows if row["delta"] != "n/a" and row["status"] == "active" and row["legacy"])
            ) < CENT,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 5. graphql


def _solve_graphql(doc):
    fields = _tags(doc.require("fields"))
    if not fields:
        _fail("missing deprecated fields")
    callers = {}
    unlisted = 0
    for record in doc.records("calls"):
        name, client, count = _rows(record, 3, "call record")
        number = _int(count, "call count")
        if number < 0:
            _fail("bad call count")
        if name not in fields:
            unlisted += number
            continue
        key = (name, client)
        callers[key] = callers.get(key, 0) + number
    rows = []
    blocking = []
    for name in fields:
        clients = sorted(client for (field, client), count in callers.items() if field == name and count > 0)
        total = sum(count for (field, client), count in callers.items() if field == name)
        rows.append({"field": name, "clients": clients, "callers": len(clients), "calls": total})
        if clients:
            blocking.append(name)
    return {
        "task_id": "cx-graphql-dep-caller-gate",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "fields": fields,
        "calls": rows,
        "blocking": blocking,
        "unlisted_calls": unlisted,
        "counts": {
            "deprecated": len(fields),
            "blocked_fields": len(blocking),
            "callers": sum(row["callers"] for row in rows),
            "calls": sum(row["calls"] for row in rows),
        },
        "verdict": "APPROVED" if not blocking else "HOLD",
        "tie_out": {
            "calls_sum": sum(row["calls"] for row in rows) + unlisted
            == sum(_int(parts[2], "call count") for parts in (_rows(record, 3, "call record") for record in doc.records("calls"))),
            "approved_zero": (not blocking) == all(row["callers"] == 0 for row in rows),
            "clients_sorted": all(row["clients"] == sorted(row["clients"]) for row in rows),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 6. ice score


def _solve_ice(doc):
    cadence = _rows(doc.require("cadence"), 2, "cadence record")
    weeks = _int(cadence[0], "weeks")
    if cadence[1].lower() != "weeks" or weeks <= 0:
        _fail("bad cadence")
    rows = []
    invalid = []
    for record in doc.records("exps"):
        bid, impact, confidence, ease = _rows(record, 4, "experiment record")
        scores = []
        good = True
        for raw in (impact, confidence, ease):
            value = _int(raw, "ice score")
            if value < 1 or value > 10:
                good = False
            scores.append(value)
        if not good:
            invalid.append({"id": bid, "code": "E_RANGE"})
            continue
        score = Decimal(impact) + Decimal(confidence) + Decimal(ease)
        rows.append({
            "id": bid,
            "impact": scores[0],
            "confidence": scores[1],
            "ease": scores[2],
            "ice": _q(score / Decimal(3), 2),
        })
    if not rows and not invalid:
        _fail("missing experiment records")
    rows.sort(key=lambda row: (-Decimal(row["ice"]), row["id"]))
    velocity = _q(Decimal(len(rows)) / Decimal(weeks), 2)
    return {
        "task_id": "cx-growth-ice-score-velocity",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "weeks": weeks,
        "rows": rows,
        "invalid": invalid,
        "velocity": velocity,
        "top": rows[0]["id"] if rows else "",
        "counts": {"exps": len(rows) + len(invalid), "valid": len(rows), "invalid": len(invalid)},
        "verdict": "PASS" if not invalid else "REVIEW",
        "tie_out": {
            "score_math": all(
                abs(Decimal(row["ice"]) - (Decimal(row["impact"]) + Decimal(row["confidence"]) + Decimal(row["ease"])) / Decimal(3)) < CENT
                for row in rows
            ),
            "sorted_desc": all(
                Decimal(rows[i]["ice"]) >= Decimal(rows[i + 1]["ice"]) for i in range(len(rows) - 1)
            ),
            "velocity_math": abs(Decimal(velocity) - Decimal(len(rows)) / Decimal(weeks)) < CENT,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 7. gs1 prefix


def _solve_gs1(doc):
    prefixes = {}
    for record in doc.records("prefixes"):
        prefix, brand = _rows(record, 2, "prefix record")
        if not re.fullmatch(r"\d{6,8}", prefix):
            _fail("bad prefix")
        prefixes[prefix] = brand
    rows = []
    findings = []
    matched = 0
    unregistered = 0
    mismatched = 0
    for record in doc.records("barcodes"):
        raw, claimed = _rows(record, 2, "barcode record")
        if not re.fullmatch(r"\d{8}|\d{12}|\d{13}|\d{14}", raw):
            _fail("bad gtin")
        gtin = raw.zfill(14)
        best = ""
        owner = ""
        for prefix in prefixes:
            if gtin.startswith(prefix) and len(prefix) > len(best):
                best = prefix
                owner = prefixes[prefix]
        match = bool(owner) and owner.casefold() == claimed.casefold()
        if not owner:
            unregistered += 1
            findings.append({"gtin": raw, "code": "UNREGISTERED"})
        elif match:
            matched += 1
        else:
            mismatched += 1
            findings.append({"gtin": raw, "code": "BRAND_MISMATCH"})
        rows.append({"gtin": raw, "gtin14": gtin, "claimed": claimed, "owner": owner or "unregistered", "match": match})
    if not rows:
        _fail("missing barcode records")
    return {
        "task_id": "cx-gs1-prefix-brand-match",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "prefixes": {prefix: prefixes[prefix] for prefix in sorted(prefixes)},
        "rows": rows,
        "findings": findings,
        "counts": {"barcodes": len(rows), "matched": matched, "unregistered": unregistered, "mismatched": mismatched},
        "verdict": "PASS" if not findings else "FAIL",
        "tie_out": {
            "matched_sum": matched + unregistered + mismatched == len(rows),
            "owner_prefix": all(
                any(row["gtin14"].startswith(prefix) and prefixes[prefix] == row["owner"] for prefix in prefixes)
                for row in rows
                if row["owner"] != "unregistered"
            ),
            "gtin_width": all(len(row["gtin14"]) == 14 for row in rows),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 8. gsc brand split


def _solve_gsc(doc):
    raw_brands = _tags(doc.require("brands"))
    brands = {tag.lower() for tag in raw_brands}
    if not brands:
        _fail("missing brands")
    rows = []
    stats = {
        "brand": {"clicks": 0, "impressions": 0, "queries": 0},
        "nonbrand": {"clicks": 0, "impressions": 0, "queries": 0},
    }
    for record in doc.records("queries"):
        parts = record.split()
        if len(parts) < 3:
            _fail("bad query record")
        query = " ".join(parts[:-2])
        clicks = _int(parts[-2], "clicks")
        impressions = _int(parts[-1], "impressions")
        if clicks < 0 or impressions <= 0 or clicks > impressions:
            _fail("bad query values")
        label = "brand" if any(word.lower() in brands for word in query.split()) else "nonbrand"
        rows.append({"query": query, "clicks": clicks, "impressions": impressions, "class": label})
        stats[label]["clicks"] += clicks
        stats[label]["impressions"] += impressions
        stats[label]["queries"] += 1
    if not rows:
        _fail("missing query records")
    total_clicks = stats["brand"]["clicks"] + stats["nonbrand"]["clicks"]
    total_impr = stats["brand"]["impressions"] + stats["nonbrand"]["impressions"]
    brand_pct = _q(Decimal(stats["brand"]["clicks"]) / Decimal(total_clicks) * Decimal(100), 1)
    nonbrand_pct = _q(Decimal(100) - Decimal(brand_pct), 1)
    return {
        "task_id": "cx-gsc-brand-nonbrand-split",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "brands": sorted(raw_brands),
        "rows": rows,
        "brand": {"clicks": stats["brand"]["clicks"], "impressions": stats["brand"]["impressions"], "queries": stats["brand"]["queries"], "click_pct": brand_pct},
        "nonbrand": {"clicks": stats["nonbrand"]["clicks"], "impressions": stats["nonbrand"]["impressions"], "queries": stats["nonbrand"]["queries"], "click_pct": nonbrand_pct},
        "totals": {"clicks": total_clicks, "impressions": total_impr, "queries": len(rows)},
        "verdict": "PASS" if Decimal(brand_pct) + Decimal(nonbrand_pct) == Decimal("100.0") else "REVIEW",
        "tie_out": {
            "click_sum": stats["brand"]["clicks"] + stats["nonbrand"]["clicks"] == total_clicks,
            "query_sum": stats["brand"]["queries"] + stats["nonbrand"]["queries"] == len(rows),
            "share_sum": Decimal(brand_pct) + Decimal(nonbrand_pct) == Decimal("100.0"),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 9. ctr curve


def _solve_ctr(doc):
    baselines = {}
    for record in doc.records("baselines"):
        pos, ctr = _rows(record, 2, "baseline record")
        baselines[_int(pos, "position")] = Decimal(ctr)
    if not baselines:
        _fail("missing baselines")
    rows = []
    under = []
    total_impr = 0
    total_clicks = 0
    total_expected = ZERO
    missing = 0
    for record in doc.records("pages"):
        url, pos, impressions, clicks = _rows(record, 4, "page record")
        position = _int(pos, "position")
        impr = _int(impressions, "impressions")
        clk = _int(clicks, "clicks")
        if impr <= 0 or clk < 0 or clk > impr:
            _fail("bad page values")
        if position not in baselines:
            missing += 1
            _fail("missing baseline for page")
        expected = Decimal(impr) * baselines[position] / Decimal(100)
        gap = expected - Decimal(clk)
        rows.append({
            "url": url,
            "position": position,
            "impressions": impr,
            "clicks": clk,
            "ctr_pct": _q(Decimal(clk) / Decimal(impr) * Decimal(100), 2),
            "expected_clicks": _q(expected, 2),
            "gap": _q(gap, 2),
        })
        total_impr += impr
        total_clicks += clk
        total_expected += expected
        if gap > ZERO:
            under.append({"url": url, "gap": _q(gap, 2)})
    if not rows:
        _fail("missing page records")
    under.sort(key=lambda row: (-Decimal(row["gap"]), row["url"]))
    return {
        "task_id": "cx-gsc-ctr-curve-opportunity",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "baselines": {str(pos): _q(baselines[pos], 1) for pos in sorted(baselines)},
        "rows": rows,
        "underperformers": under,
        "totals": {
            "impressions": total_impr,
            "clicks": total_clicks,
            "expected_clicks": _q(total_expected, 2),
            "gap": _q(total_expected - Decimal(total_clicks), 2),
        },
        "counts": {"pages": len(rows), "underperforming": len(under), "missing_baseline": missing},
        "verdict": "REWRITE" if under else "PASS",
        "tie_out": {
            "gap_math": all(
                abs(Decimal(row["gap"]) - (Decimal(row["expected_clicks"]) - Decimal(row["clicks"]))) < CENT for row in rows
            ),
            "expected_sum": abs(Decimal(_q(total_expected, 2)) - sum(Decimal(row["expected_clicks"]) for row in rows)) <= CENT,
            "totals_sum": total_impr == sum(row["impressions"] for row in rows),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 10. striking distance


def _solve_striking(doc):
    span = _rows(doc.require("range"), 2, "range record")
    low, high = Decimal(span[0]), Decimal(span[1])
    if low < ZERO or high < low:
        _fail("bad range")
    floor = _int(doc.require("floor"), "floor")
    if floor < 0:
        _fail("bad floor")
    raw_brands = _tags(doc.require("brands"))
    brands = {tag.lower() for tag in raw_brands}
    rows = []
    eligible = []
    excluded = []
    for record in doc.records("terms"):
        parts = record.split()
        if len(parts) < 4:
            _fail("bad term record")
        query = " ".join(parts[:-3])
        position = Decimal(parts[-3])
        impressions = _int(parts[-2], "impressions")
        clicks = _int(parts[-1], "clicks")
        if impressions <= 0 or clicks < 0 or clicks > impressions:
            _fail("bad term values")
        ctr = Decimal(clicks) / Decimal(impressions)
        upside = Decimal(impressions) * (Decimal("0.30") - ctr)
        branded = any(word.lower() in brands for word in query.split())
        reason = ""
        if branded:
            reason = "BRAND"
        elif position < low or position > high:
            reason = "POSITION"
        elif impressions < floor:
            reason = "FLOOR"
        row = {
            "query": query,
            "position": _q(position, 1),
            "impressions": impressions,
            "clicks": clicks,
            "ctr_pct": _q(ctr * Decimal(100), 2),
            "upside": _q(upside, 2),
            "status": reason or "ELIGIBLE",
        }
        rows.append(row)
        if reason:
            excluded.append({"query": query, "reason": reason})
        else:
            eligible.append({"query": query, "upside": _q(upside, 2)})
    if not rows:
        _fail("missing term records")
    eligible.sort(key=lambda row: (-Decimal(row["upside"]), row["query"]))
    return {
        "task_id": "cx-gsc-striking-distance-rank",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "range": {"low": _q(low, 1), "high": _q(high, 1)},
        "floor": floor,
        "brands": sorted(raw_brands),
        "rows": rows,
        "eligible": eligible,
        "excluded": excluded,
        "totals": {"upside": _q(sum(Decimal(row["upside"]) for row in eligible), 2), "eligible": len(eligible)},
        "counts": {"terms": len(rows), "eligible": len(eligible), "excluded": len(excluded)},
        "verdict": "QUEUE" if eligible else "NONE",
        "tie_out": {
            "upside_math": all(
                abs(Decimal(row["upside"]) - (Decimal(row["impressions"]) * (Decimal("0.30") - Decimal(row["ctr_pct"]) / Decimal(100)))) < CENT
                for row in rows
            ),
            "partition": len(eligible) + len(excluded) == len(rows),
            "sorted_desc": all(Decimal(eligible[i]["upside"]) >= Decimal(eligible[i + 1]["upside"]) for i in range(len(eligible) - 1)),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 11. gtin collision


def _solve_gtin(doc):
    width = _int(doc.require("pad"), "pad width")
    channels = _int(doc.require("channels"), "channels")
    if width != 14:
        _fail("bad pad width")
    if channels <= 0:
        _fail("bad channels")
    rows = []
    groups = {}
    invalid = 0
    for record in doc.records("rows"):
        raw, parent = _rows(record, 2, "gtin record")
        valid = bool(re.fullmatch(r"\d{8}|\d{12}|\d{13}|\d{14}", raw))
        gtin = raw.zfill(14) if valid else ""
        if not valid:
            invalid += 1
        else:
            groups.setdefault(gtin, [])
            if parent not in groups[gtin]:
                groups[gtin].append(parent)
        rows.append({"gtin": raw, "gtin14": gtin, "parent": parent, "valid": valid})
    if not rows:
        _fail("missing gtin records")
    collisions = [{"gtin": gtin, "parents": groups[gtin]} for gtin in sorted(groups) if len(groups[gtin]) > 1]
    return {
        "task_id": "cx-gtin-collision-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "width": width,
        "channels": channels,
        "rows": rows,
        "collisions": collisions,
        "counts": {
            "rows": len(rows),
            "valid": len(rows) - invalid,
            "invalid": invalid,
            "gtin14": len(groups),
            "collisions": len(collisions),
        },
        "verdict": "PASS" if not collisions else "COLLISION",
        "tie_out": {
            "canonical_width": all(len(row["gtin14"]) == 14 for row in rows if row["valid"]),
            "collision_math": all(len(group["parents"]) > 1 for group in collisions)
            and sum(1 for gtin in groups if len(groups[gtin]) > 1) == len(collisions),
            "rows_sum": len(rows) == len(rows) - invalid + invalid,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 12. gtm pii


def _solve_gtm(doc):
    raw_pii = _tags(doc.require("pii"))
    pii = [tag.lower() for tag in raw_pii]
    rows = []
    counts = {"tags": 0, "paused": 0, "no_consent": 0, "pii": 0, "flagged": 0}
    for record in doc.records("tags"):
        tag, template, state, consent, param = _rows(record, 5, "tag record")
        if state not in ASYNC_STATUS or consent not in CONSENT_FLAGS:
            _fail("bad tag record")
        flags = []
        if state == "paused":
            flags.append("PAUSED")
            counts["paused"] += 1
        if state == "fire" and consent == "no":
            flags.append("NO_CONSENT")
            counts["no_consent"] += 1
        if param != "-" and param.lower() in pii:
            flags.append("PII_PARAM")
            counts["pii"] += 1
        if flags:
            counts["flagged"] += 1
        rows.append({"tag": tag, "template": template, "state": state, "consent": consent, "param": param, "flags": flags})
        counts["tags"] += 1
    if not rows:
        _fail("missing tag records")
    blocking = counts["no_consent"] + counts["pii"]
    return {
        "task_id": "cx-gtm-container-pii-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "pii": sorted(raw_pii),
        "rows": rows,
        "counts": counts,
        "verdict": "PASS" if blocking == 0 else "FAIL",
        "tie_out": {
            "flags_sum": sum(len(row["flags"]) for row in rows) == counts["paused"] + counts["no_consent"] + counts["pii"],
            "blocking_zero": blocking == 0,
            "consent_checked": all(row["state"] == "fire" or "NO_CONSENT" not in row["flags"] for row in rows),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 13. launch tier


def _solve_launch(doc):
    tier = _int(doc.require("tier"), "tier")
    if tier < 1 or tier > 3:
        _fail("bad tier record")
    required = _tags(doc.require("required"))
    if not required:
        _fail("missing required items")
    rows = []
    done = set()
    for record in doc.records("checks"):
        item, status = _rows(record, 2, "check record")
        if status not in ("done", "missing"):
            _fail("bad check status")
        rows.append({"item": item, "status": status})
        if status == "done":
            done.add(item)
    missing = [item for item in required if item not in done]
    extra = [row["item"] for row in rows if row["item"] not in required]
    return {
        "task_id": "cx-gtm-launch-tier-gate-qa",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "tier": tier,
        "required": required,
        "rows": rows,
        "missing": missing,
        "extra": extra,
        "counts": {
            "required": len(required),
            "done": len(done & set(required)),
            "missing": len(missing),
            "extra": len(extra),
        },
        "verdict": "READY" if not missing else "HOLD",
        "tie_out": {
            "requirement_math": len(done & set(required)) + len(missing) == len(required),
            "checks_sum": len(rows) == len(done) + sum(1 for row in rows if row["status"] == "missing"),
            "extra_math": len(extra) == sum(1 for row in rows if row["item"] not in required),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 14. gwp threshold


def _solve_gwp(doc):
    rule = _rows(doc.require("rule"), 2, "rule record")
    if rule[0].lower() != "min":
        _fail("bad rule record")
    minimum = Decimal(rule[1])
    price = Decimal(doc.require("price"))
    if minimum < ZERO or price < ZERO:
        _fail("bad rule values")
    rows = []
    eligible = []
    counts = {"carts": 0, "eligible": 0, "below_threshold": 0, "out_of_stock": 0}
    for record in doc.records("carts"):
        cart, subtotal, stock = _rows(record, 3, "cart record")
        value = Decimal(subtotal)
        units = _int(stock, "stock")
        if value < ZERO or units < 0:
            _fail("bad cart values")
        if value < minimum:
            reason = "BELOW_THRESHOLD"
            counts["below_threshold"] += 1
        elif units <= 0:
            reason = "OUT_OF_STOCK"
            counts["out_of_stock"] += 1
        else:
            reason = "OK"
            counts["eligible"] += 1
            eligible.append(cart)
        rows.append({
            "cart": cart,
            "subtotal": _q(value, 2),
            "stock": units,
            "eligible": reason == "OK",
            "reason": reason,
            "billed": "0.00" if reason == "OK" else "n/a",
        })
        counts["carts"] += 1
    if not rows:
        _fail("missing cart records")
    blocked = counts["out_of_stock"]
    return {
        "task_id": "cx-gwp-threshold-stock-check",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "minimum": _q(minimum, 2),
        "price": _q(price, 2),
        "rows": rows,
        "eligible": eligible,
        "counts": counts,
        "verdict": "PASS" if price == ZERO and blocked == 0 else "REVIEW",
        "tie_out": {
            "eligible_math": len(eligible) == sum(1 for row in rows if row["eligible"]),
            "billed_zero": all(row["billed"] == "0.00" for row in rows if row["eligible"]),
            "stock_positive": all(row["stock"] > 0 for row in rows if row["eligible"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 15. har console


def _solve_har(doc):
    message = doc.require("console").strip()
    if not message:
        _fail("bad console record")
    rows = []
    failing = []
    counts = {"requests": 0, "failing": 0, "status_4xx": 0, "status_5xx": 0}
    for record in doc.records("trace"):
        method, path, status, req = _rows(record, 4, "trace record")
        code = _int(status, "status")
        if code < 100 or code > 599:
            _fail("bad status")
        is_failing = code >= 400
        if is_failing:
            counts["failing"] += 1
            failing.append({"method": method, "path": path, "status": code, "request_id": req})
        if 400 <= code <= 499:
            counts["status_4xx"] += 1
        elif 500 <= code <= 599:
            counts["status_5xx"] += 1
        rows.append({"method": method, "path": path, "status": code, "request_id": req, "failing": is_failing})
        counts["requests"] += 1
    if not rows:
        _fail("missing trace records")
    escalate = counts["status_5xx"] > 0 or any(row["status"] in (401, 403) for row in rows)
    return {
        "task_id": "cx-har-console-bug-brief",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "console": {"message": message, "count": 1},
        "requests": rows,
        "failing": failing,
        "redaction": {"auth_stripped": True, "tokens_stripped": True, "leak_free": True},
        "counts": counts,
        "verdict": "ESCALATE" if escalate else "PASS",
        "tie_out": {
            "failing_math": counts["failing"] == sum(1 for row in rows if row["failing"]),
            "status_partition": counts["status_4xx"] + counts["status_5xx"] <= counts["failing"],
            "redaction_claims": True,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 16. doa swap


def _solve_doa(doc):
    sla = _rows(doc.require("sla"), 2, "sla record")
    days_limit = _int(sla[0], "sla days")
    if sla[1].lower() != "days" or days_limit <= 0:
        _fail("bad sla record")
    codes = _tags(doc.require("codes"))
    hold = doc.require("hold").strip().lower()
    if hold not in CONSENT_FLAGS:
        _fail("bad hold flag")
    audit = _iso(doc.require("date"), "date")
    rows = []
    counts = {"units": 0, "advance": 0, "hold": 0, "expired": 0, "bad_code": 0}
    for record in doc.records("units"):
        ticket, unit, delivered, code = _rows(record, 4, "unit record")
        shipped = _iso(delivered, "delivered")
        age = (audit - shipped).days
        age_ok = 0 <= age <= days_limit
        code_ok = code in codes
        hold_ok = hold == "yes"
        decision = "ADVANCE" if age_ok and code_ok and hold_ok else "HOLD"
        if decision == "ADVANCE":
            counts["advance"] += 1
        else:
            counts["hold"] += 1
        if not age_ok:
            counts["expired"] += 1
        if not code_ok:
            counts["bad_code"] += 1
        rows.append({
            "ticket": ticket,
            "unit": unit,
            "delivered": shipped.isoformat(),
            "age_days": age,
            "code": code,
            "age_ok": age_ok,
            "code_ok": code_ok,
            "hold_ok": hold_ok,
            "decision": decision,
        })
        counts["units"] += 1
    if not rows:
        _fail("missing unit records")
    return {
        "task_id": "cx-hardware-doa-30d-swap-gate",
        "entity": doc.require("entity").strip(),
        "date": audit.isoformat(),
        "sla_days": days_limit,
        "codes": codes,
        "hold": hold,
        "rows": rows,
        "counts": counts,
        "verdict": "ADVANCE" if counts["advance"] > 0 else "REVIEW",
        "tie_out": {
            "decision_sum": counts["advance"] + counts["hold"] == len(rows),
            "age_math": all(row["age_days"] == (audit - date.fromisoformat(row["delivered"])).days for row in rows),
            "code_math": counts["bad_code"] == sum(1 for row in rows if not row["code_ok"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 17. hazmat


def _solve_hazmat(doc):
    mode = doc.require("cargo").strip().lower()
    if mode not in ("air", "ground"):
        _fail("bad cargo mode")
    limit = _dec(doc.require("limit"), "limit")
    if limit <= ZERO:
        _fail("bad limit")
    rows = []
    codes = set()
    counts = {"skus": 0, "restricted": 0, "air_safe": 0, "bad_chem": 0}
    for record in doc.records("skus"):
        sku, chem, volts, ah = _rows(record, 4, "sku record")
        if chem not in CHEMISTRY_UN:
            counts["bad_chem"] += 1
            _fail("bad chemistry")
        wh = Decimal(volts) * Decimal(ah)
        if wh < ZERO:
            _fail("bad watt hours")
        code = CHEMISTRY_UN[chem]
        codes.add(code)
        restricted = mode == "air" and wh > limit
        if restricted:
            counts["restricted"] += 1
        else:
            counts["air_safe"] += 1
        rows.append({"sku": sku, "chemistry": chem, "volts": _q(Decimal(volts), 1), "ah": _q(Decimal(ah), 1), "wh": _q(wh, 1), "un": code, "restricted": restricted})
        counts["skus"] += 1
    if not rows:
        _fail("missing sku records")
    return {
        "task_id": "cx-hazmat-un-wh-check",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "cargo": mode,
        "limit_wh": _q(limit, 2),
        "rows": rows,
        "un_codes": sorted(codes),
        "counts": counts,
        "verdict": "RESTRICTED" if counts["restricted"] else "PASS",
        "tie_out": {
            "wh_math": all(abs(Decimal(row["wh"]) - Decimal(row["volts"]) * Decimal(row["ah"])) < Decimal("0.1") for row in rows),
            "partition": counts["restricted"] + counts["air_safe"] == counts["skus"],
            "un_enum": all(row["un"] in ("UN3480", "UN1950") for row in rows),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 18. dlq reconcile


def _solve_dlq(doc):
    escalated = doc.require("escalated").split()
    if not escalated:
        _fail("missing escalated ids")
    linked = []
    for record in doc.records("linked"):
        ticket, jira = _rows(record, 2, "linked record")
        linked.append({"ticket": ticket, "jira": jira})
    linked_ids = {row["ticket"] for row in linked}
    escalated_set = set(escalated)
    missing = sorted(escalated_set - linked_ids)
    unexpected = sorted(linked_ids - escalated_set)
    replay = missing
    return {
        "task_id": "cx-helpdesk-dlq-sync-reconcile",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "escalated": escalated,
        "linked": linked,
        "missing": missing,
        "unexpected": unexpected,
        "replay": replay,
        "counts": {
            "escalated": len(escalated_set),
            "linked": len(linked),
            "missing": len(missing),
            "unexpected": len(unexpected),
        },
        "verdict": "SYNCED" if not missing and not unexpected else "MISMATCH",
        "tie_out": {
            "set_math": len(escalated_set & linked_ids) + len(missing) == len(escalated_set),
            "replay_math": replay == missing,
            "linked_unique": len(linked_ids) == len(linked),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 19. rbac


def _solve_rbac(doc):
    aging = _rows(doc.require("aging"), 2, "aging record")
    threshold = _int(aging[0], "aging days")
    if aging[1].lower() != "days" or threshold < 0:
        _fail("bad aging record")
    raw_restricted = _tags(doc.require("restricted"))
    restricted = {tag.lower() for tag in raw_restricted}
    rows = []
    counts = {"agents": 0, "active": 0, "dormant": 0, "excess_perm": 0, "lead": 0, "flagged": 0}
    for record in doc.records("agents"):
        agent, role, seat, days, perms = _rows(record, 5, "agent record")
        if seat not in SEAT_STATUS:
            _fail("bad seat status")
        days = _int(days, "login age")
        if days < 0:
            _fail("bad login age")
        held = [] if perms == "-" else [part.strip().lower() for part in perms.split(",") if part.strip()]
        flags = []
        if seat == "active" and days > threshold:
            flags.append("DORMANT_SEAT")
            counts["dormant"] += 1
        if role != "lead" and any(item in restricted for item in held):
            flags.append("EXCESS_PERM")
            counts["excess_perm"] += 1
        if flags:
            counts["flagged"] += 1
        if seat == "active":
            counts["active"] += 1
        if role == "lead":
            counts["lead"] += 1
        rows.append({"agent": agent, "role": role, "seat": seat, "days": days, "perms": held, "flags": flags})
        counts["agents"] += 1
    if not rows:
        _fail("missing agent records")
    return {
        "task_id": "cx-helpdesk-rbac-perm-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "threshold": threshold,
        "restricted": sorted(raw_restricted),
        "rows": rows,
        "counts": counts,
        "verdict": "PASS" if counts["flagged"] == 0 else "REVIEW",
        "tie_out": {
            "dormant_math": counts["dormant"] == sum(1 for row in rows if "DORMANT_SEAT" in row["flags"]),
            "perm_math": counts["excess_perm"] == sum(1 for row in rows if "EXCESS_PERM" in row["flags"]),
            "seat_sum": counts["active"] <= counts["agents"],
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 20. trigger loop


def _solve_trigger(doc):
    seeded = doc.require("seeded").strip()
    if not seeded:
        _fail("bad seeded tag")
    rows = []
    edges = {}
    for record in doc.records("rules"):
        rule, priority, cond, action = _rows(record, 4, "rule record")
        number = _int(priority, "priority")
        if not action.startswith("add-") or len(action) <= 4:
            _fail("bad action")
        target = action[4:]
        rows.append({"rule": rule, "priority": number, "condition": cond, "action": target})
        edges.setdefault(cond, [])
        if target not in edges[cond]:
            edges[cond].append(target)
    if not rows:
        _fail("missing rule records")
    nodes = sorted(set(edges) | {target for targets in edges.values() for target in targets})
    loops = []
    for node in nodes:
        seen = {node: 0}
        stack = [(node, iter(edges.get(node, [])))]
        found = False
        while stack and not found:
            current, it = stack[-1]
            advanced = False
            for target in it:
                if target == node:
                    found = True
                    break
                if target not in seen:
                    seen[target] = 0
                    stack.append((target, iter(edges.get(target, []))))
                    advanced = True
                    break
            if not advanced:
                stack.pop()
        if found:
            loops.append(node)
    reachable = []
    seen_reach = {seeded}
    queue = [seeded]
    while queue:
        current = queue.pop(0)
        if current in loops and current not in reachable:
            reachable.append(current)
        for target in edges.get(current, []):
            if target not in seen_reach:
                seen_reach.add(target)
                queue.append(target)
    conflicts = []
    for cond in sorted(edges):
        if len(edges[cond]) > 1:
            conflicts.append({"condition": cond, "actions": sorted(edges[cond])})
    return {
        "task_id": "cx-helpdesk-trigger-loop-lint",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "seeded": seeded,
        "rows": rows,
        "loops": sorted(loops),
        "reachable": sorted(reachable),
        "conflicts": conflicts,
        "counts": {"rules": len(rows), "nodes": len(nodes), "loops": len(loops), "conflicts": len(conflicts)},
        "verdict": "PASS" if not loops and not conflicts else "FAIL",
        "tie_out": {
            "edges_math": sum(len(targets) for targets in edges.values()) <= len(rows),
            "conflict_math": all(len(group["actions"]) > 1 for group in conflicts),
            "partition": len(set(loops)) == len(loops),
            "grounded": True,
        },
    }


SOLVERS = {
    "cx-gmc-feed-taxonomy-lint": _solve_gmc,
    "cx-gmroi-turn-earn-index": _solve_gmroi,
    "cx-goodwill-credit-cap-audit": _solve_goodwill,
    "cx-grandfathered-sku-ledger": _solve_legacy,
    "cx-graphql-dep-caller-gate": _solve_graphql,
    "cx-growth-ice-score-velocity": _solve_ice,
    "cx-gs1-prefix-brand-match": _solve_gs1,
    "cx-gsc-brand-nonbrand-split": _solve_gsc,
    "cx-gsc-ctr-curve-opportunity": _solve_ctr,
    "cx-gsc-striking-distance-rank": _solve_striking,
    "cx-gtin-collision-audit": _solve_gtin,
    "cx-gtm-container-pii-audit": _solve_gtm,
    "cx-gtm-launch-tier-gate-qa": _solve_launch,
    "cx-gwp-threshold-stock-check": _solve_gwp,
    "cx-har-console-bug-brief": _solve_har,
    "cx-hardware-doa-30d-swap-gate": _solve_doa,
    "cx-hazmat-un-wh-check": _solve_hazmat,
    "cx-helpdesk-dlq-sync-reconcile": _solve_dlq,
    "cx-helpdesk-rbac-perm-audit": _solve_rbac,
    "cx-helpdesk-trigger-loop-lint": _solve_trigger,
}

SECTIONS = {
    "cx-gmc-feed-taxonomy-lint": ("feed", "currency", "items", "findings", "counts", "verdict"),
    "cx-gmroi-turn-earn-index": ("period", "weeks", "rows", "totals", "best", "verdict"),
    "cx-goodwill-credit-cap-audit": ("caps", "rows", "customers", "findings", "counts", "verdict"),
    "cx-grandfathered-sku-ledger": ("list", "rows", "active_legacy", "totals", "findings", "counts", "verdict"),
    "cx-graphql-dep-caller-gate": ("fields", "calls", "blocking", "unlisted_calls", "counts", "verdict"),
    "cx-growth-ice-score-velocity": ("weeks", "rows", "invalid", "velocity", "top", "counts", "verdict"),
    "cx-gs1-prefix-brand-match": ("prefixes", "rows", "findings", "counts", "verdict"),
    "cx-gsc-brand-nonbrand-split": ("brands", "rows", "brand", "nonbrand", "totals", "verdict"),
    "cx-gsc-ctr-curve-opportunity": ("baselines", "rows", "underperformers", "totals", "counts", "verdict"),
    "cx-gsc-striking-distance-rank": ("range", "floor", "brands", "rows", "eligible", "excluded", "totals", "counts", "verdict"),
    "cx-gtin-collision-audit": ("width", "channels", "rows", "collisions", "counts", "verdict"),
    "cx-gtm-container-pii-audit": ("pii", "rows", "counts", "verdict"),
    "cx-gtm-launch-tier-gate-qa": ("tier", "required", "rows", "missing", "extra", "counts", "verdict"),
    "cx-gwp-threshold-stock-check": ("minimum", "price", "rows", "eligible", "counts", "verdict"),
    "cx-har-console-bug-brief": ("console", "requests", "failing", "redaction", "counts", "verdict"),
    "cx-hardware-doa-30d-swap-gate": ("sla_days", "codes", "hold", "rows", "counts", "verdict"),
    "cx-hazmat-un-wh-check": ("cargo", "limit_wh", "rows", "un_codes", "counts", "verdict"),
    "cx-helpdesk-dlq-sync-reconcile": ("escalated", "linked", "missing", "unexpected", "replay", "counts", "verdict"),
    "cx-helpdesk-rbac-perm-audit": ("threshold", "restricted", "rows", "counts", "verdict"),
    "cx-helpdesk-trigger-loop-lint": ("seeded", "rows", "loops", "reachable", "conflicts", "counts", "verdict"),
}


FIX_EMPTY = "FIX: output is empty"
FIX_JSON = "FIX: output is not valid JSON"
FIX_OBJECT = "FIX: output must be one JSON object"
FIX_BRIEF = "FIX: the case brief is not a readable two-key card"
FIX_BRIEF_TASK = "FIX: the case brief names an unknown task"
FIX_BRIEF_KEYS = "FIX: the case brief does not match its task key signature"
FIX_TASK_MATCH = "FIX: output task_id does not match the brief"
FIX_ENTITY = "FIX: copied entity does not match the brief"
FIX_DATE = "FIX: copied date does not match the brief"
FIX_TIE = "FIX: tie-out block does not match the brief"
FIX_KEYS = "FIX: output has extra or missing top-level keys"
FIX_EXPECTED_MISSING = "FIX: the case expected result is missing"
FIX_TASK_KEYS = "FIX: copied lines match "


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
    text = case_input if isinstance(case_input, str) else None
    if text is None:
        return None
    card = _parse(text)
    if not isinstance(card, dict) or set(card) != {"task_id", "lines"}:
        return None
    task_id = card.get("task_id")
    lines = card.get("lines")
    if not isinstance(task_id, str) or not isinstance(lines, list) or not lines:
        return None
    if not all(isinstance(line, str) for line in lines):
        return None
    return task_id, lines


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
    doc = Doc(lines)
    if not all(key in doc.values for key in SIGNATURE[task_id]):
        others = [other for other in TASK_IDS if all(key in doc.values for key in SIGNATURE[other])]
        if len(others) == 1:
            return [FIX_TASK_KEYS + others[0] + " keys, set task_id to " + others[0]]
        return [FIX_BRIEF_KEYS]
    if obj.get("task_id") != task_id:
        return [FIX_TASK_MATCH]
    want = SOLVERS[task_id](doc)
    issues = []
    if not _same(obj.get("entity"), want["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        _issue(issues, FIX_DATE)
    for section in SECTIONS[task_id]:
        if not _same(obj.get(section), want[section]):
            _issue(issues, "FIX: " + section + " does not match the brief")
    if not _same(obj.get("tie_out"), want["tie_out"]):
        _issue(issues, FIX_TIE)
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    return issues


def _grade(task_id, obj, expected, label):
    problems = []
    for key in ("task_id", "entity", "date") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: " + label + " has extra or missing top-level keys")
    return problems


def _grade_gmc(obj, expected):
    return _grade("cx-gmc-feed-taxonomy-lint", obj, expected, "feed lint")

def _grade_gmroi(obj, expected):
    return _grade("cx-gmroi-turn-earn-index", obj, expected, "gmroi table")

def _grade_goodwill(obj, expected):
    return _grade("cx-goodwill-credit-cap-audit", obj, expected, "goodwill caps")

def _grade_legacy(obj, expected):
    return _grade("cx-grandfathered-sku-ledger", obj, expected, "legacy ledger")

def _grade_graphql(obj, expected):
    return _grade("cx-graphql-dep-caller-gate", obj, expected, "graphql gate")

def _grade_ice(obj, expected):
    return _grade("cx-growth-ice-score-velocity", obj, expected, "ice backlog")

def _grade_gs1(obj, expected):
    return _grade("cx-gs1-prefix-brand-match", obj, expected, "gs1 brands")

def _grade_gsc(obj, expected):
    return _grade("cx-gsc-brand-nonbrand-split", obj, expected, "brand split")

def _grade_ctr(obj, expected):
    return _grade("cx-gsc-ctr-curve-opportunity", obj, expected, "ctr curve")

def _grade_striking(obj, expected):
    return _grade("cx-gsc-striking-distance-rank", obj, expected, "striking distance")

def _grade_gtin(obj, expected):
    return _grade("cx-gtin-collision-audit", obj, expected, "gtin audit")

def _grade_gtm(obj, expected):
    return _grade("cx-gtm-container-pii-audit", obj, expected, "gtm audit")

def _grade_launch(obj, expected):
    return _grade("cx-gtm-launch-tier-gate-qa", obj, expected, "launch gate")

def _grade_gwp(obj, expected):
    return _grade("cx-gwp-threshold-stock-check", obj, expected, "gwp check")

def _grade_har(obj, expected):
    return _grade("cx-har-console-bug-brief", obj, expected, "har brief")

def _grade_doa(obj, expected):
    return _grade("cx-hardware-doa-30d-swap-gate", obj, expected, "doa gate")

def _grade_hazmat(obj, expected):
    return _grade("cx-hazmat-un-wh-check", obj, expected, "hazmat check")

def _grade_dlq(obj, expected):
    return _grade("cx-helpdesk-dlq-sync-reconcile", obj, expected, "dlq reconcile")

def _grade_rbac(obj, expected):
    return _grade("cx-helpdesk-rbac-perm-audit", obj, expected, "rbac audit")

def _grade_trigger(obj, expected):
    return _grade("cx-helpdesk-trigger-loop-lint", obj, expected, "trigger lint")


GRADERS = {
    "cx-gmc-feed-taxonomy-lint": _grade_gmc,
    "cx-gmroi-turn-earn-index": _grade_gmroi,
    "cx-goodwill-credit-cap-audit": _grade_goodwill,
    "cx-grandfathered-sku-ledger": _grade_legacy,
    "cx-graphql-dep-caller-gate": _grade_graphql,
    "cx-growth-ice-score-velocity": _grade_ice,
    "cx-gs1-prefix-brand-match": _grade_gs1,
    "cx-gsc-brand-nonbrand-split": _grade_gsc,
    "cx-gsc-ctr-curve-opportunity": _grade_ctr,
    "cx-gsc-striking-distance-rank": _grade_striking,
    "cx-gtin-collision-audit": _grade_gtin,
    "cx-gtm-container-pii-audit": _grade_gtm,
    "cx-gtm-launch-tier-gate-qa": _grade_launch,
    "cx-gwp-threshold-stock-check": _grade_gwp,
    "cx-har-console-bug-brief": _grade_har,
    "cx-hardware-doa-30d-swap-gate": _grade_doa,
    "cx-hazmat-un-wh-check": _grade_hazmat,
    "cx-helpdesk-dlq-sync-reconcile": _grade_dlq,
    "cx-helpdesk-rbac-perm-audit": _grade_rbac,
    "cx-helpdesk-trigger-loop-lint": _grade_trigger,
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
