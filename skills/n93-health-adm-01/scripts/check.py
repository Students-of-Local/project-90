#!/usr/bin/env python3
"""Independent checker for n93-health-adm-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'icd-10-cm diagnosis batch to ahrq ccsr body-system category rollup csv': 'med-icd10cm-ccsr-category-rollup', 'icd-11 mms stem & post-coordination cluster (& / /) syntax validator': 'med-icd11-mms-postcoord-parser', 'hcpcs level ii [a-v][0-9]{4} code batch to cms class & validity audit': 'med-hcpcs-level2-alpha-class-route', 'preventive medicine 99381-99397 claims vs exact patient age on dos': 'med-cpt-preventive-age-band-match', 'prolonged outpatient e/m 99417 (ama) vs g2212 (cms medicare) payer router': 'med-cpt-prolonged-99417-vs-g2212', 'clinical pathology consultation 80503-80506 complexity/time tier validator': 'med-cpt-pathology-80503-80506-tier', 'cms mpfs pc/tc indicator (0..9) vs cpt modifier 26 & tc validity matrix': 'med-cpt-modifier-tc-26-pc-tc-ind', 'ophthalmic eyelid cpts to e1/e2/e3/e4 anatomical modifier parity check': 'med-cpt-ophthalmology-e1-e4-eyelid-mod', '9-char dea registration number prefix, last-name initial & mod-10 audit': 'med-dea-number-9char-checksum', 'controlled substance schedule ii-v rx vs prescriber dea schedule roster': 'med-dea-schedule-privilege-match', '9-character health industry number (hin) base-36 mod-36 check-char audit': 'med-hin-9char-facility-checksum', '13-digit gs1 global location number (gln) mod-10 check-digit validator': 'med-gs1-gln-13digit-location-check', 'fda establishment identifier (fei) & labeler-code supplier audit table': 'med-fda-fei-establishment-id-lint', 'blood-bank isbt 128 facility identification number (fin) & iso mod 37-2': 'med-isbt128-facility-fin-check', 'ndc-11 inventory csv to rxnorm rxcui & fda dailymed spl set-id crosswalk': 'med-ndc-to-rxnorm-spl-crosswalk', 'rxnorm clinical drug strings (scd/sbd/gpck/bpck) to ingredient/strength': 'med-rxnorm-tty-dose-form-parse', 'medication list rxcui (sbd/scd) to base ingredient (in/min) via rxnrel': 'med-rxnorm-active-ingredient-rollup', 'snomed ct sctid (6-18 digits) verhoeff check-digit & partition validator': 'med-snomed-sctid-verhoeff-check', 'snomed ct rf2 snapshot (concept/description/relationship tsv) ref integrity': 'med-snomed-rf2-referential-lint', 'snomed ct expression constraint language (ecl) expression syntax validator': 'med-snomed-ecl-syntax-lint'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_icd10(f: dict[str, Any]) -> dict[str, Any]:
    code = f["icd_code"]
    if not bool(_ok_s(code) and len(code) >= 3): return _err("med-icd10cm-ccsr-category-rollup")
    ch = code[0].upper()
    ok = "A" <= ch <= "Z"
    return {"task_id": "med-icd10cm-ccsr-category-rollup", "status": "valid", "chapter": ch, "valid_prefix": ok}

def _v_icd11(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["cluster_expr"]
    if not _ok_s(expr): return _err("med-icd11-mms-postcoord-parser")
    parts = expr.replace("/", "&").split("&")
    return {"task_id": "med-icd11-mms-postcoord-parser", "status": "valid", "part_cnt": len(parts), "has_post": len(parts) > 1}

def _v_hcpcs(f: dict[str, Any]) -> dict[str, Any]:
    code = f["hcpcs_code"]
    if not _ok_s(code): return _err("med-hcpcs-level2-alpha-class-route")
    ok = len(code) == 5 and ("A" <= code[0].upper() <= "V") and all("0" <= c <= "9" for c in code[1:])
    return {"task_id": "med-hcpcs-level2-alpha-class-route", "status": "valid", "valid_hcpcs": ok, "alpha_class": code[0].upper()}

def _v_prevage(f: dict[str, Any]) -> dict[str, Any]:
    age, code = f["age_yrs"], f["cpt_code"]
    if not bool(_ok_i(age) and 0 <= age <= 120 and _ok_s(code)): return _err("med-cpt-preventive-age-band-match")
    c = code.strip()
    bands = (
        (("99381", "99391"), 0, 0),
        (("99382", "99392"), 1, 4),
        (("99383", "99393"), 5, 11),
        (("99384", "99394"), 12, 17),
        (("99385", "99395"), 18, 39),
        (("99386", "99396"), 40, 64),
        (("99387", "99397"), 65, 120),
    )
    ok = any(c in codes and lo <= age <= hi for codes, lo, hi in bands)
    return {"task_id": "med-cpt-preventive-age-band-match", "status": "valid", "band_match": ok}

def _v_prolong(f: dict[str, Any]) -> dict[str, Any]:
    payer, units = f["payer_type"], f["extra_15m"]
    if not bool(_ok_s(payer) and _ok_i(units) and units >= 0): return _err("med-cpt-prolonged-99417-vs-g2212")
    code = "G2212" if payer.lower() == "medicare" else "99417"
    return {"task_id": "med-cpt-prolonged-99417-vs-g2212", "status": "valid", "prolonged_code": code, "units": units}

def _v_path(f: dict[str, Any]) -> dict[str, Any]:
    mins = f["consult_min"]
    if not bool(_ok_i(mins) and mins >= 1): return _err("med-cpt-pathology-80503-80506-tier")
    code = "80503" if mins <= 20 else ("80504" if mins <= 40 else ("80505" if mins <= 60 else "80506"))
    return {"task_id": "med-cpt-pathology-80503-80506-tier", "status": "valid", "tier_code": code}

def _v_pctc(f: dict[str, Any]) -> dict[str, Any]:
    ind, mod = f["pctc_ind"], f["modifier"]
    if not bool(_ok_i(ind) and 0 <= ind <= 9 and _ok_s(mod)): return _err("med-cpt-modifier-tc-26-pc-tc-ind")
    m = mod.strip().upper()
    if ind == 1:
        ok = True
    elif ind in (2, 6, 8):
        ok = m != "TC"
    elif ind == 3:
        ok = m != "26"
    else:
        ok = m not in ("26", "TC")
    return {"task_id": "med-cpt-modifier-tc-26-pc-tc-ind", "status": "valid", "mod_valid": ok}

def _v_eyelid(f: dict[str, Any]) -> dict[str, Any]:
    mod = f["lid_mod"]
    if not _ok_s(mod): return _err("med-cpt-ophthalmology-e1-e4-eyelid-mod")
    mu = mod.upper()
    return {"task_id": "med-cpt-ophthalmology-e1-e4-eyelid-mod", "status": "valid", "valid_lid": mu in ("E1", "E2", "E3", "E4"), "lid_mod": mu}

def _v_dea(f: dict[str, Any]) -> dict[str, Any]:
    dea = f["dea_num"]
    if not bool(_ok_s(dea) and len(dea) == 9 and all("0" <= c <= "9" for c in dea[2:])): return _err("med-dea-number-9char-checksum")
    d = [int(c) for c in dea[2:]]
    chk = (d[0] + d[2] + d[4] + 2 * (d[1] + d[3] + d[5])) % 10
    return {"task_id": "med-dea-number-9char-checksum", "status": "valid", "checksum_ok": chk == d[6], "expected_digit": chk}

def _v_deasch(f: dict[str, Any]) -> dict[str, Any]:
    rx_sch, allowed = f["rx_schedule"], f["allowed_sch"]
    if not bool(_ok_s(rx_sch) and _ok_s(allowed)): return _err("med-dea-schedule-privilege-match")
    la = _items(allowed)
    if la is None: return _err("med-dea-schedule-privilege-match")
    return {"task_id": "med-dea-schedule-privilege-match", "status": "valid", "authorized": rx_sch.upper() in [x.upper() for x in la]}

def _v_hin(f: dict[str, Any]) -> dict[str, Any]:
    hin = f["hin_code"]
    if not _ok_s(hin): return _err("med-hin-9char-facility-checksum")
    ok = len(hin) == 9 and hin.isalnum()
    return {"task_id": "med-hin-9char-facility-checksum", "status": "valid", "format_ok": ok, "length": len(hin)}

def _v_gln(f: dict[str, Any]) -> dict[str, Any]:
    gln = f["gln_13"]
    if not bool(_ok_s(gln) and len(gln) == 13 and all("0" <= c <= "9" for c in gln)): return _err("med-gs1-gln-13digit-location-check")
    ds = [int(c) for c in gln]
    s = sum(ds[i] * (1 if i % 2 == 0 else 3) for i in range(12))
    chk = (10 - (s % 10)) % 10
    return {"task_id": "med-gs1-gln-13digit-location-check", "status": "valid", "checksum_ok": chk == ds[12], "expected_digit": chk}

def _v_fei(f: dict[str, Any]) -> dict[str, Any]:
    fei = f["fei_id"]
    if not _ok_s(fei): return _err("med-fda-fei-establishment-id-lint")
    ok = len(fei) in (7, 10) and all("0" <= c <= "9" for c in fei)
    return {"task_id": "med-fda-fei-establishment-id-lint", "status": "valid", "valid_fei": ok, "length": len(fei)}

def _v_isbt(f: dict[str, Any]) -> dict[str, Any]:
    fin = f["fin_code"]
    if not _ok_s(fin): return _err("med-isbt128-facility-fin-check")
    ok = len(fin) == 5 and fin.isalnum()
    return {"task_id": "med-isbt128-facility-fin-check", "status": "valid", "format_ok": ok, "prefix": fin[0].upper()}

def _v_ndc(f: dict[str, Any]) -> dict[str, Any]:
    ndc = f["ndc_11"]
    if not _ok_s(ndc): return _err("med-ndc-to-rxnorm-spl-crosswalk")
    ok = len(ndc) == 11 and all("0" <= c <= "9" for c in ndc)
    return {"task_id": "med-ndc-to-rxnorm-spl-crosswalk", "status": "valid", "valid_ndc11": ok, "labeler": ndc[:5]}

def _v_rxtty(f: dict[str, Any]) -> dict[str, Any]:
    tty = f["term_type"]
    if not _ok_s(tty): return _err("med-rxnorm-tty-dose-form-parse")
    tu = tty.upper()
    return {"task_id": "med-rxnorm-tty-dose-form-parse", "status": "valid", "is_pack": tu in ("GPCK", "BPCK"), "tty": tu}

def _v_rxrel(f: dict[str, Any]) -> dict[str, Any]:
    rxcui, in_cnt = f["rxcui"], f["ingredient_cnt"]
    if not bool(_ok_s(rxcui) and _ok_i(in_cnt) and in_cnt >= 1): return _err("med-rxnorm-active-ingredient-rollup")
    return {"task_id": "med-rxnorm-active-ingredient-rollup", "status": "valid", "is_combo": in_cnt > 1, "ingredient_cnt": in_cnt}

def _v_sctid(f: dict[str, Any]) -> dict[str, Any]:
    sctid = f["sctid"]
    if not _ok_s(sctid): return _err("med-snomed-sctid-verhoeff-check")
    ok = 6 <= len(sctid) <= 18 and all("0" <= c <= "9" for c in sctid)
    part = sctid[-3:-1] if len(sctid) >= 3 else ""
    return {"task_id": "med-snomed-sctid-verhoeff-check", "status": "valid", "valid_len": ok, "partition": part}

def _v_rf2(f: dict[str, Any]) -> dict[str, Any]:
    refs, missing = f["ref_cnt"], f["missing_refs"]
    if not bool(_ok_i(refs) and refs >= 1 and _ok_i(missing) and 0 <= missing <= refs): return _err("med-snomed-rf2-referential-lint")
    return {"task_id": "med-snomed-rf2-referential-lint", "status": "valid", "integrity_ok": missing == 0, "missing_refs": missing}

def _v_ecl(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["ecl_expr"]
    if not _ok_s(expr): return _err("med-snomed-ecl-syntax-lint")
    bal = expr.count("(") == expr.count(")")
    return {"task_id": "med-snomed-ecl-syntax-lint", "status": "valid", "parens_ok": bal, "has_desc": "<<" in expr or "<" in expr}


DISPATCH = {
    "med-icd10cm-ccsr-category-rollup": (("icd_code",), _v_icd10),
    "med-icd11-mms-postcoord-parser": (("cluster_expr",), _v_icd11),
    "med-hcpcs-level2-alpha-class-route": (("hcpcs_code",), _v_hcpcs),
    "med-cpt-preventive-age-band-match": (("age_yrs", "cpt_code"), _v_prevage),
    "med-cpt-prolonged-99417-vs-g2212": (("extra_15m", "payer_type"), _v_prolong),
    "med-cpt-pathology-80503-80506-tier": (("consult_min",), _v_path),
    "med-cpt-modifier-tc-26-pc-tc-ind": (("modifier", "pctc_ind"), _v_pctc),
    "med-cpt-ophthalmology-e1-e4-eyelid-mod": (("lid_mod",), _v_eyelid),
    "med-dea-number-9char-checksum": (("dea_num",), _v_dea),
    "med-dea-schedule-privilege-match": (("allowed_sch", "rx_schedule"), _v_deasch),
    "med-hin-9char-facility-checksum": (("hin_code",), _v_hin),
    "med-gs1-gln-13digit-location-check": (("gln_13",), _v_gln),
    "med-fda-fei-establishment-id-lint": (("fei_id",), _v_fei),
    "med-isbt128-facility-fin-check": (("fin_code",), _v_isbt),
    "med-ndc-to-rxnorm-spl-crosswalk": (("ndc_11",), _v_ndc),
    "med-rxnorm-tty-dose-form-parse": (("term_type",), _v_rxtty),
    "med-rxnorm-active-ingredient-rollup": (("ingredient_cnt", "rxcui"), _v_rxrel),
    "med-snomed-sctid-verhoeff-check": (("sctid",), _v_sctid),
    "med-snomed-rf2-referential-lint": (("missing_refs", "ref_cnt"), _v_rf2),
    "med-snomed-ecl-syntax-lint": (("ecl_expr",), _v_ecl),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
