#!/usr/bin/env python3
"""Deterministic renderer for the twenty-task legal and compliance audit card engine.

Reads one two-key card (task_id plus the copied four-line brief), parses the brief with a
tolerant reader, routes on the unique line-key signature, dispatches to one dedicated solver,
and prints one canonical compact JSON result whose lines are the grounded answer rows plus a
deterministic digest proof.

The twenty solvers cover:
1.  officer and director slate parity across consents and state reports
2.  OMB M-03-22 PIA trigger, SORN citation and biennial review
3.  option pool shuffle algebra and Series price per share
4.  document precedence chain and conflict-cycle detection
5.  ordinance reading gaps, publication notice and effective dates
6.  OSCOLA case and statute citation formatting
7.  OSHA 300A TRIR and DART rates plus posting window
8.  copyleft license bans, warranty, cure days and SBOM cadence
9.  dependency license allowlist and critical CVE gate
10. fork header retention and Apache 4(b) modification notices
11. SBOM component to shipped notice attribution parity
12. P3 availability penalty deduction to exact cents
13. PACER docket chronology and pending motion register
14. Paris Convention 6 and 12 month priority windows with ICS
15. NIST SP 800-63B password policy bounds
16. pay to play 350 and 150 dollar caps within a lookback
17. Net payment days and late-interest cap deviation
18. DGCL 366(b) benefit report elements and delivery dates
19. PCI 6.4.3 payment script justification and integrity
20. PCI DSS 4.0 AoC version, age, signature and responsibility split

Every invalid card exits 1 with a rule-only FIX line. The renderer never reads eval data and
never invents a value the model did not copy.
"""

from __future__ import annotations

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

CARD_KEYS = frozenset({"task_id", "lines"})


ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
DAY = Decimal(365)

BULLET_RE = re.compile(r"^[-*+\u2022]\s+")
TASK_RE = re.compile(r"(?i)^task\s*[:=]\s*(.+)$")
HEAD_TAIL_RE = re.compile(
    r"(?i)^(?:date|release\s+date|as\s+of|dated)\s*[:=]?\s*(\d{4}-\d{2}-\d{2})$"
)
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ENTITY_HEAD_RE = re.compile(r"(?i)^(?:entity|org|organization)\s*[:=]\s*(.+)$")
ENTITY_ONLY_RE = re.compile(r"(?i)^(?:entity|org|organization)\s*[:=]\s*(.+)$")
DATE_LINE_RE = re.compile(
    r"(?i)^(?:date|release\s+date|as\s+of|dated)\s*[:=]\s*(\d{4}-\d{2}-\d{2})$"
)
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z ]{0,30}?)\s*[:=]\s*(.+)$")
PAIR_CHUNK_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*\s*=\s*\S.*$")
FR_CITE_RE = re.compile(r"^\d{2,3} FR \d{1,5}$")
COPYLEFT_RE = re.compile(r"(?i)^(?:a?gpl|lgpl|sspl)")
YEAR_RE = re.compile(r"^\d{4}$")
NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


class CardError(Exception):
    """A card that cannot be rendered from its own lines."""


def _fail(message):
    raise CardError(message)


def _key(text):
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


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


class Section:
    __slots__ = ("label", "key", "body", "kind")

    def __init__(self, label, body, kind):
        self.label = label
        self.key = _key(label)
        self.body = body
        self.kind = kind


class Brief:
    __slots__ = ("entity", "day", "cue", "sections", "params", "rows", "task")

    def __init__(self, entity, day, cue):
        self.entity = entity
        self.day = day
        self.cue = cue
        self.sections = []
        self.params = {}
        self.rows = []
        self.task = None


_PARAM_OWNER = {_key(label): task for task, label in PARAM_LABEL.items()}
_ROWS_OWNER = {_key(label): task for task, label in ROWS_LABEL.items()}
_CUE_OWNER = {_norm(cue): task for task, cue in CUES.items()}


def _label_owner(text):
    owner = _PARAM_OWNER.get(_key(text))
    return owner if owner is not None else _ROWS_OWNER.get(_key(text))


def _cue_owner(text):
    raw = str(text).strip()
    if raw in CUES:
        return raw
    return _CUE_OWNER.get(_norm(raw))


def _pairs_line(line):
    chunks = [chunk.strip() for chunk in line.split(";")]
    if not chunks:
        return False
    for chunk in chunks:
        if chunk and not PAIR_CHUNK_RE.match(chunk):
            return False
    return any(chunk for chunk in chunks)


def _rows_line(line):
    chunks = [chunk.strip() for chunk in line.split(";") if chunk.strip()]
    if not chunks:
        return False
    if not all("|" in chunk for chunk in chunks):
        return False
    head = chunks[0].split("|", 1)[0]
    return ":" not in head and "=" not in head


