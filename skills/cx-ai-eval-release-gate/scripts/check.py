#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-ai-eval-release-gate skill.

Layer 1 (runtime) reads the case card and the candidate card, recomputes every
answer row from the card alone and proves each row matches. It also grounds the
entity, the date, the record count and every record identifier in the card text
with rule-only FIX lines. Layer 2 (grade) runs Layer 1, requires the card task_id
to match the expected card and dispatches on task_id to twenty task-specific
grading functions.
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


def _want_ai_eval_release_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_ai_fallback_handoff_rate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_ai_feat_cogs_per_user(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_alpha_cohort_nda_audit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_amazon_flatfile_byte_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_amazon_settlement_cent_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_ambassador_points_swag_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_analytics_bot_spam_filter(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_analytics_stripe_rev_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_anchor_text_diversity_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_annual_comm_trueup_calc(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_annual_discount_wacc_eval(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_anon_auth_id_stitch_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_api_dep_top_caller_audit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_api_deprecation_outreach(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_api_diff_breaking_class(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_api_sunset_rfc8594_lint(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_app_listing_store_spec_qa(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_appliance_plug_volt_map(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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


def _want_arr_vs_asc606_revrec_tie(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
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



WANTS = {
    "cx-ai-eval-release-gate": _want_ai_eval_release_gate,
    "cx-ai-fallback-handoff-rate": _want_ai_fallback_handoff_rate,
    "cx-ai-feat-cogs-per-user": _want_ai_feat_cogs_per_user,
    "cx-alpha-cohort-nda-audit": _want_alpha_cohort_nda_audit,
    "cx-amazon-flatfile-byte-lint": _want_amazon_flatfile_byte_lint,
    "cx-amazon-settlement-cent-tie": _want_amazon_settlement_cent_tie,
    "cx-ambassador-points-swag-tie": _want_ambassador_points_swag_tie,
    "cx-analytics-bot-spam-filter": _want_analytics_bot_spam_filter,
    "cx-analytics-stripe-rev-tie": _want_analytics_stripe_rev_tie,
    "cx-anchor-text-diversity-qa": _want_anchor_text_diversity_qa,
    "cx-annual-comm-trueup-calc": _want_annual_comm_trueup_calc,
    "cx-annual-discount-wacc-eval": _want_annual_discount_wacc_eval,
    "cx-anon-auth-id-stitch-qa": _want_anon_auth_id_stitch_qa,
    "cx-api-dep-top-caller-audit": _want_api_dep_top_caller_audit,
    "cx-api-deprecation-outreach": _want_api_deprecation_outreach,
    "cx-api-diff-breaking-class": _want_api_diff_breaking_class,
    "cx-api-sunset-rfc8594-lint": _want_api_sunset_rfc8594_lint,
    "cx-app-listing-store-spec-qa": _want_app_listing_store_spec_qa,
    "cx-appliance-plug-volt-map": _want_appliance_plug_volt_map,
    "cx-arr-vs-asc606-revrec-tie": _want_arr_vs_asc606_revrec_tie,
}

TOP_KEYS = {"task_id", "lines"}
TOKEN_LABELS = {"ranking", "breaking_ids", "failed_fields"}
GROUND_IDS = {
    "cx-ai-eval-release-gate": ("worst_case",),
    "cx-ai-fallback-handoff-rate": ("agent",),
    "cx-ai-feat-cogs-per-user": ("worst_plan",),
    "cx-alpha-cohort-nda-audit": ("lead_workspace",),
    "cx-amazon-flatfile-byte-lint": ("lead_sku",),
    "cx-amazon-settlement-cent-tie": ("lead_line",),
    "cx-ambassador-points-swag-tie": ("lead_advocate",),
    "cx-analytics-bot-spam-filter": ("lead_session",),
    "cx-analytics-stripe-rev-tie": ("lead_event",),
    "cx-anchor-text-diversity-qa": ("target",),
    "cx-annual-comm-trueup-calc": ("rep",),
    "cx-annual-discount-wacc-eval": ("worst_tier",),
    "cx-anon-auth-id-stitch-qa": ("worst_anon",),
    "cx-api-dep-top-caller-audit": ("top_tenant", "ranking"),
    "cx-api-deprecation-outreach": ("top_tenant",),
    "cx-api-diff-breaking-class": ("lead_change", "breaking_ids"),
    "cx-api-sunset-rfc8594-lint": ("lead_route",),
    "cx-app-listing-store-spec-qa": ("lead_listing",),
    "cx-appliance-plug-volt-map": ("lead_sku",),
    "cx-arr-vs-asc606-revrec-tie": ("lead_contract",),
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
        return None, ["FIX: Output must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly two keys: task_id and lines."]
    task_id = data["task_id"]
    raw_lines = data["lines"]
    if not isinstance(task_id, str) or task_id not in WANTS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 10:
        return None, ["FIX: lines must be an array of 2 to 10 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}."]
    return _Card(task_id, pairs, "\n".join(raw_lines)), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The input card is missing."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: The input card is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The input card must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: The input card must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in WANTS:
        return None, ["FIX: The input card task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The input card is invalid: {exc}."]
    return _Card(task_id, pairs, text), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _same(want: str, got: str) -> bool:
    try:
        return Decimal(want) == Decimal(got)
    except InvalidOperation:
        return want.strip().casefold() == got.strip().casefold()


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(want):
        return [f"FIX: lines must hold {len(want)} rows for this task, not {len(got.pairs)}."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif not _same(value, got_value):
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str) -> list[str]:
    fixes: list[str] = []
    wanted = {"entity", "as_of", "records"} | set(GROUND_IDS[task_id])
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key not in wanted:
            continue
        tokens = value.split() if key in TOKEN_LABELS else [value]
        for token in tokens:
            if not token or token.upper() == "NONE":
                continue
            if token not in source.text:
                fixes.append(f"FIX: lines[{index}] must copy the {key} from the input card verbatim.")
                break
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the input card task_id."]
    try:
        want = WANTS[source.task_id](source.pairs)
    except CardError as exc:
        return [f"FIX: The input card is invalid: {exc}."]
    fixes = _ground(source, card, source.task_id)
    if fixes:
        return fixes
    return _diff_rows(want, card)


GRADE_FIELDS = {
    "cx-ai-eval-release-gate": ("entity", "as_of", "records", "regressions", "fixes", "p95_ms", "worst_case", "gate"),
    "cx-ai-fallback-handoff-rate": ("entity", "as_of", "records", "agent", "resolved_pct", "escalated_pct", "p50_ms", "p90_ms"),
    "cx-ai-feat-cogs-per-user": ("entity", "as_of", "records", "cogs_cents", "cogs_per_mau_cents", "blended_margin_pct", "worst_plan", "worst_margin_pct"),
    "cx-alpha-cohort-nda-audit": ("entity", "as_of", "records", "flagged", "compliant", "breaches", "lead_workspace", "verdict"),
    "cx-amazon-flatfile-byte-lint": ("entity", "as_of", "records", "keyword_fails", "bullet_fails", "browse_fails", "theme_fails", "verdict", "lead_sku"),
    "cx-amazon-settlement-cent-tie": ("entity", "as_of", "records", "computed_cents", "deposit_cents", "diff_cents", "verdict", "lead_line"),
    "cx-ambassador-points-swag-tie": ("entity", "as_of", "records", "points_total", "gold_count", "silver_count", "swag_needed", "stock", "verdict", "lead_advocate"),
    "cx-analytics-bot-spam-filter": ("entity", "as_of", "records", "spam_sessions", "clean_sessions", "clean_conversions", "cvr_pct", "lead_session"),
    "cx-analytics-stripe-rev-tie": ("entity", "as_of", "records", "analytics_cents", "stripe_cents", "missed_cents", "dup_cents", "verdict", "lead_event"),
    "cx-anchor-text-diversity-qa": ("entity", "as_of", "records", "total_anchors", "exact_pct", "generic_pct", "target", "verdict"),
    "cx-annual-comm-trueup-calc": ("entity", "as_of", "records", "attainment_cents", "payout_cents", "paid_cents", "trueup_cents", "verdict", "rep"),
    "cx-annual-discount-wacc-eval": ("entity", "as_of", "records", "npv_cents", "gap_d10_cents", "gap_d20_cents", "gap_d30_cents", "flagged", "worst_tier"),
    "cx-anon-auth-id-stitch-qa": ("entity", "as_of", "records", "anon_ids", "collisions", "worst_anon", "verdict"),
    "cx-api-dep-top-caller-audit": ("entity", "as_of", "records", "tenants", "total_calls", "top_tenant", "top_calls", "top_contact", "ranking"),
    "cx-api-deprecation-outreach": ("entity", "as_of", "records", "calls_total", "contacted", "overdue", "top_tenant", "verdict"),
    "cx-api-diff-breaking-class": ("entity", "as_of", "records", "breaking", "non_breaking", "breaking_ids", "verdict", "lead_change"),
    "cx-api-sunset-rfc8594-lint": ("entity", "as_of", "records", "fail_count", "verdict", "lead_route"),
    "cx-app-listing-store-spec-qa": ("entity", "as_of", "records", "failed_fields", "verdict", "lead_listing"),
    "cx-appliance-plug-volt-map": ("entity", "as_of", "records", "eligible", "ineligible", "verdict", "lead_sku"),
    "cx-arr-vs-asc606-revrec-tie": ("entity", "as_of", "records", "recognized_cents", "crm_cents", "variance_cents", "verdict", "lead_contract"),
}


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


def _diff_fields(got: _Card, exp: dict[str, str], fields: tuple[str, ...]) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(fields):
        return [f"FAIL: lines must hold {len(fields)} rows for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and not _same(exp[label], got_value):
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _fail(fixes: list[str], message: str) -> list[str]:
    fixes.append(message)
    return fixes


def _grade_release_gate(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-ai-eval-release-gate"])
    if not fixes:
        reg = _int_value(got, "regressions")
        fix = _int_value(got, "fixes")
        if reg is None or fix is None or reg < 0 or fix < 0:
            _fail(fixes, "FAIL: regression and fix counts must be non-negative integers.")
    return fixes


def _grade_fallback_handoff(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-ai-fallback-handoff-rate"])
    if not fixes:
        p50 = _int_value(got, "p50_ms")
        p90 = _int_value(got, "p90_ms")
        if p50 is None or p90 is None or p50 > p90:
            _fail(fixes, "FAIL: p50 must not exceed p90.")
    return fixes


def _grade_cogs_per_user(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-ai-feat-cogs-per-user"])
    if not fixes:
        cogs = _int_value(got, "cogs_cents")
        if cogs is None or cogs < 0:
            _fail(fixes, "FAIL: total COGS must be a non-negative integer.")
    return fixes


def _grade_alpha_nda(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-alpha-cohort-nda-audit"])
    if not fixes:
        flagged = _int_value(got, "flagged")
        compliant = _int_value(got, "compliant")
        breaches = _int_value(got, "breaches")
        if flagged is None or compliant is None or breaches is None or breaches != flagged - compliant:
            _fail(fixes, "FAIL: breaches must equal flagged minus compliant.")
    return fixes


def _grade_flatfile_lint(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-amazon-flatfile-byte-lint"])
    if not fixes:
        total = sum(
            _int_value(got, label) or 0
            for label in ("keyword_fails", "bullet_fails", "browse_fails", "theme_fails")
        )
        verdict = (_value(got, "verdict") or "").upper()
        if (verdict == "PASS") != (total == 0):
            _fail(fixes, "FAIL: the verdict must follow the fail counts.")
    return fixes


def _grade_settlement_tie(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-amazon-settlement-cent-tie"])
    if not fixes:
        computed = _int_value(got, "computed_cents")
        deposit = _int_value(got, "deposit_cents")
        diff = _int_value(got, "diff_cents")
        if computed is None or deposit is None or diff is None or diff != computed - deposit:
            _fail(fixes, "FAIL: diff must equal computed minus deposit.")
    return fixes


def _grade_swag_tie(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-ambassador-points-swag-tie"])
    if not fixes:
        gold = _int_value(got, "gold_count")
        silver = _int_value(got, "silver_count")
        needed = _int_value(got, "swag_needed")
        if gold is None or silver is None or needed is None or needed != 2 * gold + silver:
            _fail(fixes, "FAIL: swag_needed must equal two per gold plus one per silver.")
    return fixes


def _grade_bot_filter(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-analytics-bot-spam-filter"])
    if not fixes:
        spam = _int_value(got, "spam_sessions")
        clean = _int_value(got, "clean_sessions")
        records = _int_value(got, "records")
        if spam is None or clean is None or records is None or spam + clean != records:
            _fail(fixes, "FAIL: spam and clean sessions must sum to records.")
    return fixes


def _grade_stripe_rev(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-analytics-stripe-rev-tie"])
    if not fixes:
        analytics = _int_value(got, "analytics_cents")
        stripe = _int_value(got, "stripe_cents")
        verdict = (_value(got, "verdict") or "").upper()
        if analytics is None or stripe is None or (verdict == "TIE") != (analytics == stripe):
            _fail(fixes, "FAIL: the verdict must follow the analytics and Stripe totals.")
    return fixes


def _grade_anchor_diversity(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-anchor-text-diversity-qa"])
    if not fixes:
        total = _int_value(got, "total_anchors")
        if total is None or total <= 0:
            _fail(fixes, "FAIL: total_anchors must be above zero.")
    return fixes


def _grade_comm_trueup(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-annual-comm-trueup-calc"])
    if not fixes:
        payout = _int_value(got, "payout_cents")
        paid = _int_value(got, "paid_cents")
        trueup = _int_value(got, "trueup_cents")
        if payout is None or paid is None or trueup is None or trueup != payout - paid:
            _fail(fixes, "FAIL: trueup must equal payout minus paid.")
    return fixes


def _grade_discount_npv(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-annual-discount-wacc-eval"])
    if not fixes:
        gaps = [_int_value(got, label) for label in ("gap_d10_cents", "gap_d20_cents", "gap_d30_cents")]
        flagged = _int_value(got, "flagged")
        if any(gap is None for gap in gaps) or flagged is None or flagged != sum(1 for gap in gaps if gap < 0):
            _fail(fixes, "FAIL: flagged must count the discount gaps below zero.")
    return fixes


def _grade_identity_stitch(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-anon-auth-id-stitch-qa"])
    if not fixes:
        anon = _int_value(got, "anon_ids")
        collisions = _int_value(got, "collisions")
        if anon is None or collisions is None or collisions > anon:
            _fail(fixes, "FAIL: collisions must not exceed anon_ids.")
    return fixes


def _grade_dep_callers(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-api-dep-top-caller-audit"])
    if not fixes:
        ranking = (_value(got, "ranking") or "").split()
        top = _value(got, "top_tenant")
        top_calls = _int_value(got, "top_calls")
        total = _int_value(got, "total_calls")
        if not ranking or ranking[0] != top or top_calls is None or total is None or top_calls > total:
            _fail(fixes, "FAIL: the ranking must start with the top tenant and fit the total calls.")
    return fixes


def _grade_dep_outreach(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-api-deprecation-outreach"])
    if not fixes:
        contacted = _int_value(got, "contacted")
        records = _int_value(got, "records")
        if contacted is None or records is None or contacted > records:
            _fail(fixes, "FAIL: contacted must not exceed records.")
    return fixes


def _grade_openapi_diff(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-api-diff-breaking-class"])
    if not fixes:
        breaking = _int_value(got, "breaking")
        other = _int_value(got, "non_breaking")
        records = _int_value(got, "records")
        if breaking is None or other is None or records is None or breaking + other != records:
            _fail(fixes, "FAIL: breaking and non_breaking must sum to records.")
    return fixes


def _grade_sunset_headers(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-api-sunset-rfc8594-lint"])
    if not fixes:
        fails = _int_value(got, "fail_count")
        verdict = (_value(got, "verdict") or "").upper()
        if fails is None or (verdict == "PASS") != (fails == 0):
            _fail(fixes, "FAIL: the verdict must follow the fail count.")
    return fixes


def _grade_listing_spec(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-app-listing-store-spec-qa"])
    if not fixes:
        fields = (_value(got, "failed_fields") or "").upper()
        verdict = (_value(got, "verdict") or "").upper()
        if (verdict == "PASS") != (fields == "NONE"):
            _fail(fixes, "FAIL: the verdict must follow the failed fields.")
    return fixes


def _grade_plug_map(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-appliance-plug-volt-map"])
    if not fixes:
        eligible = _int_value(got, "eligible")
        other = _int_value(got, "ineligible")
        records = _int_value(got, "records")
        if eligible is None or other is None or records is None or eligible + other != records:
            _fail(fixes, "FAIL: eligible and ineligible must sum to records.")
    return fixes


def _grade_revrec_tie(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp, GRADE_FIELDS["cx-arr-vs-asc606-revrec-tie"])
    if not fixes:
        recognized = _int_value(got, "recognized_cents")
        crm = _int_value(got, "crm_cents")
        variance = _int_value(got, "variance_cents")
        if recognized is None or crm is None or variance is None or variance != recognized - crm:
            _fail(fixes, "FAIL: variance must equal recognized minus CRM cents.")
    return fixes


GRADERS = {
    "cx-ai-eval-release-gate": _grade_release_gate,
    "cx-ai-fallback-handoff-rate": _grade_fallback_handoff,
    "cx-ai-feat-cogs-per-user": _grade_cogs_per_user,
    "cx-alpha-cohort-nda-audit": _grade_alpha_nda,
    "cx-amazon-flatfile-byte-lint": _grade_flatfile_lint,
    "cx-amazon-settlement-cent-tie": _grade_settlement_tie,
    "cx-ambassador-points-swag-tie": _grade_swag_tie,
    "cx-analytics-bot-spam-filter": _grade_bot_filter,
    "cx-analytics-stripe-rev-tie": _grade_stripe_rev,
    "cx-anchor-text-diversity-qa": _grade_anchor_diversity,
    "cx-annual-comm-trueup-calc": _grade_comm_trueup,
    "cx-annual-discount-wacc-eval": _grade_discount_npv,
    "cx-anon-auth-id-stitch-qa": _grade_identity_stitch,
    "cx-api-dep-top-caller-audit": _grade_dep_callers,
    "cx-api-deprecation-outreach": _grade_dep_outreach,
    "cx-api-diff-breaking-class": _grade_openapi_diff,
    "cx-api-sunset-rfc8594-lint": _grade_sunset_headers,
    "cx-app-listing-store-spec-qa": _grade_listing_spec,
    "cx-appliance-plug-volt-map": _grade_plug_map,
    "cx-arr-vs-asc606-revrec-tie": _grade_revrec_tie,
}


def _expected_rows(case: dict) -> tuple[dict[str, str], list[str]]:
    expected = case.get("expected")
    if not isinstance(expected, dict) or set(expected) != TOP_KEYS:
        return {}, ["FAIL: The case expected card is missing or malformed."]
    if not isinstance(expected.get("lines"), list):
        return {}, ["FAIL: The case expected card has no lines array."]
    rows: dict[str, str] = {}
    for entry in expected["lines"]:
        if not isinstance(entry, str):
            return {}, ["FAIL: The case expected card has a non-string row."]
        parsed = _key_value(entry)
        if parsed is None:
            return {}, ["FAIL: The case expected card has a malformed row."]
        rows[parsed[0]] = parsed[1]
    return rows, []


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    rows, fixes = _expected_rows(case)
    if fixes:
        return fixes
    return GRADERS[card.task_id](card, rows)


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
