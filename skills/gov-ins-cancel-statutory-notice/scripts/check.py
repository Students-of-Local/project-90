#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-ins-cancel-statutory-notice skill.

Layer 1 (runtime) reads only the brief and the candidate card, verifies that the
brief task_id matches its cue and key signature, recomputes the answer from the
brief alone, compares every candidate row exactly, and grounds every echoed
identity value in the brief text. It prints rule-only FIX lines and never names
an expected value. Layer 2 (grade) runs Layer 1, requires the candidate task_id
to match the expected card and dispatches on task_id to twenty task graders.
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


# ==== checker layer begin ====


GRADE_FIELDS = {
    "gov-ins-cancel-statutory-notice": ("entity", "date", "policies", "nonpay", "underwriting", "short", "worst_id", "verdict"),
    "gov-ins-captive-solvency-ratios": ("entity", "date", "nwp_pct", "res_pct", "collateral_cents", "required_cents", "short_cents", "verdict"),
    "gov-ins-cargo-osd-claim-tieout": ("entity", "date", "bols", "short_units", "damage_lb", "claim_cents", "cap_cents", "payable_cents", "verdict"),
    "gov-ins-carrier-appointment-gate": ("entity", "date", "bound", "required", "gaps", "missing", "worst_id", "verdict"),
    "gov-ins-cat-pml-cresta-rollup": ("entity", "date", "zones", "tiv_cents", "max_zone_pct", "pml_cents", "aal_cents", "verdict"),
    "gov-ins-cat-xol-reinstatement": ("entity", "date", "events", "aggregate_loss_cents", "recovered_cents", "reinstatement_cents", "net_cents", "verdict"),
    "gov-ins-chain-ladder-ibnr-proj": ("entity", "date", "ays", "reported_cents", "ultimate_cents", "ibnr_cents", "verdict"),
    "gov-ins-chain-ladder-ldf-cdf": ("entity", "date", "ldf12", "ldf23", "cdf12", "cdf24", "cdf36", "basis", "verdict"),
    "gov-ins-claim-statutory-sla-ics": ("entity", "date", "claims", "earliest_id", "ack_due", "status_due", "pay_due", "verdict"),
    "gov-ins-claims-bordereaux-tieout": ("entity", "date", "claims", "tied", "breaks", "delta_cents", "worst_id", "verdict"),
    "gov-ins-claimsmade-retro-date": ("entity", "date", "notices", "covered", "retro_bad", "window_bad", "prior_bad", "verdict"),
    "gov-ins-comm-auto-symbol-mcs90": ("entity", "date", "units", "symbols", "mcs90_cents", "symbol_gap", "short_units", "verdict"),
    "gov-ins-commission-clawback-calc": ("entity", "date", "policies", "chargeback_cents", "full_debits", "pct_debits", "verdict"),
    "gov-ins-comparative-fault-split": ("entity", "date", "parties", "claimant_pct", "barred", "recovery_cents", "claimant_cents", "verdict"),
    "gov-ins-cope-data-completeness": ("entity", "date", "risks", "class_bad", "year_bad", "low_spr", "far_exposure", "verdict"),
    "gov-ins-credibility-pure-prem": ("entity", "date", "classes", "exposures", "z", "observed_cents", "complement_cents", "blended_cents", "verdict"),
    "gov-ins-cyber-app-mfa-edr-gate": ("entity", "date", "apps", "pass", "mfa_fail", "edr_fail", "backup_fail", "eol_fail", "verdict"),
    "gov-ins-cyber-decpage-sublimits": ("entity", "date", "covers", "sum_cents", "over_occ", "agg_ok", "bi_hours", "verdict"),
    "gov-ins-cyber-incident-breach-sla": ("entity", "date", "states", "pii_total", "contain_days", "ag_due", "res_due", "verdict"),
    "gov-ins-cyber-panel-sla-matrix": ("entity", "date", "vendors", "over_rate", "hotline_bad", "max_rate", "verdict"),
}

