#!/usr/bin/env python3
"""Deterministic renderer for the fin-gl-treasury-stock-cost-retire Project 90 skill.

The student copies one flat GL task card. This renderer dispatches on task_id to fifteen
dedicated solvers: treasury stock, ASC 815 warrants, SAFE conversion, benefit clearing,
401(k) true-up, sales draws, royalty advances, ASC 606 percent complete, oil and gas JIB,
ASU 2023-08 crypto, staking rewards, revolver interest, ASC 250 restatement, ASC 205
discontinued operations, and ASC 420 restructuring.

Input  (--input): the student's raw JSON card with task_id, as_of_date, entity,
                  params, and records.
Output (stdout):  one canonical computed JSON object, or rule-only FIX: lines with exit 1.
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        print(render(raw))
    except CardError as exc:
        print(f"FIX: {exc}")
        return 1
    except (OSError, ValueError):
        print("FIX: Could not read the input card.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
