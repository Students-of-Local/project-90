"""Recompute a legal audit from its source brief. Grade also checks independent tie-outs."""

import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_CEILING,
    ROUND_FLOOR,
    ROUND_HALF_UP,
    localcontext,
)
from pathlib import Path


class Source:
    def __init__(self, task, entity, day, params, rows):
        self.task, self.entity, self.day = task, entity, day
        self.params, self.rows = params, rows


TASK_IDS = (
    "leg-officer-director-slate-qa",
    "leg-omb-m0322-sorn-pia-audit",
    "leg-option-pool-shuffle-calc",
    "leg-order-precedence-check",
    "leg-ordinance-reading-effective",
    "leg-oscola-uk-eu-cite-norm",
    "leg-osha-300a-trir-dart-calc",
    "leg-oss-copyleft-warranty",
    "leg-oss-cve-license-dual-gate",
    "leg-oss-fork-license-drift-qa",
    "leg-oss-notice-spdx-parity",
    "leg-p3-availability-deduction",
    "leg-pacer-docket-pending-list",
    "leg-paris-priority-6m-12m-ics",
    "leg-password-policy-nist80063b",
    "leg-pay-to-play-20645-audit",
    "leg-payment-terms-deviation",
    "leg-pbc-annual-benefit-report",
    "leg-pci-643-script-integrity",
    "leg-pci-aoc-responsibility-map",
)

CUES = {
    "leg-officer-director-slate-qa": "officer slate parity",
    "leg-omb-m0322-sorn-pia-audit": "sorn pia checklist",
    "leg-option-pool-shuffle-calc": "option pool shuffle",
    "leg-order-precedence-check": "doc precedence order",
    "leg-ordinance-reading-effective": "ordinance reading gap",
    "leg-oscola-uk-eu-cite-norm": "oscola citation norm",
    "leg-osha-300a-trir-dart-calc": "osha trir dart",
    "leg-oss-copyleft-warranty": "copyleft warranty cure",
    "leg-oss-cve-license-dual-gate": "cve license gate",
    "leg-oss-fork-license-drift-qa": "fork header drift",
    "leg-oss-notice-spdx-parity": "sbom notice parity",
    "leg-p3-availability-deduction": "p3 availability deduction",
    "leg-pacer-docket-pending-list": "pacer pending motions",
    "leg-paris-priority-6m-12m-ics": "paris priority windows",
    "leg-password-policy-nist80063b": "nist password bounds",
    "leg-pay-to-play-20645-audit": "pay to play lookback",
    "leg-payment-terms-deviation": "payment terms deviation",
    "leg-pbc-annual-benefit-report": "pbc benefit report",
    "leg-pci-643-script-integrity": "pci script integrity",
    "leg-pci-aoc-responsibility-map": "pci aoc coverage",
}

PARAM_LABEL = {
    "leg-officer-director-slate-qa": "Slate",
    "leg-omb-m0322-sorn-pia-audit": "Program",
    "leg-option-pool-shuffle-calc": "Pool",
    "leg-order-precedence-check": "Precedence",
    "leg-ordinance-reading-effective": "Hearings",
    "leg-oscola-uk-eu-cite-norm": "Style",
    "leg-osha-300a-trir-dart-calc": "Log",
    "leg-oss-copyleft-warranty": "Policy",
    "leg-oss-cve-license-dual-gate": "Gate",
    "leg-oss-fork-license-drift-qa": "Fork",
    "leg-oss-notice-spdx-parity": "Notice",
    "leg-p3-availability-deduction": "Payment",
    "leg-pacer-docket-pending-list": "Docket",
    "leg-paris-priority-6m-12m-ics": "Filing",
    "leg-password-policy-nist80063b": "Password",
    "leg-pay-to-play-20645-audit": "Donations",
    "leg-payment-terms-deviation": "Billing",
    "leg-pbc-annual-benefit-report": "Charter",
    "leg-pci-643-script-integrity": "Page",
    "leg-pci-aoc-responsibility-map": "Aoc",
}

ROWS_LABEL = {
    "leg-officer-director-slate-qa": "Rosters",
    "leg-omb-m0322-sorn-pia-audit": "Systems",
    "leg-option-pool-shuffle-calc": "Grants",
    "leg-order-precedence-check": "Docs",
    "leg-ordinance-reading-effective": "Ordinances",
    "leg-oscola-uk-eu-cite-norm": "Cites",
    "leg-osha-300a-trir-dart-calc": "Cases",
    "leg-oss-copyleft-warranty": "Parts",
    "leg-oss-cve-license-dual-gate": "Deps",
    "leg-oss-fork-license-drift-qa": "Changes",
    "leg-oss-notice-spdx-parity": "Components",
    "leg-p3-availability-deduction": "Outages",
    "leg-pacer-docket-pending-list": "Entries",
    "leg-paris-priority-6m-12m-ics": "Filings",
    "leg-password-policy-nist80063b": "Checks",
    "leg-pay-to-play-20645-audit": "Gifts",
    "leg-payment-terms-deviation": "Invoices",
    "leg-pbc-annual-benefit-report": "Reports",
    "leg-pci-643-script-integrity": "Scripts",
    "leg-pci-aoc-responsibility-map": "Matrix",
}

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
DAY = Decimal(365)

DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FR_CITE_RE = re.compile(r"^\d{2,3} FR \d{1,5}$")
COPYLEFT_RE = re.compile(r"(?i)^(?:a?gpl|lgpl|sspl)")
YEAR_RE = re.compile(r"^\d{4}$")
NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


class CardError(Exception):
    """A card that cannot be rendered from its own lines."""


def _fail(message):
    raise CardError(message)


def _dec(text, label):
    raw = str(text).strip()
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        _fail("FIX: the " + label + " field must carry a number.")
    if not value.is_finite():
        _fail("FIX: the " + label + " field must carry a finite number.")
    return value


def _int(text, label):
    raw = str(text).strip()
    if not NUMBER_RE.match(raw):
        _fail("FIX: the " + label + " field must carry a whole number.")
    value = Decimal(raw)
    if value != value.to_integral_value():
        _fail("FIX: the " + label + " field must carry a whole number.")
    return int(value)


def _money(value):
    return _str(Decimal(value), 2)


def _str(value, places):
    with localcontext() as ctx:
        ctx.prec = 40
        return format(
            Decimal(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP),
            "f",
        )


def _ceil(value):
    with localcontext() as ctx:
        ctx.prec = 40
        return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_CEILING))


def _floor(value):
    with localcontext() as ctx:
        ctx.prec = 40
        return int(Decimal(value).quantize(Decimal(1), rounding=ROUND_FLOOR))


def _flag(text, label):
    raw = str(text).strip().lower()
    if raw in ("yes", "y", "true", "1"):
        return True
    if raw in ("no", "n", "false", "0"):
        return False
    _fail("FIX: the " + label + " field must carry yes or no.")


def _date(text, label):
    raw = str(text).strip()
    if not DATE_ONLY_RE.match(raw):
        _fail("FIX: the " + label + " field must carry a YYYY-MM-DD date.")
    try:
        return date.fromisoformat(raw)
    except ValueError:
        _fail("FIX: the " + label + " field must carry a real calendar date.")


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _yn(value):
    return "yes" if value else "no"


def _okv(value):
    return "ok" if value else "gap"


def _pass(value):
    return "PASS" if value else "FAIL"


def _p(brief, name):
    value = brief.params.get(name)
    if value is None or not str(value).strip():
        _fail("FIX: the copied brief is missing its " + name + " field.")
    return str(value).strip()


# --- solvers ---


def _compute_slate(brief):
    quorum = _int(_p(brief, "quorum"), "quorum")
    gap = _int(_p(brief, "gap"), "gap")
    rows = brief.rows
    matched = 0
    term_gap = 0
    consent_dirs = set()
    report_dirs = set()
    for _rid, role, consent, report, drift in rows:
        step = _int(drift, "drift")
        term_gap += abs(step)
        if consent == report and step <= gap:
            matched += 1
        if role.strip().upper() == "DIR":
            consent_dirs.add(consent)
            report_dirs.add(report)
    mismatched = len(rows) - matched
    parity = consent_dirs == report_dirs
    quorum_met = len(consent_dirs) >= quorum
    offices = sorted(row[1] for row in rows if row[1] != "DIR")
    complete = offices == ["CEO", "CFO", "SEC"] and len(consent_dirs) == len(rows) - 3
    ok = (
        complete
        and mismatched == 0
        and parity
        and term_gap <= gap
        and quorum_met
        and bool(consent_dirs)
    )
    return [
        "Roles_checked: " + str(len(rows)),
        "Matched: " + str(matched),
        "Mismatched: " + str(mismatched),
        "Director_parity: " + _yn(parity),
        "Term_gap: " + str(term_gap),
        "Quorum_met: " + _yn(quorum_met),
        "Verdict: " + _pass(ok),
    ]


def _compute_sorn(brief):
    members = _int(_p(brief, "members"), "members")
    biennial = _int(_p(brief, "biennial"), "biennial")
    rows = brief.rows
    required = members > 10
    out = []
    all_ok = True
    for rid, pia, citation, reviewed in rows:
        pia_ok = (not required) or _flag(pia, "pia")
        cite_ok = FR_CITE_RE.match(citation.strip()) is not None
        review = _date(reviewed, "review")
        review_ok = (
            review <= brief.day and _add_months(review, biennial * 12) >= brief.day
        )
        ok = pia_ok and cite_ok and review_ok
        all_ok = all_ok and ok
        out.append(
            rid
            + ": pia="
            + _okv(pia_ok)
            + ";sorn="
            + _okv(cite_ok)
            + ";review="
            + _okv(review_ok)
            + ";verdict="
            + _pass(ok)
        )
    return [
        "Systems: " + str(len(rows)),
        "Pia_required: " + _yn(required),
        *out,
        "Verdict: " + _pass(all_ok),
    ]


