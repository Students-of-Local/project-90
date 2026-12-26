#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-15 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Bank CSV transactions to budget categories": "expense-categorize",
    "Monthly spend CSV (dining/grocery/travel/gas) + card table to net value": "fin-pf-card-rewards-wallet-opt",
    "Historical ETF price CSV + lump sum vs 6/12-mo DCA schedule to XIRR": "fin-pf-dca-vs-lump-sum-backtest",
    "Multi-broker 1099-DIV CSV to Sched B ordinary/qualified & Form 1116 FTC": "fin-tax-1099div-qual-ftc-1116",
    "Rental property P&L + land/building split + 27.5yr MACRS to Sched E": "fin-tax-sched-e-rental-macrs",
    "Home purchase, capital improvements, 2-of-5-yr days & depr to Sec 121": "fin-tax-sec121-home-sale-excl",
    "Regulated futures/SPX options 1099-B Sec 1256 P&L to Form 6781 60/40": "fin-tax-sec1256-60-40-6781",
    "Open tax lots + live market prices + wash rules to optimal TLH lot plan": "fin-tax-specid-tlh-lot-select",
    "AGI + tax-exempt munis + 50% SSA-1099 to IRS 0%/50%/85% taxable SS": "fin-tax-ssa1099-provisional-inc",
    "Offsetting equity/option/futures straddle legs to Sec 1092 deferred loss": "fin-tax-straddle-1092-loss-def",
    "W-2 Boxes 1, 3, 5, 12 (D/E/G/W/AA/DD) to pre-tax & FICA wage proof": "fin-tax-w2-box12-wage-tieout",
    "Stock sales + call/put option trades inside 61-day window to wash audit": "fin-tax-wash-sale-option-61d",
    "Trip notes to IRS-ready mileage CSV": "mileage-log-normalize",
    "Paystub text to gross-to-net & YTD verified JSON": "paystub-deduction-verify",
    "Cash fare vs award points + taxes/fees to exact cents-per-point table": "points-cpp-redemption-calc",
    "Current holdings CSV + target allocation % to exact buy/sell trade list": "portfolio-rebalance-trades",
    "Individual tax facts and jurisdiction rules to a complete filing and payment inventory": "us-tax-individual-obligations",
    "Dated home, work, property and income records to a U.S. tax jurisdiction timeline": "us-tax-jurisdiction-timeline",
    "Independent recalculation of every tax line, payment, refund and outstanding balance": "us-tax-liability-line-replay",
    "Resident, part-year and nonresident returns reconciled across taxing authorities": "us-tax-multijurisdiction-allocation",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "expense-categorize": ('merchant', 'amt_usd'),
    "fin-pf-card-rewards-wallet-opt": ('spends', 'rate_pct'),
    "fin-pf-dca-vs-lump-sum-backtest": ('lump_usd', 'months'),
    "fin-tax-1099div-qual-ftc-1116": ('ord_rows', 'qual_usd'),
    "fin-tax-sched-e-rental-macrs": ('bldg_usd', 'rent_usd'),
    "fin-tax-sec121-home-sale-excl": ('gain_usd', 'days_lived'),
    "fin-tax-sec1256-60-40-6781": ('pnl_usd', 'contracts'),
    "fin-tax-specid-tlh-lot-select": ('basis_usd', 'mkt_usd'),
    "fin-tax-ssa1099-provisional-inc": ('agi_usd', 'ssa_usd'),
    "fin-tax-straddle-1092-loss-def": ('loss_usd', 'unr_gain'),
    "fin-tax-w2-box12-wage-tieout": ('box1_usd', 'code_d_usd'),
    "fin-tax-wash-sale-option-61d": ('gap_days', 'loss_usd'),
    "mileage-log-normalize": ('miles', 'purpose'),
    "paystub-deduction-verify": ('gross_usd', 'ded_usd'),
    "points-cpp-redemption-calc": ('cash_cents', 'pts'),
    "portfolio-rebalance-trades": ('asset', 'cur_tgt'),
    "us-tax-individual-obligations": ('filing', 'states'),
    "us-tax-jurisdiction-timeline": ('res_days', 'work_days'),
    "us-tax-liability-line-replay": ('tax_usd', 'paid_usd'),
    "us-tax-multijurisdiction-allocation": ('inc_usd', 'alloc_pct'),
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "expense-categorize":
        mc, am = data["merchant"], data["amt_usd"]
        if not _str_ok(mc) or type(am) is not int or am < 1: return _fail_rec(slug)
        low = mc.strip().lower()
        c = "dining" if "cafe" in low else ("travel" if "air" in low else "general")
        return {"task_id": slug, "status": "valid", "category": c, "amt_usd": am}
    if slug == "fin-pf-card-rewards-wallet-opt":
        sp, rp = _num_pipe(data["spends"]), data["rate_pct"]
        if not sp or type(rp) is not int or rp < 0 or any(v < 0 for v in sp): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "reward_usd": (sum(sp) * rp) // 100, "cat_cnt": len(sp)}
    if slug == "fin-pf-dca-vs-lump-sum-backtest":
        lu, mo = data["lump_usd"], data["months"]
        if type(lu) is not int or type(mo) is not int or lu < 1 or mo not in {6, 12}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "tranche_usd": lu // mo, "months": mo}
    if slug == "fin-tax-1099div-qual-ftc-1116":
        rs, ql = _num_pipe(data["ord_rows"]), data["qual_usd"]
        if not rs or type(ql) is not int or ql < 0 or ql > sum(rs): return _fail_rec(slug)
        tot = sum(rs)
        return {"task_id": slug, "status": "valid", "non_qual": tot - ql, "sched_b": tot > 1500}
    if slug == "fin-tax-sched-e-rental-macrs":
        bl, rt = data["bldg_usd"], data["rent_usd"]
        if type(bl) is not int or type(rt) is not int or bl < 1 or rt < 0: return _fail_rec(slug)
        d = (bl * 10) // 275
        return {"task_id": slug, "status": "valid", "depr_yr": d, "net_usd": rt - d}
    if slug == "fin-tax-sec121-home-sale-excl":
        gn, dl = data["gain_usd"], data["days_lived"]
        if type(gn) is not int or type(dl) is not int or gn < 0 or dl < 0: return _fail_rec(slug)
        ok = dl >= 730
        return {"task_id": slug, "status": "valid", "qualifies": ok, "taxable_gain": 0 if (ok and gn <= 250000) else gn}
    if slug == "fin-tax-sec1256-60-40-6781":
        pn, ct = data["pnl_usd"], data["contracts"]
        if type(pn) is not int or type(ct) is not int or ct < 1: return _fail_rec(slug)
        l = (pn * 60) // 100
        return {"task_id": slug, "status": "valid", "lt_60": l, "st_40": pn - l}
    if slug == "fin-tax-specid-tlh-lot-select":
        bs, mk = data["basis_usd"], data["mkt_usd"]
        if type(bs) is not int or type(mk) is not int or bs < 0 or mk < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "unreal_pnl": mk - bs, "harvest": mk < bs}
    if slug == "fin-tax-ssa1099-provisional-inc":
        ag, ss = data["agi_usd"], data["ssa_usd"]
        if type(ag) is not int or type(ss) is not int or ag < 0 or ss < 0: return _fail_rec(slug)
        p = ag + (ss // 2)
        tr = 85 if p > 34000 else (50 if p > 25000 else 0)
        return {"task_id": slug, "status": "valid", "prov_inc": p, "tax_pct": tr}
    if slug == "fin-tax-straddle-1092-loss-def":
        ls, ug = data["loss_usd"], data["unr_gain"]
        if type(ls) is not int or type(ug) is not int or ls < 0 or ug < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "deferred_loss": ls if ls < ug else ug}
    if slug == "fin-tax-w2-box12-wage-tieout":
        b1, cd = data["box1_usd"], data["code_d_usd"]
        if type(b1) is not int or type(cd) is not int or b1 < 0 or cd < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "fica_base": b1 + cd}
    if slug == "fin-tax-wash-sale-option-61d":
        gd, ls = data["gap_days"], data["loss_usd"]
        if type(gd) is not int or type(ls) is not int or gd < 0 or ls < 0: return _fail_rec(slug)
        w = gd <= 30
        return {"task_id": slug, "status": "valid", "is_wash": w, "disallowed": ls if w else 0}
    if slug == "mileage-log-normalize":
        mi, pu = data["miles"], data["purpose"]
        if type(mi) is not int or mi < 1 or pu not in {"business", "medical", "charity"}: return _fail_rec(slug)
        r = 67 if pu == "business" else (21 if pu == "medical" else 14)
        return {"task_id": slug, "status": "valid", "ded_cents": mi * r, "purpose": pu}
    if slug == "paystub-deduction-verify":
        gr, de = data["gross_usd"], data["ded_usd"]
        if type(gr) is not int or type(de) is not int or gr < 1 or de < 0 or de > gr: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "net_usd": gr - de}
    if slug == "points-cpp-redemption-calc":
        cc, pt = data["cash_cents"], data["pts"]
        if type(cc) is not int or type(pt) is not int or cc < 0 or pt < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cpp_milli": (cc * 1000) // pt}
    if slug == "portfolio-rebalance-trades":
        ast, ct = data["asset"], _num_pipe(data["cur_tgt"])
        if not _str_ok(ast) or not ct or len(ct) != 2: return _fail_rec(slug)
        cp, tp = ct[0], ct[1]
        if cp < 0 or cp > 100 or tp < 0 or tp > 100: return _fail_rec(slug)
        act = "buy" if tp > cp else ("sell" if tp < cp else "hold")
        return {"task_id": slug, "status": "valid", "asset": ast.strip().upper(), "drift_pct": tp - cp, "action": act}
    if slug == "us-tax-individual-obligations":
        fl, st = data["filing"], _tok_pipe(data["states"])
        if fl not in {"single", "mfj", "hoh"} or not st: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "filing": fl, "state_cnt": len(st)}
    if slug == "us-tax-jurisdiction-timeline":
        rd, wd = data["res_days"], data["work_days"]
        if type(rd) is not int or type(wd) is not int or rd < 0 or wd < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "statutory_res": rd >= 183, "work_days": wd}
    if slug == "us-tax-liability-line-replay":
        tx, pd = data["tax_usd"], data["paid_usd"]
        if type(tx) is not int or type(pd) is not int or tx < 0 or pd < 0: return _fail_rec(slug)
        df = tx - pd
        return {"task_id": slug, "status": "valid", "balance_usd": df, "refund": df < 0}
    if slug == "us-tax-multijurisdiction-allocation":
        ic, ap = data["inc_usd"], data["alloc_pct"]
        if type(ic) is not int or type(ap) is not int or ic < 0 or ap < 0 or ap > 100: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "alloc_usd": (ic * ap) // 100}
    return _fail_rec(slug)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Strip any inner backslash quotes (write \"abc-xyz\" NOT \"\\\"abc-xyz\\\"\"), do NOT wrap in [...], keep exact spelling, emit bare ints without quotes and true/false as booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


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
