#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-surge-overtime-hours-calc family skill.

Runtime reads only the brief and the candidate card, parses the brief itself,
re-solves the task, compares every answer row verbatim, and grounds every echoed
entity, date and record identifier in the brief text. FIX lines name the rule
that failed, never the expected value or task id. Grade runs runtime and then a
dedicated per-task grader for each of the twenty tasks, checking exact rows and
domain invariants.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "cx-surge-overtime-hours-calc",
    "cx-survey-top2box-moe-calc",
    "cx-swag-inventory-reorder-tie",
    "cx-switchback-period-balance",
    "cx-symptom-workaround-map",
    "cx-tam-weekly-health-packet",
    "cx-tax-exempt-cert-expiry-qa",
    "cx-team-oncall-capacity-math",
    "cx-techdebt-payoff-roi-rank",
    "cx-telecom-loa-porting-audit",
    "cx-telemetry-drop-zscore-qa",
    "cx-tenant-tier-gm-waterfall",
    "cx-territory-handoff-opp-map",
    "cx-territory-tam-balance-audit",
    "cx-ticket-dep-dag-blocker",
    "cx-ticket-form-dep-graph-lint",
    "cx-ticket-intent-subcat-route",
    "cx-ticket-lang-pod-route",
    "cx-ticket-pii-retention-purge",
    "cx-ticket-sentiment-delta",
)

REQUIRED = {
    "cx-surge-overtime-hours-calc": ("Entity", "Date", "Limits", "Dayload"),
    "cx-survey-top2box-moe-calc": ("Entity", "Date", "Scale", "Segments"),
    "cx-swag-inventory-reorder-tie": ("Entity", "Date", "Buffer", "Swagitems"),
    "cx-switchback-period-balance": ("Entity", "Date", "Design", "Blocks"),
    "cx-symptom-workaround-map": ("Entity", "Date", "Lookup", "Registry"),
    "cx-tam-weekly-health-packet": ("Entity", "Date", "Sla", "Tickets"),
    "cx-tax-exempt-cert-expiry-qa": ("Entity", "Date", "Order", "Certs"),
    "cx-team-oncall-capacity-math": ("Entity", "Date", "Squad", "Absences"),
    "cx-techdebt-payoff-roi-rank": ("Entity", "Date", "Plan", "Debtitems"),
    "cx-telecom-loa-porting-audit": ("Entity", "Date", "Loa", "Carrier"),
    "cx-telemetry-drop-zscore-qa": ("Entity", "Date", "Baseline", "Eventvol"),
    "cx-tenant-tier-gm-waterfall": ("Entity", "Date", "Rates", "Tiers"),
    "cx-territory-handoff-opp-map": ("Entity", "Date", "Rules", "Opps"),
    "cx-territory-tam-balance-audit": ("Entity", "Date", "Balance", "Repaccts"),
    "cx-ticket-dep-dag-blocker": ("Entity", "Date", "Graph", "Edges"),
    "cx-ticket-form-dep-graph-lint": ("Entity", "Date", "Formspec", "Rules"),
    "cx-ticket-intent-subcat-route": ("Entity", "Date", "Taxonomy", "Ticketrows"),
    "cx-ticket-lang-pod-route": ("Entity", "Date", "Coverage", "Ticketlangs"),
    "cx-ticket-pii-retention-purge": ("Entity", "Date", "Policy", "Closedtickets"),
    "cx-ticket-sentiment-delta": ("Entity", "Date", "Polarity", "Sentiments"),
}

ECHO = {
    "cx-surge-overtime-hours-calc": ("entity", "date", "ot_days"),
    "cx-survey-top2box-moe-calc": ("entity", "date"),
    "cx-swag-inventory-reorder-tie": ("entity", "date", "reorder_ids"),
    "cx-switchback-period-balance": ("entity", "date"),
    "cx-symptom-workaround-map": ("entity", "date", "kb", "steps"),
    "cx-tam-weekly-health-packet": ("entity", "date", "jira"),
    "cx-tax-exempt-cert-expiry-qa": ("entity", "date", "state", "cert"),
    "cx-team-oncall-capacity-math": ("entity", "date", "tax_ids"),
    "cx-techdebt-payoff-roi-rank": ("entity", "date", "rank", "best"),
    "cx-telecom-loa-porting-audit": ("entity", "date", "name", "did"),
    "cx-telemetry-drop-zscore-qa": ("entity", "date", "flagged", "outages"),
    "cx-tenant-tier-gm-waterfall": ("entity", "date", "worst"),
    "cx-territory-handoff-opp-map": ("entity", "date", "retained", "split"),
    "cx-territory-tam-balance-audit": ("entity", "date", "top"),
    "cx-ticket-dep-dag-blocker": ("entity", "date"),
    "cx-ticket-form-dep-graph-lint": ("entity", "date"),
    "cx-ticket-intent-subcat-route": ("entity", "date", "invalid"),
    "cx-ticket-lang-pod-route": ("entity", "date", "global"),
    "cx-ticket-pii-retention-purge": ("entity", "date", "purge", "legal_hold"),
    "cx-ticket-sentiment-delta": ("entity", "date", "unreviewed"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*\u2022+][ ]+")
SKIP_LABELS = {"task", "task id", "task_id"}
BCP47_RE = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$")
KB_RE = re.compile(r"^KB-[0-9]+$")
TOP_KEYS = {"task_id", "lines"}
PROOF_KEYS = {"task_id", "lines", "proof"}


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(str(text).replace(",", ""))
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(str(text).replace(",", ""))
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


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a percentage needs a positive total")
    return Decimal(100) * part / whole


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
        if "<" in raw:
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
    out = []
    for value in [v for name, v in pairs if _norm(name) == _norm(label)]:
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
        if "=" in token:
            key, value = token.split("=", 1)
        elif ":" in token:
            key, value = token.split(":", 1)
        else:
            raise CardError("a settings row must hold key=value pairs")
        key = key.strip().lower()
        if not key or key in out:
            raise CardError("a settings row repeats a key")
        out[key] = value.strip()
    return out


def _need(fields: dict, keys) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _split_pipe(text: str, width: int, label: str) -> list:
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != width:
        raise CardError(f"{label} must hold {width} pipe fields")
    return parts


def _signature_of(pairs) -> frozenset:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _joined(values) -> str:
    return " ".join(values) if values else "NONE"


def _entity_date(pairs):
    entity = _one(pairs, "Entity")
    stamp = _date(_one(pairs, "Date"), "Date")
    return entity, stamp


# 1 surge overtime shift budget


def _solve_surge_overtime(pairs):
    entity, asof = _entity_date(pairs)
    limits = _settings(_one(pairs, "Limits"))
    _need(limits, ("cap", "shift"))
    cap = _int(limits["cap"], "Limits cap")
    shift = _int(limits["shift"], "Limits shift")
    if cap <= 0 or shift <= 0 or shift > cap:
        raise CardError("Limits need a positive cap and a shift no larger than the cap")
    rows = _records(pairs, "Dayload")
    if not rows:
        raise CardError("Dayload must hold at least one day")
    days = []
    total = 0
    for record in rows:
        day, need_text, roster_text = _split_pipe(record, 3, "Dayload")
        need = _int(need_text, "Dayload need")
        roster = _int(roster_text, "Dayload roster")
        if need < 0 or roster < 0:
            raise CardError("Dayload hours must be zero or above")
        deficit = max(0, need - roster)
        total += deficit
        days.append([day, deficit, 0])
    scheduled = 0
    ot_days = []
    while scheduled + shift <= cap:
        candidates = [(row[1] - row[2], -index, index) for index, row in enumerate(days) if row[1] > row[2]]
        if not candidates:
            break
        index = max(candidates)[2]
        days[index][2] += min(shift, days[index][1] - days[index][2])
        ot_days.append(days[index][0])
        scheduled += shift
    ot_hours = sum(row[2] for row in days)
    uncovered = total - ot_hours
    verdict = "COVERED" if uncovered == 0 else "CAP"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("days", str(len(rows))),
        ("deficit_hours", str(total)),
        ("ot_hours", str(ot_hours)),
        ("uncovered_hours", str(uncovered)),
        ("ot_days", _joined(ot_days)),
        ("verdict", verdict),
    ]


