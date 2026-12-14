#!/usr/bin/env python3
"""Render one commerce CX or CRM task card into one deterministic scoring envelope.

The <=3B student copies the task ID and every brief line into one two-key JSON card.
This script owns the arithmetic: brief parsing, per-task tie-outs, Decimal rounding,
and the canonical answer envelope. Invalid cards exit 1 with rule-only FIX lines.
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
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_.:/@-]+$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_PLACEHOLDER_RE = re.compile(r"\{\{[^{}]{1,16}\}\}")
_SKIP_LABELS = {"task", "task id", "taskid"}
_ANGLE_FIX = "FIX: copy real data lines from the brief, never angle-bracket placeholders"
_MAX_VALUE = 200


class CardError(ValueError):
    """A card that cannot be rendered; the message is a rule-only FIX line."""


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


def _clean_value(text: str) -> str:
    value = text.strip()
    if not value or len(value) > _MAX_VALUE:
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


def _parse_lines(lines: list[str]) -> dict[str, str]:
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
    return found


def _check_signature(task: str, labels: set[str]) -> None:
    matches = [candidate for candidate in TASK_IDS if SIGNATURE[candidate] == labels]
    if not matches:
        _fail("FIX: copied labels do not match any task signature; copy the brief lines exactly.")
    other = matches[0]
    if other != task:
        _fail("FIX: copied lines match " + other + " keys, set task_id to " + other)


def _meta(value: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for piece in value.split("|"):
        if "=" not in piece:
            _fail("FIX: every meta entry must be name=value.")
        key, item = (side.strip() for side in piece.split("=", 1))
        if key in parts:
            _fail("FIX: remove the duplicate meta name.")
        parts[key] = item
    if set(parts) != {"as_of", "entity"}:
        _fail("FIX: the meta line must carry exactly as_of and entity.")
    if not _DATE_RE.fullmatch(parts["as_of"]):
        _fail("FIX: as_of must use YYYY-MM-DD.")
    _day(parts["as_of"])
    entity = _clean_value(parts["entity"])
    if len(entity) > 32:
        _fail("FIX: the entity name must be short.")
    return {"as_of": parts["as_of"], "entity": entity}


def _terms(value: str, task: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for piece in value.split("|"):
        if "=" not in piece:
            _fail("FIX: every terms entry must be name=value.")
        key, item = (side.strip() for side in piece.split("=", 1))
        if not _NAME_RE.fullmatch(key):
            _fail("FIX: every terms name must be a lowercase identifier.")
        if key in parts:
            _fail("FIX: remove the duplicate terms name.")
        parts[key] = _clean_value(item)
    if set(parts) != set(TERM_KEYS[task]):
        _fail("FIX: the terms line does not carry the keys this task needs.")
    return parts


def _records(value: str, task: str) -> list[list[str]]:
    width = DATA_WIDTH[task]
    rows: list[list[str]] = []
    seen: set[str] = set()
    for chunk in value.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) != width:
            _fail("FIX: every data record must carry the task's exact field count.")
        if any(not field for field in fields):
            _fail("FIX: every data field must be non-empty.")
        for field in fields:
            _clean_value(field)
        if fields[0] in seen:
            _fail("FIX: remove the duplicate record identifier.")
        seen.add(fields[0])
        rows.append(fields)
    if not rows:
        _fail("FIX: the data line must carry at least one record.")
    return rows


def _day(text: str) -> date:
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        _fail("FIX: every date must use YYYY-MM-DD.")


def _opt_day(text: str) -> date | None:
    if text == "-":
        return None
    return _day(text)


def _int_text(text: str, minimum: int = 0) -> int:
    if not _INT_RE.fullmatch(text):
        _fail("FIX: this field must be an integer.")
    value = int(text)
    if value < minimum:
        _fail("FIX: this field is below its allowed minimum.")
    return value


def _dec_text(text: str, minimum: str = "0") -> Decimal:
    if not _DEC_RE.fullmatch(text):
        _fail("FIX: this field must be a decimal number.")
    try:
        value = Decimal(text)
    except InvalidOperation:
        _fail("FIX: this field must be a decimal number.")
    if value < Decimal(minimum):
        _fail("FIX: this field is below its allowed minimum.")
    return value


def _int_term(terms: dict[str, str], key: str, minimum: int = 0) -> int:
    return _int_text(terms[key], minimum=minimum)


def _cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _pct2(numerator: int, denominator: int) -> str:
    if denominator == 0:
        _fail("FIX: this ratio needs a nonzero denominator.")
    value = (Decimal(numerator) * Decimal(100) / Decimal(denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    if value == 0:
        value = Decimal("0.00")
    return str(value)


def _pct2_dec(value: Decimal) -> str:
    out = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if out == 0:
        out = Decimal("0.00")
    return str(out)


def _flag(text: str) -> int:
    if text not in ("0", "1"):
        _fail("FIX: every flag field must be 0 or 1.")
    return int(text)


def _solve_clawback(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    window = _int_term(terms, "window_days", 0)
    term = _int_term(terms, "term_days", 1)
    as_of = _day(meta["as_of"])
    reversible = 0
    count = 0
    full = 0
    top_id = "-"
    top_value = -1
    for deal, close_text, churn_text, commission_text in rows:
        close = _day(close_text)
        churn = _day(churn_text)
        if churn < close or churn > as_of:
            _fail("FIX: every churn date must fall between its close date and as_of.")
        commission = _int_text(commission_text, 0)
        held = (churn - close).days
        amount = 0
        if held <= window and held <= term:
            amount = _cents(Decimal(commission) * Decimal(term - held) / Decimal(term))
            count += 1
            if held == 0:
                full += amount
        reversible += amount
        if amount > 0 and amount > top_value:
            top_value = amount
            top_id = deal
    return {
        "deals": len(rows),
        "clawback_deals": count,
        "clawback_cents": reversible,
        "full_cents": full,
        "top_deal": top_id,
        "status": "REVERSAL" if count else "NONE",
    }


def _solve_draw(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    recoverable = _int_term(terms, "recoverable_months", 0)
    balance = 0
    paid = 0
    draw_total = 0
    earned_total = 0
    for index, (month, draw_text, earned_text) in enumerate(rows, start=1):
        draw = _int_text(draw_text, 0)
        earned = _int_text(earned_text, 0)
        draw_total += draw
        earned_total += earned
        if index <= recoverable:
            balance += draw
            offset = min(balance, earned)
            paid += earned - offset
            balance -= offset
        else:
            paid += max(earned, draw)
        if not _TOKEN_RE.fullmatch(month):
            _fail("FIX: every month identifier must be a short token.")
    return {
        "months": len(rows),
        "draw_cents": draw_total,
        "earned_cents": earned_total,
        "paid_cents": paid,
        "balance_cents": balance,
        "status": "CLEARED" if balance == 0 else "OPEN",
    }


def _solve_payroll(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    ledger = _int_term(terms, "ledger_cents", 0)
    mapped = 0
    unmatched = 0
    inactive = 0
    batch = 0
    for rep, employee, active_text, payout_text, code in rows:
        active = _flag(active_text)
        payout = _int_text(payout_text, 0)
        if not _TOKEN_RE.fullmatch(code):
            _fail("FIX: every earnings code must be a short token.")
        if active == 0:
            inactive += 1
            continue
        if employee == "-":
            unmatched += 1
            continue
        mapped += 1
        batch += payout
    return {
        "reps": len(rows),
        "mapped": mapped,
        "unmatched": unmatched,
        "inactive": inactive,
        "batch_cents": batch,
        "gap_cents": batch - ledger,
        "status": "TIE" if batch == ledger else "GAP",
    }


def _solve_commit(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    commit = _int_term(terms, "commit_units", 0)
    rate = _int_term(terms, "overage_rate_cents", 0)
    total = 0
    cap_over = 0
    months = 0
    for month, units_text, cap_text in rows:
        units = _int_text(units_text, 0)
        cap = _int_text(cap_text, 0)
        total += units
        cap_over += max(0, units - cap)
        months += 1
        if not _TOKEN_RE.fullmatch(month):
            _fail("FIX: every month identifier must be a short token.")
    pool_over = max(0, total - commit)
    pool_cents = pool_over * rate
    cap_cents = cap_over * rate
    if pool_cents < cap_cents:
        cheaper = "POOL"
    elif cap_cents < pool_cents:
        cheaper = "CAP"
    else:
        cheaper = "TIE"
    return {
        "months": months,
        "units": total,
        "commit_units": commit,
        "pool_over_units": pool_over,
        "cap_over_units": cap_over,
        "pool_cents": pool_cents,
        "cap_cents": cap_cents,
        "delta_cents": cap_cents - pool_cents,
        "cheaper": cheaper,
    }


def _solve_faq(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    mode = terms["mode"]
    if mode not in ("solved", "all"):
        _fail("FIX: the mode term must be solved or all.")
    published: list[str] = []
    rejected: list[str] = []
    for thread, state, symptom, flag, verified_text in rows:
        verified = _flag(verified_text)
        if state not in ("solved", "open"):
            _fail("FIX: every thread state must be solved or open.")
        grounded = state == "solved" and verified == 1 and flag != "-"
        if mode == "solved" and state != "solved":
            grounded = False
        if not symptom or symptom == "-":
            _fail("FIX: every thread needs a symptom token.")
        (published if grounded else rejected).append(thread)
    return {
        "threads": len(rows),
        "published": len(published),
        "rejected": len(rejected),
        "published_ids": published,
        "rejected_ids": rejected,
        "status": "CLEAN" if not rejected else "GAPS",
    }


def _solve_matrix(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    max_age = _int_term(terms, "max_days", 0)
    as_of = _day(meta["as_of"])
    cited = 0
    uncited = 0
    stale = 0
    for cell, feature, vendor, claim, url, captured_text in rows:
        if claim not in ("Yes", "No", "Price"):
            _fail("FIX: every matrix claim must be Yes, No or Price.")
        if url == "-":
            uncited += 1
            continue
        if not url.startswith("https://"):
            _fail("FIX: every cited cell needs a public https URL.")
        captured = _day(captured_text)
        age = (as_of - captured).days
        if age < 0 or age > max_age:
            stale += 1
        else:
            cited += 1
    return {
        "cells": len(rows),
        "cited": cited,
        "uncited": uncited,
        "stale": stale,
        "status": "CITED" if uncited == 0 and stale == 0 else "GAPS",
    }


def _solve_curve(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    quota = _int_term(terms, "quota_cents", 1)
    base = _int_term(terms, "base_pct", 0)
    accel = _int_term(terms, "accel_pct", 0)
    cliff = _int_term(terms, "cliff_pct", 0)
    points: list[dict] = []
    bookings_total = 0
    payout_total = 0
    for item, bookings_text in rows:
        bookings = _int_text(bookings_text, 0)
        bookings_total += bookings
        quota_part = min(bookings, quota)
        extra = max(0, bookings - quota)
        attainment = Decimal(bookings) * Decimal(100) / Decimal(quota)
        if attainment < Decimal(cliff):
            payout = 0
        else:
            payout = _cents(
                Decimal(quota_part) * Decimal(base) / Decimal(100)
                + Decimal(extra) * Decimal(accel) / Decimal(100)
            )
        payout_total += payout
        points.append({"id": item, "payout_cents": payout, "cos_pct": _pct2(payout, bookings) if bookings else "0.00"})
    return {
        "points": points,
        "bookings_cents": bookings_total,
        "payout_cents": payout_total,
        "cos_pct": _pct2(payout_total, bookings_total) if bookings_total else "0.00",
        "status": "CURVE",
    }


def _solve_oauth(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    lag_limit = _int_term(terms, "lag_hours", 0)
    alerts = 0
    oauth = 0
    lagged = 0
    top = "-"
    top_arr = -1
    for account, arr_text, state, lag_text in rows:
        arr = _int_text(arr_text, 0)
        lag = _int_text(lag_text, 0)
        if state not in ("ok", "expired", "revoked"):
            _fail("FIX: every token state must be ok, expired or revoked.")
        struck = state != "ok"
        slow = lag >= lag_limit
        if struck:
            oauth += 1
        if slow:
            lagged += 1
        if struck or slow:
            alerts += 1
            if arr > top_arr:
                top_arr = arr
                top = account
    return {
        "accounts": len(rows),
        "alerts": alerts,
        "oauth_alerts": oauth,
        "lag_alerts": lagged,
        "top_account": top,
        "status": "ALERT" if alerts else "CLEAR",
    }


def _solve_consent(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    b2b_us = _flag(terms["b2b_us"])
    eligible = 0
    gdpr = 0
    casl = 0
    for lead, country, optin_text, double_text, optout_text in rows:
        if country not in ("EU", "UK", "CA", "US"):
            _fail("FIX: every lead country must be EU, UK, CA or US.")
        double = _flag(double_text)
        optout = _flag(optout_text)
        has_optin = optin_text != "-"
        if has_optin:
            _day(optin_text)
        if country == "US":
            ok = optout == 0 and (has_optin or b2b_us == 1)
        else:
            ok = has_optin and double == 1 and optout == 0
        if ok:
            eligible += 1
        elif country in ("EU", "UK"):
            gdpr += 1
        elif country == "CA":
            casl += 1
    blocked = len(rows) - eligible
    return {
        "leads": len(rows),
        "eligible": eligible,
        "blocked": blocked,
        "gdpr_blocked": gdpr,
        "casl_blocked": casl,
        "status": "CLEAR" if blocked == 0 else "GATE",
    }


def _solve_consign(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    split = _int_term(terms, "vendor_pct", 0)
    if split > 100:
        _fail("FIX: the vendor share cannot exceed one hundred percent.")
    net_total = 0
    closing_total = 0
    payout_total = 0
    top = "-"
    top_payout = -1
    short = False
    for sku, opening_text, sold_text, returned_text, unit_text in rows:
        opening = _int_text(opening_text, 0)
        sold = _int_text(sold_text, 0)
        returned = _int_text(returned_text, 0)
        unit = _int_text(unit_text, 0)
        net = sold - returned
        closing = opening - net
        if closing < 0:
            short = True
        payout = _cents(Decimal(net) * Decimal(unit) * Decimal(split) / Decimal(100))
        net_total += net
        closing_total += closing
        payout_total += payout
        if payout > top_payout:
            top_payout = payout
            top = sku
    return {
        "skus": len(rows),
        "net_units": net_total,
        "closing_units": closing_total,
        "payout_cents": payout_total,
        "top_sku": top,
        "status": "SHORT" if short else "BALANCED",
    }


def _solve_dedupe(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    if terms["survivor"] != "oldest":
        _fail("FIX: the survivor term must be oldest.")
    parent: dict[str, str] = {}

    def root(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: str, right: str) -> None:
        one, two = root(left), root(right)
        if one != two:
            parent[two] = one

    keys: dict[str, set[str]] = {}
    info: dict[str, tuple[str, int]] = {}
    for contact, email, linkedin, optout_text, created in rows:
        _flag(optout_text)
        parent[contact] = contact
        info[contact] = (created, _flag(optout_text))
        for raw in (email, linkedin):
            if raw == "-":
                continue
            folded = raw.lower()
            keys.setdefault(folded, set()).add(contact)
    for members in keys.values():
        ordered = sorted(members)
        for other in ordered[1:]:
            union(ordered[0], other)
    clusters: dict[str, list[str]] = {}
    for contact in parent:
        clusters.setdefault(root(contact), []).append(contact)
    optout_ids: list[str] = []
    for members in clusters.values():
        survivor = min(members, key=lambda item: (info[item][0], item))
        if any(info[item][1] == 1 for item in members):
            optout_ids.append(survivor)
    return {
        "contacts": len(rows),
        "clusters": len(clusters),
        "merged": len(rows) - len(clusters),
        "optout_ids": sorted(optout_ids),
        "status": "MERGED" if len(clusters) < len(rows) else "UNIQUE",
    }


def _solve_cpo(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    threshold = _int_term(terms, "alert_share_pct", 0)
    if threshold > 100:
        _fail("FIX: the alert share cannot exceed one hundred percent.")
    order_total = 0
    ticket_total = 0
    worst = "-"
    worst_rate = -1
    spike = False
    for week, orders_text, tickets_text in rows:
        orders = _int_text(orders_text, 1)
        tickets = _int_text(tickets_text, 0)
        order_total += orders
        ticket_total += tickets
        rate = _cents(Decimal(tickets) * Decimal(10000) / Decimal(orders))
        if rate > worst_rate:
            worst_rate = rate
            worst = week
        if ticket_total:
            share = Decimal(tickets) * Decimal(100) / Decimal(ticket_total)
            if share > Decimal(threshold):
                spike = True
    overall = _cents(Decimal(ticket_total) * Decimal(10000) / Decimal(order_total))
    return {
        "weeks": len(rows),
        "cpo_x10": overall,
        "worst_week": worst,
        "worst_cpo_x10": worst_rate,
        "alert": spike,
        "status": "SPIKE" if spike else "FLAT",
    }


def _solve_lint(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    words = _int_term(terms, "words", 0)
    low = _int_term(terms, "min_words", 0)
    high = _int_term(terms, "max_words", 0)
    if high < low:
        _fail("FIX: the word ceiling must not sit below the floor.")
    h2_total = 0
    h2_found = 0
    missing: list[str] = []
    for item, kind, label, present_text in rows:
        present = _flag(present_text)
        if kind not in ("H2", "ENT", "LINK"):
            _fail("FIX: every section kind must be H2, ENT or LINK.")
        if kind == "H2":
            h2_total += 1
            if present == 1:
                h2_found += 1
        if present == 0:
            missing.append(label)
    in_range = low <= words <= high
    return {
        "words": words,
        "in_range": in_range,
        "h2_found": h2_found,
        "h2_total": h2_total,
        "missing": missing,
        "status": "PASS" if in_range and not missing else "FAIL",
    }


def _solve_l10n(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    locale = terms["locale"]
    brand = terms["brand"]
    token_issues = 0
    link_issues = 0
    brand_issues = 0
    fail_keys: list[str] = []
    prefix = "/" + locale.lower() + "/"
    for key, source, target in rows:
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
        "strings": len(rows),
        "token_issues": token_issues,
        "link_issues": link_issues,
        "brand_issues": brand_issues,
        "fail_keys": fail_keys,
        "status": "PASS" if not fail_keys else "FAIL",
    }


def _solve_yoy(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    threshold = _int_term(terms, "decay_pct", 0)
    flagged = 0
    worst = "-"
    worst_value: Decimal | None = None
    for url, current_text, prior_text in rows:
        current = _int_text(current_text, 0)
        prior = _int_text(prior_text, 1)
        decay = (Decimal(current) - Decimal(prior)) * Decimal(100) / Decimal(prior)
        if decay < -Decimal(threshold):
            flagged += 1
        if worst_value is None or decay < worst_value:
            worst_value = decay
            worst = url
    text = _pct2_dec(worst_value) if worst_value is not None else "0.00"
    return {
        "urls": len(rows),
        "flagged": flagged,
        "worst_url": worst,
        "worst_pct": text,
        "status": "QUEUE" if flagged else "CLEAR",
    }


def _solve_slip(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    grace = _int_term(terms, "grace_days", 0)
    at_risk = 0
    arr_total = 0
    worst = "-"
    worst_arr = -1
    worst_late = 0
    for customer, contract_text, eta_text, arr_text in rows:
        contract = _day(contract_text)
        eta = _day(eta_text)
        arr = _int_text(arr_text, 0)
        late = (eta - contract).days - grace
        if late > 0:
            at_risk += 1
            arr_total += arr
            if arr > worst_arr:
                worst_arr = arr
                worst = customer
            if late > worst_late:
                worst_late = late
    return {
        "contracts": len(rows),
        "at_risk": at_risk,
        "arr_at_risk_cents": arr_total,
        "worst_customer": worst,
        "max_days_late": worst_late,
        "status": "SLIP" if at_risk else "ON_TRACK",
    }


def _solve_split(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    if terms["basis"] != "end_arr":
        _fail("FIX: the basis term must be end_arr.")
    contractions = 0
    churns = 0
    contraction = 0
    churn = 0
    expansion = 0
    net = 0
    start_total = 0
    end_total = 0
    for account, start_text, end_text in rows:
        start = _int_text(start_text, 0)
        end = _int_text(end_text, 0)
        net += end - start
        start_total += start
        end_total += end
        if end == 0 and start > 0:
            churns += 1
            churn += start
        elif end > start:
            expansion += end - start
        elif end < start:
            contractions += 1
            contraction += start - end
    if contractions and churns:
        status = "MIXED"
    elif contractions:
        status = "CONTRACTION"
    elif churns:
        status = "CHURN"
    else:
        status = "STABLE"
    return {
        "accounts": len(rows),
        "contractions": contractions,
        "churns": churns,
        "contraction_cents": contraction,
        "churn_cents": churn,
        "expansion_cents": expansion,
        "start_cents": start_total,
        "end_cents": end_total,
        "net_cents": net,
        "status": status,
    }


def _solve_coppa(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    us_age = _int_term(terms, "us_age", 1)
    eu_age = _int_term(terms, "eu_age", 1)
    minors = 0
    purged = 0
    consent_ok = 0
    for user, age_text, region, consent_text in rows:
        age = _int_text(age_text, 0)
        consent = _flag(consent_text)
        if region not in ("US", "EU", "UK"):
            _fail("FIX: every minor region must be US, EU or UK.")
        limit = us_age if region == "US" else eu_age
        if age < limit:
            minors += 1
            if consent == 1:
                consent_ok += 1
            else:
                purged += 1
    if purged:
        status = "PURGE"
    elif consent_ok:
        status = "CONSENT"
    else:
        status = "NONE"
    return {
        "users": len(rows),
        "minors": minors,
        "purged": purged,
        "consent_ok": consent_ok,
        "purge_log": purged > 0,
        "status": status,
    }


def _solve_coterm(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    parent_start = _day(terms["parent_start"])
    parent_end = _day(terms["parent_end"])
    expand = _day(terms["expand_date"])
    if parent_end < parent_start:
        _fail("FIX: the parent end date must not precede its start date.")
    if expand < parent_start or expand > parent_end:
        _fail("FIX: the expansion date must fall inside the parent term.")
    total_days = (parent_end - parent_start).days + 1
    remaining = (parent_end - expand).days + 1
    prorated = 0
    for module, annual_text in rows:
        annual = _int_text(annual_text, 0)
        prorated += _cents(Decimal(annual) * Decimal(remaining) / Decimal(total_days))
    return {
        "modules": len(rows),
        "days_total": total_days,
        "days_remaining": remaining,
        "prorated_cents": prorated,
        "renewal": parent_end.isoformat(),
        "status": "PRORATED",
    }


def _solve_cpi(meta: dict[str, str], terms: dict[str, str], rows: list[list[str]]) -> dict:
    cpi = _dec_text(terms["cpi_pct"])
    spread = _dec_text(terms["spread_pct"])
    cap = _dec_text(terms["cap_pct"])
    raw = cpi + spread
    uplift = raw if raw < cap else cap
    capped = raw > cap
    base_total = 0
    new_total = 0
    for contract, base_text in rows:
        base = _int_text(base_text, 0)
        base_total += base
        new_total += _cents(Decimal(base) * (Decimal(100) + uplift) / Decimal(100))
    return {
        "contracts": len(rows),
        "uplift_pct": _pct2_dec(uplift),
        "capped": capped,
        "base_cents": base_total,
        "new_cents": new_total,
        "increase_cents": new_total - base_total,
        "status": "UPLIFT",
    }


SOLVERS = {
    "cx-comm-clawback-90d-calc": _solve_clawback,
    "cx-comm-draw-balance-ledger": _solve_draw,
    "cx-comm-payroll-export-tie": _solve_payroll,
    "cx-commit-overage-trueup-sim": _solve_commit,
    "cx-community-thread-faq-draft": _solve_faq,
    "cx-comp-matrix-source-cite": _solve_matrix,
    "cx-comp-plan-curve-sim": _solve_curve,
    "cx-connector-oauth-sync-alert": _solve_oauth,
    "cx-consent-optin-jurisdiction": _solve_consent,
    "cx-consignment-sellthru-tieout": _solve_consign,
    "cx-contact-dedupe-optin-keep": _solve_dedupe,
    "cx-contact-rate-per-order": _solve_cpo,
    "cx-content-brief-entity-lint": _solve_lint,
    "cx-content-l10n-glossary-qa": _solve_l10n,
    "cx-content-yoy-decay-audit": _solve_yoy,
    "cx-contract-commit-slip-audit": _solve_slip,
    "cx-contraction-vs-churn-split": _solve_split,
    "cx-coppa-minor-purge-check": _solve_coppa,
    "cx-coterm-add-on-prorate-calc": _solve_coterm,
    "cx-cpi-renewal-uplift-calc": _solve_cpi,
}


def _build(task: str, found: dict[str, str]) -> dict:
    _check_signature(task, set(found))
    meta = _meta(found["meta"])
    terms = _terms(found["terms"], task)
    rows = _records(found[DATA_LABEL[task]], task)
    result = SOLVERS[task](meta, terms, rows)
    return {
        "task_id": task,
        "entity": meta["entity"],
        "as_of": meta["as_of"],
        "params": terms,
        "record_count": len(rows),
        "rows": [row[0] for row in rows],
        "result": result,
    }


def solve(card: dict) -> dict:
    task = card["task_id"]
    found = _parse_lines(card["lines"])
    return _build(task, found)


def render(raw: str) -> str:
    card_task, lines = _parse_card(raw)
    card = {"task_id": card_task, "lines": lines}
    report = solve(card)
    return json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render one commerce CX or CRM task card.")
    parser.add_argument("--input", required=True, help="Path to one JSON card")
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: the card file could not be read.")
        return 1
    try:
        print(render(raw))
        return 0
    except CardError as exc:
        print(str(exc))
        return 1
    except (ValueError, KeyError, IndexError, TypeError, ArithmeticError, AttributeError, RecursionError):
        print("FIX: the card could not be parsed as one complete task card.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
