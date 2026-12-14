#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-channel-conflict-ts-audit skill.

Layer 1 (runtime) reads only the brief and the candidate card, verifies that the
brief task_id matches its key signature, that the candidate copies the brief
task_id and every answer row verbatim, and grounds every echoed entity and date
in the brief text. It prints rule-only FIX lines and never names an expected
value. Layer 2 (grade) runs Layer 1, requires the candidate task_id to match the
expected card and dispatches on task_id to twenty task-specific graders.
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

TOP_KEYS = {"task_id", "lines"}

GRADE_FIELDS = {
    "cx-channel-conflict-ts-audit": ("entity", "date", "partner_date", "ae_date", "first_touch", "gap_days", "owner", "verdict"),
    "cx-channel-gross-net-waterfall": ("entity", "date", "gross_cents", "net_cents", "net_pct", "verdict"),
    "cx-chargeback-evidence-audit": ("entity", "date", "reason", "required", "missing", "verdict"),
    "cx-chat-session-stitch-audit": ("entity", "date", "tokens", "multi", "max_gap_min", "verdict"),
    "cx-chatbot-utterance-collision": ("entity", "date", "intent_a", "intent_b", "jaccard", "verdict"),
    "cx-checkout-funnel-drop-tie": ("entity", "date", "view", "pay", "cvr_pct", "worst_drop_pct", "verdict"),
    "cx-checkout-fx-capture-tie": ("entity", "date", "pairs", "total_diff", "worst_ccy", "verdict"),
    "cx-churn-save-roi-ledger": ("entity", "date", "offers", "offered_cents", "retained_mrr_cents", "roi_pct", "verdict"),
    "cx-closed-lost-competitor-qa": ("entity", "date", "opps", "arr_cents", "competitors", "verdict"),
    "cx-closed-won-contact-role-qa": ("entity", "date", "deals", "missing_roles", "invalid_emails", "verdict"),
    "cx-closure-tag-completeness": ("entity", "date", "solved", "missing", "verdict"),
    "cx-cloud-mkt-private-offer-tie": ("entity", "date", "offers", "net_cents", "booked_cents", "mismatch", "verdict"),
    "cx-cmp-consent-tag-compliance": ("entity", "date", "fires", "unauthorized", "first_bad", "verdict"),
    "cx-cod-courier-remit-tieout": ("entity", "date", "delivered", "remitted", "missing", "short_cents", "verdict"),
    "cx-cold-chain-pack-rule-calc": ("entity", "date", "max_c", "min_c", "days", "tier", "verdict"),
    "cx-collateral-stale-price-audit": ("entity", "date", "claims", "stale", "retired", "verdict"),
    "cx-color-swatch-canon-map": ("entity", "date", "items", "mirrors", "invalid_hex", "verdict"),
    "cx-comarket-lead-split-parity": ("entity", "date", "regs", "optins", "shared", "verdict"),
    "cx-comm-accelerator-tier-math": ("entity", "date", "cumulative_cents", "payout_cents", "effective_pct", "verdict"),
    "cx-comm-cash-collected-tie": ("entity", "date", "won_cents", "released_cents", "held", "verdict"),
}

