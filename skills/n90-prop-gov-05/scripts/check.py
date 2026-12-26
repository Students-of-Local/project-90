#!/usr/bin/env python3
"""Independent clean-room verifier for n90-prop-gov-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "Community garden plot assignments, waitlist, dues & volunteer hours CSV to QA": "gov-np-community-garden-plot-log",
    "Specialized volunteer (attorney/CPA/MD) timesheets CSV to FASB in-kind note": "gov-np-probono-inkind-gaap-val",
    "Youth camp roster CSV to physical exam, inhaler/EpiPen authorization & swim tier": "gov-np-summer-camp-med-swim-qa",
    "Charity thrift-store POS daily close & voucher CSV to donated-goods revenue": "gov-np-thrift-store-pos-batch",
    "Community Land Trust (CLT) ground-lease resale formula to max seller price": "gov-np-clt-resale-equity-cap",
    "Nonprofit shared-space desk bookings & printing logs to member billing tie-out": "gov-np-cowork-desk-member-tie",
    "Employer union payroll check-off CSV vs local union member roster to remittance": "gov-np-union-dues-checkoff-tie",
    "CBA grievance filing dates + Step 1/2/3 business-day rules to deadline .ics": "gov-np-union-grievance-step-ics",
    "Membership election ballots & proxy forms CSV to bylaw max-proxy & quorum": "gov-np-club-election-proxy-cap",
    "Chamber of Commerce member tiers + event/ad delivery CSV to benefit fulfillment": "gov-np-chamber-tier-perks-audit",
    "Community arts season-ticket exchanges & seat-map CSV to collision-free manifest": "gov-np-community-theater-seats",
    "Civic parade/street-fair vendor applications CSV to booth, fire-lane & amp map": "gov-np-street-festival-booth-map",
    "Civic scholarship committee reviewer scorecards CSV to Z-score rank & tie-break": "gov-np-scholarship-blind-zscore",
    "Youth scouting/4-H merit badges, campout nights & tenure CSV to rank eligibility": "gov-np-scouting-4h-advancement",
    "Affiliated 501(c)(3)/501(c)(4) shared staff timesheets & invoices to allocation": "gov-np-c3-c4-cost-share-alloc",
    "Community foundation donor-advised/agency fund balances to tiered bps admin fee": "gov-np-comm-foundation-admin-fee",
    "County voter registration CSV vs precinct street-range table to assignment audit": "gov-pub-voter-roll-precinct-chk",
    "Site-plan parcel dimensions + municipal zoning table to FAR, lot-cover & setback": "gov-pub-zoning-far-setback-audit",
    "Stale-dated municipal checks & utility deposit CSV to dormancy escheatment": "gov-pub-unclaimed-prop-escheat",
    "County clerk birth/death/marriage certificate orders CSV to state surcharge tie": "gov-pub-vital-records-fee-batch"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "gov-np-community-garden-plot-log": ("min_hrs", "plots"),
    "gov-np-probono-inkind-gaap-val": ("logs",),
    "gov-np-summer-camp-med-swim-qa": ("campers",),
    "gov-np-thrift-store-pos-batch": ("batches",),
    "gov-np-clt-resale-equity-cap": ("appr_usd", "base_usd", "share_pct"),
    "gov-np-cowork-desk-member-tie": ("members",),
    "gov-np-union-dues-checkoff-tie": ("checkoff", "roster"),
    "gov-np-union-grievance-step-ics": ("filing_day", "step1_days", "step2_days"),
    "gov-np-club-election-proxy-cap": ("ballots", "max_proxy"),
    "gov-np-chamber-tier-perks-audit": ("members",),
    "gov-np-community-theater-seats": ("seats",),
    "gov-np-street-festival-booth-map": ("booths", "max_amps"),
    "gov-np-scholarship-blind-zscore": ("scores",),
    "gov-np-scouting-4h-advancement": ("scouts",),
    "gov-np-c3-c4-cost-share-alloc": ("c3_pct", "total_cents"),
    "gov-np-comm-foundation-admin-fee": ("funds",),
    "gov-pub-voter-roll-precinct-chk": ("voters",),
    "gov-pub-zoning-far-setback-audit": ("floor_sqft", "lot_sqft", "max_far_pct"),
    "gov-pub-unclaimed-prop-escheat": ("checks", "dormancy_months"),
    "gov-pub-vital-records-fee-batch": ("orders",),
}

ID_RX = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _id_list(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps and all(ID_RX.fullmatch(p) for p in ps) else None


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

    if wf == "gov-np-community-garden-plot-log":
        tb, mh = _tbl(f["plots"], 3), f["min_hrs"]
        if tb is None or type(mh) is not int or mh < 0 or any(r[1].lower() not in ("paid", "due") or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"delinquent_ids": sorted(r[0] for r in tb if r[1].lower() == "due" or int(r[2]) < mh), "plot_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "gov-np-probono-inkind-gaap-val":
        tb = _tbl(f["logs"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"log_count": len(tb), "status": "valid", "task_id": wf, "total_inkind_usd": sum(int(r[1]) * int(r[2]) for r in tb)}
    if wf == "gov-np-summer-camp-med-swim-qa":
        tb = _tbl(f["campers"], 3)
        if tb is None or any(r[1].lower() not in ("ok", "missing") or r[2].lower() not in ("deep", "shallow") for r in tb):
            return _bad_res(wf)
        return {"camper_count": len(tb), "deep_count": sum(1 for r in tb if r[2].lower() == "deep"), "missing_med_ids": sorted(r[0] for r in tb if r[1].lower() == "missing"), "status": "valid", "task_id": wf}
    if wf == "gov-np-thrift-store-pos-batch":
        tb = _tbl(f["batches"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"batch_count": len(tb), "status": "valid", "task_id": wf, "total_cents": sum(int(r[1]) + int(r[2]) for r in tb)}
    if wf == "gov-np-clt-resale-equity-cap":
        bs, ap, sp = f["base_usd"], f["appr_usd"], f["share_pct"]
        if any(type(x) is not int for x in (bs, ap, sp)) or bs <= 0 or ap < 0 or sp < 0 or sp > 100:
            return _bad_res(wf)
        return {"max_resale_usd": bs + (ap * sp) // 100, "status": "valid", "task_id": wf}
    if wf == "gov-np-cowork-desk-member-tie":
        tb = _tbl(f["members"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"member_count": len(tb), "status": "valid", "task_id": wf, "total_usd": sum(int(r[1]) + int(r[2]) for r in tb)}
    if wf == "gov-np-union-dues-checkoff-tie":
        co, ro = _id_list(f["checkoff"]), _id_list(f["roster"])
        if co is None or ro is None:
            return _bad_res(wf)
        cs, rs = set(co), set(ro)
        return {"matched": cs == rs, "missing": sorted(rs - cs), "status": "valid", "task_id": wf, "unmatched": sorted(cs - rs)}
    if wf == "gov-np-union-grievance-step-ics":
        fd, s1, s2 = f["filing_day"], f["step1_days"], f["step2_days"]
        if any(type(x) is not int for x in (fd, s1, s2)) or fd < 0 or s1 <= 0 or s2 <= 0:
            return _bad_res(wf)
        return {"status": "valid", "step1_due": fd + s1, "step2_due": fd + s1 + s2, "task_id": wf}
    if wf == "gov-np-club-election-proxy-cap":
        tb, mx = _tbl(f["ballots"], 2), f["max_proxy"]
        if tb is None or type(mx) is not int or mx < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"ballot_count": len(tb), "capped_ids": sorted(r[0] for r in tb if int(r[1]) > mx), "status": "valid", "task_id": wf}
    if wf == "gov-np-chamber-tier-perks-audit":
        tb = _tbl(f["members"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"member_count": len(tb), "short_ids": sorted(r[0] for r in tb if int(r[1]) < int(r[2])), "status": "valid", "task_id": wf}
    if wf == "gov-np-community-theater-seats":
        tb = _tbl(f["seats"], 2)
        if tb is None:
            return _bad_res(wf)
        sn: set[str] = set()
        cl: set[str] = set()
        for r in tb:
            su = r[1].upper()
            if su in sn:
                cl.add(su)
            sn.add(su)
        return {"collision_seats": sorted(cl), "seat_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "gov-np-street-festival-booth-map":
        tb, mx = _tbl(f["booths"], 2), f["max_amps"]
        if tb is None or type(mx) is not int or mx <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"booth_count": len(tb), "overload_ids": sorted(r[0] for r in tb if int(r[1]) > mx), "status": "valid", "task_id": wf}
    if wf == "gov-np-scholarship-blind-zscore":
        tb = _tbl(f["scores"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        vs = [(r[0], int(r[1])) for r in tb]
        return {"applicant_count": len(tb), "mean_score": sum(v for _, v in vs) // len(vs), "status": "valid", "task_id": wf, "top_id": sorted(vs, key=lambda kv: (-kv[1], kv[0]))[0][0]}
    if wf == "gov-np-scouting-4h-advancement":
        tb = _tbl(f["scouts"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"eligible_ids": sorted(r[0] for r in tb if int(r[1]) >= 21 and int(r[2]) >= 20), "scout_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "gov-np-c3-c4-cost-share-alloc":
        tt, pc = f["total_cents"], f["c3_pct"]
        if type(tt) is not int or type(pc) is not int or tt < 0 or pc < 0 or pc > 100:
            return _bad_res(wf)
        c3 = (tt * pc) // 100
        return {"c3_cents": c3, "c4_cents": tt - c3, "status": "valid", "task_id": wf}
    if wf == "gov-np-comm-foundation-admin-fee":
        tb = _tbl(f["funds"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"fee_cents": sum((int(r[1]) * int(r[2])) // 10000 for r in tb), "fund_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "gov-pub-voter-roll-precinct-chk":
        tb = _tbl(f["voters"], 3)
        if tb is None:
            return _bad_res(wf)
        return {"mismatch_ids": sorted(r[0] for r in tb if r[1].lower() != r[2].lower()), "status": "valid", "task_id": wf, "voter_count": len(tb)}
    if wf == "gov-pub-zoning-far-setback-audit":
        fl, lt, mx = f["floor_sqft"], f["lot_sqft"], f["max_far_pct"]
        if any(type(x) is not int for x in (fl, lt, mx)) or fl < 0 or lt <= 0 or mx <= 0:
            return _bad_res(wf)
        fp = (fl * 100) // lt
        return {"compliant": fp <= mx, "far_pct": fp, "status": "valid", "task_id": wf}
    if wf == "gov-pub-unclaimed-prop-escheat":
        tb, dm = _tbl(f["checks"], 2), f["dormancy_months"]
        if tb is None or type(dm) is not int or dm <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"check_count": len(tb), "escheat_ids": sorted(r[0] for r in tb if int(r[1]) >= dm), "status": "valid", "task_id": wf}
    if wf == "gov-pub-vital-records-fee-batch":
        tb = _tbl(f["orders"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"order_count": len(tb), "status": "valid", "task_id": wf, "total_cents": sum(int(r[1]) * int(r[2]) for r in tb)}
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
        wf, fields = obj.get("workflow"), obj.get("fields")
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
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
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
