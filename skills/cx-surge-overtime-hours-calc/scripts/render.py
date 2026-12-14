#!/usr/bin/env python3
"""Deterministic renderer for the cx-surge-overtime-hours-calc family skill.

Reads one four-line brief card (task_id plus four copied lines), checks the task
key signature, and dispatches to one of twenty dedicated solvers for CX surge
staffing, survey margins, swag reorders, switchback balance, workaround lookup,
TAM packets, tax certificates, squad capacity, tech-debt payback, LOA porting,
telemetry drops, tenant gross margin, territory handoffs, TAM balance, ticket
dependency graphs, form visibility graphs, intent routing, language pod routing,
retention purges and sentiment recovery. Money and ratio math uses Decimal with
ROUND_HALF_UP. Prints one compact canonical JSON card with a deterministic proof.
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

CUES = {
    "cx-surge-overtime-hours-calc": "Peak week overtime shift budget",
    "cx-survey-top2box-moe-calc": "Likert top-two-box margin error",
    "cx-swag-inventory-reorder-tie": "Swag stock reorder buffer",
    "cx-switchback-period-balance": "Switchback block balance audit",
    "cx-symptom-workaround-map": "Error workaround KB handoff",
    "cx-tam-weekly-health-packet": "TAM weekly health packet",
    "cx-tax-exempt-cert-expiry-qa": "Tax cert expiry state audit",
    "cx-team-oncall-capacity-math": "Squad net feature days",
    "cx-techdebt-payoff-roi-rank": "Tech debt payback rank",
    "cx-telecom-loa-porting-audit": "LOA porting field mismatch",
    "cx-telemetry-drop-zscore-qa": "Telemetry drop z-score alert",
    "cx-tenant-tier-gm-waterfall": "Plan tier gross margin",
    "cx-territory-handoff-opp-map": "Territory handoff split credit",
    "cx-territory-tam-balance-audit": "Territory TAM balance spread",
    "cx-ticket-dep-dag-blocker": "Ticket dependency blocker chain",
    "cx-ticket-form-dep-graph-lint": "Form field visibility DAG",
    "cx-ticket-intent-subcat-route": "Intent subcategory routing",
    "cx-ticket-lang-pod-route": "Language pod routing fallback",
    "cx-ticket-pii-retention-purge": "Ticket retention purge list",
    "cx-ticket-sentiment-delta": "Ticket sentiment recovery delta",
}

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
    cue = None
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        stripped = BULLET_RE.sub("", raw.strip())
        if stripped.lower().startswith("task:"):
            if cue is not None:
                raise CardError("the brief needs exactly one Task line")
            cue = stripped.split(":", 1)[1].strip()
            continue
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
    return pairs, cue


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


def _check_signature(task_id: str, pairs) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _check_cue(task_id: str, cue) -> None:
    if cue is None:
        raise CardError("the card needs one Task line with the brief cue")
    if cue != CUES[task_id]:
        raise CardError("the Task line must copy the brief cue exactly")


def _joined(values) -> str:
    return " ".join(values) if values else "NONE"


def _entity_date(pairs):
    entity = _one(pairs, "Entity")
    stamp = _date(_one(pairs, "Date"), "Date")
    return entity, stamp


def _head(values):
    return values[0] if values else "NONE"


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
    pairs, cue = _parse_lines(card["lines"])
    _check_signature(task_id, pairs)
    _check_cue(task_id, cue)
    answer = SOLVERS[task_id](pairs)
    lines = [f"{label}: {value}" for label, value in answer]
    return json.dumps(
        {"task_id": task_id, "lines": lines, "proof": _proof(task_id, lines)},
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )


def main(argv=None) -> int:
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
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one JSON card with task_id and a lines array.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