TOP_KEYS = {"task_id", "lines"}
EXEMPT_TOKENS = {
    "pass", "fix", "tie", "capped", "delta", "ok", "late", "debit", "none",
    "yes", "no", "volume", "simple", "wind", "quake", "prop", "life",
    "law", "forensic", "pr",
}


class _Card:
    __slots__ = ("task_id", "pairs", "text")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]], text: str) -> None:
        self.task_id = task_id
        self.pairs = pairs
        self.text = text


def _proof(lines: list[str], task_id: str) -> str:
    payload = json.dumps({"lines": lines, "task_id": task_id}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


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
    keys = set(data)
    if keys not in (TOP_KEYS, {"task_id", "lines", "proof"}):
        return None, ["FIX: Output must have exactly task_id and lines, with an optional proof key."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    if "proof" in data:
        if not isinstance(data["proof"], str) or data["proof"] != _proof([str(part) for part in raw_lines], task_id):
            return None, ["FIX: proof digest does not match the card payload."]
    return _Card(task_id, pairs, "\n".join(str(line) for line in raw_lines)), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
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
        pairs = _parse_lines(data["lines"])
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


def _record_ids(pairs: list[tuple[str, str]], task_id: str) -> list[str]:
    ids: list[str] = []
    for chunk in _one(pairs, RECORD_KEY[task_id]).split(";"):
        token = chunk.strip().split(" ", 1)[0]
        if token and "=" not in token and ID_RE.fullmatch(token) and len(token) >= 2:
            ids.append(token)
    return ids


def _ground(source: _Card, got: _Card, task_id: str) -> list[str]:
    fixes: list[str] = []
    fields = {_label_key(label): value for label, value in got.pairs}
    entity = fields.get("entity", "")
    date = fields.get("date", "")
    if not entity or entity not in source.text:
        fixes.append("FIX: entity must copy the name printed on the Entity line verbatim.")
    if not date or date not in source.text:
        fixes.append("FIX: date must copy the Date value printed on the Entity line verbatim.")
    ids = set(_record_ids(source.pairs, task_id))
    source_low = source.text.lower()
    for index, (label, value) in enumerate(got.pairs):
        for token in re.findall(r"[A-Za-z][A-Za-z0-9._-]*", value):
            if token.casefold() in EXEMPT_TOKENS or token in source.text:
                continue
            if token in ids:
                fixes.append(f"FIX: lines[{index}] must copy record id {token} from the brief verbatim.")
            elif token.casefold() in source_low:
                fixes.append(f"FIX: lines[{index}] must copy {token} with the case printed in the brief.")
            if fixes and len(fixes) >= 2:
                return fixes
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
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    if _one(source.pairs, "Task") != CUES[source.task_id]:
        return ["FIX: The brief Task line does not match its task_id. Copy the brief rows exactly."]
    try:
        want = SOLVERS[source.task_id](source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy every brief row exactly."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    return _ground(source, card, source.task_id)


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
    return fixes


def _counts(got: _Card, labels: tuple[str, ...]) -> list[int] | None:
    values = [_int_value(got, label) for label in labels]
    if any(value is None for value in values):
        return None
    return [int(value) for value in values]


def _grade_notice(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    counts = _counts(got, ("policies", "nonpay", "underwriting", "short"))
    if counts is None:
        return ["FAIL: the policy counts must be integers."]
    policies, nonpay, uw, short = counts
    if nonpay + uw != policies or short > policies or min(policies, short) < 0:
        return ["FAIL: nonpayment plus underwriting must equal the policy count and short must fit inside it."]
    if (short == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no notice is short of its statutory tier."]
    return []


def _grade_captive(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    collateral, required, short = (_int_value(got, key) for key in ("collateral_cents", "required_cents", "short_cents"))
    nwp, res = _dec_value(got, "nwp_pct"), _dec_value(got, "res_pct")
    if None in (collateral, required, short, nwp, res) or min(collateral, required, short) < 0:
        return ["FAIL: the collateral and ratio values must be numeric and non-negative."]
    if short != max(required - collateral, 0):
        return ["FAIL: the collateral shortfall must equal required minus collateral at zero floor."]
    if (nwp <= Decimal(300) and res <= Decimal(100) and short == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when both ratios and collateral clear."]
    return []


def _grade_cargo(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("bols", "short_units", "damage_lb", "claim_cents", "cap_cents", "payable_cents"))
    if values is None:
        return ["FAIL: the cargo counts and cents must be integers."]
    bols, short, damage, claim, cap, payable = values
    if min(values) < 0 or short < 0 or damage < 0:
        return ["FAIL: the cargo counts and cents must be zero or above."]
    if payable > claim or payable > cap:
        return ["FAIL: the payable claim cannot exceed the claim or the carrier cap."]
    if (payable == claim) != (_value(got, "verdict") == "TIE"):
        return ["FAIL: the verdict must be TIE exactly when the claim is paid without a cap."]
    return []


def _grade_appointment(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("bound", "required", "gaps", "missing"))
    if values is None:
        return ["FAIL: the appointment counts must be integers."]
    bound, required, gaps, missing = values
    if min(values) < 0 or required > bound or missing > gaps:
        return ["FAIL: required policies must fit inside bound policies and missing inside gaps."]
    if (gaps == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no appointment gap exists."]
    return []


def _grade_cresta(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    zones = _int_value(got, "zones")
    tiv, pml, aal = (_int_value(got, key) for key in ("tiv_cents", "pml_cents", "aal_cents"))
    pct = _dec_value(got, "max_zone_pct")
    if None in (zones, tiv, pml, aal, pct) or zones < 1 or min(tiv, pml, aal) < 0:
        return ["FAIL: the zone count must be positive and the TIV, PML and AAL zero or above."]
    if not 0 <= pct <= 100:
        return ["FAIL: the largest zone share must fall from zero to one hundred percent."]
    if pml > tiv or aal > pml:
        return ["FAIL: the PML cannot exceed TIV and the AAL cannot exceed the PML."]
    return []


def _grade_xol(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("events", "aggregate_loss_cents", "recovered_cents", "reinstatement_cents", "net_cents"))
    if values is None:
        return ["FAIL: the catastrophe treaty values must be integers."]
    events, aggregate, recovered, reinstatement, net = values
    if events < 1 or min(aggregate, recovered, reinstatement) < 0:
        return ["FAIL: the event count must be positive and the money values zero or above."]
    if recovered > aggregate or reinstatement > recovered or net != recovered - reinstatement:
        return ["FAIL: recovery must fit inside the aggregate loss and net must equal recovery minus reinstatement."]
    return []


def _grade_ibnr(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("ays", "reported_cents", "ultimate_cents", "ibnr_cents"))
    if values is None:
        return ["FAIL: the reserve values must be integers."]
    ays, reported, ultimate, ibnr = values
    if ays < 1 or min(reported, ultimate, ibnr) < 0:
        return ["FAIL: the accident year count must be positive and the reserve values zero or above."]
    if ultimate < reported or ibnr != ultimate - reported:
        return ["FAIL: ultimate must be at least reported and IBNR must equal ultimate minus reported."]
    return []


def _grade_ldf(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    ldf12, ldf23 = _dec_value(got, "ldf12"), _dec_value(got, "ldf23")
    cdf12, cdf24, cdf36 = (_dec_value(got, key) for key in ("cdf12", "cdf24", "cdf36"))
    if None in (ldf12, ldf23, cdf12, cdf24, cdf36):
        return ["FAIL: the LDF and CDF values must be numbers."]
    if min(ldf12, ldf23, cdf36) < 1 or cdf12 < cdf24 or cdf24 < cdf36:
        return ["FAIL: development factors must be one or above and cumulative factors must not increase with age."]
    return []


def _grade_claim_sla(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claims = _int_value(got, "claims")
    ack, status, pay = (_date(_value(got, key) or "", key) for key in ("ack_due", "status_due", "pay_due"))
    if claims is None or claims < 1:
        return ["FAIL: the claim count must be a positive integer."]
    verdict = _value(got, "verdict")
    if verdict not in {"OK", "FIX"}:
        return ["FAIL: the verdict must be OK or FIX."]
    if verdict == "OK" and not ack < status < pay:
        return ["FAIL: an OK diary must run acknowledgement, status and payment in order."]
    return []


def _grade_bordereaux(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("claims", "tied", "breaks", "delta_cents"))
    if values is None:
        return ["FAIL: the bordereau counts must be integers."]
    claims, tied, breaks, delta = values
    if claims < 1 or tied + breaks != claims or min(tied, breaks) < 0:
        return ["FAIL: tied and broken claims must add up to the claim count."]
    if (breaks == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no claim breaks the roll-forward."]
    return []


def _grade_claimsmade(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("notices", "covered", "retro_bad", "window_bad", "prior_bad"))
    if values is None:
        return ["FAIL: the claims-made counts must be integers."]
    notices, covered, retro, window, prior = values
    if notices < 1 or covered + max(retro, window, prior) > notices or min(values) < 0:
        return ["FAIL: the covered and failed notices must fit inside the notice count."]
    if (retro + window + prior == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no retro, window or prior-knowledge fault exists."]
    return []


def _grade_auto(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    units, gap, short = (_int_value(got, key) for key in ("units", "symbol_gap", "short_units"))
    mcs90 = _int_value(got, "mcs90_cents")
    if None in (units, gap, short, mcs90) or units < 1 or gap not in (0, 1) or not 0 <= short <= units:
        return ["FAIL: the unit count must be positive, the symbol gap zero or one and the short units inside the unit count."]
    if not re.fullmatch(r"[1-9](,[1-9])*", _value(got, "symbols") or ""):
        return ["FAIL: symbols must be one or more comma separated coverage symbols from 1 to 9."]
    if (gap == 0 and short == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when the symbol and limit gaps are clear."]
    return []


def _grade_clawback(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    policies, chargeback, full, partial = _counts(got, ("policies", "chargeback_cents", "full_debits", "pct_debits")) or [None] * 4
    if None in (policies, chargeback, full, partial) or policies < 1 or chargeback < 0 or full + partial != policies:
        return ["FAIL: full and percentage debits must add up to the policy count."]
    if (chargeback > 0) != (_value(got, "verdict") == "DEBIT"):
        return ["FAIL: the verdict must be DEBIT exactly when a chargeback is due."]
    return []


def _grade_fault(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    parties, pct, recovery, claimant = _counts(got, ("parties", "claimant_pct", "recovery_cents", "claimant_cents")) or [None] * 4
    if None in (parties, pct, recovery, claimant) or parties < 2 or not 0 <= pct <= 100 or min(recovery, claimant) < 0:
        return ["FAIL: the party count must be two or more and the fault and recovery values in range."]
    if _value(got, "barred") not in {"yes", "no"}:
        return ["FAIL: barred must be yes or no."]
    if recovery + claimant <= 0:
        return ["FAIL: the recovery and claimant shares must cover the loss."]
    return []


def _grade_cope(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("risks", "class_bad", "year_bad", "low_spr", "far_exposure"))
    if values is None:
        return ["FAIL: the COPE counts must be integers."]
    risks, cls, year, spr, far = values
    if risks < 1 or min(values) < 0 or max(cls, year, spr, far) > risks:
        return ["FAIL: each COPE finding count must fit inside the risk count."]
    if (sum(values[1:]) == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no COPE field fails."]
    return []


def _grade_credibility(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    classes, exposures = _int_value(got, "classes"), _int_value(got, "exposures")
    z = _dec_value(got, "z")
    observed, complement, blended = (_dec_value(got, key) for key in ("observed_cents", "complement_cents", "blended_cents"))
    if None in (classes, exposures, z, observed, complement, blended) or classes < 1 or exposures < 1:
        return ["FAIL: the class count and exposure must be positive and the credibility values numeric."]
    if not 0 <= z <= 1:
        return ["FAIL: the credibility factor must fall from zero to one."]
    if not min(observed, complement) <= blended <= max(observed, complement):
        return ["FAIL: the blended pure premium must fall between the observed and complement values."]
    return []


def _grade_cyber_gate(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _counts(got, ("apps", "pass", "mfa_fail", "edr_fail", "backup_fail", "eol_fail"))
    if values is None:
        return ["FAIL: the cyber gate counts must be integers."]
    apps, passed, mfa, edr, backup, eol = values
    if apps < 1 or passed > apps or any(count > apps for count in (mfa, edr, backup, eol)) or min(values) < 0:
        return ["FAIL: every gate failure count and the pass count must fit inside the applicant count."]
    if (passed == apps) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when every applicant clears every gate."]
    return []


def _grade_sublimits(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    covers, total, over, bi = _counts(got, ("covers", "sum_cents", "over_occ", "bi_hours")) or [None] * 4
    if None in (covers, total, over, bi) or covers != 4 or total <= 0 or over < 0:
        return ["FAIL: four sublimits must sum to a positive total and the over-occurrence count cannot be negative."]
    if _value(got, "agg_ok") not in {"yes", "no"}:
        return ["FAIL: agg_ok must be yes or no."]
    if (over == 0 and _value(got, "agg_ok") == "yes") != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no sublimit exceeds the occurrence limit and the total fits the aggregate."]
    return []


def _grade_breach(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    states, pii, contain = _counts(got, ("states", "pii_total", "contain_days")) or [None] * 3
    if None in (states, pii, contain) or states < 1 or min(pii, contain) < 0:
        return ["FAIL: the state count must be positive and the PII and containment values zero or above."]
    _date(_value(got, "ag_due") or "", "ag_due")
    _date(_value(got, "res_due") or "", "res_due")
    if _value(got, "verdict") not in {"OK", "LATE"}:
        return ["FAIL: the verdict must be OK or LATE."]
    return []


def _grade_panel(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    vendors, over, hotline, max_rate = _counts(got, ("vendors", "over_rate", "hotline_bad", "max_rate")) or [None] * 4
    if None in (vendors, over, hotline, max_rate) or vendors < 1 or max_rate <= 0 or min(over, hotline) < 0:
        return ["FAIL: the vendor count and maximum rate must be positive and the failure counts zero or above."]
    if over > vendors or hotline > vendors:
        return ["FAIL: the over-rate and hotline findings must fit inside the vendor count."]
    if (over == 0 and hotline == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the verdict must be PASS exactly when no vendor exceeds a rate cap or fails hotline coverage."]
    return []


GRADERS = {
    "gov-ins-cancel-statutory-notice": _grade_notice,
    "gov-ins-captive-solvency-ratios": _grade_captive,
    "gov-ins-cargo-osd-claim-tieout": _grade_cargo,
    "gov-ins-carrier-appointment-gate": _grade_appointment,
    "gov-ins-cat-pml-cresta-rollup": _grade_cresta,
    "gov-ins-cat-xol-reinstatement": _grade_xol,
    "gov-ins-chain-ladder-ibnr-proj": _grade_ibnr,
    "gov-ins-chain-ladder-ldf-cdf": _grade_ldf,
    "gov-ins-claim-statutory-sla-ics": _grade_claim_sla,
    "gov-ins-claims-bordereaux-tieout": _grade_bordereaux,
    "gov-ins-claimsmade-retro-date": _grade_claimsmade,
    "gov-ins-comm-auto-symbol-mcs90": _grade_auto,
    "gov-ins-commission-clawback-calc": _grade_clawback,
    "gov-ins-comparative-fault-split": _grade_fault,
    "gov-ins-cope-data-completeness": _grade_cope,
    "gov-ins-credibility-pure-prem": _grade_credibility,
    "gov-ins-cyber-app-mfa-edr-gate": _grade_cyber_gate,
    "gov-ins-cyber-decpage-sublimits": _grade_sublimits,
    "gov-ins-cyber-incident-breach-sla": _grade_breach,
    "gov-ins-cyber-panel-sla-matrix": _grade_panel,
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
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != card.task_id:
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
