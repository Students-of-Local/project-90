#!/usr/bin/env python3
"""Deterministic two-layer checker for the fin-gl-treasury-stock-cost-retire Project 90 skill.

Layer 1 (`runtime`) reads ONLY the candidate output. It proves the artifact is well formed
and internally consistent: exact key sets, task_id dispatch, ISO dates, sorted rows, exact
cent and unit precision, row arithmetic, and every task-specific total and tie-out. It never
reads the card, so any well-formed output from any case passes.

Layer 2 (`grade`) runs Layer 1, rebuilds the expected result from the case card with the
same deterministic rules, and dispatches on case["task_id"] to fifteen task-specific
grading functions that verify every expected field, cent total, and tie-out.
"""


from __future__ import annotations

import argparse
import calendar
import datetime
import json
import math
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CARD_KEYS = {"task_id", "as_of_date", "entity", "params", "records"}
TASK_IDS = (
    "fin-gl-treasury-stock-cost-retire",
    "fin-gl-warrant-liab-asc815-mtm",
    "fin-gl-safe-note-series-a-conv",
    "fin-gl-payroll-benefit-clearing",
    "fin-gl-401k-match-trueup-accrual",
    "fin-gl-sales-draw-recovery-je",
    "fin-gl-royalty-advance-recoup",
    "fin-gl-construction-poc-cie-bie",
    "fin-gl-oil-gas-jib-partner-bill",
    "fin-gl-crypto-asu2023-08-fv-je",
    "fin-gl-staking-reward-basis-je",
    "fin-gl-revolver-undrawn-fee-je",
    "fin-gl-asc250-prior-restate-je",
    "fin-gl-discontinued-ops-asc205",
    "fin-gl-restructuring-asc420-roll",
)
CENT = Decimal("0.01")
Q4 = Decimal("0.0001")
Q6 = Decimal("0.000001")
Q8 = Decimal("0.00000001")
MAX_MONEY = Decimal("1000000000")
ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONEY_RE = re.compile(r"^-?\d+(?:\.\d{1,6})?$")
NUMBER_RE = re.compile(r"^-?\d+(?:\.\d{1,8})?$")
INT_RE = re.compile(r"^-?\d+$")
PERIOD_RE = re.compile(r"^(\d{4})-(\d{2})$")
BENEFITS = ("medical", "dental", "401k", "hsa")
SAFE_KINDS = {"pre", "post"}


class CardError(Exception):
    """The card cannot be rendered; the student must re-emit it."""


def _date(text: str, label: str) -> datetime.date:
    match = ISO_RE.match(text.strip())
    if match is None:
        raise CardError(f"{label} must be an ISO YYYY-MM-DD date")
    try:
        return datetime.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as exc:
        raise CardError(f"{label} must be a real calendar date") from exc


def _money(text: str, label: str, *, allow_negative: bool = False) -> Decimal:
    value = text.strip().replace("$", "").replace(",", "").strip()
    if not MONEY_RE.match(value):
        raise CardError(f"{label} must be a plain amount such as 1234.56")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a plain amount such as 1234.56") from exc
    if not amount.is_finite() or amount.copy_abs() > MAX_MONEY:
        raise CardError(f"{label} is outside the allowed range")
    if amount < 0 and not allow_negative:
        raise CardError(f"{label} must not be negative")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _number(text: str, label: str, places: Decimal, *, minimum: Decimal | None = None, maximum: Decimal | None = None) -> Decimal:
    value = text.strip().replace(",", "").strip()
    if not NUMBER_RE.match(value):
        raise CardError(f"{label} must be a plain number")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a plain number") from exc
    if not amount.is_finite():
        raise CardError(f"{label} must be a finite number")
    if minimum is not None and amount < minimum:
        raise CardError(f"{label} is below the allowed minimum")
    if maximum is not None and amount > maximum:
        raise CardError(f"{label} exceeds the allowed maximum")
    return amount.quantize(places, rounding=ROUND_HALF_UP)


def _integer(text: str, label: str, *, minimum: int = 0) -> int:
    value = text.strip()
    if not INT_RE.match(value):
        raise CardError(f"{label} must be a whole number")
    number = int(value)
    if number < minimum:
        raise CardError(f"{label} is below the allowed minimum")
    return number


def _pct(text: str, label: str) -> Decimal:
    return _number(text, label, Q6, minimum=Decimal("0"), maximum=Decimal("100"))


def _price(text: str, label: str) -> Decimal:
    return _number(text, label, Q6, minimum=Decimal("0.000001"))


