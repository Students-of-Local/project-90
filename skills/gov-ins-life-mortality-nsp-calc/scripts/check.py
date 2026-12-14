#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-ins-life-mortality-nsp-calc skill.

Layer 1 (runtime): sees ONLY case["input"] and the candidate output. It parses
both, recomputes the answer with the twenty dedicated solvers, compares every
row without printing expected values, grounds copied entity, date and id fields
verbatim in the brief, and checks domain invariants.

Layer 2 (grade): runs Layer 1 and then one dedicated grader per task that checks
the exact expected tie-outs, the proof digest and the task invariants.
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

# ==== shared core begin ====
TASK_IDS = (
    "gov-ins-life-mortality-nsp-calc",
    "gov-ins-life-reg60-replacement",
    "gov-ins-loss-date-policy-period",
    "gov-ins-lossrun-crosswalk-diff",
    "gov-ins-lossrun-net-incurred-qa",
    "gov-ins-ltd-ssdi-offset-benefit",
    "gov-ins-marine-cargo-transit-chk",
    "gov-ins-med-bill-fee-reprice",
    "gov-ins-medicare-partd-notice",
    "gov-ins-medpay-pip-lien-offset",
    "gov-ins-mga-profit-commission",
    "gov-ins-mortgagee-escrow-release",
    "gov-ins-multi-claimant-limit-pro",
    "gov-ins-mutual-policy-dividend",
    "gov-ins-ncci-emr-primary-excess",
    "gov-ins-nfip-vs-private-flood",
    "gov-ins-nipr-state-loa-matrix",
    "gov-ins-ofac-sdn-screen-audit",
    "gov-ins-onlevel-parallelogram",
    "gov-ins-op-3trade-threshold-chk",
)

CUES = {
    "gov-ins-life-mortality-nsp-calc": "Life NSP premium",
    "gov-ins-life-reg60-replacement": "Reg 60 replacement QA",
    "gov-ins-loss-date-policy-period": "Loss date term match",
    "gov-ins-lossrun-crosswalk-diff": "Loss run crosswalk",
    "gov-ins-lossrun-net-incurred-qa": "Loss run incurred tie",
    "gov-ins-ltd-ssdi-offset-benefit": "LTD SSDI offset",
    "gov-ins-marine-cargo-transit-chk": "Marine cargo limits",
    "gov-ins-med-bill-fee-reprice": "Fee schedule reprice",
    "gov-ins-medicare-partd-notice": "Part D creditable",
    "gov-ins-medpay-pip-lien-offset": "PIP lien offset",
    "gov-ins-mga-profit-commission": "MGA sliding scale",
    "gov-ins-mortgagee-escrow-release": "Mortgagee draw release",
    "gov-ins-multi-claimant-limit-pro": "Claimant limit prorate",
    "gov-ins-mutual-policy-dividend": "Mutual dividend tier",
    "gov-ins-ncci-emr-primary-excess": "NCCI EMR split",
    "gov-ins-nfip-vs-private-flood": "Flood quote compare",
    "gov-ins-nipr-state-loa-matrix": "Producer LOA gate",
    "gov-ins-ofac-sdn-screen-audit": "OFAC payee screen",
    "gov-ins-onlevel-parallelogram": "On-level area weights",
    "gov-ins-op-3trade-threshold-chk": "O&P trade threshold",
}

