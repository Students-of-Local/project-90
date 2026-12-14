#!/usr/bin/env python3
"""Deterministic solver for the cx-ai-eval-release-gate Project 90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of short KEY: value strings. Dispatches on task_id to twenty dedicated solvers
covering AI eval release gates, assistant outcome rates, token COGS, alpha NDA
audits, Amazon flat-file lint, settlement ties, advocate swag, bot filtering,
Stripe reconciliation, anchor diversity, commission true-up, annual discount
NPV, identity stitching, deprecated API callers, sunset outreach, OpenAPI
diff classification, RFC 8594 headers, marketplace listing QA, appliance plug
maps, and ASC 606 proration. Money and ratio math uses Decimal with
ROUND_HALF_UP. Prints one compact JSON card with task_id and answer lines.
"""
from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "cx-ai-eval-release-gate",
    "cx-ai-fallback-handoff-rate",
    "cx-ai-feat-cogs-per-user",
    "cx-alpha-cohort-nda-audit",
    "cx-amazon-flatfile-byte-lint",
    "cx-amazon-settlement-cent-tie",
    "cx-ambassador-points-swag-tie",
    "cx-analytics-bot-spam-filter",
    "cx-analytics-stripe-rev-tie",
    "cx-anchor-text-diversity-qa",
    "cx-annual-comm-trueup-calc",
    "cx-annual-discount-wacc-eval",
    "cx-anon-auth-id-stitch-qa",
    "cx-api-dep-top-caller-audit",
    "cx-api-deprecation-outreach",
    "cx-api-diff-breaking-class",
    "cx-api-sunset-rfc8594-lint",
    "cx-app-listing-store-spec-qa",
    "cx-appliance-plug-volt-map",
    "cx-arr-vs-asc606-revrec-tie",
)

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
SKIP_LABELS = {"task", "task id", "task_id"}

SPAM_DOMAINS = {"semrush.net", "darodar.com", "buttons-for-website.com"}
DC_ASNS = {16509, 14618, 8075}
BOT_UAS = {"headless", "bot", "crawler"}
BREAKING_KINDS = {"removed_path", "type_change", "new_required", "enum_shrink"}
NONBREAKING_KINDS = {"new_path", "new_optional", "doc_only"}
BAD_CLAIMS = {"best", "number1", "free", "cheapest"}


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
        raise CardError(f"the card needs exactly one {label} line")
    return found[0]


def _scan(pairs: list[tuple[str, str]], prefix: str) -> list[tuple[str, str]]:
    want = _norm(prefix)
    rows: list[tuple[str, str]] = []
    for name, value in pairs:
        parts = name.strip().split(None, 1)
        if not parts or _norm(parts[0]) != want:
            continue
        if len(parts) < 2 or not parts[1].strip():
            raise CardError(f"every {prefix} row needs an id")
        rows.append((parts[1].strip(), value))
    return rows


def _fields(text: str) -> dict[str, str]:
    tokens = text.split()
    if len(tokens) % 2:
        raise CardError("a row must hold key value pairs")
    out: dict[str, str] = {}
    for index in range(0, len(tokens), 2):
        out[tokens[index].lower()] = tokens[index + 1]
    return out


