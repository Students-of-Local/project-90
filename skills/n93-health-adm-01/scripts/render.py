#!/usr/bin/env python3
"""Deterministic renderer for n93-health-adm-01."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _has_cycle(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = color.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return False


def _c_icd10(f: dict[str, Any]) -> dict[str, Any]:
    code = f["icd_code"]
    if not (_is_str(code) and len(code) >= 3): return _bad("med-icd10cm-ccsr-category-rollup")
    ch = code[0].upper()
    ok = "A" <= ch <= "Z"
    return {"task_id": "med-icd10cm-ccsr-category-rollup", "status": "valid", "chapter": ch, "valid_prefix": ok}

def _c_icd11(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["cluster_expr"]
    if not _is_str(expr): return _bad("med-icd11-mms-postcoord-parser")
    parts = expr.replace("/", "&").split("&")
    return {"task_id": "med-icd11-mms-postcoord-parser", "status": "valid", "part_cnt": len(parts), "has_post": len(parts) > 1}

def _c_hcpcs(f: dict[str, Any]) -> dict[str, Any]:
    code = f["hcpcs_code"]
    if not _is_str(code): return _bad("med-hcpcs-level2-alpha-class-route")
    ok = len(code) == 5 and ("A" <= code[0].upper() <= "V") and all("0" <= c <= "9" for c in code[1:])
    return {"task_id": "med-hcpcs-level2-alpha-class-route", "status": "valid", "valid_hcpcs": ok, "alpha_class": code[0].upper()}

def _c_prevage(f: dict[str, Any]) -> dict[str, Any]:
    age, code = f["age_yrs"], f["cpt_code"]
    if not (_is_int(age) and 0 <= age <= 120 and _is_str(code)): return _bad("med-cpt-preventive-age-band-match")
    c = code.strip()
    ranges = {
        "99381": (0, 0), "99391": (0, 0),
        "99382": (1, 4), "99392": (1, 4),
        "99383": (5, 11), "99393": (5, 11),
        "99384": (12, 17), "99394": (12, 17),
        "99385": (18, 39), "99395": (18, 39),
        "99386": (40, 64), "99396": (40, 64),
        "99387": (65, 120), "99397": (65, 120),
    }
    span = ranges.get(c)
    ok = span is not None and span[0] <= age <= span[1]
    return {"task_id": "med-cpt-preventive-age-band-match", "status": "valid", "band_match": ok}

def _c_prolong(f: dict[str, Any]) -> dict[str, Any]:
    payer, units = f["payer_type"], f["extra_15m"]
    if not (_is_str(payer) and _is_int(units) and units >= 0): return _bad("med-cpt-prolonged-99417-vs-g2212")
    code = "G2212" if payer.lower() == "medicare" else "99417"
    return {"task_id": "med-cpt-prolonged-99417-vs-g2212", "status": "valid", "prolonged_code": code, "units": units}

def _c_path(f: dict[str, Any]) -> dict[str, Any]:
    mins = f["consult_min"]
    if not (_is_int(mins) and mins >= 1): return _bad("med-cpt-pathology-80503-80506-tier")
    code = "80503" if mins <= 20 else ("80504" if mins <= 40 else ("80505" if mins <= 60 else "80506"))
    return {"task_id": "med-cpt-pathology-80503-80506-tier", "status": "valid", "tier_code": code}

def _c_pctc(f: dict[str, Any]) -> dict[str, Any]:
    ind, mod = f["pctc_ind"], f["modifier"]
    if not (_is_int(ind) and 0 <= ind <= 9 and _is_str(mod)): return _bad("med-cpt-modifier-tc-26-pc-tc-ind")
    mu = mod.strip().upper()
    if ind == 1:
        ok = True
    elif ind in (2, 6, 8):
        ok = mu != "TC"
    elif ind == 3:
        ok = mu != "26"
    else:
        ok = mu not in ("26", "TC")
    return {"task_id": "med-cpt-modifier-tc-26-pc-tc-ind", "status": "valid", "mod_valid": ok}

def _c_eyelid(f: dict[str, Any]) -> dict[str, Any]:
    mod = f["lid_mod"]
    if not _is_str(mod): return _bad("med-cpt-ophthalmology-e1-e4-eyelid-mod")
    mu = mod.upper()
    return {"task_id": "med-cpt-ophthalmology-e1-e4-eyelid-mod", "status": "valid", "valid_lid": mu in ("E1", "E2", "E3", "E4"), "lid_mod": mu}

def _c_dea(f: dict[str, Any]) -> dict[str, Any]:
    dea = f["dea_num"]
    if not (_is_str(dea) and len(dea) == 9 and all("0" <= c <= "9" for c in dea[2:])): return _bad("med-dea-number-9char-checksum")
    d = [int(c) for c in dea[2:]]
    chk = (d[0] + d[2] + d[4] + 2 * (d[1] + d[3] + d[5])) % 10
    return {"task_id": "med-dea-number-9char-checksum", "status": "valid", "checksum_ok": chk == d[6], "expected_digit": chk}

def _c_deasch(f: dict[str, Any]) -> dict[str, Any]:
    rx_sch, allowed = f["rx_schedule"], f["allowed_sch"]
    if not (_is_str(rx_sch) and _is_str(allowed)): return _bad("med-dea-schedule-privilege-match")
    la = _list(allowed)
    if la is None: return _bad("med-dea-schedule-privilege-match")
    return {"task_id": "med-dea-schedule-privilege-match", "status": "valid", "authorized": rx_sch.upper() in [x.upper() for x in la]}

def _c_hin(f: dict[str, Any]) -> dict[str, Any]:
    hin = f["hin_code"]
    if not _is_str(hin): return _bad("med-hin-9char-facility-checksum")
    ok = len(hin) == 9 and hin.isalnum()
    return {"task_id": "med-hin-9char-facility-checksum", "status": "valid", "format_ok": ok, "length": len(hin)}

def _c_gln(f: dict[str, Any]) -> dict[str, Any]:
    gln = f["gln_13"]
    if not (_is_str(gln) and len(gln) == 13 and all("0" <= c <= "9" for c in gln)): return _bad("med-gs1-gln-13digit-location-check")
    ds = [int(c) for c in gln]
    s = sum(ds[i] * (1 if i % 2 == 0 else 3) for i in range(12))
    chk = (10 - (s % 10)) % 10
    return {"task_id": "med-gs1-gln-13digit-location-check", "status": "valid", "checksum_ok": chk == ds[12], "expected_digit": chk}

def _c_fei(f: dict[str, Any]) -> dict[str, Any]:
    fei = f["fei_id"]
    if not _is_str(fei): return _bad("med-fda-fei-establishment-id-lint")
    ok = len(fei) in (7, 10) and all("0" <= c <= "9" for c in fei)
    return {"task_id": "med-fda-fei-establishment-id-lint", "status": "valid", "valid_fei": ok, "length": len(fei)}

def _c_isbt(f: dict[str, Any]) -> dict[str, Any]:
    fin = f["fin_code"]
    if not _is_str(fin): return _bad("med-isbt128-facility-fin-check")
    ok = len(fin) == 5 and fin.isalnum()
    return {"task_id": "med-isbt128-facility-fin-check", "status": "valid", "format_ok": ok, "prefix": fin[0].upper()}

def _c_ndc(f: dict[str, Any]) -> dict[str, Any]:
    ndc = f["ndc_11"]
    if not _is_str(ndc): return _bad("med-ndc-to-rxnorm-spl-crosswalk")
    ok = len(ndc) == 11 and all("0" <= c <= "9" for c in ndc)
    return {"task_id": "med-ndc-to-rxnorm-spl-crosswalk", "status": "valid", "valid_ndc11": ok, "labeler": ndc[:5]}

def _c_rxtty(f: dict[str, Any]) -> dict[str, Any]:
    tty = f["term_type"]
    if not _is_str(tty): return _bad("med-rxnorm-tty-dose-form-parse")
    tu = tty.upper()
    return {"task_id": "med-rxnorm-tty-dose-form-parse", "status": "valid", "is_pack": tu in ("GPCK", "BPCK"), "tty": tu}

def _c_rxrel(f: dict[str, Any]) -> dict[str, Any]:
    rxcui, in_cnt = f["rxcui"], f["ingredient_cnt"]
    if not (_is_str(rxcui) and _is_int(in_cnt) and in_cnt >= 1): return _bad("med-rxnorm-active-ingredient-rollup")
    return {"task_id": "med-rxnorm-active-ingredient-rollup", "status": "valid", "is_combo": in_cnt > 1, "ingredient_cnt": in_cnt}

def _c_sctid(f: dict[str, Any]) -> dict[str, Any]:
    sctid = f["sctid"]
    if not _is_str(sctid): return _bad("med-snomed-sctid-verhoeff-check")
    ok = 6 <= len(sctid) <= 18 and all("0" <= c <= "9" for c in sctid)
    part = sctid[-3:-1] if len(sctid) >= 3 else ""
    return {"task_id": "med-snomed-sctid-verhoeff-check", "status": "valid", "valid_len": ok, "partition": part}

def _c_rf2(f: dict[str, Any]) -> dict[str, Any]:
    refs, missing = f["ref_cnt"], f["missing_refs"]
    if not (_is_int(refs) and refs >= 1 and _is_int(missing) and 0 <= missing <= refs): return _bad("med-snomed-rf2-referential-lint")
    return {"task_id": "med-snomed-rf2-referential-lint", "status": "valid", "integrity_ok": missing == 0, "missing_refs": missing}

def _c_ecl(f: dict[str, Any]) -> dict[str, Any]:
    expr = f["ecl_expr"]
    if not _is_str(expr): return _bad("med-snomed-ecl-syntax-lint")
    bal = expr.count("(") == expr.count(")")
    return {"task_id": "med-snomed-ecl-syntax-lint", "status": "valid", "parens_ok": bal, "has_desc": "<<" in expr or "<" in expr}


SPECS = {
    "med-icd10cm-ccsr-category-rollup": (("icd_code",), _c_icd10),
    "med-icd11-mms-postcoord-parser": (("cluster_expr",), _c_icd11),
    "med-hcpcs-level2-alpha-class-route": (("hcpcs_code",), _c_hcpcs),
    "med-cpt-preventive-age-band-match": (("age_yrs", "cpt_code"), _c_prevage),
    "med-cpt-prolonged-99417-vs-g2212": (("extra_15m", "payer_type"), _c_prolong),
    "med-cpt-pathology-80503-80506-tier": (("consult_min",), _c_path),
    "med-cpt-modifier-tc-26-pc-tc-ind": (("modifier", "pctc_ind"), _c_pctc),
    "med-cpt-ophthalmology-e1-e4-eyelid-mod": (("lid_mod",), _c_eyelid),
    "med-dea-number-9char-checksum": (("dea_num",), _c_dea),
    "med-dea-schedule-privilege-match": (("allowed_sch", "rx_schedule"), _c_deasch),
    "med-hin-9char-facility-checksum": (("hin_code",), _c_hin),
    "med-gs1-gln-13digit-location-check": (("gln_13",), _c_gln),
    "med-fda-fei-establishment-id-lint": (("fei_id",), _c_fei),
    "med-isbt128-facility-fin-check": (("fin_code",), _c_isbt),
    "med-ndc-to-rxnorm-spl-crosswalk": (("ndc_11",), _c_ndc),
    "med-rxnorm-tty-dose-form-parse": (("term_type",), _c_rxtty),
    "med-rxnorm-active-ingredient-rollup": (("ingredient_cnt", "rxcui"), _c_rxrel),
    "med-snomed-sctid-verhoeff-check": (("sctid",), _c_sctid),
    "med-snomed-rf2-referential-lint": (("missing_refs", "ref_cnt"), _c_rf2),
    "med-snomed-ecl-syntax-lint": (("ecl_expr",), _c_ecl),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
