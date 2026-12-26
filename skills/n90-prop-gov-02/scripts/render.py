#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-prop-gov-02 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

INT_RE = re.compile(r"^-?[0-9]+$")


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _ok_s(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _has_ctrl(v)


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _csv(v: Any) -> list[str] | None:
    if not _ok_s(v):
        return None
    out = [x.strip() for x in v.split(",") if x.strip()]
    return out if out else None


def _r_moodle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    xs = _csv(f["fractions_csv"])
    if xs is None or not all(INT_RE.fullmatch(x) for x in xs):
        return _err(wf)
    tot = sum(int(x) for x in xs)
    return {"task_id": wf, "status": "valid", "fraction_sum": tot, "sums_to_100": tot == 100}


def _r_mcq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    opts, has_key = _csv(f["options_csv"]), f["has_answer_key"]
    if opts is None or type(has_key) is not bool:
        return _err(wf)
    dups = len(opts) - len({o.lower() for o in opts})
    return {"task_id": wf, "status": "valid", "dup_count": dups, "valid_item": dups == 0 and has_key}


def _r_kr20(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    k, tot_var, sum_pq = f["item_count"], f["total_var_x100"], f["sum_pq_x100"]
    if any(type(x) is not int for x in (k, tot_var, sum_pq)) or k < 2 or tot_var <= 0 or sum_pq < 0:
        return _err(wf)
    alpha = (k * (tot_var - sum_pq) * 100) // ((k - 1) * tot_var)
    return {"task_id": wf, "status": "valid", "alpha_pct": alpha, "reliable": alpha >= 70}


def _r_slip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw, late, bank, pen = f["raw_score"], f["days_late"], f["slip_bank"], f["penalty_per_day"]
    if any(type(x) is not int or x < 0 for x in (raw, late, bank, pen)):
        return _err(wf)
    charged = max(0, late - bank)
    adj = max(0, raw - charged * pen)
    return {"task_id": wf, "status": "valid", "days_charged": charged, "adjusted_score": adj}


def _r_multiselect(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    right, wrong = f["correct_hits"], f["wrong_hits"]
    if type(right) is not int or type(wrong) is not int or right < 0 or wrong < 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "score": max(0, right - wrong)}


def _r_osce(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    score, cutoff, crit_fail = f["score"], f["cutoff"], f["critical_fail"]
    if type(score) is not int or type(cutoff) is not int or score < 0 or cutoff <= 0 or type(crit_fail) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "passed": (score >= cutoff) and not crit_fail}


def _r_extra_credit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw, bonus, cap = f["raw_score"], f["bonus"], f["cap"]
    if any(type(x) is not int or x < 0 for x in (raw, bonus, cap)):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "final_score": min(cap, raw + bonus)}


def _r_room_fit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    enr, cap, ada = f["enrollment"], f["room_cap"], f["needs_ada"]
    if type(enr) is not int or type(cap) is not int or enr <= 0 or cap <= 0 or type(ada) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "fits": enr <= cap, "headroom": cap - enr}


def _r_faculty(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    credits, base_load, rate = f["taught_credits"], f["base_load"], f["rate_per_credit"]
    if any(type(x) is not int or x < 0 for x in (credits, base_load, rate)):
        return _err(wf)
    over = max(0, credits - base_load)
    return {"task_id": wf, "status": "valid", "overload_credits": over, "stipend": over * rate}


def _r_isbn13(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    isbn = f["isbn13"]
    if not _ok_s(isbn):
        return _err(wf)
    digits = re.sub(r"[^0-9]", "", isbn)
    if len(digits) != 13:
        return _err(wf)
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits))
    return {"task_id": wf, "status": "valid", "valid_check": total % 10 == 0, "digits": digits}


def _r_fieldtrip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    roster, signed = f["roster_count"], f["signed_count"]
    if type(roster) is not int or type(signed) is not int or roster <= 0 or signed < 0 or signed > roster:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "missing_waivers": roster - signed, "ready": roster == signed}


