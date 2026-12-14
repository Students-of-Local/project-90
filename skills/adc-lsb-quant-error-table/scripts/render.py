#!/usr/bin/env python3
"""Deterministic solver for the embedded, ops and trade math Project 90 family.

The input is one task card: task_id plus a short lines array of KEY value rows.
The renderer parses the rows tolerantly, identifies the task from the row keys,
and dispatches to one of twenty dedicated solvers. Every result is a canonical
compact JSON object with exactly two keys: task_id and lines.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 60

TASK_IDS = (
    "adc-lsb-quant-error-table",
    "api-quota-overage-impact",
    "aql-sampling-plan-lookup",
    "audiobook-acx-spec-audit",
    "auto-policy-limits-audit",
    "changelog-cve-release-check",
    "cohort-ltv-retention-curve",
    "cold-storage-yield-shrink",
    "deck-joist-footing-takeoff",
    "electrical-box-fill-nec",
    "email-list-suppression-sync",
    "flsa-overtime-regular-rate",
    "gamedev-anim-frame-budget",
    "gamedev-input-rebind-audit",
    "gradle-version-catalog",
    "greenhouse-tray-seed-plan",
    "headcount-plan-budget-tie",
    "homeowners-coinsurance-calc",
    "hotel-room-block-pickup",
    "injection-mold-cycle-cost",
)

# Required input row keys per task: exact labels and label prefixes.
SIGNATURES = {
    "adc-lsb-quant-error-table": (("adc_bits", "vref_mv", "sensor_span", "codes"), ()),
    "api-quota-overage-impact": (("window_days", "caps"), ("usage ",)),
    "aql-sampling-plan-lookup": (("lot_size", "inspection_level", "aql"), ()),
    "audiobook-acx-spec-audit": (("sample_rate", "bitrate_kbps"), ("chapter ",)),
    "auto-policy-limits-audit": (("state", "limits", "umbrella_req"), ()),
    "changelog-cve-release-check": ((), ("commit ", "advisory ")),
    "cohort-ltv-retention-curve": (("price_cents",), ("cohort ",)),
    "cold-storage-yield-shrink": (("invoice_total_cents",), ("item ",)),
    "deck-joist-footing-takeoff": (("deck", "framing", "decking", "piers"), ()),
    "electrical-box-fill-nec": (("box_cu_in", "conductors", "fittings"), ()),
    "email-list-suppression-sync": (("campaign", "audience", "suppress"), ()),
    "flsa-overtime-regular-rate": (("week", "hours", "pay"), ()),
    "gamedev-anim-frame-budget": (("grid", "sheet"), ("state ",)),
    "gamedev-input-rebind-audit": (("required",), ("binding ",)),
    "gradle-version-catalog": (("gradle",), ("dep ",)),
    "greenhouse-tray-seed-plan": (("crop", "target", "bench"), ()),
    "headcount-plan-budget-tie": (("year",), ("hire ",)),
    "homeowners-coinsurance-calc": (("replacement_cents", "coverage_cents", "loss"), ()),
    "hotel-room-block-pickup": (("contract", "terms", "pickup"), ()),
    "injection-mold-cycle-cost": (("part", "machine", "tooling"), ()),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _./_-]*)[:][ ]*(.*)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _./_-]*)[=][ ]*(.*)$")
BULLET_RE = re.compile(r"^[-*][ ]+")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
CVE_RE = re.compile(r"CVE-\d{4}-\d{4,7}")
ISO_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
SPAN_RE = re.compile(r"^(-?\d+(?:[.]\d+)?)-(-?\d+(?:[.]\d+)?)$")
DEP_RE = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$")
GREEN_CELLS = (72, 128)
ADC_BITS = (8, 10, 12, 16, 24)
AQL_LEVELS = ("II",)
AQL_LOTS = (
    (151, 280, "G", 32),
    (281, 500, "H", 50),
    (501, 1200, "J", 80),
    (1201, 3200, "K", 125),
    (3201, 10000, "L", 200),
    (10001, 35000, "M", 315),
    (35001, 150000, "N", 500),
    (150001, 500000, "P", 800),
)
AQL_AC = {
    ("G", "1.0"): (1, 2),
    ("G", "2.5"): (2, 3),
    ("H", "1.0"): (1, 2),
    ("H", "2.5"): (3, 4),
    ("J", "1.0"): (2, 3),
    ("J", "2.5"): (5, 6),
    ("K", "1.0"): (3, 4),
    ("K", "2.5"): (7, 8),
    ("L", "1.0"): (5, 6),
    ("L", "2.5"): (10, 11),
    ("M", "1.0"): (7, 8),
    ("M", "2.5"): (14, 15),
    ("N", "1.0"): (10, 11),
    ("N", "2.5"): (21, 22),
    ("P", "1.0"): (14, 15),
    ("P", "2.5"): (21, 22),
}
AUTO_MINS = {
    "TX": (30, 60, 25),
    "CA": (15, 30, 5),
    "FL": (10, 20, 10),
    "NY": (25, 50, 10),
    "PA": (15, 30, 5),
    "OH": (25, 50, 25),
    "GA": (25, 50, 25),
    "IL": (25, 50, 20),
    "NC": (30, 60, 25),
    "AZ": (15, 30, 10),
}
CONDUCTOR_VOLUME = {
    "14": Decimal("2.00"),
    "12": Decimal("2.25"),
    "10": Decimal("2.50"),
    "8": Decimal("3.00"),
    "6": Decimal("5.00"),
}
SHEET_BPP = {"RGBA8": 4, "BC7": 1, "RGB565": 2}
DECISION_STATUS = ("Proposed", "Accepted", "Rejected", "Superseded")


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


def _ceil(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _round_int(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _fixed(value: Decimal, places: int) -> str:
    quantum = Decimal(1).scaleb(-places)
    return format(value.quantize(quantum, rounding=ROUND_HALF_UP), "f")


def _plain(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return text


def _key_value(text: str) -> tuple[str, str] | None:
    stripped = text.strip()
    match = LINE_RE.match(stripped) or EQ_RE.match(stripped)
    if match is None:
        return None
    key = match.group(1).strip()
    if key.casefold() in {"task", "task_id"}:
        return None
    return key, match.group(2).strip()


def _parse_lines(lines: object) -> list[tuple[str, str]]:
    if not isinstance(lines, list) or not 2 <= len(lines) <= 10:
        raise CardError("lines must be an array of 2 to 10 strings")
    pairs: list[tuple[str, str]] = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        entry = BULLET_RE.sub("", raw.strip())
        parsed = _key_value(entry) if entry else None
        if parsed is None:
            continue
        pairs.append(parsed)
    if not pairs:
        raise CardError("the lines array has no KEY value row")
    return pairs


def matches_signature(pairs: list[tuple[str, str]], task_id: str) -> bool:
    exact, prefixes = SIGNATURES[task_id]
    names = [name for name, _ in pairs]
    if any(name not in names for name in exact):
        return False
    return all(any(name.startswith(prefix) for name in names) for prefix in prefixes)


def matched_tasks(pairs: list[tuple[str, str]]) -> list[str]:
    return [task_id for task_id in TASK_IDS if matches_signature(pairs, task_id)]


def _one(pairs: list[tuple[str, str]], key: str) -> str:
    found = [value for name, value in pairs if name == key]
    if len(found) != 1:
        raise CardError(f"the card needs exactly one {key} line")
    return found[0]


def _tagged(pairs: list[tuple[str, str]], prefix: str) -> list[tuple[str, str]]:
    rows = [(name[len(prefix):].strip(), value) for name, value in pairs if name.startswith(prefix)]
    if not rows:
        raise CardError(f"the card needs at least one {prefix.strip()} line")
    return rows


def _kv(value: str, label: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in value.split():
        key, sep, val = token.partition("=")
        if not sep or not key or not val:
            raise CardError(f"{label} must read key=value pairs")
        out[key] = val
    return out


def _int_list(text: str, label: str) -> list[int]:
    out: list[int] = []
    for token in text.split(","):
        token = token.strip()
        if token:
            out.append(_int(token, label))
    return out


def _emails(text: str, label: str) -> list[str]:
    out: list[str] = []
    for token in text.split(","):
        email = token.strip().lower()
        if not email:
            continue
        if not EMAIL_RE.match(email):
            raise CardError(f"{label} must list plain email addresses")
        out.append(email)
    return out


def _kebab(name: str) -> str:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name)
    return re.sub(r"[^a-z0-9]+", "-", spaced.lower()).strip("-")


def _valid_cvss(text: str) -> bool:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return False
    return value.is_finite() and Decimal(0) <= value <= Decimal(10)


def _solve_adc(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    bits = _int(_one(pairs, "adc_bits"), "adc_bits")
    if bits not in ADC_BITS:
        raise CardError("adc_bits must be 8, 10, 12, 16, or 24")
    vref = _dec(_one(pairs, "vref_mv"), "vref_mv")
    if vref <= 0:
        raise CardError("vref_mv must be positive")
    span = _one(pairs, "sensor_span")
    match = SPAN_RE.match(span)
    if match is None:
        raise CardError("sensor_span must read MIN-MAX")
    lo = _dec(match.group(1), "sensor_span low")
    hi = _dec(match.group(2), "sensor_span high")
    if hi <= lo:
        raise CardError("sensor_span high must exceed low")
    steps = 1 << bits
    raw_codes = _one(pairs, "codes")
    codes = _int_list(raw_codes, "codes")
    if not codes:
        raise CardError("codes must list at least one integer")
    for code in codes:
        if not 0 <= code < steps:
            raise CardError("every code must be inside 0 to 2^bits minus 1")
    lsb_mv = vref / Decimal(steps)
    lsb_units = (hi - lo) / Decimal(steps)
    if lsb_mv * Decimal(steps) != vref:
        raise CardError("lsb_mv must times 2^bits equal vref_mv")
    out: list[tuple[str, str]] = [
        ("adc_bits", str(bits)),
        ("lsb_mv", _plain(lsb_mv)),
        ("lsb_units", _plain(lsb_units)),
        ("max_code", str(steps - 1)),
        ("full_scale_mv", _plain(vref)),
        ("span_units", f"{_plain(lo)}-{_plain(hi)}"),
    ]
    for code in codes:
        millivolts = lsb_mv * Decimal(code)
        units = lo + lsb_units * Decimal(code)
        out.append((f"code {code}", f"mv={_plain(millivolts)} units={_plain(units)}"))
    ground = [str(bits), _one(pairs, "vref_mv"), span] + [token.strip() for token in raw_codes.split(",") if token.strip()]
    return out, ground


def _solve_api(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    days = _int(_one(pairs, "window_days"), "window_days")
    if days <= 0:
        raise CardError("window_days must be positive")
    caps = _kv(_one(pairs, "caps"), "caps")
    capmap: dict[str, int] = {}
    for plan, value in caps.items():
        capmap[plan] = _int(value, "cap")
        if capmap[plan] <= 0:
            raise CardError("every cap must be positive")
    usages = _tagged(pairs, "usage ")
    total = 0
    over = 0
    throttled: list[str] = []
    for usage_id, value in usages:
        parts = value.split()
        if len(parts) != 2:
            raise CardError("usage lines must read PLAN CALLS")
        plan, calls_text = parts
        calls = _int(calls_text, "usage calls")
        if calls < 0:
            raise CardError("usage calls must not be negative")
        if plan not in capmap:
            raise CardError("every usage plan must have a cap")
        overage = max(0, calls - capmap[plan])
        total += calls
        over += overage
        if overage > 0:
            throttled.append(usage_id)
    if over > total:
        raise CardError("over_calls cannot exceed total_calls")
    pct = Decimal(over) / Decimal(total) * Decimal(100) if total else Decimal(0)
    out = [
        ("window_days", str(days)),
        ("customers", str(len(usages))),
        ("throttled", str(len(throttled))),
        ("throttled_ids", ",".join(throttled) if throttled else "NONE"),
        ("total_calls", str(total)),
        ("over_calls", str(over)),
        ("affected_pct", _fixed(pct, 2)),
    ]
    return out, [_one(pairs, "window_days"), *[row[0] for row in usages]]


def _solve_aql(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    lot = _int(_one(pairs, "lot_size"), "lot_size")
    level = _one(pairs, "inspection_level")
    if level not in AQL_LEVELS:
        raise CardError("inspection_level must be II")
    aql = _one(pairs, "aql")
    if aql == "1":
        aql = "1.0"
    if aql not in ("1.0", "2.5"):
        raise CardError("aql must be 1.0 or 2.5")
    letter = ""
    sample = 0
    for low, high, code, size in AQL_LOTS:
        if low <= lot <= high:
            letter = code
            sample = size
            break
    if not letter:
        raise CardError("lot_size must fall inside 151 to 500000")
    ac, rej = AQL_AC[(letter, aql)]
    if rej != ac + 1:
        raise CardError("accept and reject counts must tie out")
    out = [
        ("lot_size", str(lot)),
        ("inspection_level", level),
        ("code_letter", letter),
        ("sample_n", str(sample)),
        ("aql", aql),
        ("ac", str(ac)),
        ("re", str(rej)),
        ("verdict", f"use n={sample} accept at most {ac} reject at {rej}"),
    ]
    return out, [_one(pairs, "lot_size"), _one(pairs, "aql")]


def _solve_audio(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    sample_rate = _int(_one(pairs, "sample_rate"), "sample_rate")
    bitrate = _int(_one(pairs, "bitrate_kbps"), "bitrate_kbps")
    format_ok = sample_rate == 44100 and bitrate >= 192
    rows = _tagged(pairs, "chapter ")
    out: list[tuple[str, str]] = [
        ("sample_rate", str(sample_rate)),
        ("bitrate_kbps", str(bitrate)),
        ("format_ok", "YES" if format_ok else "NO"),
    ]
    passing = 0
    for chapter_id, value in rows:
        fields = _kv(value, "chapter " + chapter_id)
        for key in ("rms", "peak", "floor", "head", "tail"):
            if key not in fields:
                raise CardError("chapter lines must carry rms, peak, floor, head and tail")
        rms = _dec(fields["rms"], "chapter rms")
        peak = _dec(fields["peak"], "chapter peak")
        floor = _dec(fields["floor"], "chapter floor")
        head = _dec(fields["head"], "chapter head")
        tail = _dec(fields["tail"], "chapter tail")
        rms_ok = Decimal(-23) <= rms <= Decimal(-18)
        peak_ok = peak <= Decimal(-3)
        floor_ok = floor <= Decimal(-60)
        tone_ok = Decimal("0.5") <= head <= Decimal(1) and Decimal(1) <= tail <= Decimal(5)
        verdict = "PASS" if rms_ok and peak_ok and floor_ok and tone_ok else "FAIL"
        if verdict == "PASS":
            passing += 1
        out.append((
            f"chapter {chapter_id}",
            "rms_ok={} peak_ok={} floor_ok={} tone_ok={} verdict={}".format(
                "YES" if rms_ok else "NO",
                "YES" if peak_ok else "NO",
                "YES" if floor_ok else "NO",
                "YES" if tone_ok else "NO",
                verdict,
            ),
        ))
    out.extend([
        ("chapters", str(len(rows))),
        ("passing", str(passing)),
        ("verdict", "PASS" if format_ok and passing == len(rows) else "FAIL"),
    ])
    return out, [_one(pairs, "sample_rate"), *[row[0] for row in rows]]


def _split_limits(text: str, label: str) -> list[int]:
    parts = text.split("/")
    if len(parts) != 3:
        raise CardError(f"{label} must read a/b/c")
    values = [_int(part.strip(), label) for part in parts]
    if any(value < 0 for value in values):
        raise CardError(f"{label} must not be negative")
    return values


def _solve_auto(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    state = _one(pairs, "state").upper()
    if state not in AUTO_MINS:
        raise CardError("state must be TX, CA, FL, NY, PA, OH, GA, IL, NC, or AZ")
    limits = _split_limits(_one(pairs, "limits"), "limits")
    required = _split_limits(_one(pairs, "umbrella_req"), "umbrella_req")
    minimums = AUTO_MINS[state]
    meets_state = all(limits[i] >= minimums[i] for i in range(3))
    meets_umbrella = all(limits[i] >= required[i] for i in range(3))
    gaps = [max(0, required[i] - limits[i]) for i in range(3)]
    out = [
        ("state", state),
        ("limits", "/".join(str(value) for value in limits)),
        ("state_min", "/".join(str(value) for value in minimums)),
        ("meets_state", "YES" if meets_state else "NO"),
        ("umbrella_req", "/".join(str(value) for value in required)),
        ("meets_umbrella", "YES" if meets_umbrella else "NO"),
        ("gap_umbrella", "/".join(str(value) for value in gaps)),
        ("verdict", "PASS" if meets_state and meets_umbrella else "FAIL"),
    ]
    return out, [_one(pairs, "state"), _one(pairs, "limits"), _one(pairs, "umbrella_req")]


def _solve_cve(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    commits = _tagged(pairs, "commit ")
    advisories = _tagged(pairs, "advisory ")
    fixed: list[str] = []
    for _, value in commits:
        for cve in CVE_RE.findall(value):
            if cve not in fixed:
                fixed.append(cve)
    records: dict[str, tuple[str, str]] = {}
    order: list[str] = []
    for cve, value in advisories:
        if not CVE_RE.fullmatch(cve):
            raise CardError("advisory ids must be CVE ids")
        fields = _kv(value, "advisory " + cve)
        records[cve] = (fields.get("cvss", ""), fields.get("range", ""))
        order.append(cve)
    missing = [cve for cve in fixed if cve not in records]
    extra = [cve for cve in order if cve not in fixed]
    bad_cvss = [cve for cve in order if not _valid_cvss(records[cve][0])]
    bad_range = [cve for cve in order if not records[cve][1]]
    verdict = "PASS" if not missing and not extra and not bad_cvss and not bad_range else "FAIL"
    out = [
        ("commits", str(len(commits))),
        ("fixed_cves", str(len(fixed))),
        ("advisories", str(len(order))),
        ("missing_advisory", ",".join(missing) if missing else "NONE"),
        ("extra_advisory", ",".join(extra) if extra else "NONE"),
        ("missing_cvss", ",".join(bad_cvss) if bad_cvss else "NONE"),
        ("missing_range", ",".join(bad_range) if bad_range else "NONE"),
        ("verdict", verdict),
    ]
    return out, [*fixed, *order]


def _solve_cohort(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    price = _int(_one(pairs, "price_cents"), "price_cents")
    if price < 0:
        raise CardError("price_cents must not be negative")
    rows = _tagged(pairs, "cohort ")
    out: list[tuple[str, str]] = [("price_cents", str(price))]
    for cohort_id, value in rows:
        if not ISO_MONTH_RE.match(cohort_id):
            raise CardError("cohort labels must read YYYY-MM")
        fields = _kv(value, "cohort " + cohort_id)
        if "size" not in fields or "active" not in fields:
            raise CardError("cohort lines must carry size and active counts")
        size = _int(fields["size"], "cohort size")
        active = _int_list(fields["active"], "cohort active")
        if size <= 0:
            raise CardError("cohort size must be positive")
        if not 1 <= len(active) <= 13:
            raise CardError("active must hold 1 to 13 monthly counts")
        if active[0] != size:
            raise CardError("the first active count must equal size")
        for index in range(1, len(active)):
            if active[index] < 0 or active[index] > active[index - 1]:
                raise CardError("active counts must not increase")
        parts = [f"size={size}"]
        for index, count in enumerate(active):
            parts.append(f"m{index}={_fixed(Decimal(count) / Decimal(size) * Decimal(100), 2)}")
        revenue = Decimal(price) * Decimal(sum(active)) / Decimal(size)
        parts.append(f"rev_per_user={_fixed(revenue, 2)}")
        out.append((f"cohort {cohort_id}", " ".join(parts)))
    out.append(("cohorts", str(len(rows))))
    return out, [row[0] for row in rows]


def _solve_cold(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    invoice = _int(_one(pairs, "invoice_total_cents"), "invoice_total_cents")
    if invoice < 0:
        raise CardError("invoice_total_cents must not be negative")
    rows = _tagged(pairs, "item ")
    parsed: list[tuple[str, Decimal, Decimal]] = []
    total_ap = Decimal(0)
    total_ep = Decimal(0)
    for item_id, value in rows:
        fields = _kv(value, "item " + item_id)
        if "ap_lb" not in fields or "ep_lb" not in fields:
            raise CardError("item lines must carry ap_lb and ep_lb")
        ap = _dec(fields["ap_lb"], "item ap_lb")
        ep = _dec(fields["ep_lb"], "item ep_lb")
        if ap <= 0 or ep <= 0 or ep > ap:
            raise CardError("item weights must satisfy 0 less than ep_lb at most ap_lb")
        parsed.append((item_id, ap, ep))
        total_ap += ap
        total_ep += ep
    if total_ep <= 0 or total_ap <= 0:
        raise CardError("total produce weight must be positive")
    yield_pct = total_ep / total_ap * Decimal(100)
    out = [
        ("invoice_total_cents", str(invoice)),
        ("total_ap_lb", _plain(total_ap)),
        ("total_ep_lb", _plain(total_ep)),
        ("yield_pct", _fixed(yield_pct, 2)),
        ("shrink_pct", _fixed(Decimal(100) - yield_pct, 2)),
        ("ep_cost_cents_per_lb", _fixed(Decimal(invoice) / total_ep, 2)),
    ]
    for item_id, ap, ep in parsed:
        item_cost = Decimal(invoice) * ap / total_ap
        out.append((f"item {item_id}", f"yield_pct={_fixed(ep / ap * Decimal(100), 2)} ep_cost_cents_per_lb={_fixed(item_cost / ep, 2)}"))
    return out, [row[0] for row in rows]


def _solve_deck(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    deck = _kv(_one(pairs, "deck"), "deck")
    framing = _kv(_one(pairs, "framing"), "framing")
    decking = _kv(_one(pairs, "decking"), "decking")
    piers = _kv(_one(pairs, "piers"), "piers")
    for key in ("length_ft", "width_ft"):
        if key not in deck:
            raise CardError("deck must carry length_ft and width_ft")
    for key in ("joist_oc_in", "beam_plies", "post_spacing_ft"):
        if key not in framing:
            raise CardError("framing must carry joist_oc_in, beam_plies and post_spacing_ft")
    for key in ("board_width_in", "waste_pct"):
        if key not in decking:
            raise CardError("decking must carry board_width_in and waste_pct")
    if "bags_per_post" not in piers:
        raise CardError("piers must carry bags_per_post")
    length = _dec(deck["length_ft"], "length_ft")
    width = _dec(deck["width_ft"], "width_ft")
    oc = _dec(framing["joist_oc_in"], "joist_oc_in")
    plies = _int(framing["beam_plies"], "beam_plies")
    post_spacing = _dec(framing["post_spacing_ft"], "post_spacing_ft")
    board_width = _dec(decking["board_width_in"], "board_width_in")
    waste = _dec(decking["waste_pct"], "waste_pct")
    bags = _int(piers["bags_per_post"], "bags_per_post")
    if min(length, width, oc, post_spacing, board_width) <= 0:
        raise CardError("deck dimensions, spacing and board width must be positive")
    if plies <= 0 or bags <= 0 or waste < 0:
        raise CardError("beam_plies and bags_per_post must be positive and waste_pct not negative")
    length_in = length * Decimal(12)
    width_in = width * Decimal(12)
    joists = _ceil(width_in / oc) + 1
    hangers = joists * 2
    board_rows = _ceil(width_in / board_width)
    decking_lf = Decimal(board_rows) * length
    decking_waste = decking_lf * (Decimal(1) + waste / Decimal(100))
    board_count = _ceil(decking_waste / length)
    posts = plies * (_ceil(length / post_spacing) + 1)
    pier_bags = posts * bags
    if hangers != joists * 2:
        raise CardError("hanger count must double the joist count")
    if Decimal(board_count) * length < decking_waste:
        raise CardError("board count must cover the waste-adjusted decking length")
    if pier_bags != posts * bags:
        raise CardError("pier bags must equal posts times bags_per_post")
    out = [
        ("joists", str(joists)),
        ("hangers", str(hangers)),
        ("board_rows", str(board_rows)),
        ("decking_lf", _plain(decking_lf)),
        ("decking_lf_waste", _fixed(decking_waste, 2)),
        ("board_count", str(board_count)),
        ("posts", str(posts)),
        ("beam_plies", str(plies)),
        ("pier_bags", str(pier_bags)),
    ]
    return out, []


def _solve_elec(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    box = _dec(_one(pairs, "box_cu_in"), "box_cu_in")
    if box <= 0:
        raise CardError("box_cu_in must be positive")
    raw = _one(pairs, "conductors")
    counts: dict[str, int] = {}
    for token in raw.split():
        gauge, sep, number = token.partition("=")
        if not sep or not gauge or not number:
            raise CardError("conductors must read AWG=COUNT pairs")
        if gauge not in CONDUCTOR_VOLUME:
            raise CardError("conductors must use AWG 14, 12, 10, 8, or 6")
        count = _int(number, "conductor count")
        if count <= 0:
            raise CardError("conductor counts must be positive")
        counts[gauge] = counts.get(gauge, 0) + count
    if not counts:
        raise CardError("conductors must list at least one gauge")
    fittings = _kv(_one(pairs, "fittings"), "fittings")
    clamps = _int(fittings.get("clamps", "0"), "clamps")
    devices = _int(fittings.get("devices", "0"), "devices")
    grounds = _int(fittings.get("grounds", "0"), "grounds")
    if min(clamps, devices, grounds) < 0:
        raise CardError("fittings counts must not be negative")
    conductor_vol = Decimal(0)
    for gauge, count in counts.items():
        conductor_vol += CONDUCTOR_VOLUME[gauge] * Decimal(count)
    largest = max(CONDUCTOR_VOLUME[gauge] for gauge in counts)
    clamp_vol = largest if clamps > 0 else Decimal(0)
    device_vol = largest * Decimal(2) if devices > 0 else Decimal(0)
    ground_vol = largest if grounds > 0 else Decimal(0)
    total = conductor_vol + clamp_vol + device_vol + ground_vol
    out = [
        ("box_cu_in", _plain(box)),
        ("conductor_vol", _fixed(conductor_vol, 2)),
        ("clamp_vol", _fixed(clamp_vol, 2)),
        ("device_vol", _fixed(device_vol, 2)),
        ("ground_vol", _fixed(ground_vol, 2)),
        ("total_cu_in", _fixed(total, 2)),
        ("fill_pct", _fixed(total / box * Decimal(100), 1)),
        ("verdict", "PASS" if total <= box else "FAIL"),
    ]
    return out, [_one(pairs, "box_cu_in"), *[token.split("=")[0] for token in raw.split()]]


def _solve_email(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    campaign = _one(pairs, "campaign")
    audience = _emails(_one(pairs, "audience"), "audience")
    suppress = _emails(_one(pairs, "suppress"), "suppress")
    unique: list[str] = []
    for email in audience:
        if email not in unique:
            unique.append(email)
    blocked = set(suppress)
    safe = [email for email in unique if email not in blocked]
    suppressed = len(unique) - len(safe)
    overlap = len(set(safe) & blocked)
    if suppressed + len(safe) != len(unique):
        raise CardError("safe and suppressed counts must tie out")
    out = [
        ("campaign", campaign),
        ("audience_unique", str(len(unique))),
        ("suppressed", str(suppressed)),
        ("safe_count", str(len(safe))),
        ("safe_emails", ",".join(safe) if safe else "NONE"),
        ("overlap", str(overlap)),
        ("verdict", "PASS" if overlap == 0 else "FAIL"),
    ]
    return out, [campaign]


def _solve_flsa(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    week = _one(pairs, "week")
    hours = _kv(_one(pairs, "hours"), "hours")
    if "regular" not in hours or "overtime" not in hours:
        raise CardError("hours must carry regular and overtime")
    regular = _int(hours["regular"], "regular hours")
    overtime = _int(hours["overtime"], "overtime hours")
    if regular < 0 or overtime < 0 or regular + overtime <= 0:
        raise CardError("hours must be non-negative and total positive")
    pay = _kv(_one(pairs, "pay"), "pay")
    if "base_rate_cents" not in pay or "bonus_cents" not in pay:
        raise CardError("pay must carry base_rate_cents and bonus_cents")
    base = _int(pay["base_rate_cents"], "base_rate_cents")
    bonus = _int(pay["bonus_cents"], "bonus_cents")
    if base < 0 or bonus < 0:
        raise CardError("base rate and bonus must not be negative")
    total_hours = regular + overtime
    straight = base * total_hours
    rate = Decimal(straight + bonus) / Decimal(total_hours)
    premium = _round_int(rate * Decimal("0.5") * Decimal(overtime))
    gross = straight + bonus + premium
    out = [
        ("week", week),
        ("total_hours", str(total_hours)),
        ("regular_rate_cents", _fixed(rate, 2)),
        ("straight_cents", str(straight)),
        ("bonus_cents", str(bonus)),
        ("ot_premium_cents", str(premium)),
        ("gross_cents", str(gross)),
    ]
    return out, [week]


def _solve_anim(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    grid = _kv(_one(pairs, "grid"), "grid")
    sheet = _kv(_one(pairs, "sheet"), "sheet")
    if "cell_px" not in grid or "fps" not in grid:
        raise CardError("grid must carry cell_px and fps")
    if "max_px" not in sheet or "format" not in sheet:
        raise CardError("sheet must carry max_px and format")
    cell = _int(grid["cell_px"], "cell_px")
    fps = _int(grid["fps"], "fps")
    max_px = _int(sheet["max_px"], "max_px")
    fmt = sheet["format"]
    if fmt not in SHEET_BPP:
        raise CardError("sheet format must be RGBA8, BC7, or RGB565")
    if cell <= 0 or fps <= 0 or max_px < cell:
        raise CardError("cell_px and fps must be positive and max_px at least cell_px")
    rows = _tagged(pairs, "state ")
    total = 0
    for state_id, value in rows:
        fields = _kv(value, "state " + state_id)
        if "frames" not in fields:
            raise CardError("state lines must carry frames")
        frames = _int(fields["frames"], "frames")
        if frames <= 0:
            raise CardError("frame counts must be positive")
        total += frames
    cells = (max_px // cell) ** 2
    sheets = (total + cells - 1) // cells
    bytes_per_frame = cell * cell * SHEET_BPP[fmt]
    vram = Decimal(total * bytes_per_frame) / Decimal(1024 * 1024)
    seconds = Decimal(total) / Decimal(fps)
    if sheets * cells < total:
        raise CardError("atlas sheet count must cover every frame")
    out = [
        ("total_frames", str(total)),
        ("cells_per_sheet", str(cells)),
        ("sheets", str(sheets)),
        ("bytes_per_frame", str(bytes_per_frame)),
        ("vram_mb", _fixed(vram, 2)),
        ("total_seconds", _fixed(seconds, 2)),
        ("format", fmt),
    ]
    return out, [row[0] for row in rows]


def _solve_input(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    required = [token.strip() for token in _one(pairs, "required").split(",") if token.strip()]
    if not required:
        raise CardError("required must list at least one action")
    bindings: dict[str, list[tuple[str, str, str]]] = {}
    for action, value in _tagged(pairs, "binding "):
        fields = _kv(value, "binding " + action)
        context = fields.get("context", "")
        if not context:
            raise CardError("every binding needs a context")
        bindings.setdefault(action, []).append((context, fields.get("keyboard", ""), fields.get("gamepad", "")))
    missing_keyboard = [action for action in required if not any(row[1] for row in bindings.get(action, []))]
    missing_gamepad = [action for action in required if not any(row[2] for row in bindings.get(action, []))]
    mapped = [action for action in required if bindings.get(action)]
    chords: dict[tuple[str, str, str], set[str]] = {}
    for action in required:
        for context, keyboard, gamepad in bindings.get(action, []):
            if keyboard:
                chords.setdefault(("keyboard", context, keyboard), set()).add(action)
            if gamepad:
                chords.setdefault(("gamepad", context, gamepad), set()).add(action)
    conflicts = sum(1 for actions in chords.values() if len(actions) > 1)
    verdict = "PASS" if not missing_keyboard and not missing_gamepad and conflicts == 0 else "FAIL"
    out = [
        ("required", str(len(required))),
        ("mapped", str(len(mapped))),
        ("missing_keyboard", ",".join(missing_keyboard) if missing_keyboard else "NONE"),
        ("missing_gamepad", ",".join(missing_gamepad) if missing_gamepad else "NONE"),
        ("conflicts", str(conflicts)),
        ("verdict", verdict),
    ]
    return out, required


def _solve_gradle(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    gradle = _kv(_one(pairs, "gradle"), "gradle")
    version = gradle.get("version", "")
    if not re.match(r"^\d+(?:[.]\d+)+$", version):
        raise CardError("gradle version must read like 8.7")
    rows = _tagged(pairs, "dep ")
    libs: list[tuple[str, str, str, str]] = []
    aliases: list[str] = []
    modules: list[str] = []
    versions: list[str] = []
    for alias, value in rows:
        match = DEP_RE.match(value.strip())
        if match is None:
            raise CardError("dep lines must read group/artifact/version")
        group, artifact, dep_version = match.groups()
        alias = _kebab(alias)
        if not alias:
            raise CardError("every dep needs a non-empty alias")
        libs.append((alias, group, artifact, dep_version))
        aliases.append(alias)
        modules.append(f"{group}:{artifact}")
        versions.append(dep_version)
    dup_aliases = sorted(alias for alias in set(aliases) if aliases.count(alias) > 1)
    dup_modules = sorted(module for module in set(modules) if modules.count(module) > 1)
    unique_versions = sorted(set(versions))
    out: list[tuple[str, str]] = [
        ("gradle_version", version),
        ("libraries", str(len(libs))),
        ("versions", str(len(unique_versions))),
        ("dup_aliases", ",".join(dup_aliases) if dup_aliases else "NONE"),
        ("dup_modules", ",".join(dup_modules) if dup_modules else "NONE"),
    ]
    for alias, group, artifact, dep_version in libs:
        out.append((f"library {alias}", f"module={group}:{artifact} version={dep_version}"))
    out.append(("verdict", "PASS" if not dup_aliases and not dup_modules else "FAIL"))
    return out, modules


def _solve_greenhouse(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    crop = _one(pairs, "crop")
    target = _kv(_one(pairs, "target"), "target")
    bench = _kv(_one(pairs, "bench"), "bench")
    if not {"plants", "germ_pct", "cell"} <= set(target):
        raise CardError("target must carry plants, germ_pct and cell")
    if "sqft_per_flat" not in bench:
        raise CardError("bench must carry sqft_per_flat")
    plants = _int(target["plants"], "plants")
    germ = _dec(target["germ_pct"], "germ_pct")
    cell = _int(target["cell"], "cell")
    sqft = _dec(bench["sqft_per_flat"], "sqft_per_flat")
    if plants <= 0 or not Decimal(0) < germ <= Decimal(100):
        raise CardError("plants must be positive and germ_pct inside 0 to 100")
    if cell not in GREEN_CELLS or sqft <= 0:
        raise CardError("cell must be 72 or 128 and sqft_per_flat positive")
    seeds = _ceil(Decimal(plants) * Decimal(100) / germ * Decimal("1.10"))
    flats = (seeds + cell - 1) // cell
    bench_sqft = Decimal(flats) * sqft
    if flats * cell < seeds:
        raise CardError("flat count must cover every seed")
    out = [
        ("crop", crop),
        ("target_plants", str(plants)),
        ("germ_pct", _plain(germ)),
        ("seeds", str(seeds)),
        ("cell", str(cell)),
        ("flats", str(flats)),
        ("bench_sqft", _fixed(bench_sqft, 2)),
        ("waste_seeds", str(seeds - plants)),
    ]
    return out, [crop]


def _solve_headcount(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    year = _int(_one(pairs, "year"), "year")
    if not 2000 <= year <= 2100:
        raise CardError("year must be four digits")
    rows = _tagged(pairs, "hire ")
    out: list[tuple[str, str]] = [("year", str(year))]
    dept_order: list[str] = []
    dept_totals: dict[str, int] = {}
    total = 0
    for dept, value in rows:
        fields = _kv(value, "hire " + dept)
        if not {"start", "salary_cents", "load_pct"} <= set(fields):
            raise CardError("hire lines must carry start, salary_cents and load_pct")
        start = _int(fields["start"], "start month")
        salary = _int(fields["salary_cents"], "salary_cents")
        load = _dec(fields["load_pct"], "load_pct")
        if not 1 <= start <= 12:
            raise CardError("start month must be 1 to 12")
        if salary < 0 or load < 0:
            raise CardError("salary and load must not be negative")
        months = 13 - start
        monthly = _round_int(Decimal(salary) / Decimal(12))
        loaded = _round_int(Decimal(monthly) * (Decimal(1) + load / Decimal(100)))
        annual = loaded * months
        if dept not in dept_totals:
            dept_order.append(dept)
            dept_totals[dept] = 0
        dept_totals[dept] += annual
        total += annual
        out.append((
            f"hire {dept}",
            f"months={months} monthly_cents={monthly} loaded_cents={loaded} annual_cents={annual}",
        ))
    for dept in dept_order:
        out.append((f"dept {dept}", f"annual_cents={dept_totals[dept]}"))
    if total != sum(dept_totals.values()):
        raise CardError("department totals must equal the company total")
    out.append(("total_annual_cents", str(total)))
    return out, dept_order


def _solve_home(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    replacement = _int(_one(pairs, "replacement_cents"), "replacement_cents")
    coverage = _int(_one(pairs, "coverage_cents"), "coverage_cents")
    loss = _kv(_one(pairs, "loss"), "loss")
    if "amount_cents" not in loss or "deductible_cents" not in loss:
        raise CardError("loss must carry amount_cents and deductible_cents")
    amount = _int(loss["amount_cents"], "loss amount_cents")
    deductible = _int(loss["deductible_cents"], "deductible_cents")
    if replacement <= 0 or coverage < 0 or amount < 0 or deductible < 0:
        raise CardError("replacement must be positive and the rest not negative")
    required = _round_int(Decimal(replacement) * Decimal("0.8"))
    compliant = coverage >= required
    ratio = Decimal(coverage) / Decimal(required) if required else Decimal(1)
    if compliant:
        payout = min(coverage, amount) - deductible
    else:
        payout = _round_int(Decimal(amount) * ratio) - deductible
    if payout < 0:
        payout = 0
    if payout > coverage:
        raise CardError("payout must not exceed the coverage limit")
    out = [
        ("replacement_cents", str(replacement)),
        ("coverage_cents", str(coverage)),
        ("required_cents", str(required)),
        ("compliant", "YES" if compliant else "NO"),
        ("penalty_pct", _fixed(ratio * Decimal(100), 2)),
        ("loss_cents", str(amount)),
        ("deductible_cents", str(deductible)),
        ("payout_cents", str(payout)),
    ]
    return out, []


def _solve_hotel(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    contract = _kv(_one(pairs, "contract"), "contract")
    terms = _kv(_one(pairs, "terms"), "terms")
    pickup = _kv(_one(pairs, "pickup"), "pickup")
    if not {"rooms_per_night", "nights", "rate_cents"} <= set(contract):
        raise CardError("contract must carry rooms_per_night, nights and rate_cents")
    if "attrition_pct" not in terms:
        raise CardError("terms must carry attrition_pct")
    rooms = _int(contract["rooms_per_night"], "rooms_per_night")
    nights = _int(contract["nights"], "nights")
    rate = _int(contract["rate_cents"], "rate_cents")
    attrition = _dec(terms["attrition_pct"], "attrition_pct")
    if rooms <= 0 or nights <= 0 or rate < 0 or not Decimal(0) <= attrition <= Decimal(100):
        raise CardError("contract must be positive and attrition_pct inside 0 to 100")
    counts: list[int] = []
    for index in range(1, nights + 1):
        key = f"n{index}"
        if key not in pickup:
            raise CardError("pickup must give one n1..nN count per night")
        count = _int(pickup[key], "pickup count")
        if not 0 <= count <= rooms:
            raise CardError("pickup counts must fall between 0 and rooms_per_night")
        counts.append(count)
    contracted = rooms * nights
    threshold = _ceil(Decimal(contracted) * attrition / Decimal(100))
    pickup_total = sum(counts)
    shortfall = max(0, threshold - pickup_total)
    fee = shortfall * rate
    out = [
        ("contracted_room_nights", str(contracted)),
        ("pickup_room_nights", str(pickup_total)),
        ("pickup_pct", _fixed(Decimal(pickup_total) / Decimal(contracted) * Decimal(100), 2)),
        ("threshold_room_nights", str(threshold)),
        ("shortfall_room_nights", str(shortfall)),
        ("attrition_fee_cents", str(fee)),
    ]
    for index, count in enumerate(counts, 1):
        out.append((f"night n{index}", _fixed(Decimal(count) / Decimal(rooms) * Decimal(100), 2)))
    return out, []


def _solve_injection(pairs: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    part = _kv(_one(pairs, "part"), "part")
    machine = _kv(_one(pairs, "machine"), "machine")
    tooling = _kv(_one(pairs, "tooling"), "tooling")
    if not {"grams", "cavities", "runner_grams", "resin_cents_per_kg"} <= set(part):
        raise CardError("part must carry grams, cavities, runner_grams and resin_cents_per_kg")
    if not {"rate_cents_per_hour", "cycle_s"} <= set(machine):
        raise CardError("machine must carry rate_cents_per_hour and cycle_s")
    if not {"cost_cents", "volume"} <= set(tooling):
        raise CardError("tooling must carry cost_cents and volume")
    grams = _dec(part["grams"], "grams")
    cavities = _int(part["cavities"], "cavities")
    runner = _dec(part["runner_grams"], "runner_grams")
    resin = _dec(part["resin_cents_per_kg"], "resin_cents_per_kg")
    rate = _dec(machine["rate_cents_per_hour"], "rate_cents_per_hour")
    cycle = _dec(machine["cycle_s"], "cycle_s")
    tool_cost = _dec(tooling["cost_cents"], "cost_cents")
    volume = _int(tooling["volume"], "volume")
    if grams <= 0 or cavities <= 0 or runner < 0 or resin < 0:
        raise CardError("part grams and cavities must be positive and runner and resin not negative")
    if rate < 0 or cycle <= 0 or tool_cost < 0 or volume <= 0:
        raise CardError("machine rate must not be negative, cycle positive, tooling cost not negative and volume positive")
    shots = (volume + cavities - 1) // cavities
    material_shot = (Decimal(cavities) * grams + runner) / Decimal(1000) * resin
    material_part = material_shot / Decimal(cavities)
    machine_shot = rate * cycle / Decimal(3600)
    machine_part = machine_shot / Decimal(cavities)
    tooling_part = tool_cost / Decimal(volume)
    unit = material_part + machine_part + tooling_part
    waste_pct = runner / (Decimal(cavities) * grams) * Decimal(100)
    out = [
        ("shots", str(shots)),
        ("material_cents_per_part", _fixed(material_part, 3)),
        ("machine_cents_per_part", _fixed(machine_part, 3)),
        ("tooling_cents_per_part", _fixed(tooling_part, 3)),
        ("unit_cost_cents", _fixed(unit, 3)),
        ("runner_waste_pct", _fixed(waste_pct, 2)),
    ]
    return out, []


SOLVERS = {
    "adc-lsb-quant-error-table": _solve_adc,
    "api-quota-overage-impact": _solve_api,
    "aql-sampling-plan-lookup": _solve_aql,
    "audiobook-acx-spec-audit": _solve_audio,
    "auto-policy-limits-audit": _solve_auto,
    "changelog-cve-release-check": _solve_cve,
    "cohort-ltv-retention-curve": _solve_cohort,
    "cold-storage-yield-shrink": _solve_cold,
    "deck-joist-footing-takeoff": _solve_deck,
    "electrical-box-fill-nec": _solve_elec,
    "email-list-suppression-sync": _solve_email,
    "flsa-overtime-regular-rate": _solve_flsa,
    "gamedev-anim-frame-budget": _solve_anim,
    "gamedev-input-rebind-audit": _solve_input,
    "gradle-version-catalog": _solve_gradle,
    "greenhouse-tray-seed-plan": _solve_greenhouse,
    "headcount-plan-budget-tie": _solve_headcount,
    "homeowners-coinsurance-calc": _solve_home,
    "hotel-room-block-pickup": _solve_hotel,
    "injection-mold-cycle-cost": _solve_injection,
}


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
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise CardError("task_id must be one of the twenty supported task ids")
    pairs = _parse_lines(card["lines"])
    matches = matched_tasks(pairs)
    if task_id not in matches:
        if len(matches) == 1:
            raise CardError(f"copied lines match {matches[0]} keys, set task_id to {matches[0]}")
        raise CardError("the lines do not match any supported task signature")
    answer, _ = SOLVERS[task_id](pairs)
    lines = [f"{label}: {value}" for label, value in answer]
    payload = {"task_id": task_id, "lines": lines}
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: Could not read the card file.")
        return 1
    try:
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}")
        return 1
    except Exception:
        print("FIX: The card could not be rendered.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