def _compute_pool(brief):
    pre = _dec(_p(brief, "pre"), "pre")
    invest = _dec(_p(brief, "invest"), "invest")
    target = _dec(_p(brief, "target"), "target")
    founders = _int(_p(brief, "founders"), "founders")
    rows = brief.rows
    existing = 0
    for _rid, shares in rows:
        existing += _int(shares, "grants")
    if pre <= 0 or founders <= 0:
        _fail("FIX: the valuation and founder share fields must be positive.")
    if target <= 0 or target >= 1:
        _fail("FIX: the target pool share must sit between zero and one.")
    k = target * (pre + invest) / pre
    if k >= 1:
        _fail("FIX: the target pool share leaves nothing for the founders.")
    pool = max(
        existing,
        _ceil(target * (pre + invest) * founders / (pre - target * (pre + invest))),
    )
    topup = pool - existing
    price = pre / Decimal(founders + pool)
    investor = _floor(invest * (founders + pool) / pre) if price > 0 else 0
    post = pre + invest
    fraction = Decimal(pool) / Decimal(founders + pool + investor)
    ok = topup >= 0 and price > 0 and fraction >= target
    return [
        "Pool_shares: " + str(pool),
        "Existing: " + str(existing),
        "Topup: " + str(topup),
        "Price: " + _str(price, 6),
        "Investor_shares: " + str(investor),
        "Post_money: " + _money(post),
        "Verdict: " + _pass(ok),
    ]


def _has_cycle(edges):
    for start in edges:
        seen = set()
        node = start
        while node in edges:
            if node in seen:
                return True
            seen.add(node)
            nxt = edges[node]
            if nxt.lower() in ("none", ""):
                break
            node = nxt
    return False


def _compute_precedence(brief):
    top = _p(brief, "top")
    strict = _flag(_p(brief, "strict"), "strict")
    rows = brief.rows
    ranks = {}
    overs = {}
    for _rid, doc, rank, over in rows:
        name = doc.strip()
        if name in ranks:
            _fail("FIX: every document name must appear once.")
        ranks[name] = _int(rank, "rank")
        overs[name] = over.strip()
    count = len(rows)
    contiguous = sorted(ranks.values()) == list(range(1, count + 1))
    by_rank = {ranks[name]: name for name in ranks}
    chain_ok = contiguous
    if contiguous:
        for level in range(1, count + 1):
            doc = by_rank[level]
            over = overs[doc]
            if level == count:
                if over.lower() != "none":
                    chain_ok = False
            elif over != by_rank[level + 1]:
                chain_ok = False
    cycle = _has_cycle(overs)
    top_ok = contiguous and by_rank.get(1) == top
    if strict:
        ok = contiguous and chain_ok and not cycle and top_ok
    else:
        ok = contiguous and not cycle and top_ok
    return [
        "Docs: " + str(count),
        "Rank_contiguous: " + _yn(contiguous),
        "Chain_ok: " + _yn(chain_ok),
        "Cycle: " + _yn(cycle),
        "Top: " + (by_rank.get(1, "none") if contiguous else "none"),
        "Verdict: " + _pass(ok),
    ]


def _compute_ordinance(brief):
    gap_min = _int(_p(brief, "gap"), "gap")
    notice_max = _int(_p(brief, "notice"), "notice")
    majority = _dec(_p(brief, "majority"), "majority")
    rows = brief.rows
    out = []
    all_ok = True
    for rid, first, second, published, votes_for, votes_total, emergency in rows:
        opened = _date(first, "first")
        closed = _date(second, "second")
        printed = _date(published, "published")
        gap_days = (closed - opened).days
        notice_days = (printed - closed).days
        total = _int(votes_total, "votes")
        votes = _int(votes_for, "votes")
        fraction = Decimal(votes) / Decimal(total) if total > 0 else ZERO
        urgent = _flag(emergency, "emergency")
        gap_ok = gap_days >= gap_min
        notice_ok = 0 <= notice_days <= notice_max
        if urgent:
            vote_ok = fraction >= majority
            effective = closed
        else:
            vote_ok = True
            effective = closed + timedelta(days=30)
        ok = gap_ok and notice_ok and vote_ok
        all_ok = all_ok and ok
        out.append(
            rid
            + ": gap="
            + _okv(gap_ok)
            + ";notice="
            + _okv(notice_ok)
            + ";vote="
            + _okv(vote_ok)
            + ";effective="
            + effective.isoformat()
        )
    return ["Ordinances: " + str(len(rows)), *out, "Verdict: " + _pass(all_ok)]


