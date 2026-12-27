#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-15 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_exp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mc, am = f["merchant"], f["amt_usd"]
    if not _ok_text(mc) or type(am) is not int or am <= 0: return _inv(wf)
    m = mc.strip().lower()
    cat = "dining" if "cafe" in m else ("travel" if "air" in m else "general")
    return {"task_id": wf, "status": "valid", "category": cat, "amt_usd": am}

def _r_card(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, rp = _pints(f["spends"]), f["rate_pct"]
    if not sp or type(rp) is not int or rp < 0 or any(x < 0 for x in sp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "reward_usd": (sum(sp) * rp) // 100, "cat_cnt": len(sp)}

def _r_dca(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lu, mo = f["lump_usd"], f["months"]
    if type(lu) is not int or type(mo) is not int or lu <= 0 or mo not in (6, 12): return _inv(wf)
    return {"task_id": wf, "status": "valid", "tranche_usd": lu // mo, "months": mo}

def _r_div(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows, ql = _pints(f["ord_rows"]), f["qual_usd"]
    if not rows or type(ql) is not int or ql < 0 or ql > sum(rows): return _inv(wf)
    od = sum(rows)
    return {"task_id": wf, "status": "valid", "non_qual": od - ql, "sched_b": od > 1500}

def _r_sche(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bl, rt = f["bldg_usd"], f["rent_usd"]
    if type(bl) is not int or type(rt) is not int or bl <= 0 or rt < 0: return _inv(wf)
    depr = (bl * 10) // 275
    return {"task_id": wf, "status": "valid", "depr_yr": depr, "net_usd": rt - depr}

def _r_121(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gn, dl = f["gain_usd"], f["days_lived"]
    if type(gn) is not int or type(dl) is not int or gn < 0 or dl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "qualifies": dl >= 730, "taxable_gain": 0 if dl >= 730 and gn <= 250000 else gn}

def _r_1256(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pn, ct = f["pnl_usd"], f["contracts"]
    if type(pn) is not int or type(ct) is not int or ct <= 0: return _inv(wf)
    lt = (pn * 60) // 100
    return {"task_id": wf, "status": "valid", "lt_60": lt, "st_40": pn - lt}

def _r_tlh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, mk = f["basis_usd"], f["mkt_usd"]
    if type(bs) is not int or type(mk) is not int or bs < 0 or mk < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unreal_pnl": mk - bs, "harvest": mk < bs}

def _r_ssa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, ss = f["agi_usd"], f["ssa_usd"]
    if type(ag) is not int or type(ss) is not int or ag < 0 or ss < 0: return _inv(wf)
    prov = ag + (ss // 2)
    tier = 85 if prov > 34000 else (50 if prov > 25000 else 0)
    return {"task_id": wf, "status": "valid", "prov_inc": prov, "tax_pct": tier}

def _r_1092(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls, ug = f["loss_usd"], f["unr_gain"]
    if type(ls) is not int or type(ug) is not int or ls < 0 or ug < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "deferred_loss": min(ls, ug)}

def _r_w2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b1, cd = f["box1_usd"], f["code_d_usd"]
    if type(b1) is not int or type(cd) is not int or b1 < 0 or cd < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fica_base": b1 + cd}

def _r_wash(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gd, ls = f["gap_days"], f["loss_usd"]
    if type(gd) is not int or type(ls) is not int or gd < 0 or ls < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "is_wash": gd <= 30, "disallowed": ls if gd <= 30 else 0}

def _r_mil(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mi, pu = f["miles"], f["purpose"]
    if type(mi) is not int or mi <= 0 or pu not in ("business", "medical", "charity"): return _inv(wf)
    rate = {"business": 67, "medical": 21, "charity": 14}[pu]
    return {"task_id": wf, "status": "valid", "ded_cents": mi * rate, "purpose": pu}

def _r_pay(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, de = f["gross_usd"], f["ded_usd"]
    if type(gr) is not int or type(de) is not int or gr <= 0 or de < 0 or de > gr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_usd": gr - de}

def _r_cpp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc, pt = f["cash_cents"], f["pts"]
    if type(cc) is not int or type(pt) is not int or cc < 0 or pt <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cpp_milli": (cc * 1000) // pt}

def _r_reb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ast, ct = f["asset"], _pints(f["cur_tgt"])
    if not _ok_text(ast) or not ct or len(ct) != 2: return _inv(wf)
    cp, tp = ct
    if not (0 <= cp <= 100) or not (0 <= tp <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "asset": ast.strip().upper(), "drift_pct": tp - cp, "action": "buy" if tp > cp else ("sell" if tp < cp else "hold")}

def _r_obl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, st = f["filing"], _plist(f["states"])
    if fl not in ("single", "mfj", "hoh") or not st: return _inv(wf)
    return {"task_id": wf, "status": "valid", "filing": fl, "state_cnt": len(st)}

def _r_jur(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rd, wd = f["res_days"], f["work_days"]
    if type(rd) is not int or type(wd) is not int or rd < 0 or wd < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "statutory_res": rd >= 183, "work_days": wd}

def _r_liab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tx, pd = f["tax_usd"], f["paid_usd"]
    if type(tx) is not int or type(pd) is not int or tx < 0 or pd < 0: return _inv(wf)
    diff = tx - pd
    return {"task_id": wf, "status": "valid", "balance_usd": diff, "refund": diff < 0}

def _r_mj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, ap = f["inc_usd"], f["alloc_pct"]
    if type(ic) is not int or type(ap) is not int or ic < 0 or not (0 <= ap <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "alloc_usd": (ic * ap) // 100}

HANDLERS = {
    "expense-categorize": _r_exp,
    "fin-pf-card-rewards-wallet-opt": _r_card,
    "fin-pf-dca-vs-lump-sum-backtest": _r_dca,
    "fin-tax-1099div-qual-ftc-1116": _r_div,
    "fin-tax-sched-e-rental-macrs": _r_sche,
    "fin-tax-sec121-home-sale-excl": _r_121,
    "fin-tax-sec1256-60-40-6781": _r_1256,
    "fin-tax-specid-tlh-lot-select": _r_tlh,
    "fin-tax-ssa1099-provisional-inc": _r_ssa,
    "fin-tax-straddle-1092-loss-def": _r_1092,
    "fin-tax-w2-box12-wage-tieout": _r_w2,
    "fin-tax-wash-sale-option-61d": _r_wash,
    "mileage-log-normalize": _r_mil,
    "paystub-deduction-verify": _r_pay,
    "points-cpp-redemption-calc": _r_cpp,
    "portfolio-rebalance-trades": _r_reb,
    "us-tax-individual-obligations": _r_obl,
    "us-tax-jurisdiction-timeline": _r_jur,
    "us-tax-liability-line-replay": _r_liab,
    "us-tax-multijurisdiction-allocation": _r_mj,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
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
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
