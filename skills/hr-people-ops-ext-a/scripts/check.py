#!/usr/bin/env python3
"""Independent clean-room verifier for hr-people-ops-ext-a (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TITLE_INDEX: dict[str, str] = {
    "New-hire start dates + first-quota/ticket milestone CSV to ramp days": "hr-analytics-time-to-productivity",
    "Coded exit-interview tags + voluntary terms CSV to dept attrition driver": "hr-analytics-stay-vs-exit-themes",
    "Plant cumulative OT-offered hours CSV + urgent shift to fair callout": "hr-wfm-ot-equalization-wheel",
    "Per-diem/PRN healthcare worker shifts CSV to monthly minimum-shift QA": "hr-wfm-prn-perdiem-min-shifts",
    "Travel clinician assignment miles + GSA per-diem CSV to tax-home QA": "hr-wfm-travel-nurse-stipend-tax",
    "Child-welfare/social-worker active cases CSV to statutory caseload cap": "hr-soc-caseworker-caseload-cap",
    "School/social-agency staff CSV to mandated-reporter & abuse cert audit": "hr-soc-mandated-reporter-train",
    "Public-agency bilingual-differential staff CSV to 3-yr oral recert QA": "hr-soc-bilingual-stipend-recert",
    "Nonprofit/gov employee weekly hours CSV to DOE PSLF Form >=30h audit": "hr-soc-pslf-30h-qualifying-cert",
    "Substitute teacher daily assignments CSV to long-term >20d cert cap": "hr-soc-sub-teacher-cert-daycap",
    "Head Start lead/assistant teacher degrees CSV to 50% BA federal gate": "hr-soc-headstart-credential-pct",
    "Municipal/state civil-service tenure CSV to longevity step bonus table": "hr-soc-longevity-pay-anniv-tier",
    "Nonprofit payroll + NICRA fringe/indirect rate table to grant billing CSV": "hr-soc-grant-indirect-fringe-rate",
    "State HCBS pass-through rate bump CSV to direct-care worker 80% rule": "hr-soc-medicaid-direct-care-wage",
    "988 / crisis hotline counselor shifts CSV to 24/7 clinical backup SLA": "hr-soc-crisis-line-247-coverage",
    "Title I school paraprofessionals CSV to ESSA 48-credit/ParaPro audit": "hr-soc-title-i-parapro-qual-qa",
    "Municipal library/parks part-time hours CSV to pension & ACA 1000h cap": "hr-soc-library-page-parttime-cap",
    "School cafeteria & soup-kitchen staff CSV to ServSafe & food-handler QA": "hr-soc-food-handler-serve-safe",
    "Open union grievance tracker CSV to CBA Step 1/2/3 response deadlines": "hr-soc-union-grievance-step-sla",
    "Foster/guardian caseworker assignments CSV to household conflict audit": "hr-soc-ombudsman-ethics-conflict",
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "hr-analytics-time-to-productivity": ("hires",),
    "hr-analytics-stay-vs-exit-themes": ("exits",),
    "hr-wfm-ot-equalization-wheel": ("workers",),
    "hr-wfm-prn-perdiem-min-shifts": ("workers", "min_shifts"),
    "hr-wfm-travel-nurse-stipend-tax": ("miles", "stipend_cents", "gsa_cap_cents"),
    "hr-soc-caseworker-caseload-cap": ("workers", "max_cases"),
    "hr-soc-mandated-reporter-train": ("staff", "as_of_date"),
    "hr-soc-bilingual-stipend-recert": ("staff", "as_of_date"),
    "hr-soc-pslf-30h-qualifying-cert": ("employees",),
    "hr-soc-sub-teacher-cert-daycap": ("subs",),
    "hr-soc-headstart-credential-pct": ("teachers",),
    "hr-soc-longevity-pay-anniv-tier": ("employees",),
    "hr-soc-grant-indirect-fringe-rate": ("wages_cents", "fringe_bp", "indirect_bp"),
    "hr-soc-medicaid-direct-care-wage": ("medicaid_rev_cents", "direct_care_cents"),
    "hr-soc-crisis-line-247-coverage": ("hours",),
    "hr-soc-title-i-parapro-qual-qa": ("paras",),
    "hr-soc-library-page-parttime-cap": ("staff",),
    "hr-soc-food-handler-serve-safe": ("staff", "as_of_date"),
    "hr-soc-union-grievance-step-sla": ("cases", "as_of_date"),
    "hr-soc-ombudsman-ethics-conflict": ("assignments",),
}

ID_RX = re.compile(r"^[A-Za-z0-9._:@/-]+$")
DT_RX = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(x: Any, y: Any) -> bool:
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(_eq_strict(x[k], y[k]) for k in x)
    if isinstance(x, list):
        return len(x) == len(y) and all(_eq_strict(a, b) for a, b in zip(x, y))
    return x == y


def _dord(s: str) -> int | None:
    if not DT_RX.fullmatch(s):
        return None
    try:
        return datetime.date.fromisoformat(s).toordinal()
    except ValueError:
        return None


def _ival(s: str) -> int | None:
    return int(s) if IN_RX.fullmatch(s) else None


def _tbl(v: Any) -> list[list[str]] | None:
    if type(v) is not str or not v.strip():
        return None
    items = [p.strip() for p in v.split("|") if p.strip()]
    return [[c.strip() for c in it.split(":")] for it in items] if items else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "hr-analytics-time-to-productivity":
        tb = _tbl(f["hires"])
        if tb is None:
            return _bad_res(wf)
        ds = []
        for r in tb:
            if len(r) != 3 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            a, b = _dord(r[1]), _dord(r[2])
            if a is None or b is None or b < a:
                return _bad_res(wf)
            ds.append(b - a)
        return {"avg_ramp_days": sum(ds) // len(ds), "hire_count": len(ds), "max_ramp_days": max(ds), "status": "valid", "task_id": wf}

    if wf == "hr-analytics-stay-vs-exit-themes":
        tb = _tbl(f["exits"])
        if tb is None:
            return _bad_res(wf)
        mp: dict[str, int] = {}
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]) or not ID_RX.fullmatch(r[1]):
                return _bad_res(wf)
            mp[r[1]] = mp.get(r[1], 0) + 1
        drv, cnt = min(mp.items(), key=lambda z: (-z[1], z[0]))
        return {"exit_count": len(tb), "status": "valid", "task_id": wf, "top_count": cnt, "top_driver": drv}

    if wf == "hr-wfm-ot-equalization-wheel":
        tb = _tbl(f["workers"])
        if tb is None:
            return _bad_res(wf)
        pairs = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            h = _ival(r[1])
            if h is None or h < 0:
                return _bad_res(wf)
            pairs.append((h, r[0]))
        mn_h, wid = min(pairs)
        return {"callout_id": wid, "min_ot_hours": mn_h, "status": "valid", "task_id": wf, "worker_count": len(tb)}

    if wf == "hr-wfm-prn-perdiem-min-shifts":
        tb, mn = _tbl(f["workers"]), f["min_shifts"]
        if tb is None or type(mn) is not int or mn <= 0:
            return _bad_res(wf)
        sh = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            c = _ival(r[1])
            if c is None or c < 0:
                return _bad_res(wf)
            if c < mn:
                sh.append(r[0])
        return {"short_count": len(sh), "short_ids": sorted(sh), "status": "valid", "task_id": wf, "worker_count": len(tb)}

    if wf == "hr-wfm-travel-nurse-stipend-tax":
        mi, st, gs = f["miles"], f["stipend_cents"], f["gsa_cap_cents"]
        if any(type(x) is not int or x < 0 for x in (mi, st, gs)) or gs <= 0:
            return _bad_res(wf)
        return {"distance_ok": mi >= 50, "gsa_ok": st <= gs, "status": "valid", "task_id": wf, "taxable_cents": max(0, st - gs)}

    if wf == "hr-soc-caseworker-caseload-cap":
        tb, cap = _tbl(f["workers"]), f["max_cases"]
        if tb is None or type(cap) is not int or cap <= 0:
            return _bad_res(wf)
        ov, tot = [], 0
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            c = _ival(r[1])
            if c is None or c < 0:
                return _bad_res(wf)
            tot += c
            if c > cap:
                ov.append(r[0])
        return {"over_cap_ids": sorted(ov), "status": "valid", "task_id": wf, "total_cases": tot, "worker_count": len(tb)}

    if wf == "hr-soc-mandated-reporter-train":
        tb, ao = _tbl(f["staff"]), f["as_of_date"]
        if tb is None or type(ao) is not str:
            return _bad_res(wf)
        ao_o = _dord(ao)
        if ao_o is None:
            return _bad_res(wf)
        ex = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            eo = _dord(r[1])
            if eo is None:
                return _bad_res(wf)
            if eo < ao_o:
                ex.append(r[0])
        return {"compliant": not ex, "expired_ids": sorted(ex), "staff_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-bilingual-stipend-recert":
        tb, ao = _tbl(f["staff"]), f["as_of_date"]
        if tb is None or type(ao) is not str:
            return _bad_res(wf)
        ao_o = _dord(ao)
        if ao_o is None:
            return _bad_res(wf)
        du = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            co = _dord(r[1])
            if co is None or co > ao_o:
                return _bad_res(wf)
            if ao_o - co > 1095:
                du.append(r[0])
        return {"due_count": len(du), "recert_due_ids": sorted(du), "staff_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-pslf-30h-qualifying-cert":
        tb = _tbl(f["employees"])
        if tb is None:
            return _bad_res(wf)
        q = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            h = _ival(r[1])
            if h is None or h < 0:
                return _bad_res(wf)
            if h >= 30:
                q.append(r[0])
        return {"employee_count": len(tb), "qualifying_count": len(q), "qualifying_ids": sorted(q), "status": "valid", "task_id": wf}

    if wf == "hr-soc-sub-teacher-cert-daycap":
        tb = _tbl(f["subs"])
        if tb is None:
            return _bad_res(wf)
        ov = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            d = _ival(r[1])
            if d is None or d < 0:
                return _bad_res(wf)
            if d > 20:
                ov.append(r[0])
        return {"over_cap_ids": sorted(ov), "over_count": len(ov), "status": "valid", "sub_count": len(tb), "task_id": wf}

    if wf == "hr-soc-headstart-credential-pct":
        tb = _tbl(f["teachers"])
        if tb is None:
            return _bad_res(wf)
        ba = 0
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]) or r[1].upper() not in ("AA", "BA", "MA", "CDA"):
                return _bad_res(wf)
            ba += 1 if r[1].upper() in ("BA", "MA") else 0
        bp = (ba * 10000) // len(tb)
        return {"ba_plus_count": ba, "gate_pass": bp >= 5000, "pct_bp": bp, "status": "valid", "task_id": wf, "teacher_count": len(tb)}

    if wf == "hr-soc-longevity-pay-anniv-tier":
        tb = _tbl(f["employees"])
        if tb is None:
            return _bad_res(wf)
        tc = {"t0": 0, "t5": 0, "t10": 0, "t15": 0}
        tot = 0
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            y = _ival(r[1])
            if y is None or y < 0:
                return _bad_res(wf)
            if y >= 15:
                tc["t15"] += 1; tot += 150000
            elif y >= 10:
                tc["t10"] += 1; tot += 100000
            elif y >= 5:
                tc["t5"] += 1; tot += 50000
            else:
                tc["t0"] += 1
        return {**tc, "bonus_total_cents": tot, "employee_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-grant-indirect-fringe-rate":
        wg, fb, ib = f["wages_cents"], f["fringe_bp"], f["indirect_bp"]
        if any(type(x) is not int or x < 0 for x in (wg, fb, ib)):
            return _bad_res(wf)
        fr = int((Decimal(wg) * Decimal(fb) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        ind = int((Decimal(wg + fr) * Decimal(ib) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return {"fringe_cents": fr, "indirect_cents": ind, "status": "valid", "task_id": wf, "total_bill_cents": wg + fr + ind}

    if wf == "hr-soc-medicaid-direct-care-wage":
        rv, wg = f["medicaid_rev_cents"], f["direct_care_cents"]
        if type(rv) is not int or rv <= 0 or type(wg) is not int or wg < 0 or wg > rv:
            return _bad_res(wf)
        bp = (wg * 10000) // rv
        return {"meets_80_rule": bp >= 8000, "status": "valid", "task_id": wf, "wage_share_bp": bp}

    if wf == "hr-soc-crisis-line-247-coverage":
        tb = _tbl(f["hours"])
        if tb is None:
            return _bad_res(wf)
        cov = set()
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[1]):
                return _bad_res(wf)
            hr = _ival(r[0])
            if hr is None or not (0 <= hr <= 23):
                return _bad_res(wf)
            cov.add(hr)
        gc = 24 - len(cov)
        return {"covered_hours": len(cov), "gap_count": gc, "sla_ok": gc == 0, "status": "valid", "task_id": wf}

    if wf == "hr-soc-title-i-parapro-qual-qa":
        tb = _tbl(f["paras"])
        if tb is None:
            return _bad_res(wf)
        nq = []
        for r in tb:
            if len(r) != 3 or not ID_RX.fullmatch(r[0]) or r[2].lower() not in ("yes", "no"):
                return _bad_res(wf)
            cr = _ival(r[1])
            if cr is None or cr < 0:
                return _bad_res(wf)
            if cr < 48 and r[2].lower() != "yes":
                nq.append(r[0])
        return {"compliant": not nq, "nonqual_ids": sorted(nq), "para_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-library-page-parttime-cap":
        tb = _tbl(f["staff"])
        if tb is None:
            return _bad_res(wf)
        ov = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            h = _ival(r[1])
            if h is None or h < 0:
                return _bad_res(wf)
            if h >= 1000:
                ov.append(r[0])
        return {"at_or_over_1000_ids": sorted(ov), "flag_count": len(ov), "staff_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-food-handler-serve-safe":
        tb, ao = _tbl(f["staff"]), f["as_of_date"]
        if tb is None or type(ao) is not str:
            return _bad_res(wf)
        ao_o = _dord(ao)
        if ao_o is None:
            return _bad_res(wf)
        ex = []
        for r in tb:
            if len(r) != 2 or not ID_RX.fullmatch(r[0]):
                return _bad_res(wf)
            eo = _dord(r[1])
            if eo is None:
                return _bad_res(wf)
            if eo < ao_o:
                ex.append(r[0])
        return {"expired_count": len(ex), "expired_ids": sorted(ex), "staff_count": len(tb), "status": "valid", "task_id": wf}

    if wf == "hr-soc-union-grievance-step-sla":
        tb, ao = _tbl(f["cases"]), f["as_of_date"]
        if tb is None or type(ao) is not str:
            return _bad_res(wf)
        ao_o = _dord(ao)
        if ao_o is None:
            return _bad_res(wf)
        lim = {"1": 10, "2": 15, "3": 30}
        od = []
        for r in tb:
            if len(r) != 3 or not ID_RX.fullmatch(r[0]) or r[1] not in lim:
                return _bad_res(wf)
            fo = _dord(r[2])
            if fo is None or fo > ao_o:
                return _bad_res(wf)
            if ao_o - fo > lim[r[1]]:
                od.append(r[0])
        return {"case_count": len(tb), "overdue_count": len(od), "overdue_ids": sorted(od), "status": "valid", "task_id": wf}

    if wf == "hr-soc-ombudsman-ethics-conflict":
        tb = _tbl(f["assignments"])
        if tb is None:
            return _bad_res(wf)
        cf = []
        for r in tb:
            if len(r) != 3 or any(not ID_RX.fullmatch(x) for x in r):
                return _bad_res(wf)
            if r[1].lower() == r[2].lower():
                cf.append(r[0])
        return {"assignment_count": len(tb), "conflict_count": len(cf), "conflict_ids": sorted(cf), "status": "valid", "task_id": wf}

    return _bad_res(wf, "bad_shape")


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
        wf = obj.get("workflow")
        fields = obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                return ["FIX: a field value disagrees with the input bullet (copy quoted text verbatim with one pair of quotes, integers bare)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") == "needs_more_data" and bullets:
                return ["FIX: you left fields empty even though the input has a bullet line. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input has ZERO bullet lines, so return fields as an empty object {} (do NOT put the Subject title in fields)."]
            return ["FIX: rendered output disagrees with input bullets. Copy every bullet key verbatim (never omit keys, never leave fields empty when bullets exist, keep quoted text as one JSON value)."]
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
        return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
