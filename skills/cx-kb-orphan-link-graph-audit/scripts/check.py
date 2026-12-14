#!/usr/bin/env python3
"""Deterministic two-layer checker for the cx-kb-orphan-link-graph-audit skill.

Layer 1 (runtime) reads only the brief and the candidate card, verifies that
the brief task_id matches its key signature, that the candidate copies every
answer row verbatim, and grounds every echoed entity, date and record id in
the brief text. It prints rule-only FIX lines and never names an expected
value. Layer 2 (grade) runs Layer 1, requires the candidate task_id to match
the expected card and dispatches on task_id to twenty task-specific graders.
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
    "cx-kb-orphan-link-graph-audit",
    "cx-kb-readability-step-lint",
    "cx-kb-zero-hit-gap-backlog",
    "cx-keyword-parent-topic-rollup",
    "cx-kit-max-buildable-qty-calc",
    "cx-kyc-kyb-doc-expiry-triage",
    "cx-late-fee-waiver-policy",
    "cx-late-renewal-backdate-tie",
    "cx-lead-acct-funnel-leak-tie",
    "cx-lead-magnet-utm-parity",
    "cx-lead-to-account-match",
    "cx-legal-gdpr-escalate-flag",
    "cx-legal-redline-route-matrix",
    "cx-li-audience-overlap-check",
    "cx-license-underuse-60d-alert",
    "cx-lifecycle-quiet-hours-qa",
    "cx-link-in-bio-utm-audit",
    "cx-lithium-un3481-label-qa",
    "cx-local-nap-citation-audit",
    "cx-lost-transit-claim-gate",
)

REQUIRED = {
    "cx-kb-orphan-link-graph-audit": ("Entity", "Graph", "Edges"),
    "cx-kb-readability-step-lint": ("Entity", "Text", "Steps"),
    "cx-kb-zero-hit-gap-backlog": ("Entity", "Search", "Queries"),
    "cx-keyword-parent-topic-rollup": ("Entity", "Serp", "Keywords"),
    "cx-kit-max-buildable-qty-calc": ("Entity", "Kit", "Bom"),
    "cx-kyc-kyb-doc-expiry-triage": ("Entity", "Docs", "Names"),
    "cx-late-fee-waiver-policy": ("Entity", "Invoice", "History"),
    "cx-late-renewal-backdate-tie": ("Entity", "Term", "Renewal"),
    "cx-lead-acct-funnel-leak-tie": ("Entity", "Funnel", "Rows"),
    "cx-lead-magnet-utm-parity": ("Entity", "Campaign", "Links"),
    "cx-lead-to-account-match": ("Entity", "Aliases", "Leads"),
    "cx-legal-gdpr-escalate-flag": ("Entity", "Policy", "Tickets"),
    "cx-legal-redline-route-matrix": ("Entity", "Playbook", "Redlines"),
    "cx-li-audience-overlap-check": ("Entity", "Caps", "Targets"),
    "cx-license-underuse-60d-alert": ("Entity", "Window", "Seats"),
    "cx-lifecycle-quiet-hours-qa": ("Entity", "Rules", "Sends"),
    "cx-link-in-bio-utm-audit": ("Entity", "Promo", "Buttons"),
    "cx-lithium-un3481-label-qa": ("Entity", "Pack", "Items"),
    "cx-local-nap-citation-audit": ("Entity", "NAP", "Cites"),
    "cx-lost-transit-claim-gate": ("Entity", "Policy", "Ship"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^(?:[-*" + "\u2022" + r"][ ]+)+")
SKIP_LABELS = {"task", "task id", "task_id"}
SUFFIX_RE = re.compile(r"\b(?:inc|llc|ltd|corp|co|plc)\b")
STREET_MAP = {"street": "st", "suite": "ste", "avenue": "ave", "road": "rd", "drive": "dr"}

STOPWORDS = {"a", "an", "and", "for", "how", "i", "in", "is", "my", "of", "on", "the", "to"}
DELETE_TERMS = ("erasure", "delete", "gdpr", "forget")
LEGAL_TERMS = ("subpoena", "attorney", "ccpa", "litigation", "court")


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


def _kv(text: str) -> dict[str, str]:
    parts = [part.strip() for part in text.split(";") if part.strip()]
    if len(parts) <= 1:
        parts = text.split()
    out: dict[str, str] = {}
    for part in parts:
        if "=" not in part:
            raise CardError("a row must hold key=value pairs")
        key, value = part.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if not key or not value:
            raise CardError("a row must hold key=value pairs")
        if key in out:
            raise CardError("a row repeats a field")
        out[key] = value
    if not out:
        raise CardError("a row must hold key=value pairs")
    return out


def _need(fields: dict[str, str], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _rows(text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in text.split(";"):
        row = row.strip()
        if not row:
            continue
        rows.append([cell.strip() for cell in row.split("|")])
    if not rows:
        raise CardError("a records line must hold at least one row")
    return rows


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
            raise CardError(f"set task_id to {other} (copied lines match {other} keys)")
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


def _csv(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _query_params(url: str) -> dict[str, str]:
    if "?" not in url:
        return {}
    params: dict[str, str] = {}
    for part in url.split("?", 1)[1].split("&"):
        if "=" in part:
            key, value = part.split("=", 1)
            if key and key not in params:
                params[key] = value
    return params


def _is_https(url: str) -> bool:
    if not url.startswith("https://"):
        return False
    rest = url[len("https://"):]
    return bool(rest) and rest[0] not in "/?"


TZ_OFFSETS = {
    "UTC": 0,
    "Etc/UTC": 0,
    "America/New_York": -5,
    "America/Chicago": -6,
    "America/Denver": -7,
    "America/Los_Angeles": -8,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "Asia/Tokyo": 9,
    "Asia/Kolkata": 5.5,
}


def _timezone_offset(name: str) -> datetime.timedelta:
    if name in TZ_OFFSETS:
        return datetime.timedelta(hours=TZ_OFFSETS[name])
    match = re.fullmatch(r"([+-])([0-9]{2}):([0-9]{2})", name)
    if match is not None:
        hours = int(match.group(2))
        minutes = int(match.group(3))
        if hours <= 14 and minutes < 60:
            offset = datetime.timedelta(hours=hours, minutes=minutes)
            return -offset if match.group(1) == "-" else offset
    raise CardError("the timezone must be UTC or a known fixed offset")


def _solve_kb_orphan(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    graph = _kv(_one(pairs, "Graph"))
    _need(graph, ("published", "roots"))
    published = _int(graph["published"], "Graph")
    if published <= 0:
        raise CardError("Graph published must be positive")
    roots = _csv(graph["roots"])
    if not roots:
        raise CardError("Graph roots must name index pages")
    articles = [f"a{index}" for index in range(1, published + 1)]
    article_set = set(articles)
    adjacency: dict[str, list[str]] = {}
    redirects: set[str] = set()
    for cells in _rows(_one(pairs, "Edges")):
        if len(cells) != 2:
            raise CardError("Edges rows must hold source|targets")
        source = cells[0].strip()
        if not source:
            raise CardError("Edges rows must name a source")
        names = _csv(cells[1])
        if not names:
            raise CardError("Edges rows must name targets")
        adjacency.setdefault(source, []).extend(names)
        for node in [source, *names]:
            if re.fullmatch(r"r[0-9]+", node):
                redirects.add(node)
    seen: set[str] = set()
    stack = list(roots)
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        stack.extend(adjacency.get(node, []))
    reachable = [name for name in articles if name in seen]
    orphans = [name for name in articles if name not in seen]
    dead = sorted({target for targets in adjacency.values() for target in targets
                   if target not in article_set and not re.fullmatch(r"r[0-9]+", target)})
    loops = 0
    state: dict[str, int] = {}
    for start in sorted(redirects):
        if state.get(start) == 2:
            continue
        stack = [(start, iter(adjacency.get(start, [])))]
        state[start] = 1
        while stack:
            node, kids = stack[-1]
            nxt = next(kids, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
                continue
            if nxt not in redirects:
                continue
            if state.get(nxt) == 1:
                loops += 1
            elif state.get(nxt, 0) == 0:
                state[nxt] = 1
                stack.append((nxt, iter(adjacency.get(nxt, []))))
    verdict = "PASS" if not orphans and not dead and loops == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("published", str(published)),
        ("reachable", str(len(reachable))),
        ("orphans", _joined(orphans)),
        ("dead", _joined(dead)),
        ("loops", str(loops)),
        ("verdict", verdict),
    ]


def _solve_readability(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    text = _kv(_one(pairs, "Text"))
    _need(text, ("words", "sentences", "syllables"))
    words = _int(text["words"], "Text")
    sentences = _int(text["sentences"], "Text")
    syllables = _int(text["syllables"], "Text")
    if min(words, sentences, syllables) <= 0:
        raise CardError("Text counts must be positive")
    grade = Decimal("0.39") * Decimal(words) / Decimal(sentences)
    grade += Decimal("11.8") * Decimal(syllables) / Decimal(words) - Decimal("15.59")
    steps: list[int] = []
    for cells in _rows(_one(pairs, "Steps")):
        if not cells or not cells[0].isdigit():
            raise CardError("Steps rows must start with a number")
        steps.append(int(cells[0]))
    if not steps:
        raise CardError("Steps must hold at least one step")
    missing = next((number for number in range(1, max(steps) + 1) if number not in steps), None)
    verdict = "PASS" if grade <= Decimal("9.0") and missing is None else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("words", str(words)),
        ("sentences", str(sentences)),
        ("syllables", str(syllables)),
        ("grade", _s(grade, 2)),
        ("seq_ok", "NONE" if missing is None else str(missing)),
        ("verdict", verdict),
    ]


def _solve_zero_hit(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    search = _kv(_one(pairs, "Search"))
    _need(search, ("threshold",))
    threshold = _int(search["threshold"], "Search")
    groups: dict[str, int] = {}
    for cells in _rows(_one(pairs, "Queries")):
        if len(cells) != 2:
            raise CardError("Queries rows must hold query|volume")
        units = [word for word in re.findall(r"[a-z0-9]+", cells[0].lower()) if word not in STOPWORDS]
        stems = []
        for word in units:
            if len(word) > 3 and word.endswith("s"):
                word = word[:-1]
            stems.append(word)
        if not stems:
            raise CardError("Queries rows must hold a topic word")
        stem = " ".join(sorted(set(stems)))
        groups[stem] = groups.get(stem, 0) + _int(cells[1], "Queries")
    gaps = sorted(stem for stem, volume in groups.items() if volume >= threshold)
    top = max(groups.items(), key=lambda item: (item[1], item[0]))[0]
    return [
        ("entity", entity),
        ("date", day),
        ("groups", str(len(groups))),
        ("gaps", str(len(gaps))),
        ("top", top),
        ("top_vol", str(groups[top])),
        ("verdict", "GAP" if gaps else "OK"),
    ]


def _solve_keyword_rollup(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    serp = _kv(_one(pairs, "Serp"))
    _need(serp, ("threshold",))
    threshold = _dec(serp["threshold"], "Serp")
    rows = _rows(_one(pairs, "Keywords"))
    if len(rows) < 2:
        raise CardError("Keywords needs at least two rows")
    words: list[str] = []
    volumes: list[int] = []
    urls: list[set[str]] = []
    for cells in rows:
        if len(cells) != 3:
            raise CardError("Keywords rows must hold keyword|volume|urls")
        words.append(cells[0])
        volumes.append(_int(cells[1], "Keywords"))
        urls.append(set(_csv(cells[2])))
    parent = list(range(len(rows)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    best_overlap = Decimal(0)
    for left in range(len(rows)):
        for right in range(left + 1, len(rows)):
            union = urls[left] | urls[right]
            if not union:
                continue
            overlap = _pct(Decimal(len(urls[left] & urls[right])), Decimal(len(union)))
            if overlap >= threshold:
                best_overlap = max(best_overlap, overlap)
                parent[find(right)] = find(left)
    clusters: dict[int, list[int]] = {}
    for index in range(len(rows)):
        clusters.setdefault(find(index), []).append(index)
    totals = {root: sum(volumes[index] for index in members) for root, members in clusters.items()}
    top_root = max(totals.items(), key=lambda item: (item[1], min(words[index] for index in clusters[item[0]])))[0]
    top_words = [words[index] for index in clusters[top_root]]
    top_parent = min(top_words, key=lambda word: (-volumes[words.index(word)], word))
    return [
        ("entity", entity),
        ("date", day),
        ("keywords", str(len(rows))),
        ("clusters", str(len(clusters))),
        ("top_vol", str(totals[top_root])),
        ("parent", top_parent),
        ("overlap", _s(best_overlap, 2)),
        ("verdict", "PASS" if len(clusters) < len(rows) else "SINGLE"),
    ]


def _solve_kit_qty(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    kit = _kv(_one(pairs, "Kit"))
    _need(kit, ("demand", "components"))
    demand = _int(kit["demand"], "Kit")
    components = _int(kit["components"], "Kit")
    rows = _rows(_one(pairs, "Bom"))
    if len(rows) != components:
        raise CardError("Bom row count must equal Kit components")
    units: list[tuple[str, int]] = []
    for cells in rows:
        if len(cells) != 3:
            raise CardError("Bom rows must hold sku|qty|stock")
        qty = _int(cells[1], "Bom")
        stock = _int(cells[2], "Bom")
        if qty <= 0 or stock < 0:
            raise CardError("Bom qty must be positive and stock zero or above")
        units.append((cells[0], stock // qty))
    kits = min(count for _, count in units)
    bottleneck = sorted(sku for sku, count in units if count == kits)
    return [
        ("entity", entity),
        ("date", day),
        ("components", str(components)),
        ("kits", str(kits)),
        ("bottleneck", _joined(bottleneck)),
        ("demand_met", "YES" if kits >= demand else "NO"),
        ("shortfall", str(max(0, demand - kits))),
        ("verdict", "PASS" if kits >= demand else "SHORT"),
    ]


def _solve_kyc_expiry(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    docs = _kv(_one(pairs, "Docs"))
    _need(docs, ("as_of", "id_exp", "inc_exp"))
    as_of = _date(docs["as_of"], "Docs")
    id_exp = _date(docs["id_exp"], "Docs")
    inc_exp = _date(docs["inc_exp"], "Docs")
    names = _kv(_one(pairs, "Names"))
    _need(names, ("legal", "acct", "id"))

    def canon(text: str) -> str:
        text = SUFFIX_RE.sub(" ", text.casefold())
        return " ".join(re.findall(r"[a-z0-9]+", text))

    name_match = "YES" if canon(names["legal"]) == canon(names["acct"]) == canon(names["id"]) else "NO"
    id_status = "VALID" if id_exp >= as_of else "EXPIRED"
    inc_status = "VALID" if inc_exp >= as_of else "EXPIRED"
    verdict = "PASS" if id_status == inc_status == "VALID" and name_match == "YES" else "FAIL"
    return [
        ("entity", entity),
        ("date", day),
        ("id_status", id_status),
        ("inc_status", inc_status),
        ("name_match", name_match),
        ("verdict", verdict),
    ]


def _solve_late_fee(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day_text = _entity_date(pairs)
    day = _date(day_text, "Date")
    invoice = _kv(_one(pairs, "Invoice"))
    _need(invoice, ("amount", "fee", "paid"))
    amount = _int(invoice["amount"], "Invoice")
    fee = _int(invoice["fee"], "Invoice")
    paid = _int(invoice["paid"], "Invoice")
    if min(amount, fee, paid) < 0:
        raise CardError("Invoice values must be zero or above")
    cutoff = day - datetime.timedelta(days=365)
    prior = 0
    for cells in _rows(_one(pairs, "History")):
        if len(cells) != 3:
            raise CardError("History rows must hold date|kind|amount")
        when = _date(cells[0], "History")
        if cells[1].casefold() == "waiver" and cutoff <= when <= day:
            prior += 1
    due = amount - paid
    within = "YES" if prior else "NO"
    if prior:
        decision = "DENY"
    elif due > 0:
        decision = "REVIEW"
    else:
        decision = "APPROVE"
    return [
        ("entity", entity),
        ("date", day_text),
        ("amount_cents", str(amount)),
        ("fee_cents", str(fee)),
        ("paid_cents", str(paid)),
        ("prior_waivers", str(prior)),
        ("within_12mo", within),
        ("decision", decision),
        ("verdict", decision),
    ]


def _solve_renewal_backdate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    term = _kv(_one(pairs, "Term"))
    _need(term, ("arr", "prior_end", "signed"))
    arr = _int(term["arr"], "Term")
    prior_end = _date(term["prior_end"], "Term")
    signed = _date(term["signed"], "Term")
    renew = _kv(_one(pairs, "Renewal"))
    _need(renew, ("start", "end", "arr"))
    start = _date(renew["start"], "Renewal")
    end = _date(renew["end"], "Renewal")
    new_arr = _int(renew["arr"], "Renewal")
    if arr < 0 or new_arr < 0:
        raise CardError("Term arr must be zero or above")
    gap = (signed - prior_end).days
    if gap < 0:
        raise CardError("Renewal signature cannot precede the prior term end")
    backdate = prior_end + datetime.timedelta(days=1)
    churn_days = max(0, (start - backdate).days)
    tie = "TIE" if new_arr == arr and end > start and start <= signed else "DELTA"
    return [
        ("entity", entity),
        ("date", day),
        ("gap_days", str(gap)),
        ("backdate_start", backdate.isoformat()),
        ("churn_days", str(churn_days)),
        ("arr_cents", str(new_arr * 100)),
        ("verdict", tie),
    ]


def _solve_funnel_leak(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    funnel = _kv(_one(pairs, "Funnel"))
    _need(funnel, ("leads", "mql", "sal", "sql", "won"))
    expected = {key: _int(funnel[key], "Funnel") for key in ("leads", "mql", "sal", "sql", "won")}
    totals = {"leads": 0, "mql": 0, "sal": 0, "sql": 0, "won": 0}
    for cells in _rows(_one(pairs, "Rows")):
        if len(cells) != 6:
            raise CardError("Rows must hold channel|leads|mql|sal|sql|won")
        for key, value in zip(("leads", "mql", "sal", "sql", "won"), cells[1:]):
            totals[key] += _int(value, "Rows")
    if totals != expected:
        raise CardError("Funnel totals must equal the Rows sums")
    counts = [totals["leads"], totals["mql"], totals["sal"], totals["sql"], totals["won"]]
    if any(counts[index] < counts[index + 1] for index in range(len(counts) - 1)):
        raise CardError("Funnel counts must not increase down the stage chain")
    if counts[0] <= 0:
        raise CardError("Funnel leads must be positive")
    ratios = [
        ("MQL", Decimal(counts[1]) / Decimal(counts[0])),
        ("SAL", Decimal(counts[2]) / Decimal(counts[1]) if counts[1] else Decimal(0)),
        ("SQL", Decimal(counts[3]) / Decimal(counts[2]) if counts[2] else Decimal(0)),
        ("WON", Decimal(counts[4]) / Decimal(counts[3]) if counts[3] else Decimal(0)),
    ]
    worst = min(ratios, key=lambda item: (item[1], item[0]))[0]
    return [
        ("entity", entity),
        ("date", day),
        ("leads", str(counts[0])),
        ("mql", str(counts[1])),
        ("sal", str(counts[2])),
        ("sql", str(counts[3])),
        ("won", str(counts[4])),
        ("lead_to_won", _s(_pct(Decimal(counts[4]), Decimal(counts[0])), 2)),
        ("worst_stage", worst),
        ("verdict", "TIE"),
    ]


def _solve_utm_parity(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    campaign = _kv(_one(pairs, "Campaign"))
    _need(campaign, ("u", "m"))
    https_fail = 0
    utm_fail = 0
    dead = 0
    first_bad = "NONE"
    rows = _rows(_one(pairs, "Links"))
    for index, cells in enumerate(rows, start=1):
        if len(cells) != 2:
            raise CardError("Links rows must hold url|status")
        query = _query_params(cells[0])
        bad = False
        if not _is_https(cells[0]):
            https_fail += 1
            bad = True
        status = _int(cells[1], "Links")
        if status != 200:
            dead += 1
            bad = True
        if query.get("u") != campaign["u"] or query.get("m") != campaign["m"]:
            utm_fail += 1
            bad = True
        if bad and first_bad == "NONE":
            first_bad = str(index)
    return [
        ("entity", entity),
        ("date", day),
        ("links", str(len(rows))),
        ("https_fail", str(https_fail)),
        ("udm_fail", str(utm_fail)),
        ("dead", str(dead)),
        ("first_bad", first_bad),
        ("verdict", "PASS" if not (https_fail or utm_fail or dead) else "FAIL"),
    ]


def _solve_lead_match(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    aliases = _kv(_one(pairs, "Aliases"))
    lookup: dict[str, str] = {}
    for account, domains in aliases.items():
        for domain in _csv(domains):
            lookup[domain.casefold()] = account.upper()
    leads = _rows(_one(pairs, "Leads"))
    matched = 0
    mapping: list[str] = []
    unmatched: list[str] = []
    for cells in leads:
        if len(cells) != 2 or "@" not in cells[1]:
            raise CardError("Leads rows must hold lead_id|email")
        domain = cells[1].rsplit("@", 1)[1].casefold()
        account = lookup.get(domain)
        if account is None:
            unmatched.append(cells[0])
            mapping.append("NONE")
        else:
            matched += 1
            mapping.append(account)
    verdict = "FULL" if not unmatched else ("PARTIAL" if matched else "NONE")
    return [
        ("entity", entity),
        ("date", day),
        ("leads", str(len(leads))),
        ("matched", str(matched)),
        ("map", " ".join(mapping)),
        ("unmatched", _joined(unmatched)),
        ("verdict", verdict),
    ]


def _solve_gdpr_flag(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    policy = _kv(_one(pairs, "Policy"))
    _need(policy, ("queue",))
    tickets = _rows(_one(pairs, "Tickets"))
    legal = 0
    dpo = 0
    first = "NONE"
    for cells in tickets:
        if len(cells) != 2:
            raise CardError("Tickets rows must hold ticket_id|text")
        text = cells[1].casefold()
        route = "NONE"
        if any(term in text for term in DELETE_TERMS):
            route = "DPO"
            dpo += 1
        elif any(term in text for term in LEGAL_TERMS):
            route = "LEGAL"
            legal += 1
        if route != "NONE" and first == "NONE":
            first = cells[0]
    flagged = legal + dpo
    return [
        ("entity", entity),
        ("date", day),
        ("tickets", str(len(tickets))),
        ("flagged", str(flagged)),
        ("legal", str(legal)),
        ("dpo", str(dpo)),
        ("first", first),
        ("verdict", "ROUTE" if flagged else "NONE"),
    ]


def _solve_redline_route(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    playbook = _kv(_one(pairs, "Playbook"))
    _need(playbook, ("lol", "indemnity", "dpa"))
    precedence = {"GC": 2, "DEAL": 1, "NONE": 0}
    non_standard = 0
    route = "NONE"
    rows = _rows(_one(pairs, "Redlines"))
    for cells in rows:
        if len(cells) != 3:
            raise CardError("Redlines rows must hold id|clause|status")
        clause, status = cells[1], cells[2].casefold()
        if clause not in playbook:
            raise CardError("Redlines clause must be in the playbook")
        if status != "standard":
            non_standard += 1
            approver = playbook[clause].upper()
            if approver not in precedence:
                raise CardError("Playbook approvers must be GC or DEAL")
            if precedence[approver] > precedence[route]:
                route = approver
    return [
        ("entity", entity),
        ("date", day),
        ("clauses", str(len(rows))),
        ("non_standard", str(non_standard)),
        ("route", route),
        ("verdict", "ESCALATE" if route != "NONE" else "OK"),
    ]


def _solve_abm_overlap(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    caps = _kv(_one(pairs, "Caps"))
    _need(caps, ("cap", "campaigns"))
    cap = _dec(caps["cap"], "Caps")
    campaigns = _int(caps["campaigns"], "Caps")
    sets: dict[str, set[str]] = {}
    exclusions: list[tuple[str, str]] = []
    for cells in _rows(_one(pairs, "Targets")):
        if len(cells) == 3 and cells[0] == "E":
            exclusions.append((cells[1], cells[2]))
        elif len(cells) == 2:
            sets[cells[0]] = set(_csv(cells[1]))
        else:
            raise CardError("Targets rows must hold campaign|members or E|campaign|member")
    if len(sets) != campaigns:
        raise CardError("Targets campaign count must equal Caps campaigns")
    for owner, member in exclusions:
        if owner in sets:
            sets[owner].discard(member)
    names = sorted(sets)
    best = Decimal(0)
    for left in range(len(names)):
        for right in range(left + 1, len(names)):
            union = sets[names[left]] | sets[names[right]]
            if union:
                best = max(best, _pct(Decimal(len(sets[names[left]] & sets[names[right]])), Decimal(len(union))))
    return [
        ("entity", entity),
        ("date", day),
        ("overlap", _s(best, 2)),
        ("cap", _s(cap, 2)),
        ("cap_exceeded", "YES" if best > cap else "NO"),
        ("excluded", "YES" if exclusions else "NO"),
        ("verdict", "OVERLAP" if best > cap else "OK"),
    ]


def _solve_seat_underuse(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day_text = _entity_date(pairs)
    today = _date(day_text, "Date")
    window = _kv(_one(pairs, "Window"))
    _need(window, ("days", "pct"))
    days = _int(window["days"], "Window")
    pct = _dec(window["pct"], "Window")
    risk: list[tuple[str, int]] = []
    for cells in _rows(_one(pairs, "Seats")):
        if len(cells) != 5:
            raise CardError("Seats rows must hold id|seats|active|renew|arr")
        seats = _int(cells[1], "Seats")
        active = _int(cells[2], "Seats")
        renew = _date(cells[3], "Seats")
        arr = _int(cells[4], "Seats")
        if seats <= 0 or active < 0:
            raise CardError("Seats must be positive and active zero or above")
        remaining = (renew - today).days
        adoption = _pct(Decimal(active), Decimal(seats))
        if 0 <= remaining <= days and adoption < pct:
            risk.append((cells[0], arr))
    top = min(risk, key=lambda item: (-item[1], item[0])) if risk else None
    return [
        ("entity", entity),
        ("date", day_text),
        ("at_risk", str(len(risk))),
        ("top", "NONE" if top is None else top[0]),
        ("arr_cents", "0" if top is None else str(top[1] * 100)),
        ("verdict", "ALERT" if risk else "OK"),
    ]


def _solve_quiet_hours(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    rules = _kv(_one(pairs, "Rules"))
    _need(rules, ("start", "end", "cap"))
    start_h, start_m = (int(part) for part in rules["start"].split(":"))
    end_h, end_m = (int(part) for part in rules["end"].split(":"))
    cap = _int(rules["cap"], "Rules")
    if not (0 <= start_h <= 23 and 0 <= end_h <= 23 and start_h < end_h and cap > 0):
        raise CardError("Rules must hold a valid start, end and cap")
    window_start = datetime.time(start_h, start_m)
    window_end = datetime.time(end_h, end_m)
    events: list[tuple[str, datetime.datetime, int, bool]] = []
    for index, cells in enumerate(_rows(_one(pairs, "Sends"))):
        if len(cells) != 3:
            raise CardError("Sends rows must hold user|datetime|timezone")
        try:
            moment = datetime.datetime.fromisoformat(cells[1])
        except ValueError as exc:
            raise CardError("Sends must hold an ISO datetime and a known timezone") from exc
        _timezone_offset(cells[2])
        shifted = False
        if moment.time() < window_start:
            moment = datetime.datetime.combine(moment.date(), window_start)
            shifted = True
        elif moment.time() >= window_end:
            moment = datetime.datetime.combine(moment.date() + datetime.timedelta(days=1), window_start)
            shifted = True
        events.append((cells[0], moment, index, shifted))
    events.sort(key=lambda item: (item[0], item[1], item[2]))
    kept: dict[tuple[str, int, int], int] = {}
    dropped = 0
    for user, moment, _, _ in events:
        week = moment.isocalendar()
        key = (user, week[0], week[1])
        kept[key] = kept.get(key, 0) + 1
        if kept[key] > cap:
            dropped += 1
    shifted_count = sum(1 for event in events if event[3])
    first_fix = next((event[1] for event in events if event[3]), None)
    return [
        ("entity", entity),
        ("date", day),
        ("reviewed", str(len(events))),
        ("shifted", str(shifted_count)),
        ("dropped", str(dropped)),
        ("first_fix", "NONE" if first_fix is None else first_fix.strftime("%Y-%m-%dT%H:%M")),
        ("verdict", "SHIFT" if shifted_count or dropped else "OK"),
    ]


def _solve_bio_links(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day_text = _entity_date(pairs)
    today = _date(day_text, "Date")
    promo = _kv(_one(pairs, "Promo"))
    _need(promo, ("start", "end"))
    start = _date(f"{today.year}-{promo['start']}", "Promo")
    end = _date(f"{today.year}-{promo['end']}", "Promo")
    https_fail = 0
    status_fail = 0
    expired = 0
    tags: dict[str, int] = {}
    rows = _rows(_one(pairs, "Buttons"))
    expected_order = list(range(1, len(rows) + 1))
    orders = []
    for cells in rows:
        if len(cells) != 4:
            raise CardError("Buttons rows must hold order|url|status|MM-DD")
        orders.append(_int(cells[0], "Buttons"))
        if not _is_https(cells[1]):
            https_fail += 1
        if _int(cells[2], "Buttons") != 200:
            status_fail += 1
        tag = _query_params(cells[1]).get("u", "")
        if tag:
            tags[tag] = tags.get(tag, 0) + 1
        when = _date(f"{today.year}-{cells[3]}", "Buttons")
        if when < start or when < today or when > end:
            expired += 1
    if orders != expected_order:
        raise CardError("Buttons order must run 1 to N without gaps")
    utm_dup = sum(count - 1 for count in tags.values() if count > 1)
    bad = https_fail or status_fail or expired or utm_dup
    return [
        ("entity", entity),
        ("date", day_text),
        ("buttons", str(len(rows))),
        ("https_fail", str(https_fail)),
        ("status_fail", str(status_fail)),
        ("utm_dup", str(utm_dup)),
        ("expired", str(expired)),
        ("verdict", "FAIL" if bad else "PASS"),
    ]


def _solve_lithium_label(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    pack = _kv(_one(pairs, "Pack"))
    _need(pack, ("cells", "watts"))
    claimed_cells = _int(pack["cells"], "Pack")
    claimed_watts = _int(pack["watts"], "Pack")
    cells = 0
    watts = 0
    lithium = False
    for row in _rows(_one(pairs, "Items")):
        if len(row) != 4:
            raise CardError("Items rows must hold item|type|count|wh")
        kind = row[1].casefold()
        count = _int(row[2], "Items")
        wh = _int(row[3], "Items")
        if count < 0 or wh < 0:
            raise CardError("Items counts must be zero or above")
        if kind.startswith("li"):
            lithium = True
            cells += count
            watts += count * wh
    if cells != claimed_cells or watts != claimed_watts:
        raise CardError("Pack cells and watts must equal the Items sums")
    limit = 4
    within = cells <= limit and watts <= 100
    return [
        ("entity", entity),
        ("date", day),
        ("cells", str(cells)),
        ("watts", str(watts)),
        ("limit", str(limit)),
        ("within", "YES" if within else "NO"),
        ("label", "UN3481" if lithium else "NONE"),
        ("verdict", "SHIP" if within else "REJECT"),
    ]


def _solve_nap_drift(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day = _entity_date(pairs)
    master = _kv(_one(pairs, "NAP"))
    _need(master, ("name", "st", "ph"))

    def street(text: str) -> str:
        text = text.casefold().replace("#", " ste ")
        units = re.findall(r"[a-z0-9]+", text)
        return " ".join(STREET_MAP.get(word, word) for word in units)

    def phone(text: str) -> str:
        digits = re.sub(r"\D", "", text)
        if len(digits) == 10:
            digits = "1" + digits
        return digits if len(digits) == 11 else ""

    def name(text: str) -> str:
        return " ".join(re.findall(r"[a-z0-9]+", SUFFIX_RE.sub(" ", text.casefold())))

    name_bad = 0
    addr_bad = 0
    phone_bad = 0
    for cells in _rows(_one(pairs, "Cites")):
        if len(cells) != 4:
            raise CardError("Cites rows must hold source|name|street|phone")
        if name(cells[1]) != name(master["name"]):
            name_bad += 1
        if street(cells[2]) != street(master["st"]):
            addr_bad += 1
        if phone(cells[3]) != phone(master["ph"]):
            phone_bad += 1
    bad = name_bad or addr_bad or phone_bad
    return [
        ("entity", entity),
        ("date", day),
        ("name_bad", str(name_bad)),
        ("addr_bad", str(addr_bad)),
        ("phone_bad", str(phone_bad)),
        ("verdict", "DRIFT" if bad else "MATCH"),
    ]


def _solve_transit_gate(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    entity, day_text = _entity_date(pairs)
    today = _date(day_text, "Date")
    policy = _kv(_one(pairs, "Policy"))
    _need(policy, ("domestic", "intl"))
    limits = {"domestic": _int(policy["domestic"], "Policy"), "intl": _int(policy["intl"], "Policy")}
    rows = _rows(_one(pairs, "Ship"))
    approve = 0
    waiting: list[tuple[str, datetime.date, int]] = []
    first = "NONE"
    for cells in rows:
        if len(cells) != 3:
            raise CardError("Ship rows must hold shipment|scope|MM-DD")
        scan = _date(f"{today.year}-{cells[2]}", "Ship")
        if cells[1] not in limits:
            raise CardError("Ship scope must be domestic or intl")
        gap = 0
        cursor = scan
        while cursor < today:
            cursor += datetime.timedelta(days=1)
            if cursor.weekday() < 5:
                gap += 1
        if gap >= limits[cells[1]]:
            approve += 1
            if first == "NONE":
                first = cells[0]
        else:
            waiting.append((cells[0], scan, limits[cells[1]]))
    retry = "NONE"
    if waiting:
        _, scan, limit = waiting[0]
        cursor = scan
        gap = 0
        while gap < limit:
            cursor += datetime.timedelta(days=1)
            if cursor.weekday() < 5:
                gap += 1
        retry = cursor.isoformat()
    wait = len(rows) - approve
    verdict = "RESHIP" if approve and not wait else ("WAIT" if not approve else "MIX")
    return [
        ("entity", entity),
        ("date", day_text),
        ("claims", str(len(rows))),
        ("approve", str(approve)),
        ("wait", str(wait)),
        ("first", first),
        ("retry", retry),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-kb-orphan-link-graph-audit": _solve_kb_orphan,
    "cx-kb-readability-step-lint": _solve_readability,
    "cx-kb-zero-hit-gap-backlog": _solve_zero_hit,
    "cx-keyword-parent-topic-rollup": _solve_keyword_rollup,
    "cx-kit-max-buildable-qty-calc": _solve_kit_qty,
    "cx-kyc-kyb-doc-expiry-triage": _solve_kyc_expiry,
    "cx-late-fee-waiver-policy": _solve_late_fee,
    "cx-late-renewal-backdate-tie": _solve_renewal_backdate,
    "cx-lead-acct-funnel-leak-tie": _solve_funnel_leak,
    "cx-lead-magnet-utm-parity": _solve_utm_parity,
    "cx-lead-to-account-match": _solve_lead_match,
    "cx-legal-gdpr-escalate-flag": _solve_gdpr_flag,
    "cx-legal-redline-route-matrix": _solve_redline_route,
    "cx-li-audience-overlap-check": _solve_abm_overlap,
    "cx-license-underuse-60d-alert": _solve_seat_underuse,
    "cx-lifecycle-quiet-hours-qa": _solve_quiet_hours,
    "cx-link-in-bio-utm-audit": _solve_bio_links,
    "cx-lithium-un3481-label-qa": _solve_lithium_label,
    "cx-local-nap-citation-audit": _solve_nap_drift,
    "cx-lost-transit-claim-gate": _solve_transit_gate,
}
# ==== shared core end ====

TOP_KEYS = {"task_id", "lines"}

GRADE_FIELDS = {
    "cx-kb-orphan-link-graph-audit": ("entity", "date", "published", "reachable", "orphans", "dead", "loops", "verdict"),
    "cx-kb-readability-step-lint": ("entity", "date", "words", "sentences", "syllables", "grade", "seq_ok", "verdict"),
    "cx-kb-zero-hit-gap-backlog": ("entity", "date", "groups", "gaps", "top", "top_vol", "verdict"),
    "cx-keyword-parent-topic-rollup": ("entity", "date", "keywords", "clusters", "top_vol", "parent", "overlap", "verdict"),
    "cx-kit-max-buildable-qty-calc": ("entity", "date", "components", "kits", "bottleneck", "demand_met", "shortfall", "verdict"),
    "cx-kyc-kyb-doc-expiry-triage": ("entity", "date", "id_status", "inc_status", "name_match", "verdict"),
    "cx-late-fee-waiver-policy": ("entity", "date", "amount_cents", "fee_cents", "paid_cents", "prior_waivers", "within_12mo", "decision", "verdict"),
    "cx-late-renewal-backdate-tie": ("entity", "date", "gap_days", "backdate_start", "churn_days", "arr_cents", "verdict"),
    "cx-lead-acct-funnel-leak-tie": ("entity", "date", "leads", "mql", "sal", "sql", "won", "lead_to_won", "worst_stage", "verdict"),
    "cx-lead-magnet-utm-parity": ("entity", "date", "links", "https_fail", "udm_fail", "dead", "first_bad", "verdict"),
    "cx-lead-to-account-match": ("entity", "date", "leads", "matched", "map", "unmatched", "verdict"),
    "cx-legal-gdpr-escalate-flag": ("entity", "date", "tickets", "flagged", "legal", "dpo", "first", "verdict"),
    "cx-legal-redline-route-matrix": ("entity", "date", "clauses", "non_standard", "route", "verdict"),
    "cx-li-audience-overlap-check": ("entity", "date", "overlap", "cap", "cap_exceeded", "excluded", "verdict"),
    "cx-license-underuse-60d-alert": ("entity", "date", "at_risk", "top", "arr_cents", "verdict"),
    "cx-lifecycle-quiet-hours-qa": ("entity", "date", "reviewed", "shifted", "dropped", "first_fix", "verdict"),
    "cx-link-in-bio-utm-audit": ("entity", "date", "buttons", "https_fail", "status_fail", "utm_dup", "expired", "verdict"),
    "cx-lithium-un3481-label-qa": ("entity", "date", "cells", "watts", "limit", "within", "label", "verdict"),
    "cx-local-nap-citation-audit": ("entity", "date", "name_bad", "addr_bad", "phone_bad", "verdict"),
    "cx-lost-transit-claim-gate": ("entity", "date", "claims", "approve", "wait", "first", "retry", "verdict"),
}

ECHO = {
    "cx-kb-orphan-link-graph-audit": ("entity", "date", "dead"),
    "cx-kb-readability-step-lint": ("entity", "date"),
    "cx-kb-zero-hit-gap-backlog": ("entity", "date"),
    "cx-keyword-parent-topic-rollup": ("entity", "date", "parent"),
    "cx-kit-max-buildable-qty-calc": ("entity", "date"),
    "cx-kyc-kyb-doc-expiry-triage": ("entity", "date"),
    "cx-late-fee-waiver-policy": ("entity", "date"),
    "cx-late-renewal-backdate-tie": ("entity", "date"),
    "cx-lead-acct-funnel-leak-tie": ("entity", "date"),
    "cx-lead-magnet-utm-parity": ("entity", "date"),
    "cx-lead-to-account-match": ("entity", "date", "unmatched"),
    "cx-legal-gdpr-escalate-flag": ("entity", "date", "first"),
    "cx-legal-redline-route-matrix": ("entity", "date", "route"),
    "cx-li-audience-overlap-check": ("entity", "date"),
    "cx-license-underuse-60d-alert": ("entity", "date", "top"),
    "cx-lifecycle-quiet-hours-qa": ("entity", "date"),
    "cx-link-in-bio-utm-audit": ("entity", "date"),
    "cx-lithium-un3481-label-qa": ("entity", "date"),
    "cx-local-nap-citation-audit": ("entity", "date"),
    "cx-lost-transit-claim-gate": ("entity", "date", "first"),
}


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
    if not isinstance(raw_lines, list) or not 2 <= len(raw_lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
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
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    fixes: list[str] = []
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
        parts = [part for part in value.split() if part.upper() != "NONE"]
        if not parts or any(part not in source.text for part in parts):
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
                return [f"FIX: set task_id to {other} (copied lines match {other} keys)"]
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
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    fixes: list[str] = []
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and not _same(exp[label], got_value):
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _grade_kb(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    published = _int_value(got, "published")
    reachable = _int_value(got, "reachable")
    loops = _int_value(got, "loops")
    if published is None or published <= 0:
        return ["FAIL: published must be a positive page count."]
    if reachable is None or reachable < 0:
        return ["FAIL: reachable must be a zero or above page count."]
    orphans = _value(got, "orphans") or "NONE"
    count = 0 if orphans == "NONE" else len(orphans.split())
    if reachable + count != published:
        return ["FAIL: reachable plus orphan pages must equal published."]
    if loops is None or loops < 0:
        return ["FAIL: loops must be a zero or above count."]
    return []


def _grade_readability(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    words = _int_value(got, "words")
    sentences = _int_value(got, "sentences")
    syllables = _int_value(got, "syllables")
    grade = _dec_value(got, "grade")
    if not words or not sentences or syllables is None:
        return ["FAIL: word, sentence and syllable counts must be positive."]
    formula = Decimal("0.39") * Decimal(words) / Decimal(sentences)
    formula += Decimal("11.8") * Decimal(syllables) / Decimal(words) - Decimal("15.59")
    if grade is None or _s(grade, 2) != _s(formula, 2):
        return ["FAIL: grade must equal the Flesch-Kincaid formula on the counts."]
    seq = _value(got, "seq_ok")
    if seq not in {"NONE"} and not (seq or "").isdigit():
        return ["FAIL: seq_ok must be NONE or a missing step number."]
    return []


def _grade_zero_hit(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    groups = _int_value(got, "groups")
    gaps = _int_value(got, "gaps")
    volume = _int_value(got, "top_vol")
    if groups is None or groups <= 0:
        return ["FAIL: groups must be a positive topic count."]
    if gaps is None or not 0 <= gaps <= groups:
        return ["FAIL: gaps must fall between zero and the group count."]
    if volume is None or volume <= 0:
        return ["FAIL: top_vol must be a positive search volume."]
    return []


def _grade_keyword(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    keywords = _int_value(got, "keywords")
    clusters = _int_value(got, "clusters")
    volume = _int_value(got, "top_vol")
    overlap = _dec_value(got, "overlap")
    if keywords is None or keywords <= 0:
        return ["FAIL: keywords must be a positive keyword count."]
    if clusters is None or not 1 <= clusters <= keywords:
        return ["FAIL: clusters must fall between one and the keyword count."]
    if volume is None or volume <= 0:
        return ["FAIL: top_vol must be a positive search volume."]
    if overlap is None or not Decimal(0) <= overlap <= Decimal(100):
        return ["FAIL: overlap must be a percentage from 0 to 100."]
    return []


def _grade_kit(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    components = _int_value(got, "components")
    kits = _int_value(got, "kits")
    shortfall = _int_value(got, "shortfall")
    if components is None or components <= 0:
        return ["FAIL: components must be a positive component count."]
    if kits is None or kits < 0:
        return ["FAIL: kits must be a zero or above build count."]
    if shortfall is None or shortfall < 0:
        return ["FAIL: shortfall must be zero or above."]
    met = _value(got, "demand_met")
    if met == "YES" and shortfall != 0:
        return ["FAIL: a met demand must have zero shortfall."]
    if met == "NO" and shortfall == 0:
        return ["FAIL: a missed demand must have a positive shortfall."]
    return []


def _grade_kyc(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    if _value(got, "id_status") not in {"VALID", "EXPIRED"}:
        return ["FAIL: id_status must be VALID or EXPIRED."]
    if _value(got, "inc_status") not in {"VALID", "EXPIRED"}:
        return ["FAIL: inc_status must be VALID or EXPIRED."]
    if _value(got, "name_match") not in {"YES", "NO"}:
        return ["FAIL: name_match must be YES or NO."]
    return []


def _grade_late_fee(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    amount = _int_value(got, "amount_cents")
    paid = _int_value(got, "paid_cents")
    prior = _int_value(got, "prior_waivers")
    if amount is None or amount < 0 or paid is None or paid < 0:
        return ["FAIL: invoice amounts must be zero or above."]
    if prior is None or prior < 0:
        return ["FAIL: prior_waivers must be a zero or above count."]
    if _value(got, "within_12mo") not in {"YES", "NO"}:
        return ["FAIL: within_12mo must be YES or NO."]
    if _value(got, "decision") not in {"APPROVE", "DENY", "REVIEW"}:
        return ["FAIL: decision must be APPROVE, DENY or REVIEW."]
    return []


def _grade_renewal(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    gap = _int_value(got, "gap_days")
    churn = _int_value(got, "churn_days")
    arr = _int_value(got, "arr_cents")
    if gap is None or gap < 0:
        return ["FAIL: gap_days must be zero or above."]
    if churn is None or churn < 0:
        return ["FAIL: churn_days must be zero or above."]
    if arr is None or arr < 0:
        return ["FAIL: arr_cents must be zero or above."]
    try:
        _date(_value(got, "backdate_start") or "", "backdate_start")
    except CardError:
        return ["FAIL: backdate_start must be an ISO date."]
    return []


def _grade_funnel(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    counts = [_int_value(got, key) for key in ("leads", "mql", "sal", "sql", "won")]
    if any(count is None or count < 0 for count in counts):
        return ["FAIL: every funnel count must be zero or above."]
    if any(counts[index] < counts[index + 1] for index in range(4)):
        return ["FAIL: funnel counts must not increase down the stage chain."]
    rate = _dec_value(got, "lead_to_won")
    if rate is None or not Decimal(0) <= rate <= Decimal(100):
        return ["FAIL: lead_to_won must be a percentage from 0 to 100."]
    if _value(got, "worst_stage") not in {"MQL", "SAL", "SQL", "WON"}:
        return ["FAIL: worst_stage must name a funnel conversion stage."]
    return []


def _grade_utm(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    links = _int_value(got, "links")
    if links is None or links <= 0:
        return ["FAIL: links must be a positive link count."]
    for key in ("https_fail", "udm_fail", "dead"):
        count = _int_value(got, key)
        if count is None or not 0 <= count <= links:
            return [f"FAIL: {key} must fall between zero and the link count."]
    first = _value(got, "first_bad")
    if first not in {"NONE"} and not (first or "").isdigit():
        return ["FAIL: first_bad must be NONE or a link position."]
    return []


def _grade_lead_match(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    leads = _int_value(got, "leads")
    matched = _int_value(got, "matched")
    if leads is None or leads <= 0:
        return ["FAIL: leads must be a positive lead count."]
    if matched is None or not 0 <= matched <= leads:
        return ["FAIL: matched must fall between zero and the lead count."]
    mapping = (_value(got, "map") or "").split()
    unmatched = _value(got, "unmatched") or "NONE"
    missing = 0 if unmatched == "NONE" else len(unmatched.split())
    if len(mapping) != leads or matched + missing != leads:
        return ["FAIL: the map must hold one account per lead and preserve every lead id."]
    return []


def _grade_gdpr(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets = _int_value(got, "tickets")
    flagged = _int_value(got, "flagged")
    legal = _int_value(got, "legal")
    dpo = _int_value(got, "dpo")
    if tickets is None or tickets <= 0:
        return ["FAIL: tickets must be a positive ticket count."]
    if None in (flagged, legal, dpo) or min(flagged, legal, dpo) < 0:
        return ["FAIL: flagged, legal and dpo must be zero or above."]
    if flagged != legal + dpo or flagged > tickets:
        return ["FAIL: flagged must equal legal plus dpo and fit the ticket count."]
    return []


def _grade_redline(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    clauses = _int_value(got, "clauses")
    non_standard = _int_value(got, "non_standard")
    if clauses is None or clauses <= 0:
        return ["FAIL: clauses must be a positive clause count."]
    if non_standard is None or not 0 <= non_standard <= clauses:
        return ["FAIL: non_standard must fall between zero and the clause count."]
    if _value(got, "route") not in {"GC", "DEAL", "NONE"}:
        return ["FAIL: route must be GC, DEAL or NONE."]
    return []


def _grade_abm(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    overlap = _dec_value(got, "overlap")
    cap = _dec_value(got, "cap")
    if overlap is None or not Decimal(0) <= overlap <= Decimal(100):
        return ["FAIL: overlap must be a percentage from 0 to 100."]
    if cap is None or cap < 0:
        return ["FAIL: cap must be zero or above."]
    exceeded = _value(got, "cap_exceeded")
    if exceeded == "YES" and overlap <= cap:
        return ["FAIL: cap_exceeded YES needs overlap above the cap."]
    if exceeded == "NO" and overlap > cap:
        return ["FAIL: cap_exceeded NO cannot hold overlap above the cap."]
    return []


def _grade_seat(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    risk = _int_value(got, "at_risk")
    arr = _int_value(got, "arr_cents")
    if risk is None or risk < 0:
        return ["FAIL: at_risk must be a zero or above account count."]
    if arr is None or arr < 0:
        return ["FAIL: arr_cents must be zero or above."]
    if risk == 0 and _value(got, "top") != "NONE":
        return ["FAIL: a zero risk count needs a NONE top account."]
    if risk > 0 and _value(got, "top") == "NONE":
        return ["FAIL: a positive risk count needs a top account."]
    return []


def _grade_quiet(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    reviewed = _int_value(got, "reviewed")
    shifted = _int_value(got, "shifted")
    dropped = _int_value(got, "dropped")
    if reviewed is None or reviewed <= 0:
        return ["FAIL: reviewed must be a positive send count."]
    if None in (shifted, dropped) or min(shifted, dropped) < 0:
        return ["FAIL: shifted and dropped must be zero or above."]
    if shifted > reviewed or dropped > reviewed:
        return ["FAIL: shifted and dropped cannot exceed the send count."]
    first = _value(got, "first_fix")
    if first != "NONE":
        try:
            datetime.datetime.fromisoformat(first or "")
        except ValueError:
            return ["FAIL: first_fix must be NONE or an ISO local datetime."]
    return []


def _grade_bio(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    buttons = _int_value(got, "buttons")
    if buttons is None or buttons <= 0:
        return ["FAIL: buttons must be a positive button count."]
    for key in ("https_fail", "status_fail", "utm_dup", "expired"):
        count = _int_value(got, key)
        if count is None or not 0 <= count <= buttons:
            return [f"FAIL: {key} must fall between zero and the button count."]
    return []


def _grade_lithium(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    cells = _int_value(got, "cells")
    watts = _int_value(got, "watts")
    limit = _int_value(got, "limit")
    if cells is None or cells < 0 or watts is None or watts < 0:
        return ["FAIL: cells and watts must be zero or above."]
    if limit != 4:
        return ["FAIL: limit must be the PI967 cell ceiling of 4."]
    within = _value(got, "within")
    if within == "YES" and (cells > limit or watts > 100):
        return ["FAIL: a within-YES package cannot exceed the cell or watt ceiling."]
    if within == "NO" and cells <= limit and watts <= 100:
        return ["FAIL: a within-NO package must exceed a cell or watt ceiling."]
    if _value(got, "label") not in {"UN3481", "NONE"}:
        return ["FAIL: label must be UN3481 or NONE."]
    return []


def _grade_nap(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    for key in ("name_bad", "addr_bad", "phone_bad"):
        count = _int_value(got, key)
        if count is None or count < 0:
            return [f"FAIL: {key} must be a zero or above citation count."]
    verdict = _value(got, "verdict")
    if verdict == "MATCH" and any(_int_value(got, key) for key in ("name_bad", "addr_bad", "phone_bad")):
        return ["FAIL: MATCH cannot carry a discrepancy count."]
    if verdict == "DRIFT" and not any(_int_value(got, key) for key in ("name_bad", "addr_bad", "phone_bad")):
        return ["FAIL: DRIFT needs at least one discrepancy."]
    return []


def _grade_transit(got: _Card, exp: dict[str, str]) -> list[str]:
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    claims = _int_value(got, "claims")
    approve = _int_value(got, "approve")
    wait = _int_value(got, "wait")
    if claims is None or claims <= 0:
        return ["FAIL: claims must be a positive shipment count."]
    if None in (approve, wait) or min(approve, wait) < 0:
        return ["FAIL: approve and wait must be zero or above."]
    if approve + wait != claims:
        return ["FAIL: approve plus wait must equal the shipment count."]
    first = _value(got, "first")
    if approve == 0 and first != "NONE":
        return ["FAIL: no approved shipment needs a NONE first claim."]
    if approve > 0 and first == "NONE":
        return ["FAIL: an approved shipment needs a first claim id."]
    retry = _value(got, "retry")
    if retry != "NONE":
        try:
            _date(retry or "", "retry")
        except CardError:
            return ["FAIL: retry must be NONE or an ISO date."]
    return []


GRADERS = {
    "cx-kb-orphan-link-graph-audit": _grade_kb,
    "cx-kb-readability-step-lint": _grade_readability,
    "cx-kb-zero-hit-gap-backlog": _grade_zero_hit,
    "cx-keyword-parent-topic-rollup": _grade_keyword,
    "cx-kit-max-buildable-qty-calc": _grade_kit,
    "cx-kyc-kyb-doc-expiry-triage": _grade_kyc,
    "cx-late-fee-waiver-policy": _grade_late_fee,
    "cx-late-renewal-backdate-tie": _grade_renewal,
    "cx-lead-acct-funnel-leak-tie": _grade_funnel,
    "cx-lead-magnet-utm-parity": _grade_utm,
    "cx-lead-to-account-match": _grade_lead_match,
    "cx-legal-gdpr-escalate-flag": _grade_gdpr,
    "cx-legal-redline-route-matrix": _grade_redline,
    "cx-li-audience-overlap-check": _grade_abm,
    "cx-license-underuse-60d-alert": _grade_seat,
    "cx-lifecycle-quiet-hours-qa": _grade_quiet,
    "cx-link-in-bio-utm-audit": _grade_bio,
    "cx-lithium-un3481-label-qa": _grade_lithium,
    "cx-local-nap-citation-audit": _grade_nap,
    "cx-lost-transit-claim-gate": _grade_transit,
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
