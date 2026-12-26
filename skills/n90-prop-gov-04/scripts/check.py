#!/usr/bin/env python3
"""Independent clean-room verifier for n90-prop-gov-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Nonprofit advertising/rental income & direct costs to Form 990-T UBIT >$1k tax": "gov-np-ubit-990t-silo-calc",
    "Multi-state corporate registrations & registered-agent CSV to renewal deadline": "gov-np-sos-annual-report-log",
    "Charity raffle/bingo ticket sales & prize payout CSV to state permit report": "gov-np-charitable-raffle-gaming",
    "Endowment fund market-value 12-quarter CSV to UPMIFA spending draw & underwater": "gov-np-upmifa-endowment-spend",
    "Nonprofit revenue, state registration & federal grant CSV to CPA audit trigger": "gov-np-state-audit-750k-gate",
    "Gala/dinner gift CSV (>=$75 threshold) to IRS Sec 6115 quid-pro-quo disclosures": "gov-np-quid-pro-quo-75-letter",
    "Donated shares ticker, transfer date, high/low quote & sale CSV to gift-value": "gov-np-stock-gift-mean-price",
    "Charitable Gift Annuity (CGA) donor DOB(s) + principal to ACGA rate & deduction": "gov-np-cga-acga-payout-rate-chk",
    "Silent/live charity auction item FMV & winning-bid CSV to bidder checkout tie": "gov-np-charity-auction-fmv-tie",
    "Text-to-give & QR campaign logs vs merchant settlement CSV to attribution tie": "gov-np-texttogive-utm-deposit",
    "Church usher, lector, A/V & nursery availability CSV to conflict-free .ics": "gov-np-sunday-ministry-rotation",
    "Pastor/clergy housing allowance designation + receipts + FRV to IRC 107 limit": "gov-np-clergy-housing-sec107-cap",
    "Ordained minister payroll register to dual-status W-2 Box 1/3/5 & SECA audit": "gov-np-clergy-seca-w2-box-check",
    "Children's ministry / CCD enrollment CSV + room capacities to teacher-ratio QA": "gov-np-sunday-school-fire-ratio",
    "Worship service song-usage logs CSV to CCLI / OneLicense streaming report": "gov-np-ccli-onelicense-song-log",
    "Small-group signups + host living-room caps & childcare flags to placement CSV": "gov-np-smallgroup-host-placement",
    "Church/civic cemetery plot sales CSV to perpetual-care trust % & deed log": "gov-np-cemetery-plot-perpetual",
    "VBS / youth camp registrations CSV to allergy alerts, crew splits & shirt BOM": "gov-np-vbs-camper-allergy-tshirt",
    "Nightly shelter bed check-in, intake-ban & motel-voucher CSV to capacity tie": "gov-np-shelter-bed-census-tieout",
    "Food bank USDA TEFAP receiving, lot-code & cooler-temp CSV to recall & food QA": "gov-np-tefap-usda-lot-temp-log",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "gov-np-ubit-990t-silo-calc": ('gross_cents', 'cost_cents'),
    "gov-np-sos-annual-report-log": ('due_days',),
    "gov-np-charitable-raffle-gaming": ('ticket_rev_cents', 'prize_cents'),
    "gov-np-upmifa-endowment-spend": ('q_vals', 'corpus_cents'),
    "gov-np-state-audit-750k-gate": ('rev_k', 'fed_grant_k'),
    "gov-np-quid-pro-quo-75-letter": ('gift_cents', 'meal_fmv_cents'),
    "gov-np-stock-gift-mean-price": ('shares', 'high_cents', 'low_cents'),
    "gov-np-cga-acga-payout-rate-chk": ('principal_cents', 'rate_bps'),
    "gov-np-charity-auction-fmv-tie": ('bids', 'fmvs'),
    "gov-np-texttogive-utm-deposit": ('logged_codes', 'settled_codes'),
    "gov-np-sunday-ministry-rotation": ('role_slots',),
    "gov-np-clergy-housing-sec107-cap": ('designated_c', 'receipts_c', 'frv_c'),
    "gov-np-clergy-seca-w2-box-check": ('w2_box3_c', 'w2_box5_c', 'ordained'),
    "gov-np-sunday-school-fire-ratio": ('kids', 'teachers', 'room_cap'),
    "gov-np-ccli-onelicense-song-log": ('ccli_ids',),
    "gov-np-smallgroup-host-placement": ('signups', 'host_caps'),
    "gov-np-cemetery-plot-perpetual": ('plot_sales', 'trust_pct'),
    "gov-np-vbs-camper-allergy-tshirt": ('shirt_sizes',),
    "gov-np-shelter-bed-census-tieout": ('checkins', 'bans', 'beds'),
    "gov-np-tefap-usda-lot-temp-log": ('lot_temps',),
}


def has_clean_text(s: Any) -> bool:
    return type(s) is str and len(s.strip()) > 0 and all(unicodedata.category(ch) not in ("Cc", "Cf") for ch in s)


def parse_delim(s: Any) -> list[str] | None:
    if not has_clean_text(s):
        return None
    items = [tok.strip() for tok in s.split("|")]
    return items if all(items) else None


def parse_uints(s: Any) -> list[int] | None:
    items = parse_delim(s)
    if items is None:
        return None
    res: list[int] = []
    for tok in items:
        if not re.fullmatch(r"[0-9]+", tok):
            return None
        res.append(int(tok))
    return res


def fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}


def chk_ubit(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    gr, co = d["gross_cents"], d["cost_cents"]
    if type(gr) is not int or type(co) is not int or gr < 0 or co < 0:
        return fail_rec(slug)
    tx = max(0, gr - co - 100000)
    return {"task_id": slug, "status": "valid", "taxable_cents": tx, "file_990t": tx > 0}


def chk_sos(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ds = parse_uints(d["due_days"])
    if ds is None:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "urgent_count": len([x for x in ds if x <= 30]), "min_days": min(ds)}


def chk_raffle(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    tr, pc = d["ticket_rev_cents"], d["prize_cents"]
    if type(tr) is not int or type(pc) is not int or tr <= 0 or pc < 0 or pc > tr:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "net_cents": tr - pc, "payout_bps": (pc * 10000) // tr}


def chk_upmifa(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    qv = parse_uints(d["q_vals"])
    cp = d["corpus_cents"]
    if qv is None or type(cp) is not int or cp <= 0:
        return fail_rec(slug)
    mn = sum(qv) // len(qv)
    return {"task_id": slug, "status": "valid", "draw_cents": (mn * 4) // 100, "underwater": qv[-1] < cp}


def chk_audit(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    rv, fg = d["rev_k"], d["fed_grant_k"]
    if type(rv) is not int or type(fg) is not int or rv < 0 or fg < 0:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "cpa_audit": rv >= 500, "single_audit": fg >= 750}


def chk_qpq(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    gf, mf = d["gift_cents"], d["meal_fmv_cents"]
    if type(gf) is not int or type(mf) is not int or gf <= 0 or mf < 0 or mf > gf:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "deductible_cents": gf - mf, "notice_req": gf >= 7500}


def chk_stock(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sh, hi, lo = d["shares"], d["high_cents"], d["low_cents"]
    if type(sh) is not int or type(hi) is not int or type(lo) is not int or sh <= 0 or lo <= 0 or hi < lo:
        return fail_rec(slug)
    av = (hi + lo) // 2
    return {"task_id": slug, "status": "valid", "mean_cents": av, "total_cents": av * sh}


def chk_cga(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    pr, rt = d["principal_cents"], d["rate_bps"]
    if type(pr) is not int or type(rt) is not int or pr <= 0 or rt <= 0 or rt > 1500:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "annual_cents": (pr * rt) // 10000}


def chk_auction(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    bi, fm = parse_uints(d["bids"]), parse_uints(d["fmvs"])
    if bi is None or fm is None or len(bi) != len(fm):
        return fail_rec(slug)
    dd = sum(max(0, x - y) for x, y in zip(bi, fm))
    return {"task_id": slug, "status": "valid", "total_bids": sum(bi), "deductible_total": dd}


def chk_t2g(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    lc, sc = parse_delim(d["logged_codes"]), parse_delim(d["settled_codes"])
    if lc is None or sc is None:
        return fail_rec(slug)
    un = sorted(set(lc).difference(sc))
    return {"task_id": slug, "status": "valid", "unsettled": un, "tied": len(un) == 0}


def chk_rot(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = parse_delim(d["role_slots"])
    if rs is None:
        return fail_rec(slug)
    who: dict[str, set[str]] = {}
    for entry in rs:
        if "=" not in entry:
            return fail_rec(slug)
        rl, ps = entry.split("=", 1)
        rl, ps = rl.strip(), ps.strip()
        if not rl or not ps:
            return fail_rec(slug)
        who.setdefault(ps, set()).add(rl)
    bad = sorted(k for k, v in who.items() if len(v) > 1)
    return {"task_id": slug, "status": "valid", "conflicts": bad, "clean": len(bad) == 0}


def chk_housing(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ds, rc, fv = d["designated_c"], d["receipts_c"], d["frv_c"]
    if type(ds) is not int or type(rc) is not int or type(fv) is not int or ds < 0 or rc < 0 or fv < 0:
        return fail_rec(slug)
    ex = min(ds, rc, fv)
    return {"task_id": slug, "status": "valid", "excludable_cents": ex, "excess_cents": max(0, ds - ex)}


def chk_seca(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    b3, b5, og = d["w2_box3_c"], d["w2_box5_c"], d["ordained"]
    if type(b3) is not int or type(b5) is not int or type(og) is not bool or b3 < 0 or b5 < 0:
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "w2_compliant": (b3 == 0 and b5 == 0) if og else True}


def chk_ccd(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    kd, tc, rm = d["kids"], d["teachers"], d["room_cap"]
    if type(kd) is not int or type(tc) is not int or type(rm) is not int or kd < 0 or tc < 0 or rm <= 0:
        return fail_rec(slug)
    sf = ((tc >= 2) if kd > 0 else True) and (kd + tc <= rm)
    return {"task_id": slug, "status": "valid", "safe": sf, "headcount": kd + tc}


def chk_ccli(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ids = parse_delim(d["ccli_ids"])
    if ids is None or any(not re.fullmatch(r"[0-9]+", t) for t in ids):
        return fail_rec(slug)
    freq: dict[str, int] = {}
    for t in ids:
        freq[t] = freq.get(t, 0) + 1
    best = min(freq.keys(), key=lambda x: (-freq[x], x))
    return {"task_id": slug, "status": "valid", "unique_songs": len(freq), "top_id": best}


def chk_sg(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    su, hc = parse_uints(d["signups"]), parse_uints(d["host_caps"])
    if su is None or hc is None or len(su) != len(hc):
        return fail_rec(slug)
    ov = sum(1 for a, b in zip(su, hc) if a > b)
    return {"task_id": slug, "status": "valid", "overflow_groups": ov, "fits": ov == 0}


def chk_cem(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = parse_uints(d["plot_sales"])
    tp = d["trust_pct"]
    if ps is None or type(tp) is not int or tp <= 0 or tp > 100:
        return fail_rec(slug)
    gr = sum(ps)
    return {"task_id": slug, "status": "valid", "gross_cents": gr, "trust_cents": (gr * tp) // 100}


def chk_vbs(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sz = parse_delim(d["shirt_sizes"])
    if sz is None:
        return fail_rec(slug)
    ok_set = frozenset(("YS", "YM", "YL", "AS", "AM", "AL", "AXL"))
    if any(x not in ok_set for x in sz):
        return fail_rec(slug)
    return {"task_id": slug, "status": "valid", "total_shirts": len(sz), "unique_sizes": len(set(sz))}


def chk_shl(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ck, bn = parse_delim(d["checkins"]), parse_delim(d["bans"])
    bd = d["beds"]
    if ck is None or bn is None or type(bd) is not int or bd <= 0:
        return fail_rec(slug)
    adm = len([x for x in ck if x not in set(bn)])
    return {"task_id": slug, "status": "valid", "admitted": adm, "vouchers_needed": max(0, adm - bd)}


def chk_tefap(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    lt = parse_delim(d["lot_temps"])
    if lt is None:
        return fail_rec(slug)
    bad: list[str] = []
    for pair in lt:
        if "=" not in pair:
            return fail_rec(slug)
        code, deg = pair.split("=", 1)
        code, deg = code.strip(), deg.strip()
        if not code or not re.fullmatch(r"-?[0-9]+", deg):
            return fail_rec(slug)
        if int(deg) > 40:
            bad.append(code)
    return {"task_id": slug, "status": "valid", "flagged_lots": sorted(bad), "safe": not bad}


CHECKERS = {
    "gov-np-ubit-990t-silo-calc": chk_ubit,
    "gov-np-sos-annual-report-log": chk_sos,
    "gov-np-charitable-raffle-gaming": chk_raffle,
    "gov-np-upmifa-endowment-spend": chk_upmifa,
    "gov-np-state-audit-750k-gate": chk_audit,
    "gov-np-quid-pro-quo-75-letter": chk_qpq,
    "gov-np-stock-gift-mean-price": chk_stock,
    "gov-np-cga-acga-payout-rate-chk": chk_cga,
    "gov-np-charity-auction-fmv-tie": chk_auction,
    "gov-np-texttogive-utm-deposit": chk_t2g,
    "gov-np-sunday-ministry-rotation": chk_rot,
    "gov-np-clergy-housing-sec107-cap": chk_housing,
    "gov-np-clergy-seca-w2-box-check": chk_seca,
    "gov-np-sunday-school-fire-ratio": chk_ccd,
    "gov-np-ccli-onelicense-song-log": chk_ccli,
    "gov-np-smallgroup-host-placement": chk_sg,
    "gov-np-cemetery-plot-perpetual": chk_cem,
    "gov-np-vbs-camper-allergy-tshirt": chk_vbs,
    "gov-np-shelter-bed-census-tieout": chk_shl,
    "gov-np-tefap-usda-lot-temp-log": chk_tefap,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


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
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is not None and slug != wf_exp:
            return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields:
                    return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(REQ_SCHEMA[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets and not (fields[k] is None or fields[k] == ""):
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is not None and obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and obj != compute_expected({"workflow": wf_exp, "fields": bullets}):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") == "valid":
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: output disagrees with input bullet key(s): [{pkeys}]. Include ONLY these exact keys (do NOT add keys from the Subject line). Keep quoted text as ONE JSON string preserving '|' verbatim (never a JSON array [...]), unquoted integers as bare numbers, and true/false as booleans."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if got == exp else ["FIX: computed result does not match expected."]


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