# 2 survey top-two-box and margin of error


def _solve_survey_top2(pairs):
    entity, asof = _entity_date(pairs)
    scale = _settings(_one(pairs, "Scale"))
    _need(scale, ("points", "z"))
    points = _int(scale["points"], "Scale points")
    z = _dec(scale["z"], "Scale z")
    if points != 5 or z <= 0:
        raise CardError("Scale needs five points and a positive z")
    rows = _records(pairs, "Segments")
    if not rows:
        raise CardError("Segments must hold at least one segment")
    t2_parts = []
    moe_parts = []
    total = 0
    low = False
    for record in rows:
        cells = _split_pipe(record, 6, "Segments")
        name = cells[0]
        counts = [_int(text, "Segments count") for text in cells[1:]]
        if any(value < 0 for value in counts):
            raise CardError("Segments counts must be zero or above")
        n = sum(counts)
        if n == 0:
            raise CardError("Segments need a positive response count")
        total += n
        low = low or n < 30
        p = Decimal(counts[3] + counts[4]) / Decimal(n)
        t2_parts.append(f"{name} {_s(Decimal(100) * p, 2)}")
        moe = z * (p * (Decimal(1) - p) / Decimal(n)).sqrt() * Decimal(100)
        moe_parts.append(f"{name} {_s(moe, 2)}")
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("segments", str(len(rows))),
        ("responses", str(total)),
        ("top2box", "; ".join(t2_parts)),
        ("moe95", "; ".join(moe_parts)),
        ("verdict", "LOW_N" if low else "OK"),
    ]


# 3 swag inventory reorder


def _solve_swag_reorder(pairs):
    entity, asof = _entity_date(pairs)
    buffer = _settings(_one(pairs, "Buffer"))
    _need(buffer, ("pct", "pack"))
    pct = _int(buffer["pct"], "Buffer pct")
    pack = _int(buffer["pack"], "Buffer pack")
    if pct < 0 or pack <= 0:
        raise CardError("Buffer needs a nonnegative pct and a positive pack")
    rows = _records(pairs, "Swagitems")
    if not rows:
        raise CardError("Swagitems must hold at least one item")
    reorder_ids = []
    reorder_units = []
    cost = 0
    for record in rows:
        item, stock_text, alloc_text, cost_text = _split_pipe(record, 4, "Swagitems")
        stock = _int(stock_text, "Swagitems stock")
        alloc = _int(alloc_text, "Swagitems alloc")
        pack_cost = _int(cost_text, "Swagitems pack cost")
        if stock < 0 or alloc < 0 or pack_cost < 0:
            raise CardError("Swagitems values must be zero or above")
        available = stock - alloc
        target = -(-stock * pct // 100)
        if available < target:
            units = -(-(target - available) // pack) * pack
            reorder_ids.append(item)
            reorder_units.append(str(units))
            cost += (units // pack) * pack_cost
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("items", str(len(rows))),
        ("below", str(len(reorder_ids))),
        ("reorder_ids", _joined(reorder_ids)),
        ("reorder_units", _joined(reorder_units)),
        ("reorder_cents", str(cost)),
        ("verdict", "REORDER" if reorder_ids else "OK"),
    ]


# 4 switchback balance audit


def _solve_switchback(pairs):
    entity, asof = _entity_date(pairs)
    design = _settings(_one(pairs, "Design"))
    _need(design, ("washout", "tol"))
    washout = _int(design["washout"], "Design washout")
    tol = _int(design["tol"], "Design tol")
    if washout < 0 or tol < 0:
        raise CardError("Design values must be zero or above")
    rows = _records(pairs, "Blocks")
    if not rows:
        raise CardError("Blocks must hold at least one block")
    cells = {}
    by_hour = {}
    seen = set()
    arm_count = {"A": 0, "B": 0}
    for record in rows:
        block, day_text, hour_text, arm = _split_pipe(record, 4, "Blocks")
        day = _date(day_text, "Blocks date")
        hour = _int(hour_text, "Blocks hour")
        if hour < 0 or hour > 23:
            raise CardError("Blocks hour must be on a 24-hour clock")
        if arm not in arm_count:
            raise CardError("Blocks arm must be A or B")
        if (day, hour) in seen:
            raise CardError("Blocks must hold one block per day and hour")
        seen.add((day, hour))
        dow = day.weekday()
        key = (hour, dow)
        cells.setdefault(key, {"A": 0, "B": 0})[arm] += 1
        arm_count[arm] += 1
        by_hour.setdefault(hour, []).append(day)
    imbalance = max(abs(counts["A"] - counts["B"]) for counts in cells.values())
    washout_ok = "yes"
    for hour, dates in by_hour.items():
        ordered = sorted(dates)
        for earlier, later in zip(ordered, ordered[1:]):
            if (later - earlier).days < washout:
                washout_ok = "no"
    verdict = "PASS" if imbalance <= tol and washout_ok == "yes" else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("blocks", str(len(rows))),
        ("arm_a", str(arm_count["A"])),
        ("arm_b", str(arm_count["B"])),
        ("imbalance", str(imbalance)),
        ("washout_ok", washout_ok),
        ("verdict", verdict),
    ]


# 5 symptom workaround map


def _solve_workaround(pairs):
    entity, asof = _entity_date(pairs)
    lookup = _settings(_one(pairs, "Lookup"))
    _need(lookup, ("code",))
    code = lookup["code"]
    rows = _records(pairs, "Registry")
    if not rows:
        raise CardError("Registry must hold at least one record")
    matches = []
    for record in rows:
        cells = _split_pipe(record, 4, "Registry")
        if cells[0] == code:
            matches.append(cells)
    if not matches:
        return [
            ("entity", entity),
            ("date", asof.isoformat()),
            ("matches", "0"),
            ("status", "none"),
            ("kb", "NONE"),
            ("steps", "NONE"),
            ("verdict", "MISSING"),
        ]
    status, kb, steps = matches[0][1], matches[0][2], matches[0][3]
    if KB_RE.fullmatch(kb) is None:
        verdict = "BAD_KB"
    elif status == "active":
        verdict = "MATCH"
    else:
        verdict = "INACTIVE"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("matches", str(len(matches))),
        ("status", status),
        ("kb", kb),
        ("steps", steps),
        ("verdict", verdict),
    ]