ECHO = {task: ("entity", "date") for task in TASK_IDS}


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
        return None, ["FIX: Output must have exactly two keys: task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    raw_lines = data["lines"]
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 10:
        return None, ["FIX: lines must be an array of 2 to 10 strings."]
    try:
        pairs = _parse_lines(raw_lines)
    except CardError as exc:
        return None, [f"FIX: {exc}"]
    return _Card(task_id, pairs, "\n".join(raw_lines)), []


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


def _same(want: str, got: str) -> bool:
    return want == got


def _diff_rows(want: list[tuple[str, str]], got: _Card) -> list[str]:
    fixes: list[str] = []
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif not _same(value, got_value):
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
        return ["FIX: task_id must equal the brief task_id."]
    got = _signature_of(card.pairs)
    if got != _required_signature(source.task_id):
        for other in TASK_IDS:
            if other != source.task_id and got == _required_signature(other):
                return [f"FIX: copied lines match {other} keys, set task_id to {other}"]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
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
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def _diff_fields(got: _Card, exp: dict[str, str]) -> list[str]:
    fields = GRADE_FIELDS.get(got.task_id, ())
    fixes: list[str] = []
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and not _same(exp[label], got_value):
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _tokens(value: str | None) -> list[str]:
    if value is None or value.strip().upper() == "NONE":
        return []
    return value.split()


def _grade_conflict(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    gap = _int_value(got, "gap_days")
    if gap is None or gap < 0:
        return ["FAIL: gap_days must be a zero or above day count."]
    if _value(got, "first_touch") not in {"PARTNER", "AE", "SAME"}:
        return ["FAIL: first_touch must name the earlier party."]
    try:
        partner = _date(_value(got, "partner_date") or "", "partner_date")
        meeting = _date(_value(got, "ae_date") or "", "ae_date")
    except CardError:
        return ["FAIL: the two touch dates must be ISO dates."]
    if abs((meeting - partner).days) != gap:
        return ["FAIL: gap_days must equal the distance between the two touch dates."]
    return []


def _grade_waterfall(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    gross, net = _int_value(got, "gross_cents"), _int_value(got, "net_cents")
    pct = _dec_value(got, "net_pct")
    if None in (gross, net) or pct is None or gross <= 0:
        return ["FAIL: the waterfall needs a positive gross and a net amount."]
    if not 0 <= net <= gross or not Decimal(0) <= pct <= Decimal(100):
        return ["FAIL: the net amount and net percent must stay inside the gross."]
    return []


def _grade_chargeback(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    reason = _value(got, "reason") or ""
    if reason not in CHARGEBACK_REQUIRED:
        return ["FAIL: reason must be a supported chargeback code."]
    required = _tokens(_value(got, "required"))
    missing = _tokens(_value(got, "missing"))
    if tuple(required) != CHARGEBACK_REQUIRED[reason]:
        return ["FAIL: the required fields must match the reason code."]
    if any(field not in required for field in missing):
        return ["FAIL: a missing field must be one of the required fields."]
    if (not missing) != (_value(got, "verdict") == "SEND"):
        return ["FAIL: the packet verdict must send exactly when no field is missing."]
    return []


def _grade_stitch(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tokens, multi = _int_value(got, "tokens"), _int_value(got, "multi")
    gap = _int_value(got, "max_gap_min")
    if None in (tokens, multi, gap) or tokens <= 0 or not 0 <= multi <= tokens or gap < 0:
        return ["FAIL: session counts and the gap must stay inside the log."]
    return []


def _grade_collision(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    score = _dec_value(got, "jaccard")
    if score is None or not Decimal(0) <= score <= Decimal(1):
        return ["FAIL: the jaccard score must fall between zero and one."]
    if (_value(got, "intent_a") or "").casefold() == (_value(got, "intent_b") or "").casefold():
        return ["FAIL: the two intents must be different."]
    if (score >= Decimal("0.50")) != (_value(got, "verdict") == "COLLIDE"):
        return ["FAIL: the collision verdict must follow the jaccard threshold."]
    return []


def _grade_funnel(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    view, pay = _int_value(got, "view"), _int_value(got, "pay")
    cvr, worst = _dec_value(got, "cvr_pct"), _dec_value(got, "worst_drop_pct")
    if None in (view, pay) or cvr is None or worst is None or view <= 0:
        return ["FAIL: the funnel needs a positive view count and a pay count."]
    if not 0 <= pay <= view or not Decimal(0) <= cvr <= Decimal(100) or not Decimal(0) <= worst <= Decimal(100):
        return ["FAIL: pay, cvr and the worst drop must stay inside the funnel."]
    return []


def _grade_fx(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    pairs, total = _int_value(got, "pairs"), _int_value(got, "total_diff")
    if None in (pairs, total) or pairs <= 0 or total < 0:
        return ["FAIL: the capture tie needs at least one currency and a zero or above diff."]
    if (_value(got, "worst_ccy") or "") not in CANON_CURRENCIES:
        return ["FAIL: worst_ccy must be a canonical ISO code."]
    return []


def _grade_roi(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    offers, offered = _int_value(got, "offers"), _int_value(got, "offered_cents")
    kept, roi = _int_value(got, "retained_mrr_cents"), _dec_value(got, "roi_pct")
    if None in (offers, offered, kept) or roi is None or offers <= 0 or offered <= 0:
        return ["FAIL: the save ledger needs a positive offer cost."]
    if not 0 <= kept <= offered:
        return ["FAIL: retained MRR cannot exceed the offered discount."]
    if (roi >= 0) != (_value(got, "verdict") == "PAYBACK"):
        return ["FAIL: the roi verdict must follow the payback sign."]
    return []


def _grade_lost(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    opps, arr = _int_value(got, "opps"), _int_value(got, "arr_cents")
    if None in (opps, arr) or opps <= 0 or arr < 0:
        return ["FAIL: the loss audit needs at least one opportunity and a zero or above ARR."]
    if _value(got, "verdict") == "PASS" and not _tokens(_value(got, "competitors")):
        return ["FAIL: a passing loss audit must name a competitor."]
    return []


def _grade_contacts(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    deals = _int_value(got, "deals")
    missing, bad = _int_value(got, "missing_roles"), _int_value(got, "invalid_emails")
    if None in (deals, missing, bad) or deals <= 0 or missing < 0 or bad < 0:
        return ["FAIL: the contact audit needs deals and non-negative counts."]
    if missing > deals:
        return ["FAIL: missing roles cannot exceed the deal count."]
    if (missing == 0 and bad == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the contact verdict must pass exactly when every deal is complete."]
    return []


def _grade_closure(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    solved, missing = _int_value(got, "solved"), _int_value(got, "missing")
    if None in (solved, missing) or solved < 0 or missing < 0:
        return ["FAIL: the closure audit needs zero or above ticket counts."]
    if missing > solved:
        return ["FAIL: missing closure tags cannot exceed the solved tickets."]
    if (missing == 0) != (_value(got, "verdict") == "COMPLETE"):
        return ["FAIL: the closure verdict must be complete exactly when nothing is missing."]
    return []


def _grade_market(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    offers, net = _int_value(got, "offers"), _int_value(got, "net_cents")
    booked, mismatch = _int_value(got, "booked_cents"), _int_value(got, "mismatch")
    if None in (offers, net, booked, mismatch) or offers <= 0 or net < 0 or booked < 0 or mismatch < 0:
        return ["FAIL: the marketplace tie needs offers and zero or above cents."]
    if mismatch > offers:
        return ["FAIL: mismatches cannot exceed the offer count."]
    if (mismatch == 0) != (_value(got, "verdict") == "TIE"):
        return ["FAIL: the booking verdict must tie exactly when nothing mismatches."]
    return []


def _grade_consent(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    fires, bad = _int_value(got, "fires"), _int_value(got, "unauthorized")
    if None in (fires, bad) or fires <= 0 or bad < 0:
        return ["FAIL: the consent audit needs tag fires and a non-negative count."]
    if bad > fires:
        return ["FAIL: unauthorized fires cannot exceed the total fires."]
    if (bad == 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the consent verdict must pass exactly when no fire is unauthorized."]
    if (bad == 0) != ((_value(got, "first_bad") or "").upper() == "NONE"):
        return ["FAIL: first_bad must be NONE exactly when no fire is unauthorized."]
    return []


def _grade_cod(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    delivered, remitted = _int_value(got, "delivered"), _int_value(got, "remitted")
    short = _int_value(got, "short_cents")
    if None in (delivered, remitted, short):
        return ["FAIL: the COD tie needs whole-number counts and cents."]
    if not 0 <= remitted <= delivered or short < 0:
        return ["FAIL: the remittance counts and shortfall cannot run backwards."]
    if len(_tokens(_value(got, "missing"))) > delivered - remitted:
        return ["FAIL: the missing trackings cannot exceed the unremitted deliveries."]
    if (short == 0) != (_value(got, "verdict") == "TIE"):
        return ["FAIL: the COD verdict must tie exactly when the shortfall is zero."]
    return []


def _grade_cold_chain(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    hi, lo = _int_value(got, "max_c"), _int_value(got, "min_c")
    days = _int_value(got, "days")
    if None in (hi, lo, days) or days <= 0 or lo > hi:
        return ["FAIL: the cold chain needs a valid forecast range and positive transit days."]
    if _value(got, "tier") not in {"AMBIENT", "GEL_1", "GEL_2", "DRY_ICE"}:
        return ["FAIL: the coolant tier must be one of the four ruled tiers."]
    return []


def _grade_stale(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claims, stale = _int_value(got, "claims"), _int_value(got, "stale")
    if None in (claims, stale) or claims <= 0 or stale < 0:
        return ["FAIL: the price audit needs claimed SKUs and a non-negative stale count."]
    if stale > claims:
        return ["FAIL: stale claims cannot exceed the claimed SKUs."]
    retired = _tokens(_value(got, "retired"))
    if (stale == 0 and not retired) != (_value(got, "verdict") == "CLEAN"):
        return ["FAIL: the price verdict must be clean exactly when no claim is stale."]
    return []


def _grade_swatch(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    items, mirrors = _int_value(got, "items"), _int_value(got, "mirrors")
    bad = _int_value(got, "invalid_hex")
    if None in (items, mirrors, bad) or items <= 0 or mirrors <= 0 or bad < 0:
        return ["FAIL: the swatch table needs colorways and a non-negative bad hex count."]
    if bad > items:
        return ["FAIL: invalid hex counts cannot exceed the colorways."]
    if (_value(got, "verdict") == "PASS") and bad != 0:
        return ["FAIL: a passing swatch audit needs every hex to be valid."]
    return []


def _grade_share(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    regs, optins = _int_value(got, "regs"), _int_value(got, "optins")
    shared = _int_value(got, "shared")
    if None in (regs, optins, shared) or regs <= 0 or optins < 0 or shared < 0:
        return ["FAIL: the partner share needs registrations and non-negative counts."]
    if optins > regs or shared != optins:
        return ["FAIL: opt-ins cannot exceed registrations and shared must equal opt-ins."]
    if (optins > 0) != (_value(got, "verdict") == "PASS"):
        return ["FAIL: the share verdict must pass exactly when an opt-in exists."]
    return []


def _grade_accelerator(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    cumulative, payout = _int_value(got, "cumulative_cents"), _int_value(got, "payout_cents")
    effective = _dec_value(got, "effective_pct")
    if None in (cumulative, payout) or effective is None or cumulative <= 0 or payout < 0:
        return ["FAIL: the accelerator needs positive bookings and a non-negative payout."]
    if payout > cumulative:
        return ["FAIL: the payout cannot exceed the booked amount."]
    if not Decimal(0) <= effective <= Decimal(100):
        return ["FAIL: the effective rate must fall between zero and one hundred."]
    return []


def _grade_cash(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    won, released = _int_value(got, "won_cents"), _int_value(got, "released_cents")
    held = _int_value(got, "held")
    if None in (won, released, held) or won <= 0 or released < 0 or held < 0:
        return ["FAIL: the commission release needs won bookings and non-negative cents."]
    if released > won:
        return ["FAIL: released commission cannot exceed the won bookings."]
    if (held == 0) != (_value(got, "verdict") == "RELEASE"):
        return ["FAIL: the release verdict must release exactly when nothing is held."]
    return []


GRADERS = {
    "cx-channel-conflict-ts-audit": _grade_conflict,
    "cx-channel-gross-net-waterfall": _grade_waterfall,
    "cx-chargeback-evidence-audit": _grade_chargeback,
    "cx-chat-session-stitch-audit": _grade_stitch,
    "cx-chatbot-utterance-collision": _grade_collision,
    "cx-checkout-funnel-drop-tie": _grade_funnel,
    "cx-checkout-fx-capture-tie": _grade_fx,
    "cx-churn-save-roi-ledger": _grade_roi,
    "cx-closed-lost-competitor-qa": _grade_lost,
    "cx-closed-won-contact-role-qa": _grade_contacts,
    "cx-closure-tag-completeness": _grade_closure,
    "cx-cloud-mkt-private-offer-tie": _grade_market,
    "cx-cmp-consent-tag-compliance": _grade_consent,
    "cx-cod-courier-remit-tieout": _grade_cod,
    "cx-cold-chain-pack-rule-calc": _grade_cold_chain,
    "cx-collateral-stale-price-audit": _grade_stale,
    "cx-color-swatch-canon-map": _grade_swatch,
    "cx-comarket-lead-split-parity": _grade_share,
    "cx-comm-accelerator-tier-math": _grade_accelerator,
    "cx-comm-cash-collected-tie": _grade_cash,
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