def _header(line, brief):
    if "|" in line:
        head, tail = line.split("|", 1)
        tail = tail.strip()
        matched = HEAD_TAIL_RE.match(tail)
        if matched is not None:
            day_text = matched.group(1)
        elif DATE_ONLY_RE.match(tail):
            day_text = tail
        else:
            return False
        name = head.strip()
        named = ENTITY_HEAD_RE.match(name)
        if named is not None:
            name = named.group(1).strip()
        if not name or ":" in name or "=" in name:
            return False
        brief.entity = name
        brief.day = _date(day_text, "Date")
        return True
    named = ENTITY_ONLY_RE.match(line)
    if named is not None:
        brief.entity = named.group(1).strip()
        return True
    dated = DATE_LINE_RE.match(line)
    if dated is not None:
        brief.day = _date(dated.group(1), "Date")
        return True
    return False


def parse_brief(lines, task_id=None):
    """Tolerant parse of the copied brief lines into cue, entity, date and sections."""
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list):
        _fail("FIX: the card lines must be an array of strings.")
    brief = Brief("", None, "")
    for raw in lines:
        if not isinstance(raw, str):
            continue
        for piece in (
            raw.replace("\\n", "\n")
            .replace("\\r", "\n")
            .replace("\r", "\n")
            .split("\n")
        ):
            text = BULLET_RE.sub("", piece.strip())
            if not text:
                continue
            if "<" in text or ">" in text:
                _fail(
                    "FIX: copy real data lines from the brief, never angle-bracket placeholders."
                )
            task_match = TASK_RE.match(text)
            if task_match is not None:
                brief.cue = task_match.group(1).strip()
                if task_id and _cue_owner(brief.cue) not in (None, task_id):
                    _fail("FIX: set task_id to " + _cue_owner(brief.cue))
                continue
            if _header(text, brief):
                continue
            if (
                brief.sections
                and brief.sections[-1].body.endswith(",")
                and not any(x in text.split(";")[0] for x in ":=|")
            ):
                brief.sections[-1].body += text
                continue
            if (
                ":" not in text
                and "=" not in text
                and "|" not in text
                and ";" not in text
            ):
                if _cue_owner(text) is not None:
                    brief.cue = text
                    if task_id and _cue_owner(text) != task_id:
                        _fail("FIX: set task_id to " + _cue_owner(text))
                continue
            label_match = LABEL_RE.match(text)
            if (
                label_match
                and _label_owner(label_match.group(1))
                and (
                    ":" in text
                    or "|" in label_match[2]
                    or "=" in label_match[2].split(";")[0]
                )
            ):
                brief.sections.append(
                    Section(
                        label_match.group(1), label_match.group(2).strip(), "labelled"
                    )
                )
                continue
            if _pairs_line(text):
                if brief.sections and brief.sections[-1].kind in ("param", "labelled"):
                    last = brief.sections[-1]
                    if not _rows_line(last.body):
                        last.body = last.body.rstrip(";,") + "; " + text.lstrip("; ")
                        continue
                brief.sections.append(Section("", text, "param"))
                continue
            if _rows_line(text):
                if brief.sections and brief.sections[-1].kind in ("labelled", "rows"):
                    last = brief.sections[-1]
                    if _rows_line(last.body) or "|" in last.body:
                        last.body = last.body.rstrip(";,") + "; " + text.lstrip("; ")
                        continue
                brief.sections.append(Section("", text, "rows"))
                continue
            if label_match is not None:
                brief.sections.append(
                    Section(
                        label_match.group(1), label_match.group(2).strip(), "labelled"
                    )
                )
    if task_id is not None:
        _assign_unlabelled(brief, task_id)
    if brief.entity and brief.day is None:
        _fail("FIX: the card must copy the Date line.")
    if brief.day is not None and not brief.entity:
        _fail("FIX: the card must copy the Entity line.")
    return brief


def _assign_unlabelled(brief, task_id):
    """Route an unlabelled param or rows line to the active task's own field."""
    wanted = {"param": _key(PARAM_LABEL[task_id]), "rows": _key(ROWS_LABEL[task_id])}
    for kind, key in wanted.items():
        if any(section.key == key for section in brief.sections):
            continue
        for section in brief.sections:
            if section.kind == kind and not section.key:
                section.label = (
                    PARAM_LABEL[task_id] if kind == "param" else ROWS_LABEL[task_id]
                )
                section.key = key
                break


def _section_body(brief, task_id, rows):
    label = ROWS_LABEL[task_id] if rows else PARAM_LABEL[task_id]
    key = _key(label)
    for section in brief.sections:
        if section.key == key:
            return section.body
    _fail("FIX: the copied brief is missing its " + label + " line.")


