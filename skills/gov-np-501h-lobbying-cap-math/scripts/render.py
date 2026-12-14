#!/usr/bin/env python3
"""Deterministic solver for the twenty nonprofit, church and civic briefs.

The model copies one four line brief into a two key JSON card. This renderer parses
the copied lines tolerantly, finds the owning task from the unique params and records
keys, and runs one of twenty dedicated solvers. Money uses Decimal with
ROUND_HALF_UP; dates use the stdlib calendar. Output is one canonical compact JSON
object holding the copied lines, the computed answer lines, and a digest proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 60

TASK_IDS = (
    "gov-np-501h-lobbying-cap-math",
    "gov-np-990-sched-a-33pct-test",
    "gov-np-990-sched-b-5k-redact",
    "gov-np-990-sched-g-event-net",
    "gov-np-990-sched-j-exec-comp",
    "gov-np-990-sched-o-gov-check",
    "gov-np-990-tier-threshold-select",
    "gov-np-990pf-5pct-payout-math",
    "gov-np-animal-shelter-intake-fee",
    "gov-np-annual-meeting-ballot-dedup",
    "gov-np-annual-tithe-250-stmt",
    "gov-np-appeal-mail-suppress-list",
    "gov-np-assoc-ceu-pdh-attendance",
    "gov-np-benevolence-fund-cap-audit",
    "gov-np-bequest-expectancy-log",
    "gov-np-bike-coop-earnabike-log",
    "gov-np-blood-drive-slot-break",
    "gov-np-board-termlimit-quorum",
    "gov-np-booster-concession-split",
    "gov-np-building-campaign-loan-tie",
)

CUES = {
    "gov-np-501h-lobbying-cap-math": "501h lobbying cap math",
    "gov-np-990-sched-a-33pct-test": "Schedule A support test",
    "gov-np-990-sched-b-5k-redact": "Schedule B 5k redact",
    "gov-np-990-sched-g-event-net": "Schedule G event net",
    "gov-np-990-sched-j-exec-comp": "Schedule J comp table",
    "gov-np-990-sched-o-gov-check": "Part VI governance check",
    "gov-np-990-tier-threshold-select": "990 form tier pick",
    "gov-np-990pf-5pct-payout-math": "990PF payout math",
    "gov-np-animal-shelter-intake-fee": "Shelter adoption fee tie",
    "gov-np-annual-meeting-ballot-dedup": "Annual ballot dedupe",
    "gov-np-annual-tithe-250-stmt": "Tithe 250 statement",
    "gov-np-appeal-mail-suppress-list": "Appeal mail suppress",
    "gov-np-assoc-ceu-pdh-attendance": "CEU PDH attendance",
    "gov-np-benevolence-fund-cap-audit": "Benevolence cap audit",
    "gov-np-bequest-expectancy-log": "Bequest expectancy tie",
    "gov-np-bike-coop-earnabike-log": "Earn a bike credit",
    "gov-np-blood-drive-slot-break": "Blood drive slot grid",
    "gov-np-board-termlimit-quorum": "Board term limit audit",
    "gov-np-booster-concession-split": "Booster concession split",
    "gov-np-building-campaign-loan-tie": "Campaign vs draw tie",
}

PARAM_KEYS = {
    "lobby_params": "gov-np-501h-lobbying-cap-math",
    "support_params": "gov-np-990-sched-a-33pct-test",
    "schedb_params": "gov-np-990-sched-b-5k-redact",
    "event_params": "gov-np-990-sched-g-event-net",
    "comp_params": "gov-np-990-sched-j-exec-comp",
    "gov_params": "gov-np-990-sched-o-gov-check",
    "tier_params": "gov-np-990-tier-threshold-select",
    "pf_params": "gov-np-990pf-5pct-payout-math",
    "fee_params": "gov-np-animal-shelter-intake-fee",
    "ballot_params": "gov-np-annual-meeting-ballot-dedup",
    "tithe_params": "gov-np-annual-tithe-250-stmt",
    "mail_params": "gov-np-appeal-mail-suppress-list",
    "ceu_params": "gov-np-assoc-ceu-pdh-attendance",
    "bene_params": "gov-np-benevolence-fund-cap-audit",
    "bequest_params": "gov-np-bequest-expectancy-log",
    "bike_params": "gov-np-bike-coop-earnabike-log",
    "drive_params": "gov-np-blood-drive-slot-break",
    "board_params": "gov-np-board-termlimit-quorum",
    "booster_params": "gov-np-booster-concession-split",
    "campaign_params": "gov-np-building-campaign-loan-tie",
}

ROW_KEYS = {
    "lobby_log": "gov-np-501h-lobbying-cap-math",
    "support_rows": "gov-np-990-sched-a-33pct-test",
    "gift_rows": "gov-np-990-sched-b-5k-redact",
    "event_rows": "gov-np-990-sched-g-event-net",
    "comp_rows": "gov-np-990-sched-j-exec-comp",
    "policy_rows": "gov-np-990-sched-o-gov-check",
    "receipt_rows": "gov-np-990-tier-threshold-select",
    "balance_rows": "gov-np-990pf-5pct-payout-math",
    "animal_rows": "gov-np-animal-shelter-intake-fee",
    "ballot_rows": "gov-np-annual-meeting-ballot-dedup",
    "giving_rows": "gov-np-annual-tithe-250-stmt",
    "donor_rows": "gov-np-appeal-mail-suppress-list",
    "session_rows": "gov-np-assoc-ceu-pdh-attendance",
    "bene_rows": "gov-np-benevolence-fund-cap-audit",
    "bequest_rows": "gov-np-bequest-expectancy-log",
    "volunteer_rows": "gov-np-bike-coop-earnabike-log",
    "slot_rows": "gov-np-blood-drive-slot-break",
    "director_rows": "gov-np-board-termlimit-quorum",
    "concession_rows": "gov-np-booster-concession-split",
    "cashflow_rows": "gov-np-building-campaign-loan-tie",
}

ROW_OWNER = {key: task for key, task in ROW_KEYS.items()}

TASK_RE = re.compile(r"^task\s*[:=\-]\s*(.+)$", re.IGNORECASE)
ENTITY_RE = re.compile(r"^(?:[Ee]ntity[:=]\s*)?(.+?)\s*\|\s*[Dd]ate[:=]\s*(\d{4}-\d{2}-\d{2})$")
KEY_RE = re.compile(r"^([a-z][a-z0-9_]{1,30})\s*[:=]\s*(.+)$")
PAIR_RE = re.compile(r"^([a-z][a-z0-9_]{0,20})\s*=\s*(.+)$")
ANGLE_RE = re.compile(r"<[^<>]*>")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
DIGITS_RE = re.compile(r"^-?\d+$")
DECIMAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
TOP_KEYS = {"task_id", "lines"}
YES_NO = ("yes", "no")


def _cue_key(text: str) -> str:
    return " ".join(text.replace("-", " ").replace("_", " ").split()).lower()


CUE_OWNER = {_cue_key(cue): task for task, cue in CUES.items()}
CUE_OWNER.update({_cue_key(task): task for task in TASK_IDS})


class BriefError(Exception):
    """A copied line or card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    if not DECIMAL_RE.match(text):
        raise BriefError(f"FIX: {label} must be a plain number")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise BriefError(f"FIX: {label} must be a plain number") from exc
    if not value.is_finite():
        raise BriefError(f"FIX: {label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    if not DIGITS_RE.match(text):
        raise BriefError(f"FIX: {label} must be a whole number")
    return int(text)


def _cents(text: str, label: str) -> int:
    value = _dec(text, label) * 100
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def _money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    size = abs(cents)
    return f"{sign}{size // 100}.{size % 100:02d}"


def _ratio_pct(part: int, whole: int) -> str:
    if whole == 0:
        raise BriefError("FIX: a percentage base cannot be zero")
    value = (Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{value:f}"


def _share(amount_cents: int, pct: Decimal) -> int:
    return int((Decimal(amount_cents) * pct / 100).to_integral_value(rounding=ROUND_HALF_UP))


def _yes(flag: bool) -> str:
    return "yes" if flag else "no"


def _iso(text: str, label: str) -> date:
    if not DATE_RE.match(text):
        raise BriefError(f"FIX: {label} must be YYYY-MM-DD")
    try:
        return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError as exc:
        raise BriefError(f"FIX: {label} must be a real calendar date") from exc


def _plus_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _strip_bullets(text: str) -> str:
    line = text.strip()
    for bullet in ("- ", "* ", "\u2022 "):
        if line.startswith(bullet):
            return line[len(bullet):].strip()
    return line


def _clean_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for raw in lines:
        line = _strip_bullets(raw)
        if not line:
            continue
        if ANGLE_RE.search(line):
            raise BriefError("FIX: remove the angle bracket placeholder from every line")
        if ":" not in line and "=" not in line:
            continue
        out.append(line)
    return out


def _key_value(line: str) -> tuple[str, str]:
    match = KEY_RE.match(line)
    if match is None:
        raise BriefError("FIX: every data line needs a lowercase key then a colon")
    return match.group(1), match.group(2).strip()


def _params(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in text.split(";"):
        piece = chunk.strip()
        if not piece:
            raise BriefError("FIX: a params line holds key=value pairs split by semicolons")
        match = PAIR_RE.match(piece)
        if match is None:
            raise BriefError("FIX: every param needs the form key=value")
        out[match.group(1)] = match.group(2).strip()
    return out


def _rows(text: str) -> list[list[str]]:
    out: list[list[str]] = []
    for chunk in text.split(";"):
        piece = chunk.strip()
        if not piece:
            raise BriefError("FIX: a records line holds rows split by semicolons")
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) < 2 or not fields[0]:
            raise BriefError("FIX: every record row needs an id and the fields printed for it")
        out.append(fields)
    return out


def _need(params: dict[str, str], key: str) -> str:
    if key not in params:
        raise BriefError(f"FIX: params line is missing {key}")
    return params[key]


def _flag(text: str, label: str) -> bool:
    if text not in YES_NO:
        raise BriefError(f"FIX: {label} must be yes or no")
    return text == "yes"


def _id(text: str) -> str:
    if not text or text == "-":
        raise BriefError("FIX: every record row needs a non-empty id")
    return text


def parse_brief(text: str) -> dict[str, object]:
    lines = _clean_lines(text.splitlines())
    if len(lines) == 4:
        task_line = TASK_RE.match(lines[0])
        if task_line is None:
            raise BriefError("FIX: line one must be Task: followed by the cue")
        cue: str | None = task_line.group(1).strip()
        body = lines[1:]
    elif len(lines) == 3:
        cue = None
        body = lines
    else:
        raise BriefError("FIX: the brief is exactly four lines")
    entity_line = ENTITY_RE.match(body[0])
    if entity_line is None:
        raise BriefError("FIX: line two must be the entity and Date: YYYY-MM-DD")
    pkey, ptext = _key_value(body[1])
    rkey, rtext = _key_value(body[2])
    if pkey not in PARAM_KEYS:
        raise BriefError("FIX: line three must print the params key for one task")
    if rkey not in ROW_KEYS:
        raise BriefError("FIX: line four must print the records key for one task")
    p_owner, r_owner = PARAM_KEYS[pkey], ROW_OWNER[rkey]
    if p_owner != r_owner:
        raise BriefError("FIX: line three and line four name two different tasks")
    if cue is not None:
        cue_owner = CUE_OWNER.get(_cue_key(cue))
        if cue_owner is not None and cue_owner != p_owner:
            raise BriefError(f"FIX: set task_id to {p_owner}")
    return {
        "cue": cue,
        "entity": entity_line.group(1).strip(),
        "date": _iso(entity_line.group(2), "Date"),
        "date_text": entity_line.group(2),
        "pkey": pkey,
        "params": _params(ptext),
        "rkey": rkey,
        "rows": _rows(rtext),
        "owner": p_owner,
        "lines": ["Task: " + CUES[p_owner], body[0], body[1], body[2]],
    }


def _solve_lobby(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    exp = _cents(_need(params, "exp"), "exp")
    grass_pct = Decimal(_need(params, "grassroots_pct"))
    if grass_pct <= 0 or grass_pct > 100:
        raise BriefError("FIX: grassroots_pct must sit above zero and at most 100")
    portions = (
        (exp, min(exp, 50000000), Decimal(20)),
        (50000000, min(max(exp - 50000000, 0), 50000000), Decimal(15)),
        (100000000, min(max(exp - 100000000, 0), 50000000), Decimal(10)),
        (150000000, max(exp - 150000000, 0), Decimal(5)),
    )
    cap = int(sum((Decimal(span) * rate / 100 for _base, span, rate in portions), Decimal(0)).to_integral_value(rounding=ROUND_HALF_UP))
    cap = min(cap, 100000000)
    grass_cap = _share(cap, grass_pct)
    direct = 0
    grass = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a lobby row needs id, kind and amount")
        kind = row[1]
        amount = _cents(row[2], "amount")
        if kind == "direct":
            direct += amount
        elif kind == "grass":
            grass += amount
        else:
            raise BriefError("FIX: a lobby kind must be direct or grass")
    total = direct + grass
    over = max(total - cap, 0)
    if over:
        verdict = "cap_over"
    elif grass > grass_cap:
        verdict = "grass_over"
    else:
        verdict = "within"
    return [
        f"cap={_money(cap)}",
        f"grass_cap={_money(grass_cap)}",
        f"direct={_money(direct)}",
        f"grassroots={_money(grass)}",
        f"total={_money(total)}",
        f"over_cap={_money(over)}",
        f"pct={_ratio_pct(total, cap)}",
        f"verdict={verdict}",
    ]


def _solve_support(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    test_pct = Decimal(_need(params, "test_pct"))
    excess_pct = Decimal(_need(params, "excess_pct"))
    total = 0
    public = 0
    by_donor: dict[str, int] = {}
    order: list[str] = []
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: a support row needs id, class, amount and donor")
        kind = row[1]
        amount = _cents(row[2], "amount")
        donor = _id(row[3])
        if kind not in ("public", "nonpublic", "government"):
            raise BriefError("FIX: a support class must be public, nonpublic or government")
        total += amount
        if kind in ("public", "government"):
            public += amount
            if kind == "public":
                if donor not in by_donor:
                    by_donor[donor] = 0
                    order.append(donor)
                by_donor[donor] += amount
    threshold = _share(total, excess_pct)
    excess = 0
    for donor in order:
        excess += max(by_donor[donor] - threshold, 0)
    support = public - excess
    pct = Decimal(_ratio_pct(support, total))
    return [
        f"total_support={_money(total)}",
        f"public_raw={_money(public)}",
        f"excess_excluded={_money(excess)}",
        f"public_support={_money(support)}",
        f"support_pct={pct:f}",
        f"test={'pass' if pct >= test_pct else 'fail'}",
    ]


def _solve_schedb(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    total = _cents(_need(params, "total"), "total")
    pct = Decimal(_need(params, "pct"))
    floor = _share(total, pct)
    listed = 0
    listed_total = 0
    out: list[str] = []
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a gift row needs id, donor name and amount")
        rid = _id(row[0])
        _name = _id(row[1])
        amount = _cents(row[2], "amount")
        hit = amount >= 500000 or amount >= floor
        if hit:
            listed += 1
            listed_total += amount
        out.append(f"{rid}: listed={_yes(hit)} amount={_money(amount)}")
    out.append(f"listed={listed}")
    out.append(f"listed_total={_money(listed_total)}")
    return out


def _solve_event(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    meals = _cents(_need(params, "meals"), "meals")
    other = _cents(_need(params, "other"), "other")
    attendees = _int(_need(params, "attendees"), "attendees")
    if attendees <= 0:
        raise BriefError("FIX: attendees must be at least one")
    gross = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: an event row needs id, type, price and units")
        _id(row[0])
        if row[1] not in ("ticket", "foursome", "auction", "golf4"):
            raise BriefError("FIX: an event type must be ticket, foursome, auction or golf4")
        gross += _cents(row[2], "price") * _int(row[3], "units")
    meal_cost = meals * attendees
    direct = meal_cost + other
    net = gross - direct
    per = int((Decimal(net) / attendees).to_integral_value(rounding=ROUND_HALF_UP))
    return [
        f"gross={_money(gross)}",
        f"meal_cost={_money(meal_cost)}",
        f"direct_costs={_money(direct)}",
        f"net_income={_money(net)}",
        f"net_per_attendee={_money(per)}",
        f"verdict={'net' if net > 0 else 'loss'}",
    ]


def _solve_comp(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    threshold = _cents(_need(params, "threshold"), "threshold")
    out: list[str] = []
    reportable = 0
    highest = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: a comp row needs id, base, deferred and nontaxable")
        rid = _id(row[0])
        base = _cents(row[1], "base")
        deferred = _cents(row[2], "deferred")
        nontax = _cents(row[3], "nontaxable")
        total = base + deferred + nontax
        hit = total >= threshold
        if hit:
            reportable += 1
        highest = max(highest, total)
        out.append(
            f"{rid}: base={_money(base)} deferred={_money(deferred)} "
            f"nontax={_money(nontax)} total={_money(total)} report={_yes(hit)}"
        )
    out.append(f"reportable={reportable}")
    out.append(f"highest_total={_money(highest)}")
    return out


def _solve_gov(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    year_end = _iso(_need(params, "year_end"), "year_end")
    review_days = _int(_need(params, "review_days"), "review_days")
    out: list[str] = []
    current = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a policy row needs id, adopted date and signed flag")
        rid = _id(row[0])
        adopted = _iso(row[1], "adopted")
        signed = _flag(row[2], "signed")
        age = (year_end - adopted).days
        fresh = adopted <= year_end and age <= review_days and signed
        if fresh:
            current += 1
        out.append(f"{rid}: current={_yes(fresh)} age={age}")
    out.append(f"current={current}")
    out.append(f"missing={len(rows) - current}")
    return out


def _solve_tier(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    assets = _cents(_need(params, "assets"), "assets")
    n_max = _cents(_need(params, "n_max"), "n_max")
    total = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a receipt row needs id, year and amount")
        _id(row[0])
        _int(row[1], "year")
        total += _cents(row[2], "amount")
    avg = int((Decimal(total) / len(rows)).to_integral_value(rounding=ROUND_HALF_UP))
    ez_ok = avg < 20000000 and assets < 50000000
    if avg <= n_max:
        form = "990-N"
    elif ez_ok:
        form = "990-EZ"
    else:
        form = "990"
    return [
        f"avg_receipts={_money(avg)}",
        f"assets={_money(assets)}",
        f"ez_ok={_yes(ez_ok)}",
        f"form={form}",
        f"years={len(rows)}",
    ]


def _solve_pf(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    grants = _cents(_need(params, "grants"), "grants")
    min_pct = Decimal(_need(params, "min_pct"))
    total = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a balance row needs id, investments and exempt-use assets")
        _id(row[0])
        total += _cents(row[1], "investments")
        _cents(row[2], "exempt assets")
    avg = int((Decimal(total) / len(rows)).to_integral_value(rounding=ROUND_HALF_UP))
    distributable = _share(avg, min_pct)
    excess = grants - distributable
    return [
        f"avg_fmv={_money(avg)}",
        f"distributable={_money(distributable)}",
        f"grants={_money(grants)}",
        f"excess={_money(excess)}",
        f"status={'met' if grants >= distributable else 'short'}",
    ]


def _solve_shelter(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    base = _cents(_need(params, "base"), "base")
    chip = _cents(_need(params, "chip"), "chip")
    spay = _cents(_need(params, "spay"), "spay")
    rabies = _cents(_need(params, "rabies"), "rabies")
    out: list[str] = []
    total = 0
    incomplete = 0
    for row in rows:
        if len(row) != 5:
            raise BriefError("FIX: an animal row needs id, charged, chip, spay and rabies")
        rid = _id(row[0])
        charged = _cents(row[1], "charged")
        has_chip = _flag(row[2], "chip")
        has_spay = _flag(row[3], "spay")
        has_rabies = _flag(row[4], "rabies")
        fee = base + (chip if has_chip else 0) + (spay if has_spay else 0) + (rabies if has_rabies else 0)
        tie = charged == fee
        done = has_chip and has_spay and has_rabies
        if not (tie and done):
            incomplete += 1
        total += charged
        out.append(f"{rid}: fee={_money(fee)} tie={_yes(tie)}")
    out.append(f"total_fee={_money(total)}")
    out.append(f"incomplete={incomplete}")
    return out


def _solve_ballot(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    quorum = _int(_need(params, "quorum"), "quorum")
    seats = _int(_need(params, "seats"), "seats")
    if seats <= 0:
        raise BriefError("FIX: seats must be at least one")
    order: list[str] = []
    tape: dict[str, tuple[str, str]] = {}
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a ballot row needs member, channel and vote")
        member = _id(row[0])
        channel = row[1]
        if channel not in ("mail", "electronic"):
            raise BriefError("FIX: a ballot channel must be mail or electronic")
        _flag(row[2], "vote")
        prior = tape.get(member)
        if prior is None:
            order.append(member)
            tape[member] = (row[2], channel)
        elif channel == "electronic" and prior[1] == "mail":
            tape[member] = (row[2], channel)
        elif channel == prior[1]:
            tape[member] = (row[2], channel)
    out: list[str] = []
    yes = 0
    for member in order:
        vote, channel = tape[member]
        if vote == "yes":
            yes += 1
        out.append(f"{member}: vote={vote} via={channel}")
    voters = len(order)
    no = voters - yes
    met = voters >= quorum
    out.append(f"voters={voters}")
    out.append(f"yes={yes}")
    out.append(f"no={no}")
    out.append(f"quorum_met={_yes(met)}")
    out.append(f"result={'pass' if met and yes > no else 'fail'}")
    return out


def _solve_tithe(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    gift_min = _cents(_need(params, "gift_min"), "gift_min")
    year = _int(_need(params, "year"), "year")
    order: list[str] = []
    counts: dict[str, int] = {}
    totals: dict[str, int] = {}
    stated: dict[str, bool] = {}
    deductible = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a giving row needs donor, date and amount")
        donor = _id(row[0])
        given = _iso(row[1], "gift date")
        if given.year != year:
            raise BriefError("FIX: a gift date must fall inside the tax year")
        amount = _cents(row[2], "amount")
        if donor not in totals:
            order.append(donor)
            counts[donor] = 0
            totals[donor] = 0
            stated[donor] = False
        counts[donor] += 1
        totals[donor] += amount
        if amount >= gift_min:
            stated[donor] = True
        deductible += amount
    out: list[str] = []
    statements = 0
    for donor in order:
        if stated[donor]:
            statements += 1
        out.append(
            f"{donor}: gifts={counts[donor]} total={_money(totals[donor])} "
            f"statement={_yes(stated[donor])}"
        )
    out.append(f"donors={len(order)}")
    out.append(f"statements={statements}")
    out.append(f"deductible={_money(deductible)}")
    return out


def _solve_mail(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    hold_min = _cents(_need(params, "hold_min"), "hold_min")
    out: list[str] = []
    mailable = 0
    suppressed = 0
    held = 0
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: a donor row needs id, status, optout and year to date")
        rid = _id(row[0])
        status = row[1]
        if status not in ("active", "deceased", "lapsed"):
            raise BriefError("FIX: a donor status must be active, deceased or lapsed")
        optout = _flag(row[2], "optout")
        ytd = _cents(row[3], "year to date")
        if status == "deceased":
            action = "suppress"
            suppressed += 1
        elif optout:
            action = "suppress"
            suppressed += 1
        elif ytd >= hold_min:
            action = "hold"
            held += 1
        else:
            action = "mail"
            mailable += 1
        out.append(f"{rid}: action={action}")
    out.append(f"mail={mailable}")
    out.append(f"suppressed={suppressed}")
    out.append(f"held={held}")
    return out


def _solve_ceu(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    quiz_pass = _int(_need(params, "quiz_pass"), "quiz_pass")
    per = _int(_need(params, "minutes_per"), "minutes_per")
    if per <= 0:
        raise BriefError("FIX: minutes_per must be at least one")
    out: list[str] = []
    awarded = 0
    total_pdh = Decimal(0)
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a session row needs id, minutes and quiz score")
        rid = _id(row[0])
        minutes = _int(row[1], "minutes")
        score = _int(row[2], "quiz score")
        pdh = (Decimal(minutes) / Decimal(per)).quantize(Decimal("0.1"), rounding=ROUND_DOWN)
        ceu = (pdh / 10).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        ok = score >= quiz_pass
        if ok:
            awarded += 1
            total_pdh += pdh
        out.append(f"{rid}: pdh={pdh:f} ceu={ceu:f} awarded={_yes(ok)}")
    out.append(f"awarded={awarded}")
    out.append(f"total_pdh={total_pdh.quantize(Decimal('0.1')):f}")
    return out


def _solve_bene(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    cap = _cents(_need(params, "cap"), "cap")
    w9_min = _cents(_need(params, "w9_min"), "w9_min")
    order: list[str] = []
    paid: dict[str, int] = {}
    w9_ok: dict[str, bool] = {}
    for row in rows:
        if len(row) != 4:
            raise BriefError("FIX: a benevolence row needs household, status, amount and w9")
        home = _id(row[0])
        status = row[1]
        if status not in ("paid", "pending"):
            raise BriefError("FIX: a benevolence status must be paid or pending")
        amount = _cents(row[2], "amount")
        has_w9 = _flag(row[3], "w9")
        if home not in paid:
            order.append(home)
            paid[home] = 0
            w9_ok[home] = True
        if status == "paid":
            paid[home] += amount
            if not has_w9:
                w9_ok[home] = False
    out: list[str] = []
    total = 0
    over_total = 0
    missing = 0
    for home in order:
        over = max(paid[home] - cap, 0)
        total += paid[home]
        over_total += over
        if paid[home] >= w9_min and not w9_ok[home]:
            missing += 1
        out.append(f"{home}: paid={_money(paid[home])} over_cap={_money(over)}")
    out.append(f"paid={_money(total)}")
    out.append(f"over_cap={_money(over_total)}")
    out.append(f"w9_missing={missing}")
    return out


def _solve_bequest(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    estate = _cents(_need(params, "estate"), "estate")
    notice = _int(_need(params, "notice"), "notice")
    anchor = brief["date"]
    out: list[str] = []
    expectancy = 0
    late = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a bequest row needs id, share percent and notice date")
        rid = _id(row[0])
        share = Decimal(row[1])
        if share <= 0:
            raise BriefError("FIX: a bequest share must sit above zero")
        value = _share(estate, share)
        notice_day = _iso(row[2], "notice date")
        deadline = date.fromordinal(anchor.toordinal() + notice)
        on_time = notice_day <= deadline
        if not on_time:
            late += 1
        expectancy += value
        out.append(f"{rid}: value={_money(value)} on_time={_yes(on_time)}")
    out.append(f"expectancy={_money(expectancy)}")
    out.append(f"late={late}")
    return out


def _solve_bike(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    rate = _cents(_need(params, "rate"), "rate")
    value = _cents(_need(params, "value"), "value")
    out: list[str] = []
    eligible = 0
    hours = Decimal(0)
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a volunteer row needs id, hours and safety flag")
        rid = _id(row[0])
        spent = Decimal(row[1])
        if spent < 0:
            raise BriefError("FIX: hours cannot be negative")
        safety = _flag(row[2], "safety")
        credit = int((spent * Decimal(rate)).to_integral_value(rounding=ROUND_HALF_UP))
        ok = credit >= value and safety
        if ok:
            eligible += 1
        hours += spent
        out.append(f"{rid}: credit={_money(credit)} eligible={_yes(ok)}")
    out.append(f"eligible={eligible}")
    out.append(f"hours={hours.quantize(Decimal('0.1')):f}")
    return out


def _solve_drive(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    stations = _int(_need(params, "stations"), "stations")
    slot = _int(_need(params, "slot"), "slot")
    if stations <= 0 or slot <= 0:
        raise BriefError("FIX: stations and slot must be at least one")
    spans: list[tuple[str, int, int]] = []
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a signup row needs id, start time and minutes")
        rid = _id(row[0])
        match = TIME_RE.match(row[1])
        if match is None:
            raise BriefError("FIX: a signup time must be HH:MM")
        start = int(match.group(1)) * 60 + int(match.group(2))
        duration = _int(row[2], "minutes")
        if duration <= 0:
            raise BriefError("FIX: a signup duration must be at least one minute")
        spans.append((rid, start, start + duration))
    low = min(start for _rid, start, _end in spans)
    high = max(end for _rid, _start, end in spans)
    peak = 0
    load: dict[int, int] = {}
    for minute in range(low, high):
        active = sum(1 for _rid, start, end in spans if start <= minute < end)
        load[minute] = active
        peak = max(peak, active)
    out: list[str] = []
    conflicts = 0
    for rid, start, end in spans:
        hot = any(load[minute] > stations for minute in range(start, end)) or (end - start) > slot
        if hot:
            conflicts += 1
        out.append(f"{rid}: conflict={_yes(hot)}")
    out.append(f"conflicts={conflicts}")
    out.append(f"peak={peak}")
    return out


def _solve_board(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    max_terms = _int(_need(params, "max_terms"), "max_terms")
    term_years = _int(_need(params, "term_years"), "term_years")
    if max_terms <= 0 or term_years <= 0:
        raise BriefError("FIX: max_terms and term_years must be at least one")
    today = brief["date"]
    out: list[str] = []
    expired = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a director row needs id, start date and terms served")
        rid = _id(row[0])
        start = _iso(row[1], "start date")
        terms = _int(row[2], "terms served")
        limit = _plus_years(start, term_years * max_terms)
        spent = today > limit
        if spent:
            expired += 1
        out.append(f"{rid}: limit={limit.isoformat()} expired={_yes(spent)}")
    seats = len(rows)
    out.append(f"expired={expired}")
    out.append(f"seats={seats}")
    out.append(f"quorum={seats // 2 + 1}")
    return out


def _solve_booster(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    split_pct = Decimal(_need(params, "split_pct"))
    cogs_pct = Decimal(_need(params, "cogs_pct"))
    rate = _cents(_need(params, "rate"), "rate")
    gross = 0
    hours = Decimal(0)
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a concession row needs id, sales and hours")
        _id(row[0])
        gross += _cents(row[1], "sales")
        spent = Decimal(row[2])
        if spent < 0:
            raise BriefError("FIX: hours cannot be negative")
        hours += spent
    cogs = _share(gross, cogs_pct)
    net = gross - cogs
    wages = int((hours * Decimal(rate)).to_integral_value(rounding=ROUND_HALF_UP))
    payout = _share(net, split_pct) - wages
    return [
        f"gross={_money(gross)}",
        f"cogs={_money(cogs)}",
        f"net={_money(net)}",
        f"wages={_money(wages)}",
        f"payout={_money(payout)}",
        f"hours={hours.quantize(Decimal('0.1')):f}",
    ]


def _solve_campaign(brief: dict[str, object]) -> list[str]:
    params = brief["params"]
    rows = brief["rows"]
    target = _cents(_need(params, "target"), "target")
    out: list[str] = []
    cash = 0
    draw = 0
    for row in rows:
        if len(row) != 3:
            raise BriefError("FIX: a cashflow row needs period, pledges and loan draw")
        rid = _id(row[0])
        cash += _cents(row[1], "pledges")
        draw += _cents(row[2], "draw")
        out.append(f"{rid}: cum_cash={_money(cash)} cum_draw={_money(draw)} gap={_money(cash - draw)}")
    shortfall = max(draw - cash, 0)
    target_gap = max(target - cash, 0)
    out.append(f"total_cash={_money(cash)}")
    out.append(f"total_draw={_money(draw)}")
    out.append(f"shortfall={_money(shortfall)}")
    out.append(f"target_gap={_money(target_gap)}")
    out.append(f"status={'tied' if shortfall == 0 else 'short'}")
    return out


SOLVERS = {
    "gov-np-501h-lobbying-cap-math": _solve_lobby,
    "gov-np-990-sched-a-33pct-test": _solve_support,
    "gov-np-990-sched-b-5k-redact": _solve_schedb,
    "gov-np-990-sched-g-event-net": _solve_event,
    "gov-np-990-sched-j-exec-comp": _solve_comp,
    "gov-np-990-sched-o-gov-check": _solve_gov,
    "gov-np-990-tier-threshold-select": _solve_tier,
    "gov-np-990pf-5pct-payout-math": _solve_pf,
    "gov-np-animal-shelter-intake-fee": _solve_shelter,
    "gov-np-annual-meeting-ballot-dedup": _solve_ballot,
    "gov-np-annual-tithe-250-stmt": _solve_tithe,
    "gov-np-appeal-mail-suppress-list": _solve_mail,
    "gov-np-assoc-ceu-pdh-attendance": _solve_ceu,
    "gov-np-benevolence-fund-cap-audit": _solve_bene,
    "gov-np-bequest-expectancy-log": _solve_bequest,
    "gov-np-bike-coop-earnabike-log": _solve_bike,
    "gov-np-blood-drive-slot-break": _solve_drive,
    "gov-np-board-termlimit-quorum": _solve_board,
    "gov-np-booster-concession-split": _solve_booster,
    "gov-np-building-campaign-loan-tie": _solve_campaign,
}


def _extract_card(raw: str) -> dict[str, object]:
    text = raw.strip()
    if not text:
        raise BriefError("FIX: reply is empty; print one JSON object with task_id and lines")
    if text.startswith("```"):
        text = text.strip("`").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise BriefError("FIX: reply must be one JSON object with task_id and lines")
    try:
        card = json.loads(text[start : end + 1])
    except ValueError as exc:
        raise BriefError("FIX: reply must be one valid JSON object") from exc
    if not isinstance(card, dict):
        raise BriefError("FIX: reply must be one JSON object with task_id and lines")
    if set(card) != TOP_KEYS:
        raise BriefError("FIX: the object needs exactly task_id and lines")
    task_id = card["task_id"]
    lines = card["lines"]
    if not isinstance(task_id, str):
        raise BriefError("FIX: task_id must be a string")
    if not isinstance(lines, list) or not all(isinstance(item, str) for item in lines):
        raise BriefError("FIX: lines must be an array of strings")
    if len(lines) < 2 or len(lines) > 16:
        raise BriefError("FIX: lines must hold between two and sixteen strings")
    return card


def answer_lines(task_id: str, lines: list[str]) -> list[str]:
    """Return the four canonical copied lines plus the computed answer lines."""
    cleaned = _clean_lines(list(lines))
    if len(cleaned) not in (3, 4):
        raise BriefError("FIX: lines must copy the four brief lines")
    if task_id not in TASK_IDS:
        raise BriefError("FIX: task_id must be one of the twenty task ids")
    brief = parse_brief("\n".join(cleaned))
    p_owner = brief["owner"]
    if task_id != p_owner:
        raise BriefError(f"FIX: set task_id to {p_owner}")
    computed = SOLVERS[p_owner](brief)
    out_lines = list(brief["lines"]) + computed
    if len(out_lines) > 16:
        raise BriefError("FIX: the computed answer exceeds sixteen lines")
    return out_lines


def proof_of(lines: list[str]) -> str:
    blob = json.dumps(lines, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def render(raw: str) -> str:
    card = _extract_card(raw)
    lines = answer_lines(card["task_id"], card["lines"])
    payload = {"lines": lines, "proof": proof_of(lines), "task_id": card["task_id"]}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def solve(raw: str) -> dict[str, object]:
    card = _extract_card(raw)
    lines = answer_lines(card["task_id"], card["lines"])
    return {"lines": lines, "proof": proof_of(lines), "task_id": card["task_id"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render one copied four line brief")
    parser.add_argument("--input", required=True, help="file holding the model reply")
    args = parser.parse_args(argv)
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(raw))
    except BriefError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
