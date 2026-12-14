#!/usr/bin/env python3
"""Deterministic solver for the gov-ins-cancel-statutory-notice Project 90 skill.

Reads one four-row insurance task card from --input and dispatches on task_id to
twenty dedicated solvers covering statutory cancellation notice days, captive
solvency and collateral ratios, cargo OS&D claim tie-outs, producer appointment
gaps, CRESTA PML and AAL rollups, cat XoL reinstatement premium, chain-ladder
IBNR projection, age-to-age LDF and CDF selection, claim statutory SLA diaries,
TPA bordereaux roll-forward proofs, claims-made retro and ERP windows,
commercial auto symbols and MCS-90 limits, producer commission clawbacks,
comparative-fault recovery splits, COPE inspection completeness, credibility
pure premium blending, cyber control gates, cyber sublimit extraction, breach
notice clocks and cyber panel rate matrices. Money and ratio math uses Decimal
with ROUND_HALF_UP. Prints one compact JSON card with task_id, answer lines and
a deterministic sha256 proof digest.
"""
from __future__ import annotations

import argparse
import calendar
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "gov-ins-cancel-statutory-notice",
    "gov-ins-captive-solvency-ratios",
    "gov-ins-cargo-osd-claim-tieout",
    "gov-ins-carrier-appointment-gate",
    "gov-ins-cat-pml-cresta-rollup",
    "gov-ins-cat-xol-reinstatement",
    "gov-ins-chain-ladder-ibnr-proj",
    "gov-ins-chain-ladder-ldf-cdf",
    "gov-ins-claim-statutory-sla-ics",
    "gov-ins-claims-bordereaux-tieout",
    "gov-ins-claimsmade-retro-date",
    "gov-ins-comm-auto-symbol-mcs90",
    "gov-ins-commission-clawback-calc",
    "gov-ins-comparative-fault-split",
    "gov-ins-cope-data-completeness",
    "gov-ins-credibility-pure-prem",
    "gov-ins-cyber-app-mfa-edr-gate",
    "gov-ins-cyber-decpage-sublimits",
    "gov-ins-cyber-incident-breach-sla",
    "gov-ins-cyber-panel-sla-matrix",
)

CUES = {
    "gov-ins-cancel-statutory-notice": "Cancellation notice day check",
    "gov-ins-captive-solvency-ratios": "Captive surplus ratio tie",
    "gov-ins-cargo-osd-claim-tieout": "Cargo OS&D claim tie",
    "gov-ins-carrier-appointment-gate": "Producer appointment gap audit",
    "gov-ins-cat-pml-cresta-rollup": "CRESTA PML zone rollup",
    "gov-ins-cat-xol-reinstatement": "Cat XoL reinstatement math",
    "gov-ins-chain-ladder-ibnr-proj": "Chain ladder IBNR projection",
    "gov-ins-chain-ladder-ldf-cdf": "Chain ladder LDF CDF",
    "gov-ins-claim-statutory-sla-ics": "Claim SLA diary dates",
    "gov-ins-claims-bordereaux-tieout": "Bordereaux roll-forward proof",
    "gov-ins-claimsmade-retro-date": "Claims-made retro window",
    "gov-ins-comm-auto-symbol-mcs90": "Auto symbol MCS-90 gap",
    "gov-ins-commission-clawback-calc": "Commission clawback debit",
    "gov-ins-comparative-fault-split": "Comparative fault bar split",
    "gov-ins-cope-data-completeness": "COPE inspection completeness",
    "gov-ins-credibility-pure-prem": "Credibility pure premium blend",
    "gov-ins-cyber-app-mfa-edr-gate": "Cyber MFA EDR gate",
    "gov-ins-cyber-decpage-sublimits": "Cyber sublimit extraction",
    "gov-ins-cyber-incident-breach-sla": "Breach notice deadline clock",
    "gov-ins-cyber-panel-sla-matrix": "Cyber panel SLA matrix",
}

PARAM_KEY = {
    "gov-ins-cancel-statutory-notice": "Notice",
    "gov-ins-captive-solvency-ratios": "Captive",
    "gov-ins-cargo-osd-claim-tieout": "Invoice",
    "gov-ins-carrier-appointment-gate": "Appoint",
    "gov-ins-cat-pml-cresta-rollup": "Hazard",
    "gov-ins-cat-xol-reinstatement": "Treaty",
    "gov-ins-chain-ladder-ibnr-proj": "Cdfs",
    "gov-ins-chain-ladder-ldf-cdf": "Ldf",
    "gov-ins-claim-statutory-sla-ics": "Sla",
    "gov-ins-claims-bordereaux-tieout": "Bordereau",
    "gov-ins-claimsmade-retro-date": "Terms",
    "gov-ins-comm-auto-symbol-mcs90": "Auto",
    "gov-ins-commission-clawback-calc": "Clawback",
    "gov-ins-comparative-fault-split": "Fault",
    "gov-ins-cope-data-completeness": "Cope",
    "gov-ins-credibility-pure-prem": "Cred",
    "gov-ins-cyber-app-mfa-edr-gate": "Gates",
    "gov-ins-cyber-decpage-sublimits": "Sublimits",
    "gov-ins-cyber-incident-breach-sla": "Breach",
    "gov-ins-cyber-panel-sla-matrix": "Panel",
}

RECORD_KEY = {
    "gov-ins-cancel-statutory-notice": "Pending",
    "gov-ins-captive-solvency-ratios": "Fronted",
    "gov-ins-cargo-osd-claim-tieout": "Bols",
    "gov-ins-carrier-appointment-gate": "Bound",
    "gov-ins-cat-pml-cresta-rollup": "Zones",
    "gov-ins-cat-xol-reinstatement": "Events",
    "gov-ins-chain-ladder-ibnr-proj": "Diagonal",
    "gov-ins-chain-ladder-ldf-cdf": "Triangle",
    "gov-ins-claim-statutory-sla-ics": "Fnols",
    "gov-ins-claims-bordereaux-tieout": "Ledger",
    "gov-ins-claimsmade-retro-date": "Notices",
    "gov-ins-comm-auto-symbol-mcs90": "Units",
    "gov-ins-commission-clawback-calc": "Cancels",
    "gov-ins-comparative-fault-split": "Parties",
    "gov-ins-cope-data-completeness": "Risks",
    "gov-ins-credibility-pure-prem": "Classes",
    "gov-ins-cyber-app-mfa-edr-gate": "Apps",
    "gov-ins-cyber-decpage-sublimits": "Limits",
    "gov-ins-cyber-incident-breach-sla": "Exposures",
    "gov-ins-cyber-panel-sla-matrix": "Vendors",
}