# 6 TAM weekly health packet


def _solve_tam_packet(pairs):
    entity, asof = _entity_date(pairs)
    sla = _settings(_one(pairs, "Sla"))
    _need(sla, ("sev1", "sev2"))
    limit1 = _int(sla["sev1"], "Sla sev1")
    limit2 = _int(sla["sev2"], "Sla sev2")
    if limit1 < 0 or limit2 < 0:
        raise CardError("Sla limits must be zero or above")
    rows = _records(pairs, "Tickets")
    if not rows:
        raise CardError("Tickets must hold at least one ticket")
    opened = []
    jira = []
    met = 0
    for record in rows:
        tid, sev, age_text, status, bug = _split_pipe(record, 5, "Tickets")
        age = _int(age_text, "Tickets age")
        if age < 0:
            raise CardError("Tickets age must be zero or above")
        if status != "open" or sev not in ("Sev1", "Sev2"):
            continue
        opened.append((tid, sev, age))
        jira.append(bug)
        if age <= (limit1 if sev == "Sev1" else limit2):
            met += 1
    if not opened:
        raise CardError("Tickets must hold at least one open Sev1 or Sev2 ticket")
    sev1 = sum(1 for row in opened if row[1] == "Sev1")
    oldest = max(opened, key=lambda row: (row[2], -opened.index(row)))[0]
    pct = _pct(Decimal(met), Decimal(len(opened)))
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("open", str(len(opened))),
        ("sev1", str(sev1)),
        ("sev2", str(len(opened) - sev1)),
        ("oldest", oldest),
        ("sla_pct", _s(pct, 2)),
        ("jira", _joined(jira)),
        ("verdict", "ON_TRACK" if pct >= Decimal(90) else "AT_RISK"),
    ]


# 7 tax certificate expiry and state coverage


def _solve_tax_cert(pairs):
    entity, asof = _entity_date(pairs)
    order = _settings(_one(pairs, "Order"))
    _need(order, ("state", "cert"))
    state = order["state"]
    cert_id = order["cert"]
    rows = _records(pairs, "Certs")
    if not rows:
        raise CardError("Certs must hold at least one certificate")
    for record in rows:
        cid, expiry_text, states_text = _split_pipe(record, 3, "Certs")
        if cid != cert_id:
            continue
        expiry = _date(expiry_text, "Certs expiry")
        covered = "yes" if state in [part.strip() for part in states_text.split(",")] else "no"
        if expiry < asof:
            verdict = "EXPIRED"
        elif covered == "no":
            verdict = "UNCOVERED"
        else:
            verdict = "VALID"
        return [
            ("entity", entity),
            ("date", asof.isoformat()),
            ("state", state),
            ("cert", cid),
            ("expiry", expiry.isoformat()),
            ("covered", covered),
            ("verdict", verdict),
        ]
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("state", state),
        ("cert", cert_id),
        ("expiry", "NONE"),
        ("covered", "no"),
        ("verdict", "MISSING"),
    ]


# 8 squad on-call capacity


def _solve_squad_capacity(pairs):
    entity, asof = _entity_date(pairs)
    squad = _settings(_one(pairs, "Squad"))
    _need(squad, ("headcount", "sprint", "ktlo"))
    headcount = _int(squad["headcount"], "Squad headcount")
    sprint = _int(squad["sprint"], "Squad sprint")
    ktlo = _int(squad["ktlo"], "Squad ktlo")
    if headcount <= 0 or sprint <= 0 or not 0 <= ktlo <= 100:
        raise CardError("Squad needs positive headcount and sprint days and a ktlo from 0 to 100")
    rows = _records(pairs, "Absences")
    if not rows:
        raise CardError("Absences must hold at least one row")
    gross = headcount * sprint
    tax = 0
    ids = []
    for record in rows:
        name, days_text = _split_pipe(record, 2, "Absences")
        days = _int(days_text, "Absences days")
        if days < 0:
            raise CardError("Absences days must be zero or above")
        tax += days
        ids.append(name)
    if tax > gross:
        raise CardError("Absences cannot exceed gross squad days")
    net = gross - tax
    feature = Decimal(net) * (Decimal(100 - ktlo) / Decimal(100))
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("gross_days", str(gross)),
        ("tax_days", str(tax)),
        ("net_days", str(net)),
        ("feature_days", _s(feature, 1)),
        ("ktlo_pct", str(ktlo)),
        ("tax_ids", _joined(ids)),
        ("verdict", "CAPACITY" if net > 0 else "ZERO"),
    ]


# 9 tech-debt payback rank


def _solve_techdebt_rank(pairs):
    entity, asof = _entity_date(pairs)
    plan = _settings(_one(pairs, "Plan"))
    _need(plan, ("top", "basis"))
    top = _int(plan["top"], "Plan top")
    if top <= 0 or plan["basis"] != "days":
        raise CardError("Plan needs a positive top and a days basis")
    rows = _records(pairs, "Debtitems")
    if not rows:
        raise CardError("Debtitems must hold at least one item")
    scored = []
    for record in rows:
        item, fix_text, tax_text = _split_pipe(record, 3, "Debtitems")
        fix = _dec(fix_text, "Debtitems fix days")
        tax = _dec(tax_text, "Debtitems tax")
        if fix <= 0 or tax <= 0:
            raise CardError("Debtitems fix days and tax must be positive")
        scored.append((item, fix / tax))
    scored.sort(key=lambda row: (row[1], row[0]))
    chosen = scored[:top]
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("items", str(len(rows))),
        ("rank", _joined([row[0] for row in chosen])),
        ("payback", "; ".join(f"{row[0]} {_s(row[1], 2)}" for row in chosen)),
        ("best", chosen[0][0]),
        ("verdict", "RANK"),
    ]


# 10 LOA porting field audit


def _solve_loa_porting(pairs):
    entity, asof = _entity_date(pairs)
    loa = _settings(_one(pairs, "Loa"))
    _need(loa, ("name", "addr", "pin", "did"))
    rows = _records(pairs, "Carrier")
    if len(rows) != 1:
        raise CardError("Carrier must hold exactly one CSR record")
    name, addr, pin, did = _split_pipe(rows[0], 4, "Carrier")
    checks = (
        ("name", loa["name"], name),
        ("addr", loa["addr"], addr),
        ("pin", loa["pin"], pin),
        ("did", loa["did"], did),
    )
    mismatches = [label for label, left, right in checks if left != right]
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("checks", str(len(checks))),
        ("mismatches", _joined(mismatches)),
        ("name", loa["name"]),
        ("did", loa["did"]),
        ("verdict", "ACCEPT" if not mismatches else "REJECT"),
    ]


