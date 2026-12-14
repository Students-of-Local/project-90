#!/usr/bin/env python3
"""Deterministic two-layer checker for the gov-np-crisis-hotline-247-cover skill.

Layer 1 (runtime) reads only the brief and the candidate card, re-parses the
brief rows, re-solves them with the same twenty nonprofit solvers, verifies the
card proof digest and every answer row, and grounds the echoed entity, date and
record values in the brief text. It prints rule-only FIX lines and never names
an expected value or an expected task id.
Layer 2 (grade) runs Layer 1, requires the candidate task_id to match the
expected card and dispatches on task_id to twenty task-specific graders that
recheck the domain invariants and cent-level tie-outs.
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
    "gov-np-crisis-hotline-247-cover",
    "gov-np-daf-qcd-soft-hard-credit",
    "gov-np-deacons-giftcard-custody",
    "gov-np-denom-apportionment-calc",
    "gov-np-diaper-clothing-quota-chk",
    "gov-np-disaster-fema-vol-hours",
    "gov-np-donor-crm-household-merge",
    "gov-np-donor-optout-channel-sync",
    "gov-np-elder-proxy-ballot-quorum",
    "gov-np-esl-tutor-pair-matcher",
    "gov-np-exchange-host-family-chk",
    "gov-np-fellowship-kitchen-cert",
    "gov-np-food-drive-barrel-lb-rank",
    "gov-np-form990-part8-9-10-tieout",
    "gov-np-fpl-poverty-intake-screen",
    "gov-np-friends-booksale-cashbox",
    "gov-np-functional-exp-prog-mg-fr",
    "gov-np-grant-narrative-limit-qa",
    "gov-np-grant-outcome-kpi-score",
    "gov-np-grant-pipeline-loi-ics",
)

REQUIRED = {
    "gov-np-crisis-hotline-247-cover": ("Entity", "cover_policy", "cover_shifts"),
    "gov-np-daf-qcd-soft-hard-credit": ("Entity", "gift_rules", "gift_batch"),
    "gov-np-deacons-giftcard-custody": ("Entity", "custody_basis", "custody_log"),
    "gov-np-denom-apportionment-calc": ("Entity", "apportion_rates", "apportion_lines"),
    "gov-np-diaper-clothing-quota-chk": ("Entity", "quota_stock", "quota_issues"),
    "gov-np-disaster-fema-vol-hours": ("Entity", "fema_rates", "fema_roster"),
    "gov-np-donor-crm-household-merge": ("Entity", "merge_rules", "crm_contacts"),
    "gov-np-donor-optout-channel-sync": ("Entity", "export_channels", "optout_contacts"),
    "gov-np-elder-proxy-ballot-quorum": ("Entity", "quorum_rule", "ballot_votes"),
    "gov-np-esl-tutor-pair-matcher": ("Entity", "pair_policy", "esl_pool"),
    "gov-np-exchange-host-family-chk": ("Entity", "host_rules", "host_families"),
    "gov-np-fellowship-kitchen-cert": ("Entity", "kitchen_rule", "kitchen_events"),
    "gov-np-food-drive-barrel-lb-rank": ("Entity", "barrel_basis", "barrel_teams"),
    "gov-np-form990-part8-9-10-tieout": ("Entity", "form990_basis", "form990_rows"),
    "gov-np-fpl-poverty-intake-screen": ("Entity", "fpl_table", "fpl_households"),
    "gov-np-friends-booksale-cashbox": ("Entity", "cashbox_basis", "cashbox_days"),
    "gov-np-functional-exp-prog-mg-fr": ("Entity", "alloc_ratios", "alloc_lines"),
    "gov-np-grant-narrative-limit-qa": ("Entity", "grant_limits", "grant_answers"),
    "gov-np-grant-outcome-kpi-score": ("Entity", "kpi_targets", "kpi_sessions"),
    "gov-np-grant-pipeline-loi-ics": ("Entity", "ics_leads", "ics_deadlines"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _&-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _&-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^(?:-[ \t]+|\*[ \t]+|\u2022[ \t]+)")
ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
RANGE_RE = re.compile(r"^(\d+)-(\d+)$")
SKIP_LABELS = {"task", "task id", "task_id"}
CEFR_RANK = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5}
VOTE_MODE_RANK = {"in": 0, "proxy": 1, "abs": 2}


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


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _key_value(text: str) -> tuple[str, str] | None:
    entry = BULLET_RE.sub("", text.strip())
    if not entry:
        return None
    whole = ENTITY_RE.match(entry)
    if whole is not None:
        name = whole.group(1).strip()
        if name and not _norm(name).startswith("entity:"):
            return "Entity", f"{name} | Date: {whole.group(2)}"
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
        if not isinstance(raw, str):
            raise CardError("every lines entry must be an ASCII string")
        entry = BULLET_RE.sub("", raw.strip())
        if not entry.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in entry or ">" in entry:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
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


def _fields(text: str, label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in text.split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            raise CardError(f"{label} must hold key=value pairs separated by semicolons")
        key, value = token.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value or key in out:
            raise CardError(f"{label} must hold unique filled key=value pairs")
        out[key] = value
    if not out:
        raise CardError(f"{label} must hold at least one key=value pair")
    return out


def _rows(text: str, label: str, width: int, *, unique: bool = True) -> list[tuple[str, ...]]:
    out: list[tuple[str, ...]] = []
    seen: set[str] = set()
    for token in text.split(";"):
        token = token.strip()
        if not token:
            continue
        parts = [part.strip() for part in token.split("|")]
        if len(parts) != width:
            raise CardError(f"{label} rows must hold {width} pipe fields")
        if any(part == "" for part in parts):
            raise CardError(f"{label} rows must not hold an empty field")
        if unique and parts[0] in seen:
            raise CardError(f"{label} must not repeat a row id")
        seen.add(parts[0])
        out.append(tuple(parts))
    if not out:
        raise CardError(f"{label} must hold at least one row")
    return out


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    raw = _one(pairs, "Entity")
    match = ENTITY_RE.match(raw)
    if match is None:
        raise CardError("the Entity line must hold a name and a Date: YYYY-MM-DD")
    name = match.group(1).strip()
    if not name:
        raise CardError("the Entity line needs a name")
    return name, _date(match.group(2), "Date").isoformat()


def _signature_of(pairs: list[tuple[str, str]]) -> frozenset[str]:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset[str]:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs: list[tuple[str, str]]) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key once")


def _solve_hotline(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    policy = _fields(_one(pairs, "cover_policy"), "cover_policy")
    if set(policy) != {"slots", "backup", "bi"}:
        raise CardError("cover_policy needs slots, backup and bi")
    slots = _int(policy["slots"], "cover_policy")
    need_backup = _int(policy["backup"], "cover_policy")
    need_bi = _int(policy["bi"], "cover_policy")
    if slots <= 0 or slots % 96:
        raise CardError("cover_policy slots must be a positive multiple of 96")
    if need_backup not in (0, 1) or need_bi not in (0, 1):
        raise CardError("cover_policy backup and bi must be 0 or 1")
    primary = [0] * slots
    backup = [0] * slots
    bilingual = [0] * slots
    shifts = 0
    for row in _rows(_one(pairs, "cover_shifts"), "cover_shifts", 4):
        _, span, flag, langs = row
        match = RANGE_RE.match(span)
        if match is None:
            raise CardError("cover_shifts spans must hold start-end slot numbers")
        start = _int(match.group(1), "cover_shifts")
        end = _int(match.group(2), "cover_shifts")
        if not 0 <= start < end <= slots:
            raise CardError("cover_shifts spans must stay inside the slot range")
        flag = _int(flag, "cover_shifts")
        if flag not in (0, 1):
            raise CardError("cover_shifts backup flags must be 0 or 1")
        spoken = {item.strip() for item in langs.split(",") if item.strip()}
        if not spoken or not spoken <= {"en", "es"}:
            raise CardError("cover_shifts languages must be en or es")
        shifts += 1
        for slot in range(start, end):
            primary[slot] += 1
            if flag:
                backup[slot] += 1
            if "es" in spoken:
                bilingual[slot] += 1
    gaps = sum(1 for value in primary if value == 0)
    backup_gaps = sum(1 for value in backup if value == 0)
    bi_gaps = sum(1 for value in bilingual if value == 0)
    ok = gaps == 0 and (need_backup == 0 or backup_gaps == 0) and (need_bi == 0 or bi_gaps == 0)
    return [
        ("entity", name),
        ("date", day),
        ("shifts", str(shifts)),
        ("slots", str(slots)),
        ("gaps", str(gaps)),
        ("gap_min", str(gaps * 15)),
        ("backup_gaps", str(backup_gaps)),
        ("bi_gaps", str(bi_gaps)),
        ("verdict", "PASS" if ok else "FAIL"),
    ]


def _solve_daf(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rules = _fields(_one(pairs, "gift_rules"), "gift_rules")
    if set(rules) != {"daf_soft", "qcd_soft"}:
        raise CardError("gift_rules needs daf_soft and qcd_soft")
    soft_rates = {
        "daf": _int(rules["daf_soft"], "gift_rules"),
        "qcd": _int(rules["qcd_soft"], "gift_rules"),
    }
    for kind, rate in soft_rates.items():
        if not 0 <= rate <= 100:
            raise CardError(f"gift_rules {kind} soft rate must be 0 to 100")
    ack_only = 0
    std = 0
    wrong = 0
    total = 0
    deductible = 0
    soft = Decimal(0)
    for row in _rows(_one(pairs, "gift_batch"), "gift_batch", 4):
        _, kind, raw_cents, receipt = row
        if kind not in {"daf", "qcd", "check"}:
            raise CardError("gift_batch kinds must be daf, qcd or check")
        cents = _int(raw_cents, "gift_batch")
        if cents < 0:
            raise CardError("gift_batch amounts must be zero or above")
        if receipt not in {"ack", "ded"}:
            raise CardError("gift_batch receipts must be ack or ded")
        total += cents
        if kind in {"daf", "qcd"}:
            ack_only += 1
            if receipt != "ack":
                wrong += 1
            soft += Decimal(cents) * soft_rates[kind] / 100
        else:
            std += 1
            deductible += cents
            if receipt != "ded":
                wrong += 1
    return [
        ("entity", name),
        ("date", day),
        ("gifts", str(ack_only + std)),
        ("ack_only", str(ack_only)),
        ("std", str(std)),
        ("wrong", str(wrong)),
        ("total_cents", str(total)),
        ("deductible_cents", str(deductible)),
        ("soft_cents", str(int(_q(soft, 0)))),
        ("verdict", "PASS" if wrong == 0 else "FAIL"),
    ]


def _solve_custody(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basis = _fields(_one(pairs, "custody_basis"), "custody_basis")
    if set(basis) != {"start_n", "start_c", "buy_n", "buy_c"}:
        raise CardError("custody_basis needs start_n, start_c, buy_n and buy_c")
    start_n = _int(basis["start_n"], "custody_basis")
    start_c = _int(basis["start_c"], "custody_basis")
    buy_n = _int(basis["buy_n"], "custody_basis")
    buy_c = _int(basis["buy_c"], "custody_basis")
    if min(start_n, start_c, buy_n, buy_c) < 0:
        raise CardError("custody_basis values must be zero or above")
    issued_n = 0
    signed_n = 0
    unsigned = 0
    denom_bad = 0
    signed_c = 0
    for row in _rows(_one(pairs, "custody_log"), "custody_log", 4):
        _, raw_n, raw_cents, signed = row
        cards = _int(raw_n, "custody_log")
        cents = _int(raw_cents, "custody_log")
        flag = _int(signed, "custody_log")
        if cards < 0 or cents < 0 or flag not in (0, 1):
            raise CardError("custody_log needs cards and cents at zero or above and a 0 or 1 receipt")
        issued_n += cards
        if cents != cards * 5000:
            denom_bad += 1
        if flag:
            signed_n += cards
            signed_c += cents
        else:
            unsigned += 1
    end_n = start_n + buy_n - signed_n
    end_c = start_c + buy_c - signed_c
    ok = unsigned == 0 and denom_bad == 0 and end_n >= 0 and end_c >= 0
    return [
        ("entity", name),
        ("date", day),
        ("issued_n", str(issued_n)),
        ("signed_n", str(signed_n)),
        ("unsigned", str(unsigned)),
        ("denom_bad", str(denom_bad)),
        ("end_n", str(end_n)),
        ("end_cents", str(end_c)),
        ("verdict", "PASS" if ok else "FAIL"),
    ]


def _solve_apportion(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rates = _fields(_one(pairs, "apportion_rates"), "apportion_rates")
    if set(rates) != {"mem", "perm", "pct", "brk", "dues"}:
        raise CardError("apportion_rates needs mem, perm, pct, brk and dues")
    members = _int(rates["mem"], "apportion_rates")
    per_member = _int(rates["perm"], "apportion_rates")
    pct = _dec(rates["pct"], "apportion_rates")
    bracket = _int(rates["brk"], "apportion_rates")
    dues = _int(rates["dues"], "apportion_rates")
    if members <= 0 or per_member < 0 or bracket < 0 or dues < 0:
        raise CardError("apportion_rates counts and cents must make sense")
    if not 0 <= pct <= 100:
        raise CardError("apportion_rates pct must be 0 to 100")
    local = 0
    excluded = 0
    for row in _rows(_one(pairs, "apportion_lines"), "apportion_lines", 3):
        _, kind, raw_cents = row
        cents = _int(raw_cents, "apportion_lines")
        if cents < 0:
            raise CardError("apportion_lines cents must be zero or above")
        if kind == "loc":
            local += cents
        elif kind == "mis":
            excluded += cents
        else:
            raise CardError("apportion_lines kinds must be loc or mis")
    net = local - excluded
    taxable = net - bracket
    pct_cents = int(_q(Decimal(max(0, taxable)) * pct / 100, 0))
    assess = members * per_member
    total = assess + pct_cents
    return [
        ("entity", name),
        ("date", day),
        ("members", str(members)),
        ("local_cents", str(local)),
        ("excl_cents", str(excluded)),
        ("net_cents", str(net)),
        ("pct_cents", str(pct_cents)),
        ("assess_cents", str(assess)),
        ("total_cents", str(total)),
        ("dues_ok", "yes" if total == dues else "no"),
        ("verdict", "PASS" if total == dues and net >= 0 else "FAIL"),
    ]


def _solve_quota(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    stock = _fields(_one(pairs, "quota_stock"), "quota_stock")
    if "cap" not in stock or len(stock) < 2:
        raise CardError("quota_stock needs a cap and at least one size")
    cap = _int(stock["cap"], "quota_stock")
    if cap <= 0:
        raise CardError("quota_stock cap must be above zero")
    bins = {key: _int(value, "quota_stock") for key, value in stock.items() if key != "cap"}
    if any(value < 0 for value in bins.values()):
        raise CardError("quota_stock counts must be zero or above")
    stock_units = sum(bins.values())
    issued = 0
    cap_break = 0
    for row in _rows(_one(pairs, "quota_issues"), "quota_issues", 4):
        _, size, raw_qty, raw_days = row
        qty = _int(raw_qty, "quota_issues")
        days = _int(raw_days, "quota_issues")
        if size not in bins:
            raise CardError("quota_issues sizes must appear in quota_stock")
        if qty < 0 or days < 0:
            raise CardError("quota_issues quantity and days must be zero or above")
        bins[size] -= qty
        issued += qty
        if days < 30 and qty > cap:
            cap_break += 1
    neg = sum(1 for value in bins.values() if value < 0)
    left = stock_units - issued
    ok = neg == 0 and cap_break == 0
    return [
        ("entity", name),
        ("date", day),
        ("stock_units", str(stock_units)),
        ("issued_units", str(issued)),
        ("neg_sizes", str(neg)),
        ("cap_break", str(cap_break)),
        ("left_units", str(left)),
        ("verdict", "PASS" if ok else "FAIL"),
    ]


def _solve_fema(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rates = _fields(_one(pairs, "fema_rates"), "fema_rates")
    if set(rates) != {"hour", "eA", "eB"}:
        raise CardError("fema_rates needs hour, eA and eB")
    hour_rate = _int(rates["hour"], "fema_rates")
    equip = {"A": _int(rates["eA"], "fema_rates"), "B": _int(rates["eB"], "fema_rates"), "0": 0}
    if hour_rate < 0 or any(value < 0 for value in equip.values()):
        raise CardError("fema_rates values must be zero or above")
    vols = 0
    eligible = 0
    disq = 0
    hours = 0
    equip_cents = 0
    for row in _rows(_one(pairs, "fema_roster"), "fema_roster", 5):
        _, ics, tet, raw_hours, code = row
        if ics not in ("0", "1") or tet not in ("0", "1"):
            raise CardError("fema_roster ICS and tetanus flags must be 0 or 1")
        worked = _int(raw_hours, "fema_roster")
        if worked < 0:
            raise CardError("fema_roster hours must be zero or above")
        if code not in equip:
            raise CardError("fema_roster equipment codes must be 0, A or B")
        vols += 1
        if ics == "1" and tet == "1":
            eligible += 1
            hours += worked
            equip_cents += equip[code]
        else:
            disq += 1
    labor = hours * hour_rate
    match = labor + equip_cents
    return [
        ("entity", name),
        ("date", day),
        ("vols", str(vols)),
        ("eligible", str(eligible)),
        ("disq", str(disq)),
        ("hours", str(hours)),
        ("labor_cents", str(labor)),
        ("equip_cents", str(equip_cents)),
        ("match_cents", str(match)),
        ("verdict", "PASS" if disq == 0 else "FAIL"),
    ]


def _solve_merge(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rules = _fields(_one(pairs, "merge_rules"), "merge_rules")
    if set(rules) != {"email", "addr", "spouse"}:
        raise CardError("merge_rules needs email, addr and spouse")
    enabled = []
    for key in ("email", "addr", "spouse"):
        flag = _int(rules[key], "merge_rules")
        if flag not in (0, 1):
            raise CardError("merge_rules flags must be 0 or 1")
        if flag:
            enabled.append(key)
    if not enabled:
        raise CardError("merge_rules must enable at least one match key")
    rows = _rows(_one(pairs, "crm_contacts"), "crm_contacts", 5)
    parent = list(range(len(rows)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_l, root_r = find(left), find(right)
        if root_l != root_r:
            parent[root_r] = root_l

    buckets: dict[tuple[str, str], int] = {}
    for index, row in enumerate(rows):
        for key in enabled:
            cell = (key, row[{"email": 1, "addr": 2, "spouse": 3}[key]])
            if cell in buckets:
                union(index, buckets[cell])
            else:
                buckets[cell] = index
    groups: dict[int, int] = {}
    spread = 0
    total = 0
    for index, row in enumerate(rows):
        cents = _int(row[4], "crm_contacts")
        if cents < 0:
            raise CardError("crm_contacts gift cents must be zero or above")
        total += cents
        root = find(index)
        groups[root] = groups.get(root, 0) + cents
        spread += cents
    biggest = max(groups.values())
    households = len(groups)
    tie = spread == total == sum(groups.values())
    return [
        ("entity", name),
        ("date", day),
        ("contacts", str(len(rows))),
        ("households", str(households)),
        ("merged", str(len(rows) - households)),
        ("gift_cents", str(total)),
        ("biggest", str(biggest)),
        ("verdict", "PASS" if tie and households >= 1 else "FAIL"),
    ]


def _solve_optout(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    channels = _fields(_one(pairs, "export_channels"), "export_channels")
    if set(channels) != {"email", "sms", "mail"}:
        raise CardError("export_channels needs email, sms and mail")
    wanted = {}
    for key in ("email", "sms", "mail"):
        flag = _int(channels[key], "export_channels")
        if flag not in (0, 1):
            raise CardError("export_channels flags must be 0 or 1")
        wanted[key] = flag
    index_of = {"email": 0, "sms": 1, "mail": 3}
    safe = {"email": 0, "sms": 0, "mail": 0}
    leaks = 0
    rows = _rows(_one(pairs, "optout_contacts"), "optout_contacts", 3)
    for row in rows:
        optout, prepared = row[1], row[2]
        if len(optout) != 4 or len(prepared) != 4 or any(ch not in "01" for ch in optout + prepared):
            raise CardError("optout_contacts flag fields must be four 0 or 1 characters")
        for key, slot in index_of.items():
            if not wanted[key]:
                continue
            opted_out = optout[slot] == "1"
            queued = prepared[slot] == "1"
            if opted_out and queued:
                leaks += 1
            elif queued and not opted_out:
                safe[key] += 1
    return [
        ("entity", name),
        ("date", day),
        ("contacts", str(len(rows))),
        ("email_ok", str(safe["email"])),
        ("sms_ok", str(safe["sms"])),
        ("mail_ok", str(safe["mail"])),
        ("leaks", str(leaks)),
        ("verdict", "PASS" if leaks == 0 else "FAIL"),
    ]


def _solve_quorum(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rule = _fields(_one(pairs, "quorum_rule"), "quorum_rule")
    if set(rule) != {"members", "quorum", "thresh"}:
        raise CardError("quorum_rule needs members, quorum and thresh")
    members = _int(rule["members"], "quorum_rule")
    quorum = _int(rule["quorum"], "quorum_rule")
    thresh = _int(rule["thresh"], "quorum_rule")
    if members <= 0 or not 0 <= quorum <= 100 or not 0 <= thresh <= 100:
        raise CardError("quorum_rule members must be above zero and percentages 0 to 100")
    rows = _rows(_one(pairs, "ballot_votes"), "ballot_votes", 3, unique=False)
    best: dict[str, tuple[int, str]] = {}
    for row in rows:
        member, mode, vote = row
        if mode not in VOTE_MODE_RANK:
            raise CardError("ballot_votes modes must be in, proxy or abs")
        if vote not in {"yes", "no"}:
            raise CardError("ballot_votes votes must be yes or no")
        rank = VOTE_MODE_RANK[mode]
        if member not in best or rank < best[member][0]:
            best[member] = (rank, vote)
    cast = len(best)
    dupes = len(rows) - cast
    yes = sum(1 for _, vote in best.values() if vote == "yes")
    quorum_pct = Decimal(cast) * 100 / members
    yes_pct = Decimal(yes) * 100 / cast
    quorum_ok = cast * 100 >= quorum * members
    passed = yes * 100 >= thresh * cast
    return [
        ("entity", name),
        ("date", day),
        ("members", str(members)),
        ("rows", str(len(rows))),
        ("cast", str(cast)),
        ("dupes", str(dupes)),
        ("quorum_pct", _s(quorum_pct, 2)),
        ("quorum_ok", "yes" if quorum_ok else "no"),
        ("yes", str(yes)),
        ("yes_pct", _s(yes_pct, 2)),
        ("pass", "yes" if passed else "no"),
        ("verdict", "PASS" if quorum_ok and passed else "FAIL"),
    ]


def _solve_esl(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    policy = _fields(_one(pairs, "pair_policy"), "pair_policy")
    if set(policy) != {"need_slots", "min_level"}:
        raise CardError("pair_policy needs need_slots and min_level")
    need = _int(policy["need_slots"], "pair_policy")
    min_level = policy["min_level"]
    if need <= 0:
        raise CardError("pair_policy need_slots must be above zero")
    if min_level not in CEFR_RANK:
        raise CardError("pair_policy min_level must be a CEFR level")
    learners = []
    tutors = []
    for row in _rows(_one(pairs, "esl_pool"), "esl_pool", 4):
        ident, kind, level, windows = row
        if kind not in {"L", "T"}:
            raise CardError("esl_pool row kinds must be L or T")
        if level not in CEFR_RANK:
            raise CardError("esl_pool levels must be CEFR levels")
        slots = set(windows)
        if not slots or not slots <= set("MTWRFSU"):
            raise CardError("esl_pool windows must use day letters")
        (learners if kind == "L" else tutors).append((ident, CEFR_RANK[level], slots))
    used = [False] * len(tutors)
    matched = 0
    for _, rank, slots in learners:
        for index, (_, tutor_rank, tutor_slots) in enumerate(tutors):
            if used[index]:
                continue
            if tutor_rank >= max(rank, CEFR_RANK[min_level]) and len(slots & tutor_slots) >= need:
                used[index] = True
                matched += 1
                break
    return [
        ("entity", name),
        ("date", day),
        ("learners", str(len(learners))),
        ("tutors", str(len(tutors))),
        ("matched", str(matched)),
        ("unmatched", str(len(learners) - matched)),
        ("verdict", "PASS" if matched == len(learners) else "FAIL"),
    ]


def _solve_host(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rules = _fields(_one(pairs, "host_rules"), "host_rules")
    if set(rules) != {"min_adults", "private", "petfree"}:
        raise CardError("host_rules needs min_adults, private and petfree")
    min_adults = _int(rules["min_adults"], "host_rules")
    private = _int(rules["private"], "host_rules")
    petfree = _int(rules["petfree"], "host_rules")
    if min_adults <= 0 or private not in (0, 1) or petfree not in (0, 1):
        raise CardError("host_rules values are out of range")
    families = 0
    eligible = 0
    bg_fail = 0
    bed_fail = 0
    pet_fail = 0
    for row in _rows(_one(pairs, "host_families"), "host_families", 6):
        _, raw_adults, clear, bed, gender, pets = row
        adults = _int(raw_adults, "host_families")
        flags = [_int(value, "host_families") for value in (clear, bed, gender, pets)]
        if adults < 0 or any(flag not in (0, 1) for flag in flags):
            raise CardError("host_families needs adult counts and 0 or 1 flags")
        clear_ok, bed_ok, gender_ok, pets_ok = flags
        families += 1
        bad_bg = adults < min_adults or clear_ok != 1
        bad_bed = private == 1 and bed_ok != 1
        bad_gender = gender_ok != 1
        bad_pet = petfree == 1 and pets_ok != 1
        bg_fail += 1 if bad_bg else 0
        bed_fail += 1 if (bad_bed or bad_gender) else 0
        pet_fail += 1 if bad_pet else 0
        if not (bad_bg or bad_bed or bad_gender or bad_pet):
            eligible += 1
    return [
        ("entity", name),
        ("date", day),
        ("families", str(families)),
        ("eligible", str(eligible)),
        ("bg_fail", str(bg_fail)),
        ("bed_fail", str(bed_fail)),
        ("pet_fail", str(pet_fail)),
        ("verdict", "PASS" if eligible == families else "FAIL"),
    ]


def _solve_kitchen(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    rules = _fields(_one(pairs, "kitchen_rule"), "kitchen_rule")
    if set(rules) != {"allergen", "lead_cert"}:
        raise CardError("kitchen_rule needs allergen and lead_cert")
    need_allergen = _int(rules["allergen"], "kitchen_rule")
    need_cert = _int(rules["lead_cert"], "kitchen_rule")
    if need_allergen not in (0, 1) or need_cert not in (0, 1):
        raise CardError("kitchen_rule flags must be 0 or 1")
    events = 0
    cert_lapsed = 0
    card_missing = 0
    for row in _rows(_one(pairs, "kitchen_events"), "kitchen_events", 5):
        _, event_day, lead, expiry, card = row
        when = _date(event_day, "kitchen_events")
        until = _date(expiry, "kitchen_events")
        if lead not in ("0", "1") or card not in ("0", "1"):
            raise CardError("kitchen_events lead and card flags must be 0 or 1")
        events += 1
        if need_cert == 1 and (lead != "1" or until < when):
            cert_lapsed += 1
        if need_allergen == 1 and card != "1":
            card_missing += 1
    covered = events - max(cert_lapsed, card_missing)
    return [
        ("entity", name),
        ("date", day),
        ("events", str(events)),
        ("cert_lapsed", str(cert_lapsed)),
        ("card_missing", str(card_missing)),
        ("covered", str(covered)),
        ("verdict", "PASS" if cert_lapsed == 0 and card_missing == 0 else "FAIL"),
    ]


def _solve_barrel(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basis = _fields(_one(pairs, "barrel_basis"), "barrel_basis")
    if set(basis) != {"school", "corp", "intake"}:
        raise CardError("barrel_basis needs school, corp and intake")
    tare = {"school": _int(basis["school"], "barrel_basis"), "corp": _int(basis["corp"], "barrel_basis")}
    intake = _int(basis["intake"], "barrel_basis")
    if any(value < 0 for value in tare.values()) or intake < 0:
        raise CardError("barrel_basis values must be zero or above")
    scores = []
    teams = 0
    total = 0
    for row in _rows(_one(pairs, "barrel_teams"), "barrel_teams", 4):
        team, kind, raw_gross, raw_barrels = row
        if kind not in tare:
            raise CardError("barrel_teams kinds must be school or corp")
        gross = _int(raw_gross, "barrel_teams")
        barrels = _int(raw_barrels, "barrel_teams")
        if gross < 0 or barrels < 0 or gross < barrels * tare[kind]:
            raise CardError("barrel_teams needs gross at or above the tare weight")
        net = gross - barrels * tare[kind]
        teams += 1
        total += net
        scores.append((-net, team))
    scores.sort()
    top = scores[0][1]
    return [
        ("entity", name),
        ("date", day),
        ("teams", str(teams)),
        ("net_lb", str(total)),
        ("top_team", top),
        ("tie_ok", "yes" if total == intake else "no"),
        ("verdict", "PASS" if total == intake else "FAIL"),
    ]


def _solve_form990(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basis = _fields(_one(pairs, "form990_basis"), "form990_basis")
    if set(basis) != {"open", "assets", "liab"}:
        raise CardError("form990_basis needs open, assets and liab")
    opening = _int(basis["open"], "form990_basis")
    assets = _int(basis["assets"], "form990_basis")
    liab = _int(basis["liab"], "form990_basis")
    if min(opening, assets, liab) < 0:
        raise CardError("form990_basis values must be zero or above")
    rev = 0
    exp = 0
    for row in _rows(_one(pairs, "form990_rows"), "form990_rows", 3):
        part, kind, raw_cents = row
        cents = _int(raw_cents, "form990_rows")
        if cents < 0:
            raise CardError("form990_rows cents must be zero or above")
        if (part, kind) == ("P8", "rev"):
            rev += cents
        elif (part, kind) == ("P9", "exp"):
            exp += cents
        else:
            raise CardError("form990_rows must hold P8 rev or P9 exp rows")
    surplus = rev - exp
    net_end = opening + surplus
    al_ok = assets == liab + net_end
    return [
        ("entity", name),
        ("date", day),
        ("open_cents", str(opening)),
        ("rev", str(rev)),
        ("exp", str(exp)),
        ("surplus", str(surplus)),
        ("net_end", str(net_end)),
        ("al_ok", "yes" if al_ok else "no"),
        ("verdict", "PASS" if al_ok else "FAIL"),
    ]


def _solve_fpl(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    table = _fields(_one(pairs, "fpl_table"), "fpl_table")
    if set(table) != {"h1", "h2", "h3"}:
        raise CardError("fpl_table needs h1, h2 and h3")
    guide = {"1": _int(table["h1"], "fpl_table"), "2": _int(table["h2"], "fpl_table"), "3": _int(table["h3"], "fpl_table")}
    if any(value <= 0 for value in guide.values()):
        raise CardError("fpl_table guidelines must be above zero")
    counts = {"100": 0, "200": 0, "300": 0}
    over = 0
    households = 0
    for row in _rows(_one(pairs, "fpl_households"), "fpl_households", 4):
        _, size, raw_amount, freq = row
        if size not in guide:
            raise CardError("fpl_households sizes must appear in fpl_table")
        amount = _int(raw_amount, "fpl_households")
        if amount < 0:
            raise CardError("fpl_households income must be zero or above")
        if freq == "m":
            annual = Decimal(amount) * 12
        elif freq == "b":
            annual = Decimal(amount) * 26
        elif freq == "w":
            annual = Decimal(amount) * 52
        else:
            raise CardError("fpl_households frequencies must be m, b or w")
        pct = annual * 100 / Decimal(guide[size])
        households += 1
        if pct <= 100:
            counts["100"] += 1
        if pct <= 200:
            counts["200"] += 1
        if pct <= 300:
            counts["300"] += 1
        else:
            over += 1
    return [
        ("entity", name),
        ("date", day),
        ("households", str(households)),
        ("t100", str(counts["100"])),
        ("t200", str(counts["200"])),
        ("t300", str(counts["300"])),
        ("over", str(over)),
        ("verdict", "PASS" if over == 0 else "FAIL"),
    ]


def _solve_cashbox(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    basis = _fields(_one(pairs, "cashbox_basis"), "cashbox_basis")
    if set(basis) != {"float", "fee", "tax"}:
        raise CardError("cashbox_basis needs float, fee and tax")
    float_cents = _int(basis["float"], "cashbox_basis")
    fee = _dec(basis["fee"], "cashbox_basis")
    tax = _dec(basis["tax"], "cashbox_basis")
    if float_cents < 0 or not 0 <= fee <= 100 or not 0 <= tax <= 100:
        raise CardError("cashbox_basis values are out of range")
    days = 0
    gross = 0
    fees = 0
    taxes = 0
    net = 0
    float_ok = True
    tax_ok = True
    for row in _rows(_one(pairs, "cashbox_days"), "cashbox_days", 4):
        _, raw_cash, raw_square, raw_tax = row
        cash = _int(raw_cash, "cashbox_days")
        square = _int(raw_square, "cashbox_days")
        paid_tax = _int(raw_tax, "cashbox_days")
        if min(cash, square, paid_tax) < 0:
            raise CardError("cashbox_days cents must be zero or above")
        day_gross = cash + square
        day_fee = int(_q(Decimal(square) * fee / 100, 0))
        expect_tax = int(_q(Decimal(day_gross) * tax / 100, 0))
        days += 1
        gross += day_gross
        fees += day_fee
        taxes += paid_tax
        net += day_gross - day_fee - paid_tax
        if cash < float_cents:
            float_ok = False
        if paid_tax != expect_tax:
            tax_ok = False
    return [
        ("entity", name),
        ("date", day),
        ("days", str(days)),
        ("gross", str(gross)),
        ("fees", str(fees)),
        ("tax", str(taxes)),
        ("net", str(net)),
        ("float_ok", "yes" if float_ok else "no"),
        ("tax_ok", "yes" if tax_ok else "no"),
        ("verdict", "PASS" if float_ok and tax_ok else "FAIL"),
    ]


def _solve_alloc(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    ratios = _fields(_one(pairs, "alloc_ratios"), "alloc_ratios")
    if set(ratios) != {"prog", "mg", "fr"}:
        raise CardError("alloc_ratios needs prog, mg and fr")
    parts = {key: _int(ratios[key], "alloc_ratios") for key in ("prog", "mg", "fr")}
    if any(value < 0 for value in parts.values()) or sum(parts.values()) != 100:
        raise CardError("alloc_ratios must be zero or above and sum to 100")
    total = 0
    for row in _rows(_one(pairs, "alloc_lines"), "alloc_lines", 2):
        cents = _int(row[1], "alloc_lines")
        if cents < 0:
            raise CardError("alloc_lines cents must be zero or above")
        total += cents
    prog = int(_q(Decimal(total) * parts["prog"] / 100, 0))
    mg = int(_q(Decimal(total) * parts["mg"] / 100, 0))
    fr = total - prog - mg
    tie = prog + mg + fr == total
    return [
        ("entity", name),
        ("date", day),
        ("total_cents", str(total)),
        ("prog", str(prog)),
        ("mg", str(mg)),
        ("fr", str(fr)),
        ("tie", "yes" if tie else "no"),
        ("verdict", "PASS" if tie else "FAIL"),
    ]


def _solve_narrative(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    limits = _fields(_one(pairs, "grant_limits"), "grant_limits")
    if set(limits) != {"chars", "words", "attach"}:
        raise CardError("grant_limits needs chars, words and attach")
    char_cap = _int(limits["chars"], "grant_limits")
    word_cap = _int(limits["words"], "grant_limits")
    need_attach = _int(limits["attach"], "grant_limits")
    if min(char_cap, word_cap, need_attach) < 0:
        raise CardError("grant_limits values must be zero or above")
    answers = 0
    char_fail = 0
    word_fail = 0
    attach_fail = 0
    worst = 0
    for row in _rows(_one(pairs, "grant_answers"), "grant_answers", 4):
        _, raw_chars, raw_words, raw_attach = row
        chars = _int(raw_chars, "grant_answers")
        words = _int(raw_words, "grant_answers")
        attach = _int(raw_attach, "grant_answers")
        if min(chars, words, attach) < 0:
            raise CardError("grant_answers values must be zero or above")
        answers += 1
        worst = max(worst, chars)
        if chars > char_cap:
            char_fail += 1
        if words > word_cap:
            word_fail += 1
        if attach < need_attach:
            attach_fail += 1
    ok = char_fail == 0 and word_fail == 0 and attach_fail == 0
    return [
        ("entity", name),
        ("date", day),
        ("answers", str(answers)),
        ("char_fail", str(char_fail)),
        ("word_fail", str(word_fail)),
        ("attach_fail", str(attach_fail)),
        ("worst_chars", str(worst)),
        ("verdict", "PASS" if ok else "FAIL"),
    ]


def _solve_kpi(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    targets = _fields(_one(pairs, "kpi_targets"), "kpi_targets")
    if set(targets) != {"clients", "sessions"}:
        raise CardError("kpi_targets needs clients and sessions")
    client_target = _int(targets["clients"], "kpi_targets")
    session_target = _int(targets["sessions"], "kpi_targets")
    if client_target <= 0 or session_target <= 0:
        raise CardError("kpi_targets must be above zero")
    rows = _rows(_one(pairs, "kpi_sessions"), "kpi_sessions", 2, unique=False)
    clients = {row[0] for row in rows}
    sessions = 0
    for row in rows:
        count = _int(row[1], "kpi_sessions")
        if count < 0:
            raise CardError("kpi_sessions counts must be zero or above")
        sessions += count
    client_pct = Decimal(len(clients)) * 100 / client_target
    session_pct = Decimal(sessions) * 100 / session_target
    dup_ids = len(rows) - len(clients)
    ok = client_pct >= 100 and session_pct >= 100 and dup_ids == 0
    return [
        ("entity", name),
        ("date", day),
        ("rows", str(len(rows))),
        ("unique", str(len(clients))),
        ("sessions", str(sessions)),
        ("client_pct", _s(client_pct, 2)),
        ("session_pct", _s(session_pct, 2)),
        ("dup_ids", str(dup_ids)),
        ("verdict", "PASS" if ok else "FAIL"),
    ]


def _solve_ics(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    name, day = _entity_date(pairs)
    leads = _fields(_one(pairs, "ics_leads"), "ics_leads")
    if set(leads) != {"draft", "budget", "submit"}:
        raise CardError("ics_leads needs draft, budget and submit")
    lead_days = {key: _int(leads[key], "ics_leads") for key in ("draft", "budget", "submit")}
    if any(value < 0 for value in lead_days.values()):
        raise CardError("ics_leads days must be zero or above")
    events = 0
    shifted = 0
    weekend_due = 0
    milestones = []
    for row in _rows(_one(pairs, "ics_deadlines"), "ics_deadlines", 2):
        due = _date(row[1], "ics_deadlines")
        events += 1
        if due.weekday() >= 5:
            weekend_due += 1
        for lead in lead_days.values():
            when = due - datetime.timedelta(days=lead)
            if when.weekday() == 5:
                when -= datetime.timedelta(days=1)
                shifted += 1
            elif when.weekday() == 6:
                when -= datetime.timedelta(days=2)
                shifted += 1
            milestones.append(when)
    return [
        ("entity", name),
        ("date", day),
        ("events", str(events)),
        ("milestones", str(len(milestones))),
        ("shifted", str(shifted)),
        ("first_due", min(milestones).isoformat()),
        ("last_due", max(milestones).isoformat()),
        ("weekend_due", str(weekend_due)),
        ("verdict", "PASS" if weekend_due == 0 else "FAIL"),
    ]


SOLVERS = {
    "gov-np-crisis-hotline-247-cover": _solve_hotline,
    "gov-np-daf-qcd-soft-hard-credit": _solve_daf,
    "gov-np-deacons-giftcard-custody": _solve_custody,
    "gov-np-denom-apportionment-calc": _solve_apportion,
    "gov-np-diaper-clothing-quota-chk": _solve_quota,
    "gov-np-disaster-fema-vol-hours": _solve_fema,
    "gov-np-donor-crm-household-merge": _solve_merge,
    "gov-np-donor-optout-channel-sync": _solve_optout,
    "gov-np-elder-proxy-ballot-quorum": _solve_quorum,
    "gov-np-esl-tutor-pair-matcher": _solve_esl,
    "gov-np-exchange-host-family-chk": _solve_host,
    "gov-np-fellowship-kitchen-cert": _solve_kitchen,
    "gov-np-food-drive-barrel-lb-rank": _solve_barrel,
    "gov-np-form990-part8-9-10-tieout": _solve_form990,
    "gov-np-fpl-poverty-intake-screen": _solve_fpl,
    "gov-np-friends-booksale-cashbox": _solve_cashbox,
    "gov-np-functional-exp-prog-mg-fr": _solve_alloc,
    "gov-np-grant-narrative-limit-qa": _solve_narrative,
    "gov-np-grant-outcome-kpi-score": _solve_kpi,
    "gov-np-grant-pipeline-loi-ics": _solve_ics,
}


def proof_of(task_id: str, lines: list[str]) -> str:
    canonical = json.dumps({"lines": lines, "task_id": task_id}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()[:16]


TOP_KEYS = {"task_id", "lines", "proof"}

GRADE_FIELDS = {
    "gov-np-crisis-hotline-247-cover": ("entity", "date", "shifts", "slots", "gaps", "gap_min", "backup_gaps", "bi_gaps", "verdict"),
    "gov-np-daf-qcd-soft-hard-credit": ("entity", "date", "gifts", "ack_only", "std", "wrong", "total_cents", "deductible_cents", "soft_cents", "verdict"),
    "gov-np-deacons-giftcard-custody": ("entity", "date", "issued_n", "signed_n", "unsigned", "denom_bad", "end_n", "end_cents", "verdict"),
    "gov-np-denom-apportionment-calc": ("entity", "date", "members", "local_cents", "excl_cents", "net_cents", "pct_cents", "assess_cents", "total_cents", "dues_ok", "verdict"),
    "gov-np-diaper-clothing-quota-chk": ("entity", "date", "stock_units", "issued_units", "neg_sizes", "cap_break", "left_units", "verdict"),
    "gov-np-disaster-fema-vol-hours": ("entity", "date", "vols", "eligible", "disq", "hours", "labor_cents", "equip_cents", "match_cents", "verdict"),
    "gov-np-donor-crm-household-merge": ("entity", "date", "contacts", "households", "merged", "gift_cents", "biggest", "verdict"),
    "gov-np-donor-optout-channel-sync": ("entity", "date", "contacts", "email_ok", "sms_ok", "mail_ok", "leaks", "verdict"),
    "gov-np-elder-proxy-ballot-quorum": ("entity", "date", "members", "rows", "cast", "dupes", "quorum_pct", "quorum_ok", "yes", "yes_pct", "pass", "verdict"),
    "gov-np-esl-tutor-pair-matcher": ("entity", "date", "learners", "tutors", "matched", "unmatched", "verdict"),
    "gov-np-exchange-host-family-chk": ("entity", "date", "families", "eligible", "bg_fail", "bed_fail", "pet_fail", "verdict"),
    "gov-np-fellowship-kitchen-cert": ("entity", "date", "events", "cert_lapsed", "card_missing", "covered", "verdict"),
    "gov-np-food-drive-barrel-lb-rank": ("entity", "date", "teams", "net_lb", "top_team", "tie_ok", "verdict"),
    "gov-np-form990-part8-9-10-tieout": ("entity", "date", "open_cents", "rev", "exp", "surplus", "net_end", "al_ok", "verdict"),
    "gov-np-fpl-poverty-intake-screen": ("entity", "date", "households", "t100", "t200", "t300", "over", "verdict"),
    "gov-np-friends-booksale-cashbox": ("entity", "date", "days", "gross", "fees", "tax", "net", "float_ok", "tax_ok", "verdict"),
    "gov-np-functional-exp-prog-mg-fr": ("entity", "date", "total_cents", "prog", "mg", "fr", "tie", "verdict"),
    "gov-np-grant-narrative-limit-qa": ("entity", "date", "answers", "char_fail", "word_fail", "attach_fail", "worst_chars", "verdict"),
    "gov-np-grant-outcome-kpi-score": ("entity", "date", "rows", "unique", "sessions", "client_pct", "session_pct", "dup_ids", "verdict"),
    "gov-np-grant-pipeline-loi-ics": ("entity", "date", "events", "milestones", "shifted", "first_due", "last_due", "weekend_due", "verdict"),
}

ECHO = {task_id: ("entity", "date") for task_id in TASK_IDS}
ECHO["gov-np-food-drive-barrel-lb-rank"] = ("entity", "date", "top_team")


class _Card:
    __slots__ = ("task_id", "pairs", "text", "lines")

    def __init__(self, task_id: str, pairs: list[tuple[str, str]], text: str, lines: list[str]) -> None:
        self.task_id = task_id
        self.pairs = pairs
        self.text = text
        self.lines = lines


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
        return None, ["FIX: Output must have exactly three keys: task_id, lines and proof."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    if any(not isinstance(line, str) for line in raw_lines):
        return None, ["FIX: every lines entry must be a string."]
    proof = data["proof"]
    if not isinstance(proof, str) or proof != proof_of(task_id, raw_lines):
        return None, ["FIX: proof does not match the card lines. Output the rendered card unchanged."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(raw_lines), list(raw_lines)), []


def _parse_source(text: object) -> tuple[_Card | None, list[str]]:
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The brief must be one JSON object."]
    if set(data) != {"task_id", "lines"}:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError as exc:
        return None, [f"FIX: The brief is invalid. {exc}"]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"]), [str(line) for line in data["lines"]]), []


def _label_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_")


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    fixes: list[str] = []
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


def check_runtime(input_text: str, output: str) -> list[str]:
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task id."]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task id. Copy the brief rows exactly."]
    try:
        want = SOLVERS[source.task_id](source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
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


def _date_value(got: _Card, label: str) -> datetime.date | None:
    value = _value(got, label)
    if value is None:
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _diff_fields(got: _Card, exp: dict[str, str]) -> list[str]:
    fields = GRADE_FIELDS.get(got.task_id, ())
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    fixes: list[str] = []
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and exp[label] != got_value:
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _ints(got: _Card, labels: tuple[str, ...]) -> list[int] | None:
    values = [_int_value(got, label) for label in labels]
    return None if any(value is None for value in values) else [int(value) for value in values]


def _verdict(got: _Card) -> str | None:
    return _value(got, "verdict")


def _grade_hotline(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("shifts", "slots", "gaps", "gap_min", "backup_gaps", "bi_gaps"))
    if values is None or values[0] < 1 or values[1] % 96:
        return ["FAIL: the coverage audit needs shifts and a positive multiple of 96 slots."]
    shifts, slots, gaps, gap_min, backup_gaps, bi_gaps = values
    if not 0 <= min(gaps, backup_gaps, bi_gaps) <= slots or gap_min != gaps * 15:
        return ["FAIL: coverage gaps must stay within the slot count and equal 15 minute intervals."]
    if (_verdict(got) == "PASS") != (gaps == 0 and backup_gaps == 0 and bi_gaps == 0):
        return ["FAIL: the coverage verdict must follow the primary, backup and bilingual gaps."]
    return []


def _grade_daf(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("gifts", "ack_only", "std", "wrong", "total_cents", "deductible_cents", "soft_cents"))
    if values is None:
        return ["FAIL: the gift receipt log needs whole counts and cents."]
    gifts, ack_only, std, wrong, total, deductible, soft = values
    if ack_only + std != gifts or not 0 <= wrong <= gifts:
        return ["FAIL: acknowledgment and standard receipt counts must add up to the gift count."]
    if not 0 <= deductible <= total or not 0 <= soft <= total:
        return ["FAIL: deductible and soft credit dollars must stay inside the gift total."]
    if (_verdict(got) == "PASS") != (wrong == 0):
        return ["FAIL: the receipt verdict must follow the wrong receipt count."]
    return []


def _grade_custody(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("issued_n", "signed_n", "unsigned", "denom_bad", "end_n", "end_cents"))
    if values is None:
        return ["FAIL: the custody log needs whole card counts and cents."]
    issued, signed, unsigned, denom_bad, end_n, end_cents = values
    if not 0 <= signed <= issued or unsigned < 0 or denom_bad < 0:
        return ["FAIL: signed receipts must stay within issued cards and counters stay zero or above."]
    if end_n < 0 or end_cents < 0:
        return ["FAIL: the ending custody count and balance must stay zero or above."]
    if (_verdict(got) == "PASS") != (unsigned == 0 and denom_bad == 0):
        return ["FAIL: the custody verdict must follow unsigned receipts and card denominations."]
    return []


def _grade_apportion(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("members", "local_cents", "excl_cents", "net_cents", "pct_cents", "assess_cents", "total_cents"))
    if values is None:
        return ["FAIL: the apportionment card needs whole members and cents."]
    members, local, excl, net, pct, assess, total = values
    if members < 1 or min(local, excl, pct, assess, total) < 0:
        return ["FAIL: apportionment members must be positive and cents zero or above."]
    if net != local - excl:
        return ["FAIL: net local income must equal local income minus excluded pass-throughs."]
    if total != assess + pct:
        return ["FAIL: the apportionment total must equal the per-member assessment plus the tier percent."]
    return []


def _grade_quota(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("stock_units", "issued_units", "neg_sizes", "cap_break", "left_units"))
    if values is None:
        return ["FAIL: the quota check needs whole unit counts."]
    stock, issued, neg, cap_break, left = values
    if stock < 0 or issued < 0 or neg < 0 or cap_break < 0:
        return ["FAIL: quota counts must stay zero or above."]
    if left != stock - issued:
        return ["FAIL: remaining units must equal stock minus issued units."]
    if (_verdict(got) == "PASS") != (neg == 0 and cap_break == 0):
        return ["FAIL: the quota verdict must follow negative stock and 30 day cap breaches."]
    return []


def _grade_fema(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("vols", "eligible", "disq", "hours", "labor_cents", "equip_cents", "match_cents"))
    if values is None:
        return ["FAIL: the FEMA card needs whole volunteer counts and cents."]
    vols, eligible, disq, hours, labor, equip, match = values
    if eligible + disq != vols or min(hours, labor, equip, match) < 0:
        return ["FAIL: eligible plus disqualified volunteers must equal the roster count."]
    if match != labor + equip:
        return ["FAIL: the local match must equal labor cost share plus equipment cost."]
    if (_verdict(got) == "PASS") != (disq == 0):
        return ["FAIL: the FEMA verdict must follow disqualified credentials."]
    return []


def _grade_merge(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("contacts", "households", "merged", "gift_cents", "biggest"))
    if values is None:
        return ["FAIL: the household merge needs whole contact and cent counts."]
    contacts, households, merged, gifts, biggest = values
    if households < 1 or contacts < households:
        return ["FAIL: households must be positive and never exceed contacts."]
    if merged != contacts - households:
        return ["FAIL: merged contacts must equal contacts minus households."]
    if not 0 <= biggest <= gifts:
        return ["FAIL: the biggest household gift must stay inside the gift total."]
    if _verdict(got) != "PASS":
        return ["FAIL: the merge must prove the gift total is preserved."]
    return []


def _grade_optout(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("contacts", "email_ok", "sms_ok", "mail_ok", "leaks"))
    if values is None:
        return ["FAIL: the opt-out sync needs whole contact counts."]
    contacts, email_ok, sms_ok, mail_ok, leaks = values
    if min(contacts, email_ok, sms_ok, mail_ok, leaks) < 0:
        return ["FAIL: opt-out counts must stay zero or above."]
    if max(email_ok, sms_ok, mail_ok) > contacts:
        return ["FAIL: a channel safe count cannot exceed the contact count."]
    if (_verdict(got) == "PASS") != (leaks == 0):
        return ["FAIL: the export verdict must follow the leak count."]
    return []


def _grade_quorum(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("members", "rows", "cast", "dupes", "yes"))
    if values is None:
        return ["FAIL: the quorum card needs whole member and vote counts."]
    members, rows, cast, dupes, yes = values
    if members < 1 or cast < 0 or dupes < 0 or not 0 <= yes <= cast:
        return ["FAIL: quorum member and vote counts are out of range."]
    if cast + dupes != rows or cast > members:
        return ["FAIL: deduplicated ballots plus duplicate rows must equal the ballot rows."]
    for label in ("quorum_pct", "yes_pct"):
        rate = _dec_value(got, label)
        if rate is None or not 0 <= rate <= 100:
            return ["FAIL: quorum and yes percentages must stay within 0 to 100."]
    q_ok = _value(got, "quorum_ok") == "yes"
    passed = _value(got, "pass") == "yes"
    if (_verdict(got) == "PASS") != (q_ok and passed):
        return ["FAIL: the ballot verdict must require quorum and the supermajority."]
    return []


def _grade_esl(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("learners", "tutors", "matched", "unmatched"))
    if values is None:
        return ["FAIL: the ESL matcher needs whole learner and tutor counts."]
    learners, tutors, matched, unmatched = values
    if matched + unmatched != learners or not 0 <= matched <= tutors:
        return ["FAIL: matched plus unmatched learners must equal learners, inside the tutor count."]
    if (_verdict(got) == "PASS") != (unmatched == 0 and learners == matched):
        return ["FAIL: the pair verdict must follow unmatched learners."]
    return []


def _grade_host(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("families", "eligible", "bg_fail", "bed_fail", "pet_fail"))
    if values is None:
        return ["FAIL: the host check needs whole family counts."]
    families, eligible, bg, bed, pet = values
    if not 0 <= eligible <= families or min(bg, bed, pet) < 0:
        return ["FAIL: eligible families must stay inside the family count."]
    if (_verdict(got) == "PASS") != (eligible == families):
        return ["FAIL: the host verdict must require every family to clear."]
    return []


def _grade_kitchen(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("events", "cert_lapsed", "card_missing", "covered"))
    if values is None:
        return ["FAIL: the kitchen gate needs whole event counts."]
    events, lapsed, missing, covered = values
    if events < 1 or not 0 <= lapsed <= events or not 0 <= missing <= events:
        return ["FAIL: certificate and card failures must stay inside the event count."]
    if covered != events - max(lapsed, missing):
        return ["FAIL: covered events must equal events minus the larger failure count."]
    if (_verdict(got) == "PASS") != (lapsed == 0 and missing == 0):
        return ["FAIL: the kitchen verdict must follow certificate and allergen card failures."]
    return []


def _grade_barrel(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("teams", "net_lb"))
    if values is None or values[0] < 1 or values[1] < 0:
        return ["FAIL: the barrel leaderboard needs teams and zero or more net pounds."]
    tie_ok = _value(got, "tie_ok") == "yes"
    if (_verdict(got) == "PASS") != tie_ok:
        return ["FAIL: the barrel verdict must follow the warehouse intake tie."]
    return []


def _grade_form990(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("open_cents", "rev", "exp", "surplus", "net_end"))
    if values is None or min(values) < 0:
        return ["FAIL: the Form 990 card needs zero or more whole dollars."]
    opening, rev, exp, surplus, net_end = values
    if surplus != rev - exp or net_end != opening + surplus:
        return ["FAIL: ending net assets must equal opening net assets plus the revenue and expense surplus."]
    al_ok = _value(got, "al_ok") == "yes"
    if (_verdict(got) == "PASS") != al_ok:
        return ["FAIL: the Form 990 verdict must follow the Part X balance tie."]
    return []


def _grade_fpl(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("households", "t100", "t200", "t300", "over"))
    if values is None or min(values) < 0:
        return ["FAIL: the FPL screen needs zero or more whole household counts."]
    households, t100, t200, t300, over = values
    if not t100 <= t200 <= t300 <= households:
        return ["FAIL: tier counts must not grow with the percentage band."]
    if over != households - t300:
        return ["FAIL: households above 300 percent must equal households minus the 300 percent count."]
    if (_verdict(got) == "PASS") != (over == 0):
        return ["FAIL: the FPL verdict must follow households above 300 percent."]
    return []


def _grade_cashbox(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("days", "gross", "fees", "tax", "net"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the cash box tie needs sale days and zero or more cents."]
    days, gross, fees, tax, net = values
    if gross - fees - tax != net:
        return ["FAIL: the net deposit must equal gross sales minus processing fees and sales tax."]
    ok = _value(got, "float_ok") == "yes" and _value(got, "tax_ok") == "yes"
    if (_verdict(got) == "PASS") != ok:
        return ["FAIL: the cash box verdict must follow the float and sales tax checks."]
    return []


def _grade_alloc(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("total_cents", "prog", "mg", "fr"))
    if values is None or min(values) < 0:
        return ["FAIL: the allocation needs zero or more whole cents."]
    total, prog, mg, fr = values
    if prog + mg + fr != total:
        return ["FAIL: program, management and fundraising must tie to the expense total."]
    tie = _value(got, "tie") == "yes"
    if (_verdict(got) == "PASS") != tie:
        return ["FAIL: the allocation verdict must follow the 100 percent tie."]
    return []


def _grade_narrative(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("answers", "char_fail", "word_fail", "attach_fail", "worst_chars"))
    if values is None or min(values) < 0:
        return ["FAIL: the narrative QA needs zero or more whole counts."]
    answers, char_fail, word_fail, attach_fail, worst = values
    if answers < 1 or max(char_fail, word_fail, attach_fail) > answers:
        return ["FAIL: each failure count must stay inside the answer count."]
    if worst < 0:
        return ["FAIL: the longest answer must be zero or more characters."]
    if (_verdict(got) == "PASS") != (char_fail == 0 and word_fail == 0 and attach_fail == 0):
        return ["FAIL: the narrative verdict must follow the cap and attachment failures."]
    return []


def _grade_kpi(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("rows", "unique", "sessions", "dup_ids"))
    if values is None or min(values) < 0:
        return ["FAIL: the KPI score needs zero or more whole counts."]
    rows, unique, sessions, dup = values
    if rows < 1 or unique > rows or dup != rows - unique:
        return ["FAIL: unique clients plus duplicate ids must equal the session rows."]
    for label in ("client_pct", "session_pct"):
        rate = _dec_value(got, label)
        if rate is None or rate < 0:
            return ["FAIL: KPI attainment percentages must be zero or above."]
    if (_verdict(got) == "PASS") != (dup == 0 and (_dec_value(got, "client_pct") or 0) >= 100 and (_dec_value(got, "session_pct") or 0) >= 100):
        return ["FAIL: the KPI verdict must follow attainment and double counted ids."]
    return []


def _grade_ics(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("events", "milestones", "shifted", "weekend_due"))
    if values is None or min(values) < 0:
        return ["FAIL: the ICS plan needs zero or more whole counts."]
    events, milestones, shifted, weekend_due = values
    first = _date_value(got, "first_due")
    last = _date_value(got, "last_due")
    if events < 1 or milestones != events * 3 or first is None or last is None or first > last:
        return ["FAIL: every event needs three milestones ordered from the first to the last due date."]
    if (_verdict(got) == "PASS") != (weekend_due == 0):
        return ["FAIL: the ICS verdict must follow weekend due dates."]
    return []


GRADERS = {
    "gov-np-crisis-hotline-247-cover": _grade_hotline,
    "gov-np-daf-qcd-soft-hard-credit": _grade_daf,
    "gov-np-deacons-giftcard-custody": _grade_custody,
    "gov-np-denom-apportionment-calc": _grade_apportion,
    "gov-np-diaper-clothing-quota-chk": _grade_quota,
    "gov-np-disaster-fema-vol-hours": _grade_fema,
    "gov-np-donor-crm-household-merge": _grade_merge,
    "gov-np-donor-optout-channel-sync": _grade_optout,
    "gov-np-elder-proxy-ballot-quorum": _grade_quorum,
    "gov-np-esl-tutor-pair-matcher": _grade_esl,
    "gov-np-exchange-host-family-chk": _grade_host,
    "gov-np-fellowship-kitchen-cert": _grade_kitchen,
    "gov-np-food-drive-barrel-lb-rank": _grade_barrel,
    "gov-np-form990-part8-9-10-tieout": _grade_form990,
    "gov-np-fpl-poverty-intake-screen": _grade_fpl,
    "gov-np-friends-booksale-cashbox": _grade_cashbox,
    "gov-np-functional-exp-prog-mg-fr": _grade_alloc,
    "gov-np-grant-narrative-limit-qa": _grade_narrative,
    "gov-np-grant-outcome-kpi-score": _grade_kpi,
    "gov-np-grant-pipeline-loi-ics": _grade_ics,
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
    if len(pairs) != len(GRADE_FIELDS[task_id]):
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