def _params(brief):
    body = _section_body(brief, brief.task, False)
    out = {}
    for chunk in body.split(";"):
        piece = chunk.strip()
        if not piece:
            continue
        at = piece.find("=")
        if at <= 0:
            at = piece.find(":")
        if at <= 0:
            _fail("FIX: every parameter field must carry a key and a value.")
        name = piece[:at].strip().lower()
        value = piece[at + 1 :].strip()
        if not name or not value or name in out:
            _fail("FIX: every parameter field must carry a key and a value.")
        out[name] = value
    if not out:
        _fail("FIX: the copied parameter line is empty.")
    return out


def _p(brief, name):
    value = brief.params.get(name)
    if value is None or not str(value).strip():
        _fail("FIX: the copied brief is missing its " + name + " field.")
    return str(value).strip()


def _rows(brief, width):
    body = _section_body(brief, brief.task, True)
    chunks = [chunk.strip() for chunk in body.split(";") if chunk.strip()]
    if not chunks:
        _fail("FIX: the copied rows line is empty.")
    out = []
    seen = set()
    for chunk in chunks:
        fields = [field.strip() for field in chunk.split("|")]
        if len(fields) != width:
            _fail("FIX: every copied row must carry exactly " + str(width) + " fields.")
        if not all(fields):
            _fail("FIX: every copied row must start with an identifier.")
        if fields[0] in seen:
            _fail("FIX: every copied row identifier must be unique.")
        seen.add(fields[0])
        out.append(fields)
    return out


def _route(task_id, brief):
    if brief.cue:
        owner = _cue_owner(brief.cue)
        if owner is not None and owner != task_id:
            _fail("FIX: set task_id to " + owner)
    for section in brief.sections:
        owner = _label_owner(section.label) if section.label else None
        if owner is not None and owner != task_id:
            _fail("FIX: set task_id to " + owner)


# --- solvers ---


def _solve_slate(brief):
    quorum = _int(_p(brief, "quorum"), "quorum")
    gap = _int(_p(brief, "gap"), "gap")
    rows = _rows(brief, 5)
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


def _solve_sorn(brief):
    members = _int(_p(brief, "members"), "members")
    biennial = _int(_p(brief, "biennial"), "biennial")
    rows = _rows(brief, 4)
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


def _solve_pool(brief):
    pre = _dec(_p(brief, "pre"), "pre")
    invest = _dec(_p(brief, "invest"), "invest")
    target = _dec(_p(brief, "target"), "target")
    founders = _int(_p(brief, "founders"), "founders")
    rows = _rows(brief, 2)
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


def _solve_precedence(brief):
    top = _p(brief, "top")
    strict = _flag(_p(brief, "strict"), "strict")
    rows = _rows(brief, 4)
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


def _solve_ordinance(brief):
    gap_min = _int(_p(brief, "gap"), "gap")
    notice_max = _int(_p(brief, "notice"), "notice")
    majority = _dec(_p(brief, "majority"), "majority")
    rows = _rows(brief, 7)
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


def _solve_oscola(brief):
    square = _p(brief, "pin").strip().lower() == "square"
    stops = _p(brief, "stops").strip().lower()
    rows = _rows(brief, 6)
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


def _solve_osha(brief):
    hours = _dec(_p(brief, "hours"), "hours")
    year = _int(_p(brief, "year"), "year")
    rows = _rows(brief, 5)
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


def _solve_copyleft(brief):
    cadence = _int(_p(brief, "cadence"), "cadence")
    cure_limit = _int(_p(brief, "cure"), "cure")
    rows = _rows(brief, 4)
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


def _solve_gate(brief):
    allow = {
        item.strip().lower() for item in _p(brief, "allow").split(",") if item.strip()
    }
    critical_limit = _int(_p(brief, "critical"), "critical")
    rows = _rows(brief, 4)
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


def _solve_fork(brief):
    notice_required = _flag(_p(brief, "notice"), "notice")
    keep_required = _flag(_p(brief, "keep"), "keep")
    rows = _rows(brief, 4)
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


def _solve_notice(brief):
    notice_count = _int(_p(brief, "count"), "count")
    spdx = _flag(_p(brief, "spdx"), "spdx")
    rows = _rows(brief, 4)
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


def _solve_p3(brief):
    base = _dec(_p(brief, "base"), "base")
    rate = _dec(_p(brief, "rate"), "rate")
    cap = _dec(_p(brief, "cap"), "cap")
    rows = _rows(brief, 3)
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


def _solve_pacer(brief):
    case_number = _p(brief, "case")
    judge = _p(brief, "judge")
    rows = _rows(brief, 5)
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


def _solve_paris(brief):
    first = _date(_p(brief, "first"), "first")
    ics = _flag(_p(brief, "ics"), "ics")
    rows = _rows(brief, 3)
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


def _solve_password(brief):
    minimum = _int(_p(brief, "min"), "min")
    maximum = _int(_p(brief, "max"), "max")
    expiry = _int(_p(brief, "expiry"), "expiry")
    rows = _rows(brief, 3)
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