# 11 telemetry drop z-score


def _solve_telemetry_drop(pairs):
    entity, asof = _entity_date(pairs)
    baseline = _settings(_one(pairs, "Baseline"))
    _need(baseline, ("z", "drop"))
    z_limit = _dec(baseline["z"], "Baseline z")
    drop_limit = _dec(baseline["drop"], "Baseline drop")
    if z_limit <= 0 or not 0 <= drop_limit <= 100:
        raise CardError("Baseline needs a positive z and a drop from 0 to 100")
    rows = _records(pairs, "Eventvol")
    if not rows:
        raise CardError("Eventvol must hold at least one event")
    flagged = []
    outages = []
    zs = []
    for record in rows:
        event, mean_text, sd_text, today_text = _split_pipe(record, 4, "Eventvol")
        mean = _dec(mean_text, "Eventvol mean")
        sd = _dec(sd_text, "Eventvol sd")
        today = _dec(today_text, "Eventvol today")
        if mean < 0 or sd <= 0 or today < 0:
            raise CardError("Eventvol needs a nonnegative mean, positive sd and nonnegative today")
        z = (mean - today) / sd
        zs.append(z)
        drop = _pct(mean - today, mean) if mean else Decimal(0)
        if today == 0:
            outages.append(event)
            flagged.append(event)
        elif drop >= drop_limit and z >= z_limit:
            flagged.append(event)
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("events", str(len(rows))),
        ("flagged", _joined(flagged)),
        ("outages", _joined(outages)),
        ("maxz", _s(max(zs), 2)),
        ("verdict", "ALERT" if flagged else "OK"),
    ]


# 12 tenant tier gross margin waterfall


def _solve_tenant_gm(pairs):
    entity, asof = _entity_date(pairs)
    rates = _settings(_one(pairs, "Rates"))
    _need(rates, ("compute", "llm", "support"))
    compute_rate = _int(rates["compute"], "Rates compute")
    llm_rate = _int(rates["llm"], "Rates llm")
    support = _int(rates["support"], "Rates support")
    if min(compute_rate, llm_rate, support) < 0:
        raise CardError("Rates must be zero or above")
    rows = _records(pairs, "Tiers")
    if not rows:
        raise CardError("Tiers must hold at least one tier")
    arr_total = 0
    cogs_total = 0
    margins = []
    for record in rows:
        tier, arr_text, compute_text, llm_text = _split_pipe(record, 4, "Tiers")
        arr = _int(arr_text, "Tiers arr")
        units = _int(compute_text, "Tiers compute units")
        llm_units = _int(llm_text, "Tiers llm units")
        if arr <= 0 or units < 0 or llm_units < 0:
            raise CardError("Tiers needs a positive arr and nonnegative units")
        cogs = units * compute_rate + llm_units * llm_rate + support
        arr_total += arr
        cogs_total += cogs
        margins.append((tier, _pct(Decimal(arr - cogs), Decimal(arr))))
    gm = _pct(Decimal(arr_total - cogs_total), Decimal(arr_total))
    worst = min(margins, key=lambda row: (row[1], margins.index(row)))[0]
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tiers", str(len(rows))),
        ("arr_cents", str(arr_total)),
        ("cogs_cents", str(cogs_total)),
        ("gm_pct", _s(gm, 2)),
        ("worst", worst),
        ("verdict", "HEALTHY" if min(row[1] for row in margins) >= Decimal(50) else "THIN"),
    ]


# 13 territory handoff and split credit


def _solve_territory_handoff(pairs):
    entity, asof = _entity_date(pairs)
    rules = _settings(_one(pairs, "Rules"))
    _need(rules, ("hold", "split"))
    hold = _int(rules["hold"], "Rules hold")
    split = _int(rules["split"], "Rules split")
    if hold <= 0 or not 0 <= split <= 100:
        raise CardError("Rules needs a positive hold and a split from 0 to 100")
    rows = _records(pairs, "Opps")
    if not rows:
        raise CardError("Opps must hold at least one opportunity")
    retained = []
    split_rows = []
    arr = 0
    for record in rows:
        opp, stage, days_text, arr_text = _split_pipe(record, 4, "Opps")
        days = _int(days_text, "Opps days")
        amount = _int(arr_text, "Opps arr")
        if stage not in ("late", "mid") or days < 0 or amount < 0:
            raise CardError("Opps needs a late or mid stage, nonnegative days and arr")
        arr += amount
        if stage == "late" and days <= hold:
            retained.append(opp)
        elif stage == "late" and days <= hold * 2:
            split_rows.append(f"{opp} {split}/{100 - split}")
    verdict = "HOLD" if retained and not split_rows else "HANDOFF"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("opps", str(len(rows))),
        ("retained", _joined(retained)),
        ("split", "; ".join(split_rows) if split_rows else "NONE"),
        ("arr_cents", str(arr)),
        ("verdict", verdict),
    ]


# 14 territory TAM balance


def _solve_territory_tam(pairs):
    entity, asof = _entity_date(pairs)
    balance = _settings(_one(pairs, "Balance"))
    _need(balance, ("pct", "min_t1"))
    pct_limit = _dec(balance["pct"], "Balance pct")
    min_t1 = _int(balance["min_t1"], "Balance min_t1")
    if pct_limit < 0 or min_t1 < 0:
        raise CardError("Balance values must be zero or above")
    rows = _records(pairs, "Repaccts")
    if not rows:
        raise CardError("Repaccts must hold at least one rep")
    seen = set()
    tier1 = 0
    tams = []
    for record in rows:
        rep, tier_text, tam_text = _split_pipe(record, 3, "Repaccts")
        if rep in seen:
            raise CardError("Repaccts must hold one row per rep")
        seen.add(rep)
        count = _int(tier_text, "Repaccts tier1")
        tam = _int(tam_text, "Repaccts tam")
        if count < 0 or tam < 0:
            raise CardError("Repaccts values must be zero or above")
        tier1 += count
        tams.append((rep, count, tam))
    mean = Decimal(sum(row[2] for row in tams)) / Decimal(len(tams))
    spread = Decimal(0) if mean == 0 else _pct(Decimal(max(row[2] for row in tams) - min(row[2] for row in tams)), mean)
    top = max(tams, key=lambda row: (row[2], -tams.index(row)))[0]
    balanced = spread <= pct_limit and all(row[1] >= min_t1 for row in tams)
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("reps", str(len(rows))),
        ("tier1", str(tier1)),
        ("tam", str(sum(row[2] for row in tams))),
        ("tam_spread_pct", _s(spread, 2)),
        ("top", top),
        ("verdict", "BALANCED" if balanced else "SKEWED"),
    ]


# 15 ticket dependency graph


