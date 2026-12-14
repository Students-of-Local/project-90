#!/usr/bin/env python3
"""Deterministic two-layer checker for the benefits-plan-compare skill.

Layer 1 (`runtime`) reads the case brief and the rendered result, never the
expected answer. It re-parses the brief, proves the task id comes from the brief
signature, grounds the entity, date, record count and row labels verbatim,
compares every copied number in order, and re-derives each task's arithmetic so
every domain tie-out holds. Diagnostics name the rule that failed, never an
expected value.

Layer 2 (`grade`) runs Layer 1, then dispatches on task id to one of twenty
task-specific graders that compare every expected field and value.

Both layers import as `check_runtime(input_text, output)` and
`check_grade(case, output)`, and run as a CLI:
check.py runtime|grade --case CASE.json --output OUTPUT.json
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "benefits-plan-compare",
    "cam-utility-split",
    "commission-tier-reconcile",
    "contractor-bid-compare",
    "corporate-minutes-format",
    "dpa-subprocessor-table",
    "gdpr-dsar-checklist",
    "hoa-bylaw-rule-card",
    "insurance-coi-verify",
    "interview-rubric-matrix",
    "jd-compliance-checklist",
    "lease-renewal-notice-calc",
    "maintenance-ticket-route",
    "mls-listing-normalize",
    "msa-liability-cap-extract",
    "offer-letter-field-check",
    "onboarding-day-plan",
    "org-chart-cycle-check",
    "patent-deadline-calc",
    "property-tax-escrow-check",
)

ENVELOPE = ("task_id", "entity", "as_of", "records", "counts", "echo", "result", "tie_out")
HEADER_KEYS = {"entity", "as_of", "records"}
IGNORE_KEYS = {"task", "task_id", "task id"}
NUM_RE = re.compile(r"\d+(?:\.\d+)?")
TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _.-]*?)\s*[:=]\s*(.+)$")
TRADES = ("plumbing", "hvac", "electrical", "appliance", "pest")
LOCATIONS = ("onsite", "hybrid", "remote")
OWNERS = ("IT", "HR", "Manager")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _qc(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def _dec(text: str) -> Decimal | None:
    try:
        value = Decimal(str(text).strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _is_int(value: Any, low: int | None = None, high: int | None = None) -> bool:
    if not isinstance(value, int) or isinstance(value, bool):
        return False
    if low is not None and value < low:
        return False
    if high is not None and value > high:
        return False
    return True


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _keys_exact(value: Any, keys: tuple[str, ...]) -> bool:
    return isinstance(value, dict) and set(value) == set(keys)


def _check(errors: list[str], ok: bool, message: str) -> None:
    if not ok:
        errors.append("FIX: " + message)


def _loads(text: str) -> dict[str, Any] | None:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(raw[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _parse_brief(text: str) -> tuple[list[tuple[str, str, str]], str, str, int] | None:
    items: list[tuple[str, str, str]] = []
    entity = ""
    as_of = ""
    record_text = ""
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if line[:2] in {"- ", "* "}:
            line = line[2:].strip()
        if not line:
            continue
        colon = line.find(":")
        equals = line.find("=")
        cuts = [pos for pos in (colon, equals) if pos > 0]
        if not cuts:
            continue
        cut = min(cuts)
        label = line[:cut].strip()
        value = line[cut + 1 :].strip()
        if not label or not value or LINE_RE.fullmatch(line) is None:
            return None
        key = _norm(label)
        if key in IGNORE_KEYS:
            continue
        if key in HEADER_KEYS:
            if key == "entity":
                if entity:
                    return None
                entity = value
            elif key == "as_of":
                if as_of:
                    return None
                as_of = value
            else:
                if record_text:
                    return None
                record_text = value
            continue
        items.append((key, label, value))
    if not entity or not as_of or not record_text or not items:
        return None
    if not re.fullmatch(r"\d+", record_text):
        return None
    return items, entity, as_of, int(record_text)


def _signature(keys: set[str]) -> str | None:
    def has(prefix: str) -> bool:
        return any(key.startswith(prefix) for key in keys)

    if has("plan_"):
        return "benefits-plan-compare"
    if has("unit_") and "bill" in keys:
        return "cam-utility-split"
    if has("tier_") and has("rep_"):
        return "commission-tier-reconcile"
    if has("bid_"):
        return "contractor-bid-compare"
    if "meeting" in keys and has("motion_"):
        return "corporate-minutes-format"
    if has("processor_"):
        return "dpa-subprocessor-table"
    if "request" in keys and has("system_"):
        return "gdpr-dsar-checklist"
    if {"pets", "parking", "rental"} <= keys:
        return "hoa-bylaw-rule-card"
    if has("policy_"):
        return "insurance-coi-verify"
    if has("note_") and {"rubric", "panel"} <= keys:
        return "interview-rubric-matrix"
    if has("draft_"):
        return "jd-compliance-checklist"
    if has("lease_"):
        return "lease-renewal-notice-calc"
    if has("ticket_"):
        return "maintenance-ticket-route"
    if has("listing_"):
        return "mls-listing-normalize"
    if has("msa_"):
        return "msa-liability-cap-extract"
    if {"approved", "letter"} <= keys:
        return "offer-letter-field-check"
    if has("hire_") and has("task_"):
        return "onboarding-day-plan"
    if has("emp_"):
        return "org-chart-cycle-check"
    if has("filing_"):
        return "patent-deadline-calc"
    if has("escrow_"):
        return "property-tax-escrow-check"
    return None


def _add_months(start: datetime.date, months: int) -> datetime.date:
    year = start.year + (start.month - 1 + months) // 12
    month = (start.month - 1 + months) % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def _add_business_days(start: datetime.date, days: int) -> datetime.date:
    current = start
    while current.weekday() >= 5:
        current = current + datetime.timedelta(days=1)
    added = 0
    while added < days:
        current = current + datetime.timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def _need_rows(value: Any, errors: list[str], message: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value or not all(isinstance(row, dict) for row in value):
        errors.append("FIX: " + message)
        return []
    return value


def _label_rows(rows: list[dict[str, Any]], counts: dict[str, Any], errors: list[str], message: str) -> bool:
    ok = True
    for row in rows:
        if not _is_text(row.get("id")) or _norm(row["id"]) not in counts:
            errors.append("FIX: " + message)
            ok = False
    return ok


def _cents(value: Any) -> bool:
    return _is_int(value, 0)


def _run_benefits(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "best_plan", "best_worst_cents", "spread_cents")
    if not _keys_exact(result, keys):
        errors.append("FIX: a plan comparison must carry the plan rows, the best plan, its worst case, and the spread.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of plan rows.")
    if len(rows) < 2:
        errors.append("FIX: a plan comparison needs at least two plans.")
        return
    if not _label_rows(rows, counts, errors, "every plan row id must copy a plan label from the brief."):
        return
    worst: list[int] = []
    for row in rows:
        if not _keys_exact(row, ("id", "premium_cents", "annual_premium_cents", "deductible_cents", "oop_max_cents", "hsa_cents", "worst_case_cents")):
            errors.append("FIX: every plan row must carry premium, deductible, OOP max, HSA, annual premium, and worst case.")
            return
        if not all(_cents(row[key]) for key in ("premium_cents", "annual_premium_cents", "deductible_cents", "oop_max_cents", "hsa_cents")):
            errors.append("FIX: every plan amount must be a non-negative whole number of cents.")
            return
        _check(errors, row["annual_premium_cents"] == row["premium_cents"] * 12, "annual premium must equal twelve monthly premiums.")
        _check(errors, row["worst_case_cents"] == row["annual_premium_cents"] + row["oop_max_cents"] - row["hsa_cents"], "worst case must equal annual premium plus OOP max minus HSA.")
        _check(errors, row["hsa_cents"] <= row["oop_max_cents"], "an HSA contribution must not exceed the OOP max.")
        worst.append(row["worst_case_cents"])
    best = min(rows, key=lambda row: (row["worst_case_cents"], row["id"]))
    _check(errors, result["best_plan"] == best["id"], "best plan must be the plan with the lowest worst case.")
    _check(errors, result["best_worst_cents"] == best["worst_case_cents"], "best worst case must equal the best plan worst case.")
    _check(errors, result["spread_cents"] == max(worst) - min(worst), "spread must equal the highest worst case minus the lowest.")


def _run_cam(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "basis", "bill_total_cents", "sum_shares_cents", "largest_share_id")
    if not _keys_exact(result, keys):
        errors.append("FIX: a utility split must carry the unit rows, basis, bill total, share sum, and largest share.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of unit rows.")
    if not _label_rows(rows, counts, errors, "every unit row id must copy a unit label from the brief."):
        return
    if result["basis"] not in {"sqft", "headcount"}:
        errors.append("FIX: the split basis must be sqft or headcount.")
        return
    total = result["bill_total_cents"]
    if not _cents(total):
        errors.append("FIX: the bill total must be a non-negative whole number of cents.")
        return
    weights: list[int] = []
    for row in rows:
        if not _keys_exact(row, ("id", "weight", "share_cents")) or not _is_int(row["weight"], 1) or not _cents(row["share_cents"]):
            errors.append("FIX: every unit row must carry a positive weight and a non-negative share.")
            return
        weights.append(row["weight"])
    denominator = sum(weights)
    _check(errors, result["sum_shares_cents"] == sum(row["share_cents"] for row in rows), "share sum must equal the sum of unit shares.")
    _check(errors, result["sum_shares_cents"] == total, "the unit shares must add up to the bill total.")
    for row, weight in zip(rows, weights):
        numerator = total * weight
        floor = numerator // denominator
        _check(errors, floor <= row["share_cents"] <= floor + 1, "every share must be its proportional floor or one cent above it.")
    largest = max(rows, key=lambda row: (row["share_cents"], row["id"]))
    _check(errors, result["largest_share_id"] == largest["id"], "largest share id must be the unit with the largest share.")


def _run_commission(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "total_payout_cents", "top_rep")
    if not _keys_exact(result, keys):
        errors.append("FIX: a commission ledger must carry the rep rows, the total payout, and the top rep.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of rep rows.")
    if not _label_rows(rows, counts, errors, "every rep row id must copy a rep label from the brief."):
        return
    payouts: list[int] = []
    for row in rows:
        if not _keys_exact(row, ("id", "closed_cents", "gross_cents", "clawback_cents", "payout_cents", "attainment_bp")):
            errors.append("FIX: every rep row must carry closed, gross, clawback, payout, and attainment.")
            return
        if not all(_cents(row[key]) for key in ("closed_cents", "gross_cents", "clawback_cents", "payout_cents")):
            errors.append("FIX: every rep amount must be a non-negative whole number of cents.")
            return
        if not _is_int(row["attainment_bp"], 0, 10000):
            errors.append("FIX: attainment must be whole basis points from zero to ten thousand.")
            return
        _check(errors, row["payout_cents"] == row["gross_cents"] - row["clawback_cents"], "rep payout must equal gross commission minus clawback.")
        payouts.append(row["payout_cents"])
    _check(errors, result["total_payout_cents"] == sum(payouts), "total payout must equal the sum of rep payouts.")
    top = max(rows, key=lambda row: (row["payout_cents"], row["id"]))
    _check(errors, result["top_rep"] == top["id"], "top rep must be the rep with the highest payout.")


def _run_bid(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "best_bid", "lowest_total_cents", "highest_total_cents", "spread_cents")
    if not _keys_exact(result, keys):
        errors.append("FIX: a bid comparison must carry the bid rows, the best bid, the totals, and the spread.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of bid rows.")
    if not _label_rows(rows, counts, errors, "every bid row id must copy a bid label from the brief."):
        return
    totals: list[int] = []
    for row in rows:
        expected = ("id", "labor_cents", "materials_cents", "permit_cents", "subtotal_cents", "warranty_years", "exclusion_count")
        if not _keys_exact(row, expected):
            errors.append("FIX: every bid row must carry labor, materials, permit, subtotal, warranty, and exclusions.")
            return
        if not all(_cents(row[key]) for key in ("labor_cents", "materials_cents", "permit_cents", "subtotal_cents")):
            errors.append("FIX: every bid amount must be a non-negative whole number of cents.")
            return
        if not _is_int(row["warranty_years"], 0) or not _is_int(row["exclusion_count"], 0):
            errors.append("FIX: bid warranty years and exclusions must be non-negative whole numbers.")
            return
        _check(errors, row["subtotal_cents"] == row["labor_cents"] + row["materials_cents"] + row["permit_cents"], "bid subtotal must equal labor plus materials plus permit.")
        totals.append(row["subtotal_cents"])
    best = min(rows, key=lambda row: (row["subtotal_cents"], row["id"]))
    worst = max(rows, key=lambda row: (row["subtotal_cents"], row["id"]))
    _check(errors, result["best_bid"] == best["id"], "best bid must be the bid with the lowest subtotal.")
    _check(errors, result["lowest_total_cents"] == min(totals), "lowest total must equal the smallest subtotal.")
    _check(errors, result["highest_total_cents"] == max(totals), "highest total must equal the largest subtotal.")
    _check(errors, result["spread_cents"] == max(totals) - min(totals), "spread must equal the highest subtotal minus the lowest.")


def _run_minutes(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "present", "threshold", "quorum", "motions_total", "motions_passed", "status")
    if not _keys_exact(result, keys):
        errors.append("FIX: minutes must carry the motion rows, present and threshold counts, quorum, tallies, and status.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of motion rows.")
    if not _label_rows(rows, counts, errors, "every motion row id must copy a motion label from the brief."):
        return
    if not _is_int(result["present"], 0) or not _is_int(result["threshold"], 1):
        errors.append("FIX: present and threshold counts must be whole numbers.")
        return
    passed = 0
    for row in rows:
        if not _keys_exact(row, ("id", "yea", "nay", "abstain", "passed")):
            errors.append("FIX: every motion row must carry yea, nay, abstain, and the passed flag.")
            return
        if not all(_is_int(row[key], 0) for key in ("yea", "nay", "abstain")) or not isinstance(row["passed"], bool):
            errors.append("FIX: vote counts must be non-negative whole numbers and passed must be a boolean.")
            return
        _check(errors, row["passed"] is (row["yea"] > row["nay"]), "a motion passes only when yea exceeds nay.")
        if row["passed"]:
            passed += 1
    _check(errors, result["motions_total"] == len(rows), "motions total must equal the motion rows.")
    _check(errors, result["motions_passed"] == passed, "motions passed must equal the passing motion rows.")
    _check(errors, result["quorum"] is (result["present"] >= result["threshold"]), "quorum must be true exactly when present meets the threshold.")
    valid = result["quorum"] and passed == len(rows)
    _check(errors, result["status"] == ("VALID" if valid else "INVALID"), "status must agree with quorum and the motion outcomes.")


def _run_dpa(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "processors", "scc_count", "max_breach_hours", "min_delete_days", "strictest_processor")
    if not _keys_exact(result, keys):
        errors.append("FIX: a sub-processor table must carry the rows, counts, breach maximum, deletion minimum, and strictest processor.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of processor rows.")
    if not _label_rows(rows, counts, errors, "every processor row id must copy a processor label from the brief."):
        return
    for row in rows:
        expected = ("id", "country", "scc", "breach_hours", "delete_days", "clause")
        if not _keys_exact(row, expected):
            errors.append("FIX: every processor row must carry country, SCC, breach hours, deletion days, and clause.")
            return
        if not _is_text(row["country"]) or len(row["country"]) != 2:
            errors.append("FIX: every processor country must be a two letter code.")
            return
        if not _is_int(row["breach_hours"], 1) or not _is_int(row["delete_days"], 1):
            errors.append("FIX: breach hours and deletion days must be positive whole numbers.")
            return
    _check(errors, result["processors"] == len(rows), "processor count must equal the processor rows.")
    _check(errors, result["scc_count"] == sum(1 for row in rows if row["scc"] != "NONE"), "SCC count must equal the rows with a mechanism.")
    _check(errors, result["max_breach_hours"] == max(row["breach_hours"] for row in rows), "max breach hours must equal the largest row value.")
    _check(errors, result["min_delete_days"] == min(row["delete_days"] for row in rows), "min delete days must equal the smallest row value.")
    strictest = max(rows, key=lambda row: (row["breach_hours"], row["id"]))
    _check(errors, result["strictest_processor"] == strictest["id"], "strictest processor must be the row with the longest breach window.")


def _run_dsar(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "request_id", "received", "deadline", "statutory_days", "export_count", "delete_count")
    if not _keys_exact(result, keys):
        errors.append("FIX: a DSAR worklist must carry the system rows, request id, dates, and action counts.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of system rows.")
    if not _label_rows(rows, counts, errors, "every system row id must copy a system label from the brief."):
        return
    for row in rows:
        if not _keys_exact(row, ("id", "name", "scope", "action")):
            errors.append("FIX: every system row must carry the name, scope, and action.")
            return
        if row["scope"] not in {"export", "delete"}:
            errors.append("FIX: every system scope must be export or delete.")
            return
        _check(errors, row["action"] == ("export_copy" if row["scope"] == "export" else "erase"), "system action must follow its scope.")
    try:
        received = datetime.date.fromisoformat(str(result["received"]))
        deadline = datetime.date.fromisoformat(str(result["deadline"]))
    except ValueError:
        errors.append("FIX: the request and deadline dates must be ISO dates.")
        return
    _check(errors, result["statutory_days"] == 30, "the statutory response window must be thirty days.")
    _check(errors, deadline - received == datetime.timedelta(days=30), "the deadline must equal the received date plus thirty days.")
    _check(errors, result["export_count"] == sum(1 for row in rows if row["scope"] == "export"), "export count must equal the export rows.")
    _check(errors, result["delete_count"] == sum(1 for row in rows if row["scope"] == "delete"), "delete count must equal the delete rows.")


def _run_hoa(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "pet_limit", "pet_weight_lb", "parking_spaces", "rental_min_days", "quiet_start", "quiet_end", "fine_cents")
    if not _keys_exact(result, keys):
        errors.append("FIX: an HOA rule card must carry the rule rows and every numeric limit.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of rule rows.")
    if len(rows) != 5:
        errors.append("FIX: the rule card must carry the five rule rows.")
        return
    if not _label_rows(rows, counts, errors, "every rule row id must copy a rule label from the brief."):
        return
    values: list[Any] = [None] * 5
    shapes = (
        ("id", "pet_count", "pet_weight_lb"),
        ("id", "parking_spaces"),
        ("id", "rental_min_days"),
        ("id", "quiet_start", "quiet_end"),
        ("id", "fine_cents"),
    )
    for index, row in enumerate(rows):
        if not _keys_exact(row, shapes[index]):
            errors.append("FIX: the rule rows must follow the pet, parking, rental, quiet, and fine shapes.")
            return
    _check(errors, all(_is_int(row, 0) for row in (rows[0]["pet_count"], rows[0]["pet_weight_lb"], rows[1]["parking_spaces"], rows[2]["rental_min_days"])), "rule limits must be non-negative whole numbers.")
    _check(errors, rows[0]["pet_weight_lb"] >= 1, "the pet weight limit must be positive.")
    _check(errors, rows[2]["rental_min_days"] >= 1, "the minimum rental term must be positive.")
    _check(errors, TIME_RE.fullmatch(str(rows[3]["quiet_start"])) is not None and TIME_RE.fullmatch(str(rows[3]["quiet_end"])) is not None, "quiet hours must be HH:MM times.")
    _check(errors, rows[3]["quiet_start"] != rows[3]["quiet_end"], "quiet hours start and end must differ.")
    _check(errors, _cents(rows[4]["fine_cents"]) and rows[4]["fine_cents"] > 0, "the first fine must be a positive whole number of cents.")
    _check(errors, result["pet_limit"] == rows[0]["pet_count"], "pet limit must equal the pets row.")
    _check(errors, result["pet_weight_lb"] == rows[0]["pet_weight_lb"], "pet weight limit must equal the pets row.")
    _check(errors, result["parking_spaces"] == rows[1]["parking_spaces"], "parking spaces must equal the parking row.")
    _check(errors, result["rental_min_days"] == rows[2]["rental_min_days"], "rental minimum must equal the rental row.")
    _check(errors, result["quiet_start"] == rows[3]["quiet_start"] and result["quiet_end"] == rows[3]["quiet_end"], "quiet hours must equal the quiet row.")
    _check(errors, result["fine_cents"] == rows[4]["fine_cents"], "fine must equal the fine row.")


def _run_coi(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "policies", "passing", "failing", "verdict")
    if not _keys_exact(result, keys):
        errors.append("FIX: a COI audit must carry the policy rows, counts, and verdict.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of policy rows.")
    if not _label_rows(rows, counts, errors, "every policy row id must copy a policy label from the brief."):
        return
    passing = 0
    for row in rows:
        expected = ("id", "limit_cents", "minimum_cents", "expires", "limit_ok", "expiry_ok", "passed")
        if not _keys_exact(row, expected):
            errors.append("FIX: every policy row must carry the limit, minimum, expiry, and pass flags.")
            return
        if not _cents(row["limit_cents"]) or not _cents(row["minimum_cents"]):
            errors.append("FIX: policy limits and minimums must be non-negative whole numbers of cents.")
            return
        _check(errors, row["limit_ok"] is (row["limit_cents"] >= row["minimum_cents"]), "the limit flag must agree with the limit against the minimum.")
        try:
            datetime.date.fromisoformat(str(row["expires"]))
        except ValueError:
            errors.append("FIX: every policy expiry must be an ISO date.")
            return
        _check(errors, row["passed"] is (row["limit_ok"] and row["expiry_ok"]), "a policy passes only when the limit and the expiry both pass.")
        if row["passed"]:
            passing += 1
    _check(errors, result["policies"] == len(rows), "policy count must equal the policy rows.")
    _check(errors, result["passing"] == passing, "passing count must equal the passing rows.")
    _check(errors, result["failing"] == len(rows) - passing, "failing count must equal the failing rows.")
    _check(errors, result["verdict"] == ("PASS" if passing == len(rows) else "FAIL"), "verdict must agree with the passing rows.")


def _run_interview(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "competencies", "covered", "missing", "notes", "unlisted_interviewers", "matrix_ok")
    if not _keys_exact(result, keys):
        errors.append("FIX: an interview matrix must carry the note rows, competency lists, and counts.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of note rows.")
    if not _label_rows(rows, counts, errors, "every note row id must copy a note label from the brief."):
        return
    competencies = result["competencies"]
    if not isinstance(competencies, list) or not competencies or not all(_is_text(name) for name in competencies):
        errors.append("FIX: the rubric competencies must be a non-empty list of names.")
        return
    for row in rows:
        if not _keys_exact(row, ("id", "competency", "interviewer", "rating", "evidence")):
            errors.append("FIX: every note row must carry competency, interviewer, rating, and evidence.")
            return
        if row["competency"] not in competencies:
            errors.append("FIX: every note competency must come from the rubric.")
            return
        if not _is_int(row["rating"], 1, 5) or not _is_text(row["evidence"]):
            errors.append("FIX: note ratings must run one to five and evidence must be text.")
            return
    _check(errors, result["notes"] == len(rows), "note count must equal the note rows.")
    covered = [name for name in competencies if any(row["competency"] == name for row in rows)]
    _check(errors, result["covered"] == covered, "covered competencies must follow the rubric order.")
    _check(errors, result["missing"] == [name for name in competencies if name not in covered], "missing competencies must be the rubric names with no note.")
    _check(errors, result["unlisted_interviewers"] == 0, "no note may name an interviewer outside the panel.")
    _check(errors, result["matrix_ok"] is True, "matrix_ok must be true when the matrix is grounded.")


def _run_jd(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "salary_min_cents", "salary_max_cents", "location", "eeo_ok", "years_min", "years_max", "fail_count", "verdict")
    if not _keys_exact(result, keys):
        errors.append("FIX: a job description audit must carry the check rows, salary bounds, location, EEO, years, and verdict.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of check rows.")
    if len(rows) != 4:
        errors.append("FIX: the audit must carry the four required checks.")
        return
    ids = [row.get("id") for row in rows]
    if ids != ["salary_bounds", "location", "eeo", "years_bounds"]:
        errors.append("FIX: the check rows must be salary bounds, location, EEO, and years bounds.")
        return
    if not all(isinstance(row.get("passed"), bool) for row in rows):
        errors.append("FIX: every check row must carry a boolean passed flag.")
        return
    if not _cents(result["salary_min_cents"]) or not _cents(result["salary_max_cents"]):
        errors.append("FIX: salary bounds must be non-negative whole numbers of cents.")
        return
    _check(errors, rows[0]["passed"] is (result["salary_min_cents"] <= result["salary_max_cents"]), "the salary check must agree with the bounds.")
    _check(errors, rows[1]["passed"] is (result["location"] in LOCATIONS), "the location check must agree with the location enum.")
    _check(errors, rows[2]["passed"] is (result["eeo_ok"] is True), "the EEO check must agree with the EEO flag.")
    _check(errors, rows[3]["passed"] is (result["years_min"] <= result["years_max"]), "the years check must agree with the year bounds.")
    failing = sum(1 for row in rows if not row["passed"])
    _check(errors, result["fail_count"] == failing, "fail count must equal the failing checks.")
    _check(errors, result["verdict"] == ("PASS" if failing == 0 else "FAIL"), "verdict must agree with the failing checks.")


def _run_lease(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "notice_days", "window_days", "capped_increase_pct", "cap_applied", "new_rent_cents")
    if not _keys_exact(result, keys):
        errors.append("FIX: a lease schedule must carry the lease rows, notice window, capped increase, and new rent.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of lease rows.")
    if not _label_rows(rows, counts, errors, "every lease row id must copy a lease label from the brief."):
        return
    for row in rows:
        expected = ("id", "end", "earliest_notice", "latest_notice", "notice_days", "rent_cents", "requested_increase_pct", "cap_pct", "capped_increase_pct", "new_rent_cents")
        if not _keys_exact(row, expected):
            errors.append("FIX: every lease row must carry the dates, notice days, rent, and increase fields.")
            return
        if not _is_int(row["notice_days"], 30) or not _cents(row["rent_cents"]) or not _cents(row["new_rent_cents"]):
            errors.append("FIX: lease notice days and rent amounts must be positive whole numbers.")
            return
        increase = _dec(row["requested_increase_pct"])
        cap = _dec(row["cap_pct"])
        capped = _dec(row["capped_increase_pct"])
        if increase is None or cap is None or capped is None:
            errors.append("FIX: lease increase percentages must be plain numbers.")
            return
        expected_capped = increase if increase < cap else cap
        _check(errors, capped == expected_capped, "capped increase must be the smaller of the requested increase and the cap.")
        expected_rent = _qc(Decimal(row["rent_cents"]) * (Decimal(100) + capped) / Decimal(100))
        _check(errors, row["new_rent_cents"] == expected_rent, "new rent must equal rent times one plus the capped increase.")
        try:
            end = datetime.date.fromisoformat(str(row["end"]))
            earliest = datetime.date.fromisoformat(str(row["earliest_notice"]))
            latest = datetime.date.fromisoformat(str(row["latest_notice"]))
        except ValueError:
            errors.append("FIX: lease dates must be ISO dates.")
            return
        _check(errors, earliest == end - datetime.timedelta(days=row["notice_days"]), "earliest notice must be the end date minus the notice days.")
        _check(errors, latest == end - datetime.timedelta(days=30), "latest notice must be thirty days before the end date.")
    first = rows[0]
    _check(errors, result["notice_days"] == first["notice_days"], "the summary notice days must equal the first lease row.")
    _check(errors, result["new_rent_cents"] == first["new_rent_cents"], "the summary new rent must equal the first lease row.")
    _check(errors, result["capped_increase_pct"] == first["capped_increase_pct"], "the summary capped increase must equal the first lease row.")
    latest = datetime.date.fromisoformat(str(first["latest_notice"]))
    earliest = datetime.date.fromisoformat(str(first["earliest_notice"]))
    _check(errors, result["window_days"] == (latest - earliest).days, "the notice window must be the days from earliest to latest.")


def _run_ticket(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "tickets", "emergency_count", "routine_count", "trades", "max_sla_hours")
    if not _keys_exact(result, keys):
        errors.append("FIX: a dispatch ticket set must carry the ticket rows, counts, trades, and SLA maximum.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of ticket rows.")
    if not _label_rows(rows, counts, errors, "every ticket row id must copy a ticket label from the brief."):
        return
    emergency = 0
    for row in rows:
        expected = ("id", "unit", "trade", "symptom", "priority", "sla_hours")
        if not _keys_exact(row, expected):
            errors.append("FIX: every ticket row must carry unit, trade, symptom, priority, and SLA.")
            return
        if row["trade"] not in TRADES or row["priority"] not in {"emergency", "routine"}:
            errors.append("FIX: ticket trades and priorities must use the allowed values.")
            return
        _check(errors, row["sla_hours"] == (4 if row["priority"] == "emergency" else 72), "the SLA must be four hours for emergency and seventy-two for routine.")
        if row["priority"] == "emergency":
            emergency += 1
    _check(errors, result["tickets"] == len(rows), "ticket count must equal the ticket rows.")
    _check(errors, result["emergency_count"] == emergency, "emergency count must equal the emergency rows.")
    _check(errors, result["routine_count"] == len(rows) - emergency, "routine count must equal the routine rows.")
    _check(errors, result["trades"] == sorted({row["trade"] for row in rows}), "trades must be the sorted unique ticket trades.")
    _check(errors, result["max_sla_hours"] == max(row["sla_hours"] for row in rows), "max SLA must equal the largest ticket SLA.")


def _run_mls(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "listings", "best_value_id", "min_price_per_sqft_cents", "max_price_per_sqft_cents")
    if not _keys_exact(result, keys):
        errors.append("FIX: a normalized listing set must carry the listing rows, the best value, and the price per square foot range.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of listing rows.")
    if not _label_rows(rows, counts, errors, "every listing row id must copy a listing label from the brief."):
        return
    per_sqft: list[int] = []
    for row in rows:
        expected = ("id", "price_cents", "beds", "baths", "sqft", "lot_acres", "year_built", "hoa_monthly_cents", "tax_annual_cents", "price_per_sqft_cents")
        if not _keys_exact(row, expected):
            errors.append("FIX: every listing row must carry price, beds, baths, square footage, lot, year, HOA, tax, and price per square foot.")
            return
        if not _cents(row["price_cents"]) or not _is_int(row["sqft"], 1) or not _is_int(row["beds"], 0):
            errors.append("FIX: listing price, square footage, and bedroom counts must be whole numbers.")
            return
        _check(errors, row["price_per_sqft_cents"] == _qc(Decimal(row["price_cents"]) / Decimal(row["sqft"])), "price per square foot must equal price over square footage.")
        per_sqft.append(row["price_per_sqft_cents"])
    best = min(rows, key=lambda row: (row["price_per_sqft_cents"], row["id"]))
    _check(errors, result["listings"] == len(rows), "listing count must equal the listing rows.")
    _check(errors, result["best_value_id"] == best["id"], "best value must be the listing with the lowest price per square foot.")
    _check(errors, result["min_price_per_sqft_cents"] == min(per_sqft), "the minimum price per square foot must equal the smallest row value.")
    _check(errors, result["max_price_per_sqft_cents"] == max(per_sqft), "the maximum price per square foot must equal the largest row value.")


def _run_msa(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "contracts", "max_cap_months", "governing_laws", "min_notice_days")
    if not _keys_exact(result, keys):
        errors.append("FIX: an MSA extraction must carry the contract rows, counts, laws, and notice minimum.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of contract rows.")
    if not _label_rows(rows, counts, errors, "every contract row id must copy a contract label from the brief."):
        return
    for row in rows:
        expected = ("id", "cap_months", "carveout_count", "governing_law", "termination_notice_days")
        if not _keys_exact(row, expected):
            errors.append("FIX: every contract row must carry the cap months, carve-outs, governing law, and notice days.")
            return
        if not _is_int(row["cap_months"], 1) or not _is_int(row["carveout_count"], 0) or not _is_int(row["termination_notice_days"], 1):
            errors.append("FIX: contract month, carve-out, and notice counts must be positive whole numbers.")
            return
    _check(errors, result["contracts"] == len(rows), "contract count must equal the contract rows.")
    _check(errors, result["max_cap_months"] == max(row["cap_months"] for row in rows), "max cap months must equal the largest row value.")
    _check(errors, result["governing_laws"] == sorted({row["governing_law"] for row in rows}), "governing laws must be the sorted unique row values.")
    _check(errors, result["min_notice_days"] == min(row["termination_notice_days"] for row in rows), "min notice days must equal the smallest row value.")


def _run_offer(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "mismatch_count", "mismatches", "verdict")
    if not _keys_exact(result, keys):
        errors.append("FIX: an offer audit must carry the field rows, mismatch count, mismatch names, and verdict.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of field rows.")
    if [row.get("id") for row in rows] != ["name", "title", "start", "base", "equity", "signon"]:
        errors.append("FIX: the offer rows must be name, title, start, base, equity, and sign-on.")
        return
    mismatches: list[str] = []
    for row in rows:
        if not _keys_exact(row, ("id", "approved", "letter", "match")):
            errors.append("FIX: every offer row must carry the approved value, the letter value, and the match flag.")
            return
        if not _is_text(row["approved"]) or not _is_text(row["letter"]):
            errors.append("FIX: offer values must be non-empty text.")
            return
        _check(errors, row["match"] is (row["approved"].strip() == row["letter"].strip()), "the match flag must compare the approved and letter values exactly.")
        if not row["match"]:
            mismatches.append(row["id"])
    _check(errors, result["mismatch_count"] == len(mismatches), "mismatch count must equal the mismatching fields.")
    _check(errors, result["mismatches"] == mismatches, "mismatches must name the mismatching fields in order.")
    _check(errors, result["verdict"] == ("PASS" if not mismatches else "FAIL"), "verdict must agree with the mismatching fields.")


def _run_onboarding(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "hire", "role", "start", "tasks", "last_due", "zero_weekend")
    if not _keys_exact(result, keys):
        errors.append("FIX: an onboarding plan must carry the task rows, hire, role, start date, count, last due date, and weekend flag.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of task rows.")
    if not _label_rows(rows, counts, errors, "every task row id must copy a task label from the brief."):
        return
    try:
        start = datetime.date.fromisoformat(str(result["start"]))
    except ValueError:
        errors.append("FIX: the hire start date must be an ISO date.")
        return
    dues: list[str] = []
    for row in rows:
        if not _keys_exact(row, ("id", "owner", "day", "due")):
            errors.append("FIX: every task row must carry the owner, day offset, and due date.")
            return
        if row["owner"] not in OWNERS or not _is_int(row["day"], 0, 90):
            errors.append("FIX: task owners must be IT, HR, or Manager and day offsets must be whole numbers.")
            return
        try:
            due = datetime.date.fromisoformat(str(row["due"]))
        except ValueError:
            errors.append("FIX: every task due date must be an ISO date.")
            return
        _check(errors, due == _add_business_days(start, row["day"]), "every due date must be the start date advanced by the business-day offset.")
        _check(errors, due.weekday() < 5, "no task may fall due on a weekend.")
        dues.append(row["due"])
    _check(errors, dues == sorted(dues), "task rows must be sorted by due date.")
    _check(errors, result["tasks"] == len(rows), "task count must equal the task rows.")
    _check(errors, result["last_due"] == max(dues), "last due must equal the latest task due date.")
    _check(errors, result["zero_weekend"] is True, "zero weekend must be true when no task falls on a weekend.")


def _run_org(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "employees", "roots", "dangling", "cycles", "max_depth", "max_span", "top_manager", "verdict")
    if not _keys_exact(result, keys):
        errors.append("FIX: an org chart report must carry the employee rows, counts, depth, span, root, and verdict.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of employee rows.")
    if not _label_rows(rows, counts, errors, "every employee row id must copy an employee label from the brief."):
        return
    by_key: dict[str, str] = {}
    for row in rows:
        if not _keys_exact(row, ("id", "manager", "depth")) or not _is_text(row["manager"]) or not _is_int(row["depth"]):
            errors.append("FIX: every employee row must carry the manager and a whole depth.")
            return
        by_key[_norm(row["id"])] = row["manager"]
    ids = set(by_key)
    roots = sum(1 for manager in by_key.values() if str(manager).upper() == "NONE")
    dangling = sum(1 for manager in by_key.values() if str(manager).upper() != "NONE" and _norm(manager) not in ids)
    cycles = 0
    for key in by_key:
        seen = set()
        current = key
        while current in by_key and str(by_key[current]).upper() != "NONE":
            if current in seen:
                cycles += 1
                break
            seen.add(current)
            current = _norm(by_key[current])
    spans: dict[str, int] = {}
    for manager in by_key.values():
        if str(manager).upper() != "NONE" and _norm(manager) in ids:
            spans[_norm(manager)] = spans.get(_norm(manager), 0) + 1
    top = [row["id"] for row in rows if str(row["manager"]).upper() == "NONE"]
    verdict = "VALID" if roots == 1 and dangling == 0 and not cycles else "INVALID"
    _check(errors, result["employees"] == len(rows), "employee count must equal the employee rows.")
    _check(errors, result["roots"] == roots, "root count must equal the employees without a manager.")
    _check(errors, result["dangling"] == dangling, "dangling count must equal the managers not in the roster.")
    _check(errors, result["cycles"] == cycles, "cycle count must equal the reporting loops.")
    _check(errors, result["max_span"] == (max(spans.values()) if spans else 0), "max span must equal the largest direct-report count.")
    _check(errors, result["top_manager"] == (top[0] if len(top) == 1 else ""), "top manager must be the single root id.")
    _check(errors, result["verdict"] == verdict, "verdict must agree with the root, dangling, and cycle counts.")


def _run_patent(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "priority", "paris_date", "pct_date", "national_phase_date", "maintenance_dates", "event_count", "ics")
    if not _keys_exact(result, keys):
        errors.append("FIX: a patent calendar must carry the event rows, priority, statutory dates, maintenance dates, and calendar lines.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of deadline rows.")
    if not _label_rows(rows, counts, errors, "every deadline row id must copy a filing label from the brief."):
        return
    try:
        priority = datetime.date.fromisoformat(str(result["priority"]))
    except ValueError:
        errors.append("FIX: the priority date must be an ISO date.")
        return
    expected_events = (
        ("paris_12m", _add_months(priority, 12)),
        ("pct_30m", _add_months(priority, 30)),
        ("maintenance_3_5y", _add_months(priority, 42)),
        ("maintenance_7_5y", _add_months(priority, 90)),
        ("maintenance_11_5y", _add_months(priority, 138)),
    )
    dates = [when.isoformat() for _, when in expected_events]
    _check(errors, result["paris_date"] == dates[0], "the Paris date must be twelve calendar months after priority.")
    _check(errors, result["pct_date"] == dates[1], "the PCT date must be thirty calendar months after priority.")
    _check(errors, result["national_phase_date"] == dates[1], "the national phase date must follow the PCT date.")
    _check(errors, result["maintenance_dates"] == dates[2:], "maintenance dates must be forty-two, ninety, and one hundred thirty-eight months after priority.")
    _check(errors, result["event_count"] == len(rows), "event count must equal the deadline rows.")
    _check(errors, isinstance(result["ics"], list) and len(result["ics"]) == len(rows), "the calendar must hold one line per deadline.")
    for row, (event, when) in zip(rows, expected_events):
        if not _keys_exact(row, ("id", "event", "date", "type")):
            errors.append("FIX: every deadline row must carry the event, date, and filing type.")
            return
        _check(errors, row["event"] == event and row["date"] == when.isoformat(), "deadline rows must follow the statutory event order and dates.")


def _run_escrow(result: dict[str, Any], counts: dict[str, Any], errors: list[str]) -> None:
    keys = ("rows", "annual_disbursements_cents", "cushion_months_used", "cushion_cap_cents", "shortage_cents", "surplus_cents", "current_monthly_cents", "new_monthly_cents", "status")
    if not _keys_exact(result, keys):
        errors.append("FIX: an escrow analysis must carry the escrow rows, annual disbursements, cushion, shortage or surplus, payments, and status.")
        return
    rows = _need_rows(result["rows"], errors, "rows must be a non-empty array of escrow rows.")
    if not _label_rows(rows, counts, errors, "every escrow row id must copy an escrow label from the brief."):
        return
    for row in rows:
        expected = ("id", "tax_cents", "insurance_cents", "cushion_months", "payment_cents", "annual_cents", "monthly_target_cents", "cushion_cap_cents", "shortage_cents", "surplus_cents", "new_monthly_cents")
        if not _keys_exact(row, expected):
            errors.append("FIX: every escrow row must carry tax, insurance, cushion, payment, annual, monthly, cushion cap, shortage, surplus, and new payment.")
            return
        if not all(_cents(row[key]) for key in ("tax_cents", "insurance_cents", "payment_cents", "annual_cents", "monthly_target_cents", "cushion_cap_cents", "shortage_cents", "surplus_cents", "new_monthly_cents")):
            errors.append("FIX: every escrow amount must be a non-negative whole number of cents.")
            return
        if not _is_int(row["cushion_months"], 0, 12):
            errors.append("FIX: the escrow cushion must be whole months.")
            return
        annual = row["tax_cents"] + row["insurance_cents"]
        monthly = _qc(Decimal(annual) / Decimal(12))
        used = row["cushion_months"] if row["cushion_months"] < 2 else 2
        paid = row["payment_cents"] * 12
        shortage = annual - paid if annual > paid else 0
        surplus = paid - annual if paid > annual else 0
        _check(errors, row["annual_cents"] == annual, "annual disbursements must equal tax plus insurance.")
        _check(errors, row["monthly_target_cents"] == monthly, "the monthly target must equal annual disbursements over twelve.")
        _check(errors, row["cushion_cap_cents"] == monthly * used, "the cushion cap must be the RESPA two-month target.")
        _check(errors, row["shortage_cents"] == shortage, "the shortage must equal annual disbursements above twelve payments.")
        _check(errors, row["surplus_cents"] == surplus, "the surplus must equal twelve payments above annual disbursements.")
        _check(errors, row["new_monthly_cents"] == monthly, "the new monthly payment must equal the monthly target.")
    first = rows[0]
    status = "SHORTAGE" if first["shortage_cents"] > 0 else ("SURPLUS" if first["surplus_cents"] > 0 else "BALANCED")
    _check(errors, result["annual_disbursements_cents"] == first["annual_cents"], "summary annual disbursements must equal the first escrow row.")
    _check(errors, result["cushion_months_used"] == (first["cushion_months"] if first["cushion_months"] < 2 else 2), "cushion months used must be capped at two.")
    _check(errors, result["cushion_cap_cents"] == first["cushion_cap_cents"], "summary cushion cap must equal the first escrow row.")
    _check(errors, result["shortage_cents"] == first["shortage_cents"], "summary shortage must equal the first escrow row.")
    _check(errors, result["surplus_cents"] == first["surplus_cents"], "summary surplus must equal the first escrow row.")
    _check(errors, result["current_monthly_cents"] == first["payment_cents"], "summary current payment must equal the first escrow row.")
    _check(errors, result["new_monthly_cents"] == first["new_monthly_cents"], "summary new payment must equal the first escrow row.")
    _check(errors, result["status"] == status, "status must agree with the shortage and surplus.")


_RUNTIME = {
    "benefits-plan-compare": _run_benefits,
    "cam-utility-split": _run_cam,
    "commission-tier-reconcile": _run_commission,
    "contractor-bid-compare": _run_bid,
    "corporate-minutes-format": _run_minutes,
    "dpa-subprocessor-table": _run_dpa,
    "gdpr-dsar-checklist": _run_dsar,
    "hoa-bylaw-rule-card": _run_hoa,
    "insurance-coi-verify": _run_coi,
    "interview-rubric-matrix": _run_interview,
    "jd-compliance-checklist": _run_jd,
    "lease-renewal-notice-calc": _run_lease,
    "maintenance-ticket-route": _run_ticket,
    "mls-listing-normalize": _run_mls,
    "msa-liability-cap-extract": _run_msa,
    "offer-letter-field-check": _run_offer,
    "onboarding-day-plan": _run_onboarding,
    "org-chart-cycle-check": _run_org,
    "patent-deadline-calc": _run_patent,
    "property-tax-escrow-check": _run_escrow,
}


def _check_output(input_text: str, output: str) -> list[str]:
    errors: list[str] = []
    out = _loads(output)
    if out is None:
        return ["FIX: Output must be one complete JSON object."]
    if set(out) != set(ENVELOPE):
        return ["FIX: Output must carry exactly task_id, entity, as_of, records, counts, echo, result, tie_out."]
    task_id = out.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return ["FIX: task_id must be one of the twenty supported ids."]
    if out.get("tie_out") is not True:
        errors.append("FIX: tie_out must be true and must prove the task tie-out.")
    brief = _parse_brief(input_text)
    if brief is None:
        errors.append("FIX: The case brief could not be parsed; copy one labeled line per value.")
        return errors
    items, entity, as_of, records = brief
    keys = {key for key, _, _ in items}
    signature = _signature(keys)
    if signature is None:
        errors.append("FIX: the brief lines do not match any supported task signature.")
        return errors
    _check(errors, task_id == signature, "task_id must equal the brief signature task.")
    if errors:
        return errors
    _check(errors, out.get("entity") == entity, "entity must equal the brief entity verbatim.")
    _check(errors, out.get("as_of") == as_of, "as_of must equal the brief date verbatim.")
    _check(errors, out.get("records") == records, "records must equal the number of copied data lines.")
    counts: dict[str, int] = {}
    for key, _, _ in items:
        counts[key] = counts.get(key, 0) + 1
    _check(errors, out.get("counts") == counts, "counts must equal the number of copied lines per label.")
    echo: list[str] = []
    for key, _, value in items:
        echo.extend(NUM_RE.findall(value))
    _check(errors, out.get("echo") == echo, "echo must copy every brief number in order, verbatim.")
    result = out.get("result")
    if not isinstance(result, dict):
        errors.append("FIX: result must be one JSON object.")
        return errors
    validator = _RUNTIME.get(task_id)
    if validator is None:
        errors.append("FIX: task_id must be one of the twenty supported ids.")
        return errors
    try:
        validator(result, counts, errors)
    except (ArithmeticError, ValueError, TypeError):
        errors.append("FIX: result could not be verified from its own fields.")
    return errors


def _canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _grade_common(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    if not isinstance(expected, dict):
        errors.append("FAIL: the case has no expected result card.")
        return
    for key in ("task_id", "entity", "as_of", "records", "counts", "echo", "tie_out"):
        if out.get(key) != expected.get(key):
            errors.append("FAIL: " + key + " does not match the expected card.")
    if _canon(out.get("result")) != _canon(expected.get("result")):
        errors.append("FAIL: result does not match the expected card.")


def _grade_benefits(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_cam(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_commission(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_bid(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_minutes(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_dpa(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_dsar(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_hoa(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_coi(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_interview(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_jd(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_lease(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_ticket(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_mls(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_msa(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_offer(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_onboarding(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_org(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_patent(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


def _grade_escrow(out: dict[str, Any], expected: Any, errors: list[str]) -> None:
    _grade_common(out, expected, errors)


_GRADE = {
    "benefits-plan-compare": _grade_benefits,
    "cam-utility-split": _grade_cam,
    "commission-tier-reconcile": _grade_commission,
    "contractor-bid-compare": _grade_bid,
    "corporate-minutes-format": _grade_minutes,
    "dpa-subprocessor-table": _grade_dpa,
    "gdpr-dsar-checklist": _grade_dsar,
    "hoa-bylaw-rule-card": _grade_hoa,
    "insurance-coi-verify": _grade_coi,
    "interview-rubric-matrix": _grade_interview,
    "jd-compliance-checklist": _grade_jd,
    "lease-renewal-notice-calc": _grade_lease,
    "maintenance-ticket-route": _grade_ticket,
    "mls-listing-normalize": _grade_mls,
    "msa-liability-cap-extract": _grade_msa,
    "offer-letter-field-check": _grade_offer,
    "onboarding-day-plan": _grade_onboarding,
    "org-chart-cycle-check": _grade_org,
    "patent-deadline-calc": _grade_patent,
    "property-tax-escrow-check": _grade_escrow,
}


def check_runtime(input_text: str, output: str) -> list[str]:
    """Layer 1: the case brief and the rendered result only, never the expected answer."""
    return _check_output(input_text, output)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    """Layer 2: Layer 1 first, then the task-specific expected-card comparison."""
    input_text = case.get("input", "")
    errors = _check_output(input_text, output)
    out = _loads(output)
    if out is None or not isinstance(out.get("task_id"), str):
        return errors
    grader = _GRADE.get(out["task_id"])
    if grader is None:
        return errors or ["FIX: task_id must be one of the twenty supported ids."]
    grader(out, case.get("expected"), errors)
    return errors


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", default=None)
    parser.add_argument("--input", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None or not args.output:
        print("FIX: call check.py runtime|grade --case CASE.json --output OUTPUT.json", file=sys.stderr)
        return 1
    try:
        output = _read_text(args.output)
        if phase == "runtime":
            input_text = _read_text(args.input) if args.input else ""
            if not args.input and args.case:
                case = json.loads(_read_text(args.case))
                input_text = case.get("input", "") if isinstance(case, dict) else ""
            problems = check_runtime(input_text, output)
        else:
            if not args.case:
                print("FIX: grade needs --case CASE.json", file=sys.stderr)
                return 1
            case = json.loads(_read_text(args.case))
            problems = check_grade(case, output)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print("FIX: the checker could not read its arguments: " + type(exc).__name__, file=sys.stderr)
        return 1
    if problems:
        print("\n".join(problems))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