def _compute_oscola(brief):
    square = _p(brief, "pin").strip().lower() == "square"
    stops = _p(brief, "stops").strip().lower()
    rows = brief.rows
    out = []
    all_ok = True
    for rid, kind, name, year, ref, pin in rows:
        style = kind.strip().lower()
        if style in ("case", "report", "round"):
            brackets = ("(", ")") if style == "round" else ("[", "]")
            cite = name + " " + brackets[0] + year + brackets[1] + " " + ref
            if pin.strip() != "0":
                cite += (
                    (", [" + pin.strip() + "]")
                    if square
                    else (", (" + pin.strip() + ")")
                )
        elif style in ("si", "eu"):
            cite = name + " " + year + ", " + ref
            if pin != "0":
                cite += (", art " if style == "eu" else ", reg ") + pin
        elif style == "statute":
            cite = name.strip() + " " + year.strip() + ", " + ref.strip()
            if pin.strip() != "0":
                cite += ", s " + pin.strip()
        else:
            _fail("FIX: every Cite row must name a case or a statute.")
        if stops == "none" and cite.endswith("."):
            cite = cite[:-1]
        ok = (
            YEAR_RE.match(year.strip()) is not None
            and bool(name.strip())
            and bool(ref.strip())
        )
        all_ok = all_ok and ok
        out.append(rid + ": " + cite)
    return [*out, "Cites: " + str(len(rows)), "Verdict: " + _pass(all_ok)]


def _compute_osha(brief):
    hours = _dec(_p(brief, "hours"), "hours")
    year = _int(_p(brief, "year"), "year")
    rows = brief.rows
    recordable = 0
    dart_cases = 0
    deaths = 0
    for _rid, cases, away, restricted, dead in rows:
        recordable += _int(cases, "cases")
        dart_cases += _int(away, "days away") + _int(restricted, "restricted")
        deaths += _int(dead, "deaths")
    if hours <= 0:
        _fail("FIX: the hours worked field must be positive.")
    trir = Decimal(recordable) * Decimal(200000) / hours
    dart = Decimal(dart_cases) * Decimal(200000) / hours
    ita = date(year + 1, 3, 2)
    post_end = date(year + 1, 4, 30)
    post_start = date(year + 1, 2, 1)
    ok = post_start <= brief.day <= post_end and brief.day <= ita
    return [
        "Hours: " + str(int(hours)),
        "Recordable: " + str(recordable),
        "Deaths: " + str(deaths),
        "Trir: " + _str(trir, 2),
        "Dart: " + _str(dart, 2),
        "Ita_due: " + ita.isoformat(),
        "Post_start: " + post_start.isoformat(),
        "Post_end: " + post_end.isoformat(),
        "Verdict: " + _pass(ok),
    ]


def _compute_copyleft(brief):
    cadence = _int(_p(brief, "cadence"), "cadence")
    cure_limit = _int(_p(brief, "cure"), "cure")
    rows = brief.rows
    banned = 0
    warranty_gaps = 0
    cure_gaps = 0
    for _rid, license_name, warranty, cure in rows:
        if COPYLEFT_RE.match(license_name.strip()):
            banned += 1
        if not _flag(warranty, "warranty"):
            warranty_gaps += 1
        if _int(cure, "cure") > cure_limit:
            cure_gaps += 1
    cadence_ok = 1 <= cadence <= 30
    ok = banned == 0 and warranty_gaps == 0 and cure_gaps == 0 and cadence_ok
    return [
        "Banned: " + str(banned),
        "Warranty_gaps: " + str(warranty_gaps),
        "Cure_gaps: " + str(cure_gaps),
        "Cadence_ok: " + _yn(cadence_ok),
        "Verdict: " + _pass(ok),
    ]


def _compute_gate(brief):
    allow = {
        item.strip().lower() for item in _p(brief, "allow").split(",") if item.strip()
    }
    critical_limit = _int(_p(brief, "critical"), "critical")
    rows = brief.rows
    license_blocks = 0
    banned = 0
    cve_blocks = 0
    allowed = 0
    for _rid, _name, license_name, severity in rows:
        license_key = license_name.strip().lower()
        family = COPYLEFT_RE.match(license_name.strip()) is not None
        critical = severity.strip().lower() == "critical"
        if family:
            banned += 1
        if license_key not in allow or family:
            license_blocks += 1
        if critical:
            cve_blocks += 1
        if license_key in allow and not family and not critical:
            allowed += 1
    ok = license_blocks == 0 and cve_blocks == 0 and critical_limit == 0
    return [
        "New_deps: " + str(len(rows)),
        "License_blocks: " + str(license_blocks),
        "Banned_family: " + str(banned),
        "Cve_blocks: " + str(cve_blocks),
        "Allowed: " + str(allowed),
        "Verdict: " + _pass(ok),
    ]


def _compute_fork(brief):
    notice_required = _flag(_p(brief, "notice"), "notice")
    keep_required = _flag(_p(brief, "keep"), "keep")
    rows = brief.rows
    header_strips = 0
    notice_gaps = 0
    license_kept = False
    for _rid, kind, header, notice in rows:
        style = kind.strip().lower()
        if style == "license":
            if _flag(header, "header"):
                license_kept = True
            continue
        if not _flag(header, "header"):
            header_strips += 1
        if notice_required and not _flag(notice, "notice"):
            notice_gaps += 1
    ok = header_strips == 0 and notice_gaps == 0 and (license_kept or not keep_required)
    return [
        "Files: " + str(len(rows)),
        "Header_strips: " + str(header_strips),
        "Notice_gaps: " + str(notice_gaps),
        "License_kept: " + _yn(license_kept),
        "Verdict: " + _pass(ok),
    ]