def _groups(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in text.split(";"):
        parts = chunk.strip().split(None, 1)
        if not parts:
            continue
        out[parts[0].lower()] = parts[1].strip() if len(parts) > 1 else ""
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row is missing its {key} value")


def _header(pairs: list[tuple[str, str]]) -> tuple[str, str, int]:
    entity = _one(pairs, "Entity")
    as_of = _one(pairs, "As of")
    records = _int(_one(pairs, "Records"), "Records")
    if records < 1:
        raise CardError("Records must be at least 1")
    return entity, as_of, records


def _base(entity: str, as_of: str, records: int) -> list[tuple[str, str]]:
    return [("entity", entity), ("as_of", as_of), ("records", str(records))]


def _solve_ai_eval_release_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    limit = _int(_one(pairs, "Limit ms"), "Limit ms")
    cases: list[tuple[str, str, str, int]] = []
    for name, value in _scan(pairs, "Case"):
        fields = _fields(value)
        _need(fields, ("base", "cand", "ms"))
        base = fields["base"].upper()
        cand = fields["cand"].upper()
        if base not in {"PASS", "FAIL"} or cand not in {"PASS", "FAIL"}:
            raise CardError("base and cand must be PASS or FAIL")
        cases.append((name, base, cand, _int(fields["ms"], "ms")))
    if len(cases) != records:
        raise CardError("Records must equal the number of Case rows")
    regressions = sum(1 for row in cases if row[1] == "PASS" and row[2] == "FAIL")
    fixes = sum(1 for row in cases if row[1] == "FAIL" and row[2] == "PASS")
    latencies = sorted(row[3] for row in cases)
    rank = (95 * len(latencies) + 99) // 100
    p95 = latencies[rank - 1]
    worst = max(cases, key=lambda row: row[3])[0]
    gate = "PASS" if regressions == 0 and p95 <= limit else "FAIL"
    return _base(entity, as_of, records) + [
        ("regressions", str(regressions)),
        ("fixes", str(fixes)),
        ("p95_ms", str(p95)),
        ("worst_case", worst),
        ("gate", gate),
    ]


def _solve_ai_fallback_handoff_rate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    agent = _one(pairs, "Agent")
    fields = _fields(_one(pairs, "Outcome"))
    _need(fields, ("resolved", "abstain", "error", "escalated"))
    counts = {key: _int(fields[key], key) for key in ("resolved", "abstain", "error", "escalated")}
    total = sum(counts.values())
    if records != len(counts):
        raise CardError("Records must equal the four outcome buckets")
    if total <= 0:
        raise CardError("Outcome counts must sum above zero")
    latencies = sorted(_int(token, "latency") for token in _one(pairs, "Latency ms").split())
    if not latencies:
        raise CardError("Latency ms needs at least one value")
    p50 = latencies[(50 * len(latencies) + 99) // 100 - 1]
    p90 = latencies[(90 * len(latencies) + 99) // 100 - 1]
    resolved_pct = Decimal(counts["resolved"]) * 100 / Decimal(total)
    escalated_pct = Decimal(counts["escalated"]) * 100 / Decimal(total)
    return _base(entity, as_of, records) + [
        ("agent", agent),
        ("resolved_pct", _s(resolved_pct, 2)),
        ("escalated_pct", _s(escalated_pct, 2)),
        ("p50_ms", str(p50)),
        ("p90_ms", str(p90)),
    ]


def _solve_ai_feat_cogs_per_user(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    pricing = [_int(token, "pricing") for token in _one(pairs, "Pricing cents").split()]
    if len(pricing) != 3:
        raise CardError("Pricing cents needs input, output and cached rates")
    rates = {"in_k": pricing[0], "out_k": pricing[1], "cache_k": pricing[2]}
    plans: list[tuple[str, int, int, int, Decimal]] = []
    for name, value in _scan(pairs, "Plan"):
        fields = _fields(value)
        _need(fields, ("maus", "in_k", "out_k", "cache_k", "rev_cents"))
        maus = _int(fields["maus"], "maus")
        if maus <= 0:
            raise CardError("maus must be above zero")
        cost = (
            _int(fields["in_k"], "in_k") * rates["in_k"]
            + _int(fields["out_k"], "out_k") * rates["out_k"]
            + _int(fields["cache_k"], "cache_k") * rates["cache_k"]
        )
        revenue = _int(fields["rev_cents"], "rev_cents")
        if revenue <= 0:
            raise CardError("rev_cents must be above zero")
        margin = (Decimal(revenue - cost) * 100 / Decimal(revenue))
        plans.append((name, maus, cost, revenue, margin))
    if len(plans) != records:
        raise CardError("Records must equal the number of Plan rows")
    total_cost = sum(plan[2] for plan in plans)
    total_maus = sum(plan[1] for plan in plans)
    total_rev = sum(plan[3] for plan in plans)
    cogs_per_mau = Decimal(total_cost) / Decimal(total_maus)
    blended = Decimal(total_rev - total_cost) * 100 / Decimal(total_rev)
    worst = min(plans, key=lambda plan: plan[4])
    return _base(entity, as_of, records) + [
        ("cogs_cents", str(total_cost)),
        ("cogs_per_mau_cents", _s(cogs_per_mau, 2)),
        ("blended_margin_pct", _s(blended, 2)),
        ("worst_plan", worst[0]),
        ("worst_margin_pct", _s(worst[4], 2)),
    ]


def _solve_alpha_cohort_nda_audit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rows: list[tuple[str, bool, bool, bool, bool]] = []
    for name, value in _scan(pairs, "Workspace"):
        fields = _fields(value)
        _need(fields, ("flag", "addendum", "telemetry", "sponsor"))
        flags = []
        for key in ("flag", "addendum", "telemetry", "sponsor"):
            word = fields[key].lower()
            if word not in {"yes", "no"}:
                raise CardError(f"{key} must be yes or no")
            flags.append(word == "yes")
        rows.append((name, flags[0], flags[1], flags[2], flags[3]))
    if len(rows) != records:
        raise CardError("Records must equal the number of Workspace rows")
    flagged = sum(1 for row in rows if row[1])
    compliant = sum(1 for row in rows if row[1] and row[2] and row[3] and row[4])
    breaches = flagged - compliant
    verdict = "HOLD" if breaches else "SHIP"
    return _base(entity, as_of, records) + [
        ("flagged", str(flagged)),
        ("compliant", str(compliant)),
        ("breaches", str(breaches)),
        ("lead_workspace", rows[0][0]),
        ("verdict", verdict),
    ]


def _solve_amazon_flatfile_byte_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rows: list[str] = []
    keyword_fails = 0
    bullet_fails = 0
    browse_fails = 0
    theme_fails = 0
    for name, value in _scan(pairs, "SKU"):
        groups = _groups(value)
        _need(groups, ("keywords", "bullets", "browse", "theme"))
        keyword_fails += 1 if _int(groups["keywords"], "keywords") > 249 else 0
        bullet_fails += sum(1 for token in groups["bullets"].split() if _int(token, "bullet") > 500)
        browse_fails += 0 if groups["browse"].isdigit() else 1
        theme_fails += 0 if groups["theme"].lower() in {"parent", "child"} else 1
        rows.append(name)
    if len(rows) != records:
        raise CardError("Records must equal the number of SKU rows")
    verdict = "FAIL" if keyword_fails + bullet_fails + browse_fails + theme_fails else "PASS"
    return _base(entity, as_of, records) + [
        ("keyword_fails", str(keyword_fails)),
        ("bullet_fails", str(bullet_fails)),
        ("browse_fails", str(browse_fails)),
        ("theme_fails", str(theme_fails)),
        ("verdict", verdict),
        ("lead_sku", rows[0]),
    ]


def _solve_amazon_settlement_cent_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    deposit = _int(_one(pairs, "Deposit cents"), "Deposit cents")
    rows: list[tuple[str, str, int]] = []
    for name, value in _scan(pairs, "Line"):
        tokens = value.split()
        if len(tokens) != 2:
            raise CardError("every Line row needs a category and cents")
        rows.append((name, tokens[0].lower(), _int(tokens[1], "line cents")))
    if len(rows) != records:
        raise CardError("Records must equal the number of Line rows")
    computed = sum(row[2] for row in rows)
    diff = computed - deposit
    verdict = "TIE" if diff == 0 else "BREAK"
    return _base(entity, as_of, records) + [
        ("computed_cents", str(computed)),
        ("deposit_cents", str(deposit)),
        ("diff_cents", str(diff)),
        ("verdict", verdict),
        ("lead_line", rows[0][0]),
    ]


def _solve_ambassador_points_swag_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rules = _fields(_one(pairs, "Rules"))
    _need(rules, ("talk", "post", "answer", "bronze", "silver", "gold", "stock"))
    weights = {key: _int(rules[key], key) for key in ("talk", "post", "answer")}
    tiers = {key: _int(rules[key], key) for key in ("bronze", "silver", "gold")}
    stock = _int(rules["stock"], "stock")
    advocates: list[tuple[str, int]] = []
    for name, value in _scan(pairs, "Advocate"):
        fields = _fields(value)
        _need(fields, ("talks", "posts", "answers"))
        points = (
            _int(fields["talks"], "talks") * weights["talk"]
            + _int(fields["posts"], "posts") * weights["post"]
            + _int(fields["answers"], "answers") * weights["answer"]
        )
        advocates.append((name, points))
    if len(advocates) != records:
        raise CardError("Records must equal the number of Advocate rows")
    gold_count = sum(1 for row in advocates if row[1] >= tiers["gold"])
    silver_count = sum(1 for row in advocates if tiers["silver"] <= row[1] < tiers["gold"])
    needed = gold_count * 2 + silver_count
    if needed == stock:
        verdict = "TIE"
    elif needed > stock:
        verdict = "SHORT"
    else:
        verdict = "OVER"
    return _base(entity, as_of, records) + [
        ("points_total", str(sum(row[1] for row in advocates))),
        ("gold_count", str(gold_count)),
        ("silver_count", str(silver_count)),
        ("swag_needed", str(needed)),
        ("stock", str(stock)),
        ("verdict", verdict),
        ("lead_advocate", advocates[0][0]),
    ]


def _solve_analytics_bot_spam_filter(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rows: list[tuple[str, bool, bool]] = []
    for name, value in _scan(pairs, "Session"):
        fields = _fields(value)
        _need(fields, ("ref", "asn", "ua", "conv"))
        conv = fields["conv"].lower()
        if conv not in {"yes", "no"}:
            raise CardError("conv must be yes or no")
        spam = (
            fields["ref"].lower() in SPAM_DOMAINS
            or _int(fields["asn"], "asn") in DC_ASNS
            or fields["ua"].lower() in BOT_UAS
        )
        rows.append((name, spam, conv == "yes"))
    if len(rows) != records:
        raise CardError("Records must equal the number of Session rows")
    spam_sessions = sum(1 for row in rows if row[1])
    clean = [row for row in rows if not row[1]]
    clean_conversions = sum(1 for row in clean if row[2])
    cvr = Decimal(clean_conversions) * 100 / Decimal(len(clean)) if clean else Decimal(0)
    return _base(entity, as_of, records) + [
        ("spam_sessions", str(spam_sessions)),
        ("clean_sessions", str(len(clean))),
        ("clean_conversions", str(clean_conversions)),
        ("cvr_pct", _s(cvr, 2)),
        ("lead_session", rows[0][0]),
    ]


def _solve_analytics_stripe_rev_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rows: list[tuple[str, int, int]] = []
    for name, value in _scan(pairs, "Event"):
        fields = _fields(value)
        _need(fields, ("analytics", "stripe"))
        rows.append((name, _int(fields["analytics"], "analytics"), _int(fields["stripe"], "stripe")))
    if len(rows) != records:
        raise CardError("Records must equal the number of Event rows")
    analytics = sum(row[1] for row in rows)
    stripe = sum(row[2] for row in rows)
    missed = sum(row[2] for row in rows if row[1] == 0)
    dup = sum(row[1] for row in rows if row[2] == 0)
    verdict = "TIE" if analytics - stripe == 0 else "DELTA"
    return _base(entity, as_of, records) + [
        ("analytics_cents", str(analytics)),
        ("stripe_cents", str(stripe)),
        ("missed_cents", str(missed)),
        ("dup_cents", str(dup)),
        ("verdict", verdict),
        ("lead_event", rows[0][0]),
    ]


def _solve_anchor_text_diversity_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    target = _one(pairs, "Target")
    rows: list[tuple[str, int]] = []
    for name, value in _scan(pairs, "Anchor"):
        tokens = value.split()
        if len(tokens) != 2:
            raise CardError("every Anchor row needs a kind and a count")
        rows.append((tokens[0].lower(), _int(tokens[1], "anchor count")))
    if len(rows) != records:
        raise CardError("Records must equal the number of Anchor rows")
    total = sum(row[1] for row in rows)
    if total <= 0:
        raise CardError("anchor counts must sum above zero")
    exact = sum(count for kind, count in rows if kind == "exact")
    generic = sum(count for kind, count in rows if kind == "generic")
    exact_pct = Decimal(exact) * 100 / Decimal(total)
    generic_pct = Decimal(generic) * 100 / Decimal(total)
    verdict = "FLAG" if exact_pct > 40 else "OK"
    return _base(entity, as_of, records) + [
        ("total_anchors", str(total)),
        ("exact_pct", _s(exact_pct, 2)),
        ("generic_pct", _s(generic_pct, 2)),
        ("target", target),
        ("verdict", verdict),
    ]


def _solve_annual_comm_trueup_calc(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    quota = _int(_one(pairs, "Quota cents"), "Quota cents")
    rate = _dec(_one(pairs, "Rate pct"), "Rate pct")
    paid = _int(_one(pairs, "Paid cents"), "Paid cents")
    reps: list[tuple[str, int]] = []
    for name, value in _scan(pairs, "Rep"):
        fields = _fields(value)
        _need(fields, ("q1", "q2", "q3", "q4"))
        attainment = sum(_int(fields[key], key) for key in ("q1", "q2", "q3", "q4"))
        reps.append((name, attainment))
    if len(reps) != records:
        raise CardError("Records must equal the number of Rep rows")
    attainment = sum(row[1] for row in reps)
    if quota <= 0:
        raise CardError("Quota cents must be above zero")
    payout = _q(Decimal(attainment) * rate / 100, 0)
    payout_cents = int(payout)
    trueup = payout_cents - paid
    if trueup > 0:
        verdict = "OWED"
    elif trueup < 0:
        verdict = "OVERPAID"
    else:
        verdict = "EVEN"
    return _base(entity, as_of, records) + [
        ("attainment_cents", str(attainment)),
        ("payout_cents", str(payout_cents)),
        ("paid_cents", str(paid)),
        ("trueup_cents", str(trueup)),
        ("verdict", verdict),
        ("rep", reps[0][0]),
    ]


def _solve_annual_discount_wacc_eval(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    params = _fields(_one(pairs, "Params"))
    _need(params, ("monthly", "churn", "wacc"))
    monthly = _dec(params["monthly"], "monthly")
    churn = _dec(params["churn"], "churn") / 100
    wacc = _dec(params["wacc"], "wacc") / 100 / 12
    if monthly <= 0:
        raise CardError("monthly must be above zero")
    factor = (1 - churn) / (1 + wacc)
    npv = Decimal(0)
    for month in range(12):
        npv += monthly * (factor ** month)
    npv_cents = int(_q(npv, 0))
    annual: dict[str, int] = {}
    for name, value in _scan(pairs, "Discount"):
        fields = _fields(value)
        _need(fields, ("annual",))
        annual[name.upper()] = _int(fields["annual"], "annual")
    if len(annual) != records or set(annual) != {"D10", "D20", "D30"}:
        raise CardError("the card needs D10, D20 and D30 Discount rows")
    gaps = {tier: annual[tier] - npv_cents for tier in ("D10", "D20", "D30")}
    flagged = sum(1 for gap in gaps.values() if gap < 0)
    worst = min(gaps, key=lambda tier: gaps[tier])
    return _base(entity, as_of, records) + [
        ("npv_cents", str(npv_cents)),
        ("gap_d10_cents", str(gaps["D10"])),
        ("gap_d20_cents", str(gaps["D20"])),
        ("gap_d30_cents", str(gaps["D30"])),
        ("flagged", str(flagged)),
        ("worst_tier", worst),
    ]


def _solve_anon_auth_id_stitch_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    mapping: dict[str, list[str]] = {}
    order: list[str] = []
    count = 0
    for name, value in _scan(pairs, "Alias"):
        fields = _fields(value)
        _need(fields, ("user",))
        if name not in mapping:
            mapping[name] = []
            order.append(name)
        if fields["user"] not in mapping[name]:
            mapping[name].append(fields["user"])
        count += 1
    if count != records:
        raise CardError("Records must equal the number of Alias rows")
    collisions = sum(1 for users in mapping.values() if len(users) > 2)
    worst = max(order, key=lambda name: len(mapping[name]))
    verdict = "HOLD" if collisions else "CLEAN"
    return _base(entity, as_of, records) + [
        ("anon_ids", str(len(mapping))),
        ("collisions", str(collisions)),
        ("worst_anon", worst),
        ("verdict", verdict),
    ]


def _solve_api_dep_top_caller_audit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    counts: dict[str, int] = {}
    emails: dict[str, str] = {}
    count = 0
    for name, value in _scan(pairs, "Call"):
        tokens = value.split()
        if len(tokens) != 3:
            raise CardError("every Call row needs a path, a count and an email")
        tenant = name
        counts[tenant] = counts.get(tenant, 0) + _int(tokens[1], "call count")
        if tenant not in emails:
            emails[tenant] = tokens[2]
        count += 1
    if count != records:
        raise CardError("Records must equal the number of Call rows")
    ranking = sorted(counts, key=lambda tenant: (-counts[tenant], tenant))
    top = ranking[0]
    return _base(entity, as_of, records) + [
        ("tenants", str(len(counts))),
        ("total_calls", str(sum(counts.values()))),
        ("top_tenant", top),
        ("top_calls", str(counts[top])),
        ("top_contact", emails[top]),
        ("ranking", " ".join(ranking)),
    ]


def _solve_api_deprecation_outreach(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    cutoff = _date(_one(pairs, "Cutoff"), "Cutoff")
    today = _date(as_of, "As of")
    rows: list[tuple[str, int, bool, datetime.date]] = []
    for name, value in _scan(pairs, "Tenant"):
        fields = _fields(value)
        _need(fields, ("calls", "email", "outreach", "due"))
        outreach = fields["outreach"].lower()
        if outreach not in {"sent", "none"}:
            raise CardError("outreach must be sent or none")
        rows.append((name, _int(fields["calls"], "calls"), outreach == "sent", _date(fields["due"], "due")))
    if len(rows) != records:
        raise CardError("Records must equal the number of Tenant rows")
    if cutoff < today:
        raise CardError("Cutoff must not precede As of")
    overdue = sum(1 for row in rows if row[3] < today)
    top = max(rows, key=lambda row: row[1])
    verdict = "HOLD" if overdue else "CLEAR"
    return _base(entity, as_of, records) + [
        ("calls_total", str(sum(row[1] for row in rows))),
        ("contacted", str(sum(1 for row in rows if row[2]))),
        ("overdue", str(overdue)),
        ("top_tenant", top[0]),
        ("verdict", verdict),
    ]


def _solve_api_diff_breaking_class(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    changes: list[tuple[str, str]] = []
    for name, value in _scan(pairs, "Change"):
        tokens = value.split()
        if not tokens:
            raise CardError("every Change row needs a kind")
        kind = tokens[0].lower()
        if kind not in BREAKING_KINDS | NONBREAKING_KINDS:
            raise CardError("a Change kind is not a supported diff kind")
        changes.append((name, kind))
    if len(changes) != records:
        raise CardError("Records must equal the number of Change rows")
    breaking = [name for name, kind in changes if kind in BREAKING_KINDS]
    verdict = "BLOCK" if breaking else "ALLOW"
    return _base(entity, as_of, records) + [
        ("breaking", str(len(breaking))),
        ("non_breaking", str(len(changes) - len(breaking))),
        ("breaking_ids", " ".join(breaking) if breaking else "NONE"),
        ("verdict", verdict),
        ("lead_change", changes[0][0]),
    ]


def _solve_api_sunset_rfc8594_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    today = _date(as_of, "As of")
    routes: list[tuple[str, int]] = []
    for name, value in _scan(pairs, "Route"):
        fields = _fields(value)
        _need(fields, ("path", "deprecation", "sunset", "link", "rel"))
        fails = 0
        try:
            _date(fields["deprecation"], "deprecation")
        except CardError:
            fails += 1
        sunset = _date(fields["sunset"], "sunset")
        if (sunset - today).days < 90:
            fails += 1
        if fields["link"].lower() != "sunset" or fields["rel"].lower() != "sunset":
            fails += 1
        routes.append((fields["path"], fails))
    if len(routes) != records:
        raise CardError("Records must equal the number of Route rows")
    fail_count = sum(row[1] for row in routes)
    verdict = "PASS" if fail_count == 0 else "FAIL"
    return _base(entity, as_of, records) + [
        ("fail_count", str(fail_count)),
        ("verdict", verdict),
        ("lead_route", routes[0][0]),
    ]


def _solve_app_listing_store_spec_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    listings = _scan(pairs, "Listing")
    if len(listings) != records:
        raise CardError("Records must equal the number of Listing rows")
    failed: list[str] = []
    for _, value in listings:
        fields = _fields(value)
        _need(fields, ("title", "tagline", "privacy", "support", "claim"))
        if _int(fields["title"], "title") > 50:
            failed.append("title")
        if _int(fields["tagline"], "tagline") > 80:
            failed.append("tagline")
        if not fields["privacy"].lower().startswith("https://"):
            failed.append("privacy")
        if "@" not in fields["support"] or "." not in fields["support"]:
            failed.append("support")
        claim = fields["claim"].lower().replace("#", "number")
        if claim in BAD_CLAIMS:
            failed.append("claim")
    verdict = "PASS" if not failed else "FAIL"
    return _base(entity, as_of, records) + [
        ("failed_fields", " ".join(failed) if failed else "NONE"),
        ("verdict", verdict),
        ("lead_listing", listings[0][0]),
    ]


def _solve_appliance_plug_volt_map(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    rows: list[tuple[str, bool]] = []
    for name, value in _scan(pairs, "SKU"):
        fields = _fields(value)
        _need(fields, ("volts", "hz", "plug", "market"))
        volts = _int(fields["volts"], "volts")
        hz = _int(fields["hz"], "hz")
        plug = fields["plug"]
        market = fields["market"].upper()
        if market == "US":
            ok = 100 <= volts <= 120 and hz == 60 and plug.upper().startswith("NEMA")
        elif market == "DE":
            ok = 220 <= volts <= 240 and hz == 50 and plug.lower() == "schuko"
        elif market == "UK":
            ok = 220 <= volts <= 240 and hz == 50 and plug.upper().startswith("BS1363")
        else:
            raise CardError("market must be US, DE or UK")
        rows.append((name, ok))
    if len(rows) != records:
        raise CardError("Records must equal the number of SKU rows")
    eligible = sum(1 for row in rows if row[1])
    verdict = "SHIP" if eligible == len(rows) else "PULL"
    return _base(entity, as_of, records) + [
        ("eligible", str(eligible)),
        ("ineligible", str(len(rows) - eligible)),
        ("verdict", verdict),
        ("lead_sku", rows[0][0]),
    ]


def _solve_arr_vs_asc606_revrec_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, as_of, records = _header(pairs)
    month_text = _one(pairs, "Month")
    try:
        year_text, month_number = month_text.split("-")
        year = int(year_text)
        month = int(month_number)
    except ValueError as exc:
        raise CardError("Month must look like YYYY-MM") from exc
    first = datetime.date(year, month, 1)
    last = datetime.date(year, month, calendar.monthrange(year, month)[1])
    crm = _int(_one(pairs, "Crm cents"), "Crm cents")
    rows: list[tuple[str, int]] = []
    for name, value in _scan(pairs, "Contract"):
        fields = _fields(value)
        _need(fields, ("tcv", "start", "end"))
        tcv = _int(fields["tcv"], "tcv")
        start = _date(fields["start"], "start")
        end = _date(fields["end"], "end")
        if end < start or tcv <= 0:
            raise CardError("a Contract needs tcv above zero and end on or after start")
        total_days = (end - start).days + 1
        active_start = max(start, first)
        active_end = min(end, last)
        active_days = (active_end - active_start).days + 1 if active_end >= active_start else 0
        recognized = Decimal(tcv) * Decimal(active_days) / Decimal(total_days)
        rows.append((name, int(_q(recognized, 0))))
    if len(rows) != records:
        raise CardError("Records must equal the number of Contract rows")
    recognized_cents = sum(row[1] for row in rows)
    variance = recognized_cents - crm
    verdict = "TIE" if variance == 0 else "DELTA"
    return _base(entity, as_of, records) + [
        ("recognized_cents", str(recognized_cents)),
        ("crm_cents", str(crm)),
        ("variance_cents", str(variance)),
        ("verdict", verdict),
        ("lead_contract", rows[0][0]),
    ]


SOLVERS = {
    "cx-ai-eval-release-gate": _solve_ai_eval_release_gate,
    "cx-ai-fallback-handoff-rate": _solve_ai_fallback_handoff_rate,
    "cx-ai-feat-cogs-per-user": _solve_ai_feat_cogs_per_user,
    "cx-alpha-cohort-nda-audit": _solve_alpha_cohort_nda_audit,
    "cx-amazon-flatfile-byte-lint": _solve_amazon_flatfile_byte_lint,
    "cx-amazon-settlement-cent-tie": _solve_amazon_settlement_cent_tie,
    "cx-ambassador-points-swag-tie": _solve_ambassador_points_swag_tie,
    "cx-analytics-bot-spam-filter": _solve_analytics_bot_spam_filter,
    "cx-analytics-stripe-rev-tie": _solve_analytics_stripe_rev_tie,
    "cx-anchor-text-diversity-qa": _solve_anchor_text_diversity_qa,
    "cx-annual-comm-trueup-calc": _solve_annual_comm_trueup_calc,
    "cx-annual-discount-wacc-eval": _solve_annual_discount_wacc_eval,
    "cx-anon-auth-id-stitch-qa": _solve_anon_auth_id_stitch_qa,
    "cx-api-dep-top-caller-audit": _solve_api_dep_top_caller_audit,
    "cx-api-deprecation-outreach": _solve_api_deprecation_outreach,
    "cx-api-diff-breaking-class": _solve_api_diff_breaking_class,
    "cx-api-sunset-rfc8594-lint": _solve_api_sunset_rfc8594_lint,
    "cx-app-listing-store-spec-qa": _solve_app_listing_store_spec_qa,
    "cx-appliance-plug-volt-map": _solve_appliance_plug_volt_map,
    "cx-arr-vs-asc606-revrec-tie": _solve_arr_vs_asc606_revrec_tie,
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
    answer = SOLVERS[task_id](pairs)
    lines = [f"{label}: {value}" for label, value in answer]
    return json.dumps({"task_id": task_id, "lines": lines}, ensure_ascii=True, separators=(",", ":"))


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
        print(f"FIX: {exc}. Output one JSON card with task_id and a lines array.")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one JSON card with task_id and a lines array.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
