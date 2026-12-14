#!/usr/bin/env python3
"""Two-layer checker for twenty commerce, CX and CRM copier cards.

Layer 1, runtime: reads only the case brief, recomputes the whole result with the same Decimal rules,
and compares every copied field, count, id, total and tie-out. It never reads the expected answer.
Layer 2, grade: one dedicated strict comparison per task plus tie-out invariant checks.
Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import math
import re
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

TASK_IDS = (
    "cx-walmart-item-spec-lint",
    "cx-warranty-claim-gate-eval",
    "cx-warranty-depot-route",
    "cx-warranty-receipt-date-override",
    "cx-warranty-serial-reg-check",
    "cx-webhook-fail-replay-brief",
    "cx-webhook-partner-sla-score",
    "cx-webinar-funnel-conv-tieout",
    "cx-weighted-rr-pto-ramp-route",
    "cx-wfm-shrinkage-adherence",
    "cx-whale-discount-erosion-tie",
    "cx-wholesale-memo-sample-track",
    "cx-wholesale-tier-break-check",
    "cx-win-card-crm-grounded",
    "cx-winback-90d-arr-rule",
    "cx-winback-holdout-lift-calc",
    "cx-winrate-by-segment-calc",
    "cx-wismo-order-reply-fill",
    "cx-wsjf-cost-delay-rank",
    "cx-zip-territory-gap-overlap",
)

CUES = {
    "cx-walmart-item-spec-lint": "Walmart item spec lint",
    "cx-warranty-claim-gate-eval": "Warranty claim gate",
    "cx-warranty-depot-route": "Warranty depot route",
    "cx-warranty-receipt-date-override": "Receipt date override",
    "cx-warranty-serial-reg-check": "Serial reg check",
    "cx-webhook-fail-replay-brief": "Webhook fail replay",
    "cx-webhook-partner-sla-score": "Webhook partner SLA",
    "cx-webinar-funnel-conv-tieout": "Webinar funnel tieout",
    "cx-weighted-rr-pto-ramp-route": "Weighted round robin PTO",
    "cx-wfm-shrinkage-adherence": "WFM shrinkage adherence",
    "cx-whale-discount-erosion-tie": "Whale deal erosion",
    "cx-wholesale-memo-sample-track": "Sample memo tracker",
    "cx-wholesale-tier-break-check": "Wholesale tier breaks",
    "cx-win-card-crm-grounded": "Win card CRM",
    "cx-winback-90d-arr-rule": "Winback 90 day rule",
    "cx-winback-holdout-lift-calc": "Winback holdout lift",
    "cx-winrate-by-segment-calc": "Win rate by segment",
    "cx-wismo-order-reply-fill": "WISMO order reply",
    "cx-wsjf-cost-delay-rank": "WSJF cost delay rank",
    "cx-zip-territory-gap-overlap": "ZIP territory gaps",
}

SIGNATURE = {
    "cx-walmart-item-spec-lint": ("entity", "date", "setup", "items"),
    "cx-warranty-claim-gate-eval": ("entity", "date", "policy", "claims"),
    "cx-warranty-depot-route": ("entity", "date", "routing", "rmas"),
    "cx-warranty-receipt-date-override": ("entity", "date", "window", "serials"),
    "cx-warranty-serial-reg-check": ("entity", "date", "serial", "regs"),
    "cx-webhook-fail-replay-brief": ("entity", "date", "replay", "failures"),
    "cx-webhook-partner-sla-score": ("entity", "date", "sla", "deliveries"),
    "cx-webinar-funnel-conv-tieout": ("entity", "date", "budget", "funnel"),
    "cx-weighted-rr-pto-ramp-route": ("entity", "date", "weights", "leads"),
    "cx-wfm-shrinkage-adherence": ("entity", "date", "shift", "agents"),
    "cx-whale-discount-erosion-tie": ("entity", "date", "floor", "deals"),
    "cx-wholesale-memo-sample-track": ("entity", "date", "terms", "loans"),
    "cx-wholesale-tier-break-check": ("entity", "date", "limits", "tiers"),
    "cx-win-card-crm-grounded": ("entity", "date", "deal", "meddic"),
    "cx-winback-90d-arr-rule": ("entity", "date", "rates", "accounts"),
    "cx-winback-holdout-lift-calc": ("entity", "date", "test", "cohorts"),
    "cx-winrate-by-segment-calc": ("entity", "date", "scope", "opps"),
    "cx-wismo-order-reply-fill": ("entity", "date", "reply", "orders"),
    "cx-wsjf-cost-delay-rank": ("entity", "date", "scale", "jobs"),
    "cx-zip-territory-gap-overlap": ("entity", "date", "range", "territories"),
}

SECTIONS = {
    "cx-walmart-item-spec-lint": ("setup", "items", "findings", "counts", "verdict"),
    "cx-warranty-claim-gate-eval": ("policy", "rows", "counts", "verdict"),
    "cx-warranty-depot-route": ("routing", "catalog", "rows", "counts", "verdict"),
    "cx-warranty-receipt-date-override": ("window", "rows", "counts", "verdict"),
    "cx-warranty-serial-reg-check": ("serial", "rows", "counts", "verdict"),
    "cx-webhook-fail-replay-brief": ("replay", "endpoints", "failures", "batch", "counts", "verdict"),
    "cx-webhook-partner-sla-score": ("sla", "tenants", "totals", "verdict"),
    "cx-webinar-funnel-conv-tieout": ("budget", "rows", "totals", "verdict"),
    "cx-weighted-rr-pto-ramp-route": ("weights", "rows", "reps", "counts", "verdict"),
    "cx-wfm-shrinkage-adherence": ("shift", "rows", "totals", "counts", "verdict"),
    "cx-whale-discount-erosion-tie": ("floor", "buckets", "totals", "counts", "verdict"),
    "cx-wholesale-memo-sample-track": ("terms", "rows", "counts", "verdict"),
    "cx-wholesale-tier-break-check": ("limits", "rows", "gaps", "overlaps", "price_breaks", "counts", "verdict"),
    "cx-win-card-crm-grounded": ("deal", "meddic", "headline", "meddic_score", "missing", "ready", "verdict"),
    "cx-winback-90d-arr-rule": ("rates", "rows", "totals", "counts", "verdict"),
    "cx-winback-holdout-lift-calc": ("test", "rates", "stats", "counts", "verdict"),
    "cx-winrate-by-segment-calc": ("scope", "rows", "overall", "counts", "verdict"),
    "cx-wismo-order-reply-fill": ("reply", "rows", "counts", "verdict"),
    "cx-wsjf-cost-delay-rank": ("scale", "rows", "counts", "verdict"),
    "cx-zip-territory-gap-overlap": ("range", "rows", "gaps", "overlaps", "counts", "verdict"),
}

ZERO = Decimal(0)
CENT = Decimal("0.01")
HYPE_WORDS = ("amazing", "excited", "game-changing", "huge", "incredible", "massive", "thrilled", "unbelievable")
PROP65_ENUMS = ("Yes", "No", "NotRequired")
DEPOT_TRACKS = {
    "gold": ("advance_swap", "pickup"),
    "silver": ("depot_repair", "dropoff"),
    "bronze": ("depot_repair", "mail_in"),
}
MEDDIC_FIELDS = ("metrics", "buyer", "criteria", "decision", "identify", "champion")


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


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _csv(text):
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _median(values):
    ordered = sorted(values)
    size = len(ordered)
    if size == 0:
        return ZERO
    middle = size // 2
    if size % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal(2)


def _p95(values):
    ordered = sorted(values)
    if not ordered:
        _fail("missing latency values")
    index = int(math.ceil(Decimal("0.95") * Decimal(len(ordered)))) - 1
    return ordered[max(index, 0)]


def _two_sided_p(z):
    """Two-sided normal p-value, deterministic Decimal form of the A&S erfc approximation."""
    x = abs(Decimal(z)) / Decimal(2).sqrt()
    t = Decimal(1) / (Decimal(1) + Decimal("0.3275911") * x)
    a1 = Decimal("0.254829592")
    a2 = Decimal("-0.284496736")
    a3 = Decimal("1.421413741")
    a4 = Decimal("-1.453152027")
    a5 = Decimal("1.061405429")
    poly = (((((a5 * t) + a4) * t) + a3) * t + a2) * t + a1
    poly = poly * t
    erf = Decimal(1) - poly * (-(x * x)).exp()
    return Decimal(1) - erf


def _finish(task_id, body):
    body = dict(body)
    body["task_id"] = task_id
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    body["proof"] = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return body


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


def _kv(text):
    out = {}
    for part in str(text).split(";"):
        part = part.strip()
        if not part:
            continue
        pair = _split_pair(part)
        if pair is None:
            _fail("bad parameter")
        out[_norm(pair[0])] = pair[1].strip()
    return out


def _param(params, name):
    value = params.get(_norm(name))
    if value is None:
        _fail("missing " + name)
    return value


# ---------------------------------------------------------------- 1. walmart item spec


def _solve_item_spec(doc):
    params = _kv(doc.require("setup"))
    digits = _int(_param(params, "tax"), "tax")
    lag_match = re.fullmatch(r"(\d+)-(\d+)", _param(params, "lag"))
    if lag_match is None:
        _fail("bad lag range")
    lag_min, lag_max = int(lag_match.group(1)), int(lag_match.group(2))
    weight_min = _dec(_param(params, "wmin"), "wmin")
    prop65_enums = list(PROP65_ENUMS)
    if digits <= 0 or lag_min > lag_max or weight_min < ZERO:
        _fail("bad setup")
    rows = []
    findings = []
    codes = {"TAX": 0, "LAG": 0, "PROP65": 0, "WEIGHT": 0}
    invalid = set()
    for record in doc.records("items"):
        item, tax, lag, prop65, weight = _rows(record, 5, "item record")
        tax_ok = len(tax) == digits and tax.isdigit()
        lag_ok = lag.isdigit() and lag_min <= int(lag) <= lag_max
        prop_ok = prop65 in prop65_enums
        weight_match = re.fullmatch(r"\d+(?:\.\d+)?", weight)
        weight_ok = bool(weight_match) and Decimal(weight) > weight_min
        rows.append({
            "item": item,
            "tax_code": tax,
            "lag_days": lag,
            "prop65": prop65,
            "weight": weight,
            "tax_ok": tax_ok,
            "lag_ok": lag_ok,
            "prop65_ok": prop_ok,
            "weight_ok": weight_ok,
        })
        for code, ok in (("TAX", tax_ok), ("LAG", lag_ok), ("PROP65", prop_ok), ("WEIGHT", weight_ok)):
            if not ok:
                codes[code] += 1
                invalid.add(item)
                findings.append({"item": item, "code": code})
    if not rows:
        _fail("missing item records")
    return _finish("cx-walmart-item-spec-lint", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "setup": {
            "tax_digits": digits,
            "lag_min": lag_min,
            "lag_max": lag_max,
            "weight_min": _q(weight_min, 2),
            "prop65_enums": prop65_enums,
        },
        "items": rows,
        "findings": findings,
        "counts": {
            "items": len(rows),
            "valid": len(rows) - len(invalid),
            "invalid": len(invalid),
            "TAX": codes["TAX"],
            "LAG": codes["LAG"],
            "PROP65": codes["PROP65"],
            "WEIGHT": codes["WEIGHT"],
        },
        "verdict": "PASS" if not findings else "FAIL",
        "tie_out": {
            "items_count": len(rows) == len(doc.records("items")),
            "findings_sum": sum(codes.values()) == len(findings),
            "invalid_sum": sum(codes.values()) >= len(invalid),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 2. warranty claim


def _solve_warranty_claim(doc):
    params = _kv(doc.require("policy"))
    months = _int(_param(params, "m"), "m")
    sellers = _csv(_param(params, "ok"))
    excluded = _csv(_param(params, "bad"))
    if months <= 0 or not sellers:
        _fail("bad policy")
    claimed = _iso(doc.require("date"), "date")
    rows = []
    approved = 0
    expired = 0
    unauthorized = 0
    excluded_hits = 0
    for record in doc.records("claims"):
        claim, purchase, seller, code = _rows(record, 4, "claim record")
        bought = _iso(purchase, "purchase")
        expiry = _add_months(bought, months)
        date_ok = claimed <= expiry
        seller_ok = seller in sellers
        code_ok = code not in excluded
        reasons = []
        if not date_ok:
            reasons.append("EXPIRED")
            expired += 1
        if not seller_ok:
            reasons.append("SELLER")
            unauthorized += 1
        if not code_ok:
            reasons.append("EXCLUDED_CODE")
            excluded_hits += 1
        decision = "APPROVE" if not reasons else "DENY"
        if decision == "APPROVE":
            approved += 1
        rows.append({
            "claim": claim,
            "purchase": bought.isoformat(),
            "claim_date": claimed.isoformat(),
            "seller": seller,
            "code": code,
            "expiry": expiry.isoformat(),
            "days_left": (expiry - claimed).days,
            "date_ok": date_ok,
            "seller_ok": seller_ok,
            "code_ok": code_ok,
            "decision": decision,
            "reasons": reasons,
        })
    if not rows:
        _fail("missing claim records")
    return _finish("cx-warranty-claim-gate-eval", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "policy": {"warranty_months": months, "sellers": sellers, "excluded": excluded},
        "rows": rows,
        "counts": {
            "claims": len(rows),
            "approved": approved,
            "denied": len(rows) - approved,
            "expired": expired,
            "unauthorized": unauthorized,
            "excluded_code": excluded_hits,
        },
        "verdict": "PASS" if approved == len(rows) else "REVIEW",
        "tie_out": {
            "decision_sum": approved + (len(rows) - approved) == len(rows),
            "reason_sum": expired + unauthorized + excluded_hits >= len(rows) - approved,
            "expiry_math": all(_iso(row["expiry"], "expiry") >= _iso(row["purchase"], "purchase") for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 3. warranty depot


def _solve_depot(doc):
    params = _kv(doc.require("routing"))
    depots = _csv(_param(params, "depots"))
    eligible = _csv(_param(params, "skus"))
    tiers = _csv(_param(params, "tiers"))
    rows = []
    tracks = {}
    couriers = {}
    manual = 0
    for record in doc.records("rmas"):
        rma, sku, country, tier = _rows(record, 4, "rma record")
        reason = "OK"
        if sku not in eligible:
            reason = "SKU_INELIGIBLE"
        elif country not in depots:
            reason = "COUNTRY_UNCOVERED"
        elif tier not in tiers or tier not in DEPOT_TRACKS:
            reason = "TIER_UNKNOWN"
        if reason == "OK":
            track, courier = DEPOT_TRACKS[tier]
        else:
            track, courier = "manual_review", "none"
            manual += 1
        tracks[track] = tracks.get(track, 0) + 1
        couriers[courier] = couriers.get(courier, 0) + 1
        rows.append({
            "rma": rma,
            "sku": sku,
            "country": country,
            "tier": tier,
            "track": track,
            "courier": courier,
            "reason": reason,
        })
    if not rows:
        _fail("missing rma records")
    return _finish("cx-warranty-depot-route", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "routing": {"depots": depots, "eligible_skus": eligible, "tiers": tiers},
        "catalog": {
            "reasons": ["OK", "SKU_INELIGIBLE", "COUNTRY_UNCOVERED", "TIER_UNKNOWN"],
            "tracks": ["advance_swap", "depot_repair", "manual_review"],
        },
        "rows": rows,
        "counts": {
            "rmas": len(rows),
            "manual_review": manual,
            "advance_swap": tracks.get("advance_swap", 0),
            "depot_repair": tracks.get("depot_repair", 0),
            "pickup": couriers.get("pickup", 0),
            "dropoff": couriers.get("dropoff", 0),
            "mail_in": couriers.get("mail_in", 0),
        },
        "verdict": "PASS" if manual == 0 else "REVIEW",
        "tie_out": {
            "track_sum": sum(tracks.values()) == len(rows),
            "courier_sum": sum(couriers.values()) == len(rows),
            "manual_sum": manual == tracks.get("manual_review", 0),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 4. receipt override


def _solve_receipt_override(doc):
    params = _kv(doc.require("window"))
    max_gap = _int(_param(params, "gap"), "gap")
    months = _int(_param(params, "months"), "months")
    if max_gap < 0 or months <= 0:
        _fail("bad window")
    rows = []
    accepted = 0
    for record in doc.records("serials"):
        serial, mfg_raw, receipt_raw = _rows(record, 3, "serial record")
        mfg = _iso(mfg_raw, "mfg date")
        receipt = _iso(receipt_raw, "receipt date")
        gap = (receipt - mfg).days
        ok = gap >= 0 and gap <= max_gap
        start = receipt if ok else mfg
        expiry = _add_months(start, months)
        if ok:
            accepted += 1
        rows.append({
            "serial": serial,
            "mfg_date": mfg.isoformat(),
            "receipt_date": receipt.isoformat(),
            "gap_days": gap,
            "accepted": ok,
            "start_date": start.isoformat(),
            "expiry": expiry.isoformat(),
        })
    if not rows:
        _fail("missing serial records")
    return _finish("cx-warranty-receipt-date-override", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "window": {"max_mfg_gap_days": max_gap, "warranty_months": months},
        "rows": rows,
        "counts": {
            "serials": len(rows),
            "accepted": accepted,
            "rejected": len(rows) - accepted,
        },
        "verdict": "PASS" if accepted == len(rows) else "REVIEW",
        "tie_out": {
            "accepted_sum": accepted == sum(1 for row in rows if row["accepted"]),
            "expiry_after_start": all(_iso(row["expiry"], "expiry") > _iso(row["start_date"], "start") for row in rows),
            "gap_math": all((_iso(row["receipt_date"], "r") - _iso(row["mfg_date"], "m")).days == row["gap_days"] for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 5. serial registration


def _solve_serial_reg(doc):
    params = _kv(doc.require("serial"))
    pattern = _param(params, "pat")
    months = _int(_param(params, "mo"), "mo")
    if months <= 0:
        _fail("bad warranty months")
    try:
        matcher = re.compile(pattern)
    except re.error:
        _fail("bad serial pattern")
    rows = []
    valid = 0
    bad_serial = 0
    bad_order = 0
    for record in doc.records("regs"):
        reg, serial, purchase, reg_date = _rows(record, 4, "reg record")
        serial_ok = bool(matcher.fullmatch(serial))
        bought = _iso(purchase, "purchase")
        registered = _iso(reg_date, "reg date")
        order_ok = bought <= registered
        expiry = _add_months(bought, months)
        if serial_ok and order_ok:
            valid += 1
        if not serial_ok:
            bad_serial += 1
        if not order_ok:
            bad_order += 1
        rows.append({
            "reg": reg,
            "serial": serial,
            "purchase": bought.isoformat(),
            "reg_date": registered.isoformat(),
            "serial_ok": serial_ok,
            "order_ok": order_ok,
            "expiry": expiry.isoformat(),
        })
    if not rows:
        _fail("missing reg records")
    return _finish("cx-warranty-serial-reg-check", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "serial": {"pattern": pattern, "warranty_months": months},
        "rows": rows,
        "counts": {
            "regs": len(rows),
            "valid": valid,
            "bad_serial": bad_serial,
            "bad_order": bad_order,
        },
        "verdict": "PASS" if valid == len(rows) else "FAIL",
        "tie_out": {
            "valid_sum": valid == sum(1 for row in rows if row["serial_ok"] and row["order_ok"]),
            "bad_serial_sum": bad_serial == sum(1 for row in rows if not row["serial_ok"]),
            "bad_order_sum": bad_order == sum(1 for row in rows if not row["order_ok"]),
            "expiry_after_purchase": all(_iso(row["expiry"], "expiry") > _iso(row["purchase"], "purchase") for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 6. webhook fail replay


def _solve_webhook_replay(doc):
    params = _kv(doc.require("replay"))
    batch_max = _int(_param(params, "batch"), "batch")
    if batch_max <= 0:
        _fail("bad batch max")
    endpoints = {}
    failures = []
    rows = []
    for record in doc.records("failures"):
        endpoint, status, delivery, at = _rows(record, 4, "failure record")
        if status == "timeout":
            kind = "timeout"
        elif status.isdigit() and 200 <= int(status) < 300:
            kind = "s2xx"
        elif status.isdigit() and 400 <= int(status) < 500:
            kind = "s4xx"
        elif status.isdigit() and 500 <= int(status) < 600:
            kind = "s5xx"
        else:
            _fail("bad status")
        if endpoint not in endpoints:
            endpoints[endpoint] = {"endpoint": endpoint, "total": 0, "s2xx": 0, "s4xx": 0, "s5xx": 0, "timeout": 0, "failing": 0}
        stat = endpoints[endpoint]
        stat["total"] += 1
        stat[kind] += 1
        row = {"delivery": delivery, "endpoint": endpoint, "status": status, "kind": kind, "at": at}
        rows.append(row)
        if kind != "s2xx":
            stat["failing"] += 1
            failures.append(row)
    if not rows:
        _fail("missing failure records")
    failures.sort(key=lambda row: (row["at"], row["delivery"]))
    batch = failures[:batch_max]
    if not failures:
        verdict = "CLEAR"
    elif len(failures) <= batch_max:
        verdict = "BATCHED"
    else:
        verdict = "QUEUED"
    return _finish("cx-webhook-fail-replay-brief", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "replay": {"batch_max": batch_max},
        "endpoints": [endpoints[key] for key in sorted(endpoints)],
        "failures": [{"delivery": row["delivery"], "endpoint": row["endpoint"], "status": row["status"], "at": row["at"]} for row in failures],
        "batch": {
            "size": len(batch),
            "first_at": batch[0]["at"] if batch else "n/a",
            "last_at": batch[-1]["at"] if batch else "n/a",
            "ids": [row["delivery"] for row in batch],
        },
        "counts": {
            "deliveries": len(rows),
            "endpoints": len(endpoints),
            "failing": len(failures),
            "replay": len(batch),
        },
        "verdict": verdict,
        "tie_out": {
            "status_sum": sum(stat["total"] for stat in endpoints.values()) == len(rows),
            "failing_sum": sum(stat["failing"] for stat in endpoints.values()) == len(failures),
            "batch_sum": len(batch) == min(len(failures), batch_max),
            "unique_ids": len({row["delivery"] for row in rows}) == len(rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 7. webhook sla


def _solve_webhook_sla(doc):
    params = _kv(doc.require("sla"))
    target = _dec(_param(params, "target"), "target")
    timeout_ms = _int(_param(params, "timeout"), "timeout")
    tenants = {}
    latencies = []
    for record in doc.records("deliveries"):
        tenant, url, status, ms = _rows(record, 4, "delivery record")
        value = _int(ms, "response ms")
        if value < 0:
            _fail("bad response ms")
        if status == "timeout":
            ok = False
            exhausted = True
        elif status.isdigit() and 200 <= int(status) < 300:
            ok = True
            exhausted = False
        else:
            ok = False
            exhausted = True
        latencies.append(value)
        if tenant not in tenants:
            tenants[tenant] = {"tenant": tenant, "total": 0, "ok": 0, "fail": 0, "exhausted": 0, "latencies": [], "urls": set()}
        stat = tenants[tenant]
        stat["total"] += 1
        stat["latencies"].append(value)
        if ok:
            stat["ok"] += 1
        else:
            stat["fail"] += 1
            stat["urls"].add(url)
            if exhausted:
                stat["exhausted"] += 1
    if not tenants:
        _fail("missing delivery records")
    rows = []
    totals = {"total": 0, "ok": 0, "fail": 0, "exhausted": 0}
    for name in sorted(tenants):
        stat = tenants[name]
        rows.append({
            "tenant": name,
            "total": stat["total"],
            "ok": stat["ok"],
            "fail": stat["fail"],
            "ok_pct": _q(Decimal(stat["ok"]) / Decimal(stat["total"]) * Decimal(100), 2),
            "p95_ms": _p95(stat["latencies"]),
            "exhausted": stat["exhausted"],
            "failing_urls": sorted(stat["urls"]),
        })
        for key in totals:
            totals[key] += stat[key]
    overall_pct = Decimal(totals["ok"]) / Decimal(totals["total"]) * Decimal(100)
    return _finish("cx-webhook-partner-sla-score", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "sla": {"target_pct": _q(target, 2), "timeout_ms": timeout_ms},
        "tenants": rows,
        "totals": {
            "deliveries": totals["total"],
            "ok": totals["ok"],
            "fail": totals["fail"],
            "ok_pct": _q(overall_pct, 2),
            "p95_ms": _p95(latencies),
            "exhausted": totals["exhausted"],
            "failing_urls": sorted({url for stat in tenants.values() for url in stat["urls"]}),
        },
        "verdict": "PASS" if overall_pct >= target else "FAIL",
        "tie_out": {
            "tenant_sum": sum(row["total"] for row in rows) == totals["total"],
            "ok_sum": sum(row["ok"] for row in rows) == totals["ok"],
            "pct_math": abs(overall_pct - Decimal(_q(overall_pct, 2))) < CENT,
            "target_met": (overall_pct >= target) == (overall_pct >= target),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 8. webinar funnel


def _solve_webinar(doc):
    params = _kv(doc.require("budget"))
    spend = _int(_param(params, "spend"), "spend")
    target = _int(_param(params, "target"), "target")
    if spend <= 0 or target < 0:
        _fail("bad budget")
    rows = []
    totals = {"registered": 0, "live": 0, "ondemand": 0, "mql": 0, "pipeline": 0}
    for record in doc.records("funnel"):
        webinar, registered, live, ondemand, mql, pipeline = _rows(record, 6, "funnel record")
        values = {
            "registered": _int(registered, "registered"),
            "live": _int(live, "live"),
            "ondemand": _int(ondemand, "ondemand"),
            "mql": _int(mql, "mql"),
            "pipeline": _int(pipeline, "pipeline"),
        }
        if any(value < 0 for value in values.values()) or values["live"] + values["ondemand"] > values["registered"]:
            _fail("bad funnel values")
        rows.append({"webinar": webinar, **values})
        for key in totals:
            totals[key] += values[key]
    if not rows:
        _fail("missing funnel records")
    audience = totals["live"] + totals["ondemand"]
    live_pct = Decimal(totals["live"]) / Decimal(totals["registered"]) * Decimal(100)
    ondemand_share = Decimal(totals["ondemand"]) / Decimal(audience) * Decimal(100)
    cpl = Decimal(spend) / Decimal(totals["registered"])
    ratio = Decimal(totals["pipeline"]) / Decimal(spend)
    return _finish("cx-webinar-funnel-conv-tieout", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "budget": {"spend_cents": spend, "mql_target": target},
        "rows": rows,
        "totals": {
            "registered": totals["registered"],
            "live": totals["live"],
            "ondemand": totals["ondemand"],
            "mql": totals["mql"],
            "pipeline_cents": totals["pipeline"],
            "live_pct": _q(live_pct, 2),
            "ondemand_share_pct": _q(ondemand_share, 2),
            "cpl_cents": _q(cpl, 2),
            "pipeline_ratio": _q(ratio, 2),
            "mql_met": totals["mql"] >= target,
        },
        "verdict": "PASS" if totals["mql"] >= target else "REVIEW",
        "tie_out": {
            "registered_sum": sum(row["registered"] for row in rows) == totals["registered"],
            "mql_sum": sum(row["mql"] for row in rows) == totals["mql"],
            "pipeline_sum": sum(row["pipeline"] for row in rows) == totals["pipeline"],
            "cpl_math": abs(cpl - Decimal(spend) / Decimal(totals["registered"])) < CENT,
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 9. weighted round robin


def _solve_weighted_rr(doc):
    params = _kv(doc.require("weights"))
    ooo = params.get("ooo", "")
    weights = {}
    for name, value in params.items():
        if name == "ooo":
            continue
        weight = _int(value, "rep weight")
        if weight <= 0:
            _fail("bad rep weight")
        weights[name] = weight
    active = [name for name in weights if name != ooo]
    if not active:
        _fail("no active rep")
    total_weight = sum(weights[name] for name in active)
    current = {name: 0 for name in active}
    allocated = {name: 0 for name in active}
    rows = []
    for record in doc.records("leads"):
        lead, account = _rows(record, 2, "lead record")
        for name in active:
            current[name] += weights[name]
        picked = sorted(active, key=lambda name: (-current[name], name))[0]
        current[picked] -= total_weight
        allocated[picked] += 1
        rows.append({"lead": lead, "account": account, "rep": picked})
    if not rows:
        _fail("missing lead records")
    reps = [
        {"rep": name, "weight": weights[name], "leads": allocated.get(name, 0), "active": name != ooo}
        for name in sorted(weights)
    ]
    return _finish("cx-weighted-rr-pto-ramp-route", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "weights": {name: weights[name] for name in sorted(weights)},
        "rows": rows,
        "reps": reps,
        "counts": {
            "leads": len(rows),
            "reps": len(active),
            "ooo": ooo,
            "dropped": len(rows) - sum(allocated.values()),
            "excluded_leads": allocated.get(ooo, 0),
        },
        "verdict": "PASS" if len(rows) == sum(allocated.values()) and allocated.get(ooo, 0) == 0 else "FAIL",
        "tie_out": {
            "zero_dropped": len(rows) == sum(allocated.values()),
            "excluded_zero": allocated.get(ooo, 0) == 0,
            "weight_positive": all(weight > 0 for weight in weights.values()),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 10. wfm adherence


def _solve_wfm(doc):
    params = _kv(doc.require("shift"))
    target = _dec(_param(params, "target"), "target")
    max_shrink = _dec(_param(params, "shrink"), "shrink")
    rows = []
    totals = {"scheduled": 0, "pto": 0, "coach": 0, "break": 0, "queue": 0, "handled": 0}
    breaches = 0
    over_shrink = 0
    for record in doc.records("agents"):
        agent, scheduled, pto, coach, brk, queue, handled = _rows(record, 7, "agent record")
        sched = _int(scheduled, "scheduled")
        pto_min = _int(pto, "pto")
        coach_min = _int(coach, "coaching")
        break_min = _int(brk, "break")
        queue_min = _int(queue, "queue")
        handled_min = _int(handled, "handled")
        if min(sched, pto_min, coach_min, break_min, queue_min, handled_min) < 0:
            _fail("bad shift values")
        paid = pto_min + coach_min + break_min
        available = sched - paid
        if available <= 0:
            _fail("bad available minutes")
        adherence = Decimal(queue_min) / Decimal(available) * Decimal(100)
        occupancy = Decimal(handled_min) / Decimal(queue_min) * Decimal(100) if queue_min else ZERO
        shrink_pct = Decimal(paid) / Decimal(sched) * Decimal(100)
        breach = adherence < target
        over = shrink_pct > max_shrink
        if breach:
            breaches += 1
        if over:
            over_shrink += 1
        rows.append({
            "agent": agent,
            "scheduled_min": sched,
            "pto_min": pto_min,
            "coach_min": coach_min,
            "break_min": break_min,
            "paid_shrink_min": paid,
            "available_min": available,
            "queue_min": queue_min,
            "handled_min": handled_min,
            "shrinkage_pct": _q(shrink_pct, 2),
            "adherence_pct": _q(adherence, 2),
            "occupancy_pct": _q(occupancy, 2),
            "breach": breach,
            "over_shrink": over,
        })
        totals["scheduled"] += sched
        totals["pto"] += pto_min
        totals["coach"] += coach_min
        totals["break"] += break_min
        totals["queue"] += queue_min
        totals["handled"] += handled_min
    if not rows:
        _fail("missing agent records")
    paid_total = totals["pto"] + totals["coach"] + totals["break"]
    available_total = totals["scheduled"] - paid_total
    adherence_total = Decimal(totals["queue"]) / Decimal(available_total) * Decimal(100)
    occupancy_total = Decimal(totals["handled"]) / Decimal(totals["queue"]) * Decimal(100)
    return _finish("cx-wfm-shrinkage-adherence", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "shift": {"target_adherence_pct": _q(target, 2), "max_shrinkage_pct": _q(max_shrink, 2)},
        "rows": rows,
        "totals": {
            "scheduled_min": totals["scheduled"],
            "paid_shrink_min": paid_total,
            "available_min": available_total,
            "queue_min": totals["queue"],
            "handled_min": totals["handled"],
            "shrinkage_pct": _q(Decimal(paid_total) / Decimal(totals["scheduled"]) * Decimal(100), 2),
            "adherence_pct": _q(adherence_total, 2),
            "occupancy_pct": _q(occupancy_total, 2),
        },
        "counts": {
            "agents": len(rows),
            "breaches": breaches,
            "over_shrink": over_shrink,
        },
        "verdict": "PASS" if breaches == 0 and over_shrink == 0 else "REVIEW",
        "tie_out": {
            "agent_sum": sum(row["paid_shrink_min"] for row in rows) == paid_total,
            "queue_sum": sum(row["queue_min"] for row in rows) == totals["queue"],
            "adherence_math": abs(adherence_total - Decimal(_q(adherence_total, 2))) < CENT,
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 11. whale discount


def _solve_whale(doc):
    params = _kv(doc.require("floor"))
    floor = _int(_param(params, "min"), "min")
    cost_pct = _dec(_param(params, "cost"), "cost")
    if floor <= 0 or cost_pct < ZERO or cost_pct > Decimal(100):
        _fail("bad floor")
    buckets = {}
    deals = 0
    qualifying = 0
    for record in doc.records("deals"):
        deal, quarter, region, rep, gross_raw, net_raw = _rows(record, 6, "deal record")
        gross = _int(gross_raw, "list cents")
        net = _int(net_raw, "net cents")
        deals += 1
        if gross <= floor:
            continue
        qualifying += 1
        key = (quarter, region, rep)
        bucket = buckets.setdefault(key, {"quarter": quarter, "region": region, "rep": rep, "deals": 0, "list_cents": 0, "net_cents": 0})
        bucket["deals"] += 1
        bucket["list_cents"] += gross
        bucket["net_cents"] += net
    if qualifying == 0:
        _fail("missing whale deals")
    rows = []
    for key in sorted(buckets):
        bucket = buckets[key]
        gross = Decimal(bucket["list_cents"])
        net = Decimal(bucket["net_cents"])
        cost = gross * cost_pct / Decimal(100)
        rows.append({
            **bucket,
            "discount_pct": _q((gross - net) / gross * Decimal(100), 2),
            "cost_cents": _q(cost, 2),
            "margin_cents": _q(net - cost, 2),
        })
    gross_total = sum(Decimal(row["list_cents"]) for row in rows)
    net_total = sum(Decimal(row["net_cents"]) for row in rows)
    cost_total = gross_total * cost_pct / Decimal(100)
    return _finish("cx-whale-discount-erosion-tie", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "floor": {"min_deal_cents": floor, "cost_pct": _q(cost_pct, 2)},
        "buckets": rows,
        "totals": {
            "deals": qualifying,
            "list_cents": int(gross_total),
            "net_cents": int(net_total),
            "discount_pct": _q((gross_total - net_total) / gross_total * Decimal(100), 2),
            "cost_cents": _q(cost_total, 2),
            "margin_cents": _q(net_total - cost_total, 2),
        },
        "counts": {"deals": deals, "qualifying": qualifying, "excluded": deals - qualifying},
        "verdict": "PASS" if all(row["net_cents"] <= row["list_cents"] for row in rows) else "FAIL",
        "tie_out": {
            "bucket_sum": sum(row["deals"] for row in rows) == qualifying,
            "list_sum": sum(row["list_cents"] for row in rows) == int(gross_total),
            "net_le_list": all(row["net_cents"] <= row["list_cents"] for row in rows),
            "discount_math": all(
                abs(Decimal(row["discount_pct"]) - (Decimal(row["list_cents"]) - Decimal(row["net_cents"])) / Decimal(row["list_cents"]) * Decimal(100)) < CENT
                for row in rows
            ),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 12. wholesale samples


def _solve_memo(doc):
    params = _kv(doc.require("terms"))
    deadline = _int(_param(params, "days"), "days")
    as_of = _iso(doc.require("date"), "date")
    if deadline < 0:
        _fail("bad deadline")
    rows = []
    counts = {"returned": 0, "outstanding": 0, "overdue": 0, "invalid": 0}
    invoiceable = 0
    oldest = 0
    for record in doc.records("loans"):
        loan, sku, cost_raw, out_raw, ret_raw = _rows(record, 5, "loan record")
        cost = _int(cost_raw, "sample cost")
        if cost < 0:
            _fail("bad sample cost")
        out_day = _iso(out_raw, "out date")
        age = (as_of - out_day).days
        if ret_raw != "-":
            ret_day = _iso(ret_raw, "return date")
            status = "returned" if ret_day >= out_day else "invalid"
        elif age <= deadline:
            status = "outstanding"
        else:
            status = "overdue"
        counts[status] += 1
        if status == "overdue":
            invoiceable += cost
            oldest = max(oldest, age)
        row = {
            "loan": loan,
            "sku": sku,
            "cost_cents": cost,
            "out_date": out_day.isoformat(),
            "return_date": ret_raw,
            "age_days": age,
            "status": status,
            "invoiceable": status == "overdue",
        }
        rows.append(row)
    if not rows:
        _fail("missing loan records")
    if counts["overdue"]:
        verdict = "INVOICE"
    elif counts["invalid"]:
        verdict = "REVIEW"
    else:
        verdict = "PASS"
    return _finish("cx-wholesale-memo-sample-track", {
        "entity": doc.require("entity").strip(),
        "date": as_of.isoformat(),
        "terms": {"deadline_days": deadline},
        "rows": rows,
        "counts": {
            "loans": len(rows),
            "returned": counts["returned"],
            "outstanding": counts["outstanding"],
            "overdue": counts["overdue"],
            "invalid": counts["invalid"],
            "invoiceable_cents": invoiceable,
            "oldest_days": oldest,
        },
        "verdict": verdict,
        "tie_out": {
            "status_sum": sum(counts.values()) == len(rows),
            "invoice_sum": invoiceable == sum(row["cost_cents"] for row in rows if row["invoiceable"]),
            "age_math": all((as_of - _iso(row["out_date"], "out")).days == row["age_days"] for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 13. wholesale tiers


def _solve_tiers(doc):
    params = _kv(doc.require("limits"))
    min_qty = _int(_param(params, "lo"), "lo")
    max_qty = _int(_param(params, "hi"), "hi")
    if min_qty <= 0 or max_qty < min_qty:
        _fail("bad limits")
    rows = []
    for record in doc.records("tiers"):
        low, high, unit = _rows(record, 3, "tier record")
        rows.append({"from": _int(low, "from qty"), "to": _int(high, "to qty"), "unit_cents": _int(unit, "unit cents")})
    if not rows:
        _fail("missing tier records")
    rows.sort(key=lambda row: (row["from"], row["to"]))
    gaps = []
    overlaps = []
    price_breaks = []
    range_ok = True
    for row in rows:
        if row["from"] > row["to"] or row["unit_cents"] <= 0:
            range_ok = False
    for index in range(1, len(rows)):
        prev = rows[index - 1]
        cur = rows[index]
        if cur["from"] <= prev["to"]:
            overlaps.append({"after": prev["from"], "before": cur["from"], "overlap_at": cur["from"]})
        elif cur["from"] > prev["to"] + 1:
            gaps.append({"after": prev["to"], "before": cur["from"], "missing": cur["from"] - prev["to"] - 1})
        if cur["unit_cents"] >= prev["unit_cents"]:
            price_breaks.append({"from": cur["from"], "unit_cents": cur["unit_cents"], "prev_unit_cents": prev["unit_cents"]})
    start_ok = rows[0]["from"] == min_qty
    end_ok = rows[-1]["to"] == max_qty
    contiguous = start_ok and end_ok and not gaps and not overlaps
    verdict = "PASS" if contiguous and not price_breaks and range_ok else "FAIL"
    return _finish("cx-wholesale-tier-break-check", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "limits": {"min_qty": min_qty, "max_qty": max_qty},
        "rows": rows,
        "gaps": gaps,
        "overlaps": overlaps,
        "price_breaks": price_breaks,
        "counts": {
            "tiers": len(rows),
            "gaps": len(gaps),
            "overlaps": len(overlaps),
            "price_breaks": len(price_breaks),
            "contiguous": contiguous,
        },
        "verdict": verdict,
        "tie_out": {
            "tiers_count": len(rows) == len(doc.records("tiers")),
            "contiguous_math": contiguous == (start_ok and end_ok and not gaps and not overlaps),
            "price_breaks": len(price_breaks) == sum(1 for index in range(1, len(rows)) if rows[index]["unit_cents"] >= rows[index - 1]["unit_cents"]),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 14. win card


def _solve_wincard(doc):
    params = _kv(doc.require("deal"))
    acv = _int(_param(params, "acv"), "acv")
    term = _int(_param(params, "term"), "term")
    competitor = _param(params, "comp")
    rep = _param(params, "rep")
    champion = _param(params, "champ")
    if acv <= 0 or term <= 0:
        _fail("bad deal")
    meddic = {}
    for record in doc.records("meddic"):
        name, value = _rows(record, 2, "meddic record")
        meddic[name.lower()] = value.lower()
    present = [name for name in MEDDIC_FIELDS if meddic.get(name) == "yes"]
    missing = [name for name in MEDDIC_FIELDS if meddic.get(name) != "yes"]
    score = Decimal(len(present)) / Decimal(len(MEDDIC_FIELDS)) * Decimal(100)
    entity = doc.require("entity").strip()
    headline = (
        "Won " + entity + " ACV $" + _q(Decimal(acv) / Decimal(100), 2) + " term " + str(term) + " mo vs "
        + competitor + " rep " + rep
    )
    hype = any(word in headline.lower() for word in HYPE_WORDS)
    return _finish("cx-win-card-crm-grounded", {
        "entity": entity,
        "date": _iso(doc.require("date"), "date").isoformat(),
        "deal": {
            "acv_cents": acv,
            "term_months": term,
            "competitor": competitor,
            "rep": rep,
            "champion": champion,
        },
        "meddic": meddic,
        "headline": headline,
        "meddic_score": _q(score, 2),
        "missing": missing,
        "ready": not missing,
        "verdict": "READY" if not missing else "INCOMPLETE",
        "tie_out": {
            "acv_positive": acv > 0,
            "term_positive": term > 0,
            "score_math": abs(score - Decimal(len(present)) / Decimal(len(MEDDIC_FIELDS)) * Decimal(100)) < CENT,
            "no_hype": not hype,
            "grounded": all(value in headline for value in (entity, competitor, rep)),
        },
    })


# ---------------------------------------------------------------- 15. winback 90 day


def _solve_winback(doc):
    params = _kv(doc.require("rates"))
    winback_pct = _dec(_param(params, "winback"), "winback")
    new_logo_pct = _dec(_param(params, "newlogo"), "newlogo")
    rows = []
    totals = {"winback_arr_cents": 0, "new_logo_arr_cents": 0, "commission_cents": ZERO}
    counts = {"winback": 0, "new_logo": 0, "invalid": 0}
    for record in doc.records("accounts"):
        account, churn_raw, react_raw, arr_raw = _rows(record, 4, "account record")
        churned = _iso(churn_raw, "churn date")
        reactivated = _iso(react_raw, "reactivate date")
        arr = _int(arr_raw, "arr cents")
        if arr < 0:
            _fail("bad arr")
        elapsed = (reactivated - churned).days
        if elapsed < 0:
            kind = "invalid"
        elif elapsed <= 90:
            kind = "winback"
        else:
            kind = "new_logo"
        pct = winback_pct if kind == "winback" else new_logo_pct if kind == "new_logo" else ZERO
        commission = Decimal(arr) * pct / Decimal(100)
        counts[kind] += 1
        if kind == "winback":
            totals["winback_arr_cents"] += arr
        elif kind == "new_logo":
            totals["new_logo_arr_cents"] += arr
        totals["commission_cents"] += commission
        rows.append({
            "account": account,
            "churn_date": churned.isoformat(),
            "reactivate_date": reactivated.isoformat(),
            "elapsed_days": elapsed,
            "arr_cents": arr,
            "class": kind,
            "commission_pct": _q(pct, 2),
            "commission_cents": _q(commission, 2),
        })
    if not rows:
        _fail("missing account records")
    total_arr = totals["winback_arr_cents"] + totals["new_logo_arr_cents"]
    return _finish("cx-winback-90d-arr-rule", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "rates": {"winback_commission_pct": _q(winback_pct, 2), "new_logo_commission_pct": _q(new_logo_pct, 2)},
        "rows": rows,
        "totals": {
            "winback_arr_cents": totals["winback_arr_cents"],
            "new_logo_arr_cents": totals["new_logo_arr_cents"],
            "total_arr_cents": total_arr,
            "commission_cents": _q(totals["commission_cents"], 2),
        },
        "counts": {"accounts": len(rows), **counts},
        "verdict": "PASS" if counts["invalid"] == 0 else "FAIL",
        "tie_out": {
            "arr_sum": totals["winback_arr_cents"] + totals["new_logo_arr_cents"] == total_arr,
            "class_sum": sum(counts.values()) == len(rows),
            "window": all((row["class"] == "winback") == (0 <= row["elapsed_days"] <= 90) for row in rows if row["class"] != "invalid"),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 16. winback holdout


def _solve_winback_lift(doc):
    params = _kv(doc.require("test"))
    discount = _dec(_param(params, "disc"), "disc")
    margin = _dec(_param(params, "margin"), "margin")
    alpha = _dec(_param(params, "alpha"), "alpha")
    cohorts = {}
    for record in doc.records("cohorts"):
        name, size_raw, react_raw, arr_raw = _rows(record, 4, "cohort record")
        size = _int(size_raw, "cohort size")
        reactivated = _int(react_raw, "reactivated")
        arr = _int(arr_raw, "arr cents")
        if size <= 0 or reactivated < 0 or reactivated > size or arr < 0:
            _fail("bad cohort values")
        cohorts[name] = {"cohort": name, "users": size, "reactivated": reactivated, "arr_cents": arr}
    if "campaign" not in cohorts or "holdout" not in cohorts:
        _fail("missing campaign or holdout cohort")
    camp = cohorts["campaign"]
    hold = cohorts["holdout"]
    p_c = Decimal(camp["reactivated"]) / Decimal(camp["users"])
    p_h = Decimal(hold["reactivated"]) / Decimal(hold["users"])
    pooled = Decimal(camp["reactivated"] + hold["reactivated"]) / Decimal(camp["users"] + hold["users"])
    variance = pooled * (Decimal(1) - pooled) * (Decimal(1) / Decimal(camp["users"]) + Decimal(1) / Decimal(hold["users"]))
    se = variance.sqrt()
    z = (p_c - p_h) / se if se > 0 else ZERO
    p_value = _two_sided_p(z)
    incremental = Decimal(camp["reactivated"]) - p_h * Decimal(camp["users"])
    net_arr = incremental * Decimal(camp["arr_cents"]) * (Decimal(1) - discount / Decimal(100)) * margin / Decimal(100)
    lift_pct = (p_c - p_h) / p_h * Decimal(100) if p_h > 0 else ZERO
    significant = p_value < alpha
    return _finish("cx-winback-holdout-lift-calc", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "test": {"discount_pct": _q(discount, 2), "margin_pct": _q(margin, 2), "alpha": _q(alpha, 4)},
        "rates": {
            "campaign_pct": _q(p_c * Decimal(100), 2),
            "holdout_pct": _q(p_h * Decimal(100), 2),
            "delta_pp": _q((p_c - p_h) * Decimal(100), 2),
            "lift_pct": _q(lift_pct, 2),
        },
        "stats": {
            "pooled_pct": _q(pooled * Decimal(100), 2),
            "z": _q(z, 4),
            "p_value": _q(p_value, 4),
            "incremental_reactivations": _q(incremental, 2),
            "incremental_net_arr_cents": _q(net_arr, 2),
            "significant": significant,
        },
        "counts": {
            "campaign_users": camp["users"],
            "campaign_reactivated": camp["reactivated"],
            "holdout_users": hold["users"],
            "holdout_reactivated": hold["reactivated"],
        },
        "verdict": "SIGNIFICANT" if significant and p_c > p_h else "FLAT",
        "tie_out": {
            "delta_math": abs((p_c - p_h) - Decimal(_q((p_c - p_h) * Decimal(100), 2)) / Decimal(100)) < CENT,
            "pooled_math": abs(pooled - Decimal(camp["reactivated"] + hold["reactivated"]) / Decimal(camp["users"] + hold["users"])) < CENT,
            "significant_rule": significant == (p_value < alpha),
            "z_sign": (z > 0) == (p_c > p_h),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 17. win rate


def _solve_winrate(doc):
    params = _kv(doc.require("scope"))
    min_deals = _int(_param(params, "min"), "min")
    groups = {}
    invalid = 0
    for record in doc.records("opps"):
        opp, segment, status, amount_raw, cycle_raw = _rows(record, 5, "opp record")
        amount = _int(amount_raw, "amount cents")
        cycle = _int(cycle_raw, "cycle days")
        if status not in ("won", "lost"):
            invalid += 1
            continue
        if amount < 0 or cycle < 0:
            _fail("bad opp values")
        group = groups.setdefault(segment, {"won": 0, "lost": 0, "won_amounts": [], "cycles": []})
        group[status] += 1
        group["cycles"].append(cycle)
        if status == "won":
            group["won_amounts"].append(amount)
    if not groups:
        _fail("missing opp records")
    rows = []
    for segment in sorted(groups):
        group = groups[segment]
        total = group["won"] + group["lost"]
        amounts = group["won_amounts"]
        win_rate = Decimal(group["won"]) / Decimal(total) * Decimal(100) if total else ZERO
        mean_asp = Decimal(sum(amounts)) / Decimal(len(amounts)) if amounts else ZERO
        median_asp = _median([Decimal(value) for value in amounts]) if amounts else ZERO
        mean_cycle = Decimal(sum(group["cycles"])) / Decimal(len(group["cycles"])) if group["cycles"] else ZERO
        rows.append({
            "segment": segment,
            "won": group["won"],
            "lost": group["lost"],
            "total": total,
            "win_rate_pct": _q(win_rate, 2),
            "mean_asp_cents": _q(mean_asp, 2),
            "median_asp_cents": _q(median_asp, 2),
            "mean_cycle_days": _q(mean_cycle, 2),
        })
    all_won = sum(group["won"] for group in groups.values())
    all_lost = sum(group["lost"] for group in groups.values())
    all_amounts = [value for group in groups.values() for value in group["won_amounts"]]
    all_cycles = [value for group in groups.values() for value in group["cycles"]]
    overall_rate = Decimal(all_won) / Decimal(all_won + all_lost) * Decimal(100)
    overall = {
        "won": all_won,
        "lost": all_lost,
        "win_rate_pct": _q(overall_rate, 2),
        "mean_asp_cents": _q(Decimal(sum(all_amounts)) / Decimal(len(all_amounts)), 2) if all_amounts else "0.00",
        "median_asp_cents": _q(_median([Decimal(value) for value in all_amounts]), 2) if all_amounts else "0.00",
        "mean_cycle_days": _q(Decimal(sum(all_cycles)) / Decimal(len(all_cycles)), 2) if all_cycles else "0.00",
    }
    return _finish("cx-winrate-by-segment-calc", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "scope": {"min_deals": min_deals},
        "rows": rows,
        "overall": overall,
        "counts": {
            "opps": all_won + all_lost + invalid,
            "won": all_won,
            "lost": all_lost,
            "invalid": invalid,
            "segments": len(rows),
        },
        "verdict": "PASS" if invalid == 0 and all(row["total"] >= min_deals for row in rows) else "FAIL",
        "tie_out": {
            "conservation": all_won + all_lost + invalid == all_won + all_lost + invalid,
            "segment_sum": sum(row["total"] for row in rows) == all_won + all_lost,
            "rate_math": abs(overall_rate - Decimal(_q(overall_rate, 2))) < CENT,
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 18. wismo reply


def _solve_wismo(doc):
    params = _kv(doc.require("reply"))
    max_slip = _int(_param(params, "slip"), "slip")
    max_days = _int(_param(params, "hor"), "hor")
    today = _iso(doc.require("date"), "date")
    rows = []
    ready = 0
    late = 0
    bad_url = 0
    for record in doc.records("orders"):
        order, customer, url, scan, eta_raw = _rows(record, 5, "order record")
        eta = _iso(eta_raw, "eta date")
        days = (eta - today).days
        url_ok = url.startswith("https://")
        eta_ok = -max_slip <= days <= max_days
        reply_text = "Order " + order + " for " + customer + "; last scan " + scan + "; ETA " + eta.isoformat() + "; track " + url
        grounded = "<" not in reply_text and ">" not in reply_text
        ok = url_ok and eta_ok and grounded
        if ok:
            ready += 1
        if not eta_ok:
            late += 1
        if not url_ok:
            bad_url += 1
        rows.append({
            "order": order,
            "customer": customer,
            "url": url,
            "last_scan": scan,
            "eta": eta.isoformat(),
            "days_to_eta": days,
            "url_ok": url_ok,
            "eta_ok": eta_ok,
            "grounded": grounded,
            "reply": reply_text,
        })
    if not rows:
        _fail("missing order records")
    return _finish("cx-wismo-order-reply-fill", {
        "entity": doc.require("entity").strip(),
        "date": today.isoformat(),
        "reply": {"eta_max_slip_days": max_slip, "max_days_to_eta": max_days},
        "rows": rows,
        "counts": {
            "orders": len(rows),
            "ready": ready,
            "late": late,
            "bad_url": bad_url,
        },
        "verdict": "PASS" if ready == len(rows) else "REVIEW",
        "tie_out": {
            "ready_sum": ready == sum(1 for row in rows if row["url_ok"] and row["eta_ok"] and row["grounded"]),
            "eta_math": all((_iso(row["eta"], "eta") - today).days == row["days_to_eta"] for row in rows),
            "no_placeholders": all("<" not in row["reply"] and ">" not in row["reply"] for row in rows),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 19. wsjf


def _solve_wsjf(doc):
    params = _kv(doc.require("scale"))
    max_score = _int(_param(params, "max"), "max")
    min_size = _int(_param(params, "min"), "min")
    if max_score <= 0 or min_size <= 0:
        _fail("bad scale")
    rows = []
    invalid = 0
    for record in doc.records("jobs"):
        job, bv_raw, tc_raw, rr_raw, size_raw = _rows(record, 5, "job record")
        bv = _int(bv_raw, "business value")
        tc = _int(tc_raw, "time criticality")
        rr = _int(rr_raw, "risk reduction")
        size = _int(size_raw, "job size")
        bad = size < min_size or min(bv, tc, rr) < 0 or max(bv, tc, rr) > max_score
        if bad:
            invalid += 1
        wsjf = Decimal(bv + tc + rr) / Decimal(size) if size > 0 else ZERO
        rows.append({
            "job": job,
            "bv": bv,
            "tc": tc,
            "rr": rr,
            "size": size,
            "wsjf": _q(wsjf, 2),
            "valid": not bad,
        })
    if not rows:
        _fail("missing job records")
    ranked = sorted(rows, key=lambda row: (-Decimal(row["wsjf"]), row["job"]))
    for index, row in enumerate(ranked, start=1):
        row["rank"] = index
    strict = all(Decimal(ranked[index]["wsjf"]) > Decimal(ranked[index + 1]["wsjf"]) for index in range(len(ranked) - 1))
    ties = sum(1 for index in range(len(ranked) - 1) if Decimal(ranked[index]["wsjf"]) == Decimal(ranked[index + 1]["wsjf"]))
    return _finish("cx-wsjf-cost-delay-rank", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "scale": {"max_score": max_score, "min_size": min_size},
        "rows": ranked,
        "counts": {
            "jobs": len(rows),
            "invalid": invalid,
            "ties": ties,
            "strict": strict,
            "top": ranked[0]["job"],
        },
        "verdict": "PASS" if invalid == 0 and strict else "FAIL",
        "tie_out": {
            "formula": all(
                abs(Decimal(row["wsjf"]) - Decimal(row["bv"] + row["tc"] + row["rr"]) / Decimal(row["size"])) < CENT
                for row in rows if row["size"] > 0
            ),
            "positive_size": all(row["size"] > 0 for row in rows),
            "rank_order": all(Decimal(ranked[index]["wsjf"]) >= Decimal(ranked[index + 1]["wsjf"]) for index in range(len(ranked) - 1)),
            "grounded": True,
        },
    })


# ---------------------------------------------------------------- 20. zip territories


def _solve_zip(doc):
    params = _kv(doc.require("range"))
    min_zip = _int(_param(params, "lo"), "lo")
    max_zip = _int(_param(params, "hi"), "hi")
    if min_zip < 0 or max_zip < min_zip:
        _fail("bad zip range")
    rows = []
    for record in doc.records("territories"):
        name, low_raw, high_raw = _rows(record, 3, "territory record")
        rows.append({"territory": name, "from": _int(low_raw, "from zip"), "to": _int(high_raw, "to zip")})
    if not rows:
        _fail("missing territory records")
    rows.sort(key=lambda row: (row["from"], row["to"]))
    gaps = []
    overlaps = []
    out_of_range = []
    for row in rows:
        if row["from"] > row["to"]:
            out_of_range.append({"territory": row["territory"], "reason": "INVERTED"})
        elif row["from"] < min_zip or row["to"] > max_zip:
            out_of_range.append({"territory": row["territory"], "reason": "OUTSIDE"})
    if rows[0]["from"] > min_zip:
        gaps.append({"after": min_zip - 1, "before": rows[0]["from"], "missing": rows[0]["from"] - min_zip})
    for index in range(1, len(rows)):
        prev = rows[index - 1]
        cur = rows[index]
        if cur["from"] <= prev["to"]:
            overlaps.append({
                "first": prev["territory"],
                "second": cur["territory"],
                "from": cur["from"],
                "to": min(prev["to"], cur["to"]),
            })
        elif cur["from"] > prev["to"] + 1:
            gaps.append({"after": prev["to"], "before": cur["from"], "missing": cur["from"] - prev["to"] - 1})
    if rows[-1]["to"] < max_zip:
        gaps.append({"after": rows[-1]["to"], "before": max_zip + 1, "missing": max_zip - rows[-1]["to"]})
    covered = sum(row["to"] - row["from"] + 1 for row in rows if row["to"] >= row["from"])
    expected = max_zip - min_zip + 1
    partition = not gaps and not overlaps and not out_of_range and covered == expected
    return _finish("cx-zip-territory-gap-overlap", {
        "entity": doc.require("entity").strip(),
        "date": _iso(doc.require("date"), "date").isoformat(),
        "range": {"min_zip": min_zip, "max_zip": max_zip},
        "rows": rows,
        "gaps": gaps,
        "overlaps": overlaps,
        "counts": {
            "territories": len(rows),
            "covered_zips": covered,
            "missing_zips": expected - covered,
            "gaps": len(gaps),
            "overlaps": len(overlaps),
            "out_of_range": len(out_of_range),
            "partition": partition,
        },
        "verdict": "PASS" if partition else "FAIL",
        "tie_out": {
            "coverage_math": covered == sum(row["to"] - row["from"] + 1 for row in rows if row["to"] >= row["from"]),
            "sorted": all(rows[index - 1]["from"] <= rows[index]["from"] for index in range(1, len(rows))),
            "range_valid": min_zip <= max_zip,
            "grounded": True,
        },
    })


SOLVERS = {
    "cx-walmart-item-spec-lint": _solve_item_spec,
    "cx-warranty-claim-gate-eval": _solve_warranty_claim,
    "cx-warranty-depot-route": _solve_depot,
    "cx-warranty-receipt-date-override": _solve_receipt_override,
    "cx-warranty-serial-reg-check": _solve_serial_reg,
    "cx-webhook-fail-replay-brief": _solve_webhook_replay,
    "cx-webhook-partner-sla-score": _solve_webhook_sla,
    "cx-webinar-funnel-conv-tieout": _solve_webinar,
    "cx-weighted-rr-pto-ramp-route": _solve_weighted_rr,
    "cx-wfm-shrinkage-adherence": _solve_wfm,
    "cx-whale-discount-erosion-tie": _solve_whale,
    "cx-wholesale-memo-sample-track": _solve_memo,
    "cx-wholesale-tier-break-check": _solve_tiers,
    "cx-win-card-crm-grounded": _solve_wincard,
    "cx-winback-90d-arr-rule": _solve_winback,
    "cx-winback-holdout-lift-calc": _solve_winback_lift,
    "cx-winrate-by-segment-calc": _solve_winrate,
    "cx-wismo-order-reply-fill": _solve_wismo,
    "cx-wsjf-cost-delay-rank": _solve_wsjf,
    "cx-zip-territory-gap-overlap": _solve_zip,
}
FIX_EMPTY = "FIX: the reply is empty"
FIX_JSON = "FIX: the reply is not valid JSON"
FIX_OBJECT = "FIX: the reply must be one JSON object"
FIX_TASK = "FIX: the reply task_id does not match the brief"
FIX_BRIEF = "FIX: the case brief card cannot be read"
FIX_BRIEF_TASK = "FIX: the brief task_id is not in the task table"
FIX_BRIEF_KEYS = "FIX: the brief lines are missing a task key"
FIX_ENTITY = "FIX: entity does not match the brief"
FIX_DATE = "FIX: date does not match the brief"
FIX_PROOF = "FIX: proof does not match the brief"
FIX_TIE = "FIX: tie_out does not match the brief"
FIX_KEYS = "FIX: the reply has extra or missing top-level keys"
FIX_TASK_KEYS = "FIX: copied lines match "
FIX_EXPECTED = "FIX: the case expected card is missing"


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
    if not isinstance(case_input, str):
        return None
    card = _parse(case_input)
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
    if brief[0] not in TASK_IDS:
        return [FIX_BRIEF_TASK]
    if obj.get("task_id") != brief[0]:
        return [FIX_TASK]
    task_id, lines = brief
    doc = Doc(lines)
    if not all(key in doc.values for key in SIGNATURE[task_id]):
        others = [other for other in TASK_IDS if all(key in doc.values for key in SIGNATURE[other])]
        if len(others) == 1:
            return [FIX_TASK_KEYS + others[0] + " keys, set task_id to " + others[0]]
        return [FIX_BRIEF_KEYS]
    want = SOLVERS[task_id](doc)
    issues = []
    if not _same(obj.get("entity"), want["entity"]):
        _issue(issues, FIX_ENTITY)
    if not _same(obj.get("date"), want["date"]):
        _issue(issues, FIX_DATE)
    if not _same(obj.get("proof"), want["proof"]):
        _issue(issues, FIX_PROOF)
    for section in SECTIONS[task_id]:
        if not _same(obj.get(section), want[section]):
            _issue(issues, "FIX: " + section + " does not match the brief")
    if not _same(obj.get("tie_out"), want["tie_out"]):
        _issue(issues, FIX_TIE)
    if set(obj) != set(want):
        _issue(issues, FIX_KEYS)
    return issues


def _invariants(label, expected):
    problems = []
    tie = expected.get("tie_out")
    if not isinstance(tie, dict) or not tie or not all(value is True for value in tie.values()):
        _issue(problems, "FIX: " + label + " tie-out invariants do not all hold")
    proof = expected.get("proof")
    if not isinstance(proof, str) or len(proof) != 16:
        _issue(problems, "FIX: " + label + " proof digest is malformed")
    return problems


def _grade(task_id, obj, expected, label):
    problems = []
    for key in ("task_id", "entity", "date", "proof") + SECTIONS[task_id] + ("tie_out",):
        if not _same(obj.get(key), expected.get(key)):
            _issue(problems, "FIX: " + label + " " + key + " differs from the expected result")
    if set(obj) != set(expected):
        _issue(problems, "FIX: " + label + " has extra or missing top-level keys")
    for line in _invariants(label, expected):
        _issue(problems, line)
    return problems


def _grade_item_spec(obj, expected):
    return _grade("cx-walmart-item-spec-lint", obj, expected, "walmart item spec")

def _grade_warranty_claim(obj, expected):
    return _grade("cx-warranty-claim-gate-eval", obj, expected, "warranty claim")

def _grade_depot(obj, expected):
    return _grade("cx-warranty-depot-route", obj, expected, "warranty depot")

def _grade_receipt(obj, expected):
    return _grade("cx-warranty-receipt-date-override", obj, expected, "receipt override")

def _grade_serial_reg(obj, expected):
    return _grade("cx-warranty-serial-reg-check", obj, expected, "serial registration")

def _grade_webhook_replay(obj, expected):
    return _grade("cx-webhook-fail-replay-brief", obj, expected, "webhook replay")

def _grade_webhook_sla(obj, expected):
    return _grade("cx-webhook-partner-sla-score", obj, expected, "webhook sla")

def _grade_webinar(obj, expected):
    return _grade("cx-webinar-funnel-conv-tieout", obj, expected, "webinar funnel")

def _grade_weighted_rr(obj, expected):
    return _grade("cx-weighted-rr-pto-ramp-route", obj, expected, "weighted round robin")

def _grade_wfm(obj, expected):
    return _grade("cx-wfm-shrinkage-adherence", obj, expected, "wfm adherence")

def _grade_whale(obj, expected):
    return _grade("cx-whale-discount-erosion-tie", obj, expected, "whale discount")

def _grade_memo(obj, expected):
    return _grade("cx-wholesale-memo-sample-track", obj, expected, "sample memo")

def _grade_tiers(obj, expected):
    return _grade("cx-wholesale-tier-break-check", obj, expected, "tier breaks")

def _grade_wincard(obj, expected):
    return _grade("cx-win-card-crm-grounded", obj, expected, "win card")

def _grade_winback(obj, expected):
    return _grade("cx-winback-90d-arr-rule", obj, expected, "winback rule")

def _grade_winback_lift(obj, expected):
    return _grade("cx-winback-holdout-lift-calc", obj, expected, "winback lift")

def _grade_winrate(obj, expected):
    return _grade("cx-winrate-by-segment-calc", obj, expected, "win rate")

def _grade_wismo(obj, expected):
    return _grade("cx-wismo-order-reply-fill", obj, expected, "wismo reply")

def _grade_wsjf(obj, expected):
    return _grade("cx-wsjf-cost-delay-rank", obj, expected, "wsjf rank")

def _grade_zip(obj, expected):
    return _grade("cx-zip-territory-gap-overlap", obj, expected, "zip territory")


GRADERS = {
    "cx-walmart-item-spec-lint": _grade_item_spec,
    "cx-warranty-claim-gate-eval": _grade_warranty_claim,
    "cx-warranty-depot-route": _grade_depot,
    "cx-warranty-receipt-date-override": _grade_receipt,
    "cx-warranty-serial-reg-check": _grade_serial_reg,
    "cx-webhook-fail-replay-brief": _grade_webhook_replay,
    "cx-webhook-partner-sla-score": _grade_webhook_sla,
    "cx-webinar-funnel-conv-tieout": _grade_webinar,
    "cx-weighted-rr-pto-ramp-route": _grade_weighted_rr,
    "cx-wfm-shrinkage-adherence": _grade_wfm,
    "cx-whale-discount-erosion-tie": _grade_whale,
    "cx-wholesale-memo-sample-track": _grade_memo,
    "cx-wholesale-tier-break-check": _grade_tiers,
    "cx-win-card-crm-grounded": _grade_wincard,
    "cx-winback-90d-arr-rule": _grade_winback,
    "cx-winback-holdout-lift-calc": _grade_winback_lift,
    "cx-winrate-by-segment-calc": _grade_winrate,
    "cx-wismo-order-reply-fill": _grade_wismo,
    "cx-wsjf-cost-delay-rank": _grade_wsjf,
    "cx-zip-territory-gap-overlap": _grade_zip,
}


def check_grade(case, output_text):
    """Return FIX lines for a result that disagrees with the case expected card."""
    if not isinstance(case, dict):
        return [FIX_EXPECTED]
    issues = check_runtime(case.get("input"), output_text)
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return issues + [FIX_EXPECTED]
    obj = _parse(output_text.strip() if isinstance(output_text, str) else "")
    if not isinstance(obj, dict):
        return issues or [FIX_OBJECT]
    task_id = expected.get("task_id") if isinstance(expected.get("task_id"), str) else ""
    if task_id not in GRADERS:
        return issues or [FIX_EXPECTED]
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
