#!/usr/bin/env python3
"""Clean-room checker for prop-ins-edu-gov-ext-a (independent of render.py)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TITLE_MAP = {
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

SPEC: dict[str, list[tuple[str, str]]] = {
    "gov-edu-cefr-ipa-passage-audit": [("passage_id","s"),("a1_hits","i"),("a2_hits","i"),("b1_hits","i"),("b2_hits","i"),("c1_hits","i"),("c2_hits","i"),("total_tokens","i")],
    "gov-edu-cost-transfer-90d-check": [("transfer_id","s"),("transfer_days","i"),("amount_cents","i"),("allowable","b"),("justification_on_file","b"),("pi_approved","b")],
    "gov-edu-subrecipient-ffata-audit": [("subaward_id","s"),("subaward_cents","i"),("single_audit_received","b"),("questioned_costs_cents","i"),("prior_findings","i"),("risk_score","i")],
    "gov-edu-grant-nce-burn-forecast": [("grant_id","s"),("award_cents","i"),("spent_cents","i"),("encumbered_cents","i"),("months_elapsed","i"),("months_total","i"),("nce_requested","b")],
    "gov-edu-participant-comp-600-1099": [("participant_id","s"),("ytd_cents","i"),("current_payment_cents","i"),("tin_on_file","b"),("w9_on_file","b")],
    "gov-edu-grad-annual-progress-chk": [("student_id","s"),("milestones_done","i"),("milestones_total","i"),("gpa_tenths","i"),("funding_months_remaining","i"),("report_submitted","b")],
    "gov-np-youth-clearance-reporter": [("person_id","s"),("fbi_clearance","b"),("criminal_clearance","b"),("child_abuse_clearance","b"),("mandated_reporter_training","b")],
    "gov-np-recurring-donor-mrr-churn": [("cohort_id","s"),("active_donors","i"),("failed_cards","i"),("gross_mrr_cents","i"),("churned_mrr_cents","i"),("new_mrr_cents","i")],
    "gov-np-restricted-net-asset-rel": [("fund_id","s"),("restricted_balance_cents","i"),("qualified_expense_cents","i"),("release_approved","b"),("donor_restriction_met","b")],
    "gov-np-tribute-memorial-card-log": [("gift_id","s"),("donation_cents","i"),("tribute_type","s"),("notify_requested","b"),("family_contact_on_file","b"),("ack_sent","b")],
    "gov-np-two-adult-youth-rule-chk": [("room_id","s"),("adults_present","i"),("youth_present","i"),("all_cleared","b"),("roster_signed","b")],
    "gov-np-choir-folder-part-roster": [("member_id","s"),("voice_part","s"),("folder_assigned","i"),("sheet_count_issued","i"),("sheet_count_returned","i"),("attendance_count","i")],
    "gov-np-church-van-driver-cdl-mvr": [("trip_id","s"),("license_class","s"),("mvr_clean","b"),("medical_card_current","b"),("inspection_passed","b"),("seatbelts_ok","b"),("passenger_count","i")],
    "gov-np-youth-rec-scholarship-kit": [("player_id","s"),("fee_cents","i"),("waiver_approved","b"),("proof_on_file","b"),("jersey_size","s"),("paid_cents","i")],
    "gov-np-title3c-senior-meal-bill": [("site_id","s"),("congregate_meals","i"),("home_delivered_meals","i"),("cong_rate_cents","i"),("hd_rate_cents","i"),("eligible_signins","i")],
    "gov-np-tool-library-loan-ledger": [("loan_id","s"),("days_overdue","i"),("daily_fine_cents","i"),("repair_hold","b"),("deposit_cents","i"),("item_count","i")],
    "gov-np-civic-club-dues-grace": [("member_id","s"),("dues_cents","i"),("paid_cents","i"),("days_past_due","i"),("grace_days","i"),("member_active","b")],
    "gov-np-ranked-choice-irv-tally": [("election_id","s"),("ballots","s"),("seat_count","i")],
    "gov-np-trail-crew-tool-grant-log": [("crew_id","s"),("volunteer_hours","i"),("tool_checkouts","i"),("tools_returned","i"),("miles_maintained","i"),("match_rate_cents_per_hour","i")],
    "gov-pub-lobbyist-quarterly-audit": [("filing_id","s"),("compensation_cents","i"),("expenses_cents","i"),("registration_on_file","b"),("quarter_days_late","i"),("client_count","i")],
}


def j_int(v: Any) -> bool:
    return type(v) is int


def j_bool(v: Any) -> bool:
    return type(v) is bool


def j_str(v: Any) -> bool:
    return type(v) is str


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def load_json_obj(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        data = json.loads(text)
    except Exception:
        return None, ["FIX: output must be valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: output must be a JSON object."]
    return data, []

def pick_title(text: str) -> str | None:
    for ln in text.splitlines():
        s = ln.strip()
        for pfx in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if s.startswith(pfx):
                rest = s[len(pfx):].strip()
                if rest:
                    return rest
    return None


def read_bullets(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    found: dict[str, Any] = {}
    for ln in text.splitlines():
        if not ln.startswith("- "):
            continue
        payload = ln[2:]
        sep = payload.find(": ")
        if sep < 0:
            return None, ["FIX: each input bullet must be formatted as key and value."]
        name = payload[:sep].strip()
        raw_val = payload[sep + 2:]
        if not name:
            return None, ["FIX: an input bullet is missing its name."]
        try:
            parsed_val = json.loads(raw_val)
        except Exception:
            return None, ["FIX: an input bullet value could not be parsed as JSON."]
        if name in found:
            return None, ["FIX: an input bullet name appears more than once."]
        found[name] = parsed_val
    return found, []


def verify_runtime(case_input: str, output_text: str) -> list[str]:
    title = pick_title(case_input)
    if title is None:
        return ["FIX: could not locate the request title line."]
    wanted_wf = TITLE_MAP.get(title)
    if wanted_wf is None:
        return ["FIX: request title does not match a supported row in SKILL.md."]
    obj, errs = load_json_obj(output_text.strip())
    if errs:
        return errs
    if list(obj.keys()) != ["workflow", "fields"] and set(obj.keys()) != {"workflow", "fields"}:
        # allow either order but must be exactly these two
        if set(obj.keys()) != {"workflow", "fields"}:
            return ["FIX: top-level JSON must contain exactly the two required keys."]
    if obj.get("workflow") != wanted_wf:
        return ["FIX: workflow must match the exact title row in SKILL.md."]
    fields = obj.get("fields")
    if not isinstance(fields, dict):
        return ["FIX: fields must be a JSON object."]
    bullets, b_errs = read_bullets(case_input)
    if b_errs:
        return b_errs
    assert bullets is not None
    if set(fields.keys()) != set(bullets.keys()):
        return ["FIX: fields must include the same keys as the input bullets."]
    for k in bullets:
        if k not in fields:
            return ["FIX: include every required input bullet in fields."]
        if fields[k] != bullets[k]:
            return ["FIX: copy each input bullet value verbatim with the correct JSON type."]
    spec = SPEC.get(wanted_wf)
    if spec is None:
        return ["FIX: workflow must match the exact title row in SKILL.md."]
    for key, kind in spec:
        if key not in fields:
            return ["FIX: include every required input bullet in fields."]
        v = fields[key]
        if kind == "s" and not j_str(v):
            return ["FIX: a text input bullet must be copied as a JSON string."]
        if kind == "i" and not j_int(v):
            return ["FIX: an integer input bullet must be copied as a JSON number."]
        if kind == "b" and not j_bool(v):
            return ["FIX: a true/false input bullet must be copied as a JSON boolean."]
    for key in fields:
        if key not in {k for k, _ in spec}:
            return ["FIX: fields contain an unexpected key not present in the input bullets."]
    return []

# ---- Independent clean-room verifier (distinct implementation from render.py) ----

def _text(v: Any) -> str | None:
    if type(v) is not str:
        return None
    t = v.strip()
    return t if t else None


def _nn(v: Any) -> int | None:
    if type(v) is not int:
        return None
    if v < 0:
        return None
    return v


def _pos(v: Any) -> int | None:
    n = _nn(v)
    if n is None or n == 0:
        return None
    return n


def _flag(v: Any) -> bool | None:
    if type(v) is not bool:
        return None
    return v


def _need(task_id: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(missing)}


def _bad(task_id: str, code: str) -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _schema_ok(task_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    spec = SPEC[task_id]
    names = [k for k, _ in spec]
    miss = [k for k in names if k not in fields]
    if miss:
        return _need(task_id, miss)
    extra = [k for k in fields if k not in names]
    if extra:
        return _bad(task_id, "bad_shape")
    for k, kind in spec:
        v = fields[k]
        if kind == "s" and type(v) is not str:
            return _bad(task_id, "bad_shape")
        if kind == "i" and type(v) is not int:
            return _bad(task_id, "bad_shape")
        if kind == "b" and type(v) is not bool:
            return _bad(task_id, "bad_shape")
    return None


def v_cefr(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = _text(f["passage_id"])
    nums = []
    for name in ("a1_hits","a2_hits","b1_hits","b2_hits","c1_hits","c2_hits","total_tokens"):
        n = _nn(f[name])
        if n is None:
            return _bad(task_id, "bad_input")
        nums.append(n)
    a1,a2,b1,b2,c1,c2,total = nums
    if pid is None or total <= 0:
        return _bad(task_id, "bad_input")
    covered = a1+a2+b1+b2+c1+c2
    if covered > total:
        return _bad(task_id, "bad_input")
    pairs = [("A1",a1),("A2",a2),("B1",b1),("B2",b2),("C1",c1),("C2",c2)]
    dom = "A1"
    best = -1
    for nm, ct in pairs:
        if ct > best:
            dom = nm
            best = ct
    cov_bp = (covered * 10000) // total
    adv_bp = ((c1 + c2) * 10000) // total
    spread = max(a1,a2,b1,b2,c1,c2) - min(a1,a2,b1,b2,c1,c2)
    return {"task_id":task_id,"status":"valid","passage_id":pid,"covered_tokens":covered,"coverage_basis_points":cov_bp,"advanced_basis_points":adv_bp,"dominant_level":dom,"balanced":(a1 > 0 and c2 >= 0 and spread <= total)}


def v_cost(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    tid = _text(f["transfer_id"])
    days = _nn(f["transfer_days"])
    amount = _nn(f["amount_cents"])
    allowable = _flag(f["allowable"])
    just = _flag(f["justification_on_file"])
    pi = _flag(f["pi_approved"])
    if None in (tid, days, amount, allowable, just, pi):
        return _bad(task_id, "bad_input")
    over90 = days > 90
    req_exc = over90
    gate = allowable and ((not over90) or (just and pi))
    if gate:
        action = "approve"
    elif over90 and allowable:
        action = "require_exception_package"
    else:
        action = "reject"
    return {"task_id":task_id,"status":"valid","transfer_id":tid,"over_90_days":over90,"requires_exception":req_exc,"gate_pass":gate,"action":action}


def v_sub(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = _text(f["subaward_id"])
    amount = _nn(f["subaward_cents"])
    audit = _flag(f["single_audit_received"])
    questioned = _nn(f["questioned_costs_cents"])
    prior = _nn(f["prior_findings"])
    risk = _nn(f["risk_score"])
    if None in (sid, amount, audit, questioned, prior, risk):
        return _bad(task_id, "bad_input")
    if risk > 100 or questioned > amount:
        return _bad(task_id, "bad_input")
    ffata = amount > 3000000
    high = (not audit) or questioned > 0 or prior > 0 or risk >= 70
    if high:
        tier = "high"
    elif risk >= 40:
        tier = "medium"
    else:
        tier = "low"
    return {"task_id":task_id,"status":"valid","subaward_id":sid,"ffata_reportable":ffata,"high_risk":high,"risk_tier":tier,"monitoring_required":high or ffata}


def v_nce(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    gid = _text(f["grant_id"])
    award = _nn(f["award_cents"])
    spent = _nn(f["spent_cents"])
    enc = _nn(f["encumbered_cents"])
    elapsed = _nn(f["months_elapsed"])
    total = _pos(f["months_total"])
    nce = _flag(f["nce_requested"])
    if None in (gid, award, spent, enc, elapsed, total, nce):
        return _bad(task_id, "bad_input")
    if elapsed > total or spent + enc > award:
        return _bad(task_id, "bad_input")
    remaining = award - spent - enc
    burn_bp = (spent * 10000) // award if award > 0 else 0
    pace_bp = (elapsed * 10000) // total
    carry = remaining if elapsed == total else 0
    nce_ok = nce and elapsed >= (total * 9) // 10 and remaining > 0
    status = "on_track"
    if burn_bp + 1000 < pace_bp:
        status = "underspent"
    elif burn_bp > pace_bp + 1000:
        status = "overspent_risk"
    return {"task_id":task_id,"status":"valid","grant_id":gid,"remaining_cents":remaining,"burn_basis_points":burn_bp,"pace_basis_points":pace_bp,"carryforward_cents":carry,"nce_eligible":nce_ok,"burn_status":status}

def v_1099(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = _text(f["participant_id"])
    ytd = _nn(f["ytd_cents"])
    cur = _nn(f["current_payment_cents"])
    tin = _flag(f["tin_on_file"])
    w9 = _flag(f["w9_on_file"])
    if None in (pid, ytd, cur, tin, w9):
        return _bad(task_id, "bad_input")
    total = ytd + cur
    reportable = total >= 60000
    withhold = reportable and ((not tin) or (not w9))
    return {"task_id":task_id,"status":"valid","participant_id":pid,"calendar_year_total_cents":total,"reportable_1099":reportable,"withholding_required":withhold,"payment_hold":withhold}


def v_grad(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = _text(f["student_id"])
    done = _nn(f["milestones_done"])
    total = _pos(f["milestones_total"])
    gpa = _nn(f["gpa_tenths"])
    months = _nn(f["funding_months_remaining"])
    report = _flag(f["report_submitted"])
    if None in (sid, done, total, gpa, months, report):
        return _bad(task_id, "bad_input")
    if done > total or gpa > 40:
        return _bad(task_id, "bad_input")
    progress = (done * 10000) // total
    good = gpa >= 30 and report and progress >= 5000
    risk = (not good) or months == 0
    return {"task_id":task_id,"status":"valid","student_id":sid,"progress_basis_points":progress,"good_standing":good,"funding_at_risk":risk,"review_status":"satisfactory" if good else "probation"}


def v_clear(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = _text(f["person_id"])
    bvals = []
    for nm in ("fbi_clearance","criminal_clearance","child_abuse_clearance","mandated_reporter_training"):
        b = _flag(f[nm])
        if b is None:
            return _bad(task_id, "bad_input")
        bvals.append((nm, b))
    if pid is None:
        return _bad(task_id, "bad_input")
    missing = [nm for nm, b in bvals if not b]
    cleared = len(missing) == 0
    return {"task_id":task_id,"status":"valid","person_id":pid,"cleared_for_service":cleared,"missing_items":missing,"missing_count":len(missing)}


def v_mrr(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    cid = _text(f["cohort_id"])
    active = _nn(f["active_donors"])
    failed = _nn(f["failed_cards"])
    gross = _nn(f["gross_mrr_cents"])
    churned = _nn(f["churned_mrr_cents"])
    newm = _nn(f["new_mrr_cents"])
    if None in (cid, active, failed, gross, churned, newm):
        return _bad(task_id, "bad_input")
    if failed > active or churned > gross:
        return _bad(task_id, "bad_input")
    net = gross - churned + newm
    churn_bp = (churned * 10000) // gross if gross > 0 else 0
    fail_bp = (failed * 10000) // active if active > 0 else 0
    return {"task_id":task_id,"status":"valid","cohort_id":cid,"net_mrr_cents":net,"churn_basis_points":churn_bp,"failed_card_basis_points":fail_bp,"at_risk":(churn_bp >= 500 or fail_bp >= 1000)}


def v_netasset(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    fid = _text(f["fund_id"])
    bal = _nn(f["restricted_balance_cents"])
    exp = _nn(f["qualified_expense_cents"])
    approved = _flag(f["release_approved"])
    met = _flag(f["donor_restriction_met"])
    if None in (fid, bal, exp, approved, met):
        return _bad(task_id, "bad_input")
    rel = min(bal, exp) if (approved and met) else 0
    rem = bal - rel
    return {"task_id":task_id,"status":"valid","fund_id":fid,"release_cents":rel,"remaining_restricted_cents":rem,"release_allowed":rel > 0,"full_release":(rel == bal and bal > 0)}


def v_tribute(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    gid = _text(f["gift_id"])
    amt = _nn(f["donation_cents"])
    ttype = _text(f["tribute_type"])
    notify = _flag(f["notify_requested"])
    contact = _flag(f["family_contact_on_file"])
    ack = _flag(f["ack_sent"])
    if None in (gid, amt, ttype, notify, contact, ack):
        return _bad(task_id, "bad_input")
    norm = ttype.lower()
    if norm not in ("honor", "memorial"):
        return _bad(task_id, "bad_input")
    dispatch = notify and contact and (not ack)
    blocked = notify and (not contact)
    return {"task_id":task_id,"status":"valid","gift_id":gid,"tribute_type":norm,"dispatch_needed":dispatch,"blocked_missing_contact":blocked,"ack_complete":ack or (not notify)}


def v_twoadult(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    rid = _text(f["room_id"])
    adults = _nn(f["adults_present"])
    youth = _nn(f["youth_present"])
    cleared = _flag(f["all_cleared"])
    roster = _flag(f["roster_signed"])
    if None in (rid, adults, youth, cleared, roster):
        return _bad(task_id, "bad_input")
    two_ok = (youth == 0) or (adults >= 2)
    ratio_ok = (youth == 0) or (adults * 10 >= youth)
    compliant = two_ok and cleared and roster and ratio_ok
    return {"task_id":task_id,"status":"valid","room_id":rid,"two_adult_ok":two_ok,"ratio_ok":ratio_ok,"compliant":compliant,"escort_required":(youth > 0 and ((not two_ok) or (not cleared)))}

def v_choir(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    mid = _text(f["member_id"])
    part = _text(f["voice_part"])
    folder = _nn(f["folder_assigned"])
    issued = _nn(f["sheet_count_issued"])
    returned = _nn(f["sheet_count_returned"])
    attendance = _nn(f["attendance_count"])
    if None in (mid, part, folder, issued, returned, attendance):
        return _bad(task_id, "bad_input")
    p = part.upper()
    if p not in ("S","A","T","B"):
        return _bad(task_id, "bad_input")
    if returned > issued:
        return _bad(task_id, "bad_input")
    missing = issued - returned
    ready = folder > 0 and missing == 0
    return {"task_id":task_id,"status":"valid","member_id":mid,"voice_part":p,"missing_sheets":missing,"ready_for_service":(ready and attendance > 0),"attendance_flag":(attendance == 0)}


def v_van(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    trip = _text(f["trip_id"])
    lic = _text(f["license_class"])
    mvr = _flag(f["mvr_clean"])
    med = _flag(f["medical_card_current"])
    insp = _flag(f["inspection_passed"])
    belts = _flag(f["seatbelts_ok"])
    pax = _nn(f["passenger_count"])
    if None in (trip, lic, mvr, med, insp, belts, pax):
        return _bad(task_id, "bad_input")
    licn = lic.upper()
    if licn not in ("C","D","CDL-B","CDL-C"):
        return _bad(task_id, "bad_input")
    if pax > 15:
        return _bad(task_id, "bad_input")
    cdl_req = pax >= 15
    license_ok = (licn in ("CDL-B","CDL-C")) if cdl_req else True
    driver_ok = mvr and med and license_ok
    vehicle_ok = insp and belts
    return {"task_id":task_id,"status":"valid","trip_id":trip,"cdl_required":cdl_req,"driver_ok":driver_ok,"vehicle_ok":vehicle_ok,"dispatch_approved":(driver_ok and vehicle_ok)}


def v_kit(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    pid = _text(f["player_id"])
    fee = _nn(f["fee_cents"])
    waiver = _flag(f["waiver_approved"])
    proof = _flag(f["proof_on_file"])
    size = _text(f["jersey_size"])
    paid = _nn(f["paid_cents"])
    if None in (pid, fee, waiver, proof, size, paid):
        return _bad(task_id, "bad_input")
    sn = size.upper()
    if sn not in ("YS","YM","YL","AS","AM","AL","AXL"):
        return _bad(task_id, "bad_input")
    waiver_ok = waiver and proof
    due = 0 if waiver_ok else max(fee - paid, 0)
    scholarship = fee if waiver_ok else 0
    return {"task_id":task_id,"status":"valid","player_id":pid,"jersey_size":sn,"amount_due_cents":due,"scholarship_cents":scholarship,"kit_release":(waiver_ok or due == 0)}


def v_meals(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    sid = _text(f["site_id"])
    cong = _nn(f["congregate_meals"])
    hd = _nn(f["home_delivered_meals"])
    cong_rate = _nn(f["cong_rate_cents"])
    hd_rate = _nn(f["hd_rate_cents"])
    signins = _nn(f["eligible_signins"])
    if None in (sid, cong, hd, cong_rate, hd_rate, signins):
        return _bad(task_id, "bad_input")
    if signins < cong:
        return _bad(task_id, "bad_input")
    cong_claim = cong * cong_rate
    hd_claim = hd * hd_rate
    return {"task_id":task_id,"status":"valid","site_id":sid,"congregate_claim_cents":cong_claim,"home_delivered_claim_cents":hd_claim,"total_claim_cents":cong_claim + hd_claim,"signin_parity_ok":(signins >= cong)}


def v_tool(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    lid = _text(f["loan_id"])
    overdue = _nn(f["days_overdue"])
    daily = _nn(f["daily_fine_cents"])
    hold = _flag(f["repair_hold"])
    deposit = _nn(f["deposit_cents"])
    items = _pos(f["item_count"])
    if None in (lid, overdue, daily, hold, deposit, items):
        return _bad(task_id, "bad_input")
    fine = overdue * daily * items
    capped = fine if fine <= deposit else deposit
    balance = fine - capped
    return {"task_id":task_id,"status":"valid","loan_id":lid,"fine_cents":fine,"fine_capped_cents":capped,"balance_due_cents":balance,"checkout_blocked":(hold or balance > 0)}


def v_dues(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    mid = _text(f["member_id"])
    dues = _nn(f["dues_cents"])
    paid = _nn(f["paid_cents"])
    days_past = _nn(f["days_past_due"])
    grace = _nn(f["grace_days"])
    active = _flag(f["member_active"])
    if None in (mid, dues, paid, days_past, grace, active):
        return _bad(task_id, "bad_input")
    due = dues - paid
    if due < 0:
        due = 0
    in_grace = due > 0 and days_past <= grace
    lapsed = due > 0 and days_past > grace
    if due > 0 and in_grace:
        status = "grace"
    elif lapsed:
        status = "lapsed"
    else:
        status = "current"
    return {"task_id":task_id,"status":"valid","member_id":mid,"amount_due_cents":due,"in_grace":in_grace,"lapsed":lapsed,"renewal_invoice_cents":due,"account_status":status,"active_member":(active and not lapsed)}


def _parse_ballots(raw: str) -> list[list[str]] | None:
    if not raw.strip():
        return None
    out: list[list[str]] = []
    for chunk in raw.split("|"):
        piece = chunk.strip()
        if not piece:
            return None
        names: list[str] = []
        for tok in piece.split(">"):
            nm = tok.strip()
            if not nm:
                return None
            if "|" in nm or ">" in nm or "\n" in nm or "\r" in nm or "\t" in nm:
                return None
            names.append(nm)
        if len(names) != len(set(names)):
            return None
        out.append(names)
    return out if out else None


def v_irv(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    eid = _text(f["election_id"])
    seat = _pos(f["seat_count"])
    raw = f["ballots"]
    if eid is None or seat is None or type(raw) is not str:
        return _bad(task_id, "bad_input")
    if seat != 1:
        return _bad(task_id, "bad_input")
    ballots = _parse_ballots(raw)
    if ballots is None:
        return _bad(task_id, "bad_input")
    active = [list(b) for b in ballots]
    candidates = sorted({name for b in active for name in b})
    eliminated: set[str] = set()
    rounds: list[dict[str, Any]] = []
    winner = ""
    step = 0
    while True:
        step += 1
        tally: dict[str, int] = {c: 0 for c in candidates if c not in eliminated}
        exhausted = 0
        for ballot in active:
            pick = None
            for c in ballot:
                if c not in eliminated and c in tally:
                    pick = c
                    break
            if pick is None:
                exhausted += 1
            else:
                tally[pick] += 1
        total = sum(tally.values())
        if not tally:
            return _bad(task_id, "bad_input")
        ranked = sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))
        leader, leader_votes = ranked[0]
        rounds.append({"round": step, "tallies": {k: tally[k] for k in sorted(tally)}, "exhausted": exhausted})
        if leader_votes * 2 > total or len(ranked) == 1:
            winner = leader
            break
        min_votes = min(v for _, v in ranked)
        losers = sorted([name for name, v in ranked if v == min_votes])
        elim = losers[0]
        if elim == leader and len(losers) > 1:
            elim = losers[1]
        eliminated.add(elim)
        if len(eliminated) >= len(candidates):
            winner = leader
            break
        if step > 50:
            return _bad(task_id, "bad_input")
    return {"task_id":task_id,"status":"valid","election_id":eid,"winner":winner,"rounds":rounds,"round_count":len(rounds),"exhausted_ballots":rounds[-1]["exhausted"]}


def v_trail(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    cid = _text(f["crew_id"])
    hours = _nn(f["volunteer_hours"])
    checkouts = _nn(f["tool_checkouts"])
    returned = _nn(f["tools_returned"])
    miles = _nn(f["miles_maintained"])
    rate = _nn(f["match_rate_cents_per_hour"])
    if None in (cid, hours, checkouts, returned, miles, rate):
        return _bad(task_id, "bad_input")
    if returned > checkouts:
        return _bad(task_id, "bad_input")
    match = hours * rate
    missing = checkouts - returned
    mph_bp = (miles * 10000) // hours if hours > 0 else 0
    return {"task_id":task_id,"status":"valid","crew_id":cid,"in_kind_match_cents":match,"missing_tools":missing,"inventory_reconciled":(missing == 0),"miles_per_hour_bp":mph_bp}


def v_lobby(task_id: str, f: dict[str, Any]) -> dict[str, Any]:
    fid = _text(f["filing_id"])
    comp = _nn(f["compensation_cents"])
    expenses = _nn(f["expenses_cents"])
    reg = _flag(f["registration_on_file"])
    late = _nn(f["quarter_days_late"])
    clients = _nn(f["client_count"])
    if None in (fid, comp, expenses, reg, late, clients):
        return _bad(task_id, "bad_input")
    total = comp + expenses
    threshold = total >= 50000
    late_fee = late * 2500
    compliant = reg and late == 0 and ((not threshold) or clients > 0)
    return {"task_id":task_id,"status":"valid","filing_id":fid,"total_reportable_cents":total,"threshold_reportable":threshold,"late_fee_cents":late_fee,"compliant":compliant,"amendment_required":(threshold and not reg)}

VERIFIERS = {
    "gov-edu-cefr-ipa-passage-audit": v_cefr,
    "gov-edu-cost-transfer-90d-check": v_cost,
    "gov-edu-subrecipient-ffata-audit": v_sub,
    "gov-edu-grant-nce-burn-forecast": v_nce,
    "gov-edu-participant-comp-600-1099": v_1099,
    "gov-edu-grad-annual-progress-chk": v_grad,
    "gov-np-youth-clearance-reporter": v_clear,
    "gov-np-recurring-donor-mrr-churn": v_mrr,
    "gov-np-restricted-net-asset-rel": v_netasset,
    "gov-np-tribute-memorial-card-log": v_tribute,
    "gov-np-two-adult-youth-rule-chk": v_twoadult,
    "gov-np-choir-folder-part-roster": v_choir,
    "gov-np-church-van-driver-cdl-mvr": v_van,
    "gov-np-youth-rec-scholarship-kit": v_kit,
    "gov-np-title3c-senior-meal-bill": v_meals,
    "gov-np-tool-library-loan-ledger": v_tool,
    "gov-np-civic-club-dues-grace": v_dues,
    "gov-np-ranked-choice-irv-tally": v_irv,
    "gov-np-trail-crew-tool-grant-log": v_trail,
    "gov-pub-lobbyist-quarterly-audit": v_lobby,
}


def verify_expected(extracted: dict[str, Any]) -> dict[str, Any]:
    wf = extracted.get("workflow")
    fields = extracted.get("fields")
    if type(wf) is not str or wf not in SPEC:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    if fields is None:
        return _need(wf, [k for k, _ in SPEC[wf]])
    if not isinstance(fields, dict):
        return _bad(wf, "bad_shape")
    schema_err = _schema_ok(wf, fields)
    if schema_err is not None:
        return schema_err
    return VERIFIERS[wf](wf, fields)


def verify_runtime_relaxed(case_input: str, output_text: str) -> list[str]:
    """Bullet-match validation (allows missing required fields that are also missing from bullets)."""
    title = pick_title(case_input)
    if title is None:
        return ["FIX: could not locate the request title line."]
    wanted_wf = TITLE_MAP.get(title)
    if wanted_wf is None:
        return ["FIX: request title does not match a supported row in SKILL.md."]
    obj, errs = load_json_obj(output_text.strip())
    if errs:
        return errs
    if set(obj.keys()) != {"workflow", "fields"}:
        return ["FIX: top-level JSON must contain exactly the two required keys."]
    if obj.get("workflow") != wanted_wf:
        return ["FIX: workflow must match the exact title row in SKILL.md."]
    fields = obj.get("fields")
    if not isinstance(fields, dict):
        return ["FIX: fields must be a JSON object."]
    bullets, b_errs = read_bullets(case_input)
    if b_errs:
        return b_errs
    assert bullets is not None
    if set(fields.keys()) != set(bullets.keys()):
        return ["FIX: fields must include the same keys as the input bullets."]
    def _strict_eq(a: Any, b: Any) -> bool:
        if type(a) is not type(b):
            return False
        if isinstance(a, dict):
            return set(a.keys()) == set(b.keys()) and all(_strict_eq(a[k], b[k]) for k in a)
        if isinstance(a, list):
            return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
        return a == b

    for k in bullets:
        if not _strict_eq(fields[k], bullets[k]):
            return ["FIX: copy each input bullet value verbatim with exact JSON representation."]
    spec = SPEC.get(wanted_wf)
    if spec is None:
        return ["FIX: workflow must match the exact title row in SKILL.md."]
    # Type/shape is validated by faithful bullet match above; renderer owns domain rejection.
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    input_text = case_obj.get("input", "")
    out_obj, errs = load_json_obj(output_text.strip())
    if errs:
        return errs
    if "workflow" in out_obj and "fields" in out_obj:
        rt = verify_runtime_relaxed(input_text, output_text)
        if rt:
            return rt
        rendered = verify_expected(out_obj)
    elif "task_id" in out_obj and "status" in out_obj:
        rendered = out_obj
    else:
        return ["FIX: output JSON must be either an extraction object or a rendered result object."]

    expected = case_obj.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: test case is missing an expected object."]
    if canonical(rendered) != canonical(expected):
        return ["FAIL: output does not match the expected result."]
    return []


def check_runtime(case_input: str, output_text: str) -> list[str]:
    # Accept valid extraction JSON matching bullets.
    errs = verify_runtime_relaxed(case_input, output_text)
    if not errs:
        return []
    # Accept a rendered object ONLY if it exactly matches deterministic recompute for the memo.
    obj, jerrs = load_json_obj(output_text.strip())
    if jerrs or not isinstance(obj, dict) or "task_id" not in obj or "status" not in obj:
        return errs
    title = pick_title(case_input)
    wanted_wf = TITLE_MAP.get(title) if title is not None else None
    if wanted_wf is None or obj.get("task_id") != wanted_wf:
        return ["FIX: task_id does not match the request title row in SKILL.md."]
    bullets, b_errs = read_bullets(case_input)
    if b_errs or bullets is None:
        return errs
    expected = verify_expected({"workflow": wanted_wf, "fields": bullets})
    if not isinstance(expected, dict) or canonical(obj) != canonical(expected):
        return ["FIX: rendered output does not match deterministic result for input bullets. Copy every explicit '- key: value' bullet verbatim without splitting or changing quotes. Compact one-line JSON only."]
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description="Check prop-ins-edu-gov-ext-a outputs")
    parser.add_argument("--mode", choices=["runtime", "grade"], default="")
    parser.add_argument("pos_mode", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    mode = args.mode or args.pos_mode or "grade"
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output_text = Path(args.output).read_text(encoding="utf-8")

    if mode == "runtime":
        errs = check_runtime(case_obj.get("input", ""), output_text)
    else:
        errs = check_grade(case_obj, output_text)

    if errs:
        for e in errs:
            print(e)
        sys.exit(1)
    print("PASS")
    sys.exit(0)


if __name__ == "__main__":
    main()