def _solve_payplay(brief):
    lookback = _int(_p(brief, "lookback"), "lookback")
    caps = _p(brief, "caps").split("/")
    if len(caps) != 2:
        _fail("FIX: the caps field must carry voter slash nonvoter.")
    voter_cap = _dec(caps[0], "voter cap")
    nonvoter_cap = _dec(caps[1], "nonvoter cap")
    rows = _rows(brief, 4)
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


def _solve_terms(brief):
    floor = _int(_p(brief, "net"), "net")
    dispute = _int(_p(brief, "dispute"), "dispute")
    monthly_cap = _dec(_p(brief, "monthly"), "monthly")
    annual_cap = _dec(_p(brief, "cap"), "cap")
    rows = _rows(brief, 3)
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


def _solve_pbc(brief):
    window = _int(_p(brief, "window"), "window")
    basis = _p(brief, "basis").strip().lower()
    rows = _rows(brief, 6)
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


def _solve_pci_scripts(brief):
    csp = _p(brief, "csp").strip().lower()
    monitor = _flag(_p(brief, "monitor"), "monitor")
    rows = _rows(brief, 3)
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


def _solve_aoc(brief):
    version = _p(brief, "version").strip()
    expiry = _date(_p(brief, "expiry"), "expiry")
    signed = _flag(_p(brief, "signed"), "signed")
    rows = _rows(brief, 4)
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


SOLVERS = {
    "leg-officer-director-slate-qa": _solve_slate,
    "leg-omb-m0322-sorn-pia-audit": _solve_sorn,
    "leg-option-pool-shuffle-calc": _solve_pool,
    "leg-order-precedence-check": _solve_precedence,
    "leg-ordinance-reading-effective": _solve_ordinance,
    "leg-oscola-uk-eu-cite-norm": _solve_oscola,
    "leg-osha-300a-trir-dart-calc": _solve_osha,
    "leg-oss-copyleft-warranty": _solve_copyleft,
    "leg-oss-cve-license-dual-gate": _solve_gate,
    "leg-oss-fork-license-drift-qa": _solve_fork,
    "leg-oss-notice-spdx-parity": _solve_notice,
    "leg-p3-availability-deduction": _solve_p3,
    "leg-pacer-docket-pending-list": _solve_pacer,
    "leg-paris-priority-6m-12m-ics": _solve_paris,
    "leg-password-policy-nist80063b": _solve_password,
    "leg-pay-to-play-20645-audit": _solve_payplay,
    "leg-payment-terms-deviation": _solve_terms,
    "leg-pbc-annual-benefit-report": _solve_pbc,
    "leg-pci-643-script-integrity": _solve_pci_scripts,
    "leg-pci-aoc-responsibility-map": _solve_aoc,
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


def _answer(task_id, brief):
    brief.task = task_id
    brief.params = _params(brief)
    brief.rows = _rows(brief, _ROW_WIDTH(task_id))
    lines = [
        "Entity: " + brief.entity,
        "Date: " + brief.day.isoformat(),
        *SOLVERS[task_id](brief),
    ]
    lines.insert(2, "Records: " + "|".join(row[0] for row in brief.rows))
    lines.append("proof: " + _proof(task_id, brief, lines))
    return {"lines": lines, "task_id": task_id}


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


def _ROW_WIDTH(task_id):
    width = _ROW_WIDTHS.get(task_id)
    if width is None:
        _fail("FIX: task_id is not one of the twenty listed values.")
    return width


def load_card(raw):
    if not isinstance(raw, str) or not raw.strip():
        _fail("FIX: the reply is empty.")
    try:
        card = json.loads(raw)
    except ValueError:
        _fail("FIX: the reply must be one JSON object.")
    if not isinstance(card, dict):
        _fail("FIX: the reply must be one JSON object.")
    if set(card) != CARD_KEYS:
        _fail("FIX: use exactly two keys: task_id and lines.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        _fail("FIX: task_id must be one of the twenty listed values.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        _fail("FIX: lines must hold between 2 and 16 strings.")
    if not all(isinstance(line, str) for line in lines):
        _fail("FIX: every line must be a string.")
    return task_id, lines


def render_card(raw):
    task_id, lines = load_card(raw)
    brief = parse_brief(lines, task_id)
    if not brief.entity:
        _fail("FIX: the card must copy the Entity line.")
    if brief.day is None:
        _fail("FIX: the card must copy the Date line.")
    _route(task_id, brief)
    return _answer(task_id, brief)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the card file could not be read.")
        return 1
    try:
        result = render_card(raw)
    except CardError as exc:
        print(str(exc))
        return 1
    except Exception:
        print("FIX: the card cannot be rendered.")
        return 1
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
