#!/usr/bin/env python3
"""Independent clean-room verifier for n90-prop-gov-02 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Moodle/Blackboard question-bank XML to fraction-sum & orphan-tag lint JSON": "gov-edu-moodle-blackboard-xml-lint",
    "Multiple-choice item bank JSON to duplicate-option, missing-key & cue lint": "gov-edu-mcq-distractor-quality-qa",
    "Dichotomous/polytomous exam response matrix CSV to KR-20 & Cronbach alpha": "gov-edu-kr20-cronbach-alpha",
    "Assignment submission timestamps + slip-day bank policy to adjusted grade CSV": "gov-edu-late-grace-bank-penalty",
    "Checkbox multi-select responses CSV to partial-credit +1/-1 floor-zero scores": "gov-edu-multiselect-partial-score",
    "Clinical OSCE / oral-exam station scorecards to station-pass & critical-fail": "gov-edu-osce-station-checklist",
    "Raw LMS scores + bonus items CSV to capped extra-credit ceiling reconciliation": "gov-edu-extra-credit-cap-audit",
    "Course section requests + building room inventory to conflict-free room grid": "gov-edu-classroom-cap-ada-fit",
    "Faculty teaching roster CSV (credits, enrollment, releases) to overload stipend": "gov-edu-faculty-load-overload-pay",
    "Department textbook adoption CSV to ISBN-13 check-digit & HEOA OER price audit": "gov-edu-isbn13-oer-booklist-qa",
    "Class field-trip / clinical roster CSV to signed-waiver & emergency-contact QA": "gov-edu-fieldtrip-permission-chk",
    "Academic term census & tuition-refund schedule (100/75/50/25%) to deadline .ics": "gov-edu-drop-add-refund-ics",
    "Graduating senior audit CSV to diploma name, Latin-honors cord & seat manifest": "gov-edu-commencement-honors-roll",
    "PhD/MS defense form, committee roster & notice date to grad-school clearance": "gov-edu-dissertation-defense-chk",
    "Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping": "gov-edu-ects-us-credit-convert",
    "Student IEP/504 accommodation roster + exam timetable to extended-time room plan": "gov-edu-iep-504-testing-accomm",
    "High-school student transcript + state diploma table to credit & exam gap JSON": "gov-edu-hs-graduation-pathway",
    "High-school athlete courses & SAT/ACT to NCAA Div I/II 16-core & 10/7 lock": "gov-edu-ncaa-16-core-eligibility",
    "High-school + dual-enrollment college schedule to state max combined load audit": "gov-edu-dual-enroll-load-cap",
    "Joint Services Transcript (JST) ACE recommendations to degree credit mapping": "gov-edu-jst-ace-military-credit",
}

KEY_SCHEMA: dict[str, tuple[str, ...]] = {
    "gov-edu-moodle-blackboard-xml-lint": ("fractions_csv",),
    "gov-edu-mcq-distractor-quality-qa": ("options_csv", "has_answer_key"),
    "gov-edu-kr20-cronbach-alpha": ("item_count", "total_var_x100", "sum_pq_x100"),
    "gov-edu-late-grace-bank-penalty": ("raw_score", "days_late", "slip_bank", "penalty_per_day"),
    "gov-edu-multiselect-partial-score": ("correct_hits", "wrong_hits"),
    "gov-edu-osce-station-checklist": ("score", "cutoff", "critical_fail"),
    "gov-edu-extra-credit-cap-audit": ("raw_score", "bonus", "cap"),
    "gov-edu-classroom-cap-ada-fit": ("enrollment", "room_cap", "needs_ada"),
    "gov-edu-faculty-load-overload-pay": ("taught_credits", "base_load", "rate_per_credit"),
    "gov-edu-isbn13-oer-booklist-qa": ("isbn13",),
    "gov-edu-fieldtrip-permission-chk": ("roster_count", "signed_count"),
    "gov-edu-drop-add-refund-ics": ("tuition_cents", "drop_week"),
    "gov-edu-commencement-honors-roll": ("gpa_x100",),
    "gov-edu-dissertation-defense-chk": ("committee_count", "notice_days"),
    "gov-edu-ects-us-credit-convert": ("ects_credits",),
    "gov-edu-iep-504-testing-accomm": ("base_min", "mult_pct"),
    "gov-edu-hs-graduation-pathway": ("earned_credits", "req_credits"),
    "gov-edu-ncaa-16-core-eligibility": ("core_courses", "locked_before_sr", "gpa_x100"),
    "gov-edu-dual-enroll-load-cap": ("hs_credits", "college_credits", "max_combined"),
    "gov-edu-jst-ace-military-credit": ("ace_credits", "max_transfer"),
}

RX_INT = re.compile(r"^-?[0-9]+$")


def _clean_s(v: Any) -> bool:
    if type(v) is not str or not v.strip():
        return False
    return not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for ln in raw.splitlines():
        s = ln.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = SUBJECT_MAP.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            ks, vs = s[2:].split(":", 1)
            k, v = ks.strip(), vs.strip()
            if v == "":
                kv[k] = ""
            elif len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = v == "true"
            elif v == "null":
                kv[k] = None
            elif RX_INT.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _tolist(v: Any) -> list[str] | None:
    if not _clean_s(v):
        return None
    xs = [t.strip() for t in v.split(",") if t.strip()]
    return xs if xs else None


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in KEY_SCHEMA:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = KEY_SCHEMA[wf]
    if any(k not in req for k in f):
        return _bad(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "gov-edu-moodle-blackboard-xml-lint":
        xs = _tolist(f["fractions_csv"])
        if xs is None or not all(RX_INT.fullmatch(x) for x in xs):
            return _bad(wf)
        tt = sum(int(x) for x in xs)
        return {"fraction_sum": tt, "status": "valid", "sums_to_100": tt == 100, "task_id": wf}

    if wf == "gov-edu-mcq-distractor-quality-qa":
        op, hk = _tolist(f["options_csv"]), f["has_answer_key"]
        if op is None or type(hk) is not bool:
            return _bad(wf)
        dp = len(op) - len({x.lower() for x in op})
        return {"dup_count": dp, "status": "valid", "task_id": wf, "valid_item": dp == 0 and hk}

    if wf == "gov-edu-kr20-cronbach-alpha":
        k, tv, pq = f["item_count"], f["total_var_x100"], f["sum_pq_x100"]
        if any(type(v) is not int for v in (k, tv, pq)) or k < 2 or tv <= 0 or pq < 0:
            return _bad(wf)
        al = (k * (tv - pq) * 100) // ((k - 1) * tv)
        return {"alpha_pct": al, "reliable": al >= 70, "status": "valid", "task_id": wf}

    if wf == "gov-edu-late-grace-bank-penalty":
        rw, lt, bk, pn = f["raw_score"], f["days_late"], f["slip_bank"], f["penalty_per_day"]
        if any(type(v) is not int or v < 0 for v in (rw, lt, bk, pn)):
            return _bad(wf)
        ch = max(0, lt - bk)
        return {"adjusted_score": max(0, rw - ch * pn), "days_charged": ch, "status": "valid", "task_id": wf}

    if wf == "gov-edu-multiselect-partial-score":
        r, w = f["correct_hits"], f["wrong_hits"]
        if type(r) is not int or type(w) is not int or r < 0 or w < 0:
            return _bad(wf)
        return {"score": max(0, r - w), "status": "valid", "task_id": wf}

    if wf == "gov-edu-osce-station-checklist":
        sc, ct, cf = f["score"], f["cutoff"], f["critical_fail"]
        if type(sc) is not int or type(ct) is not int or sc < 0 or ct <= 0 or type(cf) is not bool:
            return _bad(wf)
        return {"passed": sc >= ct and not cf, "status": "valid", "task_id": wf}

    if wf == "gov-edu-extra-credit-cap-audit":
        rw, bn, cp = f["raw_score"], f["bonus"], f["cap"]
        if any(type(v) is not int or v < 0 for v in (rw, bn, cp)):
            return _bad(wf)
        return {"final_score": min(cp, rw + bn), "status": "valid", "task_id": wf}

    if wf == "gov-edu-classroom-cap-ada-fit":
        en, cp, ad = f["enrollment"], f["room_cap"], f["needs_ada"]
        if type(en) is not int or type(cp) is not int or en <= 0 or cp <= 0 or type(ad) is not bool:
            return _bad(wf)
        return {"fits": en <= cp, "headroom": cp - en, "status": "valid", "task_id": wf}

    if wf == "gov-edu-faculty-load-overload-pay":
        tc, bl, rt = f["taught_credits"], f["base_load"], f["rate_per_credit"]
        if any(type(v) is not int or v < 0 for v in (tc, bl, rt)):
            return _bad(wf)
        ov = max(0, tc - bl)
        return {"overload_credits": ov, "status": "valid", "stipend": ov * rt, "task_id": wf}

    if wf == "gov-edu-isbn13-oer-booklist-qa":
        ib = f["isbn13"]
        if not _clean_s(ib):
            return _bad(wf)
        dg = re.sub(r"[^0-9]", "", ib)
        if len(dg) != 13:
            return _bad(wf)
        sm = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(dg))
        return {"digits": dg, "status": "valid", "task_id": wf, "valid_check": sm % 10 == 0}

    if wf == "gov-edu-fieldtrip-permission-chk":
        rs, sg = f["roster_count"], f["signed_count"]
        if type(rs) is not int or type(sg) is not int or rs <= 0 or sg < 0 or sg > rs:
            return _bad(wf)
        return {"missing_waivers": rs - sg, "ready": rs == sg, "status": "valid", "task_id": wf}

    if wf == "gov-edu-drop-add-refund-ics":
        tu, wk = f["tuition_cents"], f["drop_week"]
        if type(tu) is not int or type(wk) is not int or tu < 0 or wk < 1:
            return _bad(wf)
        pc = 100 if wk == 1 else (75 if wk == 2 else (50 if wk == 3 else (25 if wk == 4 else 0)))
        return {"refund_cents": (tu * pc) // 100, "refund_pct": pc, "status": "valid", "task_id": wf}

    if wf == "gov-edu-commencement-honors-roll":
        g = f["gpa_x100"]
        if type(g) is not int or g < 0 or g > 400:
            return _bad(wf)
        tr = "summa" if g >= 390 else ("magna" if g >= 370 else ("cum_laude" if g >= 350 else "none"))
        return {"latin_honors": tr, "status": "valid", "task_id": wf}

    if wf == "gov-edu-dissertation-defense-chk":
        cm, nd = f["committee_count"], f["notice_days"]
        if type(cm) is not int or type(nd) is not int or cm < 0 or nd < 0:
            return _bad(wf)
        return {"cleared": cm >= 3 and nd >= 14, "status": "valid", "task_id": wf}

    if wf == "gov-edu-ects-us-credit-convert":
        ec = f["ects_credits"]
        if type(ec) is not int or ec <= 0:
            return _bad(wf)
        return {"status": "valid", "task_id": wf, "us_credits_x10": ec * 5}

    if wf == "gov-edu-iep-504-testing-accomm":
        bm, mp = f["base_min"], f["mult_pct"]
        if type(bm) is not int or type(mp) is not int or bm <= 0 or mp < 100:
            return _bad(wf)
        return {"extended_min": (bm * mp) // 100, "status": "valid", "task_id": wf}

    if wf == "gov-edu-hs-graduation-pathway":
        er, rq = f["earned_credits"], f["req_credits"]
        if type(er) is not int or type(rq) is not int or er < 0 or rq <= 0:
            return _bad(wf)
        return {"gap_credits": max(0, rq - er), "on_track": er >= rq, "status": "valid", "task_id": wf}

    if wf == "gov-edu-ncaa-16-core-eligibility":
        cr, lk, gp = f["core_courses"], f["locked_before_sr"], f["gpa_x100"]
        if any(type(v) is not int or v < 0 for v in (cr, lk, gp)):
            return _bad(wf)
        return {"d1_eligible": cr >= 16 and lk >= 10 and gp >= 230, "status": "valid", "task_id": wf}

    if wf == "gov-edu-dual-enroll-load-cap":
        hs, cl, mx = f["hs_credits"], f["college_credits"], f["max_combined"]
        if any(type(v) is not int or v < 0 for v in (hs, cl, mx)):
            return _bad(wf)
        tt = hs + cl
        return {"status": "valid", "task_id": wf, "total_credits": tt, "within_cap": tt <= mx}

    if wf == "gov-edu-jst-ace-military-credit":
        ac, mx = f["ace_credits"], f["max_transfer"]
        if type(ac) is not int or type(mx) is not int or ac < 0 or mx < 0:
            return _bad(wf)
        return {"awarded_credits": min(ac, mx), "status": "valid", "task_id": wf}

    return _bad(wf, "bad_shape")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        if wf_exp is None or obj.get("workflow") != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        flds = obj.get("fields")
        if type(flds) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in flds:
                return [f"FIX: missing explicit input bullet key '{k}' (copy every '- ' bullet verbatim into fields)."]
        for k in flds:
            if k not in bullets:
                return [f"FIX: unexpected key '{k}' not listed as a bullet in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _eq(flds[k], bullets[k]):
                if type(bullets[k]) is str and type(flds[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(flds[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq(obj, want):
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields was empty, but the input memo lists bullet key(s): [{pkeys}]. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> string, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        got = _compute(obj["workflow"], obj["fields"])
        return [] if _eq(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _eq(obj, exp) else ["FIX: output does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