def _compute_notice(brief):
    notice_count = _int(_p(brief, "count"), "count")
    spdx = _flag(_p(brief, "spdx"), "spdx")
    rows = brief.rows
    missing = 0
    for _rid, _component, _license, present in rows:
        if present != "yes" and present.split("/") != [_component, _license]:
            missing += 1
    count_ok = notice_count == len(rows)
    parity = missing == 0 and count_ok and spdx
    return [
        "Components: " + str(len(rows)),
        "Missing: " + str(missing),
        "Notice_count: " + str(notice_count),
        "Count_ok: " + _yn(count_ok),
        "Parity: " + _yn(parity),
        "Verdict: " + _pass(parity),
    ]


def _compute_p3(brief):
    base = _dec(_p(brief, "base"), "base")
    rate = _dec(_p(brief, "rate"), "rate")
    cap = _dec(_p(brief, "cap"), "cap")
    rows = brief.rows
    points = 0
    for _rid, _lane, minutes in rows:
        value = _int(minutes, "minutes")
        points += (value + 59) // 60
    if base <= 0 or rate < 0 or not ZERO <= cap <= ONE:
        _fail("FIX: the payment and rate fields must not be negative.")
    raw = Decimal(points) * rate
    ceiling = base * cap
    deduction = min(raw, ceiling)
    deduction = deduction.quantize(CENT, rounding=ROUND_HALF_UP)
    net = base - deduction
    return [
        "Points: " + str(points),
        "Deduction: " + _money(deduction),
        "Net: " + _money(net),
        "Cap_hit: " + _yn(raw > ceiling),
        "Verdict: " + _pass(net > 0 and base > 0),
    ]


def _compute_pacer(brief):
    case_number = _p(brief, "case")
    judge = _p(brief, "judge")
    rows = brief.rows
    entries = []
    for _rid, entry, filed, kind, ref in rows:
        entries.append(
            (
                _int(entry, "entry"),
                _date(filed, "filed"),
                kind.strip().lower(),
                ref.strip(),
            )
        )
    ordered = sorted(entries, key=lambda item: item[0])
    chronology = all(
        ordered[index][1] <= ordered[index + 1][1] for index in range(len(ordered) - 1)
    )
    motions = {entry for entry, _day, kind, _ref in entries if kind == "motion"}
    orders = [(entry, ref) for entry, _day, kind, ref in entries if kind == "order"]
    referenced = {
        str(n) for n in motions for entry, ref in orders if str(n) == ref and n < entry
    }
    paired = len(referenced)
    pending = [entry for entry in sorted(motions) if str(entry) not in referenced]
    ok = (
        paired == len(orders)
        and len({e[0] for e in entries}) == len(entries)
        and bool(case_number)
        and bool(judge)
        and chronology
        and all(ref in {str(item) for item in motions} for _entry, ref in orders)
    )
    return [
        "Entries: " + str(len(entries)),
        "Motions: " + str(len(motions)),
        "Chronology: " + _okv(chronology),
        "Paired: " + str(paired),
        "Pending: " + (",".join(str(item) for item in pending) if pending else "none"),
        "Verdict: " + _pass(ok),
    ]


def _compute_paris(brief):
    first = _date(_p(brief, "first"), "first")
    ics = _flag(_p(brief, "ics"), "ics")
    rows = brief.rows
    out = []
    all_ok = True
    for rid, kind, filed in rows:
        style = kind.strip().lower()
        if style == "utility":
            months = 12
        elif style in ("design", "tm"):
            months = 6
        else:
            _fail("FIX: every Filing row must name utility, design or tm.")
        deadline = _add_months(first, months)
        ok = first <= _date(filed, "filed") <= deadline
        all_ok = all_ok and ok
        out.append(rid + ": deadline=" + deadline.isoformat() + " ok=" + _yn(ok))
    return [
        *out,
        "Ics: " + _add_months(first, 16).isoformat(),
        "Verdict: " + _pass(all_ok and ics),
    ]


def _compute_password(brief):
    minimum = _int(_p(brief, "min"), "min")
    maximum = _int(_p(brief, "max"), "max")
    expiry = _int(_p(brief, "expiry"), "expiry")
    rows = brief.rows
    facts = {row[1].strip().lower(): row[2].strip().lower() for row in rows}
    length_ok = (
        minimum >= (8 if brief.params.get("mfa") == "yes" else 15)
        and minimum <= maximum
    )
    max_ok = maximum >= 64
    expiry_ok = expiry == 0
    breach_ok = facts.get("breach") == "yes"
    hash_ok = facts.get("hash") in ("argon2id", "argon2i", "bcrypt")
    salt_ok = facts.get("salt") == "yes"
    ok = length_ok and max_ok and expiry_ok and breach_ok and hash_ok and salt_ok
    return [
        "Length_ok: " + _yn(length_ok),
        "Max_ok: " + _yn(max_ok),
        "Expiry_ok: " + _yn(expiry_ok),
        "Breach_ok: " + _yn(breach_ok),
        "Hash_ok: " + _yn(hash_ok),
        "Salt_ok: " + _yn(salt_ok),
        "Verdict: " + _pass(ok),
    ]