def _solve_dep_dag(pairs):
    entity, asof = _entity_date(pairs)
    graph = _settings(_one(pairs, "Graph"))
    _need(graph, ("root", "nodes"))
    root = graph["root"]
    nodes = _int(graph["nodes"], "Graph nodes")
    if nodes <= 0:
        raise CardError("Graph nodes must be positive")
    rows = _records(pairs, "Edges")
    if not rows:
        raise CardError("Edges must hold at least one edge")
    edges = []
    names = {root}
    for record in rows:
        if ">" not in record:
            raise CardError("Edges must hold A>B blocker rows")
        left, right = [part.strip() for part in record.split(">", 1)]
        if not left or not right:
            raise CardError("Edges must hold A>B blocker rows")
        edges.append((left, right))
        names.update((left, right))
    if len(names) != nodes:
        raise CardError("Graph nodes must equal the names in Edges plus root")
    adjacency = {}
    for left, right in edges:
        adjacency.setdefault(left, []).append(right)
    state = {}

    def visit(node):
        if state.get(node) == 1:
            return True
        if state.get(node) == 2:
            return False
        state[node] = 1
        for nxt in adjacency.get(node, []):
            if visit(nxt):
                return True
        state[node] = 2
        return False

    cycle = any(visit(node) for node in sorted(names))
    longest = 0
    if not cycle:
        def depth(node, seen):
            best = 1
            for nxt in adjacency.get(node, []):
                if nxt in seen:
                    continue
                best = max(best, 1 + depth(nxt, seen | {nxt}))
            return best
        longest = depth(root, {root})
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("nodes", str(nodes)),
        ("edges", str(len(rows))),
        ("cycle", "yes" if cycle else "no"),
        ("longest", str(longest)),
        ("verdict", "CYCLE" if cycle else "DAG"),
    ]


# 16 form conditional visibility graph


def _solve_form_dag(pairs):
    entity, asof = _entity_date(pairs)
    form = _settings(_one(pairs, "Formspec"))
    _need(form, ("fields", "required"))
    fields = _int(form["fields"], "Formspec fields")
    required = form["required"]
    if fields <= 0:
        raise CardError("Formspec fields must be positive")
    rows = _records(pairs, "Rules")
    if not rows:
        raise CardError("Rules must hold at least one rule")
    edges = []
    names = {required}
    for record in rows:
        field, depends, value = _split_pipe(record, 3, "Rules")
        if value not in ("yes", "no"):
            raise CardError("Rules condition must be yes or no")
        edges.append((depends, field))
        names.update((field, depends))
    if len(names) != fields:
        raise CardError("Formspec fields must equal required plus rule fields")
    adjacency = {}
    for left, right in edges:
        adjacency.setdefault(left, []).append(right)
    state = {}

    def visit(node):
        if state.get(node) == 1:
            return True
        if state.get(node) == 2:
            return False
        state[node] = 1
        for nxt in adjacency.get(node, []):
            if visit(nxt):
                return True
        state[node] = 2
        return False

    cycle = any(visit(node) for node in sorted(names))
    conditional = {right for _, right in edges}
    unreachable = [required] if required in conditional else []
    verdict = "PASS" if not cycle and not unreachable else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("fields", str(fields)),
        ("edges", str(len(rows))),
        ("cycle", "yes" if cycle else "no"),
        ("unreachable", _joined(unreachable)),
        ("verdict", verdict),
    ]


# 17 ticket intent and queue routing


def _solve_intent_route(pairs):
    entity, asof = _entity_date(pairs)
    taxonomy = _settings(_one(pairs, "Taxonomy"))
    _need(taxonomy, ("intents", "queues"))
    intents = [part.strip() for part in taxonomy["intents"].split(",") if part.strip()]
    queues = [part.strip() for part in taxonomy["queues"].split(",") if part.strip()]
    if not intents or not queues:
        raise CardError("Taxonomy needs intents and queues")
    rows = _records(pairs, "Ticketrows")
    if not rows:
        raise CardError("Ticketrows must hold at least one ticket")
    invalid = []
    route_counts = {queue: 0 for queue in queues}
    for record in rows:
        tid, intent, subcat, queue = _split_pipe(record, 4, "Ticketrows")
        if intent not in intents or not subcat or queue not in queues:
            invalid.append(tid)
        else:
            route_counts[queue] += 1
    routes = "; ".join(f"{queue} {count}" for queue, count in route_counts.items())
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(len(rows))),
        ("valid", str(len(rows) - len(invalid))),
        ("invalid", _joined(invalid)),
        ("routes", routes),
        ("verdict", "PASS" if not invalid else "FAIL"),
    ]


# 18 ticket language and pod routing


def _solve_lang_route(pairs):
    entity, asof = _entity_date(pairs)
    coverage = _settings(_one(pairs, "Coverage"))
    if not coverage:
        raise CardError("Coverage must hold pod counts")
    for key, value in coverage.items():
        if _int(value, "Coverage count") < 0:
            raise CardError("Coverage counts must be zero or above")
    rows = _records(pairs, "Ticketlangs")
    if not rows:
        raise CardError("Ticketlangs must hold at least one ticket")
    routes = []
    global_ids = []
    for record in rows:
        tid, tag = _split_pipe(record, 2, "Ticketlangs")
        if BCP47_RE.fullmatch(tag) is None:
            raise CardError("Ticketlangs must hold a BCP-47 tag such as es-ES")
        language = tag.split("-", 1)[0]
        if _int(coverage.get(language, "0"), "Coverage count") > 0:
            routes.append(f"{tid} {language}")
        else:
            routes.append(f"{tid} global")
            global_ids.append(tid)
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(len(rows))),
        ("routes", "; ".join(routes)),
        ("global", _joined(global_ids)),
        ("verdict", "FALLBACK" if global_ids else "ROUTED"),
    ]


# 19 ticket PII retention purge


def _solve_retention_purge(pairs):
    entity, asof = _entity_date(pairs)
    policy = _settings(_one(pairs, "Policy"))
    _need(policy, ("years", "basis"))
    years = _int(policy["years"], "Policy years")
    basis = _int(policy["basis"], "Policy basis")
    if years <= 0 or basis <= 0:
        raise CardError("Policy needs positive years and basis")
    cutoff = asof - datetime.timedelta(days=years * basis)
    rows = _records(pairs, "Closedtickets")
    if not rows:
        raise CardError("Closedtickets must hold at least one ticket")
    purge = []
    legal = []
    for record in rows:
        tid, closed_text, hold = _split_pipe(record, 3, "Closedtickets")
        closed = _date(closed_text, "Closedtickets date")
        if hold not in ("yes", "no"):
            raise CardError("Closedtickets hold must be yes or no")
        if closed > asof:
            raise CardError("Closedtickets close date cannot be after the as-of date")
        if hold == "yes":
            legal.append(tid)
        elif closed < cutoff:
            purge.append(tid)
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("closed", str(len(rows))),
        ("eligible", str(len(purge))),
        ("purge", _joined(purge)),
        ("legal_hold", _joined(legal)),
        ("verdict", "PURGE" if purge else "HOLD"),
    ]