REQUIRED = {
    task: ("Task", "Entity", PARAM_KEY[task], RECORD_KEY[task]) for task in TASK_IDS
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^(?:-[ ]+|\u2022[ ]+|\*[ ]+)")
ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
BARE_ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
SKIP_LABELS = {"task id", "task_id"}

MCS90_FLOOR = 750000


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


def _md(text: str, year: int, label: str) -> datetime.date:
    match = re.fullmatch(r"(\d{2})(\d{2})", text)
    if match is None:
        raise CardError(f"{label} must be an MMDD date")
    try:
        return datetime.date(year, int(match.group(1)), int(match.group(2)))
    except ValueError as exc:
        raise CardError(f"{label} must be a valid MMDD date") from exc


def _ymd(text: str, label: str) -> datetime.date:
    match = re.fullmatch(r"(\d{2})(\d{2})(\d{2})", text)
    if match is None:
        raise CardError(f"{label} must be a YYMMDD date")
    try:
        return datetime.date(2000 + int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as exc:
        raise CardError(f"{label} must be a valid YYMMDD date") from exc


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _cents(value: Decimal) -> str:
    return str(int(_q(value, 0)))


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a percentage needs a positive total")
    return Decimal(100) * part / whole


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
    if not isinstance(lines, list) or not 1 <= len(lines) <= 16:
        raise CardError("lines must be an array of strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str):
            raise CardError("every lines entry must be a string")
        entry = BULLET_RE.sub("", raw.strip())
        if not entry:
            continue
        if not entry.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in entry or ">" in entry:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        if not entry.casefold().startswith("entity"):
            bare = BARE_ENTITY_RE.match(entry)
            if bare is not None:
                name = bare.group(1).strip()
                if name and ":" not in name:
                    pairs.append(("Entity", f"{name} | Date: {bare.group(2)}"))
                    continue
        parsed = _key_value(entry)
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
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _params(text: str, label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in text.split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise CardError(f"{label} must hold key=value pairs")
        key, value = token.split("=", 1)
        key, value = key.strip(), value.strip()
        if not key or not value or key in out:
            raise CardError(f"{label} must hold unique key=value pairs")
        out[key] = value
    if not out:
        raise CardError(f"{label} must hold at least one key=value pair")
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...], label: str) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"{label} needs a {key} field")


def _recs(pairs: list[tuple[str, str]], label: str, width: int) -> list[list[str]]:
    rows: list[list[str]] = []
    for chunk in _one(pairs, label).split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        tokens = chunk.split()
        if len(tokens) != width:
            raise CardError(f"{label} rows must hold {width} fields")
        if not all(tokens):
            raise CardError(f"{label} rows must hold non-empty fields")
        rows.append(tokens)
    if not 1 <= len(rows) <= 4:
        raise CardError(f"{label} must hold one to four rows")
    return rows


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, datetime.date]:
    raw = _one(pairs, "Entity")
    match = ENTITY_RE.match(raw)
    if match is None:
        raise CardError("the Entity line must hold a name and a Date: YYYY-MM-DD")
    name = match.group(1).strip()
    if not name:
        raise CardError("the Entity line needs a name")
    return name, _date(match.group(2), "Date")