def _r_refund(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tuition, week = f["tuition_cents"], f["drop_week"]
    if type(tuition) is not int or type(week) is not int or tuition < 0 or week < 1:
        return _err(wf)
    pct = 100 if week == 1 else (75 if week == 2 else (50 if week == 3 else (25 if week == 4 else 0)))
    return {"task_id": wf, "status": "valid", "refund_pct": pct, "refund_cents": (tuition * pct) // 100}


def _r_honors(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gpa_x100 = f["gpa_x100"]
    if type(gpa_x100) is not int or not (0 <= gpa_x100 <= 400):
        return _err(wf)
    tier = "summa" if gpa_x100 >= 390 else ("magna" if gpa_x100 >= 370 else ("cum_laude" if gpa_x100 >= 350 else "none"))
    return {"task_id": wf, "status": "valid", "latin_honors": tier}


def _r_defense(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    members, notice_days = f["committee_count"], f["notice_days"]
    if type(members) is not int or type(notice_days) is not int or members < 0 or notice_days < 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "cleared": members >= 3 and notice_days >= 14}


def _r_ects(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ects = f["ects_credits"]
    if type(ects) is not int or ects <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "us_credits_x10": ects * 5}


def _r_iep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    base_min, mult_pct = f["base_min"], f["mult_pct"]
    if type(base_min) is not int or type(mult_pct) is not int or base_min <= 0 or mult_pct < 100:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "extended_min": (base_min * mult_pct) // 100}


def _r_hs_grad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    earned, req = f["earned_credits"], f["req_credits"]
    if type(earned) is not int or type(req) is not int or earned < 0 or req <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "gap_credits": max(0, req - earned), "on_track": earned >= req}


def _r_ncaa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    core, locked10, gpa_x100 = f["core_courses"], f["locked_before_sr"], f["gpa_x100"]
    if any(type(x) is not int or x < 0 for x in (core, locked10, gpa_x100)):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "d1_eligible": core >= 16 and locked10 >= 10 and gpa_x100 >= 230}


def _r_dual_enroll(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, col, cap = f["hs_credits"], f["college_credits"], f["max_combined"]
    if any(type(x) is not int or x < 0 for x in (hs, col, cap)):
        return _err(wf)
    tot = hs + col
    return {"task_id": wf, "status": "valid", "total_credits": tot, "within_cap": tot <= cap}


def _r_jst(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ace, max_xfer = f["ace_credits"], f["max_transfer"]
    if type(ace) is not int or type(max_xfer) is not int or ace < 0 or max_xfer < 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "awarded_credits": min(ace, max_xfer)}


REQUIRED: dict[str, list[str]] = {
    "gov-edu-moodle-blackboard-xml-lint": ["fractions_csv"],
    "gov-edu-mcq-distractor-quality-qa": ["options_csv", "has_answer_key"],
    "gov-edu-kr20-cronbach-alpha": ["item_count", "total_var_x100", "sum_pq_x100"],
    "gov-edu-late-grace-bank-penalty": ["raw_score", "days_late", "slip_bank", "penalty_per_day"],
    "gov-edu-multiselect-partial-score": ["correct_hits", "wrong_hits"],
    "gov-edu-osce-station-checklist": ["score", "cutoff", "critical_fail"],
    "gov-edu-extra-credit-cap-audit": ["raw_score", "bonus", "cap"],
    "gov-edu-classroom-cap-ada-fit": ["enrollment", "room_cap", "needs_ada"],
    "gov-edu-faculty-load-overload-pay": ["taught_credits", "base_load", "rate_per_credit"],
    "gov-edu-isbn13-oer-booklist-qa": ["isbn13"],
    "gov-edu-fieldtrip-permission-chk": ["roster_count", "signed_count"],
    "gov-edu-drop-add-refund-ics": ["tuition_cents", "drop_week"],
    "gov-edu-commencement-honors-roll": ["gpa_x100"],
    "gov-edu-dissertation-defense-chk": ["committee_count", "notice_days"],
    "gov-edu-ects-us-credit-convert": ["ects_credits"],
    "gov-edu-iep-504-testing-accomm": ["base_min", "mult_pct"],
    "gov-edu-hs-graduation-pathway": ["earned_credits", "req_credits"],
    "gov-edu-ncaa-16-core-eligibility": ["core_courses", "locked_before_sr", "gpa_x100"],
    "gov-edu-dual-enroll-load-cap": ["hs_credits", "college_credits", "max_combined"],
    "gov-edu-jst-ace-military-credit": ["ace_credits", "max_transfer"],
}

HANDLERS = {
    "gov-edu-moodle-blackboard-xml-lint": _r_moodle,
    "gov-edu-mcq-distractor-quality-qa": _r_mcq,
    "gov-edu-kr20-cronbach-alpha": _r_kr20,
    "gov-edu-late-grace-bank-penalty": _r_slip,
    "gov-edu-multiselect-partial-score": _r_multiselect,
    "gov-edu-osce-station-checklist": _r_osce,
    "gov-edu-extra-credit-cap-audit": _r_extra_credit,
    "gov-edu-classroom-cap-ada-fit": _r_room_fit,
    "gov-edu-faculty-load-overload-pay": _r_faculty,
    "gov-edu-isbn13-oer-booklist-qa": _r_isbn13,
    "gov-edu-fieldtrip-permission-chk": _r_fieldtrip,
    "gov-edu-drop-add-refund-ics": _r_refund,
    "gov-edu-commencement-honors-roll": _r_honors,
    "gov-edu-dissertation-defense-chk": _r_defense,
    "gov-edu-ects-us-credit-convert": _r_ects,
    "gov-edu-iep-504-testing-accomm": _r_iep,
    "gov-edu-hs-graduation-pathway": _r_hs_grad,
    "gov-edu-ncaa-16-core-eligibility": _r_ncaa,
    "gov-edu-dual-enroll-load-cap": _r_dual_enroll,
    "gov-edu-jst-ace-military-credit": _r_jst,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _err(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _err(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