def _params(lines: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for index, line in enumerate(lines):
        text = line.strip()
        if not text:
            continue
        if "=" in text:
            key, value = text.split("=", 1)
        elif ":" in text:
            key, value = text.split(":", 1)
        else:
            raise CardError(f"params[{index}] must be a key=value line")
        key = key.strip().lower()
        if not key:
            raise CardError(f"params[{index}] has an empty key")
        if key in out:
            raise CardError(f"params[{index}] repeats a key")
        out[key] = value.strip()
    return out


def _require(params: dict[str, str], key: str) -> str:
    value = params.get(key)
    if value is None or not value:
        raise CardError(f"params must include {key}=<value>")
    return value


def _optional(params: dict[str, str], key: str, default: str) -> str:
    value = params.get(key)
    return default if value is None or not value else value


def _parts(record: str, label: str, count: int) -> list[str]:
    parts = [part.strip() for part in record.split("|")]
    if len(parts) != count:
        raise CardError(f"{label} must have {count} pipe-separated fields")
    return parts


def _tag_parts(record: str, label: str) -> tuple[str, list[str]]:
    parts = [part.strip() for part in record.split("|")]
    if not parts[0]:
        raise CardError(f"{label} has an empty tag")
    return parts[0].upper(), parts


def _money_number(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _q6_number(value: Decimal) -> float:
    return float(value.quantize(Q6, rounding=ROUND_HALF_UP))


def _q8_number(value: Decimal) -> float:
    return float(value.quantize(Q8, rounding=ROUND_HALF_UP))


def _q4_number(value: Decimal) -> float:
    return float(value.quantize(Q4, rounding=ROUND_HALF_UP))


def _sort_key(text: str) -> tuple[str, str]:
    return (text.casefold(), text)


def _normalize_card(raw: str) -> dict[str, object]:
    text = raw.strip()
    if not text:
        raise CardError("Input is empty; send one JSON task card.")
    try:
        card = json.loads(text)
    except ValueError as exc:
        raise CardError("Input must be one JSON object with the five card keys.") from exc
    if not isinstance(card, dict):
        raise CardError("Input must be one JSON object with the five card keys.")
    if set(card) != CARD_KEYS:
        raise CardError("Input must have exactly task_id, as_of_date, entity, params, and records.")
    task_id = card["task_id"]
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        raise CardError("task_id must be one of the fifteen supported GL task ids.")
    if not isinstance(card["as_of_date"], str):
        raise CardError("as_of_date must be an ISO YYYY-MM-DD string.")
    _date(card["as_of_date"], "as_of_date")
    entity = card["entity"]
    if not isinstance(entity, str) or not entity.strip():
        raise CardError("entity must be a non-empty string.")
    params = card["params"]
    records = card["records"]
    if not isinstance(params, list) or not all(isinstance(item, str) for item in params):
        raise CardError("params must be an array of strings.")
    if not isinstance(records, list) or not all(isinstance(item, str) for item in records):
        raise CardError("records must be an array of strings.")

    clean_params: list[str] = []
    routed: list[str] = []
    for item in params:
        line = item.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        if not line:
            continue
        if "|" in line:
            routed.append(line)
        else:
            clean_params.append(line)
    clean_records: list[str] = []
    seen: set[str] = set()
    for item in [*records, *routed]:
        line = item.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        if not line or line in seen:
            continue
        seen.add(line)
        clean_records.append(line)
    if not clean_records:
        raise CardError("records must hold at least one pipe-delimited record line.")
    return {
        "task_id": task_id,
        "as_of_date": card["as_of_date"].strip(),
        "entity": entity.strip(),
        "params": clean_params,
        "records": clean_records,
    }


def _detail(params: dict[str, str], key: str, places: Decimal, *, minimum: Decimal | None = None) -> Decimal:
    return _number(_require(params, key), f"params {key}", places, minimum=minimum)


def _solve_treasury(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    method = _require(params, "method").lower()
    if method not in {"fifo", "weighted_avg"}:
        raise CardError("params method must be fifo or weighted_avg")
    apic_balance = _money(_require(params, "apic_ts"), "params apic_ts")
    apic_begin = apic_balance
    lots: list[dict[str, object]] = []
    total_shares = 0
    total_cost = Decimal("0.00")
    shares_bought = 0
    cost_bought = Decimal("0.00")
    shares_disposed = 0
    cost_removed_total = Decimal("0.00")
    proceeds_total = Decimal("0.00")
    apic_charged = Decimal("0.00")
    apic_credited = Decimal("0.00")
    re_charged = Decimal("0.00")
    rows: list[dict[str, object]] = []
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "BUY":
            if len(parts) != 4:
                raise CardError(f"{label} BUY must have lot_id, shares, and total cost")
            lot_id = parts[1]
            shares = _integer(parts[2], f"{label} shares", minimum=1)
            cost = _money(parts[3], f"{label} cost")
            if not lot_id or lot_id in seen:
                raise CardError(f"{label} BUY needs a unique lot_id")
            seen.add(lot_id)
            lots.append({"lot_id": lot_id, "shares": shares, "cost": cost})
            total_shares += shares
            total_cost += cost
            shares_bought += shares
            cost_bought += cost
            continue
        if tag not in {"REISSUE", "RETIRE"}:
            raise CardError(f"{label} tag must be BUY, REISSUE, or RETIRE")
        if tag == "REISSUE":
            if len(parts) != 4:
                raise CardError(f"{label} REISSUE must have event_id, shares, and proceeds")
            proceeds = _money(parts[3], f"{label} proceeds")
        else:
            if len(parts) != 3:
                raise CardError(f"{label} RETIRE must have event_id and shares")
            proceeds = Decimal("0.00")
        event_id = parts[1]
        shares = _integer(parts[2], f"{label} shares", minimum=1)
        if not event_id or event_id in seen:
            raise CardError(f"{label} event needs a unique event_id")
        seen.add(event_id)
        if shares > total_shares:
            raise CardError(f"{label} disposes more shares than the treasury holds")
        if method == "fifo":
            cost_removed = Decimal("0.00")
            take_left = shares
            while take_left > 0:
                lot = lots[0]
                lot_shares = int(lot["shares"])  # type: ignore[arg-type]
                lot_cost = lot["cost"]
                assert isinstance(lot_cost, Decimal)
                take = min(take_left, lot_shares)
                if take == lot_shares:
                    take_cost = lot_cost
                else:
                    take_cost = (Decimal(take) * lot_cost / Decimal(lot_shares)).quantize(CENT, rounding=ROUND_HALF_UP)
                lot["shares"] = lot_shares - take
                lot["cost"] = lot_cost - take_cost
                if int(lot["shares"]) == 0:  # type: ignore[arg-type]
                    lots.pop(0)
                cost_removed += take_cost
                take_left -= take
        else:
            if shares == total_shares:
                cost_removed = total_cost
            else:
                cost_removed = (Decimal(shares) * total_cost / Decimal(total_shares)).quantize(CENT, rounding=ROUND_HALF_UP)
        total_shares -= shares
        total_cost -= cost_removed
        shares_disposed += shares
        cost_removed_total += cost_removed
        proceeds_total += proceeds
        if proceeds >= cost_removed:
            credit = proceeds - cost_removed
            apic_balance += credit
            apic_credited += credit
            apic_charge = Decimal("0.00")
            re_charge = Decimal("0.00")
        else:
            deficit = cost_removed - proceeds
            apic_charge = min(deficit, apic_balance)
            apic_balance -= apic_charge
            re_charge = deficit - apic_charge
        apic_charged += apic_charge
        re_charged += re_charge
        rows.append(
            {
                "event_id": event_id,
                "action": "reissue" if tag == "REISSUE" else "retire",
                "shares": shares,
                "cost_removed": _money_number(cost_removed),
                "proceeds": _money_number(proceeds),
                "apic_charge": _money_number(apic_charge),
                "re_charge": _money_number(re_charge),
                "apic_balance_after": _money_number(apic_balance),
            }
        )
    rows.sort(key=lambda row: _sort_key(str(row["event_id"])))
    totals = {
        "shares_bought": shares_bought,
        "shares_disposed": shares_disposed,
        "shares_remaining": total_shares,
        "cost_bought": _money_number(cost_bought),
        "cost_removed": _money_number(cost_removed_total),
        "cost_remaining": _money_number(total_cost),
        "apic_begin": _money_number(_money(_require(params, "apic_ts"), "params apic_ts")),
        "apic_charged": _money_number(apic_charged),
        "apic_credited": _money_number(apic_credited),
        "apic_end": _money_number(apic_balance),
        "re_charged": _money_number(re_charged),
        "proceeds_total": _money_number(proceeds_total),
    }
    proof = {
        "cost_tie": _money_number(cost_bought - cost_removed_total - total_cost),
        "apic_tie": _money_number(apic_begin + apic_credited - apic_charged - apic_balance),
        "shares_tie": _money_number(Decimal(shares_bought - shares_disposed - total_shares)),
    }
    return rows, totals, proof


def _normal_cdf(value: float) -> float:
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def _black_scholes(spot: float, strike: float, rate: float, dividend: float, vol: float, term: float) -> float:
    if vol <= 0 or term <= 0:
        return max(0.0, spot - strike)
    d1 = (math.log(spot / strike) + (rate - dividend + 0.5 * vol * vol) * term) / (vol * math.sqrt(term))
    d2 = d1 - vol * math.sqrt(term)
    price = spot * math.exp(-dividend * term) * _normal_cdf(d1) - strike * math.exp(-rate * term) * _normal_cdf(d2)
    return max(0.0, price)


def _solve_warrant(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    spot = float(_detail(params, "spot", Q6, minimum=Decimal("0.000001")))
    vol = float(_detail(params, "vol", Q6, minimum=Decimal("0.0001")))
    rate = float(_detail(params, "rate", Q6))
    dividend = float(_number(_optional(params, "dividend", "0"), "params dividend", Q6))
    warrants: dict[str, dict[str, object]] = {}
    exercised: dict[str, int] = {}
    order: list[str] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "WARRANT":
            if len(parts) != 6:
                raise CardError(f"{label} WARRANT must have id, shares, strike, term, and prior fair value")
            warrant_id = parts[1]
            if not warrant_id or warrant_id in warrants:
                raise CardError(f"{label} WARRANT needs a unique warrant_id")
            shares = _integer(parts[2], f"{label} shares", minimum=1)
            strike = _money(parts[3], f"{label} strike")
            term = _number(parts[4], f"{label} term", Q4, minimum=Decimal("0.0001"))
            prior = _money(parts[5], f"{label} prior fair value")
            warrants[warrant_id] = {"shares": shares, "strike": strike, "term": term, "prior": prior, "exercised": 0}
            exercised[warrant_id] = 0
            order.append(warrant_id)
        elif tag == "EXERCISE":
            if len(parts) != 3:
                raise CardError(f"{label} EXERCISE must have warrant_id and shares")
            warrant_id = parts[1]
            if warrant_id not in warrants:
                raise CardError(f"{label} EXERCISE must name an earlier WARRANT")
            shares = _integer(parts[2], f"{label} shares", minimum=1)
            warrants[warrant_id]["exercised"] = int(warrants[warrant_id]["exercised"]) + shares
        else:
            raise CardError(f"{label} tag must be WARRANT or EXERCISE")
    rows: list[dict[str, object]] = []
    prior_total = Decimal("0.00")
    fair_total = Decimal("0.00")
    change_total = Decimal("0.00")
    reclass_total = Decimal("0.00")
    ending_total = Decimal("0.00")
    shares_total = 0
    for warrant_id in order:
        item = warrants[warrant_id]
        shares = int(item["shares"])  # type: ignore[arg-type]
        strike_dec = item["strike"]
        term_dec = item["term"]
        prior_dec = item["prior"]
        assert isinstance(strike_dec, Decimal) and isinstance(term_dec, Decimal) and isinstance(prior_dec, Decimal)
        per_share = _black_scholes(spot, float(strike_dec), rate, dividend, vol, float(term_dec))
        fair_value = (Decimal(repr(per_share)) * shares).quantize(CENT, rounding=ROUND_HALF_UP)
        change = fair_value - prior_dec
        exercised_shares = int(item["exercised"])  # type: ignore[arg-type]
        if exercised_shares > shares:
            raise CardError(f"EXERCISE shares cannot exceed the warrant shares")
        reclass = (Decimal(repr(per_share)) * exercised_shares).quantize(CENT, rounding=ROUND_HALF_UP)
        ending = fair_value - reclass
        rows.append(
            {
                "warrant_id": warrant_id,
                "shares": shares,
                "strike": _money_number(strike_dec),
                "term_years": _q4_number(term_dec),
                "prior_fv": _money_number(prior_dec),
                "fair_value": _money_number(fair_value),
                "change": _money_number(change),
                "exercised_shares": exercised_shares,
                "reclass_to_equity": _money_number(reclass),
                "ending_liability": _money_number(ending),
            }
        )
        shares_total += shares
        prior_total += prior_dec
        fair_total += fair_value
        change_total += change
        reclass_total += reclass
        ending_total += ending
    rows.sort(key=lambda row: _sort_key(str(row["warrant_id"])))
    totals = {
        "shares_total": shares_total,
        "prior_fv_total": _money_number(prior_total),
        "fair_value_total": _money_number(fair_total),
        "change_total": _money_number(change_total),
        "reclass_total": _money_number(reclass_total),
        "ending_liability_total": _money_number(ending_total),
    }
    proof = {
        "change_tie": _money_number(fair_total - prior_total - change_total),
        "ending_tie": _money_number(fair_total - reclass_total - ending_total),
    }
    return rows, totals, proof


def _safe_cap_price(cap: Decimal, shares: Decimal, label: str) -> Decimal:
    if shares <= 0:
        raise CardError(f"{label} needs a positive pre-money share count")
    return (cap / shares).quantize(Q6, rounding=ROUND_HALF_UP)


def _solve_safe(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    pre_money_shares = _detail(params, "pre_money_shares", Q6, minimum=Decimal("0.000001"))
    investment = _money(_require(params, "series_a_investment"), "params series_a_investment")
    price = _detail(params, "series_a_price", Q6, minimum=Decimal("0.000001"))
    post_cap = _money(_require(params, "post_money_cap"), "params post_money_cap")
    safes: list[dict[str, object]] = []
    seen: set[str] = set()
    post_ratios: list[Decimal] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "SAFE" or len(parts) != 6:
            raise CardError(f"{label} must be SAFE|safe_id|pre_or_post|principal|cap|discount")
        safe_id = parts[1]
        kind = parts[2].lower()
        if not safe_id or safe_id in seen or kind not in SAFE_KINDS:
            raise CardError(f"{label} SAFE needs a unique id and kind pre or post")
        seen.add(safe_id)
        principal = _money(parts[3], f"{label} principal")
        cap = _money(parts[4], f"{label} cap")
        discount = _pct(parts[5], f"{label} discount")
        if cap <= 0:
            raise CardError(f"{label} cap must be positive")
        ratio = Decimal("0")
        if kind == "post":
            ratio = (principal / post_cap).quantize(Q8, rounding=ROUND_HALF_UP)
            post_ratios.append(ratio)
        safes.append({"safe_id": safe_id, "kind": kind, "principal": principal, "cap": cap, "discount": discount, "ratio": ratio})
    post_sum = sum(post_ratios, Decimal("0"))
    if post_sum >= 1:
        raise CardError("post-money SAFE ownership sums to 100 percent or more")
    rows: list[dict[str, object]] = []
    safe_shares_total = Decimal("0")
    for item in safes:
        principal = item["principal"]
        cap = item["cap"]
        discount = item["discount"]
        assert isinstance(principal, Decimal) and isinstance(cap, Decimal) and isinstance(discount, Decimal)
        if item["kind"] == "pre":
            cap_price = _safe_cap_price(cap, pre_money_shares, f"SAFE {item['safe_id']}")
            discount_price = (price * (Decimal("1") - discount / Decimal("100"))).quantize(Q6, rounding=ROUND_HALF_UP)
            conversion_price = min(cap_price, discount_price)
            shares = (principal / conversion_price).quantize(Q6, rounding=ROUND_HALF_UP)
            row_cap_price = _q6_number(cap_price)
            row_discount_price = _q6_number(discount_price)
            row_conversion_price = _q6_number(conversion_price)
        else:
            ratio = item["ratio"]
            assert isinstance(ratio, Decimal)
            shares = (pre_money_shares * ratio / (Decimal("1") - post_sum)).quantize(Q6, rounding=ROUND_HALF_UP)
            row_cap_price = 0.0
            row_discount_price = 0.0
            row_conversion_price = 0.0
        safe_shares_total += shares
        rows.append(
            {
                "holder_id": item["safe_id"],
                "kind": item["kind"],
                "principal": _money_number(principal),
                "cap_price": row_cap_price,
                "discount_price": row_discount_price,
                "conversion_price": row_conversion_price,
                "shares": _q6_number(shares),
                "ownership_pct": 0.0,
            }
        )
    series_a_shares = (investment / price).quantize(Q6, rounding=ROUND_HALF_UP)
    rows.append(
        {
            "holder_id": "series-a",
            "kind": "series_a",
            "principal": _money_number(investment),
            "cap_price": 0.0,
            "discount_price": 0.0,
            "conversion_price": _q6_number(price),
            "shares": _q6_number(series_a_shares),
            "ownership_pct": 0.0,
        }
    )
    total_shares = (pre_money_shares + safe_shares_total + series_a_shares).quantize(Q6, rounding=ROUND_HALF_UP)
    if total_shares <= 0:
        raise CardError("pro-forma shares must be positive")
    safe_pct = Decimal("0")
    series_pct = Decimal("0")
    for row in rows:
        shares = Decimal(str(row["shares"]))
        pct = (shares / total_shares * Decimal("100")).quantize(Q6, rounding=ROUND_HALF_UP)
        row["ownership_pct"] = _q6_number(pct)
        if row["kind"] == "series_a":
            series_pct += pct
        else:
            safe_pct += pct
    founders_pct = (Decimal("100") - safe_pct - series_pct).quantize(Q6, rounding=ROUND_HALF_UP)
    if founders_pct < 0:
        raise CardError("pro-forma ownership exceeds 100 percent")
    rows.sort(key=lambda row: _sort_key(str(row["holder_id"])))
    totals = {
        "pre_money_shares": _q6_number(pre_money_shares),
        "safe_shares": _q6_number(safe_shares_total),
        "series_a_shares": _q6_number(series_a_shares),
        "total_shares": _q6_number(total_shares),
        "safe_ownership_pct": _q6_number(safe_pct),
        "series_a_ownership_pct": _q6_number(series_pct),
        "founders_pct": _q6_number(founders_pct),
    }
    proof = {
        "shares_tie": _q6_number(pre_money_shares + safe_shares_total + series_a_shares - total_shares),
        "pct_tie": _q6_number(safe_pct + series_pct + founders_pct - Decimal("100")),
    }
    return rows, totals, proof


def _benefit_amounts(parts: list[str], label: str, start: int) -> list[Decimal]:
    return [_money(parts[start + offset], f"{label} {BENEFITS[offset]}") for offset in range(len(BENEFITS))]


def _solve_benefits(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    period = _require(params, "period")
    match = PERIOD_RE.match(period)
    if match is None:
        raise CardError("params period must be YYYY-MM")
    year, month = int(match.group(1)), int(match.group(2))
    try:
        days_in_month = calendar.monthrange(year, month)[1]
    except calendar.IllegalMonthError as exc:
        raise CardError("params period must be a real calendar month") from exc
    withheld = [Decimal("0.00") for _ in BENEFITS]
    employer_raw: list[dict[str, list[Decimal]]] = []
    cobra = [Decimal("0.00") for _ in BENEFITS]
    billed = [Decimal("0.00") for _ in BENEFITS]
    ach_total = Decimal("0.00")
    terms: dict[str, int] = {}
    seen_ach = False
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "DED":
            if len(parts) != 6:
                raise CardError(f"{label} DED must have employee_id and four benefit amounts")
            amounts = _benefit_amounts(parts, label, 2)
            for slot in range(len(BENEFITS)):
                withheld[slot] += amounts[slot]
        elif tag == "ER":
            if len(parts) != 6:
                raise CardError(f"{label} ER must have employee_id and four benefit amounts")
            amounts = _benefit_amounts(parts, label, 2)
            employer_raw.append({parts[1]: amounts})
        elif tag == "BILL":
            if len(parts) != 6:
                raise CardError(f"{label} BILL must have carrier and four benefit amounts")
            amounts = _benefit_amounts(parts, label, 2)
            for slot in range(len(BENEFITS)):
                billed[slot] += amounts[slot]
        elif tag == "COBRA":
            if len(parts) != 4:
                raise CardError(f"{label} COBRA must have employee_id, medical, and dental")
            cobra[0] += _money(parts[2], f"{label} medical")
            cobra[1] += _money(parts[3], f"{label} dental")
        elif tag == "TERM":
            if len(parts) != 3:
                raise CardError(f"{label} TERM must have employee_id and last day")
            term_date = _date(parts[2], f"{label} last day")
            if term_date.year != year or term_date.month != month:
                raise CardError(f"{label} TERM last day must fall in the period month")
            if parts[1] in terms:
                raise CardError(f"{label} TERM repeats an employee_id")
            terms[parts[1]] = term_date.day
        elif tag == "ACH":
            if len(parts) != 3:
                raise CardError(f"{label} ACH must have carrier and amount")
            ach_total += _money(parts[2], f"{label} amount")
            seen_ach = True
        else:
            raise CardError(f"{label} tag must be DED, ER, BILL, COBRA, TERM, or ACH")
    employer = [Decimal("0.00") for _ in BENEFITS]
    term_factor_seen: set[str] = set()
    for entry in employer_raw:
        for employee_id, amounts in entry.items():
            factor = Decimal("1")
            if employee_id in terms:
                factor = Decimal(terms[employee_id]) / Decimal(days_in_month)
                term_factor_seen.add(employee_id)
            for slot in range(len(BENEFITS)):
                employer[slot] += (amounts[slot] * factor).quantize(CENT, rounding=ROUND_HALF_UP)
    missing_terms = set(terms) - term_factor_seen
    if missing_terms:
        raise CardError("each TERM employee must have an ER line")
    rows: list[dict[str, object]] = []
    variance_total = Decimal("0.00")
    for slot, benefit in enumerate(BENEFITS):
        variance = withheld[slot] + employer[slot] + cobra[slot] - billed[slot]
        variance_total += variance
        rows.append(
            {
                "benefit": benefit,
                "withheld": _money_number(withheld[slot]),
                "employer": _money_number(employer[slot]),
                "cobra": _money_number(cobra[slot]),
                "billed": _money_number(billed[slot]),
                "variance": _money_number(variance),
            }
        )
    billed_sum = sum(billed, Decimal("0.00"))
    ach_variance = ach_total - billed_sum
    totals = {
        "withheld_total": _money_number(sum(withheld, Decimal("0.00"))),
        "employer_total": _money_number(sum(employer, Decimal("0.00"))),
        "cobra_total": _money_number(sum(cobra, Decimal("0.00"))),
        "billed_total": _money_number(billed_sum),
        "variance_total": _money_number(variance_total),
        "ach_total": _money_number(ach_total),
        "ach_variance": _money_number(ach_variance),
    }
    proof = {
        "variance_tie": _money_number(sum((Decimal(str(row["variance"])) for row in rows), Decimal("0.00")) - variance_total),
        "ach_tie": _money_number(ach_total - billed_sum - ach_variance),
    }
    return rows, totals, proof


def _solve_match(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    formula = _pct(_optional(params, "formula_pct", "4"), "params formula_pct")
    limit_text = params.get("comp_limit")
    limit = _money(limit_text, "params comp_limit") if limit_text else None
    employees: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    funded: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "EMP":
            if len(parts) != 4:
                raise CardError(f"{label} EMP must have employee_id, eligible comp, and YTD deferral")
            employee_id = parts[1]
            if not employee_id or employee_id in by_id:
                raise CardError(f"{label} EMP needs a unique employee_id")
            comp = _money(parts[2], f"{label} eligible comp")
            deferral = _money(parts[3], f"{label} YTD deferral")
            item = {"employee_id": employee_id, "comp": comp, "deferral": deferral}
            by_id[employee_id] = item
            employees.append(item)
            funded[employee_id] = Decimal("0.00")
        elif tag == "FUNDED":
            if len(parts) != 3:
                raise CardError(f"{label} FUNDED must have employee_id and match funded")
            if parts[1] not in by_id:
                raise CardError(f"{label} FUNDED must name an earlier EMP")
            funded[parts[1]] += _money(parts[2], f"{label} funded")
        else:
            raise CardError(f"{label} tag must be EMP or FUNDED")
    rows: list[dict[str, object]] = []
    comp_total = Decimal("0.00")
    deferral_total = Decimal("0.00")
    match_total = Decimal("0.00")
    funded_total = Decimal("0.00")
    true_up_total = Decimal("0.00")
    excess_total = Decimal("0.00")
    for item in employees:
        comp = item["comp"]
        deferral = item["deferral"]
        assert isinstance(comp, Decimal) and isinstance(deferral, Decimal)
        eligible = comp if limit is None else min(comp, limit)
        annual_match = min(deferral, (eligible * formula / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP))
        got = funded[str(item["employee_id"])]
        true_up = max(Decimal("0.00"), annual_match - got)
        excess = max(Decimal("0.00"), got - annual_match)
        rows.append(
            {
                "employee_id": item["employee_id"],
                "comp": _money_number(comp),
                "deferral": _money_number(deferral),
                "annual_match": _money_number(annual_match),
                "funded": _money_number(got),
                "true_up": _money_number(true_up),
            }
        )
        comp_total += comp
        deferral_total += deferral
        match_total += annual_match
        funded_total += got
        true_up_total += true_up
        excess_total += excess
    rows.sort(key=lambda row: _sort_key(str(row["employee_id"])))
    totals = {
        "comp_total": _money_number(comp_total),
        "deferral_total": _money_number(deferral_total),
        "match_total": _money_number(match_total),
        "funded_total": _money_number(funded_total),
        "true_up_total": _money_number(true_up_total),
        "excess_total": _money_number(excess_total),
    }
    row_match = sum((Decimal(str(row["annual_match"])) for row in rows), Decimal("0.00"))
    proof = {
        "true_up_tie": _money_number(match_total - funded_total - true_up_total + excess_total),
        "match_tie": _money_number(row_match - match_total),
    }
    return rows, totals, proof


def _solve_draw(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    reps: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    commissions: dict[str, Decimal] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "REP":
            if len(parts) != 4:
                raise CardError(f"{label} REP must have rep_id, draw balance, and status")
            rep_id = parts[1]
            status = parts[3].lower()
            if not rep_id or rep_id in by_id or status not in {"active", "terminated"}:
                raise CardError(f"{label} REP needs a unique id and status active or terminated")
            item = {"rep_id": rep_id, "draw": _money(parts[2], f"{label} draw"), "status": status}
            by_id[rep_id] = item
            reps.append(item)
            commissions[rep_id] = Decimal("0.00")
        elif tag == "COMM":
            if len(parts) != 3:
                raise CardError(f"{label} COMM must have rep_id and earned commission")
            if parts[1] not in by_id:
                raise CardError(f"{label} COMM must name an earlier REP")
            commissions[parts[1]] += _money(parts[2], f"{label} commission")
        else:
            raise CardError(f"{label} tag must be REP or COMM")
    rows: list[dict[str, object]] = []
    begin_total = Decimal("0.00")
    commission_total = Decimal("0.00")
    applied_total = Decimal("0.00")
    paid_total = Decimal("0.00")
    writeoff_total = Decimal("0.00")
    end_total = Decimal("0.00")
    for item in reps:
        begin = item["draw"]
        assert isinstance(begin, Decimal)
        earned = commissions[str(item["rep_id"])]
        applied = min(begin, earned)
        paid = earned - applied
        writeoff = (begin - applied) if item["status"] == "terminated" else Decimal("0.00")
        ending = begin - applied - writeoff
        rows.append(
            {
                "rep_id": item["rep_id"],
                "status": item["status"],
                "draw_begin": _money_number(begin),
                "commission": _money_number(earned),
                "applied": _money_number(applied),
                "paid": _money_number(paid),
                "writeoff": _money_number(writeoff),
                "draw_end": _money_number(ending),
            }
        )
        begin_total += begin
        commission_total += earned
        applied_total += applied
        paid_total += paid
        writeoff_total += writeoff
        end_total += ending
    rows.sort(key=lambda row: _sort_key(str(row["rep_id"])))
    totals = {
        "draw_begin_total": _money_number(begin_total),
        "commission_total": _money_number(commission_total),
        "applied_total": _money_number(applied_total),
        "paid_total": _money_number(paid_total),
        "writeoff_total": _money_number(writeoff_total),
        "draw_end_total": _money_number(end_total),
    }
    proof = {
        "draw_tie": _money_number(begin_total - applied_total - writeoff_total - end_total),
        "comm_tie": _money_number(commission_total - applied_total - paid_total),
    }
    return rows, totals, proof


def _solve_royalty(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    authors: dict[str, dict[str, object]] = {}
    order: list[str] = []
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "ADV":
            if len(parts) != 3:
                raise CardError(f"{label} ADV must have author_id and advance")
            author_id = parts[1]
            if not author_id or author_id in authors:
                raise CardError(f"{label} ADV needs a unique author_id")
            authors[author_id] = {
                "advance": _money(parts[2], f"{label} advance"),
                "earned": Decimal("0.00"),
                "recouped": Decimal("0.00"),
                "expense": Decimal("0.00"),
                "forecast": Decimal("0.00"),
            }
            order.append(author_id)
    if not order:
        raise CardError("records must include at least one ADV line")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "ADV":
            continue
        if tag == "EARN":
            if len(parts) != 3:
                raise CardError(f"{label} EARN must have author_id and royalty")
            author = authors.get(parts[1])
            if author is None:
                raise CardError(f"{label} EARN must name an ADV author")
            amount = _money(parts[2], f"{label} royalty")
            author["earned"] = author["earned"] + amount  # type: ignore[operator]
            remaining = author["advance"] - author["recouped"]  # type: ignore[operator]
            assert isinstance(remaining, Decimal)
            recoup = min(remaining, amount)
            author["recouped"] = author["recouped"] + recoup  # type: ignore[operator]
            author["expense"] = author["expense"] + (amount - recoup)  # type: ignore[operator]
        elif tag == "FORECAST":
            if len(parts) != 3:
                raise CardError(f"{label} FORECAST must have author_id and amount")
            author = authors.get(parts[1])
            if author is None:
                raise CardError(f"{label} FORECAST must name an ADV author")
            author["forecast"] = _money(parts[2], f"{label} forecast")
        else:
            raise CardError(f"{label} tag must be ADV, EARN, or FORECAST")
    rows: list[dict[str, object]] = []
    advance_total = Decimal("0.00")
    earned_total = Decimal("0.00")
    recouped_total = Decimal("0.00")
    expense_total = Decimal("0.00")
    remaining_total = Decimal("0.00")
    impairment_total = Decimal("0.00")
    ending_total = Decimal("0.00")
    for author_id in order:
        author = authors[author_id]
        advance = author["advance"]
        earned = author["earned"]
        recouped = author["recouped"]
        expense = author["expense"]
        forecast = author["forecast"]
        assert isinstance(advance, Decimal) and isinstance(earned, Decimal)
        assert isinstance(recouped, Decimal) and isinstance(expense, Decimal) and isinstance(forecast, Decimal)
        remaining = advance - recouped
        impairment = max(Decimal("0.00"), remaining - forecast)
        ending = remaining - impairment
        rows.append(
            {
                "author_id": author_id,
                "advance": _money_number(advance),
                "earned": _money_number(earned),
                "recouped": _money_number(recouped),
                "expense_recognized": _money_number(expense),
                "remaining": _money_number(remaining),
                "impairment": _money_number(impairment),
                "ending_asset": _money_number(ending),
            }
        )
        advance_total += advance
        earned_total += earned
        recouped_total += recouped
        expense_total += expense
        remaining_total += remaining
        impairment_total += impairment
        ending_total += ending
    rows.sort(key=lambda row: _sort_key(str(row["author_id"])))
    totals = {
        "advance_total": _money_number(advance_total),
        "earned_total": _money_number(earned_total),
        "recouped_total": _money_number(recouped_total),
        "expense_total": _money_number(expense_total),
        "remaining_total": _money_number(remaining_total),
        "impairment_total": _money_number(impairment_total),
        "ending_asset_total": _money_number(ending_total),
    }
    proof = {
        "asset_tie": _money_number(advance_total - recouped_total - impairment_total - ending_total),
        "earned_tie": _money_number(earned_total - recouped_total - expense_total),
    }
    return rows, totals, proof


def _solve_poc(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    jobs: list[dict[str, object]] = []
    seen: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "JOB" or len(parts) != 6:
            raise CardError(f"{label} must be JOB|job_id|contract|incurred|etc|billings")
        job_id = parts[1]
        if not job_id or job_id in seen:
            raise CardError(f"{label} JOB needs a unique job_id")
        seen.add(job_id)
        contract = _money(parts[2], f"{label} contract")
        incurred = _money(parts[3], f"{label} incurred")
        etc = _money(parts[4], f"{label} etc")
        billings = _money(parts[5], f"{label} billings")
        if incurred + etc <= 0:
            raise CardError(f"{label} incurred plus ETC must be positive")
        jobs.append({"job_id": job_id, "contract": contract, "incurred": incurred, "etc": etc, "billings": billings})
    rows: list[dict[str, object]] = []
    contract_total = Decimal("0.00")
    incurred_total = Decimal("0.00")
    etc_total = Decimal("0.00")
    earned_total = Decimal("0.00")
    billings_total = Decimal("0.00")
    cie_total = Decimal("0.00")
    bie_total = Decimal("0.00")
    for job in jobs:
        contract = job["contract"]
        incurred = job["incurred"]
        etc = job["etc"]
        billings = job["billings"]
        assert isinstance(contract, Decimal) and isinstance(incurred, Decimal)
        assert isinstance(etc, Decimal) and isinstance(billings, Decimal)
        pct = (incurred / (incurred + etc) * Decimal("100")).quantize(Q6, rounding=ROUND_HALF_UP)
        earned = (contract * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        cie = max(Decimal("0.00"), earned - billings)
        bie = max(Decimal("0.00"), billings - earned)
        rows.append(
            {
                "job_id": job["job_id"],
                "contract": _money_number(contract),
                "incurred": _money_number(incurred),
                "etc": _money_number(etc),
                "pct_complete": _q6_number(pct),
                "earned_revenue": _money_number(earned),
                "billings": _money_number(billings),
                "cie": _money_number(cie),
                "bie": _money_number(bie),
            }
        )
        contract_total += contract
        incurred_total += incurred
        etc_total += etc
        earned_total += earned
        billings_total += billings
        cie_total += cie
        bie_total += bie
    rows.sort(key=lambda row: _sort_key(str(row["job_id"])))
    totals = {
        "contract_total": _money_number(contract_total),
        "incurred_total": _money_number(incurred_total),
        "etc_total": _money_number(etc_total),
        "earned_total": _money_number(earned_total),
        "billings_total": _money_number(billings_total),
        "cie_total": _money_number(cie_total),
        "bie_total": _money_number(bie_total),
    }
    proof = {
        "revenue_tie": _money_number(earned_total - billings_total - cie_total + bie_total),
        "cie_tie": _money_number(sum((Decimal(str(row["cie"])) for row in rows), Decimal("0.00")) - cie_total),
    }
    return rows, totals, proof


def _solve_jib(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    severance = _pct(_optional(params, "severance_pct", "0"), "params severance_pct")
    partners: dict[str, Decimal] = {}
    costs = Decimal("0.00")
    copas = Decimal("0.00")
    revenue_gross = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "WI":
            if len(parts) != 3:
                raise CardError(f"{label} WI must have partner and percent")
            if not parts[1] or parts[1] in partners:
                raise CardError(f"{label} WI needs a unique partner")
            partners[parts[1]] = _pct(parts[2], f"{label} percent")
        elif tag == "COST":
            if len(parts) != 4:
                raise CardError(f"{label} COST must have well, lease operating, and capex")
            costs += _money(parts[2], f"{label} lease operating")
            costs += _money(parts[3], f"{label} capex")
        elif tag == "REV":
            if len(parts) != 3:
                raise CardError(f"{label} REV must have well and revenue")
            revenue_gross += _money(parts[2], f"{label} revenue")
        elif tag == "COPAS":
            if len(parts) != 3:
                raise CardError(f"{label} COPAS must have well and overhead")
            copas += _money(parts[2], f"{label} overhead")
        else:
            raise CardError(f"{label} tag must be WI, COST, REV, or COPAS")
    if not partners:
        raise CardError("records must include at least one WI line")
    pct_total = sum(partners.values(), Decimal("0"))
    if pct_total.quantize(Q6, rounding=ROUND_HALF_UP) != Decimal("100.000000"):
        raise CardError("working-interest percentages must sum to 100")
    cost_total = costs + copas
    revenue_net = (revenue_gross * (Decimal("1") - severance / Decimal("100"))).quantize(CENT, rounding=ROUND_HALF_UP)
    operator = sorted(partners, key=lambda name: (-partners[name], _sort_key(name)))[0]
    cost_shares: dict[str, Decimal] = {}
    revenue_shares: dict[str, Decimal] = {}
    for partner, pct in partners.items():
        cost_shares[partner] = (cost_total * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        revenue_shares[partner] = (revenue_net * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    cost_shares[operator] += cost_total - sum(cost_shares.values(), Decimal("0.00"))
    revenue_shares[operator] += revenue_net - sum(revenue_shares.values(), Decimal("0.00"))
    rows: list[dict[str, object]] = []
    cost_alloc = Decimal("0.00")
    revenue_alloc = Decimal("0.00")
    net_due = Decimal("0.00")
    for partner in sorted(partners, key=_sort_key):
        due = cost_shares[partner] - revenue_shares[partner]
        rows.append(
            {
                "partner": partner,
                "wi_pct": _q6_number(partners[partner]),
                "cost_share": _money_number(cost_shares[partner]),
                "revenue_share": _money_number(revenue_shares[partner]),
                "net_due": _money_number(due),
            }
        )
        cost_alloc += cost_shares[partner]
        revenue_alloc += revenue_shares[partner]
        net_due += due
    totals = {
        "cost_total": _money_number(cost_total),
        "revenue_net_total": _money_number(revenue_net),
        "copas_total": _money_number(copas),
        "cost_alloc_total": _money_number(cost_alloc),
        "revenue_alloc_total": _money_number(revenue_alloc),
        "net_due_total": _money_number(net_due),
    }
    proof = {
        "cost_alloc_tie": _money_number(cost_alloc - cost_total),
        "rev_alloc_tie": _money_number(revenue_alloc - revenue_net),
        "net_tie": _money_number(cost_alloc - revenue_alloc - net_due),
    }
    return rows, totals, proof


def _solve_crypto(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    assets: dict[str, dict[str, object]] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag not in {"PRIOR", "BUY", "SELL"}:
            raise CardError(f"{label} tag must be PRIOR, BUY, or SELL")
        asset = parts[1].upper() if len(parts) > 1 else ""
        if asset not in {"BTC", "ETH"}:
            raise CardError(f"{label} asset must be BTC or ETH")
        item = assets.get(asset)
        if item is None:
            item = {"prior": Decimal("0.00"), "units": Decimal("0"), "cost": Decimal("0.00"), "sale_gain": Decimal("0.00")}
            assets[asset] = item
        if tag == "PRIOR":
            if len(parts) != 3:
                raise CardError(f"{label} PRIOR must have asset and cumulative adjustment")
            item["prior"] = _money(parts[2], f"{label} prior adjustment", allow_negative=True)
        elif tag == "BUY":
            if len(parts) != 4:
                raise CardError(f"{label} BUY must have asset, units, and total cost")
            units = _number(parts[2], f"{label} units", Q8, minimum=Decimal("0.00000001"))
            cost = _money(parts[3], f"{label} cost")
            item["units"] = item["units"] + units  # type: ignore[operator]
            item["cost"] = item["cost"] + cost  # type: ignore[operator]
        else:
            if len(parts) != 4:
                raise CardError(f"{label} SELL must have asset, units, and proceeds")
            units_sold = _number(parts[2], f"{label} units", Q8, minimum=Decimal("0.00000001"))
            proceeds = _money(parts[3], f"{label} proceeds")
            held = item["units"]
            cost_held = item["cost"]
            assert isinstance(held, Decimal) and isinstance(cost_held, Decimal)
            if units_sold > held:
                raise CardError(f"{label} SELL exceeds the units held")
            if units_sold == held:
                cost_removed = cost_held
            else:
                cost_removed = (units_sold * cost_held / held).quantize(CENT, rounding=ROUND_HALF_UP)
            item["units"] = held - units_sold
            item["cost"] = cost_held - cost_removed
            item["sale_gain"] = item["sale_gain"] + (proceeds - cost_removed)  # type: ignore[operator]
    rows: list[dict[str, object]] = []
    cost_total = Decimal("0.00")
    fair_total = Decimal("0.00")
    adj_total = Decimal("0.00")
    change_total = Decimal("0.00")
    gain_total = Decimal("0.00")
    impact_total = Decimal("0.00")
    for asset in sorted(assets, key=_sort_key):
        item = assets[asset]
        price = _price(_require(params, f"price.{asset.lower()}"), f"params price.{asset.lower()}")
        units = item["units"]
        cost = item["cost"]
        prior = item["prior"]
        sale_gain = item["sale_gain"]
        assert isinstance(units, Decimal) and isinstance(cost, Decimal)
        assert isinstance(prior, Decimal) and isinstance(sale_gain, Decimal)
        fair_value = (units * price).quantize(CENT, rounding=ROUND_HALF_UP)
        cumulative = fair_value - cost
        change = cumulative - prior
        impact = change + sale_gain
        rows.append(
            {
                "asset": asset,
                "units_end": _q8_number(units),
                "cost_basis": _money_number(cost),
                "price": _money_number(price),
                "fair_value": _money_number(fair_value),
                "prior_adj": _money_number(prior),
                "fv_change": _money_number(change),
                "sale_gain": _money_number(sale_gain),
                "ni_impact": _money_number(impact),
            }
        )
        cost_total += cost
        fair_total += fair_value
        adj_total += cumulative
        change_total += change
        gain_total += sale_gain
        impact_total += impact
    totals = {
        "cost_total": _money_number(cost_total),
        "fair_value_total": _money_number(fair_total),
        "cum_adj_total": _money_number(adj_total),
        "fv_change_total": _money_number(change_total),
        "sale_gain_total": _money_number(gain_total),
        "ni_impact_total": _money_number(impact_total),
    }
    proof = {
        "fv_tie": _money_number(fair_total - cost_total - adj_total),
        "ni_tie": _money_number(change_total + gain_total - impact_total),
    }
    return rows, totals, proof


def _solve_staking(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    rows: list[dict[str, object]] = []
    seen: set[str] = set()
    income_total = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "EPOCH" or len(parts) != 5:
            raise CardError(f"{label} must be EPOCH|epoch_id|asset|units|price")
        epoch_id = parts[1]
        asset = parts[2].upper()
        if not epoch_id or epoch_id in seen or not asset:
            raise CardError(f"{label} EPOCH needs a unique epoch_id and an asset")
        seen.add(epoch_id)
        units = _number(parts[3], f"{label} units", Q8, minimum=Decimal("0.00000001"))
        price = _price(parts[4], f"{label} price")
        income = (units * price).quantize(CENT, rounding=ROUND_HALF_UP)
        rows.append(
            {
                "epoch_id": epoch_id,
                "asset": asset,
                "units": _q8_number(units),
                "price": _q6_number(price),
                "income": _money_number(income),
                "lot_basis": _money_number(income),
            }
        )
        income_total += income
    rows.sort(key=lambda row: _sort_key(str(row["epoch_id"])))
    totals = {
        "income_total": _money_number(income_total),
        "lot_basis_total": _money_number(income_total),
        "lot_count": len(rows),
    }
    proof = {
        "income_tie": _money_number(sum((Decimal(str(row["income"])) for row in rows), Decimal("0.00")) - income_total),
        "basis_tie": _money_number(sum((Decimal(str(row["lot_basis"])) for row in rows), Decimal("0.00")) - income_total),
    }
    return rows, totals, proof


def _solve_revolver(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    facility = _money(_require(params, "facility"), "params facility")
    spread = _number(_require(params, "spread_bps"), "params spread_bps", Q6, minimum=Decimal("0"))
    commitment_bps = _number(_require(params, "commit_bps"), "params commit_bps", Q6, minimum=Decimal("0"))
    lc_bps = _number(_optional(params, "lc_fee_bps", "0"), "params lc_fee_bps", Q6, minimum=Decimal("0"))
    upfront = _money(_optional(params, "upfront_fee", "0"), "params upfront_fee")
    amort_days = _integer(_optional(params, "amort_days", "360"), "params amort_days", minimum=1)
    lc_total = Decimal("0.00")
    days: list[dict[str, object]] = []
    seen_lc: set[str] = set()
    seen_dates: set[str] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "LC":
            if len(parts) != 3:
                raise CardError(f"{label} LC must have lc_id and amount")
            if not parts[1] or parts[1] in seen_lc:
                raise CardError(f"{label} LC needs a unique lc_id")
            seen_lc.add(parts[1])
            lc_total += _money(parts[2], f"{label} amount")
        elif tag == "DAY":
            if len(parts) != 3:
                raise CardError(f"{label} DAY must have date and drawn balance")
            day = _date(parts[1], f"{label} date")
            if parts[1] in seen_dates:
                raise CardError(f"{label} DAY repeats a date")
            seen_dates.add(parts[1])
            days.append({"date": day, "drawn": _money(parts[2], f"{label} drawn")})
        else:
            raise CardError(f"{label} tag must be DAY or LC")
    if not days:
        raise CardError("records must include at least one DAY line")
    rate = Decimal("10000")
    day_count = Decimal(len(days))
    rows: list[dict[str, object]] = []
    interest_total = Decimal("0.00")
    commitment_total = Decimal("0.00")
    for item in sorted(days, key=lambda entry: entry["date"]):  # type: ignore[arg-type,return-value]
        drawn = item["drawn"]
        assert isinstance(drawn, Decimal)
        available = facility - drawn - lc_total
        if available < 0:
            raise CardError("drawn plus letters of credit exceed the facility")
        interest = (drawn * spread / rate / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP)
        commitment = (available * commitment_bps / rate / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP)
        rows.append(
            {
                "date": item["date"].isoformat(),  # type: ignore[union-attr]
                "drawn": _money_number(drawn),
                "lc_total": _money_number(lc_total),
                "available": _money_number(available),
                "interest": _money_number(interest),
                "commitment": _money_number(commitment),
            }
        )
        interest_total += interest
        commitment_total += commitment
    lc_fee = (lc_total * lc_bps / rate * day_count / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP)
    upfront_amort = (upfront * day_count / Decimal(amort_days)).quantize(CENT, rounding=ROUND_HALF_UP)
    total_expense = interest_total + commitment_total + lc_fee + upfront_amort
    totals = {
        "days": len(rows),
        "facility": _money_number(facility),
        "spread_bps": _q6_number(spread),
        "commit_bps": _q6_number(commitment_bps),
        "lc_fee_bps": _q6_number(lc_bps),
        "interest_total": _money_number(interest_total),
        "commitment_total": _money_number(commitment_total),
        "lc_fee_total": _money_number(lc_fee),
        "upfront_amort_total": _money_number(upfront_amort),
        "total_expense": _money_number(total_expense),
    }
    proof = {
        "interest_tie": _money_number(sum((Decimal(str(row["interest"])) for row in rows), Decimal("0.00")) - interest_total),
        "commitment_tie": _money_number(sum((Decimal(str(row["commitment"])) for row in rows), Decimal("0.00")) - commitment_total),
        "expense_tie": _money_number(interest_total + commitment_total + lc_fee + upfront_amort - total_expense),
    }
    return rows, totals, proof


def _solve_restate(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    tax_rate = _pct(_require(params, "tax_rate"), "params tax_rate")
    re_reported = _money(_require(params, "re_reported"), "params re_reported", allow_negative=True)
    errors: list[dict[str, object]] = []
    seen_years: set[int] = set()
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "ERR" or len(parts) != 3:
            raise CardError(f"{label} must be ERR|year|pre_tax_impact")
        year = _integer(parts[1], f"{label} year", minimum=1900)
        if year in seen_years:
            raise CardError(f"{label} ERR repeats a year")
        seen_years.add(year)
        errors.append({"year": year, "pre_tax": _money(parts[2], f"{label} impact", allow_negative=True)})
    rows: list[dict[str, object]] = []
    pre_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    net_total = Decimal("0.00")
    for item in sorted(errors, key=lambda entry: int(entry["year"])):  # type: ignore[arg-type,return-value]
        pre = item["pre_tax"]
        assert isinstance(pre, Decimal)
        net = (pre * (Decimal("1") - tax_rate / Decimal("100"))).quantize(CENT, rounding=ROUND_HALF_UP)
        tax = pre - net
        rows.append({"year": item["year"], "pre_tax": _money_number(pre), "tax": _money_number(tax), "net": _money_number(net)})
        pre_total += pre
        tax_total += tax
        net_total += net
    re_adjustment = -net_total
    re_restated = re_reported + re_adjustment
    totals = {
        "pre_tax_total": _money_number(pre_total),
        "tax_total": _money_number(tax_total),
        "net_total": _money_number(net_total),
        "re_reported": _money_number(re_reported),
        "re_adjustment": _money_number(re_adjustment),
        "re_restated": _money_number(re_restated),
    }
    proof = {
        "net_tie": _money_number(pre_total - tax_total - net_total),
        "re_tie": _money_number(re_reported + re_adjustment - re_restated),
    }
    return rows, totals, proof


def _solve_discontinued(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    params = _params(card["params"])  # type: ignore[arg-type]
    tax_rate = _pct(_require(params, "tax_rate"), "params tax_rate")
    continuing = _money(_require(params, "continuing_pretax"), "params continuing_pretax", allow_negative=True)
    rows: list[dict[str, object]] = []
    seen: set[str] = set()
    discont_pretax = Decimal("0.00")
    discont_tax = Decimal("0.00")
    discont_net = Decimal("0.00")
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "COMP" or len(parts) != 7:
            raise CardError(f"{label} must be COMP|component|revenue|expenses|impairment|disposal|tx_costs")
        component = parts[1]
        if not component or component in seen:
            raise CardError(f"{label} COMP needs a unique component")
        seen.add(component)
        revenue = _money(parts[2], f"{label} revenue")
        expenses = _money(parts[3], f"{label} expenses", allow_negative=True)
        impairment = _money(parts[4], f"{label} impairment")
        disposal = _money(parts[5], f"{label} disposal", allow_negative=True)
        tx_costs = _money(parts[6], f"{label} transaction costs")
        operating = revenue - expenses
        pretax = operating - impairment + disposal - tx_costs
        tax = (pretax * tax_rate / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        net = pretax - tax
        rows.append(
            {
                "component": component,
                "operating": _money_number(operating),
                "impairment": _money_number(impairment),
                "disposal": _money_number(disposal),
                "tx_costs": _money_number(tx_costs),
                "pretax": _money_number(pretax),
                "tax": _money_number(tax),
                "net": _money_number(net),
            }
        )
        discont_pretax += pretax
        discont_tax += tax
        discont_net += net
    rows.sort(key=lambda row: _sort_key(str(row["component"])))
    continuing_tax = (continuing * tax_rate / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    continuing_net = continuing - continuing_tax
    tax_all = continuing_tax + discont_tax
    net_income = continuing_net + discont_net
    totals = {
        "continuing_pretax": _money_number(continuing),
        "continuing_tax": _money_number(continuing_tax),
        "continuing_net": _money_number(continuing_net),
        "discont_pretax": _money_number(discont_pretax),
        "discont_tax": _money_number(discont_tax),
        "discont_net": _money_number(discont_net),
        "tax_total": _money_number(tax_all),
        "net_income": _money_number(net_income),
    }
    proof = {
        "discont_tie": _money_number(discont_pretax - discont_tax - discont_net),
        "ni_tie": _money_number(continuing_net + discont_net - net_income),
        "tax_tie": _money_number(continuing_tax + discont_tax - tax_all),
    }
    return rows, totals, proof


def _solve_restructure(card: dict[str, object], as_of: datetime.date) -> tuple[list[dict[str, object]], dict[str, object], dict[str, object]]:
    _params(card["params"])  # type: ignore[arg-type]
    items: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag == "PAY":
            continue
        if tag == "SEV":
            if len(parts) != 4:
                raise CardError(f"{label} SEV must have tranche_id, employees, and amount each")
            item_id = parts[1]
            if not item_id or item_id in by_id:
                raise CardError(f"{label} SEV needs a unique tranche_id")
            employees = _integer(parts[2], f"{label} employees", minimum=1)
            recognized = (_money(parts[3], f"{label} amount each") * employees).quantize(CENT, rounding=ROUND_HALF_UP)
        elif tag == "FACILITY":
            if len(parts) != 4:
                raise CardError(f"{label} FACILITY must have exit_id, monthly cost, and months")
            item_id = parts[1]
            if not item_id or item_id in by_id:
                raise CardError(f"{label} FACILITY needs a unique exit_id")
            recognized = (_money(parts[2], f"{label} monthly cost") * _integer(parts[3], f"{label} months", minimum=1)).quantize(CENT, rounding=ROUND_HALF_UP)
        elif tag == "RETENTION":
            if len(parts) != 5:
                raise CardError(f"{label} RETENTION must have bonus_id, amount, recognized months, and service months")
            item_id = parts[1]
            if not item_id or item_id in by_id:
                raise CardError(f"{label} RETENTION needs a unique bonus_id")
            amount = _money(parts[2], f"{label} amount")
            recognized_months = _integer(parts[3], f"{label} recognized months", minimum=0)
            service_months = _integer(parts[4], f"{label} service months", minimum=1)
            if recognized_months > service_months:
                raise CardError(f"{label} recognized months cannot exceed service months")
            recognized = (amount * Decimal(recognized_months) / Decimal(service_months)).quantize(CENT, rounding=ROUND_HALF_UP)
        else:
            raise CardError(f"{label} tag must be SEV, FACILITY, RETENTION, or PAY")
        kind = tag.lower()
        item = {"item_id": item_id, "kind": kind, "recognized": recognized, "paid": Decimal("0.00")}
        by_id[item_id] = item
        items.append(item)
    for index, record in enumerate(card["records"]):  # type: ignore[arg-type]
        label = f"records[{index}]"
        tag, parts = _tag_parts(record, label)
        if tag != "PAY":
            continue
        if len(parts) != 4:
            raise CardError(f"{label} PAY must have kind, target id, and amount")
        kind = parts[1].lower()
        target = by_id.get(parts[2])
        if kind not in {"sev", "facility", "retention"} or target is None or target["kind"] != kind:
            raise CardError(f"{label} PAY must name an existing plan item of the same kind")
        amount = _money(parts[3], f"{label} amount")
        target["paid"] = target["paid"] + amount  # type: ignore[operator]
        if target["paid"] > target["recognized"]:  # type: ignore[operator]
            raise CardError(f"{label} PAY exceeds the recognized amount")
    rows: list[dict[str, object]] = []
    severity_total = Decimal("0.00")
    facility_total = Decimal("0.00")
    retention_total = Decimal("0.00")
    paid_total = Decimal("0.00")
    ending_total = Decimal("0.00")
    for item in items:
        recognized = item["recognized"]
        paid = item["paid"]
        assert isinstance(recognized, Decimal) and isinstance(paid, Decimal)
        ending = recognized - paid
        rows.append(
            {
                "item_id": item["item_id"],
                "kind": item["kind"],
                "recognized": _money_number(recognized),
                "paid": _money_number(paid),
                "ending": _money_number(ending),
            }
        )
        if item["kind"] == "sev":
            severity_total += recognized
        elif item["kind"] == "facility":
            facility_total += recognized
        else:
            retention_total += recognized
        paid_total += paid
        ending_total += ending
    rows.sort(key=lambda row: _sort_key(str(row["item_id"])))
    additions_total = severity_total + facility_total + retention_total
    totals = {
        "severance_total": _money_number(severity_total),
        "facility_total": _money_number(facility_total),
        "retention_total": _money_number(retention_total),
        "additions_total": _money_number(additions_total),
        "paid_total": _money_number(paid_total),
        "ending_liability": _money_number(ending_total),
    }
    proof = {
        "additions_tie": _money_number(severity_total + facility_total + retention_total - additions_total),
        "paid_tie": _money_number(sum((Decimal(str(row["paid"])) for row in rows), Decimal("0.00")) - paid_total),
        "ending_tie": _money_number(additions_total - paid_total - ending_total),
    }
    return rows, totals, proof


SOLVERS = {
    "fin-gl-treasury-stock-cost-retire": _solve_treasury,
    "fin-gl-warrant-liab-asc815-mtm": _solve_warrant,
    "fin-gl-safe-note-series-a-conv": _solve_safe,
    "fin-gl-payroll-benefit-clearing": _solve_benefits,
    "fin-gl-401k-match-trueup-accrual": _solve_match,
    "fin-gl-sales-draw-recovery-je": _solve_draw,
    "fin-gl-royalty-advance-recoup": _solve_royalty,
    "fin-gl-construction-poc-cie-bie": _solve_poc,
    "fin-gl-oil-gas-jib-partner-bill": _solve_jib,
    "fin-gl-crypto-asu2023-08-fv-je": _solve_crypto,
    "fin-gl-staking-reward-basis-je": _solve_staking,
    "fin-gl-revolver-undrawn-fee-je": _solve_revolver,
    "fin-gl-asc250-prior-restate-je": _solve_restate,
    "fin-gl-discontinued-ops-asc205": _solve_discontinued,
    "fin-gl-restructuring-asc420-roll": _solve_restructure,
}


def render_card(card: dict[str, object]) -> dict[str, object]:
    normalized = _normalize_card(json.dumps(card, ensure_ascii=False))
    solver = SOLVERS[str(normalized["task_id"])]
    as_of = _date(str(normalized["as_of_date"]), "as_of_date")
    rows, totals, proof = solver(normalized, as_of)
    return {
        "task_id": normalized["task_id"],
        "as_of_date": normalized["as_of_date"],
        "entity": normalized["entity"],
        "rows": rows,
        "totals": totals,
        "proof": proof,
    }


def render(raw: str) -> str:
    return json.dumps(render_card(_normalize_card(raw)), ensure_ascii=False, sort_keys=True, separators=(",", ":"))



TOP_KEYS = {"task_id", "as_of_date", "entity", "rows", "totals", "proof"}

TREASURY_ROW = {"event_id", "action", "shares", "cost_removed", "proceeds", "apic_charge", "re_charge", "apic_balance_after"}
TREASURY_TOT = {"shares_bought", "shares_disposed", "shares_remaining", "cost_bought", "cost_removed", "cost_remaining", "apic_begin", "apic_charged", "apic_credited", "apic_end", "re_charged", "proceeds_total"}
WARRANT_ROW = {"warrant_id", "shares", "strike", "term_years", "prior_fv", "fair_value", "change", "exercised_shares", "reclass_to_equity", "ending_liability"}
WARRANT_TOT = {"shares_total", "prior_fv_total", "fair_value_total", "change_total", "reclass_total", "ending_liability_total"}
SAFE_ROW = {"holder_id", "kind", "principal", "cap_price", "discount_price", "conversion_price", "shares", "ownership_pct"}
SAFE_TOT = {"pre_money_shares", "safe_shares", "series_a_shares", "total_shares", "safe_ownership_pct", "series_a_ownership_pct", "founders_pct"}
BENEFIT_ROW = {"benefit", "withheld", "employer", "cobra", "billed", "variance"}
BENEFIT_TOT = {"withheld_total", "employer_total", "cobra_total", "billed_total", "variance_total", "ach_total", "ach_variance"}
MATCH_ROW = {"employee_id", "comp", "deferral", "annual_match", "funded", "true_up"}
MATCH_TOT = {"comp_total", "deferral_total", "match_total", "funded_total", "true_up_total", "excess_total"}
DRAW_ROW = {"rep_id", "status", "draw_begin", "commission", "applied", "paid", "writeoff", "draw_end"}
DRAW_TOT = {"draw_begin_total", "commission_total", "applied_total", "paid_total", "writeoff_total", "draw_end_total"}
ROYALTY_ROW = {"author_id", "advance", "earned", "recouped", "expense_recognized", "remaining", "impairment", "ending_asset"}
ROYALTY_TOT = {"advance_total", "earned_total", "recouped_total", "expense_total", "remaining_total", "impairment_total", "ending_asset_total"}
POC_ROW = {"job_id", "contract", "incurred", "etc", "pct_complete", "earned_revenue", "billings", "cie", "bie"}
POC_TOT = {"contract_total", "incurred_total", "etc_total", "earned_total", "billings_total", "cie_total", "bie_total"}
JIB_ROW = {"partner", "wi_pct", "cost_share", "revenue_share", "net_due"}
JIB_TOT = {"cost_total", "revenue_net_total", "copas_total", "cost_alloc_total", "revenue_alloc_total", "net_due_total"}
CRYPTO_ROW = {"asset", "units_end", "cost_basis", "price", "fair_value", "prior_adj", "fv_change", "sale_gain", "ni_impact"}
CRYPTO_TOT = {"cost_total", "fair_value_total", "cum_adj_total", "fv_change_total", "sale_gain_total", "ni_impact_total"}
STAKING_ROW = {"epoch_id", "asset", "units", "price", "income", "lot_basis"}
STAKING_TOT = {"income_total", "lot_basis_total", "lot_count"}
REVOLVER_ROW = {"date", "drawn", "lc_total", "available", "interest", "commitment"}
REVOLVER_TOT = {"days", "facility", "spread_bps", "commit_bps", "lc_fee_bps", "interest_total", "commitment_total", "lc_fee_total", "upfront_amort_total", "total_expense"}
RESTATE_ROW = {"year", "pre_tax", "tax", "net"}
RESTATE_TOT = {"pre_tax_total", "tax_total", "net_total", "re_reported", "re_adjustment", "re_restated"}
DISCONT_ROW = {"component", "operating", "impairment", "disposal", "tx_costs", "pretax", "tax", "net"}
DISCONT_TOT = {"continuing_pretax", "continuing_tax", "continuing_net", "discont_pretax", "discont_tax", "discont_net", "tax_total", "net_income"}
RESTRUCTURE_ROW = {"item_id", "kind", "recognized", "paid", "ending"}
RESTRUCTURE_TOT = {"severance_total", "facility_total", "retention_total", "additions_total", "paid_total", "ending_liability"}


def _numv(value: object, places: Decimal) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or amount.copy_abs() > MAX_MONEY:
        return None
    quantized = amount.quantize(places, rounding=ROUND_HALF_UP)
    return quantized if quantized == amount else None


def _q2(value: object) -> Decimal | None:
    return _numv(value, CENT)


def _q4(value: object) -> Decimal | None:
    return _numv(value, Q4)


def _q6(value: object) -> Decimal | None:
    return _numv(value, Q6)


def _q8(value: object) -> Decimal | None:
    return _numv(value, Q8)


def _intv(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _strv(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _keys(obj: object, fields: set[str], label: str) -> list[str]:
    if not isinstance(obj, dict):
        return [f"FIX: {label} must be one JSON object."]
    if set(obj) != fields:
        return [f"FIX: {label} must have exactly its documented keys."]
    return []


def _row_keys(rows: list[object], fields: set[str], label: str) -> list[str]:
    for row in rows:
        errors = _keys(row, fields, f"each {label} row")
        if errors:
            return errors
    return []


def _ordered(rows: list[dict[str, object]], field: str) -> list[str]:
    values = [str(row.get(field, "")) for row in rows]
    if values != sorted(values, key=_sort_key):
        return ["FIX: rows must be sorted by their id field."]
    return []


def _sum_rows(rows: list[dict[str, object]], field: str, places: Decimal = CENT) -> Decimal | None:
    total = Decimal("0.00")
    for row in rows:
        value = _numv(row.get(field), places)
        if value is None:
            return None
        total += value
    return total


def _proof_zero(proof: dict[str, object], fields: tuple[str, ...]) -> list[str]:
    for field in fields:
        value = _q2(proof.get(field))
        if value is None or value != 0:
            return ["FIX: proof values must be zero cent tie-outs."]
    return []


def _eq(left: Decimal | None, right: Decimal | None) -> bool:
    return left is not None and right is not None and left == right


def _row_num(row: dict[str, object], field: str, places: Decimal = CENT) -> Decimal | None:
    return _numv(row.get(field), places)


def _validate_treasury(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, TREASURY_ROW, "treasury")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("event_id")) is None or row.get("action") not in {"reissue", "retire"}:
            return ["FIX: Each treasury row needs an event id and a reissue or retire action."]
        shares = _intv(row.get("shares"))
        if shares is None or shares <= 0:
            return ["FIX: Treasury shares must be positive whole numbers."]
        values = [_row_num(row, field) for field in ("cost_removed", "proceeds", "apic_charge", "re_charge", "apic_balance_after")]
        if any(value is None for value in values):
            return ["FIX: Treasury money fields must be exact cent amounts."]
        cost_removed, proceeds, apic_charge, re_charge, balance_after = values
        assert cost_removed is not None and proceeds is not None and apic_charge is not None
        assert re_charge is not None and balance_after is not None
        if min(cost_removed, proceeds, apic_charge, re_charge, balance_after) < 0:
            return ["FIX: Treasury amounts must not be negative."]
        if row.get("action") == "retire" and proceeds != 0:
            return ["FIX: Treasury retirements carry no reissuance proceeds."]
    if _ordered(rows, "event_id"):
        return ["FIX: rows must be sorted by their id field."]
    balance = _q2(totals.get("apic_begin"))
    if balance is None:
        return ["FIX: Treasury totals must be exact cent amounts."]
    if balance < 0:
        return ["FIX: Treasury APIC balances must not be negative."]
    for row in rows:
        cost_removed = _row_num(row, "cost_removed")
        proceeds = _row_num(row, "proceeds")
        apic_charge = _row_num(row, "apic_charge")
        re_charge = _row_num(row, "re_charge")
        balance_after = _row_num(row, "apic_balance_after")
        assert cost_removed is not None and proceeds is not None and apic_charge is not None
        assert re_charge is not None and balance_after is not None
        credit = max(Decimal("0.00"), proceeds - cost_removed)
        deficit = max(Decimal("0.00"), cost_removed - proceeds)
        if apic_charge != min(deficit, balance):
            return ["FIX: Treasury APIC charges must use available APIC before retained earnings."]
        if re_charge != deficit - apic_charge:
            return ["FIX: Treasury retained-earnings charges must absorb the remaining deficit."]
        if balance_after != balance + credit - apic_charge:
            return ["FIX: Treasury APIC balances must roll forward row by row."]
        if balance_after < 0:
            return ["FIX: Treasury APIC balances must not be negative."]
        balance = balance_after
    disposed = Decimal(sum(_intv(row.get("shares")) or 0 for row in rows))
    if not _eq(_q2(totals.get("apic_end")), balance):
        return ["FIX: Treasury ending APIC must equal the last rollforward balance."]
    if not _eq(_q2(totals.get("shares_disposed")), disposed):
        return ["FIX: Treasury disposed shares must tie to the rows."]
    if not _eq(_q2(totals.get("cost_removed")), _sum_rows(rows, "cost_removed")):
        return ["FIX: Treasury removed cost must tie to the rows."]
    if not _eq(_q2(totals.get("proceeds_total")), _sum_rows(rows, "proceeds")):
        return ["FIX: Treasury proceeds must tie to the rows."]
    if not _eq(_q2(totals.get("apic_charged")), _sum_rows(rows, "apic_charge")):
        return ["FIX: Treasury APIC charges must tie to the rows."]
    if not _eq(_q2(totals.get("re_charged")), _sum_rows(rows, "re_charge")):
        return ["FIX: Treasury retained-earnings charges must tie to the rows."]
    begin = _q2(totals.get("apic_begin"))
    credited = _q2(totals.get("apic_credited"))
    charged = _q2(totals.get("apic_charged"))
    end = _q2(totals.get("apic_end"))
    if None in (begin, credited, charged, end) or begin + credited - charged != end:  # type: ignore[operator]
        return ["FIX: Treasury APIC rollforward must tie."]
    cost_bought = _q2(totals.get("cost_bought"))
    cost_removed = _q2(totals.get("cost_removed"))
    cost_remaining = _q2(totals.get("cost_remaining"))
    if None in (cost_bought, cost_removed, cost_remaining) or cost_bought - cost_removed != cost_remaining:  # type: ignore[operator]
        return ["FIX: Treasury cost totals must tie."]
    shares_tie = (_intv(totals.get("shares_bought")) or 0) - (_intv(totals.get("shares_disposed")) or 0) - (_intv(totals.get("shares_remaining")) or 0)
    if shares_tie != 0:
        return ["FIX: Treasury share totals must tie."]
    return _proof_zero(proof, ("cost_tie", "apic_tie", "shares_tie"))


def _validate_warrant(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, WARRANT_ROW, "warrant")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("warrant_id")) is None:
            return ["FIX: Each warrant row needs a warrant id."]
        shares = _intv(row.get("shares"))
        exercised = _intv(row.get("exercised_shares"))
        if shares is None or shares <= 0 or exercised is None or exercised < 0 or exercised > shares:
            return ["FIX: Warrant share counts must be whole numbers within the warrant."]
        values = [_row_num(row, field) for field in ("strike", "prior_fv", "fair_value", "change", "reclass_to_equity", "ending_liability")]
        if any(value is None for value in values):
            return ["FIX: Warrant money fields must be exact cent amounts."]
        term = _q4(row.get("term_years"))
        if term is None or term <= 0:
            return ["FIX: Warrant terms must be positive years."]
    if _ordered(rows, "warrant_id"):
        return ["FIX: rows must be sorted by their id field."]
    for row in rows:
        fair = _row_num(row, "fair_value")
        prior = _row_num(row, "prior_fv")
        change = _row_num(row, "change")
        reclass = _row_num(row, "reclass_to_equity")
        ending = _row_num(row, "ending_liability")
        assert fair is not None and prior is not None and change is not None
        assert reclass is not None and ending is not None
        if change != fair - prior or ending != fair - reclass:
            return ["FIX: Warrant fair-value change and ending liability must tie per row."]
        if min(fair, prior, reclass, ending) < 0:
            return ["FIX: Warrant fair values and liabilities must not be negative."]
    for field, row_field in (
        ("prior_fv_total", "prior_fv"), ("fair_value_total", "fair_value"),
        ("change_total", "change"), ("reclass_total", "reclass_to_equity"),
        ("ending_liability_total", "ending_liability"),
    ):
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Warrant totals must tie to their rows."]
    if (_intv(totals.get("shares_total")) or 0) != sum(_intv(row.get("shares")) or 0 for row in rows):
        return ["FIX: Warrant share totals must tie to their rows."]
    return _proof_zero(proof, ("change_tie", "ending_tie"))


def _validate_safe(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, SAFE_ROW, "SAFE")
    if errors:
        return errors
    series_rows = 0
    for row in rows:
        holder = _strv(row.get("holder_id"))
        kind = row.get("kind")
        if holder is None or kind not in {"pre", "post", "series_a"}:
            return ["FIX: Each SAFE row needs a holder id and a pre, post, or series_a kind."]
        if kind == "series_a":
            series_rows += 1
            if holder != "series-a":
                return ["FIX: The Series A row must use the series-a holder id."]
        principal = _row_num(row, "principal")
        prices = [_numv(row.get(field), Q6) for field in ("cap_price", "discount_price", "conversion_price")]
        if principal is None or any(value is None for value in prices):
            return ["FIX: SAFE money fields must be exact cent amounts and prices must be exact six-place rates."]
        shares = _q6(row.get("shares"))
        pct = _q6(row.get("ownership_pct"))
        if shares is None or shares < 0 or pct is None or pct < 0 or pct > 100:
            return ["FIX: SAFE shares and ownership percentages must be nonnegative."]
    if series_rows != 1:
        return ["FIX: The cap table must include exactly one series_a row."]
    if _ordered(rows, "holder_id"):
        return ["FIX: rows must be sorted by their id field."]
    total_shares = _q6(totals.get("total_shares"))
    pre_money = _q6(totals.get("pre_money_shares"))
    if total_shares is None or total_shares <= 0 or pre_money is None or pre_money < 0:
        return ["FIX: SAFE total share counts must be positive."]
    safe_rows = [row for row in rows if row.get("kind") != "series_a"]
    series = [row for row in rows if row.get("kind") == "series_a"][0]
    if not _eq(_q6(totals.get("safe_shares")), _sum_rows(safe_rows, "shares", Q6)):
        return ["FIX: SAFE share totals must tie to their rows."]
    if not _eq(_q6(totals.get("series_a_shares")), _q6(series.get("shares"))):
        return ["FIX: The Series A share total must tie to its row."]
    if not _eq(pre_money + (_q6(totals.get("safe_shares")) or Decimal("0")) + (_q6(totals.get("series_a_shares")) or Decimal("0")), total_shares):
        return ["FIX: Cap-table share totals must tie."]
    for row in rows:
        shares = _q6(row.get("shares"))
        pct = _q6(row.get("ownership_pct"))
        assert shares is not None and pct is not None
        if shares != 0 and pct != (shares / total_shares * Decimal("100")).quantize(Q6, rounding=ROUND_HALF_UP):
            return ["FIX: Row ownership percentages must equal shares divided by total shares."]
    safe_pct = _sum_rows(safe_rows, "ownership_pct", Q6)
    series_pct = _q6(series.get("ownership_pct"))
    founders = _q6(totals.get("founders_pct"))
    if not _eq(_q6(totals.get("safe_ownership_pct")), safe_pct) or not _eq(_q6(totals.get("series_a_ownership_pct")), series_pct):
        return ["FIX: Ownership percentage totals must tie to their rows."]
    if safe_pct is None or series_pct is None or founders is None or founders < 0:
        return ["FIX: Founder ownership must be nonnegative."]
    if safe_pct + series_pct + founders != Decimal("100.000000"):
        return ["FIX: Pro-forma ownership percentages must sum to 100."]
    return _proof_zero(proof, ("shares_tie", "pct_tie"))


def _validate_benefits(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, BENEFIT_ROW, "benefit")
    if errors:
        return errors
    if [row.get("benefit") for row in rows] != ["medical", "dental", "401k", "hsa"]:
        return ["FIX: Benefit rows must be medical, dental, 401k, and hsa in that order."]
    for row in rows:
        values = [_row_num(row, field, CENT) for field in ("withheld", "employer", "cobra", "billed", "variance")]
        if any(value is None for value in values):
            return ["FIX: Benefit money fields must be exact cent amounts."]
        withheld, employer, cobra, billed, variance = values
        assert withheld is not None and employer is not None and cobra is not None
        assert billed is not None and variance is not None
        if min(withheld, employer, cobra, billed) < 0 or variance != withheld + employer + cobra - billed:
            return ["FIX: Benefit clearing variance must equal withholdings plus employer plus COBRA less billing."]
    withheld_sum = _sum_rows(rows, "withheld")
    employer_sum = _sum_rows(rows, "employer")
    cobra_sum = _sum_rows(rows, "cobra")
    billed_sum = _sum_rows(rows, "billed")
    variance_sum = _sum_rows(rows, "variance")
    pairs = (
        ("withheld_total", withheld_sum), ("employer_total", employer_sum), ("cobra_total", cobra_sum),
        ("billed_total", billed_sum), ("variance_total", variance_sum),
    )
    for field, value in pairs:
        if not _eq(_q2(totals.get(field)), value):
            return ["FIX: Benefit totals must tie to their rows."]
    ach = _q2(totals.get("ach_total"))
    ach_variance = _q2(totals.get("ach_variance"))
    if ach is None or ach_variance is None or billed_sum is None or ach < 0:
        return ["FIX: ACH totals must be exact cent amounts."]
    if ach_variance != ach - billed_sum:
        return ["FIX: ACH variance must equal drafts less carrier billing."]
    return _proof_zero(proof, ("variance_tie", "ach_tie"))


def _validate_match(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, MATCH_ROW, "match")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("employee_id")) is None:
            return ["FIX: Each match row needs an employee id."]
        values = [_row_num(row, field) for field in ("comp", "deferral", "annual_match", "funded", "true_up")]
        if any(value is None for value in values):
            return ["FIX: Match money fields must be exact cent amounts."]
        comp, deferral, match, funded, true_up = values
        assert comp is not None and deferral is not None and match is not None
        assert funded is not None and true_up is not None
        if min(comp, deferral, match, funded, true_up) < 0:
            return ["FIX: Match amounts must not be negative."]
        if match > deferral or match > comp:
            return ["FIX: Annual match cannot exceed the deferral or eligible compensation."]
        if true_up != max(Decimal("0.00"), match - funded):
            return ["FIX: True-up must equal the annual match shortfall."]
    if _ordered(rows, "employee_id"):
        return ["FIX: rows must be sorted by their id field."]
    for field, row_field in (
        ("comp_total", "comp"), ("deferral_total", "deferral"),
        ("match_total", "annual_match"), ("funded_total", "funded"),
        ("true_up_total", "true_up"),
    ):
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Match totals must tie to their rows."]
    if not _eq(_q2(totals.get("excess_total")), sum((max(Decimal("0.00"), (_row_num(row, "funded") or Decimal("0.00")) - (_row_num(row, "annual_match") or Decimal("0.00"))) for row in rows), Decimal("0.00"))):
        return ["FIX: Excess funded match must tie to the rows."]
    return _proof_zero(proof, ("true_up_tie", "match_tie"))


def _validate_draw(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, DRAW_ROW, "draw")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("rep_id")) is None or row.get("status") not in {"active", "terminated"}:
            return ["FIX: Each draw row needs a rep id and an active or terminated status."]
        values = [_row_num(row, field) for field in ("draw_begin", "commission", "applied", "paid", "writeoff", "draw_end")]
        if any(value is None for value in values):
            return ["FIX: Draw money fields must be exact cent amounts."]
        begin, commission, applied, paid, writeoff, end = values
        assert begin is not None and commission is not None and applied is not None
        assert paid is not None and writeoff is not None and end is not None
        if min(begin, commission, applied, paid, writeoff, end) < 0:
            return ["FIX: Draw amounts must not be negative."]
        if applied != min(begin, commission) or paid != commission - applied:
            return ["FIX: Commissions must offset the recoverable draw before payout."]
        expected_writeoff = begin - applied if row.get("status") == "terminated" else Decimal("0.00")
        if writeoff != expected_writeoff or end != begin - applied - writeoff:
            return ["FIX: Terminated-rep draw balances must be written off and carried balances tied."]
    if _ordered(rows, "rep_id"):
        return ["FIX: rows must be sorted by their id field."]
    for field in ("draw_begin_total", "commission_total", "applied_total", "paid_total", "writeoff_total", "draw_end_total"):
        row_field = field.replace("_total", "")
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Draw totals must tie to their rows."]
    return _proof_zero(proof, ("draw_tie", "comm_tie"))


def _validate_royalty(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, ROYALTY_ROW, "royalty")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("author_id")) is None:
            return ["FIX: Each royalty row needs an author id."]
        values = [_row_num(row, field) for field in ("advance", "earned", "recouped", "expense_recognized", "remaining", "impairment", "ending_asset")]
        if any(value is None for value in values):
            return ["FIX: Royalty money fields must be exact cent amounts."]
        advance, earned, recouped, expense, remaining, impairment, ending = values
        assert advance is not None and earned is not None and recouped is not None
        assert expense is not None and remaining is not None and impairment is not None and ending is not None
        if min(advance, earned, recouped, expense, remaining, impairment, ending) < 0:
            return ["FIX: Royalty amounts must not be negative."]
        if earned != recouped + expense or remaining != advance - recouped or ending != remaining - impairment:
            return ["FIX: Royalty recoupment and asset balances must tie per row."]
        if impairment > remaining:
            return ["FIX: Royalty impairment cannot exceed the unrecouped advance."]
    if _ordered(rows, "author_id"):
        return ["FIX: rows must be sorted by their id field."]
    for field, row_field in (
        ("advance_total", "advance"), ("earned_total", "earned"), ("recouped_total", "recouped"),
        ("expense_total", "expense_recognized"), ("remaining_total", "remaining"),
        ("impairment_total", "impairment"), ("ending_asset_total", "ending_asset"),
    ):
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Royalty totals must tie to their rows."]
    return _proof_zero(proof, ("asset_tie", "earned_tie"))


def _validate_poc(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, POC_ROW, "percent-complete")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("job_id")) is None:
            return ["FIX: Each percent-complete row needs a job id."]
        values = [_row_num(row, field) for field in ("contract", "incurred", "etc", "earned_revenue", "billings", "cie", "bie")]
        if any(value is None for value in values):
            return ["FIX: Percent-complete money fields must be exact cent amounts."]
        contract, incurred, etc, earned, billings, cie, bie = values
        assert contract is not None and incurred is not None and etc is not None
        assert earned is not None and billings is not None and cie is not None and bie is not None
        pct = _q6(row.get("pct_complete"))
        if pct is None or pct < 0 or pct > 100 or min(contract, incurred, etc, earned, billings, cie, bie) < 0:
            return ["FIX: Percent complete must be zero to one hundred with nonnegative amounts."]
        if earned != billings + cie - bie or (cie > 0 and bie > 0):
            return ["FIX: Costs and billings in excess must tie to earned revenue and cannot both be positive."]
        if pct != (incurred / (incurred + etc) * Decimal("100")).quantize(Q6, rounding=ROUND_HALF_UP):
            return ["FIX: Percent complete must equal cost incurred divided by incurred plus ETC."]
        if earned > contract:
            return ["FIX: Earned revenue cannot exceed the contract value."]
    if _ordered(rows, "job_id"):
        return ["FIX: rows must be sorted by their id field."]
    for field, row_field in (
        ("contract_total", "contract"), ("incurred_total", "incurred"), ("etc_total", "etc"),
        ("earned_total", "earned_revenue"), ("billings_total", "billings"),
        ("cie_total", "cie"), ("bie_total", "bie"),
    ):
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Percent-complete totals must tie to their rows."]
    return _proof_zero(proof, ("revenue_tie", "cie_tie"))


def _validate_jib(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, JIB_ROW, "joint-interest")
    if errors:
        return errors
    pct_total = Decimal("0")
    for row in rows:
        if _strv(row.get("partner")) is None:
            return ["FIX: Each joint-interest row needs a partner."]
        pct = _q6(row.get("wi_pct"))
        values = [_row_num(row, field) for field in ("cost_share", "revenue_share", "net_due")]
        if pct is None or pct < 0 or pct > 100 or any(value is None for value in values):
            return ["FIX: Working interests and joint-interest amounts must be numeric and nonnegative percentages."]
        cost_share, revenue_share, net_due = values
        assert cost_share is not None and revenue_share is not None and net_due is not None
        if min(cost_share, revenue_share) < 0 or net_due != cost_share - revenue_share:
            return ["FIX: Partner net due must equal allocated cost less allocated revenue."]
        pct_total += pct
    if pct_total != Decimal("100.000000"):
        return ["FIX: Working-interest percentages must sum to 100."]
    if _ordered(rows, "partner"):
        return ["FIX: rows must be sorted by their id field."]
    cost_alloc = _sum_rows(rows, "cost_share")
    revenue_alloc = _sum_rows(rows, "revenue_share")
    net_total = _sum_rows(rows, "net_due")
    if not _eq(_q2(totals.get("cost_alloc_total")), cost_alloc) or not _eq(_q2(totals.get("revenue_alloc_total")), revenue_alloc):
        return ["FIX: Joint-interest allocations must tie to their rows."]
    if not _eq(cost_alloc, _q2(totals.get("cost_total"))) or not _eq(revenue_alloc, _q2(totals.get("revenue_net_total"))):
        return ["FIX: Partner allocations must tie to total cost and net revenue."]
    if not _eq(net_total, _q2(totals.get("net_due_total"))):
        return ["FIX: Joint-interest net due totals must tie."]
    return _proof_zero(proof, ("cost_alloc_tie", "rev_alloc_tie", "net_tie"))


def _validate_crypto(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, CRYPTO_ROW, "crypto")
    if errors:
        return errors
    assets: set[str] = set()
    for row in rows:
        asset = row.get("asset")
        if asset not in {"BTC", "ETH"} or asset in assets:
            return ["FIX: Crypto rows need one unique BTC or ETH asset each."]
        assets.add(asset)
        units = _q8(row.get("units_end"))
        cost = _q2(row.get("cost_basis"))
        price = _q6(row.get("price"))
        fair = _q2(row.get("fair_value"))
        prior = _q2(row.get("prior_adj"))
        change = _q2(row.get("fv_change"))
        gain = _q2(row.get("sale_gain"))
        impact = _q2(row.get("ni_impact"))
        if None in (units, cost, price, fair, prior, change, gain, impact):
            return ["FIX: Crypto fields must be exact unit and cent amounts."]
        assert units is not None and cost is not None and price is not None and fair is not None
        assert prior is not None and change is not None and gain is not None and impact is not None
        if units < 0 or cost < 0 or price <= 0:
            return ["FIX: Crypto units and cost must be nonnegative with a positive price."]
        if fair != (units * price).quantize(CENT, rounding=ROUND_HALF_UP):
            return ["FIX: Crypto fair value must equal units times the period-end price."]
        if fair - cost != prior + change or impact != change + gain:
            return ["FIX: Crypto cumulative and current fair-value adjustments must tie."]
    if _ordered(rows, "asset"):
        return ["FIX: rows must be sorted by their id field."]
    for field, row_field in (
        ("cost_total", "cost_basis"), ("fair_value_total", "fair_value"),
        ("fv_change_total", "fv_change"), ("sale_gain_total", "sale_gain"),
        ("ni_impact_total", "ni_impact"),
    ):
        if not _eq(_q2(totals.get(field)), _sum_rows(rows, row_field)):
            return ["FIX: Crypto totals must tie to their rows."]
    cumulative = sum(((_row_num(row, "fair_value") or Decimal("0.00")) - (_row_num(row, "cost_basis") or Decimal("0.00")) for row in rows), Decimal("0.00"))
    if not _eq(_q2(totals.get("cum_adj_total")), cumulative):
        return ["FIX: Crypto cumulative adjustments must tie to their rows."]
    return _proof_zero(proof, ("fv_tie", "ni_tie"))


def _validate_staking(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, STAKING_ROW, "staking")
    if errors:
        return errors
    for row in rows:
        if _strv(row.get("epoch_id")) is None or _strv(row.get("asset")) is None:
            return ["FIX: Each staking row needs an epoch id and an asset."]
        units = _q8(row.get("units"))
        price = _q6(row.get("price"))
        income = _q2(row.get("income"))
        basis = _q2(row.get("lot_basis"))
        if None in (units, price, income, basis):
            return ["FIX: Staking units, prices, and income must be exact amounts."]
        assert units is not None and price is not None and income is not None and basis is not None
        if units <= 0 or price <= 0 or income != (units * price).quantize(CENT, rounding=ROUND_HALF_UP) or basis != income:
            return ["FIX: Staking income and lot basis must equal units times the receipt price."]
    if _ordered(rows, "epoch_id"):
        return ["FIX: rows must be sorted by their id field."]
    if not _eq(_q2(totals.get("income_total")), _sum_rows(rows, "income")):
        return ["FIX: Staking income totals must tie to their rows."]
    if not _eq(_q2(totals.get("lot_basis_total")), _sum_rows(rows, "lot_basis")):
        return ["FIX: Staking lot basis totals must tie to their rows."]
    if (_intv(totals.get("lot_count")) or -1) != len(rows):
        return ["FIX: The staking lot count must equal the number of epoch rows."]
    return _proof_zero(proof, ("income_tie", "basis_tie"))


def _validate_revolver(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, REVOLVER_ROW, "revolver")
    if errors:
        return errors
    facility = _q2(totals.get("facility"))
    spread = _q6(totals.get("spread_bps"))
    commit = _q6(totals.get("commit_bps"))
    if facility is None or facility <= 0 or spread is None or commit is None or spread < 0 or commit < 0:
        return ["FIX: Revolver facility and fee rates must be positive numbers."]
    dates: list[str] = []
    interest_sum = Decimal("0.00")
    commitment_sum = Decimal("0.00")
    lc_values: set[Decimal] = set()
    for row in rows:
        date = _strv(row.get("date"))
        if date is None:
            return ["FIX: Each revolver row needs a date."]
        dates.append(date)
        drawn = _q2(row.get("drawn"))
        lc = _q2(row.get("lc_total"))
        available = _q2(row.get("available"))
        interest = _q2(row.get("interest"))
        commitment = _q2(row.get("commitment"))
        if None in (drawn, lc, available, interest, commitment):
            return ["FIX: Revolver amounts must be exact cent values."]
        assert drawn is not None and lc is not None and available is not None
        assert interest is not None and commitment is not None
        if min(drawn, lc, available, interest, commitment) < 0:
            return ["FIX: Revolver balances and fees must not be negative."]
        if available != facility - drawn - lc:
            return ["FIX: Available capacity must equal facility less drawn and letters of credit."]
        if interest != (drawn * spread / Decimal("10000") / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP):
            return ["FIX: Daily interest must use the stated spread on a 360-day basis."]
        if commitment != (available * commit / Decimal("10000") / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP):
            return ["FIX: The commitment fee must use the stated unused-capacity rate on a 360-day basis."]
        interest_sum += interest
        commitment_sum += commitment
        lc_values.add(lc)
    if dates != sorted(dates):
        return ["FIX: Revolver day rows must be sorted by date."]
    if (_intv(totals.get("days")) or -1) != len(rows):
        return ["FIX: The revolver day count must equal the number of daily rows."]
    if len(lc_values) != 1:
        return ["FIX: The outstanding letter-of-credit balance must be constant across daily rows."]
    lc_fee = _q2(totals.get("lc_fee_total"))
    upfront = _q2(totals.get("upfront_amort_total"))
    total = _q2(totals.get("total_expense"))
    lc_rate = _q6(totals.get("lc_fee_bps"))
    if None in (lc_fee, upfront, total, lc_rate):
        return ["FIX: Revolver fee totals must be exact cent values."]
    assert lc_fee is not None and upfront is not None and total is not None and lc_rate is not None
    lc_balance = next(iter(lc_values))
    expected_lc_fee = (lc_balance * lc_rate / Decimal("10000") * Decimal(len(rows)) / Decimal("360")).quantize(CENT, rounding=ROUND_HALF_UP)
    if lc_fee != expected_lc_fee:
        return ["FIX: Letter-of-credit fees must use the stated rate on a 360-day basis."]
    if not _eq(_q2(totals.get("interest_total")), interest_sum) or not _eq(_q2(totals.get("commitment_total")), commitment_sum):
        return ["FIX: Revolver interest and commitment totals must tie to their rows."]
    if total != interest_sum + commitment_sum + lc_fee + upfront:
        return ["FIX: Total revolver expense must tie to interest, commitment, letter-of-credit, and upfront fees."]
    return _proof_zero(proof, ("interest_tie", "commitment_tie", "expense_tie"))


def _validate_restate(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, RESTATE_ROW, "restatement")
    if errors:
        return errors
    years: list[int] = []
    pre_sum = Decimal("0.00")
    tax_sum = Decimal("0.00")
    net_sum = Decimal("0.00")
    for row in rows:
        year = _intv(row.get("year"))
        if year is None or year < 1900:
            return ["FIX: Each restatement row needs a four-digit fiscal year."]
        years.append(year)
        values = [_row_num(row, field) for field in ("pre_tax", "tax", "net")]
        if any(value is None for value in values):
            return ["FIX: Restatement money fields must be exact cent amounts."]
        pre, tax, net = values
        assert pre is not None and tax is not None and net is not None
        if net != pre - tax:
            return ["FIX: Restatement net impact must equal the pre-tax impact less tax."]
        pre_sum += pre
        tax_sum += tax
        net_sum += net
    if years != sorted(years) or len(set(years)) != len(years):
        return ["FIX: Restatement rows must be sorted by one unique year each."]
    if not _eq(_q2(totals.get("pre_tax_total")), pre_sum) or not _eq(_q2(totals.get("tax_total")), tax_sum) or not _eq(_q2(totals.get("net_total")), net_sum):
        return ["FIX: Restatement totals must tie to their rows."]
    reported = _q2(totals.get("re_reported"))
    adjustment = _q2(totals.get("re_adjustment"))
    restated = _q2(totals.get("re_restated"))
    if reported is None or adjustment is None or restated is None:
        return ["FIX: Retained-earnings amounts must be exact cent values."]
    if adjustment != -net_sum or restated != reported + adjustment:
        return ["FIX: Opening retained earnings must be adjusted by the net-of-tax cumulative error."]
    return _proof_zero(proof, ("net_tie", "re_tie"))


def _validate_discontinued(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, DISCONT_ROW, "discontinued-operations")
    if errors:
        return errors
    pre_sum = Decimal("0.00")
    tax_sum = Decimal("0.00")
    net_sum = Decimal("0.00")
    for row in rows:
        if _strv(row.get("component")) is None:
            return ["FIX: Each discontinued-operations row needs a component."]
        values = [_row_num(row, field) for field in ("operating", "impairment", "disposal", "tx_costs", "pretax", "tax", "net")]
        if any(value is None for value in values):
            return ["FIX: Discontinued-operations money fields must be exact cent amounts."]
        operating, impairment, disposal, tx_costs, pretax, tax, net = values
        assert operating is not None and impairment is not None and disposal is not None
        assert tx_costs is not None and pretax is not None and tax is not None and net is not None
        if min(impairment, tx_costs) < 0:
            return ["FIX: Impairment and transaction costs must not be negative."]
        if pretax != operating - impairment + disposal - tx_costs or net != pretax - tax:
            return ["FIX: Discontinued pre-tax and net results must tie per component."]
        pre_sum += pretax
        tax_sum += tax
        net_sum += net
    if _ordered(rows, "component"):
        return ["FIX: rows must be sorted by their id field."]
    if not _eq(_q2(totals.get("discont_pretax")), pre_sum) or not _eq(_q2(totals.get("discont_tax")), tax_sum) or not _eq(_q2(totals.get("discont_net")), net_sum):
        return ["FIX: Discontinued-operations totals must tie to their rows."]
    continuing_pre = _q2(totals.get("continuing_pretax"))
    continuing_tax = _q2(totals.get("continuing_tax"))
    continuing_net = _q2(totals.get("continuing_net"))
    tax_total = _q2(totals.get("tax_total"))
    net_income = _q2(totals.get("net_income"))
    if None in (continuing_pre, continuing_tax, continuing_net, tax_total, net_income):
        return ["FIX: Continuing-operations and income totals must be exact cent values."]
    assert continuing_pre is not None and continuing_tax is not None and continuing_net is not None
    assert tax_total is not None and net_income is not None
    if continuing_net != continuing_pre - continuing_tax or tax_total != continuing_tax + tax_sum or net_income != continuing_net + net_sum:
        return ["FIX: Continuing and discontinued results must tie to total tax and net income."]
    return _proof_zero(proof, ("discont_tie", "ni_tie", "tax_tie"))


def _validate_restructure(rows: list[dict[str, object]], totals: dict[str, object], proof: dict[str, object]) -> list[str]:
    errors = _row_keys(rows, RESTRUCTURE_ROW, "restructuring")
    if errors:
        return errors
    kind_totals = {"sev": Decimal("0.00"), "facility": Decimal("0.00"), "retention": Decimal("0.00")}
    paid_sum = Decimal("0.00")
    ending_sum = Decimal("0.00")
    for row in rows:
        if _strv(row.get("item_id")) is None or row.get("kind") not in kind_totals:
            return ["FIX: Each restructuring row needs an item id and a severance, facility, or retention kind."]
        values = [_row_num(row, field) for field in ("recognized", "paid", "ending")]
        if any(value is None for value in values):
            return ["FIX: Restructuring money fields must be exact cent amounts."]
        recognized, paid, ending = values
        assert recognized is not None and paid is not None and ending is not None
        if min(recognized, paid, ending) < 0 or ending != recognized - paid:
            return ["FIX: Restructuring ending liability must equal recognized less paid."]
        kind_totals[str(row.get("kind"))] += recognized
        paid_sum += paid
        ending_sum += ending
    if _ordered(rows, "item_id"):
        return ["FIX: rows must be sorted by their id field."]
    if not _eq(_q2(totals.get("severance_total")), kind_totals["sev"]) or not _eq(_q2(totals.get("facility_total")), kind_totals["facility"]) or not _eq(_q2(totals.get("retention_total")), kind_totals["retention"]):
        return ["FIX: Restructuring kind totals must tie to their rows."]
    additions = _q2(totals.get("additions_total"))
    if additions is None or additions != kind_totals["sev"] + kind_totals["facility"] + kind_totals["retention"]:
        return ["FIX: Total restructuring additions must tie to the kind totals."]
    if not _eq(_q2(totals.get("paid_total")), paid_sum) or not _eq(_q2(totals.get("ending_liability")), ending_sum):
        return ["FIX: Restructuring payments and ending liability must tie to their rows."]
    if additions != paid_sum + ending_sum:
        return ["FIX: Restructuring additions must equal payments plus ending liability."]
    return _proof_zero(proof, ("additions_tie", "paid_tie", "ending_tie"))


VALIDATORS = {
    "fin-gl-treasury-stock-cost-retire": _validate_treasury,
    "fin-gl-warrant-liab-asc815-mtm": _validate_warrant,
    "fin-gl-safe-note-series-a-conv": _validate_safe,
    "fin-gl-payroll-benefit-clearing": _validate_benefits,
    "fin-gl-401k-match-trueup-accrual": _validate_match,
    "fin-gl-sales-draw-recovery-je": _validate_draw,
    "fin-gl-royalty-advance-recoup": _validate_royalty,
    "fin-gl-construction-poc-cie-bie": _validate_poc,
    "fin-gl-oil-gas-jib-partner-bill": _validate_jib,
    "fin-gl-crypto-asu2023-08-fv-je": _validate_crypto,
    "fin-gl-staking-reward-basis-je": _validate_staking,
    "fin-gl-revolver-undrawn-fee-je": _validate_revolver,
    "fin-gl-asc250-prior-restate-je": _validate_restate,
    "fin-gl-discontinued-ops-asc205": _validate_discontinued,
    "fin-gl-restructuring-asc420-roll": _validate_restructure,
}

TOTAL_KEYS = {
    "fin-gl-treasury-stock-cost-retire": TREASURY_TOT,
    "fin-gl-warrant-liab-asc815-mtm": WARRANT_TOT,
    "fin-gl-safe-note-series-a-conv": SAFE_TOT,
    "fin-gl-payroll-benefit-clearing": BENEFIT_TOT,
    "fin-gl-401k-match-trueup-accrual": MATCH_TOT,
    "fin-gl-sales-draw-recovery-je": DRAW_TOT,
    "fin-gl-royalty-advance-recoup": ROYALTY_TOT,
    "fin-gl-construction-poc-cie-bie": POC_TOT,
    "fin-gl-oil-gas-jib-partner-bill": JIB_TOT,
    "fin-gl-crypto-asu2023-08-fv-je": CRYPTO_TOT,
    "fin-gl-staking-reward-basis-je": STAKING_TOT,
    "fin-gl-revolver-undrawn-fee-je": REVOLVER_TOT,
    "fin-gl-asc250-prior-restate-je": RESTATE_TOT,
    "fin-gl-discontinued-ops-asc205": DISCONT_TOT,
    "fin-gl-restructuring-asc420-roll": RESTRUCTURE_TOT,
}

PROOF_KEYS = {
    "fin-gl-treasury-stock-cost-retire": ("cost_tie", "apic_tie", "shares_tie"),
    "fin-gl-warrant-liab-asc815-mtm": ("change_tie", "ending_tie"),
    "fin-gl-safe-note-series-a-conv": ("shares_tie", "pct_tie"),
    "fin-gl-payroll-benefit-clearing": ("variance_tie", "ach_tie"),
    "fin-gl-401k-match-trueup-accrual": ("true_up_tie", "match_tie"),
    "fin-gl-sales-draw-recovery-je": ("draw_tie", "comm_tie"),
    "fin-gl-royalty-advance-recoup": ("asset_tie", "earned_tie"),
    "fin-gl-construction-poc-cie-bie": ("revenue_tie", "cie_tie"),
    "fin-gl-oil-gas-jib-partner-bill": ("cost_alloc_tie", "rev_alloc_tie", "net_tie"),
    "fin-gl-crypto-asu2023-08-fv-je": ("fv_tie", "ni_tie"),
    "fin-gl-staking-reward-basis-je": ("income_tie", "basis_tie"),
    "fin-gl-revolver-undrawn-fee-je": ("interest_tie", "commitment_tie", "expense_tie"),
    "fin-gl-asc250-prior-restate-je": ("net_tie", "re_tie"),
    "fin-gl-discontinued-ops-asc205": ("discont_tie", "ni_tie", "tax_tie"),
    "fin-gl-restructuring-asc420-roll": ("additions_tie", "paid_tie", "ending_tie"),
}


def check_runtime(input_text: str, output: str) -> list[str]:
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be one JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    if set(data) != TOP_KEYS:
        return ["FIX: Output must have exactly task_id, as_of_date, entity, rows, totals, and proof."]
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: task_id must be one of the fifteen supported GL task ids."]
    if not isinstance(data.get("as_of_date"), str):
        return ["FIX: as_of_date must be an ISO YYYY-MM-DD string."]
    try:
        _date(str(data["as_of_date"]), "as_of_date")
    except CardError:
        return ["FIX: as_of_date must be an ISO YYYY-MM-DD date."]
    if not isinstance(data.get("entity"), str) or not str(data["entity"]).strip():
        return ["FIX: entity must be a non-empty string."]
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        return ["FIX: rows must be a non-empty array of JSON objects."]
    totals = data.get("totals")
    errors = _keys(totals, TOTAL_KEYS[task_id], "totals")
    if errors:
        return errors
    proof = data.get("proof")
    errors = _keys(proof, set(PROOF_KEYS[task_id]), "proof")
    if errors:
        return errors
    assert isinstance(totals, dict) and isinstance(proof, dict)
    return VALIDATORS[task_id](rows, totals, proof)  # type: ignore[arg-type]


def _same(left: object, right: object) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        left_amount = _numv(left, Q8)
        right_amount = _numv(right, Q8)
        return left_amount is not None and right_amount is not None and left_amount == right_amount
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(_same(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right))
    return left == right


def _grade_common(case: dict[str, object], data: dict[str, object], expected: dict[str, object], task_id: str) -> list[str]:
    if data.get("task_id") != task_id or case.get("task_id") != task_id:
        return ["FIX: The output task_id must match the case task_id."]
    if not _same(expected, case.get("expected")):
        return ["FIX: The case expected value must match the deterministic solver."]
    if not _same(data, expected):
        return ["FIX: The output must match every expected field, row, total, and proof line."]
    return []


def _expected_rows(expected: dict[str, object]) -> list[dict[str, object]]:
    rows = expected.get("rows")
    assert isinstance(rows, list)
    return rows  # type: ignore[return-value]


def _expected_totals(expected: dict[str, object]) -> dict[str, object]:
    totals = expected.get("totals")
    assert isinstance(totals, dict)
    return totals


def _grade_treasury(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-treasury-stock-cost-retire")
    if errors:
        return errors
    totals = _expected_totals(expected)
    rows = _expected_rows(expected)
    if (_q2(totals.get("apic_end")) or Decimal("0")) < 0:
        return ["FIX: Treasury ending APIC must not be negative."]
    if not _eq(_q2(totals.get("cost_bought")) - (_q2(totals.get("cost_removed")) or Decimal("0")), _q2(totals.get("cost_remaining"))):
        return ["FIX: Treasury cost tie-out must hold."]
    if sum(_intv(row.get("shares")) or 0 for row in rows) != (_intv(totals.get("shares_disposed")) or 0):
        return ["FIX: Treasury disposed shares must tie."]
    return []


def _grade_warrant(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-warrant-liab-asc815-mtm")
    if errors:
        return errors
    totals = _expected_totals(expected)
    for row in _expected_rows(expected):
        if (_row_num(row, "fair_value") or Decimal("0")) - (_row_num(row, "prior_fv") or Decimal("0")) != _row_num(row, "change"):
            return ["FIX: Warrant change tie-out must hold."]
        if (_row_num(row, "fair_value") or Decimal("0")) - (_row_num(row, "reclass_to_equity") or Decimal("0")) != _row_num(row, "ending_liability"):
            return ["FIX: Warrant ending liability must tie."]
    if _q2(totals.get("fair_value_total")) != (_q2(totals.get("prior_fv_total")) or Decimal("0")) + (_q2(totals.get("change_total")) or Decimal("0")):
        return ["FIX: Warrant fair-value total must tie."]
    return []


def _grade_safe(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-safe-note-series-a-conv")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q6(totals.get("safe_ownership_pct")) or Decimal("0")) + (_q6(totals.get("series_a_ownership_pct")) or Decimal("0")) + (_q6(totals.get("founders_pct")) or Decimal("0")) != Decimal("100.000000"):
        return ["FIX: Pro-forma ownership must sum to 100 percent."]
    if (_q6(totals.get("pre_money_shares")) or Decimal("0")) + (_q6(totals.get("safe_shares")) or Decimal("0")) + (_q6(totals.get("series_a_shares")) or Decimal("0")) != _q6(totals.get("total_shares")):
        return ["FIX: Cap-table share totals must tie."]
    return []


def _grade_benefits(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-payroll-benefit-clearing")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("withheld_total")) or Decimal("0")) + (_q2(totals.get("employer_total")) or Decimal("0")) + (_q2(totals.get("cobra_total")) or Decimal("0")) - (_q2(totals.get("billed_total")) or Decimal("0")) != _q2(totals.get("variance_total")):
        return ["FIX: Benefit clearing variance must tie."]
    if (_q2(totals.get("ach_total")) or Decimal("0")) - (_q2(totals.get("billed_total")) or Decimal("0")) != _q2(totals.get("ach_variance")):
        return ["FIX: ACH variance must tie."]
    return []


def _grade_match(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-401k-match-trueup-accrual")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("match_total")) or Decimal("0")) - (_q2(totals.get("funded_total")) or Decimal("0")) != (_q2(totals.get("true_up_total")) or Decimal("0")) - (_q2(totals.get("excess_total")) or Decimal("0")):
        return ["FIX: 401k true-up and excess must tie."]
    for row in _expected_rows(expected):
        if (_row_num(row, "true_up") or Decimal("0")) != max(Decimal("0.00"), (_row_num(row, "annual_match") or Decimal("0")) - (_row_num(row, "funded") or Decimal("0"))):
            return ["FIX: Row true-up must equal the annual match shortfall."]
    return []


def _grade_draw(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-sales-draw-recovery-je")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("commission_total")) or Decimal("0")) != (_q2(totals.get("applied_total")) or Decimal("0")) + (_q2(totals.get("paid_total")) or Decimal("0")):
        return ["FIX: Commission offset and payout must tie."]
    if (_q2(totals.get("draw_begin_total")) or Decimal("0")) - (_q2(totals.get("applied_total")) or Decimal("0")) - (_q2(totals.get("writeoff_total")) or Decimal("0")) != _q2(totals.get("draw_end_total")):
        return ["FIX: Draw rollforward must tie."]
    return []


def _grade_royalty(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-royalty-advance-recoup")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("advance_total")) or Decimal("0")) - (_q2(totals.get("recouped_total")) or Decimal("0")) - (_q2(totals.get("impairment_total")) or Decimal("0")) != _q2(totals.get("ending_asset_total")):
        return ["FIX: Royalty advance asset must tie."]
    if (_q2(totals.get("earned_total")) or Decimal("0")) != (_q2(totals.get("recouped_total")) or Decimal("0")) + (_q2(totals.get("expense_total")) or Decimal("0")):
        return ["FIX: Royalty earned must tie to recoupment and expense."]
    return []


def _grade_poc(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-construction-poc-cie-bie")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("earned_total")) or Decimal("0")) != (_q2(totals.get("billings_total")) or Decimal("0")) + (_q2(totals.get("cie_total")) or Decimal("0")) - (_q2(totals.get("bie_total")) or Decimal("0")):
        return ["FIX: Earned revenue must tie to billings and over/under billings."]
    return []


def _grade_jib(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-oil-gas-jib-partner-bill")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("cost_alloc_total")) or Decimal("0")) != _q2(totals.get("cost_total")):
        return ["FIX: Joint-interest cost allocations must tie."]
    if (_q2(totals.get("revenue_alloc_total")) or Decimal("0")) != _q2(totals.get("revenue_net_total")):
        return ["FIX: Joint-interest revenue allocations must tie."]
    if (_q2(totals.get("net_due_total")) or Decimal("0")) != (_q2(totals.get("cost_alloc_total")) or Decimal("0")) - (_q2(totals.get("revenue_alloc_total")) or Decimal("0")):
        return ["FIX: Joint-interest net due must tie."]
    return []


def _grade_crypto(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-crypto-asu2023-08-fv-je")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("fair_value_total")) or Decimal("0")) - (_q2(totals.get("cost_total")) or Decimal("0")) != _q2(totals.get("cum_adj_total")):
        return ["FIX: Crypto cumulative fair-value adjustment must tie."]
    if (_q2(totals.get("fv_change_total")) or Decimal("0")) + (_q2(totals.get("sale_gain_total")) or Decimal("0")) != _q2(totals.get("ni_impact_total")):
        return ["FIX: Crypto net income impact must tie."]
    return []


def _grade_staking(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-staking-reward-basis-je")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if _q2(totals.get("income_total")) != _q2(totals.get("lot_basis_total")):
        return ["FIX: Staking income and lot basis must tie."]
    return []


def _grade_revolver(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-revolver-undrawn-fee-je")
    if errors:
        return errors
    totals = _expected_totals(expected)
    total = (_q2(totals.get("interest_total")) or Decimal("0")) + (_q2(totals.get("commitment_total")) or Decimal("0")) + (_q2(totals.get("lc_fee_total")) or Decimal("0")) + (_q2(totals.get("upfront_amort_total")) or Decimal("0"))
    if total != _q2(totals.get("total_expense")):
        return ["FIX: Revolver total expense must tie."]
    return []


def _grade_restate(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-asc250-prior-restate-je")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("re_reported")) or Decimal("0")) + (_q2(totals.get("re_adjustment")) or Decimal("0")) != _q2(totals.get("re_restated")):
        return ["FIX: Restated retained earnings must tie."]
    if (_q2(totals.get("re_adjustment")) or Decimal("0")) != -(_q2(totals.get("net_total")) or Decimal("0")):
        return ["FIX: Opening retained earnings must absorb the net-of-tax error."]
    return []


def _grade_discontinued(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-discontinued-ops-asc205")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("continuing_net")) or Decimal("0")) + (_q2(totals.get("discont_net")) or Decimal("0")) != _q2(totals.get("net_income")):
        return ["FIX: Continuing and discontinued net income must tie."]
    if (_q2(totals.get("continuing_tax")) or Decimal("0")) + (_q2(totals.get("discont_tax")) or Decimal("0")) != _q2(totals.get("tax_total")):
        return ["FIX: Continuing and discontinued tax must tie."]
    return []


def _grade_restructure(case: dict[str, object], data: dict[str, object], expected: dict[str, object]) -> list[str]:
    errors = _grade_common(case, data, expected, "fin-gl-restructuring-asc420-roll")
    if errors:
        return errors
    totals = _expected_totals(expected)
    if (_q2(totals.get("additions_total")) or Decimal("0")) - (_q2(totals.get("paid_total")) or Decimal("0")) != _q2(totals.get("ending_liability")):
        return ["FIX: Restructuring reserve rollforward must tie."]
    if (_q2(totals.get("severance_total")) or Decimal("0")) + (_q2(totals.get("facility_total")) or Decimal("0")) + (_q2(totals.get("retention_total")) or Decimal("0")) != _q2(totals.get("additions_total")):
        return ["FIX: Restructuring kind totals must tie."]
    return []


GRADERS = {
    "fin-gl-treasury-stock-cost-retire": _grade_treasury,
    "fin-gl-warrant-liab-asc815-mtm": _grade_warrant,
    "fin-gl-safe-note-series-a-conv": _grade_safe,
    "fin-gl-payroll-benefit-clearing": _grade_benefits,
    "fin-gl-401k-match-trueup-accrual": _grade_match,
    "fin-gl-sales-draw-recovery-je": _grade_draw,
    "fin-gl-royalty-advance-recoup": _grade_royalty,
    "fin-gl-construction-poc-cie-bie": _grade_poc,
    "fin-gl-oil-gas-jib-partner-bill": _grade_jib,
    "fin-gl-crypto-asu2023-08-fv-je": _grade_crypto,
    "fin-gl-staking-reward-basis-je": _grade_staking,
    "fin-gl-revolver-undrawn-fee-je": _grade_revolver,
    "fin-gl-asc250-prior-restate-je": _grade_restate,
    "fin-gl-discontinued-ops-asc205": _grade_discontinued,
    "fin-gl-restructuring-asc420-roll": _grade_restructure,
}


def _case_card(case: dict[str, object]) -> dict[str, object]:
    raw = case.get("input")
    if not isinstance(raw, str) or not raw.strip():
        raise CardError("the case has no card input")
    card = json.loads(raw)
    if not isinstance(card, dict):
        raise CardError("the case card must be one JSON object")
    return card


def check_grade(case: dict[str, object], output: str) -> list[str]:
    errors = check_runtime("", output)
    if errors:
        return errors
    task_id = case.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: The case task_id must be one of the fifteen supported GL task ids."]
    try:
        card = _case_card(case)
        expected = json.loads(render(json.dumps(card, ensure_ascii=False)))
    except (CardError, ValueError):
        return ["FIX: The case input card could not be solved."]
    if expected.get("task_id") != task_id:
        return ["FIX: The case input card task_id must match the case task_id."]
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be one JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be one JSON object."]
    return GRADERS[task_id](case, data, expected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: Could not read the case or output file.")
        return 1
    if not isinstance(case, dict):
        print("FIX: The case must be one JSON object.")
        return 1
    errors = check_runtime(str(case.get("input", "")), output) if args.phase == "runtime" else check_grade(case, output)
    if errors:
        print("\n".join(errors))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