def _compute_payplay(brief):
    lookback = _int(_p(brief, "lookback"), "lookback")
    caps = _p(brief, "caps").split("/")
    if len(caps) != 2:
        _fail("FIX: the caps field must carry voter slash nonvoter.")
    voter_cap = _dec(caps[0], "voter cap")
    nonvoter_cap = _dec(caps[1], "nonvoter cap")
    rows = brief.rows
    start = brief.day - timedelta(days=lookback)
    in_window = 0
    over_cap = 0
    excess_total = ZERO
    for _rid, amount, voter, given in rows:
        value = _dec(amount, "amount")
        day = _date(given, "date")
        if day < start or day > brief.day:
            continue
        in_window += 1
        cap = voter_cap if _flag(voter, "voter") else nonvoter_cap
        if value > cap:
            over_cap += 1
            excess_total += value - cap
    return [
        "Gifts: " + str(len(rows)),
        "In_window: " + str(in_window),
        "Over_cap: " + str(over_cap),
        "Excess_total: " + _money(excess_total),
        "Verdict: " + _pass(over_cap == 0),
    ]


def _compute_terms(brief):
    floor = _int(_p(brief, "net"), "net")
    dispute = _int(_p(brief, "dispute"), "dispute")
    monthly_cap = _dec(_p(brief, "monthly"), "monthly")
    annual_cap = _dec(_p(brief, "cap"), "cap")
    rows = brief.rows
    net_breaches = 0
    interest_breaches = 0
    longest = 0
    for _rid, net_days, interest in rows:
        days = _int(net_days, "net days")
        rate = _dec(interest, "interest")
        longest = max(longest, days)
        if days < floor:
            net_breaches += 1
        if rate > monthly_cap or rate * 12 > annual_cap:
            interest_breaches += 1
    dispute_ok = dispute >= 10
    ok = net_breaches == 0 and interest_breaches == 0 and dispute_ok
    return [
        "Invoices: " + str(len(rows)),
        "Net_breaches: " + str(net_breaches),
        "Interest_breaches: " + str(interest_breaches),
        "Dispute_ok: " + _yn(dispute_ok),
        "Max_net: " + str(longest),
        "Verdict: " + _pass(ok),
    ]


def _compute_pbc(brief):
    window = _int(_p(brief, "window"), "window")
    basis = _p(brief, "basis").strip().lower()
    rows = brief.rows
    out = []
    complete = 0
    on_time = 0
    for rid, year, objectives, standard, metrics, delivered in rows:
        deadline = date(_int(year, "year"), 12, 31) + timedelta(days=window)
        elements = (
            _flag(objectives, "objectives")
            and _flag(standard, "standard")
            and _flag(metrics, "metrics")
        )
        timely = _date(delivered, "delivered") <= deadline
        if elements:
            complete += 1
        if timely:
            on_time += 1
        out.append(
            rid
            + ": elements="
            + _okv(elements)
            + ";delivery="
            + _okv(timely)
            + ";deadline="
            + deadline.isoformat()
        )
    basis_ok = basis in ("annual", "biennial")
    ok = complete == len(rows) and on_time == len(rows) and basis_ok
    return [
        *out,
        "Reports: " + str(len(rows)),
        "Complete: " + str(complete),
        "On_time: " + str(on_time),
        "Basis_ok: " + _yn(basis_ok),
        "Verdict: " + _pass(ok),
    ]


def _compute_pci_scripts(brief):
    csp = _p(brief, "csp").strip().lower()
    monitor = _flag(_p(brief, "monitor"), "monitor")
    rows = brief.rows
    unjustified = 0
    no_integrity = 0
    for _rid, justified, integrity in rows:
        if not _flag(justified, "justified"):
            unjustified += 1
        style = integrity.strip().lower()
        if not (style == "sri" or (style in ("nonce", "hash") and csp == style)):
            no_integrity += 1
    ok = unjustified == 0 and no_integrity == 0 and monitor
    return [
        "Scripts: " + str(len(rows)),
        "Unjustified: " + str(unjustified),
        "No_integrity: " + str(no_integrity),
        "Monitor_ok: " + _yn(monitor),
        "Verdict: " + _pass(ok),
    ]


def _compute_aoc(brief):
    version = _p(brief, "version").strip()
    expiry = _date(_p(brief, "expiry"), "expiry")
    signed = _flag(_p(brief, "signed"), "signed")
    rows = brief.rows
    age = (expiry - brief.day).days
    version_ok = version == "4.0" or version.startswith("4.0.")
    age_ok = 0 < age <= 365
    scope_ok = (
        "scope" in brief.params
        and brief.params["scope"] == brief.params.get("cde")
        and len({row[1] for row in rows}) == len(rows)
    )
    owners = {row[2].strip().lower() for row in rows}
    split_ok = owners <= {"merchant", "processor", "shared"} and "processor" in owners
    met = sum(1 for row in rows if row[3].strip().lower() == "met")
    ok = version_ok and age_ok and signed and scope_ok and split_ok and met == len(rows)
    return [
        "Reqs: " + str(len(rows)),
        "Met: " + str(met),
        "Scope_ok: " + _yn(scope_ok),
        "Split_ok: " + _yn(split_ok),
        "Age_days: " + str(age),
        "Version_ok: " + _yn(version_ok),
        "Verdict: " + _pass(ok),
    ]


