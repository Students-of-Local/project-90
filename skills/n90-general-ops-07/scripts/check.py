#!/usr/bin/env python3
"""Independent clean-room verifier for n90-general-ops-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "Read blueprints, wiring diagrams, schematic drawings": "onet-21978-read-blueprints-wiring-diagrams-schematic",
    "Create or interpret engineering drawings, schematic diagrams, formulas": "onet-22028-create-interpret-engineering-drawings-schematic",
    "Read blueprints, schematics, diagrams, or technical orders": "onet-22099-read-blueprints-schematics-diagrams-technical",
    "Evaluate technical specifications and economic factors relating to process or product design objectives": "onet-9005-evaluate-technical-specifications-economic-factors",
    "Perform managerial functions, such as preparing proposals and budgets, analyzing labor costs, and writing reports": "onet-9007-perform-managerial-functions-preparing-proposals",
    "Review new product plans, and make recommendations for material selection": "onet-9010-review-new-product-plans-make",
    "Evaluate data and provide recommendations regarding the feasibility of municipal projects": "onet-9113-evaluate-data-provide-recommendations-regarding",
    "Review applications for site plans and permits and recommend approval, denial, modification": "onet-9118-review-applications-site-plans-permits",
    "Evaluate research data in terms of its impact on issues such as soil and water conservation": "onet-9119-evaluate-research-data-terms-its",
    "Compile and evaluate hydrologic information to prepare navigational charts and maps and": "onet-9122-compile-evaluate-hydrologic-prepare-navigational",
    "Mail-merge template + recipient CSV to missing-column & blank-cell audit": "mail-merge-csv-qa",
    "Mixed Excel serials (45678), US/EU dates CSV to strict ISO-8601 CSV": "excel-date-serial-fix",
    "Mixed currency CSV ($1,234.50 / (45.00) / 1.234,50 EUR) to integer cents": "csv-currency-symbol-norm",
    "Two CSV sheets + join key to orphan-key & duplicate-lookup QA report": "spreadsheet-vlookup-audit",
    "Google Forms / Typeform CSV exports to latest-submission-per-email CSV": "form-response-dedupe",
    "Hybrid desk requests + floor capacity to collision-free desk plan CSV": "office-hotdesk-booking",
    "Vendor SaaS seats & renewal CSV to monthly cash-outflow & seat audit": "recurring-billing-calendar",
    "Workshop/CEU attendance CSV to credit-hour certificate eligibility list": "sign-in-sheet-tally",
    "Full-name column CSV to prefix, first, middle, last & suffix columns": "name-split-normalize",
    "US mailing address CSV to USPS Pub 28 uppercase abbreviation format": "usps-address-standardize"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "onet-21978-read-blueprints-wiring-diagrams-schematic": ("sheets",),
    "onet-22028-create-interpret-engineering-drawings-schematic": ("dims", "tol"),
    "onet-22099-read-blueprints-schematics-diagrams-technical": ("orders",),
    "onet-9005-evaluate-technical-specifications-economic-factors": ("benefit_usd", "cost_usd"),
    "onet-9007-perform-managerial-functions-preparing-proposals": ("items",),
    "onet-9010-review-new-product-plans-make": ("materials",),
    "onet-9113-evaluate-data-provide-recommendations-regarding": ("projects",),
    "onet-9118-review-applications-site-plans-permits": ("apps",),
    "onet-9119-evaluate-research-data-terms-its": ("max_ppm", "samples"),
    "onet-9122-compile-evaluate-hydrologic-prepare-navigational": ("stations",),
    "mail-merge-csv-qa": ("present_cols", "required_cols"),
    "excel-date-serial-fix": ("serials",),
    "csv-currency-symbol-norm": ("amounts",),
    "spreadsheet-vlookup-audit": ("left_keys", "right_keys"),
    "form-response-dedupe": ("subs",),
    "office-hotdesk-booking": ("booked", "capacity"),
    "recurring-billing-calendar": ("subs",),
    "sign-in-sheet-tally": ("attendees", "min_hrs"),
    "name-split-normalize": ("names",),
    "usps-address-standardize": ("addrs",),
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

    if wf == "onet-21978-read-blueprints-wiring-diagrams-schematic":
        tb = _tbl(f["sheets"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "missing") for r in tb):
            return _bad_res(wf)
        return {"missing_ids": sorted(r[0] for r in tb if r[1].lower() == "missing"), "sheet_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-22028-create-interpret-engineering-drawings-schematic":
        tb, tl = _tbl(f["dims"], 3), f["tol"]
        if tb is None or type(tl) is not int or tl < 0 or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"dim_count": len(tb), "out_of_tol_ids": sorted(r[0] for r in tb if abs(int(r[2]) - int(r[1])) > tl), "status": "valid", "task_id": wf}
    if wf == "onet-22099-read-blueprints-schematics-diagrams-technical":
        tb = _tbl(f["orders"], 3)
        if tb is None:
            return _bad_res(wf)
        return {"order_count": len(tb), "stale_ids": sorted(r[0] for r in tb if r[1].lower() != r[2].lower()), "status": "valid", "task_id": wf}
    if wf == "onet-9005-evaluate-technical-specifications-economic-factors":
        bn, cs = f["benefit_usd"], f["cost_usd"]
        if type(bn) is not int or bn < 0 or type(cs) is not int or cs < 0:
            return _bad_res(wf)
        return {"net_usd": bn - cs, "status": "valid", "task_id": wf, "viable": bn > cs}
    if wf == "onet-9007-perform-managerial-functions-preparing-proposals":
        tb = _tbl(f["items"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"item_count": len(tb), "status": "valid", "task_id": wf, "total_labor_usd": sum(int(r[1]) * int(r[2]) for r in tb)}
    if wf == "onet-9010-review-new-product-plans-make":
        tb = _tbl(f["materials"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or r[2].lower() not in ("pass", "fail") for r in tb):
            return _bad_res(wf)
        return {"approved_ids": sorted(r[0] for r in tb if r[2].lower() == "pass"), "material_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-9113-evaluate-data-provide-recommendations-regarding":
        tb = _tbl(f["projects"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"over_budget_ids": sorted(r[0] for r in tb if int(r[1]) > int(r[2])), "project_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-9118-review-applications-site-plans-permits":
        tb = _tbl(f["apps"], 2)
        if tb is None or any(r[1].lower() not in ("approve", "deny", "modify") for r in tb):
            return _bad_res(wf)
        return {"app_count": len(tb), "approved_count": sum(1 for r in tb if r[1].lower() == "approve"), "denied_count": sum(1 for r in tb if r[1].lower() == "deny"), "status": "valid", "task_id": wf}
    if wf == "onet-9119-evaluate-research-data-terms-its":
        tb, mx = _tbl(f["samples"], 2), f["max_ppm"]
        if tb is None or type(mx) is not int or mx < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"exceed_ids": sorted(r[0] for r in tb if int(r[1]) > mx), "sample_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "onet-9122-compile-evaluate-hydrologic-prepare-navigational":
        tb = _tbl(f["stations"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"min_depth_cm": min(int(r[1]) for r in tb), "station_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "mail-merge-csv-qa":
        rq, pr = _id_list(f["required_cols"]), _id_list(f["present_cols"])
        if rq is None or pr is None:
            return _bad_res(wf)
        ms2 = sorted(set(rq) - set(pr))
        return {"missing_cols": ms2, "status": "valid", "task_id": wf, "valid": not ms2}
    if wf == "excel-date-serial-fix":
        tb = _tbl(f["serials"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"max_serial": max(int(r[1]) for r in tb), "row_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "csv-currency-symbol-norm":
        tb = _tbl(f["amounts"], 2)
        if tb is None or any(not IN_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"amount_count": len(tb), "status": "valid", "task_id": wf, "total_cents": sum(int(r[1]) for r in tb)}
    if wf == "spreadsheet-vlookup-audit":
        lk, rk = _id_list(f["left_keys"]), _id_list(f["right_keys"])
        if lk is None or rk is None:
            return _bad_res(wf)
        op = sorted(set(lk) - set(rk))
        return {"matched": not op, "orphan_keys": op, "status": "valid", "task_id": wf}
    if wf == "form-response-dedupe":
        tb = _tbl(f["subs"], 2)
        if tb is None or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        un = {r[0] for r in tb}
        return {"dup_count": len(tb) - len(un), "status": "valid", "task_id": wf, "unique_count": len(un)}
    if wf == "office-hotdesk-booking":
        bk, cp = f["booked"], f["capacity"]
        if type(bk) is not int or bk < 0 or type(cp) is not int or cp <= 0:
            return _bad_res(wf)
        return {"available": max(0, cp - bk), "overbooked": bk > cp, "status": "valid", "task_id": wf}
    if wf == "recurring-billing-calendar":
        tb = _tbl(f["subs"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"monthly_usd": sum(int(r[1]) * int(r[2]) for r in tb), "status": "valid", "sub_count": len(tb), "task_id": wf}
    if wf == "sign-in-sheet-tally":
        tb, mh = _tbl(f["attendees"], 2), f["min_hrs"]
        if tb is None or type(mh) is not int or mh < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"attendee_count": len(tb), "eligible_ids": sorted(r[0] for r in tb if int(r[1]) >= mh), "status": "valid", "task_id": wf}
    if wf == "name-split-normalize":
        tb = _tbl(f["names"], 2)
        if tb is None or any(r[1].lower() not in ("ok", "missing_last") for r in tb):
            return _bad_res(wf)
        return {"bad_ids": sorted(r[0] for r in tb if r[1].lower() != "ok"), "name_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "usps-address-standardize":
        tb = _tbl(f["addrs"], 2)
        if tb is None or any(r[1].lower() not in ("std", "raw") for r in tb):
            return _bad_res(wf)
        return {"addr_count": len(tb), "nonstd_ids": sorted(r[0] for r in tb if r[1].lower() != "std"), "status": "valid", "task_id": wf}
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
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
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
