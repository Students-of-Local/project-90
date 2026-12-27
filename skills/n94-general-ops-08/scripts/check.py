#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-08 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Vacation auto-responder configs + PTO CSV to missing-backup & date gap QA": "ops-email-ooo-coverage-verify",
    "Email signature footers + existing vCard CSV to updated phone/title diff": "ops-email-signature-contact-sync",
    "VIP customer email timestamps + business hours to SLA breach report CSV": "ops-email-vip-sla-breach-log",
    "Bootloader image header layout + poly (CRC-16/32) to exact test vectors": "sw-fw-crc32-bootloader-vectors",
    "Daily portfolio return series CSV to 95%/99% Hist/Param VaR & CVaR": "fin-tres-hist-param-var-cvar",
    "LP capital calls, distributions & ending NAV CSV to DPI/RVPI/TVPI/MOIC": "fin-tres-lp-moic-tvpi-dpi-pme",
    "Dated irregular cash-flow CSV + discount rate to XNPV & Newton XIRR": "fin-tres-xirr-xnpv-dated-cf",
    "20-round golf score CSV (Score/Rating/Slope) to WHS Handicap Index": "golf-handicap-index-calc",
    "Raw chip mat crossing CSV (gun vs net) to division podium & DNF audit": "ops-fit-race-bib-chip-timing",
    "Develop individual or group activities or programs in schools to deal with behavior, speech, language": "onet-18525-develop-individual-group-programs-schools",
    "Conduct or direct research on speech or hearing topics and report findings for use in developing procedures": "onet-1885-conduct-direct-research-speech-hearing",
    "Assess client needs or disorders, using drawing, painting, sculpting, or other artistic processes": "onet-19141-assess-client-needs-disorders-drawing",
    "Domestic-partner health elections + fair-market-value table to tax": "hr-ben-domestic-partner-impute",
    "Medical plan family OOP max design JSON to ACA embedded individual limit": "hr-ben-ehb-oop-max-family-embed",
    "Supplemental life/LTD elections + carrier EOI status CSV to cap hold": "hr-ben-eoi-pending-cap-hold",
    "QSEHRA / ICHRA monthly employee allowance CSV to IRS statutory limits": "hr-ben-hra-qsehra-ichra-caps",
    "Active employees age 65/70/75+ life insurance CSV to age-reduction math": "hr-ben-life-gi-age-reduction",
    "Open-enrollment elections CSV vs Jan 1 payroll deductions to diff QA": "hr-ben-oe-payroll-deduct-diff",
    "Open-enrollment default rules vs unsubmitted staff to rollover audit": "hr-ben-passive-rollover-audit",
    "Mid-year Qualifying Life Event requests CSV to 30/60d & Sec 125 QA": "hr-ben-qle-30d-tagalong-check",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-email-ooo-coverage-verify": ('pto_ids', 'covered_ids'),
    "ops-email-signature-contact-sync": ('sig_ph', 'vcard_ph'),
    "ops-email-vip-sla-breach-log": ('wait_min', 'sla_min'),
    "sw-fw-crc32-bootloader-vectors": ('poly', 'data_len'),
    "fin-tres-hist-param-var-cvar": ('rets_bp',),
    "fin-tres-lp-moic-tvpi-dpi-pme": ('called', 'dist', 'nav'),
    "fin-tres-xirr-xnpv-dated-cf": ('cfs',),
    "golf-handicap-index-calc": ('score', 'rating', 'slope'),
    "ops-fit-race-bib-chip-timing": ('gun_s', 'start_s'),
    "onet-18525-develop-individual-group-programs-schools": ('students', 'sessions'),
    "onet-1885-conduct-direct-research-speech-hearing": ('sample_n', 'p_milli'),
    "onet-19141-assess-client-needs-disorders-drawing": ('domains', 'flag_n'),
    "hr-ben-domestic-partner-impute": ('fmv', 'emp_paid'),
    "hr-ben-ehb-oop-max-family-embed": ('fam_oop', 'ind_cap'),
    "hr-ben-eoi-pending-cap-hold": ('elected_k', 'gi_cap_k', 'eoi_ok'),
    "hr-ben-hra-qsehra-ichra-caps": ('monthly', 'cap'),
    "hr-ben-life-gi-age-reduction": ('base_k', 'age'),
    "hr-ben-oe-payroll-deduct-diff": ('oe_c', 'pay_c'),
    "hr-ben-passive-rollover-audit": ('staff', 'submitted'),
    "hr-ben-qle-30d-tagalong-check": ('event_type', 'days_ago'),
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "ops-email-ooo-coverage-verify":
        p, c = _tok_pipe(f["pto_ids"]), _tok_pipe(f["covered_ids"])
        if not p or c is None: return _fail_rec(wf)
        ms = len(set(p) - set(c))
        return {"task_id": wf, "status": "valid", "missing_backup": ms, "coverage_ok": ms == 0}
    if wf == "ops-email-signature-contact-sync":
        a, b = f["sig_ph"], f["vcard_ph"]
        if not (_str_ok(a) and _str_ok(b)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "phone_match": "".join(c for c in a if "0" <= c <= "9") == "".join(c for c in b if "0" <= c <= "9")}
    if wf == "ops-email-vip-sla-breach-log":
        w, s = f["wait_min"], f["sla_min"]
        if type(w) is not int or type(s) is not int or w < 0 or s <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "breached": w > s, "excess_min": max(0, w - s)}
    if wf == "sw-fw-crc32-bootloader-vectors":
        pl, dl = f["poly"], f["data_len"]
        if not _str_ok(pl) or type(dl) is not int or dl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "poly_norm": pl.strip().lower(), "vector_bytes": dl + 4}
    if wf == "fin-tres-hist-param-var-cvar":
        rs = _num_pipe(f["rets_bp"], signed=True)
        if not rs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "worst_bp": min(rs), "obs_n": len(rs)}
    if wf == "fin-tres-lp-moic-tvpi-dpi-pme":
        c, d, n = f["called"], f["dist"], f["nav"]
        if type(c) is not int or type(d) is not int or type(n) is not int or c <= 0 or d < 0 or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dpi_pct": (d * 100) // c, "tvpi_pct": ((d + n) * 100) // c}
    if wf == "fin-tres-xirr-xnpv-dated-cf":
        cs = _num_pipe(f["cfs"], signed=True)
        if not cs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "net_cf": sum(cs), "periods": len(cs)}
    if wf == "golf-handicap-index-calc":
        sc, rt, sl = f["score"], f["rating"], f["slope"]
        if type(sc) is not int or type(rt) is not int or type(sl) is not int or sl < 55 or sl > 155: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "diff_tenths": ((sc - rt) * 1130) // sl}
    if wf == "ops-fit-race-bib-chip-timing":
        g, s = f["gun_s"], f["start_s"]
        if type(g) is not int or type(s) is not int or g < 0 or s < 0 or g < s: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "net_s": g - s}
    if wf == "onet-18525-develop-individual-group-programs-schools":
        st, se = f["students"], f["sessions"]
        if type(st) is not int or type(se) is not int or st <= 0 or se < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_slots": st * se}
    if wf == "onet-1885-conduct-direct-research-speech-hearing":
        sn, pm = f["sample_n"], f["p_milli"]
        if type(sn) is not int or type(pm) is not int or sn <= 0 or pm < 0 or pm > 1000: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "significant": pm < 50, "sample_n": sn}
    if wf == "onet-19141-assess-client-needs-disorders-drawing":
        dm, fl = _tok_pipe(f["domains"]), f["flag_n"]
        if not dm or type(fl) is not int or fl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "domain_n": len(dm), "needs_review": fl > 0}
    if wf == "hr-ben-domestic-partner-impute":
        fmv, ep = f["fmv"], f["emp_paid"]
        if type(fmv) is not int or type(ep) is not int or fmv < 0 or ep < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "imputed_income": max(0, fmv - ep)}
    if wf == "hr-ben-ehb-oop-max-family-embed":
        fo, ic = f["fam_oop"], f["ind_cap"]
        if type(fo) is not int or type(ic) is not int or fo < 0 or ic <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "embed_ok": fo <= ic * 2, "limit_used": min(fo, ic)}
    if wf == "hr-ben-eoi-pending-cap-hold":
        el, gi, ok = f["elected_k"], f["gi_cap_k"], f["eoi_ok"]
        if type(el) is not int or type(gi) is not int or el < 0 or gi < 0 or type(ok) is not bool: return _fail_rec(wf)
        hd = max(0, el - gi) if not ok else 0
        return {"task_id": wf, "status": "valid", "held_k": hd, "approved_k": el - hd}
    if wf == "hr-ben-hra-qsehra-ichra-caps":
        m, c = f["monthly"], f["cap"]
        if type(m) is not int or type(c) is not int or m < 0 or c <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "annual_amt": m * 12, "over_cap": m > c}
    if wf == "hr-ben-life-gi-age-reduction":
        bk, ag = f["base_k"], f["age"]
        if type(bk) is not int or type(ag) is not int or bk < 0 or ag < 18: return _fail_rec(wf)
        pc = 50 if ag >= 70 else (65 if ag >= 65 else 100)
        return {"task_id": wf, "status": "valid", "benefit_k": (bk * pc) // 100, "pct": pc}
    if wf == "hr-ben-oe-payroll-deduct-diff":
        o, p = f["oe_c"], f["pay_c"]
        if type(o) is not int or type(p) is not int or o < 0 or p < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta_c": p - o, "match": o == p}
    if wf == "hr-ben-passive-rollover-audit":
        st, sb = _tok_pipe(f["staff"]), _tok_pipe(f["submitted"])
        if not st or sb is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rollover_n": len(set(st) - set(sb))}
    et, da = f["event_type"], f["days_ago"]
    if not _str_ok(et) or type(da) is not int or da < 0: return _fail_rec(wf)
    wn = 60 if et.strip().lower() in ("medicaid", "chip") else 30
    return {"task_id": wf, "status": "valid", "window_days": wn, "eligible": da <= wn}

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
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: The memo has ZERO "- " bullet lines! Delete "{k}" and emit empty fields: {{}}.'] if not bullets else [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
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
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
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