REQUIRED = {
    "gov-ins-life-mortality-nsp-calc": ("Task", "Entity", "Terms", "Mortality"),
    "gov-ins-life-reg60-replacement": ("Task", "Entity", "Repl", "Contracts"),
    "gov-ins-loss-date-policy-period": ("Task", "Entity", "Tz", "Losses"),
    "gov-ins-lossrun-crosswalk-diff": ("Task", "Entity", "Snapshot", "Runs"),
    "gov-ins-lossrun-net-incurred-qa": ("Task", "Entity", "Aging", "Rows"),
    "gov-ins-ltd-ssdi-offset-benefit": ("Task", "Entity", "Ltd", "Disability"),
    "gov-ins-marine-cargo-transit-chk": ("Task", "Entity", "Cover", "Shipments"),
    "gov-ins-med-bill-fee-reprice": ("Task", "Entity", "Schedule", "Lines"),
    "gov-ins-medicare-partd-notice": ("Task", "Entity", "Plan", "Notices"),
    "gov-ins-medpay-pip-lien-offset": ("Task", "Entity", "Settle", "Bills"),
    "gov-ins-mga-profit-commission": ("Task", "Entity", "Program", "Corridors"),
    "gov-ins-mortgagee-escrow-release": ("Task", "Entity", "Escrow", "Draws"),
    "gov-ins-multi-claimant-limit-pro": ("Task", "Entity", "Limits", "Verdicts"),
    "gov-ins-mutual-policy-dividend": ("Task", "Entity", "Policy", "Tiers"),
    "gov-ins-ncci-emr-primary-excess": ("Task", "Entity", "Class", "Claims"),
    "gov-ins-nfip-vs-private-flood": ("Task", "Entity", "Risk", "Offers"),
    "gov-ins-nipr-state-loa-matrix": ("Task", "Entity", "Bind", "Producers"),
    "gov-ins-ofac-sdn-screen-audit": ("Task", "Entity", "Screen", "Screens"),
    "gov-ins-onlevel-parallelogram": ("Task", "Entity", "Rates", "Premiums"),
    "gov-ins-op-3trade-threshold-chk": ("Task", "Entity", "OpPolicy", "Trades"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
SKIP_LABELS = {"task_id", "task id"}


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


def _ymd(text: str, label: str) -> datetime.date:
    token = text.strip()
    if re.fullmatch(r"\d{6}", token):
        return datetime.date(2000 + int(token[:2]), int(token[2:4]), int(token[4:6]))
    return _date(token, label)


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _cents(value: Decimal) -> str:
    return str(int(_q(value, 0)))


def _div(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a ratio needs a non-zero denominator")
    with localcontext() as ctx:
        ctx.prec = 40
        return part / whole


def _ratio(part: Decimal, whole: Decimal) -> Decimal:
    return Decimal(100) * _div(part, whole)


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


TOP_LABELS = frozenset(_norm(label) for labels in REQUIRED.values() for label in labels)
CUE_BY_NORM = {_norm(cue): cue for cue in CUES.values()}
ENTITY_RE = re.compile(r"^([^|]+?)\s*\|\s*(?:Date:\s*)?(\d{4}-\d{2}-\d{2})$")


def _strip_bullet(text: str) -> str:
    entry = text.strip()
    for bullet in ("- ", "* ", "\u2022 "):
        if entry.startswith(bullet):
            return entry[len(bullet):].strip()
    return entry


def _key_value(text: str) -> tuple[str, str] | None:
    entry = _strip_bullet(text)
    match = LINE_RE.match(entry) or EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    if _norm(label) in SKIP_LABELS:
        return None
    return label, match.group(2).strip()


def _canon_cue(value: str) -> str:
    token = _norm(value)
    if token in CUE_BY_NORM:
        return CUE_BY_NORM[token]
    for task_id in TASK_IDS:
        if token == _norm(task_id):
            return CUES[task_id]
    return value.strip()


def _natural_cue(text: str) -> tuple[str, str] | None:
    cue = CUE_BY_NORM.get(_norm(_strip_bullet(text)))
    if cue is None:
        return None
    return "Task", cue


def _entity_parts(text: str) -> tuple[str, str] | None:
    match = ENTITY_RE.match(text.strip())
    if match is None:
        return None
    return match.group(1).strip(), match.group(2).strip()


def _stitch(pairs: list[tuple[str, str]], text: str) -> None:
    label, value = pairs[-1]
    pairs[-1] = (label, value + " " + _strip_bullet(text))


def _physical_lines(lines: object) -> list[str]:
    if isinstance(lines, str):
        entries: list[object] = [lines]
    elif isinstance(lines, list):
        entries = lines
    else:
        raise CardError("lines must be an array of strings")
    chunks: list[str] = []
    for raw in entries:
        if not isinstance(raw, str):
            raise CardError("every lines entry must be a string")
        chunks.extend(re.split(r"[\r\n]+", raw))
    if not 1 <= len(chunks) <= 40:
        raise CardError("lines must be an array of strings")
    return chunks


def _parse_lines(lines: object, task_id: str | None = None) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for raw in _physical_lines(lines):
        text = _strip_bullet(raw)
        if not text:
            continue
        if not text.isascii():
            raise CardError("every lines entry must be ASCII")
        if "<" in text or ">" in text:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        if LINE_RE.match(text):
            parsed = _key_value(text)
            if parsed is None:
                continue
            label, value = parsed
            pairs.append(("Task", _canon_cue(value)) if _norm(label) == "task" else parsed)
            continue
        if EQ_RE.match(text):
            parsed = _key_value(text)
            if parsed is None:
                continue
            if pairs and _norm(parsed[0]) not in TOP_LABELS:
                _stitch(pairs, text)
            else:
                pairs.append(parsed)
            continue
        cue = _natural_cue(text)
        if cue is not None:
            pairs.append(cue)
            continue
        if _entity_parts(text) is not None:
            pairs.append(("Entity", text))
            continue
        if pairs and pairs[-1][1].rstrip().endswith((";", ",")):
            _stitch(pairs, text)
    if not pairs:
        raise CardError("the card has no KEY: value row")
    if task_id is not None and task_id in REQUIRED:
        if not any(_norm(name) == "task" for name, _ in pairs):
            rest = frozenset(_norm(name) for name, _ in pairs)
            want = frozenset(_norm(name) for name in REQUIRED[task_id] if _norm(name) != "task")
            if rest == want:
                pairs.insert(0, ("Task", CUES[task_id]))
    return pairs


def _one(pairs: list[tuple[str, str]], label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _fields(text: str, sep: str = " ") -> dict[str, str]:
    tokens = text.split(sep) if sep != " " else text.split()
    out: dict[str, str] = {}
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise CardError("a row must hold key=value pairs")
        key, value = token.split("=", 1)
        key = key.strip().lower()
        if not key or not value.strip() or key in out:
            raise CardError("a row needs one non-empty key=value pair per field")
        out[key] = value.strip()
    if not out:
        raise CardError("a row needs at least one key=value pair")
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _rows(pairs: list[tuple[str, str]], label: str) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        out.append(chunk.split())
    if not out:
        raise CardError(f"{label} must hold at least one row")
    return out


def _recs(pairs: list[tuple[str, str]], label: str, width: int) -> list[list[str]]:
    out: list[list[str]] = []
    for tokens in _rows(pairs, label):
        if len(tokens) != width:
            raise CardError(f"{label} rows must hold {width} fields")
        out.append(tokens)
    return out


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, datetime.date]:
    found: list[tuple[str, str]] = []
    for _name, value in pairs:
        parts = _entity_parts(value)
        if parts is not None:
            found.append(parts)
    if len(found) != 1:
        raise CardError("the Entity line must hold Entity: name | Date: YYYY-MM-DD")
    name, date_text = found[0]
    if not name:
        raise CardError("the Entity line must hold a name before the date")
    return name, _date(date_text, "Date")


def _head(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    return [("entity", name), ("date", day.isoformat())]


def _cue(pairs: list[tuple[str, str]]) -> str:
    return _one(pairs, "Task")


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        if _cue(pairs) != CUES[task_id]:
            for other in TASK_IDS:
                if other != task_id and _cue(pairs) == CUES[other]:
                    raise CardError(f"set task_id to {other}")
            raise CardError("the Task line must repeat the cue printed in the brief")
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _apportion(total: int, weights: list[Decimal]) -> list[int]:
    if total < 0:
        raise CardError("the apportioned total must be zero or above")
    size = len(weights)
    pooled = sum(weights)
    if size == 0 or pooled <= 0:
        raise CardError("an apportionment needs a positive weight")
    with localcontext() as ctx:
        ctx.prec = 40
        exact = [Decimal(total) * weight / pooled for weight in weights]
    base = [int(value) for value in exact]
    rest = total - sum(base)
    order = sorted(range(size), key=lambda index: (-(exact[index] - base[index]), index))
    for slot in range(rest):
        base[order[slot % size]] += 1
    return base


# ==== shared core end ====


def _solve_nsp(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    terms = _fields(_one(pairs, "Terms"), ";")
    _need(terms, ("age", "rate", "term", "benefit"))
    age = _int(terms["age"], "Terms")
    rate = _dec(terms["rate"], "Terms")
    term = _int(terms["term"], "Terms")
    benefit = _int(terms["benefit"], "Terms")
    if age < 0 or term < 1 or benefit <= 0 or not Decimal(0) < rate < Decimal(1):
        raise CardError("Terms need a zero or above age, a positive term and benefit, and a rate under one")
    table: dict[int, Decimal] = {}
    for raw_age, raw_q in _recs(pairs, "Mortality", 2):
        x = _int(raw_age, "Mortality")
        q = _dec(raw_q, "Mortality")
        if x in table or not Decimal(0) < q < Decimal(1):
            raise CardError("Mortality needs one qx under one per age")
        table[x] = q
    if any(age + step not in table for step in range(term)):
        raise CardError("Mortality must hold one qx row for every policy year in the term")
    survival = Decimal(1)
    apv = Decimal(0)
    one = Decimal(1)
    for step in range(term):
        q = table[age + step]
        discount = _div(one, (one + rate) ** (step + 1))
        apv += discount * survival * q
        survival *= one - q
    return _head(pairs) + [
        ("age", str(age)),
        ("term", str(term)),
        ("issue_qx", _s(table[age], 5)),
        ("surv_term", _s(survival, 6)),
        ("apv", _s(apv, 6)),
        ("nsp_cents", _cents(apv * Decimal(benefit * 100))),
    ]


def _solve_reg60(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    repl = _fields(_one(pairs, "Repl"), ";")
    _need(repl, ("exchange", "notice", "compare"))
    exchange = repl["exchange"]
    notice = repl["notice"]
    compare = repl["compare"]
    contracts: dict[str, tuple[int, int]] = {}
    for cid, raw_sc, raw_db in _recs(pairs, "Contracts", 3):
        key = cid.lower()
        if key not in {"existing", "proposed"} or key in contracts:
            raise CardError("Contracts must hold one existing and one proposed row")
        sc, db = _int(raw_sc, "Contracts"), _int(raw_db, "Contracts")
        if sc < 0 or db <= 0:
            raise CardError("Contracts need a surrender charge at zero or above and a positive death benefit")
        contracts[key] = (sc, db)
    if set(contracts) != {"existing", "proposed"}:
        raise CardError("Contracts must hold one existing and one proposed row")
    old_sc, old_db = contracts["existing"]
    new_sc, new_db = contracts["proposed"]
    faults = 0
    if exchange != "1035":
        faults += 1
    if notice != "yes":
        faults += 1
    if compare != "yes":
        faults += 1
    if new_db < old_db:
        faults += 1
    db_delta = (new_db - old_db) * 100
    sc_delta = (new_sc - old_sc) * 100
    return _head(pairs) + [
        ("exchange", exchange),
        ("sc_delta_cents", str(sc_delta)),
        ("db_delta_cents", str(db_delta)),
        ("lower_db", "yes" if new_db < old_db else "no"),
        ("faults", str(faults)),
        ("verdict", "PASS" if faults == 0 else "FAIL"),
    ]


def _solve_loss_date(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    tz = _fields(_one(pairs, "Tz"), ";")
    _need(tz, ("zone", "eff", "exp"))
    if not tz["zone"]:
        raise CardError("Tz needs a non-empty zone")
    effective = _date(tz["eff"], "Tz")
    expiration = _date(tz["exp"], "Tz")
    if expiration <= effective:
        raise CardError("Tz expiration must fall after the effective date")
    start = datetime.datetime.combine(effective, datetime.time(0, 1))
    end = datetime.datetime.combine(expiration, datetime.time(0, 1))
    losses: list[tuple[str, datetime.datetime]] = []
    for lid, stamp in _recs(pairs, "Losses", 2):
        try:
            moment = datetime.datetime.fromisoformat(stamp)
        except ValueError as exc:
            raise CardError("Losses stamps must be ISO local date and time") from exc
        losses.append((lid, moment))
    covered = 0
    first_bad = "NONE"
    for lid, moment in losses:
        if start <= moment < end:
            covered += 1
        elif first_bad == "NONE":
            first_bad = lid
    lapsed = len(losses) - covered
    return _head(pairs) + [
        ("zone", tz["zone"]),
        ("losses", str(len(losses))),
        ("covered", str(covered)),
        ("lapsed", str(lapsed)),
        ("first_bad", first_bad),
        ("verdict", "IN_TERM" if lapsed == 0 else "OUT_OF_TERM"),
    ]


def _solve_loss_crosswalk(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    snap = _fields(_one(pairs, "Snapshot"), ";")
    _need(snap, ("prior", "current"))
    prior_date = _date(snap["prior"], "Snapshot")
    current_date = _date(snap["current"], "Snapshot")
    if current_date <= prior_date:
        raise CardError("Snapshot current must fall after prior")
    rows: list[tuple[str, int, int, str, str]] = []
    seen: set[str] = set()
    for cid, raw_prior, raw_current, prior_status, current_status in _recs(pairs, "Runs", 5):
        if cid in seen:
            raise CardError("Runs must hold one row per claim number")
        seen.add(cid)
        if prior_status not in {"open", "closed"} or current_status not in {"open", "closed"}:
            raise CardError("Runs statuses must be open or closed")
        before, after = _int(raw_prior, "Runs"), _int(raw_current, "Runs")
        if before < 0 or after < 0:
            raise CardError("Runs incurred amounts must be zero or above")
        rows.append((cid, before, after, prior_status, current_status))
    adverse = sum(1 for _c, before, after, _p, _s in rows if after > before)
    reopened = sum(1 for _c, _b, _a, p, s in rows if p == "closed" and s == "open")
    closed = sum(1 for _c, _b, _a, p, s in rows if p == "open" and s == "closed")
    ranked = sorted(rows, key=lambda row: (-(row[2] - row[1]), row[0]))
    worst_id = ranked[0][0] if ranked else "NONE"
    total_dev = sum(after - before for _c, before, after, _p, _s in rows)
    return _head(pairs) + [
        ("claims", str(len(rows))),
        ("adverse", str(adverse)),
        ("reopened", str(reopened)),
        ("closed", str(closed)),
        ("worst_id", worst_id),
        ("total_dev_cents", str(total_dev)),
        ("verdict", "ADVERSE" if adverse else "STABLE"),
    ]


def _solve_incurred(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    aging = _fields(_one(pairs, "Aging"), ";")
    _need(aging, ("stale_days", "tolerance"))
    stale_days = _int(aging["stale_days"], "Aging")
    tolerance = _int(aging["tolerance"], "Aging")
    if stale_days < 0 or tolerance != 0:
        raise CardError("Aging needs a zero or above stale window and a zero tolerance")
    row_count = 0
    tied = 0
    untied = 0
    stale = 0
    worst_id = "NONE"
    total = 0
    for cid, paid_ind, paid_med, paid_alae, reserve, recoveries, incurred, age in _recs(pairs, "Rows", 8):
        values = [_int(paid_ind, "Rows"), _int(paid_med, "Rows"), _int(paid_alae, "Rows"),
                  _int(reserve, "Rows"), _int(recoveries, "Rows"), _int(incurred, "Rows"),
                  _int(age, "Rows")]
        if any(value < 0 for value in values):
            raise CardError("Rows amounts and report ages must be zero or above")
        pi, pm, pa, res, rec, inc, age_days = values
        row_count += 1
        if pi + pm + pa + res - rec == inc:
            tied += 1
        else:
            untied += 1
            if worst_id == "NONE":
                worst_id = cid
        if age_days > stale_days:
            stale += 1
        total += inc
    return _head(pairs) + [
        ("rows", str(row_count)),
        ("tied", str(tied)),
        ("untied", str(untied)),
        ("stale", str(stale)),
        ("worst_id", worst_id),
        ("total_cents", str(total)),
        ("verdict", "TIE" if untied == 0 and stale == 0 else "REVIEW"),
    ]


def _solve_ltd(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    ltd = _fields(_one(pairs, "Ltd"), ";")
    _need(ltd, ("salary", "cap", "elim", "floor"))
    salary = _int(ltd["salary"], "Ltd")
    cap = _dec(ltd["cap"], "Ltd")
    elimination = _int(ltd["elim"], "Ltd")
    floor = _int(ltd["floor"], "Ltd")
    if salary <= 0 or not Decimal(0) < cap <= Decimal(100) or elimination < 0 or floor < 0:
        raise CardError("Ltd needs a positive salary, a cap in one to one hundred, and zero or above days and floor")
    eligible = 0
    paid = 0
    gross_total = 0
    offset_total = 0
    net_total = 0
    floored = 0
    for _cid, raw_days, raw_ssdi, raw_wc in _recs(pairs, "Disability", 4):
        days = _int(raw_days, "Disability")
        ssdi = _int(raw_ssdi, "Disability")
        wc = _int(raw_wc, "Disability")
        if days < 0 or ssdi < 0 or wc < 0:
            raise CardError("Disability days and offsets must be zero or above")
        if days < elimination:
            continue
        eligible += 1
        gross = _q(Decimal(salary) * cap, 0)
        offset = Decimal((ssdi + wc) * 100)
        net = max(Decimal(floor * 100), gross - offset)
        if gross - offset < floor * 100:
            floored += 1
        gross_total += int(gross)
        offset_total += int(offset)
        net_total += int(net)
        paid += 1
    return _head(pairs) + [
        ("eligible", str(eligible)),
        ("paid", str(paid)),
        ("gross_cents", str(gross_total)),
        ("offset_cents", str(offset_total)),
        ("net_cents", str(net_total)),
        ("floored", str(floored)),
        ("verdict", "PAY" if paid else "REVIEW"),
    ]


def _solve_marine(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    cover = _fields(_one(pairs, "Cover"), ";")
    _need(cover, ("per_conv", "warehouse_days", "route"))
    per_conv = _int(cover["per_conv"], "Cover")
    warehouse_cap = _int(cover["warehouse_days"], "Cover")
    route = cover["route"]
    if per_conv <= 0 or warehouse_cap < 0 or not route:
        raise CardError("Cover needs a positive per-conveyance limit, a zero or above warehouse cap and a route")
    over_limit = 0
    over_days = 0
    bad_route = 0
    for _sid, raw_value, raw_days, shipment_route in _recs(pairs, "Shipments", 4):
        value = _int(raw_value, "Shipments")
        days = _int(raw_days, "Shipments")
        if value < 0 or days < 0:
            raise CardError("Shipments value and storage days must be zero or above")
        if value > per_conv:
            over_limit += 1
        if days > warehouse_cap:
            over_days += 1
        if shipment_route != route:
            bad_route += 1
    faults = over_limit + over_days + bad_route
    return _head(pairs) + [
        ("shipments", str(len(_recs(pairs, "Shipments", 4)))),
        ("over_limit", str(over_limit)),
        ("over_days", str(over_days)),
        ("bad_route", str(bad_route)),
        ("faults", str(faults)),
        ("verdict", "BIND" if faults == 0 else "DECLINE"),
    ]


def _solve_reprice(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    schedule = _fields(_one(pairs, "Schedule"), ";")
    _need(schedule, ("dup", "tolerance"))
    if schedule["dup"] != "zero" or _int(schedule["tolerance"], "Schedule") != 0:
        raise CardError("Schedule needs dup=zero and tolerance=0")
    seen: set[tuple[str, str]] = set()
    billed_total = 0
    allowed_total = 0
    dupes = 0
    lines = 0
    for _lid, cpt, raw_billed, raw_allowed, day in _recs(pairs, "Lines", 5):
        billed = _int(raw_billed, "Lines")
        allowed_max = _int(raw_allowed, "Lines")
        if billed < 0 or allowed_max < 0:
            raise CardError("Lines amounts must be zero or above")
        key = (cpt, day)
        if key in seen:
            allowed = 0
            dupes += 1
        else:
            seen.add(key)
            allowed = min(billed, allowed_max)
        billed_total += billed
        allowed_total += allowed
        lines += 1
    return _head(pairs) + [
        ("lines", str(lines)),
        ("dupes", str(dupes)),
        ("billed_cents", str(billed_total)),
        ("allowed_cents", str(allowed_total)),
        ("savings_cents", str(billed_total - allowed_total)),
        ("verdict", "REPRICED" if billed_total > allowed_total else "CLEAN"),
    ]


def _solve_partd(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    plan = _fields(_one(pairs, "Plan"), ";")
    _need(plan, ("ded", "coins", "oop", "bd", "bc", "bo", "yr"))
    ded = _dec(plan["ded"], "Plan")
    coins = _dec(plan["coins"], "Plan")
    oop = _dec(plan["oop"], "Plan")
    bench_ded = _dec(plan["bd"], "Plan")
    bench_coins = _dec(plan["bc"], "Plan")
    bench_oop = _dec(plan["bo"], "Plan")
    year = _int(plan["yr"], "Plan")
    if min(ded, coins, oop, bench_ded, bench_coins, bench_oop) < 0:
        raise CardError("Plan cost sharing values must be zero or above")
    creditable = ded <= bench_ded and coins <= bench_coins and oop <= bench_oop
    year_end = datetime.date(year, 12, 31)
    cms_deadline = year_end + datetime.timedelta(days=60)
    employee_deadline = datetime.date(year - 1, 10, 15)
    cms_late = 0
    emp_late = 0
    for nid, raw_day in _recs(pairs, "Notices", 2):
        day = _date(raw_day, "Notices")
        if nid.upper().startswith("CMS"):
            if day > cms_deadline:
                cms_late += 1
        elif nid.upper().startswith("EMP"):
            if day > employee_deadline:
                emp_late += 1
        else:
            raise CardError("Notices ids must start with CMS or EMP")
    if not creditable:
        verdict = "NONCREDITABLE"
    elif cms_late or emp_late:
        verdict = "REVIEW"
    else:
        verdict = "CREDITABLE"
    return _head(pairs) + [
        ("creditable", "yes" if creditable else "no"),
        ("cms_late", str(cms_late)),
        ("emp_late", str(emp_late)),
        ("late", str(cms_late + emp_late)),
        ("verdict", verdict),
    ]


def _solve_pip_lien(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    settle = _fields(_one(pairs, "Settle"), ";")
    _need(settle, ("gross", "lien", "fee"))
    gross = _int(settle["gross"], "Settle")
    lien = _int(settle["lien"], "Settle")
    fee = _dec(settle["fee"], "Settle")
    if gross < 0 or lien < 0 or not Decimal(0) <= fee <= Decimal(100):
        raise CardError("Settle needs zero or above gross and lien and a fee between zero and one hundred")
    billed_total = 0
    pip_paid = 0
    bills = 0
    for _bid, raw_billed, raw_paid in _recs(pairs, "Bills", 3):
        billed = _int(raw_billed, "Bills")
        paid = _int(raw_paid, "Bills")
        if billed < 0 or paid < 0 or paid > billed:
            raise CardError("Bills need zero or above amounts with paid no higher than billed")
        billed_total += billed
        pip_paid += paid
        bills += 1
    gross_cents = Decimal(gross * 100)
    fee_cents = _q(gross_cents * fee / Decimal(100), 0)
    lien_paid = _q(Decimal(lien * 100) * (Decimal(100) - fee) / Decimal(100), 0)
    net = gross_cents - fee_cents - lien_paid
    return _head(pairs) + [
        ("bills", str(bills)),
        ("pip_paid_cents", str(pip_paid)),
        ("billed_cents", str(billed_total)),
        ("fee_cents", _cents(fee_cents)),
        ("lien_paid_cents", _cents(lien_paid)),
        ("net_cents", _cents(net)),
        ("verdict", "OK" if net >= 0 and lien_paid <= lien * 100 else "SHORT"),
    ]


def _solve_mga(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    program = _fields(_one(pairs, "Program"), ";")
    _need(program, ("nep", "loss", "prov", "carry"))
    nep = _int(program["nep"], "Program")
    loss = _int(program["loss"], "Program")
    prov = _dec(program["prov"], "Program")
    carry = _int(program["carry"], "Program")
    if nep <= 0 or loss < 0 or not Decimal(0) <= prov <= Decimal(100) or carry < 0:
        raise CardError("Program needs a positive NEP, zero or above loss and carry, and a provisional percent in range")
    corridors: list[tuple[Decimal, Decimal]] = []
    for raw_ceiling, raw_pct in _recs(pairs, "Corridors", 2):
        ceiling = _dec(raw_ceiling, "Corridors")
        pct = _dec(raw_pct, "Corridors")
        if pct < 0:
            raise CardError("Corridors profit percents must be zero or above")
        if corridors and ceiling <= corridors[-1][0]:
            raise CardError("Corridors loss-ratio ceilings must increase")
        corridors.append((ceiling, pct))
    lr = _ratio(Decimal(loss), Decimal(nep))
    if lr <= corridors[0][0]:
        profit_pct = corridors[0][1]
    elif lr > corridors[-1][0]:
        profit_pct = Decimal(0)
    else:
        profit_pct = Decimal(0)
        for index in range(len(corridors) - 1):
            low, high = corridors[index], corridors[index + 1]
            if low[0] < lr <= high[0]:
                share = _div(lr - low[0], high[0] - low[0])
                profit_pct = low[1] + share * (high[1] - low[1])
                break
    profit_gross = _q(Decimal(nep) * profit_pct / Decimal(100), 0)
    profit_net = max(Decimal(0), profit_gross - carry)
    prov_cents = _q(Decimal(nep) * prov / Decimal(100), 0)
    final = prov_cents + profit_net
    return _head(pairs) + [
        ("loss_ratio", _s(lr, 4)),
        ("profit_pct", _s(profit_pct, 2)),
        ("prov_cents", _cents(prov_cents)),
        ("profit_cents", _cents(profit_net)),
        ("final_cents", _cents(final)),
        ("verdict", "PROFIT" if profit_net > 0 else "NO_PROFIT"),
    ]


def _solve_mortgagee(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    escrow = _fields(_one(pairs, "Escrow"), ";")
    _need(escrow, ("held", "waiver"))
    held = _int(escrow["held"], "Escrow")
    waiver = escrow["waiver"]
    if held < 0 or waiver not in {"yes", "no"}:
        raise CardError("Escrow needs a zero or above held amount and a yes or no waiver")
    draws = 0
    released = 0
    blocked = 0
    for stage, raw_pct, complete in _recs(pairs, "Draws", 3):
        pct = _dec(raw_pct, "Draws")
        if not Decimal(0) <= pct <= Decimal(100) or complete not in {"yes", "no"}:
            raise CardError("Draws needs a percent in range and a yes or no completion")
        draws += 1
        if complete != "yes":
            continue
        if stage.upper() == "FINAL" and waiver != "yes":
            blocked += 1
            continue
        released += int(_q(Decimal(held) * pct / Decimal(100), 0))
    retainage = held - released
    verdict = "RELEASE" if blocked == 0 and released > 0 else "HOLD"
    return _head(pairs) + [
        ("draws", str(draws)),
        ("released_cents", str(released)),
        ("retainage_cents", str(retainage)),
        ("blocked", str(blocked)),
        ("verdict", verdict),
    ]


def _solve_claimant_limits(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    limits = _fields(_one(pairs, "Limits"), ";")
    _need(limits, ("per_person", "per_occ"))
    per_person = _int(limits["per_person"], "Limits")
    per_occ = _int(limits["per_occ"], "Limits")
    if per_person <= 0 or per_occ <= 0 or per_person > per_occ:
        raise CardError("Limits need positive caps with per_person no higher than per_occ")
    ids: list[str] = []
    capped: list[int] = []
    for cid, raw_award in _recs(pairs, "Verdicts", 2):
        award = _int(raw_award, "Verdicts")
        if award < 0:
            raise CardError("Verdicts awards must be zero or above")
        ids.append(cid)
        capped.append(min(award, per_person))
    capped_total = sum(capped)
    prorated = capped_total > per_occ
    if prorated:
        paid = _apportion(per_occ, [Decimal(value) for value in capped])
    else:
        paid = capped
    paid_total = sum(paid)
    ranked = sorted(range(len(ids)), key=lambda index: (-paid[index], ids[index]))
    largest_id = ids[ranked[0]] if ranked else "NONE"
    return _head(pairs) + [
        ("claimants", str(len(ids))),
        ("capped_total_cents", str(capped_total)),
        ("paid_total_cents", str(paid_total)),
        ("prorated", "yes" if prorated else "no"),
        ("largest_id", largest_id),
        ("verdict", "PRORATED" if prorated else "PAID"),
    ]


def _solve_dividend(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    policy = _fields(_one(pairs, "Policy"), ";")
    _need(policy, ("premium", "min_prem", "loss"))
    premium = _int(policy["premium"], "Policy")
    min_prem = _int(policy["min_prem"], "Policy")
    loss = _int(policy["loss"], "Policy")
    if premium <= 0 or min_prem < 0 or loss < 0:
        raise CardError("Policy needs a positive premium and zero or above minimum and loss")
    tiers: list[tuple[Decimal, Decimal]] = []
    for raw_ceiling, raw_pct in _recs(pairs, "Tiers", 2):
        ceiling = _dec(raw_ceiling, "Tiers")
        pct = _dec(raw_pct, "Tiers")
        if pct < 0:
            raise CardError("Tiers percents must be zero or above")
        if tiers and ceiling <= tiers[-1][0]:
            raise CardError("Tiers loss-ratio ceilings must increase")
        tiers.append((ceiling, pct))
    ratio = _ratio(Decimal(loss), Decimal(premium))
    qualified = premium >= min_prem
    tier_pct = Decimal(0)
    if qualified:
        for ceiling, pct in tiers:
            if ratio <= ceiling:
                tier_pct = pct
                break
    dividend = _q(Decimal(premium) * tier_pct / Decimal(100), 0)
    return _head(pairs) + [
        ("premium_cents", str(premium * 100)),
        ("loss_ratio", _s(ratio, 4)),
        ("tier_pct", _s(tier_pct, 2)),
        ("dividend_cents", _cents(dividend)),
        ("qualified", "yes" if qualified else "no"),
        ("verdict", "PAID" if dividend > 0 else "NONE"),
    ]


def _solve_emr(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    policy = _fields(_one(pairs, "Class"), ";")
    _need(policy, ("payroll", "elr", "dratio", "split", "w"))
    payroll = _int(policy["payroll"], "Class")
    elr = _dec(policy["elr"], "Class")
    dratio = _dec(policy["dratio"], "Class")
    split = _int(policy["split"], "Class")
    weight = _dec(policy["w"], "Class")
    if payroll <= 0 or elr < 0 or not Decimal(0) <= dratio <= Decimal(100) or split < 0 or not Decimal(0) <= weight <= Decimal(1):
        raise CardError("Class needs positive payroll and split, a bounded D-ratio and a weight in zero to one")
    expected = Decimal(payroll) * elr / Decimal(100)
    expected_primary = expected * dratio / Decimal(100)
    expected_excess = expected - expected_primary
    actual_primary = Decimal(0)
    actual_excess = Decimal(0)
    claims = 0
    for _cid, raw_amount in _recs(pairs, "Claims", 2):
        amount = _dec(raw_amount, "Claims")
        if amount < 0:
            raise CardError("Claims amounts must be zero or above")
        actual_primary += min(amount, Decimal(split))
        actual_excess += max(Decimal(0), amount - Decimal(split))
        claims += 1
    denominator = expected_primary + expected_excess
    numerator = actual_primary + weight * actual_excess + expected_excess
    emr = _div(numerator, denominator)
    return _head(pairs) + [
        ("claims", str(claims)),
        ("expected_cents", _cents(expected * 100)),
        ("primary_cents", _cents(actual_primary * 100)),
        ("excess_cents", _cents(actual_excess * 100)),
        ("emr", _s(emr, 3)),
        ("verdict", "DEBIT" if emr > 1 else ("CREDIT" if emr < 1 else "NEUTRAL")),
    ]


def _solve_flood(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    risk = _fields(_one(pairs, "Risk"), ";")
    _need(risk, ("res", "days", "bld", "cnt"))
    residential = risk["res"]
    days = _int(risk["days"], "Risk")
    req_bld = _int(risk["bld"], "Risk")
    req_cnt = _int(risk["cnt"], "Risk")
    if residential not in {"yes", "no"} or days < 0 or req_bld < 0 or req_cnt < 0:
        raise CardError("Risk needs a yes or no residential flag, zero or above days and requested limits")
    cap_bld = 250000 if residential == "yes" else 500000
    cap_cnt = 100000 if residential == "yes" else 500000
    offers = 0
    compliant = 0
    over_cap = 0
    best = "NONE"
    waits: list[int] = []
    for oid, raw_bld, raw_cnt, raw_wait in _recs(pairs, "Offers", 4):
        bld = _int(raw_bld, "Offers")
        cnt = _int(raw_cnt, "Offers")
        wait = _int(raw_wait, "Offers")
        if bld < 0 or cnt < 0 or wait < 0:
            raise CardError("Offers limits and waits must be zero or above")
        offers += 1
        is_nfip = oid.upper().startswith("NF")
        cap_ok = (not is_nfip) or (bld <= cap_bld and cnt <= cap_cnt)
        if is_nfip and not cap_ok:
            over_cap += 1
        meets = bld >= req_bld and cnt >= req_cnt
        wait_ok = days >= wait
        if cap_ok and meets and wait_ok:
            compliant += 1
            waits.append(wait)
            if best == "NONE" or oid < best:
                best = oid
    wait_days = min(waits) if waits else -1
    return _head(pairs) + [
        ("offers", str(offers)),
        ("compliant", str(compliant)),
        ("over_cap", str(over_cap)),
        ("best", best),
        ("wait_days", str(wait_days)),
        ("verdict", "ELIGIBLE" if compliant else "DECLINE"),
    ]


def _solve_license(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    bind = _fields(_one(pairs, "Bind"), ";")
    _need(bind, ("st", "loa", "day"))
    state = bind["st"]
    loa = bind["loa"]
    bind_day = _date(bind["day"], "Bind")
    wrong_state = 0
    wrong_loa = 0
    inactive = 0
    eligible = 0
    first_ok = "NONE"
    producers = 0
    for pid, raw_state, raw_loa, raw_eff, raw_exp, status in _recs(pairs, "Producers", 6):
        producers += 1
        eff = _ymd(raw_eff, "Producers")
        exp = _ymd(raw_exp, "Producers")
        if exp <= eff:
            raise CardError("Producers expiry must fall after the effective date")
        if status in {"inactive", "in", "i"}:
            inactive += 1
            continue
        if status not in {"active", "act", "a"}:
            raise CardError("Producers status must be active or inactive")
        if raw_state != state:
            wrong_state += 1
            continue
        if raw_loa != loa:
            wrong_loa += 1
            continue
        if not eff <= bind_day <= exp:
            inactive += 1
            continue
        eligible += 1
        if first_ok == "NONE":
            first_ok = pid
    return _head(pairs) + [
        ("producers", str(producers)),
        ("eligible", str(eligible)),
        ("wrong_state", str(wrong_state)),
        ("wrong_loa", str(wrong_loa)),
        ("inactive", str(inactive)),
        ("first_ok", first_ok),
        ("verdict", "BIND" if eligible else "BLOCK"),
    ]


def _solve_ofac(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    screen = _fields(_one(pairs, "Screen"), ";")
    _need(screen, ("threshold", "prepay"))
    threshold = _int(screen["threshold"], "Screen")
    prepay = screen["prepay"]
    if threshold < 0 or prepay != "yes":
        raise CardError("Screen needs a zero or above threshold and prepay=yes")
    screens = 0
    hits = 0
    cleared_hits = 0
    missing_id = 0
    for _sid, raw_score, disposition, id_ok, stamp in _recs(pairs, "Screens", 5):
        score = _int(raw_score, "Screen")
        if score < 0 or disposition not in {"hit", "cleared"} or id_ok not in {"yes", "no"} or not stamp:
            raise CardError("Screens needs a zero or above score, hit or cleared, yes or no id, and a stamp")
        screens += 1
        if disposition == "hit":
            hits += 1
        if score >= threshold and disposition == "cleared":
            cleared_hits += 1
        if id_ok != "yes":
            missing_id += 1
    return _head(pairs) + [
        ("screens", str(screens)),
        ("hits", str(hits)),
        ("cleared_hits", str(cleared_hits)),
        ("missing_id", str(missing_id)),
        ("verdict", "CLEAR" if cleared_hits == 0 and missing_id == 0 else "BLOCK"),
    ]


def _rate_month(text: str, year: int, label: str) -> tuple[int, Decimal]:
    if ":" not in text:
        raise CardError(f"{label} needs a date:pct pair")
    raw_date, raw_pct = text.rsplit(":", 1)
    day = _date(raw_date, label)
    pct = _dec(raw_pct, label)
    if pct <= Decimal(-100):
        raise CardError(f"{label} percent must stay above minus one hundred")
    month = (day.year - year) * 12 + (day.month - 1)
    return month, pct


def _area_weight(month: int) -> Decimal:
    if month <= -12:
        return Decimal(1)
    if month < 0:
        value = Decimal(month + 12)
        return Decimal(1) - value * value / Decimal(288)
    if month <= 12:
        value = Decimal(12 - month)
        return value * value / Decimal(288)
    return Decimal(0)


def _solve_onlevel(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rates = _fields(_one(pairs, "Rates"), ";")
    _need(rates, ("year", "c1", "c2"))
    year = _int(rates["year"], "Rates")
    m1, p1 = _rate_month(rates["c1"], year, "Rates")
    m2, p2 = _rate_month(rates["c2"], year, "Rates")
    if not m1 < m2:
        raise CardError("Rates c1 must fall before c2")
    w1 = _area_weight(m1)
    w2 = _area_weight(m2)
    base_w = Decimal(1) - w1
    mid_w = w1 - w2
    new_w = w2
    if min(base_w, mid_w, new_w) < 0:
        raise CardError("Rates change dates must give a non-negative area weight")
    cum1 = Decimal(1) + p1 / Decimal(100)
    cum2 = cum1 * (Decimal(1) + p2 / Decimal(100))
    factor = base_w + mid_w * cum1 + new_w * cum2
    earned = 0
    premiums = 0
    for _period, raw_amount in _recs(pairs, "Premiums", 2):
        amount = _int(raw_amount, "Premiums")
        if amount < 0:
            raise CardError("Premiums amounts must be zero or above")
        earned += amount
        premiums += 1
    return _head(pairs) + [
        ("changes", "2"),
        ("base_w", _s(base_w, 4)),
        ("mid_w", _s(mid_w, 4)),
        ("new_w", _s(new_w, 4)),
        ("onlevel", _s(factor, 6)),
        ("earned_cents", str(earned)),
        ("onlevel_cents", _cents(Decimal(earned) * factor)),
    ]


def _solve_op(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    policy = _fields(_one(pairs, "OpPolicy"), ";")
    _need(policy, ("min_trades", "op_pct"))
    min_trades = _int(policy["min_trades"], "OpPolicy")
    op_pct = _dec(policy["op_pct"], "OpPolicy")
    if min_trades < 1 or op_pct < 0:
        raise CardError("OpPolicy needs a positive minimum trade count and a zero or above percentage")
    trades = 0
    gc: dict[str, int] = {}
    for trade, raw_amount, control in _recs(pairs, "Trades", 3):
        amount = _int(raw_amount, "Trades")
        if amount < 0 or control not in {"gc", "appliance", "owner"}:
            raise CardError("Trades needs a zero or above amount and a gc, appliance or owner control")
        trades += 1
        if control == "gc":
            gc[trade] = gc.get(trade, 0) + amount
    eligible = len(gc) >= min_trades
    base = sum(gc.values()) if eligible else 0
    op = _q(Decimal(base) * op_pct / Decimal(100), 0) if eligible else Decimal(0)
    return _head(pairs) + [
        ("trades", str(trades)),
        ("gc_trades", str(len(gc))),
        ("eligible", "yes" if eligible else "no"),
        ("base_cents", str(base)),
        ("op_cents", _cents(op)),
        ("verdict", "O&P_DUE" if eligible else "NO_OP"),
    ]


SOLVERS = {
    "gov-ins-life-mortality-nsp-calc": _solve_nsp,
    "gov-ins-life-reg60-replacement": _solve_reg60,
    "gov-ins-loss-date-policy-period": _solve_loss_date,
    "gov-ins-lossrun-crosswalk-diff": _solve_loss_crosswalk,
    "gov-ins-lossrun-net-incurred-qa": _solve_incurred,
    "gov-ins-ltd-ssdi-offset-benefit": _solve_ltd,
    "gov-ins-marine-cargo-transit-chk": _solve_marine,
    "gov-ins-med-bill-fee-reprice": _solve_reprice,
    "gov-ins-medicare-partd-notice": _solve_partd,
    "gov-ins-medpay-pip-lien-offset": _solve_pip_lien,
    "gov-ins-mga-profit-commission": _solve_mga,
    "gov-ins-mortgagee-escrow-release": _solve_mortgagee,
    "gov-ins-multi-claimant-limit-pro": _solve_claimant_limits,
    "gov-ins-mutual-policy-dividend": _solve_dividend,
    "gov-ins-ncci-emr-primary-excess": _solve_emr,
    "gov-ins-nfip-vs-private-flood": _solve_flood,
    "gov-ins-nipr-state-loa-matrix": _solve_license,
    "gov-ins-ofac-sdn-screen-audit": _solve_ofac,
    "gov-ins-onlevel-parallelogram": _solve_onlevel,
    "gov-ins-op-3trade-threshold-chk": _solve_op,
}



def _seal(rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    body = json.dumps({label: value for label, value in rows}, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return rows + [("proof", digest)]


GRADE_FIELDS = {
    "gov-ins-life-mortality-nsp-calc": ("entity", "date", "age", "term", "issue_qx", "surv_term", "apv", "nsp_cents", "proof"),
    "gov-ins-life-reg60-replacement": ("entity", "date", "exchange", "sc_delta_cents", "db_delta_cents", "lower_db", "faults", "verdict", "proof"),
    "gov-ins-loss-date-policy-period": ("entity", "date", "zone", "losses", "covered", "lapsed", "first_bad", "verdict", "proof"),
    "gov-ins-lossrun-crosswalk-diff": ("entity", "date", "claims", "adverse", "reopened", "closed", "worst_id", "total_dev_cents", "verdict", "proof"),
    "gov-ins-lossrun-net-incurred-qa": ("entity", "date", "rows", "tied", "untied", "stale", "worst_id", "total_cents", "verdict", "proof"),
    "gov-ins-ltd-ssdi-offset-benefit": ("entity", "date", "eligible", "paid", "gross_cents", "offset_cents", "net_cents", "floored", "verdict", "proof"),
    "gov-ins-marine-cargo-transit-chk": ("entity", "date", "shipments", "over_limit", "over_days", "bad_route", "faults", "verdict", "proof"),
    "gov-ins-med-bill-fee-reprice": ("entity", "date", "lines", "dupes", "billed_cents", "allowed_cents", "savings_cents", "verdict", "proof"),
    "gov-ins-medicare-partd-notice": ("entity", "date", "creditable", "cms_late", "emp_late", "late", "verdict", "proof"),
    "gov-ins-medpay-pip-lien-offset": ("entity", "date", "bills", "pip_paid_cents", "billed_cents", "fee_cents", "lien_paid_cents", "net_cents", "verdict", "proof"),
    "gov-ins-mga-profit-commission": ("entity", "date", "loss_ratio", "profit_pct", "prov_cents", "profit_cents", "final_cents", "verdict", "proof"),
    "gov-ins-mortgagee-escrow-release": ("entity", "date", "draws", "released_cents", "retainage_cents", "blocked", "verdict", "proof"),
    "gov-ins-multi-claimant-limit-pro": ("entity", "date", "claimants", "capped_total_cents", "paid_total_cents", "prorated", "largest_id", "verdict", "proof"),
    "gov-ins-mutual-policy-dividend": ("entity", "date", "premium_cents", "loss_ratio", "tier_pct", "dividend_cents", "qualified", "verdict", "proof"),
    "gov-ins-ncci-emr-primary-excess": ("entity", "date", "claims", "expected_cents", "primary_cents", "excess_cents", "emr", "verdict", "proof"),
    "gov-ins-nfip-vs-private-flood": ("entity", "date", "offers", "compliant", "over_cap", "best", "wait_days", "verdict", "proof"),
    "gov-ins-nipr-state-loa-matrix": ("entity", "date", "producers", "eligible", "wrong_state", "wrong_loa", "inactive", "first_ok", "verdict", "proof"),
    "gov-ins-ofac-sdn-screen-audit": ("entity", "date", "screens", "hits", "cleared_hits", "missing_id", "verdict", "proof"),
    "gov-ins-onlevel-parallelogram": ("entity", "date", "changes", "base_w", "mid_w", "new_w", "onlevel", "earned_cents", "onlevel_cents", "proof"),
    "gov-ins-op-3trade-threshold-chk": ("entity", "date", "trades", "gc_trades", "eligible", "base_cents", "op_cents", "verdict", "proof"),
}

ECHO = {
    "gov-ins-life-mortality-nsp-calc": ("entity", "date"),
    "gov-ins-life-reg60-replacement": ("entity", "date", "exchange"),
    "gov-ins-loss-date-policy-period": ("entity", "date", "zone", "first_bad"),
    "gov-ins-lossrun-crosswalk-diff": ("entity", "date", "worst_id"),
    "gov-ins-lossrun-net-incurred-qa": ("entity", "date", "worst_id"),
    "gov-ins-ltd-ssdi-offset-benefit": ("entity", "date"),
    "gov-ins-marine-cargo-transit-chk": ("entity", "date"),
    "gov-ins-med-bill-fee-reprice": ("entity", "date"),
    "gov-ins-medicare-partd-notice": ("entity", "date"),
    "gov-ins-medpay-pip-lien-offset": ("entity", "date"),
    "gov-ins-mga-profit-commission": ("entity", "date"),
    "gov-ins-mortgagee-escrow-release": ("entity", "date"),
    "gov-ins-multi-claimant-limit-pro": ("entity", "date", "largest_id"),
    "gov-ins-mutual-policy-dividend": ("entity", "date"),
    "gov-ins-ncci-emr-primary-excess": ("entity", "date"),
    "gov-ins-nfip-vs-private-flood": ("entity", "date", "best"),
    "gov-ins-nipr-state-loa-matrix": ("entity", "date", "first_ok"),
    "gov-ins-ofac-sdn-screen-audit": ("entity", "date"),
    "gov-ins-onlevel-parallelogram": ("entity", "date"),
    "gov-ins-op-3trade-threshold-chk": ("entity", "date"),
}

RUNTIME_RULES = {
    "gov-ins-life-mortality-nsp-calc": ((), ("age", "term", "nsp_cents")),
    "gov-ins-life-reg60-replacement": (("PASS", "FAIL"), ("faults",)),
    "gov-ins-loss-date-policy-period": (("IN_TERM", "OUT_OF_TERM"), ("losses", "covered", "lapsed")),
    "gov-ins-lossrun-crosswalk-diff": (("ADVERSE", "STABLE"), ("claims", "adverse", "reopened", "closed")),
    "gov-ins-lossrun-net-incurred-qa": (("TIE", "REVIEW"), ("rows", "tied", "untied", "stale", "total_cents")),
    "gov-ins-ltd-ssdi-offset-benefit": (("PAY", "REVIEW"), ("eligible", "paid", "gross_cents", "offset_cents", "net_cents", "floored")),
    "gov-ins-marine-cargo-transit-chk": (("BIND", "DECLINE"), ("shipments", "over_limit", "over_days", "bad_route", "faults")),
    "gov-ins-med-bill-fee-reprice": (("REPRICED", "CLEAN"), ("lines", "dupes", "billed_cents", "allowed_cents", "savings_cents")),
    "gov-ins-medicare-partd-notice": (("CREDITABLE", "REVIEW", "NONCREDITABLE"), ("cms_late", "emp_late", "late")),
    "gov-ins-medpay-pip-lien-offset": (("OK", "SHORT"), ("bills", "pip_paid_cents", "billed_cents", "fee_cents", "lien_paid_cents")),
    "gov-ins-mga-profit-commission": (("PROFIT", "NO_PROFIT"), ("prov_cents", "profit_cents", "final_cents")),
    "gov-ins-mortgagee-escrow-release": (("RELEASE", "HOLD"), ("draws", "released_cents", "retainage_cents", "blocked")),
    "gov-ins-multi-claimant-limit-pro": (("PRORATED", "PAID"), ("claimants", "capped_total_cents", "paid_total_cents")),
    "gov-ins-mutual-policy-dividend": (("PAID", "NONE"), ("premium_cents", "dividend_cents")),
    "gov-ins-ncci-emr-primary-excess": (("DEBIT", "CREDIT", "NEUTRAL"), ("claims", "expected_cents", "primary_cents", "excess_cents")),
    "gov-ins-nfip-vs-private-flood": (("ELIGIBLE", "DECLINE"), ("offers", "compliant", "over_cap")),
    "gov-ins-nipr-state-loa-matrix": (("BIND", "BLOCK"), ("producers", "eligible", "wrong_state", "wrong_loa", "inactive")),
    "gov-ins-ofac-sdn-screen-audit": (("CLEAR", "BLOCK"), ("screens", "hits", "cleared_hits", "missing_id")),
    "gov-ins-onlevel-parallelogram": ((), ("changes", "base_w", "mid_w", "new_w", "onlevel", "earned_cents", "onlevel_cents")),
    "gov-ins-op-3trade-threshold-chk": (("O&P_DUE", "NO_OP"), ("trades", "gc_trades", "base_cents", "op_cents")),
}

TOP_KEYS = {"task_id", "lines"}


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
        return None, ["FIX: Output must be one JSON object with task_id and lines."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(data["lines"], task_id)
    except CardError as exc:
        return None, [f"FIX: The output card is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    raw = str(text or "").strip()
    if not raw:
        return None, ["FIX: The brief is empty."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The brief must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"], task_id)
    except CardError as exc:
        return None, [f"FIX: The brief is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif got_value != value:
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _ground(source: _Card, got: _Card, task_id: str) -> list[str]:
    fixes: list[str] = []
    wanted = set(ECHO[task_id])
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key not in wanted or value.strip().upper() == "NONE":
            continue
        if value not in source.text:
            fixes.append(f"FIX: lines[{index}] must copy the {key} value from the brief verbatim.")
    return fixes


def _runtime_invariants(task_id: str, got: _Card) -> list[str]:
    fixes: list[str] = []
    verdicts, counts = RUNTIME_RULES[task_id]
    verdict = _value(got, "verdict")
    if verdicts and verdict not in verdicts:
        fixes.append("FIX: the verdict row must hold one allowed result word.")
    for label in counts:
        raw = _value(got, label)
        try:
            number = Decimal(str(raw))
        except (InvalidOperation, TypeError):
            fixes.append(f"FIX: the {label} row must hold a number.")
            continue
        if number < 0:
            fixes.append(f"FIX: the {label} row must be zero or above.")
    return fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task_id."]
    got = _signature_of(card.pairs)
    if got != _required_signature(source.task_id):
        for other in TASK_IDS:
            if other != source.task_id and got == _required_signature(other):
                return [f"FIX: set task_id to {other}"]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    if _cue(source.pairs) != CUES[source.task_id]:
        return ["FIX: The brief Task line does not match its task_id. Copy the brief rows exactly."]
    try:
        want = _seal(SOLVERS[source.task_id](source.pairs))
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    fixes = _ground(source, card, source.task_id)
    if fixes:
        return fixes
    return _runtime_invariants(source.task_id, card)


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


def _dec_value(got: _Card, label: str) -> Decimal | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _diff_fields(got: _Card, exp: dict[str, str]) -> list[str]:
    fields = GRADE_FIELDS.get(got.task_id, ())
    fixes: list[str] = []
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and exp[label] != got_value:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    body = [(label, value) for label, value in got.pairs if _label_key(label) != "proof"]
    proof = _value(got, "proof")
    if proof is None or proof != _seal(body)[-1][1]:
        fixes.append("FAIL: proof digest does not match the answer rows.")
    return fixes


def _grade_nsp(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    age, term, nsp = _int_value(got, "age"), _int_value(got, "term"), _int_value(got, "nsp_cents")
    qx, survival, apv = _dec_value(got, "issue_qx"), _dec_value(got, "surv_term"), _dec_value(got, "apv")
    if None in (age, term, nsp, qx, survival, apv) or age < 0 or term < 1:
        return ["FAIL: the issue age, policy term and premium rows must parse."]
    if not Decimal(0) < qx < Decimal(1) or not Decimal(0) < survival < Decimal(1) or apv <= 0 or nsp <= 0:
        return ["FAIL: the qx and survival rates must fall between zero and one and the premium must be positive."]
    return []


def _grade_reg60(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    faults, sc_delta, db_delta = _int_value(got, "faults"), _int_value(got, "sc_delta_cents"), _int_value(got, "db_delta_cents")
    if None in (faults, sc_delta, db_delta) or not 0 <= faults <= 4:
        return ["FAIL: the fault count must stay between zero and four."]
    verdict = _value(got, "verdict")
    if (faults == 0) != (verdict == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no replacement fault exists."]
    if (db_delta < 0) != (_value(got, "lower_db") == "yes"):
        return ["FAIL: lower_db must be yes exactly when the death benefit falls."]
    return []


def _grade_loss_date(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    losses, covered, lapsed = (_int_value(got, key) for key in ("losses", "covered", "lapsed"))
    if None in (losses, covered, lapsed) or min(losses, covered, lapsed) < 0:
        return ["FAIL: the loss counts must be zero or above."]
    if covered + lapsed != losses:
        return ["FAIL: covered plus lapsed losses must equal the loss count."]
    if (lapsed == 0) != (_value(got, "first_bad") == "NONE"):
        return ["FAIL: first_bad must be NONE exactly when every loss falls in the term."]
    return []


def _grade_crosswalk(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claims = _int_value(got, "claims")
    adverse, reopened, closed = (_int_value(got, key) for key in ("adverse", "reopened", "closed"))
    if None in (claims, adverse, reopened, closed) or claims < 1:
        return ["FAIL: the claim count must be positive and the transition counts numeric."]
    if min(adverse, reopened, closed) < 0 or reopened + closed > claims:
        return ["FAIL: the transition counts must stay inside the claim count."]
    if (adverse > 0) != (_value(got, "verdict") == "ADVERSE"):
        return ["FAIL: the verdict must be ADVERSE exactly when a claim develops upward."]
    return []


def _grade_incurred(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    rows, tied, untied, stale = (_int_value(got, key) for key in ("rows", "tied", "untied", "stale"))
    total = _int_value(got, "total_cents")
    if None in (rows, tied, untied, stale, total) or min(rows, tied, untied, stale) < 0 or total < 0:
        return ["FAIL: the loss-run counts must be zero or above and the grand total non-negative."]
    if tied + untied != rows or stale > rows:
        return ["FAIL: tied plus untied must equal the row count and stale cannot exceed it."]
    if (untied == 0) != (_value(got, "worst_id") == "NONE"):
        return ["FAIL: worst_id must be NONE exactly when every row ties."]
    if (untied == 0 and stale == 0) != (_value(got, "verdict") == "TIE"):
        return ["FAIL: the verdict must be TIE exactly when every row ties and no row is stale."]
    return []


def _grade_ltd(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    eligible, paid, gross, offset, net, floored = (_int_value(got, key) for key in ("eligible", "paid", "gross_cents", "offset_cents", "net_cents", "floored"))
    if None in (eligible, paid, gross, offset, net, floored) or min(eligible, paid, gross, offset, net, floored) < 0:
        return ["FAIL: the LTD counts and benefit amounts must be zero or above."]
    if paid != eligible or floored > paid:
        return ["FAIL: every eligible claim must be paid and the floored count cannot exceed it."]
    if gross - offset > net and floored == 0:
        return ["FAIL: a reduced benefit below the gross less offsets needs the minimum floor."]
    if (paid > 0) != (_value(got, "verdict") == "PAY"):
        return ["FAIL: the verdict must be PAY exactly when a claim is paid."]
    return []


def _grade_marine(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    shipments, over_limit, over_days, bad_route, faults = (_int_value(got, key) for key in ("shipments", "over_limit", "over_days", "bad_route", "faults"))
    if None in (shipments, over_limit, over_days, bad_route, faults) or shipments < 1:
        return ["FAIL: the shipment count must be positive and the fault counts numeric."]
    if min(over_limit, over_days, bad_route, faults) < 0 or over_limit + over_days + bad_route != faults:
        return ["FAIL: the three marine fault counts must sum to the fault total."]
    if (faults == 0) != (_value(got, "verdict") == "BIND"):
        return ["FAIL: the verdict must be BIND exactly when no cargo fault exists."]
    return []


def _grade_reprice(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    lines, dupes, billed, allowed, savings = (_int_value(got, key) for key in ("lines", "dupes", "billed_cents", "allowed_cents", "savings_cents"))
    if None in (lines, dupes, billed, allowed, savings) or lines < 1:
        return ["FAIL: the claim line count must be positive and the money rows numeric."]
    if min(dupes, billed, allowed, savings) < 0 or dupes >= lines:
        return ["FAIL: the duplicate count must leave one first-occurrence line per code and day."]
    if allowed > billed or billed - allowed != savings:
        return ["FAIL: the allowed amount must not exceed billed and savings must equal the difference."]
    if (billed > allowed) != (_value(got, "verdict") == "REPRICED"):
        return ["FAIL: the verdict must be REPRICED exactly when the allowed amount undercuts the billed total."]
    return []


def _grade_partd(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    cms_late, emp_late, late = (_int_value(got, key) for key in ("cms_late", "emp_late", "late"))
    if None in (cms_late, emp_late, late) or min(cms_late, emp_late, late) < 0:
        return ["FAIL: the notice late counts must be zero or above."]
    if cms_late + emp_late != late:
        return ["FAIL: the CMS and employee late counts must sum to the late total."]
    creditable = _value(got, "creditable")
    if creditable not in {"yes", "no"}:
        return ["FAIL: the creditable row must hold yes or no."]
    expected = "NONCREDITABLE" if creditable == "no" else ("REVIEW" if late else "CREDITABLE")
    if _value(got, "verdict") != expected:
        return ["FAIL: the verdict must follow the creditable flag and notice lateness."]
    return []


def _grade_pip(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    bills, pip_paid, billed, fee, lien_paid, net = (_int_value(got, key) for key in ("bills", "pip_paid_cents", "billed_cents", "fee_cents", "lien_paid_cents", "net_cents"))
    if None in (bills, pip_paid, billed, fee, lien_paid, net) or bills < 1:
        return ["FAIL: the medical bill count must be positive and every money row numeric."]
    if pip_paid > billed or min(pip_paid, billed, fee, lien_paid) < 0:
        return ["FAIL: paid benefits cannot exceed billed charges and money rows must be zero or above."]
    if (net >= 0) != (_value(got, "verdict") == "OK"):
        return ["FAIL: the verdict must be OK exactly when the claimant payout is zero or above."]
    return []


def _grade_mga(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    loss_ratio, profit_pct = _dec_value(got, "loss_ratio"), _dec_value(got, "profit_pct")
    prov, profit, final = (_int_value(got, key) for key in ("prov_cents", "profit_cents", "final_cents"))
    if None in (loss_ratio, profit_pct, prov, profit, final) or min(loss_ratio, profit_pct, prov, profit, final) < 0:
        return ["FAIL: the loss ratio, profit percentage and commission rows must be zero or above."]
    if final != prov + profit:
        return ["FAIL: the final commission must equal the provisional plus net profit commission."]
    if (profit > 0) != (_value(got, "verdict") == "PROFIT"):
        return ["FAIL: the verdict must be PROFIT exactly when the net profit commission is positive."]
    return []


def _grade_mortgagee(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    draws, released, retainage, blocked = (_int_value(got, key) for key in ("draws", "released_cents", "retainage_cents", "blocked"))
    if None in (draws, released, retainage, blocked) or draws < 1:
        return ["FAIL: the draw count must be positive and the escrow rows numeric."]
    if min(released, retainage, blocked) < 0 or blocked > draws:
        return ["FAIL: the released, retainage and blocked rows must be zero or above with blocked inside the draw count."]
    if (blocked == 0 and released > 0) != (_value(got, "verdict") == "RELEASE"):
        return ["FAIL: the verdict must be RELEASE exactly when a completed draw releases held proceeds."]
    return []


def _grade_claimant(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claimants, capped, paid = (_int_value(got, key) for key in ("claimants", "capped_total_cents", "paid_total_cents"))
    if None in (claimants, capped, paid) or claimants < 1 or min(capped, paid) <= 0:
        return ["FAIL: the claimant count and capped and paid totals must be positive."]
    prorated = _value(got, "prorated")
    if prorated not in {"yes", "no"}:
        return ["FAIL: the prorated row must hold yes or no."]
    if (prorated == "yes") != (capped > paid) or (prorated == "no" and capped != paid):
        return ["FAIL: proration must start exactly when the capped awards exceed the paid total."]
    if (prorated == "yes") != (_value(got, "verdict") == "PRORATED"):
        return ["FAIL: the verdict must be PRORATED exactly when the per-occurrence cap prorates awards."]
    return []


def _grade_dividend(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    premium, dividend = _int_value(got, "premium_cents"), _int_value(got, "dividend_cents")
    loss_ratio, tier_pct = _dec_value(got, "loss_ratio"), _dec_value(got, "tier_pct")
    if None in (premium, dividend, loss_ratio, tier_pct) or premium <= 0:
        return ["FAIL: the premium must be positive and the ratio and dividend rows numeric."]
    if min(dividend, loss_ratio, tier_pct) < 0 or dividend > premium:
        return ["FAIL: the dividend and rates must be zero or above and the dividend cannot exceed the premium."]
    if (dividend > 0) != (_value(got, "verdict") == "PAID"):
        return ["FAIL: the verdict must be PAID exactly when the dividend is positive."]
    return []


def _grade_emr(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claims = _int_value(got, "claims")
    expected, primary, excess = (_int_value(got, key) for key in ("expected_cents", "primary_cents", "excess_cents"))
    emr = _dec_value(got, "emr")
    if None in (claims, expected, primary, excess, emr) or claims < 1 or emr <= 0:
        return ["FAIL: the claim count and expected loss rows must be positive with a positive EMR."]
    if min(expected, primary, excess) < 0:
        return ["FAIL: the expected and split loss rows must be zero or above."]
    verdict = "DEBIT" if emr > 1 else ("CREDIT" if emr < 1 else "NEUTRAL")
    if _value(got, "verdict") != verdict:
        return ["FAIL: the verdict must match the EMR against one."]
    return []


def _grade_flood(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    offers, compliant, over_cap, wait = (_int_value(got, key) for key in ("offers", "compliant", "over_cap", "wait_days"))
    if None in (offers, compliant, over_cap, wait) or offers < 1:
        return ["FAIL: the offer count must be positive and the comparison rows numeric."]
    if min(compliant, over_cap) < 0 or compliant > offers:
        return ["FAIL: the compliant and over-cap counts must stay inside the offer count."]
    if (compliant == 0) != (_value(got, "best") == "NONE"):
        return ["FAIL: best must be NONE exactly when no offer is compliant."]
    if (wait >= 0) != (compliant > 0):
        return ["FAIL: wait_days must be zero or above exactly when an offer is compliant."]
    if (compliant > 0) != (_value(got, "verdict") == "ELIGIBLE"):
        return ["FAIL: the verdict must be ELIGIBLE exactly when an offer passes every test."]
    return []


def _grade_license(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    producers, eligible, wrong_state, wrong_loa, inactive = (_int_value(got, key) for key in ("producers", "eligible", "wrong_state", "wrong_loa", "inactive"))
    if None in (producers, eligible, wrong_state, wrong_loa, inactive) or producers < 1:
        return ["FAIL: the producer count must be positive and the outcome counts numeric."]
    if min(eligible, wrong_state, wrong_loa, inactive) < 0:
        return ["FAIL: the producer outcome counts must be zero or above."]
    if eligible + wrong_state + wrong_loa + inactive != producers:
        return ["FAIL: every producer must land in exactly one outcome bucket."]
    if (eligible == 0) != (_value(got, "first_ok") == "NONE"):
        return ["FAIL: first_ok must be NONE exactly when no producer is eligible."]
    if (eligible > 0) != (_value(got, "verdict") == "BIND"):
        return ["FAIL: the verdict must be BIND exactly when one producer may bind."]
    return []


def _grade_ofac(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    screens, hits, cleared_hits, missing = (_int_value(got, key) for key in ("screens", "hits", "cleared_hits", "missing_id"))
    if None in (screens, hits, cleared_hits, missing) or screens < 1:
        return ["FAIL: the screen count must be positive and the hit counts numeric."]
    if min(hits, cleared_hits, missing) < 0 or hits + cleared_hits > screens or missing > screens:
        return ["FAIL: the hit and missing id counts must stay inside the screen count."]
    if (cleared_hits == 0 and missing == 0) != (_value(got, "verdict") == "CLEAR"):
        return ["FAIL: the verdict must be CLEAR exactly when no cleared hit and no missing id exists."]
    return []


def _grade_onlevel(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    changes, earned, lifted = (_int_value(got, key) for key in ("changes", "earned_cents", "onlevel_cents"))
    base_w, mid_w, new_w = (_dec_value(got, key) for key in ("base_w", "mid_w", "new_w"))
    onlevel = _dec_value(got, "onlevel")
    if None in (changes, earned, lifted, base_w, mid_w, new_w, onlevel) or changes != 2:
        return ["FAIL: the rate-change count must be two and every weight row numeric."]
    if min(base_w, mid_w, new_w, earned, lifted) < 0 or onlevel <= 0:
        return ["FAIL: the area weights and premium rows must be zero or above with a positive on-level factor."]
    if abs(base_w + mid_w + new_w - Decimal(1)) > Decimal("0.0002"):
        return ["FAIL: the three area weights must sum to one."]
    return []


def _grade_op(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    trades, gc_trades, base, op = (_int_value(got, key) for key in ("trades", "gc_trades", "base_cents", "op_cents"))
    eligible = _value(got, "eligible")
    if None in (trades, gc_trades, base, op) or trades < 1 or eligible not in {"yes", "no"}:
        return ["FAIL: the trade count must be positive, the amounts numeric and eligible yes or no."]
    if not 0 <= gc_trades <= trades or min(base, op) < 0:
        return ["FAIL: the GC trade count must stay inside the trade count and money rows must be zero or above."]
    if (eligible == "no" and (base != 0 or op != 0)) or (base == 0 and op != 0):
        return ["FAIL: a non-eligible estimate must carry no O&P base or amount."]
    if (eligible == "yes") != (_value(got, "verdict") == "O&P_DUE"):
        return ["FAIL: the verdict must be O&P_DUE exactly when the trade gate opens."]
    return []


GRADERS = {
    "gov-ins-life-mortality-nsp-calc": _grade_nsp,
    "gov-ins-life-reg60-replacement": _grade_reg60,
    "gov-ins-loss-date-policy-period": _grade_loss_date,
    "gov-ins-lossrun-crosswalk-diff": _grade_crosswalk,
    "gov-ins-lossrun-net-incurred-qa": _grade_incurred,
    "gov-ins-ltd-ssdi-offset-benefit": _grade_ltd,
    "gov-ins-marine-cargo-transit-chk": _grade_marine,
    "gov-ins-med-bill-fee-reprice": _grade_reprice,
    "gov-ins-medicare-partd-notice": _grade_partd,
    "gov-ins-medpay-pip-lien-offset": _grade_pip,
    "gov-ins-mga-profit-commission": _grade_mga,
    "gov-ins-mortgagee-escrow-release": _grade_mortgagee,
    "gov-ins-multi-claimant-limit-pro": _grade_claimant,
    "gov-ins-mutual-policy-dividend": _grade_dividend,
    "gov-ins-ncci-emr-primary-excess": _grade_emr,
    "gov-ins-nfip-vs-private-flood": _grade_flood,
    "gov-ins-nipr-state-loa-matrix": _grade_license,
    "gov-ins-ofac-sdn-screen-audit": _grade_ofac,
    "gov-ins-onlevel-parallelogram": _grade_onlevel,
    "gov-ins-op-3trade-threshold-chk": _grade_op,
}


def _expected_rows(case: dict) -> tuple[list[tuple[str, str]] | None, dict[str, str], list[str]]:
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


def check_grade(case: dict, output: str) -> list[str]:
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