# 20 ticket sentiment recovery delta


def _solve_sentiment_delta(pairs):
    entity, asof = _entity_date(pairs)
    polarity = _settings(_one(pairs, "Polarity"))
    _need(polarity, ("min", "max"))
    low = _dec(polarity["min"], "Polarity min")
    high = _dec(polarity["max"], "Polarity max")
    if low >= high:
        raise CardError("Polarity needs a min below the max")
    rows = _records(pairs, "Sentiments")
    if not rows:
        raise CardError("Sentiments must hold at least one ticket")
    deltas = []
    negative = 0
    unreviewed = []
    for record in rows:
        cells = _split_pipe(record, 6, "Sentiments")
        tid, queue, open_text, close_text, csat, review = cells
        start = _dec(open_text, "Sentiments open")
        end = _dec(close_text, "Sentiments close")
        if not low <= start <= high or not low <= end <= high:
            raise CardError("Sentiments scores must sit inside the polarity scale")
        if csat not in ("yes", "no") or review not in ("yes", "no"):
            raise CardError("Sentiments csat and review must be yes or no")
        deltas.append(end - start)
        if end < 0:
            negative += 1
            if csat == "no" and review == "no":
                unreviewed.append(tid)
    average = sum(deltas) / Decimal(len(deltas))
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(len(rows))),
        ("avg_delta", _s(average, 2)),
        ("negative_end", str(negative)),
        ("unreviewed", _joined(unreviewed)),
        ("verdict", "REVIEW" if unreviewed else "OK"),
    ]


SOLVERS = {
    "cx-surge-overtime-hours-calc": _solve_surge_overtime,
    "cx-survey-top2box-moe-calc": _solve_survey_top2,
    "cx-swag-inventory-reorder-tie": _solve_swag_reorder,
    "cx-switchback-period-balance": _solve_switchback,
    "cx-symptom-workaround-map": _solve_workaround,
    "cx-tam-weekly-health-packet": _solve_tam_packet,
    "cx-tax-exempt-cert-expiry-qa": _solve_tax_cert,
    "cx-team-oncall-capacity-math": _solve_squad_capacity,
    "cx-techdebt-payoff-roi-rank": _solve_techdebt_rank,
    "cx-telecom-loa-porting-audit": _solve_loa_porting,
    "cx-telemetry-drop-zscore-qa": _solve_telemetry_drop,
    "cx-tenant-tier-gm-waterfall": _solve_tenant_gm,
    "cx-territory-handoff-opp-map": _solve_territory_handoff,
    "cx-territory-tam-balance-audit": _solve_territory_tam,
    "cx-ticket-dep-dag-blocker": _solve_dep_dag,
    "cx-ticket-form-dep-graph-lint": _solve_form_dag,
    "cx-ticket-intent-subcat-route": _solve_intent_route,
    "cx-ticket-lang-pod-route": _solve_lang_route,
    "cx-ticket-pii-retention-purge": _solve_retention_purge,
    "cx-ticket-sentiment-delta": _solve_sentiment_delta,
}


def _proof(task_id: str, lines) -> str:
    blob = json.dumps({"task_id": task_id, "lines": lines}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("ascii")).hexdigest()


class _Card:
    __slots__ = ("task_id", "pairs", "text", "lines", "proof")

    def __init__(self, task_id: str, pairs, text: str, lines, proof=None) -> None:
        self.task_id = task_id
        self.pairs = pairs
        self.text = text
        self.lines = lines
        self.proof = proof


def _parse_candidate(text: str):
    raw = (text or "").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with task_id and lines."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output one raw JSON object with task_id and lines."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object with task_id and lines."]
    if set(data) not in (TOP_KEYS, PROOF_KEYS):
        return None, ["FIX: Output must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    proof = data.get("proof")
    if proof is not None and not isinstance(proof, str):
        return None, ["FIX: proof must be a hex string when present."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(raw_lines), raw_lines, proof), []


def _parse_source(text: object):
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict) or set(data) != TOP_KEYS:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The brief is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"]), data["lines"]), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _same(want: str, got: str) -> bool:
    return want == got


def _diff_rows(want, got: _Card) -> list:
    fixes = []
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif not _same(value, got_value):
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str) -> list:
    fixes = []
    wanted = set(ECHO[task_id])
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key not in wanted or value.strip().upper() == "NONE":
            continue
        if key in ("entity", "date"):
            if value not in source.text:
                fixes.append(f"FIX: lines[{index}] must copy the {key} value from the brief verbatim.")
            continue
        missing = False
        for piece in value.split(";"):
            piece = piece.strip()
            for token in piece.split():
                if "/" in token or not any(ch.isalpha() for ch in token):
                    continue
                if token not in source.text:
                    missing = True
        if missing:
            fixes.append(f"FIX: lines[{index}] must copy the {key} value from the brief verbatim.")
    return fixes


