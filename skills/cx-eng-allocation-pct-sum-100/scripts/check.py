#!/usr/bin/env python3
"""Two-layer checker for the twenty commerce, customer-success and engineering-ops briefs.

Layer 1, runtime: reads only the case brief, recomputes the whole result with the same Decimal
rules, and compares every copied field, count, id, entity, date and tie-out. It never reads the
expected answer. Layer 2, grade: one dedicated strict comparison per task against the case
expected card. Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

getcontext().prec = 40

# === SHARED-CORE-START ===
TASK_IDS = (
    "cx-eng-allocation-pct-sum-100",
    "cx-enrich-waterfall-stale-audit",
    "cx-enterprise-branch-hq-map",
    "cx-enterprise-nextstep-exec-qa",
    "cx-enterprise-sla-addendum-qa",
    "cx-entitlement-pricing-parity",
    "cx-env-os-version-extract",
    "cx-eoq-moq-order-round",
    "cx-epic-point-progress-rollup",
    "cx-error-doc-link-map-lint",
    "cx-escaped-defect-ratio-calc",
    "cx-ethoca-alert-refund-race",
    "cx-eu-30day-lowest-price-audit",
    "cx-eu-ioss-150-threshold-calc",
    "cx-event-lead-scan-normalize",
    "cx-event-payload-schema-qa",
    "cx-event-prop-pii-scan",
    "cx-event-speaker-asset-audit",
    "cx-exchange-tax-diff-calc",
    "cx-exec-sponsor-touch-audit",
)

SIGNATURE = {
    "cx-eng-allocation-pct-sum-100": ("entity", "date", "target", "squads"),
    "cx-enrich-waterfall-stale-audit": ("entity", "date", "policy", "leads"),
    "cx-enterprise-branch-hq-map": ("entity", "date", "hq", "offices"),
    "cx-enterprise-nextstep-exec-qa": ("entity", "date", "gate", "deals"),
    "cx-enterprise-sla-addendum-qa": ("entity", "date", "cap", "tiers"),
    "cx-entitlement-pricing-parity": ("entity", "date", "plan", "fields"),
    "cx-env-os-version-extract": ("entity", "date", "rules", "tickets"),
    "cx-eoq-moq-order-round": ("entity", "date", "setup", "skus"),
    "cx-epic-point-progress-rollup": ("entity", "date", "flag", "stories"),
    "cx-error-doc-link-map-lint": ("entity", "date", "host", "codes"),
    "cx-escaped-defect-ratio-calc": ("entity", "date", "rate", "bugs"),
    "cx-ethoca-alert-refund-race": ("entity", "date", "window", "orders"),
    "cx-eu-30day-lowest-price-audit": ("entity", "date", "sale", "history"),
    "cx-eu-ioss-150-threshold-calc": ("entity", "date", "fx", "carts"),
    "cx-event-lead-scan-normalize": ("entity", "date", "booth", "scans"),
    "cx-event-payload-schema-qa": ("entity", "date", "schema", "events"),
    "cx-event-prop-pii-scan": ("entity", "date", "scan", "props"),
    "cx-event-speaker-asset-audit": ("entity", "date", "limits", "speakers"),
    "cx-exchange-tax-diff-calc": ("entity", "date", "tax", "swaps"),
    "cx-exec-sponsor-touch-audit": ("entity", "date", "touch", "accounts"),
}

ZERO = Decimal(0)
CENT = Decimal("0.01")
HUNDRED = Decimal(100)
IOSS_LIMIT = Decimal("150.00")
SEMVER = re.compile(r"^\d+(?:\.\d+){0,3}$")
NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")
PII_RULES = (
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{2,}")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("ip", re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")),
    ("pan", re.compile(r"\b\d{13,19}\b")),
    ("phone", re.compile(r"\b\d{3}[ .-]\d{3}[ .-]\d{4}\b")),
)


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


def _q(value, places=2):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return format(out, "f")


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except (TypeError, ValueError):
        _fail("bad " + label)


def _opts(raw, label="options"):
    out = {}
    for part in str(raw).split(";"):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            _fail("bad " + label)
        key, value = part.split("=", 1)
        out[key.strip().lower()] = value.strip()
    return out


def _rows(raw):
    return [row.split() for row in str(raw).split(";") if row.strip()]


def _title(text):
    words = []
    for chunk in str(text).replace("_", " ").split():
        words.append("-".join(part[:1].upper() + part[1:].lower() for part in chunk.split("-")))
    return " ".join(words)


def _digits(text):
    return "".join(ch for ch in str(text) if ch.isdigit())


def _luhn(text):
    total = 0
    for index, ch in enumerate(reversed(text)):
        digit = int(ch)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _apportion(weights, total):
    exact = [Decimal(weight) * HUNDRED / Decimal(total) for weight in weights]
    floors = [value.quantize(CENT, rounding=ROUND_DOWN) for value in exact]
    shortfall = int((HUNDRED - sum(floors)) / CENT)
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - floors[i]), i))
    for index in order[:shortfall]:
        floors[index] += CENT
    return floors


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
                key, value = pair
                name = _norm(key)
                if name in ("task", "task id"):
                    continue
                self.values.setdefault(name, []).append(value)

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
        return list(self.values.get(_norm(name), []))


# ---------------------------------------------------------------- 1. allocation mix


def _solve_alloc(doc):
    opts = _opts(doc.require("target"), "target")
    order = ("feature", "debt", "bug", "ktlo")
    target = {}
    for key, name in zip(("f", "d", "b", "k"), order):
        target[name] = _dec(opts.get(key), "target " + key)
    if sum(target.values()) != HUNDRED:
        _fail("target mix must sum to 100")
    band = _dec(opts.get("band"), "band")
    squads = []
    totals = dict((name, 0) for name in order)
    for row in _rows(doc.require("squads")):
        if len(row) != 5:
            _fail("bad squads row")
        points = [_int(value, "points") for value in row[1:]]
        if min(points) < 0:
            _fail("bad points")
        for bucket, value in zip(order, points):
            totals[bucket] += value
        squads.append({"name": row[0], "points": sum(points)})
    if not squads:
        _fail("missing squads")
    total = sum(totals.values())
    if total <= 0:
        _fail("no points")
    bucket_pct = _apportion([totals[name] for name in order], total)
    squad_pct = _apportion([row["points"] for row in squads], total)
    buckets = []
    drift = {}
    for index, name in enumerate(order):
        drift[name] = _q(bucket_pct[index] - target[name], 2)
        buckets.append({
            "bucket": name,
            "points": totals[name],
            "pct": _q(bucket_pct[index], 2),
            "target_pct": _q(target[name], 2),
        })
    for index, row in enumerate(squads):
        row["pct"] = _q(squad_pct[index], 2)
    worst = max(abs(Decimal(value)) for value in drift.values())
    return {
        "task_id": "cx-eng-allocation-pct-sum-100",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "buckets": buckets,
        "squads": squads,
        "total_points": total,
        "drift": drift,
        "verdict": "pass" if worst <= band else "review",
        "tie_out": {
            "bucket_pct_sum": sum(Decimal(row["pct"]) for row in buckets) == HUNDRED,
            "squad_pct_sum": sum(Decimal(row["pct"]) for row in squads) == HUNDRED,
            "points_sum": sum(row["points"] for row in squads) == total,
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 2. enrichment waterfall


def _solve_enrich(doc):
    opts = _opts(doc.require("policy"), "policy")
    stale_days = _int(opts.get("stale"), "stale")
    order = [part.strip().lower() for part in str(opts.get("order", "")).split(",") if part.strip()]
    if not order:
        _fail("missing provider order")
    as_of = _iso(doc.require("date"), "date")
    leads = []
    findings = []
    for row in _rows(doc.require("leads")):
        if len(row) < 2:
            _fail("bad leads row")
        lead_id = row[0]
        fields = {}
        for token in row[1:]:
            if "=" not in token:
                _fail("bad leads field")
            key, value = token.split("=", 1)
            value = value.strip()
            fields[key.strip().lower()] = None if value.lower() == "none" else value
        source = "none"
        stamp = None
        if fields.get("human"):
            source = "human"
            stamp = fields["human"]
        else:
            for provider in order:
                if fields.get(provider):
                    source = provider
                    stamp = fields[provider]
                    break
        if stamp is None:
            leads.append({"lead": lead_id, "source": "none", "date": None, "days": -1, "stale": True})
            findings.append({"code": "NO_SOURCE", "lead": lead_id})
            continue
        touched = _iso(stamp, "lead date")
        days = (as_of - touched).days
        if days < 0:
            _fail("lead date is after the as-of date")
        stale = days > stale_days
        if stale:
            findings.append({"code": "STALE", "lead": lead_id})
        leads.append({
            "lead": lead_id,
            "source": source,
            "date": touched.isoformat(),
            "days": days,
            "stale": stale,
        })
    if not leads:
        _fail("missing leads")
    stale_count = sum(1 for row in leads if row["stale"])
    human_count = sum(1 for row in leads if row["source"] == "human")
    return {
        "task_id": "cx-enrich-waterfall-stale-audit",
        "entity": doc.require("entity").strip(),
        "date": as_of.isoformat(),
        "leads": leads,
        "findings": findings,
        "summary": {"leads": len(leads), "stale": stale_count, "human": human_count},
        "verdict": "pass" if not stale_count else "review",
        "tie_out": {
            "stale_flagged": stale_count
            == sum(1 for row in findings if row["code"] in ("STALE", "NO_SOURCE")),
            "dated": all(row["date"] for row in leads if row["source"] != "none"),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 3. branch to hq map


def _solve_branch(doc):
    hq = _opts(doc.require("hq"), "hq")
    if not hq:
        _fail("missing hq map")
    offices = []
    findings = []
    mapped = 0
    seen = set()
    for row in _rows(doc.require("offices")):
        if len(row) != 2:
            _fail("bad offices row")
        office_id, fqdn = row
        labels = [part for part in fqdn.lower().split(".") if part]
        hits = sorted(brand for brand in hq if brand in labels)
        if len(hits) > 1:
            _fail("office matches more than one hq")
        if office_id in seen:
            findings.append({"code": "DUPLICATE_ID", "office": office_id})
        seen.add(office_id)
        if hits:
            parent = hq[hits[0]]
            mapped += 1
        else:
            parent = "none"
            findings.append({"code": "UNMAPPED", "office": office_id})
        offices.append({"office": office_id, "fqdn": fqdn.lower(), "hq": parent})
    if not offices:
        _fail("missing offices")
    counts = {"offices": len(offices), "mapped": mapped, "unmapped": len(offices) - mapped}
    return {
        "task_id": "cx-enterprise-branch-hq-map",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "offices": offices,
        "counts": counts,
        "findings": findings,
        "tie_out": {
            "bijection": counts["mapped"] + counts["unmapped"] == counts["offices"],
            "parents_known": all(row["hq"] == "none" or row["hq"] in hq.values() for row in offices),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 4. next step and exec


def _solve_nextstep(doc):
    opts = _opts(doc.require("gate"), "gate")
    min_arr = _dec(opts.get("min_arr"), "min_arr")
    levels = [part.strip().lower() for part in str(opts.get("exec_levels", "")).split(",") if part.strip()]
    if not levels:
        _fail("missing exec levels")
    as_of = _iso(doc.require("date"), "date")
    deals = []
    findings = []
    in_scope = 0
    failing = 0
    for row in _rows(doc.require("deals")):
        if len(row) != 5:
            _fail("bad deals row")
        deal_id, arr_raw, step_raw, legal, level = row
        arr = _dec(arr_raw, "arr")
        step = _iso(step_raw, "next step")
        reasons = []
        if arr >= min_arr:
            in_scope += 1
            if step <= as_of:
                reasons.append("NEXT_STEP_STALE")
            if legal.lower() != "legal":
                reasons.append("LEGAL_UNVERIFIED")
            if level.lower() not in levels:
                reasons.append("NO_EXEC")
        if reasons:
            failing += 1
        for code in reasons:
            findings.append({"code": code, "deal": deal_id})
        deals.append({
            "deal": deal_id,
            "arr": _q(arr, 2),
            "next_step": step.isoformat(),
            "legal": legal.lower(),
            "exec": level.lower(),
            "ok": not reasons,
            "reasons": reasons,
        })
    if not deals:
        _fail("missing deals")
    return {
        "task_id": "cx-enterprise-nextstep-exec-qa",
        "entity": doc.require("entity").strip(),
        "date": as_of.isoformat(),
        "deals": deals,
        "findings": findings,
        "counts": {"deals": len(deals), "in_scope": in_scope, "failing": failing},
        "verdict": "pass" if not failing else "review",
        "tie_out": {
            "scope_counts": in_scope <= len(deals),
            "reason_count": sum(len(row["reasons"]) for row in deals) == len(findings),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 5. sla addendum


def _solve_sla(doc):
    opts = _opts(doc.require("cap"), "cap")
    max_credit = _dec(opts.get("max_credit"), "max_credit")
    tiers = []
    findings = []
    previous = None
    for row in _rows(doc.require("tiers")):
        if len(row) != 3:
            _fail("bad tiers row")
        uptime_raw, credit_raw, exclusion = row
        uptime = _dec(uptime_raw, "uptime")
        if uptime <= 0 or uptime > HUNDRED:
            _fail("bad uptime")
        credit = _dec(credit_raw, "credit")
        if credit < 0:
            _fail("bad credit")
        clauses = []
        if credit > max_credit:
            clauses.append("CREDIT_OVER_CAP")
        if exclusion.lower() != "yes":
            clauses.append("MISSING_EXCLUSION")
        if previous is not None and uptime <= previous:
            clauses.append("TIER_ORDER")
        previous = uptime
        tiers.append({
            "uptime": uptime_raw,
            "credit_pct": _q(credit, 2),
            "exclusion": exclusion.lower() == "yes",
            "ok": not clauses,
            "faults": clauses,
        })
        for code in clauses:
            findings.append({"code": code, "uptime": uptime_raw})
    if not tiers:
        _fail("missing tiers")
    failing = sum(1 for row in tiers if not row["ok"])
    return {
        "task_id": "cx-enterprise-sla-addendum-qa",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "tiers": tiers,
        "findings": findings,
        "counts": {"tiers": len(tiers), "failing": failing},
        "verdict": "pass" if not failing else "review",
        "tie_out": {
            "fault_count": sum(len(row["faults"]) for row in tiers) == len(findings),
            "ok_sum": failing == sum(1 for row in tiers if row["faults"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 6. entitlement parity


def _values_equal(left, right):
    if NUMBER.match(left) and NUMBER.match(right):
        return Decimal(left) == Decimal(right)
    return left.strip().lower() == right.strip().lower()


def _solve_parity(doc):
    plan = _opts(doc.require("plan"), "plan")
    tiers = [part.strip().lower() for part in str(plan.get("tiers", "")).split(",") if part.strip()]
    if not tiers:
        _fail("missing tiers")
    fields = []
    drift = []
    for row in _rows(doc.require("fields")):
        if len(row) != 4:
            _fail("bad fields row")
        name, tier, backend, marketing = row
        if tier.lower() not in tiers:
            _fail("unknown tier")
        same = _values_equal(backend, marketing)
        fields.append({
            "field": name.lower(),
            "tier": tier.lower(),
            "backend": backend,
            "marketing": marketing,
            "ok": same,
        })
        if not same:
            drift.append({"field": name.lower(), "tier": tier.lower()})
    if not fields:
        _fail("missing fields")
    return {
        "task_id": "cx-entitlement-pricing-parity",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "fields": fields,
        "drift": drift,
        "summary": {"fields": len(fields), "drift": len(drift)},
        "verdict": "pass" if not drift else "drift",
        "tie_out": {
            "drift_count": len(drift) == sum(1 for row in fields if not row["ok"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 7. os version extract


def _solve_envos(doc):
    opts = _opts(doc.require("rules"), "rules")
    names = [part.strip().lower() for part in str(opts.get("os", "")).split(",") if part.strip()]
    if not names:
        _fail("missing os list")
    tickets = []
    for row in _rows(doc.require("tickets")):
        if len(row) != 7:
            _fail("bad tickets row")
        ticket, os_name, os_ver, browser, browser_ver, app, hardware = row
        os_name = os_name.lower()
        if os_name != "unknown" and os_name not in names:
            _fail("unknown os")
        for value in (os_ver, browser_ver, app):
            if value.lower() != "unknown" and SEMVER.match(value) is None:
                _fail("bad version")
        unknown = sum(1 for value in (os_name, os_ver, browser, browser_ver, app, hardware)
                      if value.lower() == "unknown")
        tickets.append({
            "ticket": ticket,
            "os": {"name": os_name, "version": os_ver},
            "browser": {"name": browser.lower(), "version": browser_ver},
            "app": app,
            "hardware": hardware,
            "complete": unknown == 0,
        })
    if not tickets:
        _fail("missing tickets")
    complete = sum(1 for row in tickets if row["complete"])
    return {
        "task_id": "cx-env-os-version-extract",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "tickets": tickets,
        "summary": {"tickets": len(tickets), "complete": complete},
        "verdict": "pass" if complete == len(tickets) else "review",
        "tie_out": {
            "complete_count": complete == sum(
                1 for row in tickets
                if "unknown" not in (row["os"]["name"], row["os"]["version"], row["browser"]["name"],
                                     row["browser"]["version"], row["app"], row["hardware"])
            ),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 8. eoq with moq


def _solve_eoq(doc):
    setup = _opts(doc.require("setup"), "setup")
    cost = _dec(setup.get("cost"), "cost")
    hold = _dec(setup.get("hold"), "hold")
    if cost <= 0 or hold <= 0:
        _fail("bad setup")
    skus = []
    order_value = ZERO
    for row in _rows(doc.require("skus")):
        if len(row) != 5:
            _fail("bad skus row")
        sku, demand_raw, unit_raw, moq_raw, case_raw = row
        demand = _dec(demand_raw, "demand")
        unit = _dec(unit_raw, "unit")
        moq = _int(moq_raw, "moq")
        case = _int(case_raw, "case")
        if demand <= 0 or unit <= 0 or moq <= 0 or case <= 0:
            _fail("bad sku values")
        holding = unit * hold / HUNDRED
        eoq = (Decimal(2) * demand * cost / holding).sqrt()
        base = max(int(eoq.to_integral_value(rounding=ROUND_CEILING)), moq)
        order_qty = -(-base // case) * case
        skus.append({
            "sku": sku,
            "eoq": _q(eoq, 2),
            "moq": moq,
            "case_pack": case,
            "order_qty": order_qty,
            "cases": order_qty // case,
            "annual_holding": _q(holding * order_qty / 2, 2),
            "moq_bound": moq > eoq,
        })
        order_value += unit * order_qty
    if not skus:
        _fail("missing skus")
    return {
        "task_id": "cx-eoq-moq-order-round",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "skus": skus,
        "totals": {"skus": len(skus), "order_value": _q(order_value, 2)},
        "tie_out": {
            "case_multiple": all(row["order_qty"] % row["case_pack"] == 0 for row in skus),
            "moq_floor": all(row["order_qty"] >= row["moq"] for row in skus),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 9. epic rollup


def _solve_epic(doc):
    opts = _opts(doc.require("flag"), "flag")
    max_unest = _dec(opts.get("max_unest"), "max_unest")
    data = {}
    order = []
    for row in _rows(doc.require("stories")):
        if len(row) != 4:
            _fail("bad stories row")
        epic, story, status, points_raw = row
        status = status.lower()
        if status not in ("done", "prog", "todo"):
            _fail("bad status")
        if epic not in data:
            data[epic] = {"done": 0, "prog": 0, "todo": 0, "unestimated": 0, "stories": 0}
            order.append(epic)
        cell = data[epic]
        cell["stories"] += 1
        if points_raw.lower() == "none":
            cell["unestimated"] += 1
        else:
            cell[status] += _int(points_raw, "points")
    if not order:
        _fail("missing stories")
    epics = []
    findings = []
    for epic in order:
        cell = data[epic]
        total = cell["done"] + cell["prog"] + cell["todo"]
        unest_pct = Decimal(cell["unestimated"]) * HUNDRED / Decimal(cell["stories"])
        done_pct = ZERO if total == 0 else Decimal(cell["done"]) * HUNDRED / Decimal(total)
        flagged = unest_pct > max_unest
        if flagged:
            findings.append({"code": "UNEST_GT_20", "epic": epic})
        epics.append({
            "epic": epic,
            "done": cell["done"],
            "prog": cell["prog"],
            "todo": cell["todo"],
            "total": total,
            "done_pct": _q(done_pct, 1),
            "unestimated": cell["unestimated"],
            "unest_pct": _q(unest_pct, 1),
            "flag": flagged,
        })
    return {
        "task_id": "cx-epic-point-progress-rollup",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "epics": epics,
        "findings": findings,
        "summary": {"epics": len(epics), "flagged": len(findings)},
        "verdict": "pass" if not findings else "review",
        "tie_out": {
            "point_sum": all(row["done"] + row["prog"] + row["todo"] == row["total"] for row in epics),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 10. error doc links


def _solve_errdocs(doc):
    host = doc.require("host").strip().lower()
    if not host or "/" not in host:
        _fail("bad host")
    prefix = "https://" + host + "/"
    codes = []
    findings = []
    seen = set()
    for row in _rows(doc.require("codes")):
        if len(row) != 4:
            _fail("bad codes row")
        code, message, url, step = row
        faults = []
        low = message.lower()
        if "traceback" in low or "exception" in low or " at " in low:
            faults.append("STACK_TRACE")
        if "#" not in url:
            faults.append("MISSING_ANCHOR")
        elif url.split("#", 1)[1] != code:
            faults.append("BAD_ANCHOR")
        if not url.lower().startswith(prefix):
            faults.append("BAD_URL")
        if step.lower() in ("none", ""):
            faults.append("MISSING_STEP")
        if code in seen:
            faults.append("DUP_CODE")
        seen.add(code)
        codes.append({
            "code": code,
            "message": message,
            "url": url,
            "step": step,
            "ok": not faults,
            "faults": faults,
        })
        for fault in faults:
            findings.append({"code": fault, "error": code})
    if not codes:
        _fail("missing codes")
    failing = sum(1 for row in codes if not row["ok"])
    return {
        "task_id": "cx-error-doc-link-map-lint",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "codes": codes,
        "findings": findings,
        "counts": {"codes": len(codes), "failing": failing},
        "verdict": "pass" if not failing else "review",
        "tie_out": {
            "fault_count": sum(len(row["faults"]) for row in codes) == len(findings),
            "count_sum": failing == sum(1 for row in codes if row["faults"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 11. defect escape rate


def _solve_escape(doc):
    opts = _opts(doc.require("rate"), "rate")
    tiers = [part.strip().upper() for part in str(opts.get("tiers", "")).split(",") if part.strip()]
    if not tiers:
        _fail("missing tiers")
    data = {}
    order = []
    for row in _rows(doc.require("bugs")):
        if len(row) != 4:
            _fail("bad bugs row")
        release, source, tier, count_raw = row
        source = source.lower()
        tier = tier.upper()
        if source not in ("qa", "prod"):
            _fail("bad source")
        if tier not in tiers:
            _fail("bad tier")
        if release not in data:
            data[release] = {}
            order.append(release)
        cell = data[release].setdefault(tier, {"qa": 0, "prod": 0})
        cell[source] += _int(count_raw, "count")
    if not order:
        _fail("missing bugs")
    releases = []
    findings = []
    grand_qa = 0
    grand_prod = 0
    for release in order:
        cells = []
        qa_total = 0
        prod_total = 0
        for tier in tiers:
            cell = data[release].get(tier, {"qa": 0, "prod": 0})
            total = cell["qa"] + cell["prod"]
            rate = ZERO if total == 0 else Decimal(cell["prod"]) * HUNDRED / Decimal(total)
            cells.append({
                "tier": tier,
                "qa": cell["qa"],
                "prod": cell["prod"],
                "rate": _q(rate, 2),
            })
            qa_total += cell["qa"]
            prod_total += cell["prod"]
        total = qa_total + prod_total
        rate = ZERO if total == 0 else Decimal(prod_total) * HUNDRED / Decimal(total)
        if Decimal(_q(rate, 2)) >= Decimal(50):
            findings.append({"code": "HIGH_ESCAPE", "release": release})
        releases.append({
            "release": release,
            "tiers": cells,
            "qa": qa_total,
            "prod": prod_total,
            "rate": _q(rate, 2),
        })
        grand_qa += qa_total
        grand_prod += prod_total
    overall_total = grand_qa + grand_prod
    overall_rate = ZERO if overall_total == 0 else Decimal(grand_prod) * HUNDRED / Decimal(overall_total)
    return {
        "task_id": "cx-escaped-defect-ratio-calc",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "releases": releases,
        "overall": {"qa": grand_qa, "prod": grand_prod, "rate": _q(overall_rate, 2)},
        "findings": findings,
        "tie_out": {
            "tier_sums": all(
                sum(cell["qa"] for cell in row["tiers"]) == row["qa"]
                and sum(cell["prod"] for cell in row["tiers"]) == row["prod"]
                for row in releases
            ),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 12. refund gate


def _solve_refund(doc):
    opts = _opts(doc.require("window"), "window")
    hours = _dec(opts.get("hours"), "hours")
    if hours <= 0:
        _fail("bad window")
    orders = []
    findings = []
    refund_total = ZERO
    for row in _rows(doc.require("orders")):
        if len(row) != 4:
            _fail("bad orders row")
        order_id, status, age_raw, amount_raw = row
        status = status.lower()
        if status not in ("unshipped", "packed", "shipped"):
            _fail("bad status")
        age = _dec(age_raw, "age")
        amount = _dec(amount_raw, "amount")
        if age < 0 or amount < 0:
            _fail("bad order values")
        if status == "unshipped" and age < hours:
            decision = "refund"
            refund_total += amount
        else:
            decision = "dispute"
            findings.append({"code": "WINDOW_EXPIRED" if age >= hours else "SHIPPED", "order": order_id})
        orders.append({
            "order": order_id,
            "status": status,
            "hours": _q(age, 2),
            "amount": _q(amount, 2),
            "decision": decision,
        })
    if not orders:
        _fail("missing orders")
    return {
        "task_id": "cx-ethoca-alert-refund-race",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "orders": orders,
        "refund_total": _q(refund_total, 2),
        "findings": findings,
        "verdict": "refund" if refund_total > 0 else "dispute",
        "tie_out": {
            "refund_sum": sum(Decimal(row["amount"]) for row in orders if row["decision"] == "refund")
            == Decimal(_q(refund_total, 2)),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 13. eu 30 day price


def _solve_eupricing(doc):
    opts = _opts(doc.require("sale"), "sale")
    start = _iso(opts.get("start"), "start")
    strikes = {}
    for part in str(opts.get("strikes", "")).split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            _fail("bad strikes")
        sku, price = part.split(":", 1)
        strikes[sku.strip()] = _dec(price, "strike")
    if not strikes:
        _fail("missing strikes")
    window_start = start - timedelta(days=30)
    history = {}
    for row in _rows(doc.require("history")):
        if len(row) != 3:
            _fail("bad history row")
        sku, day_raw, price_raw = row
        day = _iso(day_raw, "price date")
        history.setdefault(sku, []).append((day, _dec(price_raw, "price")))
    skus = []
    findings = []
    checked = 0
    mismatched = 0
    for sku, strike in strikes.items():
        points = [price for day, price in history.get(sku, []) if window_start <= day < start]
        if not points:
            skus.append({"sku": sku, "min_price": None, "strike": _q(strike, 2), "match": False, "points": 0})
            findings.append({"code": "MISSING_HISTORY", "sku": sku})
            mismatched += 1
            continue
        low = min(points)
        match = _q(low, 2) == _q(strike, 2)
        checked += 1
        if not match:
            mismatched += 1
            findings.append({"code": "STRIKE_MISMATCH", "sku": sku})
        skus.append({
            "sku": sku,
            "min_price": _q(low, 2),
            "strike": _q(strike, 2),
            "match": match,
            "points": len(points),
        })
    summary = {"skus": len(skus), "checked": checked, "mismatch": mismatched}
    return {
        "task_id": "cx-eu-30day-lowest-price-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "skus": skus,
        "findings": findings,
        "summary": summary,
        "verdict": "pass" if not mismatched else "review",
        "tie_out": {
            "window_span": (start - window_start).days == 30,
            "mismatch_count": mismatched == sum(1 for row in skus if not row["match"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 14. ioss threshold


def _solve_ioss(doc):
    opts = _opts(doc.require("fx"), "fx")
    vat = _dec(opts.get("vat"), "vat")
    rates = {}
    for key, value in opts.items():
        if key == "vat":
            continue
        rates[key] = _dec(value, "fx rate")
    if not rates:
        _fail("missing rates")
    carts = []
    findings = []
    vat_total = ZERO
    ioss_count = 0
    ddp_count = 0
    for row in _rows(doc.require("carts")):
        if len(row) != 4:
            _fail("bad carts row")
        cart, ccy, subtotal_raw, incoterm = row
        ccy = ccy.lower()
        if ccy not in rates:
            _fail("unknown currency")
        subtotal = _dec(subtotal_raw, "subtotal")
        eur = subtotal * rates[ccy]
        eur_q = _q(eur, 2)
        ioss = Decimal(eur_q) <= IOSS_LIMIT
        ddp = incoterm.upper() == "DDP"
        vat_amt = eur * vat / HUNDRED
        vat_total += vat_amt
        if ioss:
            ioss_count += 1
            findings.append({"code": "IOSS_APPLIES", "cart": cart})
        if ddp:
            ddp_count += 1
            findings.append({"code": "DUTY_DDP", "cart": cart})
        carts.append({
            "cart": cart,
            "ccy": ccy.upper(),
            "subtotal": _q(subtotal, 2),
            "eur": eur_q,
            "ioss": ioss,
            "ddp": ddp,
            "vat": _q(vat_amt, 2),
        })
    if not carts:
        _fail("missing carts")
    return {
        "task_id": "cx-eu-ioss-150-threshold-calc",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "carts": carts,
        "vat_total": _q(vat_total, 2),
        "findings": findings,
        "counts": {"carts": len(carts), "ioss": ioss_count, "ddp": ddp_count},
        "tie_out": {
            "threshold": all(row["ioss"] == (Decimal(row["eur"]) <= IOSS_LIMIT) for row in carts),
            "vat_sum": sum(Decimal(row["vat"]) for row in carts) == Decimal(_q(vat_total, 2)),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 15. lead scan normalize


def _solve_leadscan(doc):
    opts = _opts(doc.require("booth"), "booth")
    campaign = opts.get("campaign", "").strip()
    if not campaign:
        _fail("missing campaign")
    existing = set(part.strip().lower() for part in str(opts.get("existing", "")).split(",") if part.strip())
    leads = []
    findings = []
    seen = set()
    counts = {"scans": 0, "new": 0, "existing": 0, "duplicate": 0}
    for row in _rows(doc.require("scans")):
        if len(row) != 4:
            _fail("bad scans row")
        email_raw, name_raw, company_raw, phone_raw = row
        email = email_raw.strip().lower()
        parts = email.split("@")
        if len(parts) != 2 or "." not in parts[1]:
            _fail("bad email")
        name = _title(name_raw)
        company = _title(company_raw)
        phone = _digits(phone_raw)
        if len(phone) == 11 and phone.startswith("1"):
            phone = phone[1:]
        if len(phone) != 10:
            _fail("bad phone")
        if email in seen:
            status = "duplicate"
            findings.append({"code": "DUPLICATE_SCAN", "lead": email})
        elif email in existing:
            status = "existing"
            findings.append({"code": "EXISTING_LEAD", "lead": email})
        else:
            status = "new"
        seen.add(email)
        counts["scans"] += 1
        counts[status] += 1
        leads.append({
            "email": email,
            "name": name,
            "company": company,
            "phone": phone,
            "status": status,
            "campaign": campaign,
        })
    if not leads:
        _fail("missing scans")
    return {
        "task_id": "cx-event-lead-scan-normalize",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "leads": leads,
        "counts": counts,
        "findings": findings,
        "verdict": "pass" if not counts["duplicate"] else "review",
        "tie_out": {
            "status_sum": counts["new"] + counts["existing"] + counts["duplicate"] == counts["scans"],
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 16. event schema qa


def _solve_schema(doc):
    opts = _opts(doc.require("schema"), "schema")
    if not opts:
        _fail("missing schema")
    spec = {}
    for event, props in opts.items():
        names = [part.strip().lower() for part in props.split(",") if part.strip()]
        if not names:
            _fail("bad schema")
        spec[event] = names
    events = []
    findings = []
    counts = {"events": 0, "unknown": 0, "missing": 0, "drift": 0}
    for row in _rows(doc.require("events")):
        if len(row) < 2:
            _fail("bad events row")
        event_id, name = row[0], row[1].lower()
        props = {}
        for token in row[2:]:
            if "=" not in token:
                _fail("bad event prop")
            key, value = token.split("=", 1)
            props[key.strip().lower()] = value
        missing = []
        drift = []
        if name not in spec:
            counts["unknown"] += 1
            findings.append({"code": "UNKNOWN_EVENT", "event": event_id})
        else:
            for prop in spec[name]:
                if prop not in props:
                    missing.append(prop)
                    counts["missing"] += 1
                    findings.append({"code": "MISSING_PROP", "event": event_id, "prop": prop})
                elif prop == "amount" and NUMBER.match(props[prop]) is None:
                    drift.append(prop)
                    counts["drift"] += 1
                    findings.append({"code": "TYPE_DRIFT", "event": event_id, "prop": prop})
        counts["events"] += 1
        events.append({
            "event": event_id,
            "name": name,
            "props": sorted(props),
            "missing": missing,
            "drift": drift,
            "ok": not missing and not drift and name in spec,
        })
    if not events:
        _fail("missing events")
    return {
        "task_id": "cx-event-payload-schema-qa",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "events": events,
        "counts": counts,
        "findings": findings,
        "verdict": "pass" if len(findings) == 0 else "review",
        "tie_out": {
            "event_sum": counts["events"] == len(events),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 17. event pii scan


def _mask(value):
    if len(value) <= 4:
        return "***"
    return value[:2] + "***" + value[-2:]


def _pii_kind(value, kinds):
    for kind, pattern in PII_RULES:
        if kind not in kinds:
            continue
        match = pattern.search(value)
        if match is None:
            continue
        if kind == "pan":
            digits = _digits(match.group(0))
            if len(digits) not in (13, 14, 15, 16, 19) or not _luhn(digits):
                continue
        if kind == "ip":
            octets = [int(part) for part in match.group(0).split(".")]
            if any(octet > 255 for octet in octets):
                continue
        return kind, match.group(0)
    return None, None


def _solve_pii(doc):
    opts = _opts(doc.require("scan"), "scan")
    kinds = [part.strip().lower() for part in str(opts.get("kinds", "")).split(",") if part.strip()]
    if not kinds:
        _fail("missing kinds")
    props = []
    findings = []
    by_kind = dict((kind, 0) for kind in kinds)
    total = 0
    for row in _rows(doc.require("props")):
        if len(row) != 2:
            _fail("bad props row")
        event, token = row
        if "=" not in token:
            _fail("bad prop token")
        key, value = token.split("=", 1)
        total += 1
        kind, hit = _pii_kind(value, kinds)
        if hit is None:
            continue
        by_kind[kind] += 1
        props.append({"event": event, "key": key.strip().lower(), "kind": kind, "masked": _mask(hit)})
        findings.append({"code": "PII_LEAK", "kind": kind, "key": key.strip().lower()})
    if total == 0:
        _fail("missing props")
    counts = {"props": total, "violations": len(props), "by_kind": by_kind}
    return {
        "task_id": "cx-event-prop-pii-scan",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "props": props,
        "counts": counts,
        "findings": findings,
        "verdict": "clean" if not props else "violations",
        "tie_out": {
            "kind_sum": sum(by_kind.values()) == len(props),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 18. speaker assets


def _solve_speakers(doc):
    opts = _opts(doc.require("limits"), "limits")
    min_px = _int(opts.get("px"), "px")
    max_bio = _int(opts.get("bio"), "bio")
    cutoff = _iso(opts.get("cutoff"), "cutoff")
    speakers = []
    findings = []
    for row in _rows(doc.require("speakers")):
        if len(row) != 5:
            _fail("bad speakers row")
        speaker, shot, bio_raw, release, slides_raw = row
        match = re.fullmatch(r"(\d+)x(\d+)", shot)
        if match is None:
            _fail("bad headshot")
        width, height = int(match.group(1)), int(match.group(2))
        bio = _int(bio_raw, "bio")
        faults = []
        if width < min_px or height < min_px:
            faults.append("HEADSHOT_SMALL")
        if bio > max_bio:
            faults.append("BIO_TOO_LONG")
        if release.lower() != "signed":
            faults.append("RELEASE_MISSING")
        if slides_raw.lower() == "none":
            faults.append("SLIDES_MISSING")
        elif _iso(slides_raw, "slides date") > cutoff:
            faults.append("SLIDES_LATE")
        speakers.append({
            "speaker": speaker,
            "headshot": shot,
            "width": width,
            "height": height,
            "bio_chars": bio,
            "release": release.lower(),
            "slides": slides_raw,
            "ok": not faults,
            "faults": faults,
        })
        for fault in faults:
            findings.append({"code": fault, "speaker": speaker})
    if not speakers:
        _fail("missing speakers")
    failing = sum(1 for row in speakers if not row["ok"])
    return {
        "task_id": "cx-event-speaker-asset-audit",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "speakers": speakers,
        "findings": findings,
        "counts": {"speakers": len(speakers), "failing": failing},
        "verdict": "pass" if not failing else "review",
        "tie_out": {
            "clear_count": failing == sum(1 for row in speakers if row["faults"]),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 19. exchange tax diff


def _solve_exchange(doc):
    opts = _opts(doc.require("tax"), "tax")
    rate = _dec(opts.get("rate"), "rate")
    if rate < 0:
        _fail("bad rate")
    swaps = []
    findings = []
    delta_total = ZERO
    tax_total = ZERO
    balance_total = ZERO
    for row in _rows(doc.require("swaps")):
        if len(row) != 4:
            _fail("bad swaps row")
        swap, from_raw, to_raw, qty_raw = row
        frm = _dec(from_raw, "from price")
        to = _dec(to_raw, "to price")
        qty = _int(qty_raw, "qty")
        if frm < 0 or to < 0 or qty <= 0:
            _fail("bad swap values")
        delta = (to - frm) * qty
        tax = delta * rate / HUNDRED
        balance = delta + tax
        if delta == 0:
            findings.append({"code": "EVEN_EXCHANGE", "swap": swap})
        elif balance > 0:
            findings.append({"code": "BALANCE_DUE", "swap": swap})
        swaps.append({
            "swap": swap,
            "delta": _q(delta, 2),
            "tax": _q(tax, 2),
            "balance": _q(balance, 2),
            "bypass": delta == 0,
        })
        delta_total += delta
        tax_total += tax
        balance_total += balance
    if not swaps:
        _fail("missing swaps")
    totals = {
        "delta": _q(delta_total, 2),
        "tax": _q(tax_total, 2),
        "balance": _q(balance_total, 2),
    }
    return {
        "task_id": "cx-exchange-tax-diff-calc",
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "swaps": swaps,
        "totals": totals,
        "findings": findings,
        "verdict": "even" if all(row["bypass"] for row in swaps) else "balance",
        "tie_out": {
            "balance_identity": all(
                abs(Decimal(row["delta"]) + Decimal(row["tax"]) - Decimal(row["balance"])) < Decimal("0.01")
                for row in swaps
            ),
            "totals_sum": Decimal(totals["balance"]) == sum(Decimal(row["balance"]) for row in swaps),
            "grounded": True,
        },
    }


# ---------------------------------------------------------------- 20. exec sponsor gap


def _solve_exec(doc):
    opts = _opts(doc.require("touch"), "touch")
    gap_days = _int(opts.get("gap"), "gap")
    tier = opts.get("tier", "").strip().lower()
    if not tier:
        _fail("missing tier")
    as_of = _iso(doc.require("date"), "date")
    accounts = []
    findings = []
    tier1_arr = ZERO
    in_tier = 0
    for row in _rows(doc.require("accounts")):
        if len(row) != 5:
            _fail("bad accounts row")
        account, acct_tier, arr_raw, touch_raw, level = row
        arr = _dec(arr_raw, "arr")
        touched = _iso(touch_raw, "last touch")
        days = (as_of - touched).days
        if days < 0:
            _fail("last touch is after the as-of date")
        same = acct_tier.lower() == tier
        gap = same and days > gap_days
        sponsor = level.lower() != "none"
        if gap:
            findings.append({"code": "EXEC_GAP", "account": account})
        if same and not sponsor:
            findings.append({"code": "NO_SPONSOR", "account": account})
        if same:
            in_tier += 1
            tier1_arr += arr
        accounts.append({
            "account": account,
            "tier": acct_tier.lower(),
            "arr": _q(arr, 2),
            "last_touch": touched.isoformat(),
            "days": days,
            "gap": gap,
            "sponsor": sponsor,
        })
    if not accounts:
        _fail("missing accounts")
    return {
        "task_id": "cx-exec-sponsor-touch-audit",
        "entity": doc.require("entity").strip(),
        "date": as_of.isoformat(),
        "accounts": accounts,
        "tier1_arr": _q(tier1_arr, 2),
        "findings": findings,
        "counts": {"accounts": len(accounts), "in_tier": in_tier, "gaps": sum(1 for row in accounts if row["gap"])},
        "verdict": "pass" if not findings else "review",
        "tie_out": {
            "arr_sum": Decimal(_q(tier1_arr, 2)) == sum(
                Decimal(row["arr"]) for row in accounts if row["tier"] == tier
            ),
            "grounded": True,
        },
    }


SOLVERS = {
    "cx-eng-allocation-pct-sum-100": _solve_alloc,
    "cx-enrich-waterfall-stale-audit": _solve_enrich,
    "cx-enterprise-branch-hq-map": _solve_branch,
    "cx-enterprise-nextstep-exec-qa": _solve_nextstep,
    "cx-enterprise-sla-addendum-qa": _solve_sla,
    "cx-entitlement-pricing-parity": _solve_parity,
    "cx-env-os-version-extract": _solve_envos,
    "cx-eoq-moq-order-round": _solve_eoq,
    "cx-epic-point-progress-rollup": _solve_epic,
    "cx-error-doc-link-map-lint": _solve_errdocs,
    "cx-escaped-defect-ratio-calc": _solve_escape,
    "cx-ethoca-alert-refund-race": _solve_refund,
    "cx-eu-30day-lowest-price-audit": _solve_eupricing,
    "cx-eu-ioss-150-threshold-calc": _solve_ioss,
    "cx-event-lead-scan-normalize": _solve_leadscan,
    "cx-event-payload-schema-qa": _solve_schema,
    "cx-event-prop-pii-scan": _solve_pii,
    "cx-event-speaker-asset-audit": _solve_speakers,
    "cx-exchange-tax-diff-calc": _solve_exchange,
    "cx-exec-sponsor-touch-audit": _solve_exec,
}
# === SHARED-CORE-END ===

SECTIONS = {
    "cx-eng-allocation-pct-sum-100": ("buckets", "squads", "total_points", "drift", "verdict"),
    "cx-enrich-waterfall-stale-audit": ("leads", "findings", "summary", "verdict"),
    "cx-enterprise-branch-hq-map": ("offices", "counts", "findings"),
    "cx-enterprise-nextstep-exec-qa": ("deals", "findings", "counts", "verdict"),
    "cx-enterprise-sla-addendum-qa": ("tiers", "findings", "counts", "verdict"),
    "cx-entitlement-pricing-parity": ("fields", "drift", "summary", "verdict"),
    "cx-env-os-version-extract": ("tickets", "summary", "verdict"),
    "cx-eoq-moq-order-round": ("skus", "totals"),
    "cx-epic-point-progress-rollup": ("epics", "findings", "summary", "verdict"),
    "cx-error-doc-link-map-lint": ("codes", "findings", "counts", "verdict"),
    "cx-escaped-defect-ratio-calc": ("releases", "overall", "findings"),
    "cx-ethoca-alert-refund-race": ("orders", "refund_total", "findings", "verdict"),
    "cx-eu-30day-lowest-price-audit": ("skus", "findings", "summary", "verdict"),
    "cx-eu-ioss-150-threshold-calc": ("carts", "vat_total", "findings", "counts"),
    "cx-event-lead-scan-normalize": ("leads", "counts", "findings", "verdict"),
    "cx-event-payload-schema-qa": ("events", "counts", "findings", "verdict"),
    "cx-event-prop-pii-scan": ("props", "counts", "findings", "verdict"),
    "cx-event-speaker-asset-audit": ("speakers", "findings", "counts", "verdict"),
    "cx-exchange-tax-diff-calc": ("swaps", "totals", "findings", "verdict"),
    "cx-exec-sponsor-touch-audit": ("accounts", "tier1_arr", "findings", "counts", "verdict"),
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
FIX_BRIEF_TIE = "FIX: the brief violates a domain tie-out"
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
    card = _parse(case_input) if isinstance(case_input, str) else case_input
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
        return [FIX_BRIEF_KEYS]
    if obj.get("task_id") != task_id:
        return [FIX_TASK_MATCH]
    want = SOLVERS[task_id](doc)
    issues = []
    if not all(want["tie_out"].values()):
        return [FIX_BRIEF_TIE]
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


def _grade_alloc(obj, expected):
    return _grade("cx-eng-allocation-pct-sum-100", obj, expected, "allocation mix")


def _grade_enrich(obj, expected):
    return _grade("cx-enrich-waterfall-stale-audit", obj, expected, "enrichment audit")


def _grade_branch(obj, expected):
    return _grade("cx-enterprise-branch-hq-map", obj, expected, "branch map")


def _grade_nextstep(obj, expected):
    return _grade("cx-enterprise-nextstep-exec-qa", obj, expected, "pipeline qa")


def _grade_sla(obj, expected):
    return _grade("cx-enterprise-sla-addendum-qa", obj, expected, "sla addendum")


def _grade_parity(obj, expected):
    return _grade("cx-entitlement-pricing-parity", obj, expected, "pricing parity")


def _grade_envos(obj, expected):
    return _grade("cx-env-os-version-extract", obj, expected, "environment extract")


def _grade_eoq(obj, expected):
    return _grade("cx-eoq-moq-order-round", obj, expected, "eoq order")


def _grade_epic(obj, expected):
    return _grade("cx-epic-point-progress-rollup", obj, expected, "epic rollup")


def _grade_errdocs(obj, expected):
    return _grade("cx-error-doc-link-map-lint", obj, expected, "error docs")


def _grade_escape(obj, expected):
    return _grade("cx-escaped-defect-ratio-calc", obj, expected, "escape rate")


def _grade_refund(obj, expected):
    return _grade("cx-ethoca-alert-refund-race", obj, expected, "refund gate")


def _grade_eupricing(obj, expected):
    return _grade("cx-eu-30day-lowest-price-audit", obj, expected, "eu price audit")


def _grade_ioss(obj, expected):
    return _grade("cx-eu-ioss-150-threshold-calc", obj, expected, "ioss threshold")


def _grade_leadscan(obj, expected):
    return _grade("cx-event-lead-scan-normalize", obj, expected, "lead scans")


def _grade_schema(obj, expected):
    return _grade("cx-event-payload-schema-qa", obj, expected, "event schema")


def _grade_pii(obj, expected):
    return _grade("cx-event-prop-pii-scan", obj, expected, "pii scan")


def _grade_speakers(obj, expected):
    return _grade("cx-event-speaker-asset-audit", obj, expected, "speaker assets")


def _grade_exchange(obj, expected):
    return _grade("cx-exchange-tax-diff-calc", obj, expected, "exchange tax")


def _grade_exec(obj, expected):
    return _grade("cx-exec-sponsor-touch-audit", obj, expected, "exec sponsor")


GRADERS = {
    "cx-eng-allocation-pct-sum-100": _grade_alloc,
    "cx-enrich-waterfall-stale-audit": _grade_enrich,
    "cx-enterprise-branch-hq-map": _grade_branch,
    "cx-enterprise-nextstep-exec-qa": _grade_nextstep,
    "cx-enterprise-sla-addendum-qa": _grade_sla,
    "cx-entitlement-pricing-parity": _grade_parity,
    "cx-env-os-version-extract": _grade_envos,
    "cx-eoq-moq-order-round": _grade_eoq,
    "cx-epic-point-progress-rollup": _grade_epic,
    "cx-error-doc-link-map-lint": _grade_errdocs,
    "cx-escaped-defect-ratio-calc": _grade_escape,
    "cx-ethoca-alert-refund-race": _grade_refund,
    "cx-eu-30day-lowest-price-audit": _grade_eupricing,
    "cx-eu-ioss-150-threshold-calc": _grade_ioss,
    "cx-event-lead-scan-normalize": _grade_leadscan,
    "cx-event-payload-schema-qa": _grade_schema,
    "cx-event-prop-pii-scan": _grade_pii,
    "cx-event-speaker-asset-audit": _grade_speakers,
    "cx-exchange-tax-diff-calc": _grade_exchange,
    "cx-exec-sponsor-touch-audit": _grade_exec,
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
