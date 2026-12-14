#!/usr/bin/env python3
"""Deterministic solver for the cx-channel-conflict-ts-audit Project 90 skill.

Reads one task card from --input: a JSON object with task_id and a lines array
of four short brief rows. Dispatches on task_id to twenty dedicated solvers
covering AE versus partner timestamp conflicts, gross-to-net waterfalls,
chargeback packets, chat session stitching, chatbot phrase collisions, funnel
drops, FX capture ties, save-desk ROI, closed-lost competitor canon, closed-won
contact roles, closure tags, marketplace fee ties, consent pixel fires, COD
remittance gaps, cold-chain coolant tiers, stale price claims, colorway canon,
webinar opt-in share, marginal accelerators and cash-collected commission.
Money and ratio math uses Decimal with ROUND_HALF_UP. Prints one compact JSON
card with task_id and answer lines.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

# ==== shared core begin ====
TASK_IDS = (
    "cx-channel-conflict-ts-audit",
    "cx-channel-gross-net-waterfall",
    "cx-chargeback-evidence-audit",
    "cx-chat-session-stitch-audit",
    "cx-chatbot-utterance-collision",
    "cx-checkout-funnel-drop-tie",
    "cx-checkout-fx-capture-tie",
    "cx-churn-save-roi-ledger",
    "cx-closed-lost-competitor-qa",
    "cx-closed-won-contact-role-qa",
    "cx-closure-tag-completeness",
    "cx-cloud-mkt-private-offer-tie",
    "cx-cmp-consent-tag-compliance",
    "cx-cod-courier-remit-tieout",
    "cx-cold-chain-pack-rule-calc",
    "cx-collateral-stale-price-audit",
    "cx-color-swatch-canon-map",
    "cx-comarket-lead-split-parity",
    "cx-comm-accelerator-tier-math",
    "cx-comm-cash-collected-tie",
)

REQUIRED = {
    "cx-channel-conflict-ts-audit": ("Entity", "Touches", "Claim"),
    "cx-channel-gross-net-waterfall": ("Entity", "Waterfall", "Amounts"),
    "cx-chargeback-evidence-audit": ("Entity", "Reason", "Packet"),
    "cx-chat-session-stitch-audit": ("Entity", "Logs", "Sessions"),
    "cx-chatbot-utterance-collision": ("Entity", "Phrases", "Pairs"),
    "cx-checkout-funnel-drop-tie": ("Entity", "Steps", "Tie"),
    "cx-checkout-fx-capture-tie": ("Entity", "Auth", "Capture"),
    "cx-churn-save-roi-ledger": ("Entity", "Save offers", "Retained"),
    "cx-closed-lost-competitor-qa": ("Entity", "Reasons", "Opps"),
    "cx-closed-won-contact-role-qa": ("Entity", "Deals", "Contacts"),
    "cx-closure-tag-completeness": ("Entity", "Tickets", "Fields"),
    "cx-cloud-mkt-private-offer-tie": ("Entity", "Market offers", "Bookings"),
    "cx-cmp-consent-tag-compliance": ("Entity", "Mode", "Fires"),
    "cx-cod-courier-remit-tieout": ("Entity", "Delivered", "Remit"),
    "cx-cold-chain-pack-rule-calc": ("Entity", "Forecast", "Transit"),
    "cx-collateral-stale-price-audit": ("Entity", "Claims", "Prices"),
    "cx-color-swatch-canon-map": ("Entity", "Vendors", "Swatches"),
    "cx-comarket-lead-split-parity": ("Entity", "Regs", "Partner"),
    "cx-comm-accelerator-tier-math": ("Entity", "Bookings", "Brackets"),
    "cx-comm-cash-collected-tie": ("Entity", "Won", "Receipts"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
SKIP_LABELS = {"task", "task id", "task_id"}
WINDOW_RE = re.compile(r"^([A-Za-z0-9]+):([0-9]{2}):([0-9]{2})-([0-9]{2}):([0-9]{2})$")
EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
HEX_RE = re.compile(r"^#[0-9a-f]{6}$")
SUFFIX_RE = re.compile(r"(?: (?:inc|llc|ltd|corp|co|plc))?$")

CHARGEBACK_REQUIRED = {
    "4837": ("avs", "cvv"),
    "4841": ("order", "proof"),
    "4855": ("tracking", "proof"),
    "4863": ("avs", "proof"),
}
PACKET_FIELDS = ("order", "tracking", "avs", "cvv", "proof")
LOSS_REASONS = {"price", "budget", "competitor", "product", "timing"}
CANON_CURRENCIES = {"EUR", "USD", "GBP", "CHF", "CAD"}
CANON_COLORS = {"blue", "grey", "green", "red", "black", "white"}
CLOSURE_FIELDS = ("reason", "root")
ROLE_KEYS = ("billing", "tech-admin")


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
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise CardError("lines must be an array of strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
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
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _fields(text: str) -> dict[str, str]:
    tokens = text.split()
    if not tokens:
        raise CardError("a row must hold key value pairs")
    out: dict[str, str] = {}
    if all("=" in token for token in tokens):
        for token in tokens:
            key_text, value = token.split("=", 1)
            key = key_text.lower()
            if not key or not value:
                raise CardError("a row must hold key=value pairs")
            if key in out:
                raise CardError("a row repeats a field")
            out[key] = value
        return out
    if len(tokens) % 2:
        raise CardError("a row must hold key value pairs")
    for index in range(0, len(tokens), 2):
        key = tokens[index].lower()
        if key in out:
            raise CardError("a row repeats a field")
        out[key] = tokens[index + 1]
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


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
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _joined(values: list[str]) -> str:
    return " ".join(values) if values else "NONE"


def _entity_date(pairs: list[tuple[str, str]]) -> tuple[str, str]:
    raw = _one(pairs, "Entity")
    parts = raw.split("|")
    if len(parts) != 2:
        raise CardError("the Entity line must hold Entity and Date")
    entity = parts[0].strip()
    tail = parts[1].strip()
    if not tail.lower().startswith("date:"):
        raise CardError("the Entity line must hold Entity and Date")
    day = tail[5:].strip()
    if not entity:
        raise CardError("the Entity line must name an entity")
    _date(day, "Date")
    return entity, day


def _pipe_tokens(text: str, width: int, label: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for token in text.split():
        cells = token.split("|")
        if len(cells) != width:
            raise CardError(f"{label} must hold {width} cells per row")
        rows.append(cells)
    if not rows:
        raise CardError(f"{label} must hold at least one row")
    return rows


def _solve_channel_conflict(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    partner = None
    meeting = None
    for token in _one(pairs, "Touches").split():
        if token.startswith("P:"):
            partner = _date(token[2:], "Touches")
        elif token.startswith("A:"):
            meeting = _date(token[2:], "Touches")
        else:
            raise CardError("Touches must hold P: and A: dates")
    if partner is None or meeting is None:
        raise CardError("Touches must hold one P: and one A: date")
    gap = abs((meeting - partner).days)
    if partner < meeting:
        first, owner = "PARTNER", "PARTNER"
    elif meeting < partner:
        first, owner = "AE", "AE"
    else:
        first, owner = "SAME", "TIE"
    verdict = "RULE" if gap <= 14 else "ESCALATE"
    claim = _fields(_one(pairs, "Claim"))
    _need(claim, ("owner", "gap"))
    tie = "TIE" if claim["owner"].casefold() == owner.casefold() and _int(claim["gap"], "Claim") == gap else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("partner_date", partner.isoformat()),
        ("ae_date", meeting.isoformat()),
        ("first_touch", first),
        ("gap_days", str(gap)),
        ("owner", owner),
        ("verdict", tie),
    ]


def _solve_gross_net(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    amounts = _fields(_one(pairs, "Waterfall"))
    _need(amounts, ("gross", "disc", "ret", "ship"))
    gross = _int(amounts["gross"], "Waterfall")
    disc = _int(amounts["disc"], "Waterfall")
    ret = _int(amounts["ret"], "Waterfall")
    ship = _int(amounts["ship"], "Waterfall")
    if gross <= 0 or min(disc, ret, ship) < 0:
        raise CardError("Waterfall gross must be positive and deductions zero or above")
    net = gross - disc - ret - ship
    if net < 0:
        raise CardError("Waterfall deductions cannot exceed gross")
    claim = _fields(_one(pairs, "Amounts"))
    _need(claim, ("net",))
    verdict = "TIE" if _int(claim["net"], "Amounts") == net else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("gross_cents", str(gross)),
        ("net_cents", str(net)),
        ("net_pct", _s(_pct(Decimal(net), Decimal(gross)), 2)),
        ("verdict", verdict),
    ]


def _solve_chargeback_packet(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    reason = _one(pairs, "Reason")
    if reason not in CHARGEBACK_REQUIRED:
        raise CardError("Reason must be a known chargeback code")
    packet = _fields(_one(pairs, "Packet"))
    _need(packet, PACKET_FIELDS)
    for key in PACKET_FIELDS:
        if packet[key] not in {"0", "1"}:
            raise CardError("Packet fields must be 0 or 1")
    required = CHARGEBACK_REQUIRED[reason]
    missing = [key for key in required if packet[key] != "1"]
    verdict = "SEND" if not missing else "HOLD"
    return [
        ("entity", entity),
        ("date", day),
        ("reason", reason),
        ("required", " ".join(required)),
        ("missing", _joined(missing)),
        ("verdict", verdict),
    ]


def _solve_chat_stitch(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    windows: dict[str, list[tuple[int, int]]] = {}
    for token in _one(pairs, "Logs").split():
        match = WINDOW_RE.match(token)
        if match is None:
            raise CardError("Logs must hold token:HH:MM-HH:MM windows")
        visitor = match.group(1)
        start = int(match.group(2)) * 60 + int(match.group(3))
        end = int(match.group(4)) * 60 + int(match.group(5))
        if end <= start:
            raise CardError("Logs windows must end after they start")
        windows.setdefault(visitor, []).append((start, end))
    sessions = _fields(_one(pairs, "Sessions"))
    if set(sessions) != {visitor.casefold() for visitor in windows}:
        raise CardError("Sessions must hold one count per visitor token")
    max_gap = 0
    stitched = 0
    for visitor, spans in windows.items():
        spans.sort()
        if _int(sessions[visitor.casefold()], "Sessions") != len(spans):
            raise CardError("Sessions counts must match the Logs windows")
        gaps = [later[0] - earlier[1] for earlier, later in zip(spans, spans[1:])]
        if all(gap <= 30 for gap in gaps):
            stitched += 1
        if gaps:
            max_gap = max(max_gap, max(gaps))
    verdict = "PASS" if stitched == len(windows) else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("tokens", str(len(windows))),
        ("multi", str(sum(1 for spans in windows.values() if len(spans) > 1))),
        ("max_gap_min", str(max_gap)),
        ("verdict", verdict),
    ]


def _solve_phrase_collision(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    intents: dict[str, set[str]] = {}
    for token in _one(pairs, "Phrases").split("|"):
        if ":" not in token:
            raise CardError("Phrases must hold intent:words tokens")
        name, words = token.split(":", 1)
        if not name or not words.strip():
            raise CardError("Phrases must hold intent:words tokens")
        intents[name.casefold()] = set(words.split())
    sides = _one(pairs, "Pairs").split()
    if len(sides) != 2:
        raise CardError("Pairs must name two intents")
    left, right = sides[0].casefold(), sides[1].casefold()
    if left not in intents or right not in intents:
        raise CardError("Pairs must name two intents from Phrases")
    if left == right:
        raise CardError("Pairs must name two different intents")
    shared = intents[left] & intents[right]
    union = intents[left] | intents[right]
    score = _q(_pct(Decimal(len(shared)), Decimal(len(union))) / Decimal(100), 2)
    verdict = "COLLIDE" if score >= Decimal("0.50") else "CLEAR"
    return [
        ("entity", entity),
        ("date", day),
        ("intent_a", sides[0]),
        ("intent_b", sides[1]),
        ("jaccard", _s(score, 2)),
        ("verdict", verdict),
    ]


def _solve_funnel_drop(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    steps = _fields(_one(pairs, "Steps"))
    _need(steps, ("view", "cart", "checkout", "pay"))
    counts = [_int(steps[key], "Steps") for key in ("view", "cart", "checkout", "pay")]
    if counts[0] <= 0 or min(counts) < 0:
        raise CardError("Steps view must be positive and later counts zero or above")
    if any(later > earlier for earlier, later in zip(counts, counts[1:])):
        raise CardError("Steps counts must never grow down the funnel")
    drops = [_q(_pct(Decimal(counts[i] - counts[i + 1]), Decimal(counts[i])), 2) for i in range(3)]
    worst = drops.index(max(drops))
    cvr = _q(_pct(Decimal(counts[3]), Decimal(counts[0])), 2)
    claim = _fields(_one(pairs, "Tie"))
    _need(claim, ("cvr",))
    verdict = "TIE" if _dec(claim["cvr"], "Tie") == cvr else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("view", str(counts[0])),
        ("pay", str(counts[3])),
        ("cvr_pct", _s(cvr, 2)),
        ("worst_drop_pct", _s(drops[worst], 2)),
        ("verdict", verdict),
    ]


def _solve_fx_capture(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    auth = _fields(_one(pairs, "Auth"))
    capture = _fields(_one(pairs, "Capture"))
    if not auth or set(auth) != set(capture):
        raise CardError("Auth and Capture must name the same currencies")
    for code in auth:
        if code.upper() not in CANON_CURRENCIES:
            raise CardError("Auth currencies must be canonical ISO codes")
        _int(auth[code], "Auth")
        _int(capture[code], "Capture")
    diffs = {code: abs(_int(auth[code], "Auth") - _int(capture[code], "Capture")) for code in auth}
    total = sum(diffs.values())
    worst = sorted(diffs.items(), key=lambda item: (-item[1], item[0]))[0][0].upper()
    verdict = "TIE" if total == 0 else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("pairs", str(len(auth))),
        ("total_diff", str(total)),
        ("worst_ccy", worst),
        ("verdict", verdict),
    ]


def _solve_save_roi(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    offers = _fields(_one(pairs, "Save offers"))
    retained = _fields(_one(pairs, "Retained"))
    if not offers or set(offers) != set(retained):
        raise CardError("Save offers and Retained must name the same accounts")
    cost = 0
    kept = 0
    for key, raw in offers.items():
        amount = _int(raw, "Save offers")
        if amount <= 0:
            raise CardError("Save offers amounts must be positive")
        if retained[key] not in {"0", "1"}:
            raise CardError("Retained flags must be 0 or 1")
        cost += amount
        if retained[key] == "1":
            kept += amount
    roi = _q(_pct(Decimal(kept * 3 - cost), Decimal(cost)), 2)
    verdict = "PAYBACK" if roi >= 0 else "LOSS"
    return [
        ("entity", entity),
        ("date", day),
        ("offers", str(len(offers))),
        ("offered_cents", str(cost)),
        ("retained_mrr_cents", str(kept)),
        ("roi_pct", _s(roi, 2)),
        ("verdict", verdict),
    ]


def _solve_lost_canon(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    reasons = _fields(_one(pairs, "Reasons"))
    if not reasons:
        raise CardError("Reasons must hold at least one reason key")
    for key, label in reasons.items():
        if key not in LOSS_REASONS or not label:
            raise CardError("Reasons must map known keys to canonical labels")
    total = 0
    bad = 0
    rows = 0
    rivals: list[str] = []
    for cells in _pipe_tokens(_one(pairs, "Opps"), 4, "Opps"):
        opp, rival, reason, arr = cells
        amount = _int(arr, "Opps")
        if amount < 0 or not opp:
            raise CardError("Opps rows need an id and a zero or above amount")
        rows += 1
        total += amount
        if reason not in reasons:
            bad += 1
        canon = re.sub(r"[-_]+", " ", rival.casefold())
        canon = SUFFIX_RE.sub("", canon).title()
        if canon:
            rivals.append(canon)
    verdict = "PASS" if bad == 0 and rivals else "QA"
    return [
        ("entity", entity),
        ("date", day),
        ("opps", str(rows)),
        ("arr_cents", str(total)),
        ("competitors", _joined(sorted(set(rivals)))),
        ("verdict", verdict),
    ]


def _solve_won_contacts(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    deals = _fields(_one(pairs, "Deals"))
    if not deals:
        raise CardError("Deals must hold at least one deal")
    for key, raw in deals.items():
        if _int(raw, "Deals") <= 0:
            raise CardError("Deals amounts must be positive")
    seen: dict[str, set[str]] = {key: set() for key in deals}
    bad_mail = 0
    for cells in _pipe_tokens(_one(pairs, "Contacts"), 3, "Contacts"):
        deal, email, role = cells
        if deal not in deals:
            raise CardError("Contacts must name a deal from Deals")
        if role in ROLE_KEYS:
            seen[deal].add(role)
        if not EMAIL_RE.match(email):
            bad_mail += 1
    missing = sum(1 for roles in seen.values() if not set(ROLE_KEYS) <= roles)
    verdict = "PASS" if missing == 0 and bad_mail == 0 else "QA"
    return [
        ("entity", entity),
        ("date", day),
        ("deals", str(len(deals))),
        ("missing_roles", str(missing)),
        ("invalid_emails", str(bad_mail)),
        ("verdict", verdict),
    ]


def _solve_closure_tags(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    tickets = _fields(_one(pairs, "Tickets"))
    tags = _fields(_one(pairs, "Fields"))
    if set(tickets) != set(tags):
        raise CardError("Tickets and Fields must name the same tickets")
    solved = 0
    missing = 0
    for key, status in tickets.items():
        if status not in {"solved", "pending"}:
            raise CardError("Tickets statuses must be solved or pending")
        if status != "solved":
            continue
        solved += 1
        cell = tags[key]
        filled = set() if cell == "-" else {part for part in cell.split(",") if part}
        if not set(CLOSURE_FIELDS) <= filled:
            missing += 1
    verdict = "COMPLETE" if missing == 0 else "QA"
    return [
        ("entity", entity),
        ("date", day),
        ("solved", str(solved)),
        ("missing", str(missing)),
        ("verdict", verdict),
    ]


def _solve_market_offer(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    offers = _fields(_one(pairs, "Market offers"))
    bookings = _fields(_one(pairs, "Bookings"))
    if not offers or set(offers) != set(bookings):
        raise CardError("Market offers and Bookings must name the same offers")
    net_total = 0
    booked_total = 0
    mismatched = 0
    for key, raw in offers.items():
        if ":" not in raw:
            raise CardError("Market offers must hold gross:bps pairs")
        gross_text, bps_text = raw.split(":", 1)
        gross = _int(gross_text, "Market offers")
        bps = _int(bps_text, "Market offers")
        if gross <= 0 or not 0 <= bps <= 10000:
            raise CardError("Market offers need a positive gross and a 0 to 10000 fee")
        net = int(_q(Decimal(gross) * Decimal(10000 - bps) / Decimal(10000), 0))
        booked = _int(bookings[key], "Bookings")
        if booked < 0:
            raise CardError("Bookings amounts must be zero or above")
        net_total += net
        booked_total += booked
        if net != booked:
            mismatched += 1
    verdict = "TIE" if mismatched == 0 else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("offers", str(len(offers))),
        ("net_cents", str(net_total)),
        ("booked_cents", str(booked_total)),
        ("mismatch", str(mismatched)),
        ("verdict", verdict),
    ]


def _solve_consent_fires(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    mode = _one(pairs, "Mode")
    if mode.casefold() != "deny-all":
        raise CardError("Mode must be deny-all for this audit")
    state = _fields(_one(pairs, "Fires"))
    if not state:
        raise CardError("Fires must hold at least one tag")
    bad = [domain for domain, consent in state.items() if consent != "none"]
    verdict = "PASS" if not bad else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("fires", str(len(state))),
        ("unauthorized", str(len(bad))),
        ("first_bad", bad[0] if bad else "NONE"),
        ("verdict", verdict),
    ]


def _solve_cod_remit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    delivered = _fields(_one(pairs, "Delivered"))
    remit = _fields(_one(pairs, "Remit"))
    if not delivered or not set(remit) <= set(delivered):
        raise CardError("Remit trackings must come from Delivered")
    delivered_total = 0
    short = 0
    missing: list[str] = []
    for tracking, raw in delivered.items():
        amount = _int(raw, "Delivered")
        if amount < 0:
            raise CardError("Delivered amounts must be zero or above")
        delivered_total += amount
        if tracking not in remit:
            missing.append(tracking)
            short += amount
            continue
        paid = _int(remit[tracking], "Remit")
        if paid < 0:
            raise CardError("Remit amounts must be zero or above")
        short += abs(amount - paid)
    verdict = "TIE" if short == 0 else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("delivered", str(len(delivered))),
        ("remitted", str(len(remit))),
        ("missing", _joined(sorted(missing))),
        ("short_cents", str(short)),
        ("verdict", verdict),
    ]


def _solve_cold_chain(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    forecast = _fields(_one(pairs, "Forecast"))
    _need(forecast, ("max", "min"))
    transit = _fields(_one(pairs, "Transit"))
    _need(transit, ("days",))
    hi = _int(forecast["max"], "Forecast")
    lo = _int(forecast["min"], "Forecast")
    days = _int(transit["days"], "Transit")
    if days <= 0:
        raise CardError("Transit days must be positive")
    if lo > hi:
        raise CardError("Forecast min cannot exceed max")
    if hi <= 25:
        tier = "AMBIENT"
    elif days <= 2:
        tier = "GEL_1"
    elif days <= 4:
        tier = "GEL_2"
    else:
        tier = "DRY_ICE"
    verdict = "OK" if hi <= 35 else "REVIEW"
    return [
        ("entity", entity),
        ("date", day),
        ("max_c", str(hi)),
        ("min_c", str(lo)),
        ("days", str(days)),
        ("tier", tier),
        ("verdict", verdict),
    ]


def _solve_stale_price(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    claims = _fields(_one(pairs, "Claims"))
    prices = _fields(_one(pairs, "Prices"))
    if not claims or not prices:
        raise CardError("Claims and Prices must hold at least one SKU")
    stale: list[str] = []
    retired: list[str] = []
    for sku, raw in claims.items():
        amount = _int(raw, "Claims")
        if amount < 0:
            raise CardError("Claims amounts must be zero or above")
        if sku not in prices:
            retired.append(sku)
            continue
        if _int(prices[sku], "Prices") != amount:
            stale.append(sku)
    verdict = "CLEAN" if not stale and not retired else "STALE"
    return [
        ("entity", entity),
        ("date", day),
        ("claims", str(len(claims))),
        ("stale", str(len(stale))),
        ("retired", _joined(sorted(retired))),
        ("verdict", verdict),
    ]


def _solve_swatch_canon(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    vendors = _fields(_one(pairs, "Vendors"))
    mirrors = _fields(_one(pairs, "Swatches"))
    if not vendors or not mirrors:
        raise CardError("Vendors and Swatches must hold at least one entry")
    bad_hex = 0
    families: set[str] = set()
    other = 0
    for name, hex_code in vendors.items():
        if not HEX_RE.match(hex_code):
            bad_hex += 1
        color = name.rsplit("-", 1)[-1]
        if color in CANON_COLORS:
            families.add(color.upper())
        else:
            other += 1
    for storefront, vendor in mirrors.items():
        if vendor not in vendors:
            raise CardError("Swatches must mirror a Vendors colorway")
        if not storefront:
            raise CardError("Swatches must name a storefront swatch")
    verdict = "PASS" if bad_hex == 0 and other == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("items", str(len(vendors))),
        ("mirrors", str(len(mirrors))),
        ("invalid_hex", str(bad_hex)),
        ("verdict", verdict),
    ]


def _solve_partner_share(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    partner = _one(pairs, "Partner")
    if not partner:
        raise CardError("Partner must name a partner")
    votes: dict[str, bool] = {}
    total = 0
    for token in _one(pairs, "Regs").split():
        if ":" not in token:
            raise CardError("Regs must hold email:true or email:false tokens")
        email, flag = token.split(":", 1)
        if not EMAIL_RE.match(email):
            raise CardError("Regs emails must be valid")
        if flag not in {"true", "false"}:
            raise CardError("Regs flags must be true or false")
        total += 1
        votes[email] = votes.get(email, False) or flag == "true"
    shared = sum(1 for flag in votes.values() if flag)
    verdict = "PASS" if shared > 0 else "EMPTY"
    return [
        ("entity", entity),
        ("date", day),
        ("regs", str(total)),
        ("optins", str(shared)),
        ("shared", str(shared)),
        ("verdict", verdict),
    ]


def _solve_accelerator(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    bookings = [_int(token, "Bookings") for token in _one(pairs, "Bookings").split()]
    if not bookings or min(bookings) <= 0:
        raise CardError("Bookings must hold positive amounts")
    brackets: list[tuple[int, int]] = []
    for token in _one(pairs, "Brackets").split():
        if "@" not in token:
            raise CardError("Brackets must hold floor@rate pairs")
        floor_text, rate_text = token.split("@", 1)
        floor = _int(floor_text, "Brackets")
        rate = _int(rate_text, "Brackets")
        if floor <= 0 or not 0 < rate <= 100:
            raise CardError("Brackets need a positive floor and a 1 to 100 rate")
        brackets.append((floor, rate))
    floors = [floor for floor, _ in brackets]
    if any(later <= earlier for earlier, later in zip(floors, floors[1:])):
        raise CardError("Brackets floors must increase")
    payout = Decimal(0)
    cumulative = 0
    for amount in bookings:
        start, end = cumulative, cumulative + amount
        for index, (floor, rate) in enumerate(brackets):
            band_start = 0 if index == 0 else brackets[index - 1][0]
            overlap = min(end, floor) - max(start, band_start)
            if overlap > 0:
                payout += Decimal(overlap) * Decimal(rate) / Decimal(100)
        cumulative = end
    effective = _q(_pct(payout, Decimal(cumulative)), 2)
    verdict = "OK" if payout > 0 else "ZERO"
    return [
        ("entity", entity),
        ("date", day),
        ("cumulative_cents", str(cumulative)),
        ("payout_cents", _cents(payout)),
        ("effective_pct", _s(effective, 2)),
        ("verdict", verdict),
    ]


def _solve_cash_commission(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    won = _fields(_one(pairs, "Won"))
    receipts = _fields(_one(pairs, "Receipts"))
    if not won or not set(receipts) <= set(won):
        raise CardError("Receipts deals must come from Won")
    won_total = 0
    released = 0
    held = 0
    for deal, raw in won.items():
        amount = _int(raw, "Won")
        if amount <= 0:
            raise CardError("Won amounts must be positive")
        won_total += amount
        paid = _int(receipts.get(deal, "0"), "Receipts")
        if paid < 0:
            raise CardError("Receipts amounts must be zero or above")
        if paid >= amount:
            released += int(_q(Decimal(amount) * Decimal(5) / Decimal(100), 0))
        else:
            held += 1
    verdict = "RELEASE" if held == 0 else "HOLD"
    return [
        ("entity", entity),
        ("date", day),
        ("won_cents", str(won_total)),
        ("released_cents", str(released)),
        ("held", str(held)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-channel-conflict-ts-audit": _solve_channel_conflict,
    "cx-channel-gross-net-waterfall": _solve_gross_net,
    "cx-chargeback-evidence-audit": _solve_chargeback_packet,
    "cx-chat-session-stitch-audit": _solve_chat_stitch,
    "cx-chatbot-utterance-collision": _solve_phrase_collision,
    "cx-checkout-funnel-drop-tie": _solve_funnel_drop,
    "cx-checkout-fx-capture-tie": _solve_fx_capture,
    "cx-churn-save-roi-ledger": _solve_save_roi,
    "cx-closed-lost-competitor-qa": _solve_lost_canon,
    "cx-closed-won-contact-role-qa": _solve_won_contacts,
    "cx-closure-tag-completeness": _solve_closure_tags,
    "cx-cloud-mkt-private-offer-tie": _solve_market_offer,
    "cx-cmp-consent-tag-compliance": _solve_consent_fires,
    "cx-cod-courier-remit-tieout": _solve_cod_remit,
    "cx-cold-chain-pack-rule-calc": _solve_cold_chain,
    "cx-collateral-stale-price-audit": _solve_stale_price,
    "cx-color-swatch-canon-map": _solve_swatch_canon,
    "cx-comarket-lead-split-parity": _solve_partner_share,
    "cx-comm-accelerator-tier-math": _solve_accelerator,
    "cx-comm-cash-collected-tie": _solve_cash_commission,
}
# ==== shared core end ====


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
    return json.dumps({"task_id": task_id, "lines": lines}, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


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