COMPUTE = {
    "leg-officer-director-slate-qa": _compute_slate,
    "leg-omb-m0322-sorn-pia-audit": _compute_sorn,
    "leg-option-pool-shuffle-calc": _compute_pool,
    "leg-order-precedence-check": _compute_precedence,
    "leg-ordinance-reading-effective": _compute_ordinance,
    "leg-oscola-uk-eu-cite-norm": _compute_oscola,
    "leg-osha-300a-trir-dart-calc": _compute_osha,
    "leg-oss-copyleft-warranty": _compute_copyleft,
    "leg-oss-cve-license-dual-gate": _compute_gate,
    "leg-oss-fork-license-drift-qa": _compute_fork,
    "leg-oss-notice-spdx-parity": _compute_notice,
    "leg-p3-availability-deduction": _compute_p3,
    "leg-pacer-docket-pending-list": _compute_pacer,
    "leg-paris-priority-6m-12m-ics": _compute_paris,
    "leg-password-policy-nist80063b": _compute_password,
    "leg-pay-to-play-20645-audit": _compute_payplay,
    "leg-payment-terms-deviation": _compute_terms,
    "leg-pbc-annual-benefit-report": _compute_pbc,
    "leg-pci-643-script-integrity": _compute_pci_scripts,
    "leg-pci-aoc-responsibility-map": _compute_aoc,
}