def _head(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    return [("entity", name), ("date", day.isoformat())]


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        if _one(pairs, "Task") != CUES[task_id]:
            raise CardError("the Task line must repeat the cue printed in the brief")
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


# ==== shared core end ====


def _solve_notice(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _params(_one(pairs, "Notice"), "Notice")
    _need(rule, ("np", "uw"), "Notice")
    nonpay = _int(rule["np"], "Notice np")
    uw_base = _int(rule["uw"], "NoticeRule uw")
    if nonpay != 10:
        raise CardError("NoticeRule nonpay must be the ten-day minimum")
    if uw_base not in (30, 45, 60):
        raise CardError("NoticeRule uw must be 30, 45 or 60")
    year = _entity_date(pairs)[1].year
    rows = _recs(pairs, "Pending", 5)
    seen: set[str] = set()
    short = 0
    np_count = 0
    uw_count = 0
    worst = "NONE"
    worst_gap = 0
    for pid, reason, mail, effective, tier_text in rows:
        if pid in seen:
            raise CardError("PendingPolicies must use one id per policy")
        seen.add(pid)
        if reason not in {"np", "uw"}:
            raise CardError("PendingPolicies reason must be np or uw")
        tier = _int(tier_text, "Pending")
        if reason == "np":
            np_count += 1
            if tier != nonpay:
                raise CardError("a nonpayment row must carry the ten-day tier")
            required = nonpay
        else:
            uw_count += 1
            if tier not in (30, 45, 60):
                raise CardError("an underwriting row must carry a 30, 45 or 60 day tier")
            required = tier
        mailed = _md(mail, year, "PendingPolicies mail")
        target = _md(effective, year, "PendingPolicies effective")
        days = (target - mailed).days
        if days < 0:
            raise CardError("the effective date must not precede the mail date")
        gap = required - days
        if gap > 0:
            short += 1
            if gap > worst_gap or (gap == worst_gap and pid < worst):
                worst, worst_gap = pid, gap
    verdict = "PASS" if short == 0 else "FIX"
    return _head(pairs) + [
        ("policies", str(len(rows))),
        ("nonpay", str(np_count)),
        ("underwriting", str(uw_count)),
        ("short", str(short)),
        ("worst_id", worst),
        ("verdict", verdict),
    ]


def _solve_captive(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    ledger = _params(_one(pairs, "Captive"), "Captive")
    _need(ledger, ("nwp", "sur", "res", "loc", "trust"), "Captive")
    nwp = _int(ledger["nwp"], "Captive")
    surplus = _int(ledger["sur"], "Captive")
    reserves = _int(ledger["res"], "Captive")
    loc = _int(ledger["loc"], "Captive")
    trust = _int(ledger["trust"], "Captive")
    if surplus <= 0 or min(nwp, reserves, loc, trust) < 0:
        raise CardError("Captive surplus must be positive and the rest zero or above")
    rows = _recs(pairs, "Fronted", 3)
    seen: set[str] = set()
    ceded_premium = 0
    ceded_reserves = 0
    for fid, cwp_text, res_text in rows:
        if fid in seen:
            raise CardError("FrontedBook must use one id per fronted program")
        seen.add(fid)
        cwp = _int(cwp_text, "Fronted")
        res = _int(res_text, "Fronted")
        if min(cwp, res) < 0:
            raise CardError("FrontedBook amounts must be zero or above")
        ceded_premium += cwp
        ceded_reserves += res
    collateral = loc + trust
    required = ceded_reserves + int(_q(Decimal(ceded_premium) * Decimal("0.10"), 0))
    short = max(required - collateral, 0)
    nwp_pct = _pct(Decimal(nwp), Decimal(surplus))
    res_pct = _pct(Decimal(reserves), Decimal(surplus))
    ok = nwp_pct <= Decimal(300) and res_pct <= Decimal(100) and short == 0
    return _head(pairs) + [
        ("nwp_pct", _s(nwp_pct, 2)),
        ("res_pct", _s(res_pct, 2)),
        ("collateral_cents", str(collateral)),
        ("required_cents", str(required)),
        ("short_cents", str(short)),
        ("verdict", "PASS" if ok else "FIX"),
    ]


def _solve_cargo(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    terms = _params(_one(pairs, "Invoice"), "Invoice")
    _need(terms, ("unit", "tariff"), "Invoice")
    unit = _int(terms["unit"], "InvoiceTerms unit")
    tariff = _int(terms["tariff"], "InvoiceTerms tariff")
    if unit <= 0 or tariff <= 0:
        raise CardError("InvoiceTerms unit value and tariff must be positive")
    rows = _recs(pairs, "Bols", 5)
    seen: set[str] = set()
    short_units = 0
    damage_lb = 0
    claim_total = 0
    cap_total = 0
    payable_total = 0
    for bid, shipped_text, delivered_text, weight_text, damaged_text in rows:
        if bid in seen:
            raise CardError("BillsOfLading must use one id per bill")
        seen.add(bid)
        shipped = _int(shipped_text, "Bols")
        delivered = _int(delivered_text, "Bols")
        weight = _int(weight_text, "Bols")
        damaged = _int(damaged_text, "Bols")
        if min(shipped, delivered, weight, damaged) < 0 or delivered > shipped or damaged > weight:
            raise CardError("BillsOfLading counts must be non-negative and delivered must not exceed shipped")
        short = shipped - delivered
        claim = short * unit + damaged * tariff
        cap = weight * tariff
        short_units += short
        damage_lb += damaged
        claim_total += claim
        cap_total += cap
        payable_total += min(claim, cap)
    verdict = "TIE" if payable_total == claim_total else "CAPPED"
    return _head(pairs) + [
        ("bols", str(len(rows))),
        ("short_units", str(short_units)),
        ("damage_lb", str(damage_lb)),
        ("claim_cents", str(claim_total)),
        ("cap_cents", str(cap_total)),
        ("payable_cents", str(payable_total)),
        ("verdict", verdict),
    ]


def _solve_appointment(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _params(_one(pairs, "Appoint"), "Appoint")
    _need(rule, ("states", "grace"), "Appoint")
    states = {item.strip().upper() for item in rule["states"].split(",") if item.strip()}
    if not states or not all(re.fullmatch(r"[A-Z]{2}", state) for state in states):
        raise CardError("AppointmentRule states must hold two-letter state codes")
    grace = _int(rule["grace"], "AppointmentRule grace")
    if grace < 0:
        raise CardError("AppointmentRule grace must be zero or above")
    year = _entity_date(pairs)[1].year
    rows = _recs(pairs, "Bound", 4)
    seen: set[str] = set()
    required_count = 0
    gaps = 0
    missing = 0
    worst = "NONE"
    worst_gap = 0
    for bid, state, bind_text, appt_text in rows:
        if bid in seen:
            raise CardError("BoundPolicies must use one id per policy")
        seen.add(bid)
        if not re.fullmatch(r"[A-Z]{2}", state):
            raise CardError("BoundPolicies state must be a two-letter code")
        if state not in states:
            continue
        required_count += 1
        bound = _md(bind_text, year, "BoundPolicies bind")
        if appt_text == "none":
            gaps += 1
            missing += 1
            if worst == "NONE" or 999 > worst_gap:
                worst, worst_gap = bid, 999
            continue
        appointment = _md(appt_text, year, "BoundPolicies appointment")
        late = (appointment - bound).days - grace
        if late > 0:
            gaps += 1
            if late > worst_gap or (late == worst_gap and bid < worst):
                worst, worst_gap = bid, late
    return _head(pairs) + [
        ("bound", str(len(rows))),
        ("required", str(required_count)),
        ("gaps", str(gaps)),
        ("missing", str(missing)),
        ("worst_id", worst),
        ("verdict", "PASS" if gaps == 0 else "FIX"),
    ]


def _solve_cresta(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    factors = _params(_one(pairs, "Hazard"), "Hazard")
    _need(factors, ("wind", "quake", "cap", "aal"), "Hazard")
    wind = _dec(factors["wind"], "HazardFactors wind")
    quake = _dec(factors["quake"], "HazardFactors quake")
    cap = _dec(factors["cap"], "HazardFactors cap")
    aal = _dec(factors["aal"], "HazardFactors aal")
    if min(wind, quake) <= 0 or not 0 <= cap <= 100 or aal < 0:
        raise CardError("HazardFactors need positive peril factors, a cap from 0 to 100 and an AAL rate at zero or above")
    rows = _recs(pairs, "Zones", 3)
    seen: set[str] = set()
    total = 0
    largest = 0
    pml = Decimal(0)
    aal_value = Decimal(0)
    for zid, peril, tiv_text in rows:
        if zid in seen:
            raise CardError("CrestaZones must use one id per zone")
        seen.add(zid)
        if peril not in {"wind", "quake"}:
            raise CardError("CrestaZones peril must be wind or quake")
        tiv = _int(tiv_text, "Zones")
        if tiv <= 0:
            raise CardError("CrestaZones TIV must be positive")
        factor = wind if peril == "wind" else quake
        total += tiv
        largest = max(largest, tiv)
        pml += Decimal(tiv) * factor
        aal_value += Decimal(tiv) * factor * aal
    max_pct = _pct(Decimal(largest), Decimal(total))
    return _head(pairs) + [
        ("zones", str(len(rows))),
        ("tiv_cents", str(total * 100)),
        ("max_zone_pct", _s(max_pct, 2)),
        ("pml_cents", _cents(pml * Decimal(100))),
        ("aal_cents", _cents(aal_value * Decimal(100))),
        ("verdict", "PASS" if max_pct <= cap else "FIX"),
    ]


def _solve_xol(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    treaty = _params(_one(pairs, "Treaty"), "Treaty")
    _need(treaty, ("ret", "lim", "rate"), "Treaty")
    retention = _int(treaty["ret"], "Treaty retention")
    limit = _int(treaty["lim"], "Treaty limit")
    rate = _dec(treaty["rate"], "CatTreaty rate")
    if retention < 0 or limit <= 0 or not 0 <= rate <= 100:
        raise CardError("CatTreaty needs a zero or above retention, a positive limit and a rate from 0 to 100")
    rows = _recs(pairs, "Events", 2)
    seen: set[str] = set()
    aggregate = 0
    recovered = 0
    capped = False
    for eid, loss_text in rows:
        if eid in seen:
            raise CardError("CatEvents must use one id per event")
        seen.add(eid)
        loss = _int(loss_text, "Events")
        if loss < 0:
            raise CardError("CatEvents losses must be zero or above")
        aggregate += loss
        recover = min(max(loss - retention, 0), limit)
        recovered += recover
        if loss > retention + limit:
            capped = True
    reinstatement = int(_q(Decimal(recovered) * rate / Decimal(100), 0))
    net = recovered - reinstatement
    return _head(pairs) + [
        ("events", str(len(rows))),
        ("aggregate_loss_cents", str(aggregate * 100)),
        ("recovered_cents", str(recovered * 100)),
        ("reinstatement_cents", str(reinstatement * 100)),
        ("net_cents", str(net * 100)),
        ("verdict", "CAPPED" if capped else "TIE"),
    ]


def _solve_ibnr(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    selected = _params(_one(pairs, "Cdfs"), "Cdfs")
    _need(selected, ("d12", "d24", "d36"), "Cdfs")
    cdfs = {"12": _dec(selected["d12"], "Cdfs"), "24": _dec(selected["d24"], "Cdfs"), "36": _dec(selected["d36"], "Cdfs")}
    if any(value < 1 for value in cdfs.values()):
        raise CardError("SelectedCdfs factors must be one or above")
    rows = _recs(pairs, "Diagonal", 3)
    seen: set[str] = set()
    reported_total = 0
    ultimate_total = 0
    for ay, reported_text, age in rows:
        if ay in seen:
            raise CardError("DiagonalAys must use one accident year per row")
        seen.add(ay)
        reported = _int(reported_text, "Diagonal")
        if reported < 0:
            raise CardError("DiagonalAys reported loss must be zero or above")
        if age not in cdfs:
            raise CardError("DiagonalAys age must be 12, 24 or 36")
        ultimate = int(_q(Decimal(reported) * cdfs[age], 0))
        reported_total += reported
        ultimate_total += ultimate
    ibnr = ultimate_total - reported_total
    return _head(pairs) + [
        ("ays", str(len(rows))),
        ("reported_cents", str(reported_total)),
        ("ultimate_cents", str(ultimate_total)),
        ("ibnr_cents", str(ibnr)),
        ("verdict", "TIE" if ibnr >= 0 else "DELTA"),
    ]


def _solve_ldf(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    basis_fields = _params(_one(pairs, "Ldf"), "Ldf")
    _need(basis_fields, ("basis", "tail"), "Ldf")
    basis = basis_fields["basis"]
    tail = _dec(basis_fields["tail"], "LdfBasis tail")
    if basis not in {"volume", "simple"}:
        raise CardError("LdfBasis basis must be volume or simple")
    if tail < 1:
        raise CardError("LdfBasis tail must be one or above")
    rows = _recs(pairs, "Triangle", 4)
    seen: set[str] = set()
    triangle: list[tuple[int, int, int]] = []
    for ay, c1_text, c2_text, c3_text in rows:
        if ay in seen:
            raise CardError("CumTriangle must use one accident year per row")
        seen.add(ay)
        c1, c2, c3 = (_int(c1_text, "Triangle"), _int(c2_text, "Triangle"), _int(c3_text, "Triangle"))
        if min(c1, c2, c3) < 0 or c1 <= 0:
            raise CardError("CumTriangle cumulative losses must be zero or above and the first age positive")
        if (c2 and c2 < c1) or (c3 and c3 < c2):
            raise CardError("CumTriangle cumulative losses must not decrease")
        triangle.append((c1, c2, c3))
    pairs_12 = [(row[0], row[1]) for row in triangle if row[1] > 0]
    pairs_23 = [(row[1], row[2]) for row in triangle if row[2] > 0]
    if not pairs_12 or not pairs_23:
        raise CardError("CumTriangle needs a 12 to 24 and a 24 to 36 ratio")
    if basis == "volume":
        ldf12 = Decimal(sum(next_ for _, next_ in pairs_12)) / Decimal(sum(prior for prior, _ in pairs_12))
        ldf23 = Decimal(sum(next_ for _, next_ in pairs_23)) / Decimal(sum(prior for prior, _ in pairs_23))
    else:
        ldf12 = sum(Decimal(next_) / Decimal(prior) for prior, next_ in pairs_12) / Decimal(len(pairs_12))
        ldf23 = sum(Decimal(next_) / Decimal(prior) for prior, next_ in pairs_23) / Decimal(len(pairs_23))
    cdf36 = tail
    cdf24 = ldf23 * tail
    cdf12 = ldf12 * ldf23 * tail
    return _head(pairs) + [
        ("ldf12", _s(ldf12, 4)),
        ("ldf23", _s(ldf23, 4)),
        ("cdf12", _s(cdf12, 4)),
        ("cdf24", _s(cdf24, 4)),
        ("cdf36", _s(cdf36, 4)),
        ("basis", basis),
        ("verdict", "TIE" if cdf12 >= cdf24 >= cdf36 >= 1 else "DELTA"),
    ]


def _solve_claim_sla(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _params(_one(pairs, "Sla"), "Sla")
    _need(rules, ("ack", "status", "pay"), "Sla")
    ack = _int(rules["ack"], "SlaRules ack")
    status = _int(rules["status"], "SlaRules status")
    pay = _int(rules["pay"], "SlaRules pay")
    if min(ack, status, pay) <= 0:
        raise CardError("SlaRules days must be positive")
    year = _entity_date(pairs)[1].year
    rows = _recs(pairs, "Fnols", 2)
    seen: set[str] = set()
    records: list[tuple[str, datetime.date]] = []
    for cid, mmdd in rows:
        if cid in seen:
            raise CardError("FnolDates must use one id per claim")
        seen.add(cid)
        records.append((cid, _md(mmdd, year, "Fnols")))
    earliest_id, fnol = sorted(records, key=lambda row: (row[1], row[0]))[0]
    verdict = "OK" if ack < status < pay else "FIX"
    return _head(pairs) + [
        ("claims", str(len(rows))),
        ("earliest_id", earliest_id),
        ("ack_due", (fnol + datetime.timedelta(days=ack)).isoformat()),
        ("status_due", (fnol + datetime.timedelta(days=status)).isoformat()),
        ("pay_due", (fnol + datetime.timedelta(days=pay)).isoformat()),
        ("verdict", verdict),
    ]


def _solve_bordereaux(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    params = _params(_one(pairs, "Bordereau"), "Bordereau")
    _need(params, ("tol",), "Bordereau")
    tolerance = _int(params["tol"], "Bordereau tolerance")
    if tolerance < 0:
        raise CardError("Bordereau tolerance must be zero or above")
    rows = _recs(pairs, "Ledger", 5)
    seen: set[str] = set()
    tied = 0
    delta = 0
    worst = "NONE"
    worst_abs = 0
    for cid, prior_text, change_text, paid_text, current_text in rows:
        if cid in seen:
            raise CardError("ClaimLedger must use one id per claim")
        seen.add(cid)
        prior = _int(prior_text, "Ledger")
        change = _int(change_text, "Ledger")
        paid = _int(paid_text, "Ledger")
        current = _int(current_text, "Ledger")
        if min(prior, paid, current) < 0:
            raise CardError("ClaimLedger reserves and paid losses must be zero or above")
        diff = prior + change - paid - current
        delta += diff
        if abs(diff) <= tolerance:
            tied += 1
        elif abs(diff) > worst_abs or (abs(diff) == worst_abs and cid < worst):
            worst, worst_abs = cid, abs(diff)
    breaks = len(rows) - tied
    return _head(pairs) + [
        ("claims", str(len(rows))),
        ("tied", str(tied)),
        ("breaks", str(breaks)),
        ("delta_cents", str(delta)),
        ("worst_id", worst),
        ("verdict", "PASS" if breaks == 0 else "FIX"),
    ]


def _add_months(day: datetime.date, months: int) -> datetime.date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, min(day.day, last))


def _solve_claimsmade(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    terms = _params(_one(pairs, "Terms"), "Terms")
    _need(terms, ("retro", "incep", "exp", "erp"), "Terms")
    retro = _ymd(terms["retro"], "PolicyTerms retro")
    incep = _ymd(terms["incep"], "PolicyTerms incep")
    expiry = _ymd(terms["exp"], "PolicyTerms exp")
    erp = _int(terms["erp"], "PolicyTerms erp")
    if not retro < incep < expiry or erp < 0:
        raise CardError("PolicyTerms dates must run retro, incep, exp and the ERP months must be zero or above")
    erp_end = _add_months(expiry, erp)
    rows = _recs(pairs, "Notices", 5)
    seen: set[str] = set()
    retro_bad = 0
    window_bad = 0
    prior_bad = 0
    covered = 0
    for nid, act_text, made_text, reported_text, prior in rows:
        if nid in seen:
            raise CardError("ClaimNotices must use one id per notice")
        seen.add(nid)
        if prior not in {"yes", "no"}:
            raise CardError("ClaimNotices prior must be yes or no")
        act = _ymd(act_text, "ClaimNotices act")
        made = _ymd(made_text, "ClaimNotices made")
        reported = _ymd(reported_text, "ClaimNotices reported")
        bad_retro = act < retro
        bad_window = made < incep or made > erp_end or reported < made or reported > erp_end
        bad_prior = prior == "yes"
        retro_bad += 1 if bad_retro else 0
        window_bad += 1 if bad_window else 0
        prior_bad += 1 if bad_prior else 0
        if not (bad_retro or bad_window or bad_prior):
            covered += 1
    return _head(pairs) + [
        ("notices", str(len(rows))),
        ("covered", str(covered)),
        ("retro_bad", str(retro_bad)),
        ("window_bad", str(window_bad)),
        ("prior_bad", str(prior_bad)),
        ("verdict", "PASS" if retro_bad + window_bad + prior_bad == 0 else "FIX"),
    ]


def _solve_auto(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    coverage = _params(_one(pairs, "Auto"), "Auto")
    _need(coverage, ("symbols", "mcs90", "hazmat"), "Auto")
    symbols = sorted({_int(item.strip(), "AutoCoverage symbols") for item in coverage["symbols"].split(",") if item.strip()})
    if not symbols or any(symbol < 1 or symbol > 9 for symbol in symbols):
        raise CardError("AutoCoverage symbols must be 1 to 9")
    mcs90 = _int(coverage["mcs90"], "AutoCoverage mcs90")
    hazmat_limit = _int(coverage["hazmat"], "AutoCoverage hazmat")
    if mcs90 <= 0 or hazmat_limit <= 0:
        raise CardError("AutoCoverage limits must be positive")
    rows = _recs(pairs, "Units", 3)
    seen: set[str] = set()
    short = 0
    for uid, gvw_text, haz_text in rows:
        if uid in seen:
            raise CardError("AutoUnits must use one id per unit")
        seen.add(uid)
        if haz_text not in {"yes", "no"}:
            raise CardError("AutoUnits hazmat must be yes or no")
        gvw = _int(gvw_text, "Units")
        if gvw <= 0:
            raise CardError("AutoUnits GVW must be positive")
        required = hazmat_limit if haz_text == "yes" else MCS90_FLOOR
        needed = haz_text == "yes" or gvw > 10000
        if needed and mcs90 < required:
            short += 1
    symbol_gap = 1 if 7 in symbols and 1 not in symbols else 0
    return _head(pairs) + [
        ("units", str(len(rows))),
        ("symbols", ",".join(str(symbol) for symbol in symbols)),
        ("mcs90_cents", str(mcs90 * 100)),
        ("symbol_gap", str(symbol_gap)),
        ("short_units", str(short)),
        ("verdict", "PASS" if symbol_gap == 0 and short == 0 else "FIX"),
    ]


def _solve_clawback(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    split = _params(_one(pairs, "Clawback"), "Clawback")
    _need(split, ("pct", "window"), "Clawback")
    pct = _dec(split["pct"], "ClawbackSplit pct")
    window = _int(split["window"], "ClawbackSplit window")
    if not 0 <= pct <= 100 or window < 0:
        raise CardError("ClawbackSplit needs a percent from 0 to 100 and a window at zero or above")
    rows = _recs(pairs, "Cancels", 4)
    seen: set[str] = set()
    total = 0
    full = 0
    partial = 0
    for pid, premium_text, line, months_text in rows:
        if pid in seen:
            raise CardError("CancelledPolicies must use one id per policy")
        seen.add(pid)
        if line not in {"prop", "life"}:
            raise CardError("CancelledPolicies line must be prop or life")
        premium = _int(premium_text, "Cancels")
        months = _int(months_text, "Cancels")
        if premium < 0 or months < 0:
            raise CardError("CancelledPolicies return premium and months must be zero or above")
        if line == "life" and months < window:
            charge = premium
            full += 1
        else:
            charge = int(_q(Decimal(premium) * pct / Decimal(100), 0))
            partial += 1
        total += charge
    return _head(pairs) + [
        ("policies", str(len(rows))),
        ("chargeback_cents", str(total)),
        ("full_debits", str(full)),
        ("pct_debits", str(partial)),
        ("verdict", "DEBIT" if total > 0 else "NONE"),
    ]


def _solve_fault(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rule = _params(_one(pairs, "Fault"), "Fault")
    _need(rule, ("bar", "basis", "loss"), "Fault")
    bar = _int(rule["bar"], "FaultRule bar")
    basis = rule["basis"]
    loss = _int(rule["loss"], "FaultRule loss")
    if not 0 <= bar <= 100 or basis not in {"pure", "modified", "51"} or loss <= 0:
        raise CardError("FaultRule needs a bar from 0 to 100, basis pure, modified or 51 and a positive loss")
    rows = _recs(pairs, "Parties", 2)
    seen: set[str] = set()
    total_pct = 0
    claimant_pct = None
    for pid, pct_text in rows:
        if pid in seen:
            raise CardError("FaultTable must use one id per party")
        seen.add(pid)
        pct = _int(pct_text, "Parties")
        if not 0 <= pct <= 100:
            raise CardError("FaultTable fault percents must fall from 0 to 100")
        total_pct += pct
        if pid == "CL":
            claimant_pct = pct
    if total_pct != 100:
        raise CardError("FaultTable fault percents must sum to 100")
    if claimant_pct is None:
        raise CardError("FaultTable must hold the CL claimant row")
    if basis == "pure":
        barred = False
    elif basis == "modified":
        barred = claimant_pct >= bar
    else:
        barred = claimant_pct >= 51
    loss_cents = loss * 100
    recovery = 0 if barred else int(_q(Decimal(loss_cents) * Decimal(100 - claimant_pct) / Decimal(100), 0))
    claimant_cents = loss_cents - recovery
    return _head(pairs) + [
        ("parties", str(len(rows))),
        ("claimant_pct", str(claimant_pct)),
        ("barred", _yes(barred)),
        ("recovery_cents", str(recovery)),
        ("claimant_cents", str(claimant_cents)),
        ("verdict", "TIE" if recovery + claimant_cents == loss_cents else "DELTA"),
    ]


def _solve_cope(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _params(_one(pairs, "Cope"), "Cope")
    _need(rules, ("min_spr", "max_dist", "min_year"), "Cope")
    min_spr = _int(rules["min_spr"], "CopeRules min_spr")
    max_dist = _int(rules["max_dist"], "CopeRules max_dist")
    min_year = _int(rules["min_year"], "CopeRules min_year")
    year = _entity_date(pairs)[1].year
    if not 0 <= min_spr <= 100 or max_dist < 0 or min_year < 1800:
        raise CardError("CopeRules need a sprinkler percent, a distance and a minimum year")
    rows = _recs(pairs, "Risks", 8)
    seen: set[str] = set()
    class_bad = 0
    year_bad = 0
    low_spr = 0
    far = 0
    for rid, cls_text, occ, spr_text, roof_text, wire_text, plumb_text, dist_text in rows:
        if rid in seen:
            raise CardError("CopeRisks must use one id per risk")
        seen.add(rid)
        if not re.fullmatch(r"[A-Za-z]+", occ):
            raise CardError("CopeRisks occupancy must be one short word")
        cls = _int(cls_text, "Risks")
        spr = _int(spr_text, "Risks")
        roof = _int(roof_text, "Risks")
        wire = _int(wire_text, "Risks")
        plumb = _int(plumb_text, "Risks")
        dist = _int(dist_text, "Risks")
        if not 0 <= spr <= 100 or dist < 0:
            raise CardError("CopeRisks sprinkler percent and distance must be in range")
        if cls not in {1, 2, 3, 4, 5, 6}:
            class_bad += 1
        if any(field < min_year or field > year for field in (roof, wire, plumb)):
            year_bad += 1
        if spr < min_spr:
            low_spr += 1
        if dist > max_dist:
            far += 1
    bad = class_bad + year_bad + low_spr + far
    return _head(pairs) + [
        ("risks", str(len(rows))),
        ("class_bad", str(class_bad)),
        ("year_bad", str(year_bad)),
        ("low_spr", str(low_spr)),
        ("far_exposure", str(far)),
        ("verdict", "PASS" if bad == 0 else "FIX"),
    ]


def _solve_credibility(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    basis = _params(_one(pairs, "Cred"), "Cred")
    _need(basis, ("nfull", "complement"), "Cred")
    nfull = _int(basis["nfull"], "Credibility nfull")
    complement = _int(basis["complement"], "Credibility complement")
    if nfull <= 0 or complement < 0:
        raise CardError("Credibility needs a positive full-credibility count and a complement at zero or above")
    rows = _recs(pairs, "Classes", 3)
    seen: set[str] = set()
    claims = 0
    exposures = 0
    for cid, claims_text, exp_text in rows:
        if cid in seen:
            raise CardError("ClassExperience must use one id per class")
        seen.add(cid)
        c = _int(claims_text, "Classes")
        e = _int(exp_text, "Classes")
        if c < 0 or e <= 0:
            raise CardError("ClassExperience claims must be zero or above and exposure positive")
        claims += c
        exposures += e
    with localcontext() as ctx:
        ctx.prec = 40
        z = min(Decimal(1), (Decimal(exposures) / Decimal(nfull)).sqrt())
    observed = Decimal(100) * Decimal(claims) / Decimal(exposures)
    complement_dec = Decimal(complement)
    blended = z * observed + (Decimal(1) - z) * complement_dec
    low, high = min(observed, complement_dec), max(observed, complement_dec)
    return _head(pairs) + [
        ("classes", str(len(rows))),
        ("exposures", str(exposures)),
        ("z", _s(z, 4)),
        ("observed_cents", _s(observed, 2)),
        ("complement_cents", str(complement)),
        ("blended_cents", _s(blended, 2)),
        ("verdict", "TIE" if low <= blended <= high else "DELTA"),
    ]


def _solve_cyber_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    gates = _params(_one(pairs, "Gates"), "Gates")
    _need(gates, ("mfa", "edr", "backup", "eol"), "Gates")
    mfa = _int(gates["mfa"], "CyberGates mfa")
    edr = _int(gates["edr"], "CyberGates edr")
    backup = _int(gates["backup"], "CyberGates backup")
    eol = _int(gates["eol"], "CyberGates eol")
    if mfa not in (0, 1) or backup not in (0, 1) or not 0 <= edr <= 100 or eol < 0:
        raise CardError("CyberGates mfa and backup must be 0 or 1, edr a percent and eol a count")
    rows = _recs(pairs, "Apps", 6)
    seen: set[str] = set()
    passed = 0
    mfa_fail = 0
    edr_fail = 0
    backup_fail = 0
    eol_fail = 0
    for aid, admin_text, email_text, edr_text, backup_text, eol_text in rows:
        if aid in seen:
            raise CardError("CyberApps must use one id per applicant")
        seen.add(aid)
        admin = _int(admin_text, "Apps")
        email = _int(email_text, "Apps")
        app_edr = _int(edr_text, "Apps")
        app_backup = _int(backup_text, "Apps")
        app_eol = _int(eol_text, "Apps")
        if admin not in (0, 1) or email not in (0, 1) or app_backup not in (0, 1) or not 0 <= app_edr <= 100 or app_eol < 0:
            raise CardError("CyberApps flags must be 0 or 1, edr a percent and eol a count")
        bad_mfa = admin != 1 or email != 1
        bad_edr = app_edr < edr
        bad_backup = app_backup != 1
        bad_eol = app_eol > eol
        mfa_fail += 1 if bad_mfa else 0
        edr_fail += 1 if bad_edr else 0
        backup_fail += 1 if bad_backup else 0
        eol_fail += 1 if bad_eol else 0
        if not (bad_mfa or bad_edr or bad_backup or bad_eol):
            passed += 1
    return _head(pairs) + [
        ("apps", str(len(rows))),
        ("pass", str(passed)),
        ("mfa_fail", str(mfa_fail)),
        ("edr_fail", str(edr_fail)),
        ("backup_fail", str(backup_fail)),
        ("eol_fail", str(eol_fail)),
        ("verdict", "PASS" if passed == len(rows) else "FIX"),
    ]


def _solve_sublimits(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    limits = _params(_one(pairs, "Sublimits"), "Sublimits")
    _need(limits, ("occ", "agg", "bi"), "Sublimits")
    occ = _int(limits["occ"], "DecLimits occ")
    agg = _int(limits["agg"], "DecLimits agg")
    bi = _int(limits["bi"], "DecLimits bi")
    if min(occ, agg, bi) <= 0:
        raise CardError("DecLimits occurrence, aggregate and BI hours must be positive")
    covers = _params(_one(pairs, "Limits"), "Limits")
    _need(covers, ("ext", "fraud", "brick", "bi"), "Limits")
    if set(covers) != {"ext", "fraud", "brick", "bi"}:
        raise CardError("CyberSublimits must hold ext, fraud, brick and bi")
    values = [_int(covers[key], "Limits") for key in ("ext", "fraud", "brick", "bi")]
    if min(values) <= 0:
        raise CardError("CyberSublimits values must be positive")
    total = sum(values)
    over = sum(1 for value in values if value > occ)
    agg_ok = total <= agg
    return _head(pairs) + [
        ("covers", str(len(values))),
        ("sum_cents", str(total * 100)),
        ("over_occ", str(over)),
        ("agg_ok", _yes(agg_ok)),
        ("bi_hours", str(bi)),
        ("verdict", "PASS" if over == 0 and agg_ok else "FIX"),
    ]


def _solve_breach(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _params(_one(pairs, "Breach"), "Breach")
    _need(rules, ("ag", "res"), "Breach")
    ag_days = _int(rules["ag"], "BreachRules ag")
    res_days = _int(rules["res"], "BreachRules res")
    if ag_days <= 0 or res_days <= 0:
        raise CardError("BreachRules days must be positive")
    _name, as_of = _entity_date(pairs)
    year = as_of.year
    rows = _recs(pairs, "Exposures", 4)
    seen: set[str] = set()
    pii_total = 0
    contain_max = 0
    ag_due: datetime.date | None = None
    res_due: datetime.date | None = None
    for state, first_text, contained_text, pii_text in rows:
        if state in seen:
            raise CardError("BreachExposures must use one row per state")
        seen.add(state)
        if not re.fullmatch(r"[A-Z]{2}", state):
            raise CardError("BreachExposures state must be a two-letter code")
        first = _md(first_text, year, "BreachExposures first")
        contained = _md(contained_text, year, "BreachExposures contained")
        pii = _int(pii_text, "Exposures")
        if pii < 0 or contained < first:
            raise CardError("BreachExposures PII must be zero or above and containment must follow first sight")
        pii_total += pii
        contain_max = max(contain_max, (contained - first).days)
        ag = first + datetime.timedelta(days=ag_days)
        res = first + datetime.timedelta(days=res_days)
        ag_due = ag if ag_due is None or ag < ag_due else ag_due
        res_due = res if res_due is None or res < res_due else res_due
    return _head(pairs) + [
        ("states", str(len(rows))),
        ("pii_total", str(pii_total)),
        ("contain_days", str(contain_max)),
        ("ag_due", ag_due.isoformat() if ag_due else "NONE"),
        ("res_due", res_due.isoformat() if res_due else "NONE"),
        ("verdict", "LATE" if as_of > ag_due else "OK"),
    ]


def _solve_panel(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    rules = _params(_one(pairs, "Panel"), "Panel")
    _need(rules, ("law", "forensic", "pr", "hotline"), "Panel")
    caps = {key: _int(rules[key], "Panel") for key in ("law", "forensic", "pr")}
    hotline = _int(rules["hotline"], "PanelRules hotline")
    if min(caps.values()) <= 0 or hotline <= 0:
        raise CardError("PanelRules caps and hotline must be positive")
    rows = _recs(pairs, "Vendors", 4)
    seen: set[str] = set()
    over_rate = 0
    hotline_bad = 0
    max_rate = 0
    for vid, kind, rate_text, hours_text in rows:
        if vid in seen:
            raise CardError("PanelVendors must use one id per vendor")
        seen.add(vid)
        if kind not in caps:
            raise CardError("PanelVendors kind must be law, forensic or pr")
        rate = _int(rate_text, "Vendors")
        hours = _int(hours_text, "Vendors")
        if rate <= 0 or hours < 0:
            raise CardError("PanelVendors rates must be positive and hotline hours zero or above")
        over_rate += 1 if rate > caps[kind] else 0
        hotline_bad += 1 if hours < hotline else 0
        max_rate = max(max_rate, rate)
    return _head(pairs) + [
        ("vendors", str(len(rows))),
        ("over_rate", str(over_rate)),
        ("hotline_bad", str(hotline_bad)),
        ("max_rate", str(max_rate)),
        ("verdict", "PASS" if over_rate == 0 and hotline_bad == 0 else "FIX"),
    ]


SOLVERS = {
    "gov-ins-cancel-statutory-notice": _solve_notice,
    "gov-ins-captive-solvency-ratios": _solve_captive,
    "gov-ins-cargo-osd-claim-tieout": _solve_cargo,
    "gov-ins-carrier-appointment-gate": _solve_appointment,
    "gov-ins-cat-pml-cresta-rollup": _solve_cresta,
    "gov-ins-cat-xol-reinstatement": _solve_xol,
    "gov-ins-chain-ladder-ibnr-proj": _solve_ibnr,
    "gov-ins-chain-ladder-ldf-cdf": _solve_ldf,
    "gov-ins-claim-statutory-sla-ics": _solve_claim_sla,
    "gov-ins-claims-bordereaux-tieout": _solve_bordereaux,
    "gov-ins-claimsmade-retro-date": _solve_claimsmade,
    "gov-ins-comm-auto-symbol-mcs90": _solve_auto,
    "gov-ins-commission-clawback-calc": _solve_clawback,
    "gov-ins-comparative-fault-split": _solve_fault,
    "gov-ins-cope-data-completeness": _solve_cope,
    "gov-ins-credibility-pure-prem": _solve_credibility,
    "gov-ins-cyber-app-mfa-edr-gate": _solve_cyber_gate,
    "gov-ins-cyber-decpage-sublimits": _solve_sublimits,
    "gov-ins-cyber-incident-breach-sla": _solve_breach,
    "gov-ins-cyber-panel-sla-matrix": _solve_panel,
}


def _proof(lines: list[str], task_id: str) -> str:
    payload = json.dumps({"lines": lines, "task_id": task_id}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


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
    _check_signature(task_id, pairs)
    answer = SOLVERS[task_id](pairs)
    lines = [f"{label}: {value}" for label, value in answer]
    return json.dumps(
        {"task_id": task_id, "lines": lines, "proof": _proof(lines, task_id)},
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )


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
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered. Output one JSON card with task_id and a lines array.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
