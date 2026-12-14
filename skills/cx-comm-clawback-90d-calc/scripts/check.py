#!/usr/bin/env python3
"""Deterministic two-layer checker for the commerce CX and CRM copier-card skill.

Layer 1 (runtime): reads only the case brief and the rendered envelope. It validates
  the envelope shape, task id, full input grounding, and every per-task tie-out using
  an independent recompute. Diagnostics are rule-only and never name an answer.
Layer 2 (grade): runs the same grounding, compares the whole envelope with `expected`,
  and applies one task-specific grading function per task.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "cx-comm-clawback-90d-calc",
    "cx-comm-draw-balance-ledger",
    "cx-comm-payroll-export-tie",
    "cx-commit-overage-trueup-sim",
    "cx-community-thread-faq-draft",
    "cx-comp-matrix-source-cite",
    "cx-comp-plan-curve-sim",
    "cx-connector-oauth-sync-alert",
    "cx-consent-optin-jurisdiction",
    "cx-consignment-sellthru-tieout",
    "cx-contact-dedupe-optin-keep",
    "cx-contact-rate-per-order",
    "cx-content-brief-entity-lint",
    "cx-content-l10n-glossary-qa",
    "cx-content-yoy-decay-audit",
    "cx-contract-commit-slip-audit",
    "cx-contraction-vs-churn-split",
    "cx-coppa-minor-purge-check",
    "cx-coterm-add-on-prorate-calc",
    "cx-cpi-renewal-uplift-calc",
)

DATA_LABEL = {
    "cx-comm-clawback-90d-calc": "deals",
    "cx-comm-draw-balance-ledger": "months",
    "cx-comm-payroll-export-tie": "payouts",
    "cx-commit-overage-trueup-sim": "usage",
    "cx-community-thread-faq-draft": "threads",
    "cx-comp-matrix-source-cite": "cells",
    "cx-comp-plan-curve-sim": "attainment",
    "cx-connector-oauth-sync-alert": "integrations",
    "cx-consent-optin-jurisdiction": "leads",
    "cx-consignment-sellthru-tieout": "skus",
    "cx-contact-dedupe-optin-keep": "contacts",
    "cx-contact-rate-per-order": "weeks",
    "cx-content-brief-entity-lint": "sections",
    "cx-content-l10n-glossary-qa": "strings",
    "cx-content-yoy-decay-audit": "urls",
    "cx-contract-commit-slip-audit": "milestones",
    "cx-contraction-vs-churn-split": "accounts",
    "cx-coppa-minor-purge-check": "minors",
    "cx-coterm-add-on-prorate-calc": "modules",
    "cx-cpi-renewal-uplift-calc": "contracts",
}

DATA_WIDTH = {
    "cx-comm-clawback-90d-calc": 4,
    "cx-comm-draw-balance-ledger": 3,
    "cx-comm-payroll-export-tie": 5,
    "cx-commit-overage-trueup-sim": 3,
    "cx-community-thread-faq-draft": 5,
    "cx-comp-matrix-source-cite": 6,
    "cx-comp-plan-curve-sim": 2,
    "cx-connector-oauth-sync-alert": 4,
    "cx-consent-optin-jurisdiction": 5,
    "cx-consignment-sellthru-tieout": 5,
    "cx-contact-dedupe-optin-keep": 5,
    "cx-contact-rate-per-order": 3,
    "cx-content-brief-entity-lint": 4,
    "cx-content-l10n-glossary-qa": 3,
    "cx-content-yoy-decay-audit": 3,
    "cx-contract-commit-slip-audit": 4,
    "cx-contraction-vs-churn-split": 3,
    "cx-coppa-minor-purge-check": 4,
    "cx-coterm-add-on-prorate-calc": 2,
    "cx-cpi-renewal-uplift-calc": 2,
}

TERM_KEYS = {
    "cx-comm-clawback-90d-calc": ("term_days", "window_days"),
    "cx-comm-draw-balance-ledger": ("recoverable_months",),
    "cx-comm-payroll-export-tie": ("ledger_cents",),
    "cx-commit-overage-trueup-sim": ("commit_units", "overage_rate_cents"),
    "cx-community-thread-faq-draft": ("mode",),
    "cx-comp-matrix-source-cite": ("max_days",),
    "cx-comp-plan-curve-sim": ("accel_pct", "base_pct", "cliff_pct", "quota_cents"),
    "cx-connector-oauth-sync-alert": ("lag_hours",),
    "cx-consent-optin-jurisdiction": ("b2b_us",),
    "cx-consignment-sellthru-tieout": ("vendor_pct",),
    "cx-contact-dedupe-optin-keep": ("survivor",),
    "cx-contact-rate-per-order": ("alert_share_pct",),
    "cx-content-brief-entity-lint": ("max_words", "min_words", "words"),
    "cx-content-l10n-glossary-qa": ("brand", "locale"),
    "cx-content-yoy-decay-audit": ("decay_pct",),
    "cx-contract-commit-slip-audit": ("grace_days",),
    "cx-contraction-vs-churn-split": ("basis",),
    "cx-coppa-minor-purge-check": ("eu_age", "us_age"),
    "cx-coterm-add-on-prorate-calc": ("expand_date", "parent_end", "parent_start"),
    "cx-cpi-renewal-uplift-calc": ("cap_pct", "cpi_pct", "spread_pct"),
}

SIGNATURE = {task: frozenset(("meta", "terms", DATA_LABEL[task])) for task in TASK_IDS}

_LABEL_RE = re.compile(r"[A-Za-z][A-Za-z0-9 _-]{0,31}")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_RE = re.compile(r"^-?\d+$")
_DEC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_PLACEHOLDER_RE = re.compile(r"\{\{[^{}]{1,16}\}\}")
_SKIP_LABELS = {"task", "task id", "taskid"}
_ANGLE_FIX = "FIX: copy real data lines from the brief, never angle-bracket placeholders"
_ENV_KEYS = {"task_id", "entity", "as_of", "params", "record_count", "rows", "result"}
_SHAPE_FIX = "FIX: output must be one JSON object with exactly the seven envelope keys."
_CARD_FIX = "FIX: the case brief could not be parsed with the declared labels."
_TASK_FIX = "FIX: task_id must copy the task id named by the brief Task line."
_ENTITY_FIX = "FIX: entity must copy the brief entity verbatim."
_DATE_FIX = "FIX: as_of must copy the brief date verbatim."
_PARAMS_FIX = "FIX: params must copy every brief terms value verbatim."
_COUNT_FIX = "FIX: record_count must equal the number of brief data records."
_ROWS_FIX = "FIX: rows must list every brief record identifier in order."
_RESULT_FIX = "FIX: result does not follow the brief's arithmetic rule."


class CardError(ValueError):
    """A card that cannot be parsed; the message is a rule-only FIX line."""


def _fail(message: str) -> None:
    raise CardError(message)


def _norm_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.strip().lower()).strip()


def _pair(text: str) -> tuple[str, str] | tuple[None, None]:
    colon = text.find(":")
    equals = text.find("=")
    places = [place for place in (colon, equals) if place >= 0]
    if not places:
        return None, None
    place = min(places)
    return text[:place], text[place + 1:]


def _strip_bullet(text: str) -> str:
    for bullet in ("- ", "* ", "+ "):
        if text.startswith(bullet):
            return text[len(bullet):].strip()
    return text


def _clean_value(text: str, limit: int = 200) -> str:
    value = text.strip()
    if not value or len(value) > limit:
        _fail("FIX: every copied value must be one short printable line.")
    if not all(32 <= ord(ch) < 127 for ch in value):
        _fail("FIX: every copied value must be plain ASCII.")
    return value


def _parse_card(raw: str) -> tuple[str, list[str]]:
    text = raw.strip()
    if not text:
        _fail("FIX: output is empty; copy the brief lines into one JSON card.")
    if "```" in text:
        _fail("FIX: remove markdown fences and output one JSON object.")
    if not (text.startswith("{") and text.endswith("}")):
        _fail("FIX: output must be one JSON object starting with an opening brace.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        _fail("FIX: repair the JSON syntax and output the whole card again.")
    if not isinstance(data, dict) or set(data) != {"task_id", "lines"}:
        _fail("FIX: the card must contain exactly two keys: task_id and lines.")
    task = data["task_id"]
    if not isinstance(task, str) or task not in TASK_IDS:
        _fail("FIX: task_id must be one of the twenty listed task IDs.")
    lines = data["lines"]
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        _fail("FIX: lines must be an array of strings.")
    if not any(line.strip() for line in lines):
        _fail("FIX: lines must copy every non-empty brief line.")
    return task, [line.strip() for line in lines if line.strip()]


def _parse_lines(lines: list[str], task: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for raw in lines:
        text = _strip_bullet(raw.strip())
        if "<" in text or ">" in text:
            _fail(_ANGLE_FIX)
        if not text:
            continue
        label, value = _pair(text)
        if label is None:
            continue
        folded = _norm_label(label)
        if not folded or not _LABEL_RE.fullmatch(label.strip()) or folded in _SKIP_LABELS:
            continue
        if folded in found:
            _fail("FIX: remove the duplicate brief label.")
        found[folded] = _clean_value(value)
    if set(found) != SIGNATURE[task]:
        _fail("FIX: the brief labels do not match this task id's key signature.")
    return found


def _day(text: str) -> date:
    if not _DATE_RE.fullmatch(text):
        _fail("FIX: every date must use YYYY-MM-DD.")
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        _fail("FIX: every date must use YYYY-MM-DD.")


def _int_text(text: str, minimum: int = 0) -> int:
    if not _INT_RE.fullmatch(text):
        _fail("FIX: this field must be an integer.")
    value = int(text)
    if value < minimum:
        _fail("FIX: this field is below its allowed minimum.")
    return value


def _dec_text(text: str) -> Decimal:
    if not _DEC_RE.fullmatch(text):
        _fail("FIX: this field must be a decimal number.")
    try:
        return Decimal(text)
    except InvalidOperation:
        _fail("FIX: this field must be a decimal number.")


def _round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _pct_text(value: Decimal) -> str:
    out = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if out == 0:
        out = Decimal("0.00")
    return str(out)


def _ratio_pct(numerator: int, denominator: int) -> str:
    if denominator == 0:
        _fail("FIX: this ratio needs a nonzero denominator.")
    return _pct_text(Decimal(numerator) * Decimal(100) / Decimal(denominator))


def _flag(text: str) -> int:
    if text not in ("0", "1"):
        _fail("FIX: every flag field must be 0 or 1.")
    return 1 if text == "1" else 0


def _split_meta(value: str) -> tuple[date, str]:
    seen: dict[str, str] = {}
    for piece in value.split("|"):
        if "=" not in piece:
            _fail("FIX: every meta entry must be name=value.")
        raw_name, item = (side.strip() for side in piece.split("=", 1))
        if raw_name in seen:
            _fail("FIX: remove the duplicate meta name.")
        seen[raw_name] = item
    if set(seen) != {"as_of", "entity"}:
        _fail("FIX: the meta line must carry exactly as_of and entity.")
    return _day(seen["as_of"]), _clean_value(seen["entity"], 32)


def _split_terms(value: str, task: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for piece in value.split("|"):
        if "=" not in piece:
            _fail("FIX: every terms entry must be name=value.")
        raw_name, item = (side.strip() for side in piece.split("=", 1))
        if not _NAME_RE.fullmatch(raw_name):
            _fail("FIX: every terms name must be a lowercase identifier.")
        if raw_name in out:
            _fail("FIX: remove the duplicate terms name.")
        out[raw_name] = _clean_value(item)
    if set(out) != set(TERM_KEYS[task]):
        _fail("FIX: the terms line does not carry the keys this task needs.")
    return out


def _split_rows(value: str, task: str) -> list[list[str]]:
    width = DATA_WIDTH[task]
    out: list[list[str]] = []
    ids: set[str] = set()
    for chunk in value.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) != width or any(not field for field in fields):
            _fail("FIX: every data record must carry the task's exact field count.")
        if fields[0] in ids:
            _fail("FIX: remove the duplicate record identifier.")
        ids.add(fields[0])
        out.append(fields)
    if not out:
        _fail("FIX: the data line must carry at least one record.")
    return out


def _parse_brief(task: str, lines: list[str]) -> dict:
    found = _parse_lines(lines, task)
    as_of, entity = _split_meta(found["meta"])
    terms = _split_terms(found["terms"], task)
    rows = _split_rows(found[DATA_LABEL[task]], task)
    return {"task": task, "as_of": as_of.isoformat(), "entity": entity, "terms": terms, "rows": rows}


def _derive_clawback(ctx: dict) -> dict:
    window = _int_text(ctx["terms"]["window_days"])
    term = _int_text(ctx["terms"]["term_days"], 1)
    total = 0
    hits = 0
    full = 0
    best_id = "-"
    best_amount = 0
    for row in ctx["rows"]:
        close = _day(row[1])
        churn = _day(row[2])
        commission = _int_text(row[3])
        held = (churn - close).days
        amount = 0
        if 0 <= held <= window and held <= term:
            amount = _round_cents(Decimal(commission) * (Decimal(term) - Decimal(held)) / Decimal(term))
            hits += 1
            if held == 0:
                full += amount
        total += amount
        if amount > best_amount:
            best_amount = amount
            best_id = row[0]
    return {
        "deals": len(ctx["rows"]),
        "clawback_deals": hits,
        "clawback_cents": total,
        "full_cents": full,
        "top_deal": best_id,
        "status": "NONE" if hits == 0 else "REVERSAL",
    }


def _derive_draw(ctx: dict) -> dict:
    recoverable = _int_text(ctx["terms"]["recoverable_months"])
    balance = 0
    paid = 0
    draws = 0
    earned_sum = 0
    for position, row in enumerate(ctx["rows"], start=1):
        draw = _int_text(row[1])
        earned = _int_text(row[2])
        draws += draw
        earned_sum += earned
        if position > recoverable:
            paid += draw if draw > earned else earned
            continue
        balance += draw
        offset = balance if balance < earned else earned
        paid += earned - offset
        balance -= offset
    return {
        "months": len(ctx["rows"]),
        "draw_cents": draws,
        "earned_cents": earned_sum,
        "paid_cents": paid,
        "balance_cents": balance,
        "status": "CLEARED" if balance == 0 else "OPEN",
    }


def _derive_payroll(ctx: dict) -> dict:
    ledger = _int_text(ctx["terms"]["ledger_cents"])
    active_rows = 0
    mapped = 0
    missing = 0
    inactive = 0
    batch = 0
    for row in ctx["rows"]:
        active = _flag(row[2])
        payout = _int_text(row[3])
        if not active:
            inactive += 1
            continue
        active_rows += 1
        if row[1] == "-":
            missing += 1
            continue
        mapped += 1
        batch += payout
    if mapped + missing != active_rows:
        _fail("FIX: the payroll mapping does not balance.")
    return {
        "reps": len(ctx["rows"]),
        "mapped": mapped,
        "unmatched": missing,
        "inactive": inactive,
        "batch_cents": batch,
        "gap_cents": batch - ledger,
        "status": "TIE" if batch == ledger else "GAP",
    }


def _derive_commit(ctx: dict) -> dict:
    commit = _int_text(ctx["terms"]["commit_units"])
    rate = _int_text(ctx["terms"]["overage_rate_cents"])
    units = 0
    capped = 0
    for row in ctx["rows"]:
        month_units = _int_text(row[1])
        cap = _int_text(row[2])
        units += month_units
        if month_units > cap:
            capped += month_units - cap
    pooled = units - commit if units > commit else 0
    pool_cents = pooled * rate
    cap_cents = capped * rate
    if pool_cents == cap_cents:
        cheaper = "TIE"
    elif pool_cents < cap_cents:
        cheaper = "POOL"
    else:
        cheaper = "CAP"
    return {
        "months": len(ctx["rows"]),
        "units": units,
        "commit_units": commit,
        "pool_over_units": pooled,
        "cap_over_units": capped,
        "pool_cents": pool_cents,
        "cap_cents": cap_cents,
        "delta_cents": cap_cents - pool_cents,
        "cheaper": cheaper,
    }


def _derive_faq(ctx: dict) -> dict:
    mode = ctx["terms"]["mode"]
    if mode not in ("solved", "all"):
        _fail("FIX: the mode term must be solved or all.")
    kept: list[str] = []
    dropped: list[str] = []
    for thread, state, symptom, flag, verified in ctx["rows"]:
        code = _flag(verified)
        if state not in ("solved", "open"):
            _fail("FIX: every thread state must be solved or open.")
        if mode == "solved" and state != "solved":
            dropped.append(thread)
            continue
        if state == "solved" and code == 1 and flag != "-":
            kept.append(thread)
        else:
            dropped.append(thread)
    return {
        "threads": len(ctx["rows"]),
        "published": len(kept),
        "rejected": len(dropped),
        "published_ids": kept,
        "rejected_ids": dropped,
        "status": "CLEAN" if not dropped else "GAPS",
    }


def _derive_matrix(ctx: dict) -> dict:
    limit = _int_text(ctx["terms"]["max_days"])
    as_of = _day(ctx["as_of"])
    cited = 0
    uncited = 0
    stale = 0
    for row in ctx["rows"]:
        claim = row[3]
        if claim not in ("Yes", "No", "Price"):
            _fail("FIX: every matrix claim must be Yes, No or Price.")
        url = row[4]
        if url == "-":
            uncited += 1
            continue
        if not url.startswith("https://"):
            _fail("FIX: every cited cell needs a public https URL.")
        age = (as_of - _day(row[5])).days
        if age < 0 or age > limit:
            stale += 1
        else:
            cited += 1
    return {
        "cells": len(ctx["rows"]),
        "cited": cited,
        "uncited": uncited,
        "stale": stale,
        "status": "GAPS" if (uncited or stale) else "CITED",
    }


def _derive_curve(ctx: dict) -> dict:
    quota = _int_text(ctx["terms"]["quota_cents"], 1)
    base = _int_text(ctx["terms"]["base_pct"])
    accel = _int_text(ctx["terms"]["accel_pct"])
    cliff = _int_text(ctx["terms"]["cliff_pct"])
    points = []
    for row in ctx["rows"]:
        bookings = _int_text(row[1])
        attainment = Decimal(bookings) * Decimal(100) / Decimal(quota)
        payout = 0
        if attainment >= Decimal(cliff):
            covered = quota if bookings > quota else bookings
            spilled = bookings - quota if bookings > quota else 0
            payout = _round_cents(
                Decimal(covered) * Decimal(base) / Decimal(100)
                + Decimal(spilled) * Decimal(accel) / Decimal(100)
            )
        points.append(
            {
                "id": row[0],
                "payout_cents": payout,
                "cos_pct": _ratio_pct(payout, bookings) if bookings else "0.00",
            }
        )
    bookings_total = sum(_int_text(row[1]) for row in ctx["rows"])
    payout_total = sum(point["payout_cents"] for point in points)
    return {
        "points": points,
        "bookings_cents": bookings_total,
        "payout_cents": payout_total,
        "cos_pct": _ratio_pct(payout_total, bookings_total) if bookings_total else "0.00",
        "status": "CURVE",
    }


def _derive_oauth(ctx: dict) -> dict:
    limit = _int_text(ctx["terms"]["lag_hours"])
    alerts = 0
    oauth = 0
    lagged = 0
    top = "-"
    top_arr = -1
    for row in ctx["rows"]:
        arr = _int_text(row[1])
        lag = _int_text(row[3])
        state = row[2]
        if state not in ("ok", "expired", "revoked"):
            _fail("FIX: every token state must be ok, expired or revoked.")
        struck = state != "ok"
        slow = lag >= limit
        oauth += 1 if struck else 0
        lagged += 1 if slow else 0
        if struck or slow:
            alerts += 1
            if arr > top_arr:
                top_arr = arr
                top = row[0]
    return {
        "accounts": len(ctx["rows"]),
        "alerts": alerts,
        "oauth_alerts": oauth,
        "lag_alerts": lagged,
        "top_account": top,
        "status": "CLEAR" if alerts == 0 else "ALERT",
    }


def _derive_consent(ctx: dict) -> dict:
    b2b = _flag(ctx["terms"]["b2b_us"])
    good = 0
    gdpr = 0
    casl = 0
    for row in ctx["rows"]:
        country = row[1]
        if country not in ("EU", "UK", "CA", "US"):
            _fail("FIX: every lead country must be EU, UK, CA or US.")
        double = _flag(row[3])
        optout = _flag(row[4])
        optin = row[2] != "-"
        if optin:
            _day(row[2])
        if country == "US":
            allowed = not optout and (optin or b2b == 1)
        else:
            allowed = optin and double == 1 and not optout
        if allowed:
            good += 1
            continue
        if country in ("EU", "UK"):
            gdpr += 1
        elif country == "CA":
            casl += 1
    return {
        "leads": len(ctx["rows"]),
        "eligible": good,
        "blocked": len(ctx["rows"]) - good,
        "gdpr_blocked": gdpr,
        "casl_blocked": casl,
        "status": "CLEAR" if good == len(ctx["rows"]) else "GATE",
    }


def _derive_consign(ctx: dict) -> dict:
    share = _int_text(ctx["terms"]["vendor_pct"])
    net_units = 0
    closing_units = 0
    payout = 0
    top = "-"
    top_value = -1
    short = False
    for row in ctx["rows"]:
        opening = _int_text(row[1])
        net = _int_text(row[2]) - _int_text(row[3])
        unit = _int_text(row[4])
        net_units += net
        closing = opening - net
        closing_units += closing
        if closing < 0:
            short = True
        line = _round_cents(Decimal(net) * Decimal(unit) * Decimal(share) / Decimal(100))
        payout += line
        if line > top_value:
            top_value = line
            top = row[0]
    return {
        "skus": len(ctx["rows"]),
        "net_units": net_units,
        "closing_units": closing_units,
        "payout_cents": payout,
        "top_sku": top,
        "status": "SHORT" if short else "BALANCED",
    }


def _derive_dedupe(ctx: dict) -> dict:
    if ctx["terms"]["survivor"] != "oldest":
        _fail("FIX: the survivor term must be oldest.")
    graph: dict[str, set[str]] = {row[0]: set() for row in ctx["rows"]}
    buckets: dict[str, list[str]] = {}
    details: dict[str, tuple[str, int]] = {}
    for row in ctx["rows"]:
        contact = row[0]
        details[contact] = (row[4], _flag(row[3]))
        for value in (row[1], row[2]):
            if value == "-":
                continue
            buckets.setdefault(value.lower(), []).append(contact)
    for members in buckets.values():
        for member in members:
            graph[member].update(other for other in members if other != member)
    seen: set[str] = set()
    clusters: list[list[str]] = []
    for contact in graph:
        if contact in seen:
            continue
        stack = [contact]
        seen.add(contact)
        cluster = []
        while stack:
            current = stack.pop()
            cluster.append(current)
            for peer in graph[current]:
                if peer not in seen:
                    seen.add(peer)
                    stack.append(peer)
        clusters.append(cluster)
    opted_out = []
    for cluster in clusters:
        survivor = min(cluster, key=lambda item: (details[item][0], item))
        if any(details[item][1] for item in cluster):
            opted_out.append(survivor)
    return {
        "contacts": len(ctx["rows"]),
        "clusters": len(clusters),
        "merged": len(ctx["rows"]) - len(clusters),
        "optout_ids": sorted(opted_out),
        "status": "UNIQUE" if len(clusters) == len(ctx["rows"]) else "MERGED",
    }


def _derive_cpo(ctx: dict) -> dict:
    share_limit = _int_text(ctx["terms"]["alert_share_pct"])
    orders = 0
    tickets = 0
    worst = "-"
    worst_rate = -1
    spike = False
    for row in ctx["rows"]:
        week_orders = _int_text(row[1], 1)
        week_tickets = _int_text(row[2])
        orders += week_orders
        tickets += week_tickets
        rate = _round_cents(Decimal(week_tickets) * Decimal(10000) / Decimal(week_orders))
        if rate > worst_rate:
            worst_rate = rate
            worst = row[0]
        if tickets and Decimal(week_tickets) * Decimal(100) / Decimal(tickets) > Decimal(share_limit):
            spike = True
    return {
        "weeks": len(ctx["rows"]),
        "cpo_x10": _round_cents(Decimal(tickets) * Decimal(10000) / Decimal(orders)),
        "worst_week": worst,
        "worst_cpo_x10": worst_rate,
        "alert": spike,
        "status": "SPIKE" if spike else "FLAT",
    }


def _derive_lint(ctx: dict) -> dict:
    words = _int_text(ctx["terms"]["words"])
    low = _int_text(ctx["terms"]["min_words"])
    high = _int_text(ctx["terms"]["max_words"])
    total_h2 = 0
    found_h2 = 0
    missing = []
    for item, kind, label, present in ctx["rows"]:
        if kind not in ("H2", "ENT", "LINK"):
            _fail("FIX: every section kind must be H2, ENT or LINK.")
        flag = _flag(present)
        if kind == "H2":
            total_h2 += 1
            found_h2 += flag
        if flag == 0:
            missing.append(label)
    in_range = low <= words <= high
    return {
        "words": words,
        "in_range": in_range,
        "h2_found": found_h2,
        "h2_total": total_h2,
        "missing": missing,
        "status": "FAIL" if missing or not in_range else "PASS",
    }


def _derive_l10n(ctx: dict) -> dict:
    brand = ctx["terms"]["brand"]
    prefix = "/" + ctx["terms"]["locale"].lower() + "/"
    token_issues = 0
    link_issues = 0
    brand_issues = 0
    fail_keys = []
    for key, source, target in ctx["rows"]:
        bad = False
        for token in _PLACEHOLDER_RE.findall(source):
            if target.count(token) < source.count(token):
                token_issues += 1
                bad = True
        if target.startswith("/") and not target.startswith(prefix):
            link_issues += 1
            bad = True
        if brand not in target:
            brand_issues += 1
            bad = True
        if bad:
            fail_keys.append(key)
    return {
        "strings": len(ctx["rows"]),
        "token_issues": token_issues,
        "link_issues": link_issues,
        "brand_issues": brand_issues,
        "fail_keys": fail_keys,
        "status": "FAIL" if fail_keys else "PASS",
    }


def _derive_yoy(ctx: dict) -> dict:
    limit = _int_text(ctx["terms"]["decay_pct"])
    flagged = 0
    worst = "-"
    worst_value = None
    for row in ctx["rows"]:
        current = _int_text(row[1])
        prior = _int_text(row[2], 1)
        decay = (Decimal(current) - Decimal(prior)) * Decimal(100) / Decimal(prior)
        if decay < Decimal(0 - limit):
            flagged += 1
        if worst_value is None or decay < worst_value:
            worst_value = decay
            worst = row[0]
    return {
        "urls": len(ctx["rows"]),
        "flagged": flagged,
        "worst_url": worst,
        "worst_pct": _pct_text(worst_value) if worst_value is not None else "0.00",
        "status": "CLEAR" if flagged == 0 else "QUEUE",
    }


def _derive_slip(ctx: dict) -> dict:
    grace = _int_text(ctx["terms"]["grace_days"])
    risk = 0
    arr = 0
    worst = "-"
    worst_arr = -1
    worst_days = 0
    for row in ctx["rows"]:
        late = (_day(row[2]) - _day(row[1])).days - grace
        if late <= 0:
            continue
        risk += 1
        amount = _int_text(row[3])
        arr += amount
        if amount > worst_arr:
            worst_arr = amount
            worst = row[0]
        worst_days = max(worst_days, late)
    return {
        "contracts": len(ctx["rows"]),
        "at_risk": risk,
        "arr_at_risk_cents": arr,
        "worst_customer": worst,
        "max_days_late": worst_days,
        "status": "ON_TRACK" if risk == 0 else "SLIP",
    }


def _derive_split(ctx: dict) -> dict:
    if ctx["terms"]["basis"] != "end_arr":
        _fail("FIX: the basis term must be end_arr.")
    down = 0
    gone = 0
    down_cents = 0
    gone_cents = 0
    up_cents = 0
    start_sum = 0
    end_sum = 0
    for row in ctx["rows"]:
        start = _int_text(row[1])
        end = _int_text(row[2])
        start_sum += start
        end_sum += end
        if end == 0 and start > 0:
            gone += 1
            gone_cents += start
        elif end > start:
            up_cents += end - start
        elif end < start:
            down += 1
            down_cents += start - end
    if down and gone:
        status = "MIXED"
    elif down:
        status = "CONTRACTION"
    elif gone:
        status = "CHURN"
    else:
        status = "STABLE"
    return {
        "accounts": len(ctx["rows"]),
        "contractions": down,
        "churns": gone,
        "contraction_cents": down_cents,
        "churn_cents": gone_cents,
        "expansion_cents": up_cents,
        "start_cents": start_sum,
        "end_cents": end_sum,
        "net_cents": end_sum - start_sum,
        "status": status,
    }


def _derive_coppa(ctx: dict) -> dict:
    us_age = _int_text(ctx["terms"]["us_age"], 1)
    eu_age = _int_text(ctx["terms"]["eu_age"], 1)
    minors = 0
    purged = 0
    consented = 0
    for row in ctx["rows"]:
        age = _int_text(row[1])
        region = row[2]
        consent = _flag(row[3])
        if region not in ("US", "EU", "UK"):
            _fail("FIX: every minor region must be US, EU or UK.")
        if age >= (us_age if region == "US" else eu_age):
            continue
        minors += 1
        if consent:
            consented += 1
        else:
            purged += 1
    if purged:
        status = "PURGE"
    elif consented:
        status = "CONSENT"
    else:
        status = "NONE"
    return {
        "users": len(ctx["rows"]),
        "minors": minors,
        "purged": purged,
        "consent_ok": consented,
        "purge_log": purged > 0,
        "status": status,
    }


def _derive_coterm(ctx: dict) -> dict:
    start = _day(ctx["terms"]["parent_start"])
    end = _day(ctx["terms"]["parent_end"])
    expand = _day(ctx["terms"]["expand_date"])
    if end < start or expand < start or expand > end:
        _fail("FIX: the expansion date must fall inside the parent term.")
    total = (end - start).days + 1
    remaining = (end - expand).days + 1
    cents = 0
    for row in ctx["rows"]:
        cents += _round_cents(Decimal(_int_text(row[1])) * Decimal(remaining) / Decimal(total))
    return {
        "modules": len(ctx["rows"]),
        "days_total": total,
        "days_remaining": remaining,
        "prorated_cents": cents,
        "renewal": end.isoformat(),
        "status": "PRORATED",
    }


def _derive_cpi(ctx: dict) -> dict:
    cpi = _dec_text(ctx["terms"]["cpi_pct"])
    spread = _dec_text(ctx["terms"]["spread_pct"])
    cap = _dec_text(ctx["terms"]["cap_pct"])
    raw = cpi + spread
    uplift = cap if raw > cap else raw
    base = 0
    new = 0
    for row in ctx["rows"]:
        amount = _int_text(row[1])
        base += amount
        new += _round_cents(Decimal(amount) * (Decimal(100) + uplift) / Decimal(100))
    return {
        "contracts": len(ctx["rows"]),
        "uplift_pct": _pct_text(uplift),
        "capped": raw > cap,
        "base_cents": base,
        "new_cents": new,
        "increase_cents": new - base,
        "status": "UPLIFT",
    }


_DERIVE = {
    "cx-comm-clawback-90d-calc": _derive_clawback,
    "cx-comm-draw-balance-ledger": _derive_draw,
    "cx-comm-payroll-export-tie": _derive_payroll,
    "cx-commit-overage-trueup-sim": _derive_commit,
    "cx-community-thread-faq-draft": _derive_faq,
    "cx-comp-matrix-source-cite": _derive_matrix,
    "cx-comp-plan-curve-sim": _derive_curve,
    "cx-connector-oauth-sync-alert": _derive_oauth,
    "cx-consent-optin-jurisdiction": _derive_consent,
    "cx-consignment-sellthru-tieout": _derive_consign,
    "cx-contact-dedupe-optin-keep": _derive_dedupe,
    "cx-contact-rate-per-order": _derive_cpo,
    "cx-content-brief-entity-lint": _derive_lint,
    "cx-content-l10n-glossary-qa": _derive_l10n,
    "cx-content-yoy-decay-audit": _derive_yoy,
    "cx-contract-commit-slip-audit": _derive_slip,
    "cx-contraction-vs-churn-split": _derive_split,
    "cx-coppa-minor-purge-check": _derive_coppa,
    "cx-coterm-add-on-prorate-calc": _derive_coterm,
    "cx-cpi-renewal-uplift-calc": _derive_cpi,
}


def _load_output(text: str) -> dict | None:
    stripped = text.strip()
    if not stripped or "```" in stripped:
        return None
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or set(data) != _ENV_KEYS:
        return None
    if any(not isinstance(data[key], str) for key in ("task_id", "entity", "as_of")):
        return None
    if data["task_id"] not in TASK_IDS:
        return None
    params = data["params"]
    if not isinstance(params, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in params.items()
    ):
        return None
    count = data["record_count"]
    if not isinstance(count, int) or isinstance(count, bool):
        return None
    rows = data["rows"]
    if not isinstance(rows, list) or not all(isinstance(row, str) for row in rows):
        return None
    if not isinstance(data["result"], dict):
        return None
    return data


def _grounding(ctx: dict, data: dict) -> list[str]:
    issues: list[str] = []
    if data["task_id"] != ctx["task"]:
        issues.append(_TASK_FIX)
    if data["entity"] != ctx["entity"]:
        issues.append(_ENTITY_FIX)
    if data["as_of"] != ctx["as_of"]:
        issues.append(_DATE_FIX)
    if data["params"] != ctx["terms"]:
        issues.append(_PARAMS_FIX)
    if data["record_count"] != len(ctx["rows"]):
        issues.append(_COUNT_FIX)
    if data["rows"] != [row[0] for row in ctx["rows"]]:
        issues.append(_ROWS_FIX)
    return issues


def check_runtime(case_input: str, output: str) -> list[str]:
    data = _load_output(output)
    if data is None:
        return [_SHAPE_FIX]
    if not isinstance(case_input, str):
        return [_CARD_FIX]
    try:
        task, lines = _parse_card(case_input)
        ctx = _parse_brief(task, lines)
        want = _DERIVE[task](ctx)
    except CardError:
        return [_CARD_FIX]
    issues = _grounding(ctx, data)
    if data["result"] != want:
        issues.append(_RESULT_FIX)
    return issues


def _grade_common(ctx: dict, data: dict, expected: dict, extra: list[str]) -> list[str]:
    issues = list(extra)
    issues.extend(_grounding(ctx, data))
    try:
        want = _DERIVE[ctx["task"]](ctx)
    except CardError:
        issues.append("FAIL: the brief could not be recomputed.")
        return issues
    if data["result"] != want:
        issues.append(_RESULT_FIX)
    elif data != expected:
        issues.append("FAIL: the envelope does not match this case's expected answer.")
    return issues


def _num(result: dict, key: str) -> int | None:
    value = result.get(key)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _invariant(label: str, holds: bool) -> list[str]:
    return [] if holds else ["FAIL: the " + label + " tie-out does not hold."]


def _grade_clawback(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    total = _num(result, "clawback_cents")
    full = _num(result, "full_cents")
    hits = _num(result, "clawback_deals")
    extra = _invariant("clawback total", total is not None and full is not None and hits is not None and 0 <= full <= total)
    return _grade_common(ctx, data, expected, extra)


def _grade_draw(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    paid = _num(result, "paid_cents")
    earned = _num(result, "earned_cents")
    extra = _invariant("draw payout", paid is not None and earned is not None and paid >= 0)
    return _grade_common(ctx, data, expected, extra)


def _grade_payroll(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    batch = _num(result, "batch_cents")
    gap = _num(result, "gap_cents")
    ledger = _int_text(ctx["terms"]["ledger_cents"])
    extra = _invariant("payroll batch", batch is not None and gap is not None and gap == batch - ledger)
    return _grade_common(ctx, data, expected, extra)


def _grade_commit(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    pool = _num(result, "pool_cents")
    cap = _num(result, "cap_cents")
    delta = _num(result, "delta_cents")
    extra = _invariant("overage pool", pool is not None and cap is not None and delta == cap - pool)
    return _grade_common(ctx, data, expected, extra)


def _grade_faq(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    published = _num(result, "published")
    rejected = _num(result, "rejected")
    extra = _invariant(
        "thread funnel",
        published is not None and rejected is not None and published + rejected == len(ctx["rows"]),
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_matrix(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    cited = _num(result, "cited")
    uncited = _num(result, "uncited")
    stale = _num(result, "stale")
    extra = _invariant(
        "citation counts",
        cited is not None and uncited is not None and stale is not None and cited + uncited + stale == len(ctx["rows"]),
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_curve(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    points = result.get("points")
    total = _num(result, "payout_cents")
    holds = isinstance(points, list) and total is not None and bool(points)
    if holds:
        for point in points:
            if not isinstance(point, dict) or _num(point, "payout_cents") is None:
                holds = False
                break
        else:
            holds = sum(point["payout_cents"] for point in points) == total
    extra = _invariant("curve payout", holds)
    return _grade_common(ctx, data, expected, extra)


def _grade_oauth(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    alerts = _num(result, "alerts")
    oauth = _num(result, "oauth_alerts")
    lag = _num(result, "lag_alerts")
    extra = _invariant(
        "integration alerts",
        alerts is not None and oauth is not None and lag is not None and alerts <= oauth + lag,
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_consent(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    leads = _num(result, "leads")
    good = _num(result, "eligible")
    blocked = _num(result, "blocked")
    extra = _invariant("consent gate", leads is not None and good is not None and blocked is not None and good + blocked == leads)
    return _grade_common(ctx, data, expected, extra)


def _grade_consign(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    net = _num(result, "net_units")
    payout = _num(result, "payout_cents")
    extra = _invariant("consignment payout", net is not None and payout is not None)
    return _grade_common(ctx, data, expected, extra)


def _grade_dedupe(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    contacts = _num(result, "contacts")
    clusters = _num(result, "clusters")
    merged = _num(result, "merged")
    extra = _invariant(
        "dedupe clusters",
        contacts is not None and clusters is not None and merged is not None
        and merged == contacts - clusters and clusters <= contacts,
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_cpo(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    overall = _num(result, "cpo_x10")
    worst = _num(result, "worst_cpo_x10")
    extra = _invariant("contact rate", overall is not None and worst is not None and worst >= overall)
    return _grade_common(ctx, data, expected, extra)


def _grade_lint(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    found = _num(result, "h2_found")
    total = _num(result, "h2_total")
    missing = result.get("missing")
    extra = _invariant(
        "brief coverage",
        found is not None and total is not None and isinstance(missing, list) and 0 <= found <= total,
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_l10n(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    keys = result.get("fail_keys")
    counts = [_num(result, key) for key in ("token_issues", "link_issues", "brand_issues")]
    holds = isinstance(keys, list) and all(value is not None for value in counts)
    if holds:
        issues = sum(value for value in counts if value is not None)
        holds = (not keys and issues == 0) or (bool(keys) and issues > 0)
    extra = _invariant("localization issue counts", holds)
    return _grade_common(ctx, data, expected, extra)


def _grade_yoy(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    flagged = _num(result, "flagged")
    extra = _invariant("decay queue", flagged is not None and 0 <= flagged <= len(ctx["rows"]))
    return _grade_common(ctx, data, expected, extra)


def _grade_slip(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    risk = _num(result, "at_risk")
    arr = _num(result, "arr_at_risk_cents")
    extra = _invariant("contract slip", risk is not None and arr is not None and 0 <= risk <= len(ctx["rows"]))
    return _grade_common(ctx, data, expected, extra)


def _grade_split(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    net = _num(result, "net_cents")
    up = _num(result, "expansion_cents")
    down = _num(result, "contraction_cents")
    gone = _num(result, "churn_cents")
    extra = _invariant(
        "renewal bridge",
        net is not None and up is not None and down is not None and gone is not None and net == up - down - gone,
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_coppa(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    minors = _num(result, "minors")
    purged = _num(result, "purged")
    consented = _num(result, "consent_ok")
    extra = _invariant(
        "minor handling",
        minors is not None and purged is not None and consented is not None and purged + consented == minors,
    )
    return _grade_common(ctx, data, expected, extra)


def _grade_coterm(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    total = _num(result, "days_total")
    remaining = _num(result, "days_remaining")
    extra = _invariant("coterm window", total is not None and remaining is not None and 0 < remaining <= total)
    return _grade_common(ctx, data, expected, extra)


def _grade_cpi(ctx: dict, data: dict, expected: dict) -> list[str]:
    result = data["result"]
    base = _num(result, "base_cents")
    new = _num(result, "new_cents")
    increase = _num(result, "increase_cents")
    extra = _invariant(
        "cpi uplift",
        base is not None and new is not None and increase is not None and new - base == increase and new >= base,
    )
    return _grade_common(ctx, data, expected, extra)


_GRADERS = {
    "cx-comm-clawback-90d-calc": _grade_clawback,
    "cx-comm-draw-balance-ledger": _grade_draw,
    "cx-comm-payroll-export-tie": _grade_payroll,
    "cx-commit-overage-trueup-sim": _grade_commit,
    "cx-community-thread-faq-draft": _grade_faq,
    "cx-comp-matrix-source-cite": _grade_matrix,
    "cx-comp-plan-curve-sim": _grade_curve,
    "cx-connector-oauth-sync-alert": _grade_oauth,
    "cx-consent-optin-jurisdiction": _grade_consent,
    "cx-consignment-sellthru-tieout": _grade_consign,
    "cx-contact-dedupe-optin-keep": _grade_dedupe,
    "cx-contact-rate-per-order": _grade_cpo,
    "cx-content-brief-entity-lint": _grade_lint,
    "cx-content-l10n-glossary-qa": _grade_l10n,
    "cx-content-yoy-decay-audit": _grade_yoy,
    "cx-contract-commit-slip-audit": _grade_slip,
    "cx-contraction-vs-churn-split": _grade_split,
    "cx-coppa-minor-purge-check": _grade_coppa,
    "cx-coterm-add-on-prorate-calc": _grade_coterm,
    "cx-cpi-renewal-uplift-calc": _grade_cpi,
}


def check_grade(case: dict, candidate: str) -> list[str]:
    if not isinstance(case, dict):
        return ["FAIL: the case is not an object."]
    data = _load_output(candidate)
    if data is None:
        return [_SHAPE_FIX]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: the case has no expected answer."]
    case_input = case.get("input")
    if not isinstance(case_input, str):
        return [_CARD_FIX]
    try:
        task, lines = _parse_card(case_input)
        ctx = _parse_brief(task, lines)
    except CardError:
        return [_CARD_FIX]
    if data["task_id"] != task:
        return [_TASK_FIX]
    return _GRADERS[task](ctx, data, expected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        parser.error("choose runtime or grade")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        print("FIX: the case file could not be read.")
        return 1
    if not isinstance(case, dict):
        print("FIX: the case file must hold one JSON object.")
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the output file could not be read.")
        return 1
    if phase == "runtime":
        issues = check_runtime(case.get("input", ""), output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