def _proof(task_id, brief, lines):
    canon = json.dumps(
        {
            "task_id": task_id,
            "entity": brief.entity,
            "date": brief.day.isoformat() if brief.day is not None else "",
            "params": brief.params,
            "rows": brief.rows,
            "out": lines,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]


_ROW_WIDTHS = {
    "leg-officer-director-slate-qa": 5,
    "leg-omb-m0322-sorn-pia-audit": 4,
    "leg-option-pool-shuffle-calc": 2,
    "leg-order-precedence-check": 4,
    "leg-ordinance-reading-effective": 7,
    "leg-oscola-uk-eu-cite-norm": 6,
    "leg-osha-300a-trir-dart-calc": 5,
    "leg-oss-copyleft-warranty": 4,
    "leg-oss-cve-license-dual-gate": 4,
    "leg-oss-fork-license-drift-qa": 4,
    "leg-oss-notice-spdx-parity": 4,
    "leg-p3-availability-deduction": 3,
    "leg-pacer-docket-pending-list": 5,
    "leg-paris-priority-6m-12m-ics": 3,
    "leg-password-policy-nist80063b": 3,
    "leg-pay-to-play-20645-audit": 4,
    "leg-payment-terms-deviation": 3,
    "leg-pbc-annual-benefit-report": 6,
    "leg-pci-643-script-integrity": 3,
    "leg-pci-aoc-responsibility-map": 4,
}


def _source(text):
    task_line, header, settings, records = text.splitlines()
    key, raw_settings = settings.split(": ", 1)
    label, raw_records = records.split(": ", 1)
    (task,) = [t for t in TASK_IDS if PARAM_LABEL[t] == key and ROWS_LABEL[t] == label]
    if task_line != "Task: " + CUES[task] or not header.startswith("Entity: "):
        raise ValueError
    entity, day = header[8:].split(" | Date: ")
    pairs = [s.split("=", 1) for s in raw_settings.split("; ")]
    params = dict(pairs)
    rows = [s.split("|") for s in raw_records.split("; ")]
    if (
        not entity
        or len(params) != len(pairs)
        or len({x[0] for x in rows}) != len(rows)
    ):
        raise ValueError
    if any(len(row) != _ROW_WIDTHS[task] or not all(row) for row in rows):
        raise ValueError
    return Source(
        task=task, entity=entity, day=_date(day, "Date"), params=params, rows=rows
    )


def check_runtime(text, output):
    b = _source(text)
    lines = [
        "Entity: " + b.entity,
        "Date: " + b.day.isoformat(),
        "Records: " + "|".join(x[0] for x in b.rows),
    ]
    lines.extend(COMPUTE[b.task](b))
    lines.append("proof: " + _proof(b.task, b, lines))
    if output != {"task_id": b.task, "lines": lines}:
        raise ValueError
    return b


def _grade_slate(b, f):
    return int(f["Matched"]) + int(f["Mismatched"]) == len(b.rows) and int(
        f["Term_gap"]
    ) == sum(abs(int(r[4])) for r in b.rows)


def _grade_sorn(b, f):
    return f["Pia_required"] == _yn(int(b.params["members"]) > 10) and all(
        "sorn=" + _okv(bool(FR_CITE_RE.fullmatch(r[2]))) in f[r[0]] for r in b.rows
    )


def _grade_pool(b, f):
    return int(f["Pool_shares"]) == int(f["Topup"]) + sum(
        int(x[1]) for x in b.rows
    ) and Decimal(f["Post_money"]) == Decimal(b.params["pre"]) + Decimal(
        b.params["invest"]
    )


def _grade_precedence(b, f):
    return f["Rank_contiguous"] == _yn(
        {int(r[2]) for r in b.rows} == set(range(1, len(b.rows) + 1))
    )


def _grade_ordinance(b, f):
    return all(
        f[r[0]].endswith(
            "effective="
            + str(date.fromisoformat(r[2]) + timedelta(days=0 if r[6] == "yes" else 30))
        )
        for r in b.rows
    )


def _grade_oscola(b, f):
    return all(
        f[r[0]].startswith(r[2]) and r[3] in f[r[0]] and not f[r[0]].endswith(".")
        for r in b.rows
    )


def _grade_osha(b, f):
    return int(f["Recordable"]) == sum(int(r[1]) for r in b.rows) and f[
        "Dart"
    ] == _money(
        sum(int(r[2]) + int(r[3]) for r in b.rows) * 200000 / Decimal(b.params["hours"])
    )


def _grade_copyleft(b, f):
    return int(f["Cure_gaps"]) == sum(int(r[3]) > int(b.params["cure"]) for r in b.rows)


def _grade_gate(b, f):
    return int(f["Cve_blocks"]) == sum(
        r[3].lower() == "critical" for r in b.rows
    ) and int(f["Banned_family"]) <= int(f["License_blocks"])


def _grade_fork(b, f):
    return f["License_kept"] == _yn(
        any(r[1] == "license" and r[2] == "yes" for r in b.rows)
    )


def _grade_notice(b, f):
    return f["Count_ok"] == _yn(int(b.params["count"]) == len(b.rows)) and int(
        f["Missing"]
    ) <= len(b.rows)


def _grade_p3(b, f):
    return Decimal(f["Net"]) + Decimal(f["Deduction"]) == Decimal(
        b.params["base"]
    ) and int(f["Points"]) == sum(-(-int(r[2]) // 60) for r in b.rows)


def _grade_pacer(b, f):
    pending = [] if f["Pending"] == "none" else f["Pending"].split(",")
    return len(pending) + int(f["Paired"]) == sum(r[3] == "motion" for r in b.rows)


def _grade_paris(b, f):
    first = date.fromisoformat(b.params["first"])
    cutoff = date.fromisoformat(f["Ics"])
    return (cutoff.year - first.year) * 12 + cutoff.month - first.month == 16 and all(
        "deadline=" in f[r[0]] for r in b.rows
    )


def _grade_password(b, f):
    return f["Expiry_ok"] == _yn(int(b.params["expiry"]) == 0) and f["Max_ok"] == _yn(
        int(b.params["max"]) >= 64
    )


def _grade_payplay(b, f):
    return 0 <= int(f["Over_cap"]) <= int(f["In_window"]) <= len(b.rows) and (
        Decimal(f["Excess_total"]) > 0
    ) == (int(f["Over_cap"]) > 0)


def _grade_terms(b, f):
    return int(f["Max_net"]) == max(int(r[1]) for r in b.rows) and int(
        f["Net_breaches"]
    ) == sum(int(r[1]) < int(b.params["net"]) for r in b.rows)


def _grade_pbc(b, f):
    return int(f["Complete"]) == sum(r[2:5] == ["yes"] * 3 for r in b.rows) and int(
        f["On_time"]
    ) == sum("delivery=ok" in f[r[0]] for r in b.rows)


def _grade_scripts(b, f):
    return (
        int(f["Unjustified"]) == sum(r[1] == "no" for r in b.rows)
        and f["Monitor_ok"] == b.params["monitor"]
    )


def _grade_aoc(b, f):
    return b.day + timedelta(days=int(f["Age_days"])) == date.fromisoformat(
        b.params["expiry"]
    ) and int(f["Met"]) == sum(r[3] == "met" for r in b.rows)


GRADERS = dict(
    zip(
        TASK_IDS,
        (
            _grade_slate,
            _grade_sorn,
            _grade_pool,
            _grade_precedence,
            _grade_ordinance,
            _grade_oscola,
            _grade_osha,
            _grade_copyleft,
            _grade_gate,
            _grade_fork,
            _grade_notice,
            _grade_p3,
            _grade_pacer,
            _grade_paris,
            _grade_password,
            _grade_payplay,
            _grade_terms,
            _grade_pbc,
            _grade_scripts,
            _grade_aoc,
        ),
    )
)


def check_grade(case, output):
    b = check_runtime(case["input"], output)
    fields = dict(line.split(": ", 1) for line in output["lines"][3:-1])
    return GRADERS[b.task](b, fields) and output == case["expected"]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = json.loads(Path(args.output).read_text(encoding="utf-8"))
        mode = args.mode or args.phase
        if mode == "runtime":
            check_runtime(case["input"], output)
        elif mode != "grade" or not check_grade(case, output):
            raise ValueError
    except (
        ArithmeticError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        CardError,
        OSError,
        IndexError,
    ):
        print(
            "FIX: copy the source fields exactly and recompute all audit rows and proof."
        )
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