def check_runtime(input_text: str, output: str) -> list:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task_id."]
    got = _signature_of(card.pairs)
    if got != frozenset(_norm(field) for field in GRADE_FIELDS[source.task_id]):
        return ["FIX: copied lines do not match the answer keys for this task. Copy one answer row per brief key."]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    try:
        want = SOLVERS[source.task_id](source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    if card.proof is not None and card.proof != _proof(card.task_id, card.lines):
        return ["FIX: proof does not match the copied lines."]
    return _ground(source, card, source.task_id)


GRADE_FIELDS = {
    "cx-surge-overtime-hours-calc": ("entity", "date", "days", "deficit_hours", "ot_hours", "uncovered_hours", "ot_days", "verdict"),
    "cx-survey-top2box-moe-calc": ("entity", "date", "segments", "responses", "top2box", "moe95", "verdict"),
    "cx-swag-inventory-reorder-tie": ("entity", "date", "items", "below", "reorder_ids", "reorder_units", "reorder_cents", "verdict"),
    "cx-switchback-period-balance": ("entity", "date", "blocks", "arm_a", "arm_b", "imbalance", "washout_ok", "verdict"),
    "cx-symptom-workaround-map": ("entity", "date", "matches", "status", "kb", "steps", "verdict"),
    "cx-tam-weekly-health-packet": ("entity", "date", "open", "sev1", "sev2", "oldest", "sla_pct", "jira", "verdict"),
    "cx-tax-exempt-cert-expiry-qa": ("entity", "date", "state", "cert", "expiry", "covered", "verdict"),
    "cx-team-oncall-capacity-math": ("entity", "date", "gross_days", "tax_days", "net_days", "feature_days", "ktlo_pct", "tax_ids", "verdict"),
    "cx-techdebt-payoff-roi-rank": ("entity", "date", "items", "rank", "payback", "best", "verdict"),
    "cx-telecom-loa-porting-audit": ("entity", "date", "checks", "mismatches", "name", "did", "verdict"),
    "cx-telemetry-drop-zscore-qa": ("entity", "date", "events", "flagged", "outages", "maxz", "verdict"),
    "cx-tenant-tier-gm-waterfall": ("entity", "date", "tiers", "arr_cents", "cogs_cents", "gm_pct", "worst", "verdict"),
    "cx-territory-handoff-opp-map": ("entity", "date", "opps", "retained", "split", "arr_cents", "verdict"),
    "cx-territory-tam-balance-audit": ("entity", "date", "reps", "tier1", "tam", "tam_spread_pct", "top", "verdict"),
    "cx-ticket-dep-dag-blocker": ("entity", "date", "nodes", "edges", "cycle", "longest", "verdict"),
    "cx-ticket-form-dep-graph-lint": ("entity", "date", "fields", "edges", "cycle", "unreachable", "verdict"),
    "cx-ticket-intent-subcat-route": ("entity", "date", "tickets", "valid", "invalid", "routes", "verdict"),
    "cx-ticket-lang-pod-route": ("entity", "date", "tickets", "routes", "global", "verdict"),
    "cx-ticket-pii-retention-purge": ("entity", "date", "closed", "eligible", "purge", "legal_hold", "verdict"),
    "cx-ticket-sentiment-delta": ("entity", "date", "tickets", "avg_delta", "negative_end", "unreviewed", "verdict"),
}


def _value(got: _Card, label: str):
    key = _label_key(label)
    for name, value in got.pairs:
        if _label_key(name) == key:
            return value
    return None


def _int_value(got: _Card, label: str):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _dec_value(got: _Card, label: str):
    value = _value(got, label)
    if value is None:
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def _diff_fields(got: _Card, exp: dict) -> list:
    fields = GRADE_FIELDS.get(got.task_id, ())
    fixes = []
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and not _same(exp[label], got_value):
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _tokens(value):
    if value is None or value.strip().upper() == "NONE":
        return []
    return value.replace(";", " ").split()


# 1 surge overtime grader


def _grade_overtime(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    deficit = _int_value(got, "deficit_hours")
    overtime = _int_value(got, "ot_hours")
    uncovered = _int_value(got, "uncovered_hours")
    if deficit is None or overtime is None or uncovered is None or min(deficit, overtime, uncovered) < 0:
        return ["FAIL: overtime hours must be zero or above."]
    if overtime > deficit or uncovered != deficit - overtime:
        return ["FAIL: overtime and uncovered hours must tie to the deficit."]
    return []


# 2 survey grader


def _grade_survey(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    for label in ("top2box", "moe95"):
        for piece in (_value(got, label) or "").split(";"):
            parts = piece.split()
            if len(parts) != 2:
                return [f"FAIL: {label} must hold a segment and a percent."]
            percent = _dec_value(_Card("x", [("v", parts[1])], "", []), "v")
            if percent is None or not 0 <= percent <= 100:
                return [f"FAIL: {label} must hold a percent from 0 to 100."]
    return []


# 3 swag grader


def _grade_swag(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    items = _int_value(got, "items")
    below = _int_value(got, "below")
    cost = _int_value(got, "reorder_cents")
    if items is None or below is None or cost is None or items < 1 or not 0 <= below <= items or cost < 0:
        return ["FAIL: reorder counts and cost must tie to the item list."]
    if below == 0 and _value(got, "verdict") != "OK":
        return ["FAIL: verdict must be OK when nothing is below buffer."]
    return []


# 4 switchback grader


def _grade_switchback(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    blocks = _int_value(got, "blocks")
    arm_a = _int_value(got, "arm_a")
    arm_b = _int_value(got, "arm_b")
    imbalance = _int_value(got, "imbalance")
    if None in (blocks, arm_a, arm_b, imbalance) or arm_a + arm_b != blocks or imbalance < 0:
        return ["FAIL: arm counts must sum to the block count."]
    if _value(got, "washout_ok") not in {"yes", "no"}:
        return ["FAIL: washout_ok must be yes or no."]
    return []


# 5 workaround grader


def _grade_workaround(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    verdict = _value(got, "verdict")
    matches = _int_value(got, "matches")
    if matches is None or matches < 0:
        return ["FAIL: matches must be zero or above."]
    if verdict == "MATCH":
        if KB_RE.fullmatch(_value(got, "kb") or "") is None:
            return ["FAIL: a MATCH verdict needs a KB article id."]
        if _value(got, "status") != "active":
            return ["FAIL: a MATCH verdict needs an active workaround."]
    return []


# 6 TAM packet grader


def _grade_tam(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    opened = _int_value(got, "open")
    sev1 = _int_value(got, "sev1")
    sev2 = _int_value(got, "sev2")
    pct = _dec_value(got, "sla_pct")
    if None in (opened, sev1, sev2, pct) or sev1 + sev2 != opened or not 0 <= pct <= 100:
        return ["FAIL: open tickets must tie to severity counts and SLA percent."]
    return []


# 7 tax cert grader


def _grade_tax_cert(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    verdict = _value(got, "verdict")
    covered = _value(got, "covered")
    if verdict not in {"VALID", "EXPIRED", "UNCOVERED", "MISSING"}:
        return ["FAIL: verdict must be VALID, EXPIRED, UNCOVERED or MISSING."]
    if verdict == "VALID" and covered != "yes":
        return ["FAIL: a VALID verdict needs state coverage."]
    if verdict == "UNCOVERED" and covered != "no":
        return ["FAIL: an UNCOVERED verdict needs no state coverage."]
    return []


# 8 squad capacity grader


def _grade_squad(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    gross = _int_value(got, "gross_days")
    tax = _int_value(got, "tax_days")
    net = _int_value(got, "net_days")
    feature = _dec_value(got, "feature_days")
    if None in (gross, tax, net, feature) or net != gross - tax or feature > net or feature < 0:
        return ["FAIL: net and feature days must tie to gross days minus tax."]
    return []


# 9 tech-debt rank grader


def _grade_techdebt(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    rank = _tokens(_value(got, "rank"))
    if not rank or rank[0] != _value(got, "best"):
        return ["FAIL: best must be the first ranked item."]
    for piece in (_value(got, "payback") or "").split(";"):
        parts = piece.split()
        if len(parts) != 2 or _dec_value(_Card("x", [("v", parts[1])], "", []), "v") is None:
            return ["FAIL: payback must hold an item and a sprint count."]
    return []


# 10 LOA grader


def _grade_loa(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    checks = _int_value(got, "checks")
    mismatches = _tokens(_value(got, "mismatches"))
    if checks != 4:
        return ["FAIL: four CSR fields must be checked."]
    if bool(mismatches) != (_value(got, "verdict") == "REJECT"):
        return ["FAIL: the verdict must reject exactly when a field mismatches."]
    return []


# 11 telemetry grader


def _grade_telemetry(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    events = _int_value(got, "events")
    flagged = _tokens(_value(got, "flagged"))
    outages = _tokens(_value(got, "outages"))
    maxz = _dec_value(got, "maxz")
    if events is None or maxz is None or events < 1 or len(flagged) > events or not set(outages) <= set(flagged):
        return ["FAIL: flagged and outage events must tie to the event count."]
    if bool(flagged) != (_value(got, "verdict") == "ALERT"):
        return ["FAIL: the verdict must alert exactly when an event is flagged."]
    return []


# 12 tenant GM grader


def _grade_tenant(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    arr = _int_value(got, "arr_cents")
    cogs = _int_value(got, "cogs_cents")
    gm = _dec_value(got, "gm_pct")
    if None in (arr, cogs, gm) or arr <= 0 or cogs < 0 or gm > 100:
        return ["FAIL: ARR and COGS must tie to a gross margin percent."]
    expected = _pct(Decimal(arr - cogs), Decimal(arr))
    if abs(expected - gm) > Decimal("0.01"):
        return ["FAIL: gross margin must tie to ARR minus COGS."]
    return []


# 13 territory handoff grader


def _grade_handoff(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    opps = _int_value(got, "opps")
    arr = _int_value(got, "arr_cents")
    retained = _tokens(_value(got, "retained"))
    split = _tokens(_value(got, "split"))
    if opps is None or arr is None or opps < 1 or arr < 0 or len(retained) + len(split) // 2 > opps:
        return ["FAIL: retained and split opportunities must fit the opportunity count."]
    return []


# 14 territory TAM grader


def _grade_territory_tam(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    reps = _int_value(got, "reps")
    tier1 = _int_value(got, "tier1")
    tam = _int_value(got, "tam")
    spread = _dec_value(got, "tam_spread_pct")
    if None in (reps, tier1, tam, spread) or reps < 1 or tier1 < 0 or tam < 0 or spread < 0:
        return ["FAIL: rep, Tier-1 and TAM totals must be zero or above."]
    return []


# 15 dependency DAG grader


def _grade_dep_dag(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    nodes = _int_value(got, "nodes")
    edges = _int_value(got, "edges")
    longest = _int_value(got, "longest")
    cycle = _value(got, "cycle")
    if None in (nodes, edges, longest) or nodes < 1 or edges < 1 or longest < 0:
        return ["FAIL: nodes, edges and longest path must be nonnegative counts."]
    if cycle not in {"yes", "no"}:
        return ["FAIL: cycle must be yes or no."]
    if (cycle == "yes") != (_value(got, "verdict") == "CYCLE"):
        return ["FAIL: the verdict must name a cycle exactly when one exists."]
    return []


# 16 form DAG grader


def _grade_form_dag(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    fields = _int_value(got, "fields")
    edges = _int_value(got, "edges")
    cycle = _value(got, "cycle")
    if None in (fields, edges) or fields < 1 or edges < 1:
        return ["FAIL: field and rule counts must be positive."]
    if cycle not in {"yes", "no"}:
        return ["FAIL: cycle must be yes or no."]
    if _value(got, "verdict") not in {"PASS", "FAIL"}:
        return ["FAIL: the form verdict must be PASS or FAIL."]
    return []


# 17 intent route grader


def _grade_intent(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets = _int_value(got, "tickets")
    valid = _int_value(got, "valid")
    invalid = _tokens(_value(got, "invalid"))
    if None in (tickets, valid) or tickets < 1 or not 0 <= valid <= tickets or len(invalid) != tickets - valid:
        return ["FAIL: valid and invalid tickets must sum to the ticket count."]
    if bool(invalid) != (_value(got, "verdict") == "FAIL"):
        return ["FAIL: the verdict must fail exactly when a ticket is invalid."]
    return []


# 18 language route grader


def _grade_lang(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets = _int_value(got, "tickets")
    global_ids = _tokens(_value(got, "global"))
    routes = _value(got, "routes") or ""
    if tickets is None or tickets < 1 or len(global_ids) > tickets:
        return ["FAIL: global routes must fit the ticket count."]
    for tid in global_ids:
        if tid not in routes:
            return ["FAIL: every global fallback must appear in routes."]
    if bool(global_ids) != (_value(got, "verdict") == "FALLBACK"):
        return ["FAIL: the verdict must fall back exactly when a language is uncovered."]
    return []


# 19 retention purge grader


def _grade_retention(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    closed = _int_value(got, "closed")
    eligible = _int_value(got, "eligible")
    purge = _tokens(_value(got, "purge"))
    legal = _tokens(_value(got, "legal_hold"))
    if None in (closed, eligible) or closed < 1 or not 0 <= eligible <= closed:
        return ["FAIL: eligible tickets must fit the closed ticket count."]
    if eligible != len(purge) or len(purge) + len(legal) > closed:
        return ["FAIL: purge and legal-hold tickets must tie to eligible and closed counts."]
    if bool(purge) != (_value(got, "verdict") == "PURGE"):
        return ["FAIL: the verdict must purge exactly when a ticket is eligible."]
    return []


# 20 sentiment grader


def _grade_sentiment(got: _Card, exp: dict) -> list:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets = _int_value(got, "tickets")
    negative = _int_value(got, "negative_end")
    average = _dec_value(got, "avg_delta")
    unreviewed = _tokens(_value(got, "unreviewed"))
    if None in (tickets, negative, average) or tickets < 1 or not 0 <= negative <= tickets:
        return ["FAIL: negative endings must fit the ticket count."]
    if len(unreviewed) > negative:
        return ["FAIL: unreviewed tickets must fit the negative endings."]
    if bool(unreviewed) != (_value(got, "verdict") == "REVIEW"):
        return ["FAIL: the verdict must review exactly when a negative ticket is unreviewed."]
    return []


GRADERS = {
    "cx-surge-overtime-hours-calc": _grade_overtime,
    "cx-survey-top2box-moe-calc": _grade_survey,
    "cx-swag-inventory-reorder-tie": _grade_swag,
    "cx-switchback-period-balance": _grade_switchback,
    "cx-symptom-workaround-map": _grade_workaround,
    "cx-tam-weekly-health-packet": _grade_tam,
    "cx-tax-exempt-cert-expiry-qa": _grade_tax_cert,
    "cx-team-oncall-capacity-math": _grade_squad,
    "cx-techdebt-payoff-roi-rank": _grade_techdebt,
    "cx-telecom-loa-porting-audit": _grade_loa,
    "cx-telemetry-drop-zscore-qa": _grade_telemetry,
    "cx-tenant-tier-gm-waterfall": _grade_tenant,
    "cx-territory-handoff-opp-map": _grade_handoff,
    "cx-territory-tam-balance-audit": _grade_territory_tam,
    "cx-ticket-dep-dag-blocker": _grade_dep_dag,
    "cx-ticket-form-dep-graph-lint": _grade_form_dag,
    "cx-ticket-intent-subcat-route": _grade_intent,
    "cx-ticket-lang-pod-route": _grade_lang,
    "cx-ticket-pii-retention-purge": _grade_retention,
    "cx-ticket-sentiment-delta": _grade_sentiment,
}


def _expected_rows(case: dict):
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


def check_grade(case: dict, output: str) -> list:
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
