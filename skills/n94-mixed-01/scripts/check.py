#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mixed-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Period manual journal entries CSV to weekend, round-$ & Benford flags": "fin-gl-manual-je-anomaly-audit",
    "Union pension withdrawal installment stream + IBR to discounted liab JE": "fin-gl-multiemployer-withdrawal",
    "Budgeted vs actual factory OH & machine hours to under/over-applied split": "fin-gl-overhead-absorption-true",
    "Prior RE + net income - dividends + prior-period adj to ending RE proof": "fin-gl-retained-earnings-roll",
    "Prior month-end auto-reversing accruals vs current JEs to orphan/dup flags": "fin-gl-reversing-accrual-audit",
    "RSU grant tranches + termination dates to cumulative forfeiture true-up JE": "fin-gl-rsu-forfeiture-trueup",
    "Asset NBV, sale proceeds, FV & lease PV to ASC 842 sale-leaseback gain JE": "fin-gl-sale-leaseback-asc842",
    "Stock option grants + graded/cliff vesting to ASC 718 period SBC expense": "fin-gl-sbc-black-scholes-asc718",
    "Domestic vs foreign R&D spend to IRC Sec 174 5-yr/15-yr mid-year amort": "fin-gl-sec174-rd-cap-amort",
    "Operating segment rev, profit & assets to ASC 280 10% & 75% test table": "fin-gl-segment-asc280-10pct",
    "XLIFF / GNU gettext .po file to plural-form & format-specifier audit": "xliff-gettext-po-lint",
    "Immunohematology 11-cell antibody panel reaction matrix rule-out solver": "med-lab-bloodbank-antibody-panel-grid",
    "ABG/VBG analyzer log pH/pCO2/HCO3 Henderson-Hasselbalch consistency check": "med-lab-bloodgas-quality-bounds",
    "Biosafety cabinet (BSC), chemical fume hood & eyewash log compliance": "med-lab-bsc-hood-cert-compliance",
    "CAP accreditation lab self-inspection checklist items to deficiency tracker": "med-lab-cap-checklist-deficiency-log",
    "Centrifuge rotor radius (mm) + protocol RCF (x g) to exact RPM table": "med-lab-centrifuge-rpm-to-rcf-calc",
    "Study effect-size + SE CSV to fixed/random-effects inverse-variance pool": "med-meta-analysis-forest-weight-calc",
    "Dual-reviewer systematic review screening CSV to deduplication & kappa": "med-prisma-citation-dedup-kappa",
    "Time-to-event study CSV (index, event, censor, loss-to-followup dates)": "med-survival-km-followup-day-math",
    "Double-blind study IWRS emergency unblinding audit log & justification check": "med-trial-blinding-code-break-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "fin-gl-manual-je-anomaly-audit": ('amts', 'is_weekend', 'sod_break'),
    "fin-gl-multiemployer-withdrawal": ('pmt', 'years', 'ibr_bps'),
    "fin-gl-overhead-absorption-true": ('applied', 'actual'),
    "fin-gl-retained-earnings-roll": ('prior_re', 'net_inc', 'div', 'adj'),
    "fin-gl-reversing-accrual-audit": ('accruals', 'reversals'),
    "fin-gl-rsu-forfeiture-trueup": ('booked', 'earned'),
    "fin-gl-sale-leaseback-asc842": ('proceeds', 'nbv', 'fv'),
    "fin-gl-sbc-black-scholes-asc718": ('grant_fv', 'months_n'),
    "fin-gl-sec174-rd-cap-amort": ('us_rd', 'nonus_rd'),
    "fin-gl-segment-asc280-10pct": ('seg_revs', 'total_rev'),
    "xliff-gettext-po-lint": ('src_fmt', 'dst_fmt', 'nplurals'),
    "med-lab-bloodbank-antibody-panel-grid": ('cells', 'rxn'),
    "med-lab-bloodgas-quality-bounds": ('ph_x100', 'pco2', 'hco3'),
    "med-lab-bsc-hood-cert-compliance": ('unit_id', 'fpm', 'cert_days', 'flush_ok'),
    "med-lab-cap-checklist-deficiency-log": ('item_codes', 'open_n', 'has_capa'),
    "med-lab-centrifuge-rpm-to-rcf-calc": ('rpm', 'max_rpm'),
    "med-meta-analysis-forest-weight-calc": ('q_x10', 'df'),
    "med-prisma-citation-dedup-kappa": ('agree_n', 'total_n'),
    "med-survival-km-followup-day-math": ('index_d', 'end_d', 'is_event'),
    "med-trial-blinding-code-break-audit": ('has_reason', 'notify_hr'),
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
    return len(seg) > 0 and len(seg) <= 18 and all("0" <= c <= "9" for c in seg)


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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "fin-gl-manual-je-anomaly-audit":
        am, wk, sb = _num_pipe(f["amts"]), f["is_weekend"], f["sod_break"]
        if not am or any(v <= 0 for v in am) or type(wk) is not bool or type(sb) is not bool:
            return _fail_rec(wf)
        rk = any((v % 1000) == 0 for v in am)
        return {"task_id": wf, "status": "valid", "flagged": wk or sb or rk, "round_k": rk}
    if wf == "fin-gl-multiemployer-withdrawal":
        pm, yr, ib = f["pmt"], f["years"], f["ibr_bps"]
        if any(type(v) is not int or v <= 0 for v in (pm, yr, ib)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "nom_total": pm * yr, "ibr_bps": ib}
    if wf == "fin-gl-overhead-absorption-true":
        ap, ac = f["applied"], f["actual"]
        if type(ap) is not int or type(ac) is not int or ap < 0 or ac < 0:
            return _fail_rec(wf)
        df = ap - ac
        return {"task_id": wf, "status": "valid", "var_amt": df, "status_oh": "over" if df > 0 else ("under" if df < 0 else "exact")}
    if wf == "fin-gl-retained-earnings-roll":
        pr, ni, dv, ad = f["prior_re"], f["net_inc"], f["div"], f["adj"]
        if any(type(v) is not int for v in (pr, ni, dv, ad)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ending_re": pr + ni - dv + ad}
    if wf == "fin-gl-reversing-accrual-audit":
        ac, rv = _tok_pipe(f["accruals"]), _tok_pipe(f["reversals"])
        if not ac or rv is None:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphan_n": len(set(ac) - set(rv)), "dup_n": len(rv) - len(set(rv))}
    if wf == "fin-gl-rsu-forfeiture-trueup":
        bk, ea = f["booked"], f["earned"]
        if type(bk) is not int or type(ea) is not int or bk < 0 or ea < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "trueup_je": ea - bk}
    if wf == "fin-gl-sale-leaseback-asc842":
        pr, nb, fv = f["proceeds"], f["nbv"], f["fv"]
        if any(type(v) is not int or v < 0 for v in (pr, nb, fv)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "gain_amt": pr - nb, "off_market": pr != fv}
    if wf == "fin-gl-sbc-black-scholes-asc718":
        gv, mn = f["grant_fv"], f["months_n"]
        if type(gv) is not int or type(mn) is not int or gv < 0 or mn <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "monthly_sbc": gv // mn}
    if wf == "fin-gl-sec174-rd-cap-amort":
        us, nu = f["us_rd"], f["nonus_rd"]
        if type(us) is not int or type(nu) is not int or us < 0 or nu < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "yr1_amort": (us // 10) + (nu // 30)}
    if wf == "fin-gl-segment-asc280-10pct":
        sr, tr = _num_pipe(f["seg_revs"]), f["total_rev"]
        if not sr or any(v < 0 for v in sr) or type(tr) is not int or tr <= 0:
            return _fail_rec(wf)
        rn = sum(1 for v in sr if (v * 10) >= tr)
        return {"task_id": wf, "status": "valid", "reportable_n": rn, "seg_n": len(sr)}
    if wf == "xliff-gettext-po-lint":
        sf, df, np = _tok_pipe(f["src_fmt"]), _tok_pipe(f["dst_fmt"]), f["nplurals"]
        if not sf or df is None or type(np) is not int or np <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "fmt_ok": sorted(sf) == sorted(df), "nplurals": np}
    if wf == "med-lab-bloodbank-antibody-panel-grid":
        cs, rx = _tok_pipe(f["cells"]), _num_pipe(f["rxn"])
        if not cs or not rx or len(cs) != len(rx):
            return _fail_rec(wf)
        z = sum(1 for v in rx if v == 0)
        return {"task_id": wf, "status": "valid", "ruled_out_n": z, "pos_n": len(rx) - z}
    if wf == "med-lab-bloodgas-quality-bounds":
        ph, pc, hc = f["ph_x100"], f["pco2"], f["hco3"]
        if any(type(v) is not int or v <= 0 for v in (ph, pc, hc)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "acidemic": ph < 735, "alkalemic": ph > 745}
    if wf == "med-lab-bsc-hood-cert-compliance":
        uid, fp, cd, fl = f["unit_id"], f["fpm"], f["cert_days"], f["flush_ok"]
        if not _str_ok(uid) or type(fp) is not int or type(cd) is not int or fp < 0 or cd < 0 or type(fl) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unit_id": uid.strip(), "bsc_ok": (80 <= fp <= 120) and cd <= 365 and fl}
    if wf == "med-lab-cap-checklist-deficiency-log":
        ic, op, hc = _tok_pipe(f["item_codes"]), f["open_n"], f["has_capa"]
        if not ic or type(op) is not int or op < 0 or op > len(ic) or type(hc) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "items_n": len(ic), "cap_ok": op == 0 or hc}
    if wf == "med-lab-centrifuge-rpm-to-rcf-calc":
        r, mr = f["rpm"], f["max_rpm"]
        if type(r) is not int or type(mr) is not int or r < 0 or mr <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_speed": r <= mr}
    if wf == "med-meta-analysis-forest-weight-calc":
        qx, df = f["q_x10"], f["df"]
        if type(qx) is not int or type(df) is not int or qx < 0 or df <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "i2_pct": max(0, ((qx - df * 10) * 100) // qx) if qx > 0 else 0}
    if wf == "med-prisma-citation-dedup-kappa":
        ag, tt = f["agree_n"], f["total_n"]
        if type(ag) is not int or type(tt) is not int or ag < 0 or tt <= 0 or ag > tt:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "agree_pct": (ag * 100) // tt}
    if wf == "med-survival-km-followup-day-math":
        ix, ed, ev = f["index_d"], f["end_d"], f["is_event"]
        if type(ix) is not int or type(ed) is not int or type(ev) is not bool:
            return _fail_rec(wf)
        fu = ed - ix
        return {"task_id": wf, "status": "valid", "followup_d": fu, "event_flag": int(ev), "neg_flag": fu < 0}
    if wf == "med-trial-blinding-code-break-audit":
        hr, nh = f["has_reason"], f["notify_hr"]
        if type(hr) is not bool or type(nh) is not int or nh < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "audit_ok": hr and nh <= 24}
    return _fail_rec(wf)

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
            elif _ascii_int(rv, signed=True) and len(rv.lstrip("-")) <= 18:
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


def _reject_dup_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, val in pairs:
        if key in seen:
            raise ValueError(f"duplicate key: {key}")
        seen[key] = val
    return seen


def _reject_const(tok: str) -> Any:
    raise ValueError(f"invalid constant: {tok}")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw, object_pairs_hook=_reject_dup_keys, parse_constant=_reject_const)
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
            return ["FIX: workflow must match the memo Subject row."]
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
        if not bullets and fields:
            return ["FIX: the memo has ZERO bullet lines below the Subject; emit empty fields {}."]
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
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if not bullets:
                return ["FIX: the memo has ZERO bullet lines below the Subject; emit empty fields {}."]
            if obj.get("status") != exp_s.get("status"):
                return ["FIX: emit ONLY the explicit bullet keys present in the memo (do not invent absent keys or add extra keys)."]
            if exp_s.get("status") == "needs_more_data":
                return ["FIX: missing keys list mismatch; emit only the explicit bullet keys present in the memo."]
            return ["FIX: computed output mismatch; check formulas, types, and exact verbatim bullet values."]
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
