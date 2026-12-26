#!/usr/bin/env python3
"""Deterministic renderer for prop-ins-edu-gov-ext-a."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "Graded language-reader passage + CEFR lexicon CSV to A1-C2 level coverage": "gov-edu-cefr-ipa-passage-audit",
    "Sponsored-project journal cost-transfers CSV to >90-day & unallowable gate": "gov-edu-cost-transfer-90d-check",
    "University subaward ledger CSV to single-audit risk tier & FFATA >$30k report": "gov-edu-subrecipient-ffata-audit",
    "Active grant GL balance & encumbrances CSV to burn-rate & NCE carryforward": "gov-edu-grant-nce-burn-forecast",
    "Human-subjects study payment ledger CSV to $600 IRS 1099-NEC threshold rollup": "gov-edu-participant-comp-600-1099",
    "Graduate student milestone & funding-guarantee CSV to annual review status": "gov-edu-grad-annual-progress-chk",
    "Youth-program staff & volunteer roster CSV to FBI/criminal/reporter clearance": "gov-np-youth-clearance-reporter",
    "Monthly sustainer transaction CSV to active MRR, failed-card churn & cohort tie": "gov-np-recurring-donor-mrr-churn",
    "Restricted grant ledger + tagged expense CSV to ASC 958 net-asset release tie": "gov-np-restricted-net-asset-rel",
    "Honor/memorial donations CSV to family-notification dispatch & ack parity": "gov-np-tribute-memorial-card-log",
    "Church nursery/youth room volunteer shift CSV to Two-Adult Rule & clearance QA": "gov-np-two-adult-youth-rule-chk",
    "Choir/orchestra member SATB voice-part roster & sheet-music folder log to QA": "gov-np-choir-folder-part-roster",
    "Church/nonprofit 15-passenger van driver & vehicle inspection CSV to safety gate": "gov-np-church-van-driver-cdl-mvr",
    "Youth league registrations, fee-waiver proofs & jersey sizes CSV to order BOM": "gov-np-youth-rec-scholarship-kit",
    "Senior center congregate meal sign-in CSV + Title III-C grant rate to claim": "gov-np-title3c-senior-meal-bill",
    "Community tool/toy-library checkouts CSV to overdue fines & repair-hold QA": "gov-np-tool-library-loan-ledger",
    "Civic club/Rotary/association member dues CSV to renewal invoice & lapse roll": "gov-np-civic-club-dues-grace",
    "Civic/board ranked-choice ballot CSV to round-by-round IRV elimination tally": "gov-np-ranked-choice-irv-tally",
    "Volunteer trail-crew tool-checkout & milepost work-log CSV to RTP grant match": "gov-np-trail-crew-tool-grant-log",
    "Municipal/state lobbyist registration & quarterly spend CSV to threshold audit": "gov-pub-lobbyist-quarterly-audit",
}

WORKFLOW_ORDER = list(TITLE_TO_WF.values())

SCHEMAS: dict[str, dict[str, str]] = {
    "gov-edu-cefr-ipa-passage-audit": {
        "passage_id": "str", "a1_hits": "int", "a2_hits": "int", "b1_hits": "int",
        "b2_hits": "int", "c1_hits": "int", "c2_hits": "int", "total_tokens": "int",
    },
    "gov-edu-cost-transfer-90d-check": {
        "transfer_id": "str", "transfer_days": "int", "amount_cents": "int",
        "allowable": "bool", "justification_on_file": "bool", "pi_approved": "bool",
    },
    "gov-edu-subrecipient-ffata-audit": {
        "subaward_id": "str", "subaward_cents": "int", "single_audit_received": "bool",
        "questioned_costs_cents": "int", "prior_findings": "int", "risk_score": "int",
    },
    "gov-edu-grant-nce-burn-forecast": {
        "grant_id": "str", "award_cents": "int", "spent_cents": "int", "encumbered_cents": "int",
        "months_elapsed": "int", "months_total": "int", "nce_requested": "bool",
    },
    "gov-edu-participant-comp-600-1099": {
        "participant_id": "str", "ytd_cents": "int", "current_payment_cents": "int",
        "tin_on_file": "bool", "w9_on_file": "bool",
    },
    "gov-edu-grad-annual-progress-chk": {
        "student_id": "str", "milestones_done": "int", "milestones_total": "int",
        "gpa_tenths": "int", "funding_months_remaining": "int", "report_submitted": "bool",
    },
    "gov-np-youth-clearance-reporter": {
        "person_id": "str", "fbi_clearance": "bool", "criminal_clearance": "bool",
        "child_abuse_clearance": "bool", "mandated_reporter_training": "bool",
    },
    "gov-np-recurring-donor-mrr-churn": {
        "cohort_id": "str", "active_donors": "int", "failed_cards": "int",
        "gross_mrr_cents": "int", "churned_mrr_cents": "int", "new_mrr_cents": "int",
    },
    "gov-np-restricted-net-asset-rel": {
        "fund_id": "str", "restricted_balance_cents": "int", "qualified_expense_cents": "int",
        "release_approved": "bool", "donor_restriction_met": "bool",
    },
    "gov-np-tribute-memorial-card-log": {
        "gift_id": "str", "donation_cents": "int", "tribute_type": "str",
        "notify_requested": "bool", "family_contact_on_file": "bool", "ack_sent": "bool",
    },
    "gov-np-two-adult-youth-rule-chk": {
        "room_id": "str", "adults_present": "int", "youth_present": "int",
        "all_cleared": "bool", "roster_signed": "bool",
    },
    "gov-np-choir-folder-part-roster": {
        "member_id": "str", "voice_part": "str", "folder_assigned": "int",
        "sheet_count_issued": "int", "sheet_count_returned": "int", "attendance_count": "int",
    },
    "gov-np-church-van-driver-cdl-mvr": {
        "trip_id": "str", "license_class": "str", "mvr_clean": "bool",
        "medical_card_current": "bool", "inspection_passed": "bool", "seatbelts_ok": "bool",
        "passenger_count": "int",
    },
    "gov-np-youth-rec-scholarship-kit": {
        "player_id": "str", "fee_cents": "int", "waiver_approved": "bool",
        "proof_on_file": "bool", "jersey_size": "str", "paid_cents": "int",
    },
    "gov-np-title3c-senior-meal-bill": {
        "site_id": "str", "congregate_meals": "int", "home_delivered_meals": "int",
        "cong_rate_cents": "int", "hd_rate_cents": "int", "eligible_signins": "int",
    },
    "gov-np-tool-library-loan-ledger": {
        "loan_id": "str", "days_overdue": "int", "daily_fine_cents": "int",
        "repair_hold": "bool", "deposit_cents": "int", "item_count": "int",
    },
    "gov-np-civic-club-dues-grace": {
        "member_id": "str", "dues_cents": "int", "paid_cents": "int",
        "days_past_due": "int", "grace_days": "int", "member_active": "bool",
    },
    "gov-np-ranked-choice-irv-tally": {
        "election_id": "str", "ballots": "str", "seat_count": "int",
    },
    "gov-np-trail-crew-tool-grant-log": {
        "crew_id": "str", "volunteer_hours": "int", "tool_checkouts": "int",
        "tools_returned": "int", "miles_maintained": "int", "match_rate_cents_per_hour": "int",
    },
    "gov-pub-lobbyist-quarterly-audit": {
        "filing_id": "str", "compensation_cents": "int", "expenses_cents": "int",
        "registration_on_file": "bool", "quarter_days_late": "int", "client_count": "int",
    },
}


def bad_shape(task_id: str) -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": "bad_shape"}


def bad_input(task_id: str) -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": "bad_input"}


def needs(task_id: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(missing)}


def is_plain_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_plain_bool(value: Any) -> bool:
    return isinstance(value, bool)


def is_plain_str(value: Any) -> bool:
    return isinstance(value, str)

def as_text(value: Any) -> str | None:
    if not is_plain_str(value):
        return None
    text = value.strip()
    if not text:
        return None
    return text


def as_nonneg_int(value: Any) -> int | None:
    if not is_plain_int(value):
        return None
    if value < 0:
        return None
    return value


def as_pos_int(value: Any) -> int | None:
    n = as_nonneg_int(value)
    if n is None or n <= 0:
        return None
    return n


def as_bool(value: Any) -> bool | None:
    if not is_plain_bool(value):
        return None
    return value


def check_schema(task_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    schema = SCHEMAS[task_id]
    missing = [k for k in schema if k not in fields]
    if missing:
        return needs(task_id, missing)
    extra = [k for k in fields if k not in schema]
    if extra:
        return bad_shape(task_id)
    for key, kind in schema.items():
        val = fields[key]
        if kind == "str":
            if not is_plain_str(val):
                return bad_shape(task_id)
        elif kind == "int":
            if not is_plain_int(val):
                return bad_shape(task_id)
        elif kind == "bool":
            if not is_plain_bool(val):
                return bad_shape(task_id)
        else:
            return bad_shape(task_id)
    return None


def compute_cefr(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = as_text(f["passage_id"])
    vals = []
    for k in ("a1_hits", "a2_hits", "b1_hits", "b2_hits", "c1_hits", "c2_hits", "total_tokens"):
        n = as_nonneg_int(f[k])
        if n is None:
            return bad_input(task_id)
        vals.append(n)
    a1, a2, b1, b2, c1, c2, total = vals
    if pid is None:
        return bad_input(task_id)
    covered = a1 + a2 + b1 + b2 + c1 + c2
    if total <= 0 or covered > total:
        return bad_input(task_id)
    # dominant level by highest count; tie-break by lower level (A1..C2 order)
    levels = [("A1", a1), ("A2", a2), ("B1", b1), ("B2", b2), ("C1", c1), ("C2", c2)]
    dominant = "A1"
    best = -1
    for name, count in levels:
        if count > best:
            best = count
            dominant = name
    coverage_bp = (covered * 10000) // total
    advanced_bp = ((c1 + c2) * 10000) // total
    return {
        "task_id": task_id,
        "status": "valid",
        "passage_id": pid,
        "covered_tokens": covered,
        "coverage_basis_points": coverage_bp,
        "advanced_basis_points": advanced_bp,
        "dominant_level": dominant,
        "balanced": a1 > 0 and c2 >= 0 and (max(a1, a2, b1, b2, c1, c2) - min(a1, a2, b1, b2, c1, c2) <= total),
    }


def compute_cost_transfer(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    tid = as_text(f["transfer_id"])
    days = as_nonneg_int(f["transfer_days"])
    amount = as_nonneg_int(f["amount_cents"])
    allowable = as_bool(f["allowable"])
    just = as_bool(f["justification_on_file"])
    pi = as_bool(f["pi_approved"])
    if tid is None or days is None or amount is None or allowable is None or just is None or pi is None:
        return bad_input(task_id)
    over_90 = days > 90
    requires_exception = over_90
    gate_pass = allowable and (not over_90 or (just and pi))
    action = "approve" if gate_pass else ("require_exception_package" if over_90 and allowable else "reject")
    return {
        "task_id": task_id,
        "status": "valid",
        "transfer_id": tid,
        "over_90_days": over_90,
        "requires_exception": requires_exception,
        "gate_pass": gate_pass,
        "action": action,
    }


def compute_subrecipient_ffata(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = as_text(f["subaward_id"])
    amount = as_nonneg_int(f["subaward_cents"])
    audit = as_bool(f["single_audit_received"])
    questioned = as_nonneg_int(f["questioned_costs_cents"])
    prior = as_nonneg_int(f["prior_findings"])
    risk = as_nonneg_int(f["risk_score"])
    if None in (sid, amount, audit, questioned, prior, risk):
        return bad_input(task_id)
    if risk > 100 or questioned > amount:
        return bad_input(task_id)
    ffata_reportable = amount > 3000000
    high_risk = (not audit) or questioned > 0 or prior > 0 or risk >= 70
    tier = "high" if high_risk else ("medium" if risk >= 40 else "low")
    return {
        "task_id": task_id,
        "status": "valid",
        "subaward_id": sid,
        "ffata_reportable": ffata_reportable,
        "high_risk": high_risk,
        "risk_tier": tier,
        "monitoring_required": high_risk or ffata_reportable,
    }


def compute_grant_nce(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    gid = as_text(f["grant_id"])
    award = as_nonneg_int(f["award_cents"])
    spent = as_nonneg_int(f["spent_cents"])
    enc = as_nonneg_int(f["encumbered_cents"])
    elapsed = as_nonneg_int(f["months_elapsed"])
    total = as_pos_int(f["months_total"])
    nce = as_bool(f["nce_requested"])
    if None in (gid, award, spent, enc, elapsed, total, nce):
        return bad_input(task_id)
    if elapsed > total or spent + enc > award:
        return bad_input(task_id)
    remaining = award - spent - enc
    burn_bp = (spent * 10000) // award if award > 0 else 0
    pace_bp = (elapsed * 10000) // total
    carryforward_cents = remaining if elapsed == total else 0
    nce_eligible = nce and elapsed >= (total * 9) // 10 and remaining > 0
    status = "on_track"
    if burn_bp + 1000 < pace_bp:
        status = "underspent"
    elif burn_bp > pace_bp + 1000:
        status = "overspent_risk"
    return {
        "task_id": task_id,
        "status": "valid",
        "grant_id": gid,
        "remaining_cents": remaining,
        "burn_basis_points": burn_bp,
        "pace_basis_points": pace_bp,
        "carryforward_cents": carryforward_cents,
        "nce_eligible": nce_eligible,
        "burn_status": status,
    }

def compute_participant_1099(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = as_text(f["participant_id"])
    ytd = as_nonneg_int(f["ytd_cents"])
    current = as_nonneg_int(f["current_payment_cents"])
    tin = as_bool(f["tin_on_file"])
    w9 = as_bool(f["w9_on_file"])
    if None in (pid, ytd, current, tin, w9):
        return bad_input(task_id)
    total = ytd + current
    threshold_cents = 60000
    reportable_1099 = total >= threshold_cents
    withholding_required = reportable_1099 and (not tin or not w9)
    return {
        "task_id": task_id,
        "status": "valid",
        "participant_id": pid,
        "calendar_year_total_cents": total,
        "reportable_1099": reportable_1099,
        "withholding_required": withholding_required,
        "payment_hold": withholding_required,
    }


def compute_grad_progress(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = as_text(f["student_id"])
    done = as_nonneg_int(f["milestones_done"])
    total = as_pos_int(f["milestones_total"])
    gpa = as_nonneg_int(f["gpa_tenths"])
    months = as_nonneg_int(f["funding_months_remaining"])
    report = as_bool(f["report_submitted"])
    if None in (sid, done, total, gpa, months, report):
        return bad_input(task_id)
    if done > total or gpa > 40:
        return bad_input(task_id)
    progress_bp = (done * 10000) // total
    good_standing = gpa >= 30 and report and progress_bp >= 5000
    funding_at_risk = (not good_standing) or months == 0
    status = "satisfactory" if good_standing else "probation"
    return {
        "task_id": task_id,
        "status": "valid",
        "student_id": sid,
        "progress_basis_points": progress_bp,
        "good_standing": good_standing,
        "funding_at_risk": funding_at_risk,
        "review_status": status,
    }


def compute_youth_clearance(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = as_text(f["person_id"])
    flags = []
    for k in ("fbi_clearance", "criminal_clearance", "child_abuse_clearance", "mandated_reporter_training"):
        b = as_bool(f[k])
        if b is None:
            return bad_input(task_id)
        flags.append(b)
    if pid is None:
        return bad_input(task_id)
    fbi, criminal, child, reporter = flags
    cleared = fbi and criminal and child and reporter
    missing = []
    if not fbi:
        missing.append("fbi_clearance")
    if not criminal:
        missing.append("criminal_clearance")
    if not child:
        missing.append("child_abuse_clearance")
    if not reporter:
        missing.append("mandated_reporter_training")
    return {
        "task_id": task_id,
        "status": "valid",
        "person_id": pid,
        "cleared_for_service": cleared,
        "missing_items": missing,
        "missing_count": len(missing),
    }


def compute_mrr_churn(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    cid = as_text(f["cohort_id"])
    active = as_nonneg_int(f["active_donors"])
    failed = as_nonneg_int(f["failed_cards"])
    gross = as_nonneg_int(f["gross_mrr_cents"])
    churned = as_nonneg_int(f["churned_mrr_cents"])
    new = as_nonneg_int(f["new_mrr_cents"])
    if None in (cid, active, failed, gross, churned, new):
        return bad_input(task_id)
    if failed > active or churned > gross:
        return bad_input(task_id)
    net = gross - churned + new
    churn_bp = (churned * 10000) // gross if gross > 0 else 0
    fail_bp = (failed * 10000) // active if active > 0 else 0
    return {
        "task_id": task_id,
        "status": "valid",
        "cohort_id": cid,
        "net_mrr_cents": net,
        "churn_basis_points": churn_bp,
        "failed_card_basis_points": fail_bp,
        "at_risk": churn_bp >= 500 or fail_bp >= 1000,
    }


def compute_net_asset_release(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    fid = as_text(f["fund_id"])
    balance = as_nonneg_int(f["restricted_balance_cents"])
    expense = as_nonneg_int(f["qualified_expense_cents"])
    approved = as_bool(f["release_approved"])
    met = as_bool(f["donor_restriction_met"])
    if None in (fid, balance, expense, approved, met):
        return bad_input(task_id)
    releasable = min(balance, expense) if (approved and met) else 0
    remaining = balance - releasable
    return {
        "task_id": task_id,
        "status": "valid",
        "fund_id": fid,
        "release_cents": releasable,
        "remaining_restricted_cents": remaining,
        "release_allowed": releasable > 0,
        "full_release": releasable == balance and balance > 0,
    }


def compute_tribute_card(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    gid = as_text(f["gift_id"])
    amount = as_nonneg_int(f["donation_cents"])
    tribute = as_text(f["tribute_type"])
    notify = as_bool(f["notify_requested"])
    contact = as_bool(f["family_contact_on_file"])
    ack = as_bool(f["ack_sent"])
    if None in (gid, amount, tribute, notify, contact, ack):
        return bad_input(task_id)
    tnorm = tribute.lower()
    if tnorm not in ("honor", "memorial"):
        return bad_input(task_id)
    dispatch_needed = notify and contact and not ack
    blocked = notify and not contact
    return {
        "task_id": task_id,
        "status": "valid",
        "gift_id": gid,
        "tribute_type": tnorm,
        "dispatch_needed": dispatch_needed,
        "blocked_missing_contact": blocked,
        "ack_complete": ack or (not notify),
    }

def compute_two_adult_rule(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    rid = as_text(f["room_id"])
    adults = as_nonneg_int(f["adults_present"])
    youth = as_nonneg_int(f["youth_present"])
    cleared = as_bool(f["all_cleared"])
    roster = as_bool(f["roster_signed"])
    if None in (rid, adults, youth, cleared, roster):
        return bad_input(task_id)
    two_adult_ok = (youth == 0) or (adults >= 2)
    ratio_ok = (youth == 0) or (adults * 10 >= youth)  # at least 1 adult per 10 youth
    compliant = two_adult_ok and cleared and roster and ratio_ok
    return {
        "task_id": task_id,
        "status": "valid",
        "room_id": rid,
        "two_adult_ok": two_adult_ok,
        "ratio_ok": ratio_ok,
        "compliant": compliant,
        "escort_required": youth > 0 and (not two_adult_ok or not cleared),
    }


def compute_choir_roster(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    mid = as_text(f["member_id"])
    part = as_text(f["voice_part"])
    folder = as_nonneg_int(f["folder_assigned"])
    issued = as_nonneg_int(f["sheet_count_issued"])
    returned = as_nonneg_int(f["sheet_count_returned"])
    attendance = as_nonneg_int(f["attendance_count"])
    if None in (mid, part, folder, issued, returned, attendance):
        return bad_input(task_id)
    pnorm = part.upper()
    if pnorm not in ("S", "A", "T", "B"):
        return bad_input(task_id)
    if returned > issued:
        return bad_input(task_id)
    missing_sheets = issued - returned
    ready = folder > 0 and missing_sheets == 0
    return {
        "task_id": task_id,
        "status": "valid",
        "member_id": mid,
        "voice_part": pnorm,
        "missing_sheets": missing_sheets,
        "ready_for_service": ready and attendance > 0,
        "attendance_flag": attendance == 0,
    }


def compute_van_driver(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    trip = as_text(f["trip_id"])
    lic = as_text(f["license_class"])
    mvr = as_bool(f["mvr_clean"])
    med = as_bool(f["medical_card_current"])
    insp = as_bool(f["inspection_passed"])
    belts = as_bool(f["seatbelts_ok"])
    pax = as_nonneg_int(f["passenger_count"])
    if None in (trip, lic, mvr, med, insp, belts, pax):
        return bad_input(task_id)
    lic_norm = lic.upper()
    if lic_norm not in ("C", "D", "CDL-B", "CDL-C"):
        return bad_input(task_id)
    if pax > 15:
        return bad_input(task_id)
    cdl_required = pax >= 15
    license_ok = (lic_norm in ("CDL-B", "CDL-C")) if cdl_required else True
    driver_ok = mvr and med and license_ok
    vehicle_ok = insp and belts
    return {
        "task_id": task_id,
        "status": "valid",
        "trip_id": trip,
        "cdl_required": cdl_required,
        "driver_ok": driver_ok,
        "vehicle_ok": vehicle_ok,
        "dispatch_approved": driver_ok and vehicle_ok,
    }


def compute_scholarship_kit(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = as_text(f["player_id"])
    fee = as_nonneg_int(f["fee_cents"])
    waiver = as_bool(f["waiver_approved"])
    proof = as_bool(f["proof_on_file"])
    size = as_text(f["jersey_size"])
    paid = as_nonneg_int(f["paid_cents"])
    if None in (pid, fee, waiver, proof, size, paid):
        return bad_input(task_id)
    snorm = size.upper()
    if snorm not in ("YS", "YM", "YL", "AS", "AM", "AL", "AXL"):
        return bad_input(task_id)
    waiver_ok = waiver and proof
    amount_due = 0 if waiver_ok else max(fee - paid, 0)
    scholarship_cents = fee if waiver_ok else 0
    kit_release = waiver_ok or amount_due == 0
    return {
        "task_id": task_id,
        "status": "valid",
        "player_id": pid,
        "jersey_size": snorm,
        "amount_due_cents": amount_due,
        "scholarship_cents": scholarship_cents,
        "kit_release": kit_release,
    }


def compute_title3c_meals(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = as_text(f["site_id"])
    cong = as_nonneg_int(f["congregate_meals"])
    hd = as_nonneg_int(f["home_delivered_meals"])
    cong_rate = as_nonneg_int(f["cong_rate_cents"])
    hd_rate = as_nonneg_int(f["hd_rate_cents"])
    signins = as_nonneg_int(f["eligible_signins"])
    if None in (sid, cong, hd, cong_rate, hd_rate, signins):
        return bad_input(task_id)
    if signins < cong:
        return bad_input(task_id)
    cong_claim = cong * cong_rate
    hd_claim = hd * hd_rate
    total = cong_claim + hd_claim
    return {
        "task_id": task_id,
        "status": "valid",
        "site_id": sid,
        "congregate_claim_cents": cong_claim,
        "home_delivered_claim_cents": hd_claim,
        "total_claim_cents": total,
        "signin_parity_ok": signins >= cong,
    }

def compute_tool_loan(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    lid = as_text(f["loan_id"])
    overdue = as_nonneg_int(f["days_overdue"])
    daily = as_nonneg_int(f["daily_fine_cents"])
    hold = as_bool(f["repair_hold"])
    deposit = as_nonneg_int(f["deposit_cents"])
    items = as_pos_int(f["item_count"])
    if None in (lid, overdue, daily, hold, deposit, items):
        return bad_input(task_id)
    fine = overdue * daily * items
    fine_capped = min(fine, deposit)
    balance_due = fine - fine_capped
    return {
        "task_id": task_id,
        "status": "valid",
        "loan_id": lid,
        "fine_cents": fine,
        "fine_capped_cents": fine_capped,
        "balance_due_cents": balance_due,
        "checkout_blocked": hold or balance_due > 0,
    }


def compute_dues_grace(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    mid = as_text(f["member_id"])
    dues = as_nonneg_int(f["dues_cents"])
    paid = as_nonneg_int(f["paid_cents"])
    days_past = as_nonneg_int(f["days_past_due"])
    grace = as_nonneg_int(f["grace_days"])
    active = as_bool(f["member_active"])
    if None in (mid, dues, paid, days_past, grace, active):
        return bad_input(task_id)
    amount_due = max(dues - paid, 0)
    in_grace = amount_due > 0 and days_past <= grace
    lapsed = amount_due > 0 and days_past > grace
    renewal_invoice_cents = amount_due
    status = "current"
    if amount_due > 0 and in_grace:
        status = "grace"
    elif lapsed:
        status = "lapsed"
    return {
        "task_id": task_id,
        "status": "valid",
        "member_id": mid,
        "amount_due_cents": amount_due,
        "in_grace": in_grace,
        "lapsed": lapsed,
        "renewal_invoice_cents": renewal_invoice_cents,
        "account_status": status,
        "active_member": active and not lapsed,
    }


def parse_ballots(raw: str) -> list[list[str]] | None:
    if not raw.strip():
        return None
    ballots: list[list[str]] = []
    for chunk in raw.split("|"):
        part = chunk.strip()
        if not part:
            return None
        choices = []
        for token in part.split(">"):
            name = token.strip()
            if not name:
                return None
            if any(ch in name for ch in ("|", ">", "\n", "\r", "\t")):
                return None
            choices.append(name)
        if len(choices) != len(set(choices)):
            return None
        ballots.append(choices)
    if not ballots:
        return None
    return ballots


def compute_irv(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    eid = as_text(f["election_id"])
    seat_count = as_pos_int(f["seat_count"])
    ballots_raw = f["ballots"]
    if eid is None or seat_count is None or not is_plain_str(ballots_raw):
        return bad_input(task_id)
    ballots = parse_ballots(ballots_raw)
    if ballots is None:
        return bad_input(task_id)
    if seat_count != 1:
        return bad_input(task_id)
    active = [list(b) for b in ballots]
    rounds: list[dict[str, Any]] = []
    candidates = sorted({c for b in active for c in b})
    eliminated: set[str] = set()
    winner = ""
    round_no = 0
    while True:
        round_no += 1
        tally: dict[str, int] = {c: 0 for c in candidates if c not in eliminated}
        exhausted = 0
        for ballot in active:
            choice = None
            for c in ballot:
                if c not in eliminated and c in tally:
                    choice = c
                    break
            if choice is None:
                exhausted += 1
            else:
                tally[choice] += 1
        total = sum(tally.values())
        if not tally:
            return bad_input(task_id)
        ranked = sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))
        leader, leader_votes = ranked[0]
        rounds.append({
            "round": round_no,
            "tallies": {k: tally[k] for k in sorted(tally)},
            "exhausted": exhausted,
        })
        if leader_votes * 2 > total or len(ranked) == 1:
            winner = leader
            break
        # eliminate lowest; tie broken by name ascending (deterministic)
        min_votes = min(v for _, v in ranked)
        losers = sorted([name for name, v in ranked if v == min_votes])
        elim = losers[0]
        if elim == leader and len(losers) > 1:
            elim = losers[1]
        eliminated.add(elim)
        if len(eliminated) >= len(candidates):
            winner = leader
            break
        if round_no > 50:
            return bad_input(task_id)
    return {
        "task_id": task_id,
        "status": "valid",
        "election_id": eid,
        "winner": winner,
        "rounds": rounds,
        "round_count": len(rounds),
        "exhausted_ballots": rounds[-1]["exhausted"],
    }


def compute_trail_crew(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    cid = as_text(f["crew_id"])
    hours = as_nonneg_int(f["volunteer_hours"])
    checkouts = as_nonneg_int(f["tool_checkouts"])
    returned = as_nonneg_int(f["tools_returned"])
    miles = as_nonneg_int(f["miles_maintained"])
    rate = as_nonneg_int(f["match_rate_cents_per_hour"])
    if None in (cid, hours, checkouts, returned, miles, rate):
        return bad_input(task_id)
    if returned > checkouts:
        return bad_input(task_id)
    match_cents = hours * rate
    missing_tools = checkouts - returned
    return {
        "task_id": task_id,
        "status": "valid",
        "crew_id": cid,
        "in_kind_match_cents": match_cents,
        "missing_tools": missing_tools,
        "inventory_reconciled": missing_tools == 0,
        "miles_per_hour_bp": (miles * 10000) // hours if hours > 0 else 0,
    }


def compute_lobbyist_audit(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    fid = as_text(f["filing_id"])
    comp = as_nonneg_int(f["compensation_cents"])
    expenses = as_nonneg_int(f["expenses_cents"])
    reg = as_bool(f["registration_on_file"])
    late = as_nonneg_int(f["quarter_days_late"])
    clients = as_nonneg_int(f["client_count"])
    if None in (fid, comp, expenses, reg, late, clients):
        return bad_input(task_id)
    total = comp + expenses
    threshold_reportable = total >= 50000
    late_fee_cents = late * 2500
    compliant = reg and late == 0 and (not threshold_reportable or clients > 0)
    return {
        "task_id": task_id,
        "status": "valid",
        "filing_id": fid,
        "total_reportable_cents": total,
        "threshold_reportable": threshold_reportable,
        "late_fee_cents": late_fee_cents,
        "compliant": compliant,
        "amendment_required": threshold_reportable and not reg,
    }

HANDLERS = {
    "gov-edu-cefr-ipa-passage-audit": compute_cefr,
    "gov-edu-cost-transfer-90d-check": compute_cost_transfer,
    "gov-edu-subrecipient-ffata-audit": compute_subrecipient_ffata,
    "gov-edu-grant-nce-burn-forecast": compute_grant_nce,
    "gov-edu-participant-comp-600-1099": compute_participant_1099,
    "gov-edu-grad-annual-progress-chk": compute_grad_progress,
    "gov-np-youth-clearance-reporter": compute_youth_clearance,
    "gov-np-recurring-donor-mrr-churn": compute_mrr_churn,
    "gov-np-restricted-net-asset-rel": compute_net_asset_release,
    "gov-np-tribute-memorial-card-log": compute_tribute_card,
    "gov-np-two-adult-youth-rule-chk": compute_two_adult_rule,
    "gov-np-choir-folder-part-roster": compute_choir_roster,
    "gov-np-church-van-driver-cdl-mvr": compute_van_driver,
    "gov-np-youth-rec-scholarship-kit": compute_scholarship_kit,
    "gov-np-title3c-senior-meal-bill": compute_title3c_meals,
    "gov-np-tool-library-loan-ledger": compute_tool_loan,
    "gov-np-civic-club-dues-grace": compute_dues_grace,
    "gov-np-ranked-choice-irv-tally": compute_irv,
    "gov-np-trail-crew-tool-grant-log": compute_trail_crew,
    "gov-pub-lobbyist-quarterly-audit": compute_lobbyist_audit,
}


def render(obj: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(obj, dict):
        return bad_shape("unknown")
    if set(obj.keys()) != {"workflow", "fields"}:
        # try to infer task_id for better error, else unknown
        wf = obj.get("workflow") if isinstance(obj.get("workflow"), str) else "unknown"
        task_id = wf if wf in SCHEMAS else "unknown"
        return bad_shape(task_id)
    wf = obj["workflow"]
    fields = obj["fields"]
    if not isinstance(wf, str) or wf not in SCHEMAS:
        return bad_shape("unknown")
    if fields is None:
        return needs(wf, sorted(SCHEMAS[wf].keys()))
    if not isinstance(fields, dict):
        return bad_shape(wf)
    schema_err = check_schema(wf, fields)
    if schema_err is not None:
        return schema_err
    return HANDLERS[wf](wf, fields)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render deterministic output for prop-ins-edu-gov-ext-a")
    parser.add_argument("--input", help="Path to input JSON file; reads stdin when omitted")
    args = parser.parse_args()
    if args.input:
        raw = Path(args.input).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    try:
        obj = json.loads(raw)
    except Exception:
        sys.stdout.write("FIX: input must be valid JSON.\n")
        sys.exit(1)
    if not isinstance(obj, dict) or set(obj.keys()) != {"workflow", "fields"}:
        sys.stdout.write("FIX: input must be a JSON object with exactly workflow and fields.\n")
        sys.exit(1)
    wf = obj.get("workflow")
    if not isinstance(wf, str) or wf not in SCHEMAS:
        sys.stdout.write("FIX: workflow must be a supported workflow slug.\n")
        sys.exit(1)
    out = render(obj)
    sys.stdout.write(json.dumps(out, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
