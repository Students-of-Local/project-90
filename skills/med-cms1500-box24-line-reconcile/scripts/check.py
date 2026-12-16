#!/usr/bin/env python3
"""Independent verifier for med-cms1500-box24-line-reconcile (14 CMS-1500 & UB-04 standards)."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "cms1500_box1": "med-cms1500-box1-program-check",
    "cms1500_box9_cob": "med-cms1500-box9-secondary-policy",
    "cms1500_box14_16": "med-cms1500-box14-16-date-window",
    "cms1500_box17_npi": "med-cms1500-box17-referring-npi",
    "cms1500_box21_dx": "med-cms1500-box21-dx-pointers",
    "cms1500_box24_lines": "med-cms1500-box24-line-reconcile",
    "cms1500_box32_33": "med-cms1500-box32-33-facility-npi",
    "ub04_fl4_tob": "med-ub04-fl4-type-of-bill-lint",
    "ub04_fl6_12_45": "med-ub04-fl6-12-45-date-bounds",
    "ub04_fl14_17": "med-ub04-fl14-17-admit-discharge",
    "ub04_fl18_28": "med-ub04-fl18-28-condition-codes",
    "ub04_fl42_47": "med-ub04-fl42-47-rev-code-tieout",
    "ub04_fl48_noncov": "med-ub04-fl48-noncovered-charges",
    "ub04_fl50_55": "med-ub04-fl50-55-payer-sequence",
}

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
    "med-cms1500-box1-program-check": ("selected_programs", "insured_id"),
    "med-cms1500-box9-secondary-policy": ("box11d_other_plan", "box9_subscriber_name", "box9a_policy_group", "box9d_payer_name"),
    "med-cms1500-box14-16-date-window": ("box14_date", "box14_qualifier", "box15_date", "box15_qualifier", "box16_from", "box16_through", "service_dates"),
    "med-cms1500-box17-referring-npi": ("qualifier", "npi_17b", "legacy_17a_qualifier", "legacy_17a_id"),
    "med-cms1500-box21-dx-pointers": ("icd_indicator", "dx_slots", "line_pointers"),
    "med-cms1500-box24-line-reconcile": ("box28_total_cents", "lines"),
    "med-cms1500-box32-33-facility-npi": ("facility_npi", "facility_zip", "billing_npi", "billing_zip", "billing_phone"),
    "med-ub04-fl4-type-of-bill-lint": ("tob", "claim_mode"),
    "med-ub04-fl6-12-45-date-bounds": ("fl6_from", "fl6_through", "fl12_admit", "lines"),
    "med-ub04-fl14-17-admit-discharge": ("admit_type", "admit_origin", "discharge_status", "tob_frequency"),
    "med-ub04-fl18-28-condition-codes": ("tob", "condition_codes"),
    "med-ub04-fl42-47-rev-code-tieout": ("claim_mode", "lines", "summary_0001_cents"),
    "med-ub04-fl48-noncovered-charges": ("lines", "summary_0001_fl47_cents", "summary_0001_fl48_cents"),
    "med-ub04-fl50-55-payer-sequence": ("total_charges_cents", "payers"),
}

NULLABLE_BY_TASK: dict[str, frozenset[str]] = {
    "med-cms1500-box9-secondary-policy": frozenset({"box9_subscriber_name", "box9a_policy_group", "box9d_payer_name"}),
    "med-cms1500-box14-16-date-window": frozenset({"box14_date", "box14_qualifier", "box15_date", "box15_qualifier", "box16_from", "box16_through"}),
    "med-cms1500-box17-referring-npi": frozenset({"legacy_17a_qualifier", "legacy_17a_id"}),
    "med-ub04-fl6-12-45-date-bounds": frozenset({"fl12_admit"}),
}

OPTIONAL_BY_TASK: dict[str, frozenset[str]] = {
    "med-cms1500-box32-33-facility-npi": frozenset({"facility_entity_type", "billing_entity_type"}),
}

MBI_ALPHA = frozenset("ACDEFGHJKMNPQRTUVWXY")
MBI_ALNUM = MBI_ALPHA | frozenset("0123456789")
PROGRAMS = frozenset({"Medicare", "Medicaid", "TRICARE", "CHAMPVA", "Group", "FECA", "Other"})
B14_Q = frozenset({"431", "484"})
B15_Q = frozenset({"454", "304", "453", "439", "455", "471", "090", "091"})
B17_Q = frozenset({"DN", "DK", "DQ"})
L17A_Q = frozenset({"0B", "1G", "G2", "LU"})
SLOTS = frozenset("ABCDEFGHIJKL")
POS_SET = frozenset({
    "01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
    "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
    "21", "22", "23", "24", "25", "26", "27", "31", "32", "33",
    "34", "41", "42", "49", "50", "51", "52", "53", "54", "55",
    "56", "57", "58", "60", "61", "62", "65", "66", "71", "72", "81", "99",
})
TOB_F = frozenset("01234578ABCDEFGHJKMPQ")
TOB_INP = frozenset({"11", "12", "18", "21", "22", "28", "41", "82", "86"})
TOB_OUT = frozenset({"13", "14", "23", "32", "33", "34", "43", "71", "72", "73", "74", "75", "76", "77", "78", "79", "81", "83", "84", "85", "89"})
ADMIT_T = frozenset({"1", "2", "3", "4", "5", "9"})
ADMIT_O = frozenset({"1", "2", "4", "5", "6", "8", "9", "D", "E", "F"})
DISCH_SET = frozenset({
    "01", "02", "03", "04", "05", "06", "07", "09",
    "20", "21", "30", "40", "41", "42", "43", "50", "51",
    "61", "62", "63", "64", "65", "66", "69", "70",
    "81", "82", "83", "84", "85", "86", "87", "88", "89",
    "90", "91", "92", "93", "94", "95",
})
EXP_SET = frozenset({"20", "40", "41", "42"})
XFER_SET = frozenset({"02", "05", "09", "43", "61", "62", "63", "64", "65", "66", "70", "82", "85", "88", "89", "90", "91", "92", "93", "94", "95"})


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _s(v: Any, mx: int = 80) -> str | None:
    return v if (type(v) is str and len(v) <= mx and all(0x20 <= ord(c) <= 0x7E for c in v)) else None


def _is_dig(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _is_up(c: str) -> bool:
    return "A" <= c <= "Z"


def _is_alnum_up(c: str) -> bool:
    return ("A" <= c <= "Z") or ("0" <= c <= "9")


def _dt(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    if not _is_dig(v[:4] + v[5:7] + v[8:10]):
        return None
    try:
        return date(int(v[:4]), int(v[5:7]), int(v[8:10]))
    except ValueError:
        return None


def _chk_npi(s: str) -> bool:
    if len(s) != 10 or not _is_dig(s) or s[0] not in ("1", "2"):
        return False
    # CMS 80840 prefix adds constant 24 to the Luhn sum of the 10 NPI digits
    acc = 24
    for i, ch in enumerate(s):
        v = ord(ch) - 48
        if i % 2 == 0:
            v *= 2
            if v >= 10:
                v -= 9
        acc += v
    return acc % 10 == 0


def _chk_mbi(s: str) -> bool:
    if len(s) != 11:
        return False
    return (
        ("1" <= s[0] <= "9")
        and (s[1] in MBI_ALPHA)
        and (s[2] in MBI_ALNUM)
        and ("0" <= s[3] <= "9")
        and (s[4] in MBI_ALPHA)
        and (s[5] in MBI_ALNUM)
        and ("0" <= s[6] <= "9")
        and (s[7] in MBI_ALPHA)
        and (s[8] in MBI_ALPHA)
        and ("0" <= s[9] <= "9")
        and ("0" <= s[10] <= "9")
    )


def _chk_icd10(s: str) -> bool:
    if len(s) < 3 or len(s) > 8:
        return False
    if not (_is_up(s[0]) and ("0" <= s[1] <= "9") and (("0" <= s[2] <= "9") or s[2] in ("A", "B"))):
        return False
    if len(s) == 3:
        return True
    if s[3] != "." or not (5 <= len(s) <= 8):
        return False
    return all(_is_alnum_up(c) for c in s[4:])


def _chk_cpt(s: str) -> bool:
    if len(s) != 5:
        return False
    if _is_dig(s):
        return True
    if _is_dig(s[:4]) and _is_up(s[4]):
        return True
    return ("A" <= s[0] <= "V") and _is_dig(s[1:])


def _chk_zip9(s: str) -> bool:
    if len(s) == 9 and _is_dig(s):
        return s[5:] != "0000"
    if len(s) == 10 and s[5] == "-" and _is_dig(s[:5]) and _is_dig(s[6:]):
        return s[6:] != "0000"
    return False


def _chk_phone(s: str) -> str | None:
    if len(s) == 10 and _is_dig(s):
        a, b, c = s[:3], s[3:6], s[6:]
    elif len(s) == 12 and s[3] == "-" and s[7] == "-" and _is_dig(s[:3]) and _is_dig(s[4:7]) and _is_dig(s[8:]):
        a, b, c = s[:3], s[4:7], s[8:]
    else:
        return None
    if a[0] < "2" or b[0] < "2":
        return None
    return f"({a}) {b}-{c}"


def _shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _v_box1(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps, iid = d["selected_programs"], d["insured_id"]
    if type(ps) is not list or len(ps) > 16 or _s(iid, 64) is None or not all(_s(x, 32) is not None for x in ps):
        return _bad(tid, "bad_value")
    errs = []
    sok = len(ps) == 1
    if not sok:
        errs.append("multi_program")
    pr = ps[0] if sok else None
    pok = pr in PROGRAMS if pr is not None else False
    if sok and not pok:
        errs.append("bad_program")
    iok = False
    if pok:
        if pr == "Medicare":
            iok = _chk_mbi(iid)
        elif pr == "TRICARE":
            iok = _is_dig(iid) and 9 <= len(iid) <= 11
        elif pr == "CHAMPVA":
            iok = _is_dig(iid) and 8 <= len(iid) <= 9
        elif pr == "FECA":
            iok = _is_dig(iid) and len(iid) == 9
        else:
            iok = 4 <= len(iid) <= 29 and _is_alnum_up(iid[0]) and _is_alnum_up(iid[-1]) and all(_is_alnum_up(c) or c == "-" for c in iid)
        if not iok:
            errs.append("bad_insured_id")
    return {"task_id": tid, "status": "valid", "program": pr if pok else None, "single_program_ok": sok, "program_valid": pok, "insured_id_valid": iok, "errors": sorted(errs), "pass_all": not errs}


def _v_box9(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fl = d["box11d_other_plan"]
    if type(fl) is not str or fl not in ("Y", "N"):
        return _bad(tid, "bad_value")
    ks = ("box9_subscriber_name", "box9a_policy_group", "box9d_payer_name")
    vs: dict[str, str | None] = {}
    for k in ks:
        v = d[k]
        if v is None:
            vs[k] = None
        else:
            sv = _s(v, 80)
            if sv is None:
                return _bad(tid, "bad_value")
            vs[k] = sv.strip()
    cob = fl == "Y"
    ms = sorted(k for k in ks if cob and not vs[k])
    ux = sorted(k for k in ks if not cob and bool(vs[k]))
    return {"task_id": tid, "status": "valid", "cob_expected": cob, "missing_box9_fields": ms, "unexpected_box9_fields": ux, "pass_all": not ms and not ux}


def _v_box14(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sr = d["service_dates"]
    if type(sr) is not list or not (1 <= len(sr) <= 64):
        return _bad(tid, "bad_value")
    sds = []
    for x in sr:
        dt = _dt(x)
        if dt is None:
            return _bad(tid, "bad_value")
        sds.append(dt)
    d14 = None if d["box14_date"] is None else _dt(d["box14_date"])
    d15 = None if d["box15_date"] is None else _dt(d["box15_date"])
    f16 = None if d["box16_from"] is None else _dt(d["box16_from"])
    t16 = None if d["box16_through"] is None else _dt(d["box16_through"])
    if (d["box14_date"] is not None and d14 is None) or (d["box15_date"] is not None and d15 is None) or (d["box16_from"] is not None and f16 is None) or (d["box16_through"] is not None and t16 is None):
        return _bad(tid, "bad_value")
    q14, q15 = d["box14_qualifier"], d["box15_qualifier"]
    if (q14 is not None and _s(q14, 16) is None) or (q15 is not None and _s(q15, 16) is None):
        return _bad(tid, "bad_value")
    errs = []
    mn, mx = min(sds), max(sds)
    if (d14 is None) != (q14 is None):
        errs.append("b14_unpaired")
    elif q14 is not None and q14 not in B14_Q:
        errs.append("b14_bad_qual")
    if d14 is not None and d14 > mn:
        errs.append("b14_after_dos")
    if (d15 is None) != (q15 is None):
        errs.append("b15_unpaired")
    elif q15 is not None and q15 not in B15_Q:
        errs.append("b15_bad_qual")
    if d15 is not None and d15 > mn:
        errs.append("b15_after_dos")
    if f16 is None and t16 is not None:
        errs.append("b16_no_from")
    elif f16 is not None and t16 is not None and f16 > t16:
        errs.append("b16_order")
    return {"task_id": tid, "status": "valid", "earliest_service_date": mn.isoformat(), "latest_service_date": mx.isoformat(), "errors": sorted(errs), "pass_all": not errs}


def _v_box17(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    q, npi, lq, lid = d["qualifier"], d["npi_17b"], d["legacy_17a_qualifier"], d["legacy_17a_id"]
    if _s(q, 16) is None or _s(npi, 32) is None or (lq is not None and _s(lq, 16) is None) or (lid is not None and _s(lid, 32) is None):
        return _bad(tid, "bad_value")
    errs = []
    qok = q in B17_Q
    if not qok:
        errs.append("bad_b17_qual")
    nok = _chk_npi(npi)
    if not nok:
        errs.append("bad_npi_17b")
    hlq, hli = (lq is not None and bool(lq.strip())), (lid is not None and bool(lid.strip()))
    lok = True
    if hlq != hli:
        lok = False
        errs.append("b17a_unpaired")
    elif hlq:
        if lq not in L17A_Q:
            lok = False
            errs.append("b17a_bad_qual")
        if not all(0x21 <= ord(c) <= 0x7E for c in lid):  # type: ignore[union-attr]
            lok = False
            errs.append("b17a_bad_id")
    return {"task_id": tid, "status": "valid", "qualifier_valid": qok, "npi_valid": nok, "legacy_pair_valid": lok, "errors": sorted(errs), "pass_all": not errs}


def _v_box21(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ind, sl, lps = d["icd_indicator"], d["dx_slots"], d["line_pointers"]
    if not _shape_ok(lps, {"line_no", "pointers"}):
        return _bad(tid, "bad_shape")
    if _s(ind, 8) is None or type(sl) is not dict or not (1 <= len(sl) <= 12) or type(lps) is not list or not (1 <= len(lps) <= 50) or not set(sl).issubset(SLOTS):
        return _bad(tid, "bad_value")
    invs, cnts = [], {}
    for k, v in sl.items():
        if _s(v, 16) is None:
            return _bad(tid, "bad_value")
        if not _chk_icd10(v):
            invs.append(k)
        cnts[v] = cnts.get(v, 0) + 1
    dups = sorted(c for c, n in cnts.items() if n > 1)
    sln, dang, used = set(), [], set()
    for lp in lps:
        ln, pts = _ib(lp["line_no"], 1, 999), lp["pointers"]
        if ln is None or ln in sln or type(pts) is not list or not (1 <= len(pts) <= 4):
            return _bad(tid, "bad_value")
        sln.add(ln)
        sp = set()
        for p in pts:
            if type(p) is not str or p not in SLOTS or p in sp:
                return _bad(tid, "bad_value")
            sp.add(p)
            if p in sl:
                used.add(p)
            else:
                dang.append({"line_no": ln, "pointer": p})
    dang.sort(key=lambda r: (r["line_no"], r["pointer"]))
    iok = ind == "0"
    return {"task_id": tid, "status": "valid", "indicator_ok": iok, "invalid_dx_slots": sorted(invs), "duplicate_dx_codes": dups, "dangling_pointers": dang, "used_slots": sorted(used), "unused_slots": sorted(set(sl) - used), "pass_all": iok and not invs and not dups and not dang}


def _v_box24(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_no", "dos_from", "dos_to", "pos", "cpt_hcpcs", "modifiers", "units_hundredths", "charge_cents", "rendering_npi"}):
        return _bad(tid, "bad_shape")
    b28 = _ib(d["box28_total_cents"], 0, 10**12)
    if b28 is None or type(ls) is not list or not (1 <= len(ls) <= 50):
        return _bad(tid, "bad_value")
    seen, comp, invn, lerrs = set(), 0, [], []
    for ln in ls:
        lno, df, dt = _ib(ln["line_no"], 1, 999), _dt(ln["dos_from"]), _dt(ln["dos_to"])
        pos, cpt, npi, mods = ln["pos"], ln["cpt_hcpcs"], ln["rendering_npi"], ln["modifiers"]
        uh, chg = _ib(ln["units_hundredths"], 1, 10**7), _ib(ln["charge_cents"], 0, 10**11)
        if lno is None or lno in seen or df is None or dt is None or _s(pos, 8) is None or _s(cpt, 16) is None or _s(npi, 32) is None or type(mods) is not list or len(mods) > 4 or not all(_s(m, 8) is not None for m in mods) or uh is None or chg is None:
            return _bad(tid, "bad_value")
        seen.add(lno)
        comp += chg
        es = []
        if df > dt:
            es.append("dos_order")
        if pos not in POS_SET:
            es.append("bad_pos")
        if not _chk_cpt(cpt):
            es.append("bad_cpt_hcpcs")
        if len(set(mods)) != len(mods) or any(len(m) != 2 or not all(_is_alnum_up(c) for c in m) for m in mods):
            es.append("bad_modifiers")
        if not _chk_npi(npi):
            es.append("bad_npi")
        if es:
            invn.append(lno)
            lerrs.append({"line_no": lno, "errors": sorted(es)})
    lerrs.sort(key=lambda r: r["line_no"])
    tok = comp == b28
    return {"task_id": tid, "status": "valid", "computed_total_cents": comp, "reported_box28_cents": b28, "total_tieout_ok": tok, "invalid_line_nos": sorted(invn), "line_errors": lerrs, "pass_all": tok and not invn}


def _v_box32(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fn, fz, bn, bz, bp = d["facility_npi"], d["facility_zip"], d["billing_npi"], d["billing_zip"], d["billing_phone"]
    if any(_s(x, 32) is None for x in (fn, fz, bn, bz, bp)):
        return _bad(tid, "bad_value")
    hfe, hbe = "facility_entity_type" in d, "billing_entity_type" in d
    if hfe != hbe:
        return _bad(tid, "bad_value")
    pm = hfe and hbe
    fe = be = None
    if pm:
        fe, be = d["facility_entity_type"], d["billing_entity_type"]
        if type(fe) is not int or fe not in (1, 2) or type(be) is not int or be not in (1, 2):
            return _bad(tid, "bad_value")
    fnok, bnok, dist = _chk_npi(fn), _chk_npi(bn), fn != bn
    fzok, bzok = _chk_zip9(fz), _chk_zip9(bz)
    np = _chk_phone(bp)
    bpok = np is not None
    bok = fnok and bnok and fzok and bzok and bpok
    res: dict[str, Any] = {"task_id": tid, "status": "valid", "facility_npi_valid": fnok, "billing_npi_valid": bnok, "distinct_npis": dist, "facility_zip9_valid": fzok, "billing_zip9_valid": bzok, "billing_phone_valid": bpok, "normalized_phone": np, "pass_all": bok}
    if pm:
        bt2 = fe == 2 and be == 2
        dt2 = dist and bt2
        res["both_type2"] = bt2
        res["distinct_type2_ok"] = dt2
        res["pass_all"] = bok and dt2
    return res


def _v_fl4(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tob, md = d["tob"], d["claim_mode"]
    if _s(tob, 16) is None or type(md) is not str or md not in ("inpatient", "outpatient"):
        return _bad(tid, "bad_value")
    sok = len(tob) == 4 and tob[0] == "0" and ("1" <= tob[1] <= "8") and ("1" <= tob[2] <= "9") and (tob[3] in TOB_F)
    fc = tob[1:3] if sok else ""
    dm = "inpatient" if fc in TOB_INP else ("outpatient" if fc in TOB_OUT else "unknown")
    cm = sok and dm == md
    return {"task_id": tid, "status": "valid", "syntax_valid": sok, "facility_digit": tob[1] if sok else None, "class_digit": tob[2] if sok else None, "frequency_code": tob[3] if sok else None, "derived_mode": dm, "mode_compatible": cm, "pass_all": cm}


def _v_fl6(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_no", "fl45_dos"}):
        return _bad(tid, "bad_shape")
    f6, t6 = _dt(d["fl6_from"]), _dt(d["fl6_through"])
    a12 = None if d["fl12_admit"] is None else _dt(d["fl12_admit"])
    if f6 is None or t6 is None or (d["fl12_admit"] is not None and a12 is None) or type(ls) is not list or not (1 <= len(ls) <= 64):
        return _bad(tid, "bad_value")
    seen, oob = set(), []
    for ln in ls:
        lno, dos = _ib(ln["line_no"], 1, 999), _dt(ln["fl45_dos"])
        if lno is None or lno in seen or dos is None:
            return _bad(tid, "bad_value")
        seen.add(lno)
        if dos < f6 or dos > t6:
            oob.append(lno)
    pok = f6 <= t6
    aok = True if a12 is None else a12 <= t6
    sd = (t6.toordinal() - f6.toordinal()) if pok else 0
    return {"task_id": tid, "status": "valid", "period_order_ok": pok, "admit_order_ok": aok, "out_of_bounds_line_nos": sorted(oob), "statement_days": sd, "inclusive_calendar_days": sd + 1 if pok else 0, "pass_all": pok and aok and not oob}


def _v_fl14(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    at, ao, ds, tf = d["admit_type"], d["admit_origin"], d["discharge_status"], d["tob_frequency"]
    if any(_s(x, 8) is None for x in (at, ao, ds, tf)) or tf not in TOB_F:
        return _bad(tid, "bad_value")
    atok = at in ADMIT_T
    aook = (ao in ("5", "6")) if at == "4" else (ao in ADMIT_O)
    dsok = ds in DISCH_SET
    tfok = (ds == "30") if tf in ("2", "3") else ((ds != "30") if tf in ("1", "4") else True)
    return {"task_id": tid, "status": "valid", "admit_type_valid": atok, "admit_origin_valid": aook, "discharge_status_valid": dsok, "tob_frequency_consistent": tfok, "is_expired": ds in EXP_SET, "is_transfer": ds in XFER_SET, "pass_all": atok and aook and dsok and tfok}


def _v_fl18(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tob, ccs = d["tob"], d["condition_codes"]
    if _s(tob, 16) is None or len(tob) != 4 or tob[0] != "0" or not ("1" <= tob[1] <= "8") or not ("1" <= tob[2] <= "9") or tob[3] not in TOB_F:
        return _bad(tid, "bad_value")
    if type(ccs) is not list or len(ccs) > 20 or not all(_s(c, 8) is not None for c in ccs):
        return _bad(tid, "bad_value")
    sok = len(ccs) <= 11
    invc = sorted(set(c for c in ccs if len(c) != 2 or not all(_is_alnum_up(ch) for ch in c)))
    seen, dups = set(), set()
    for c in ccs:
        if c in seen:
            dups.add(c)
        seen.add(c)
    cf = []
    if "44" in seen and tob[:3] in ("011", "012"):
        cf.append("cc44_inpt_tob")
    if any(len(c) == 2 and c[0] == "D" and "0" <= c[1] <= "9" for c in seen) and tob[3] not in ("7", "8"):
        cf.append("adj_needs_78")
    if "67" in seen and "68" in seen:
        cf.append("cc67_68_excl")
    return {"task_id": tid, "status": "valid", "slot_count_ok": sok, "invalid_codes": invc, "duplicate_codes": sorted(dups), "rule_conflicts": sorted(cf), "pass_all": sok and not invc and not dups and not cf}


def _v_fl42(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_no", "rev_code", "hcpcs", "units", "charge_cents"}):
        return _bad(tid, "bad_shape")
    md, s1 = d["claim_mode"], _ib(d["summary_0001_cents"], 0, 10**12)
    if type(md) is not str or md not in ("inpatient", "outpatient") or s1 is None or type(ls) is not list or not (1 <= len(ls) <= 64):
        return _bad(tid, "bad_value")
    seen, comp, ir, mh = set(), 0, [], []
    for ln in ls:
        lno, rc, hc, un, cg = _ib(ln["line_no"], 1, 999), ln["rev_code"], ln["hcpcs"], _ib(ln["units"], 1, 10**7), _ib(ln["charge_cents"], 0, 10**11)
        if lno is None or lno in seen or _s(rc, 8) is None or (hc is not None and _s(hc, 16) is None) or un is None or cg is None:
            return _bad(tid, "bad_value")
        seen.add(lno)
        comp += cg
        if len(rc) != 4 or not _is_dig(rc) or not (100 <= int(rc) <= 999):
            ir.append(lno)
        else:
            n = int(rc)
            anc = (300 <= n <= 499) or (610 <= n <= 639) or (730 <= n <= 759) or (920 <= n <= 929)
            if md == "outpatient" and anc:
                if hc is None or not _chk_cpt(hc):
                    mh.append(lno)
            elif hc is not None and hc != "" and not _chk_cpt(hc):
                mh.append(lno)
    tok = comp == s1
    return {"task_id": tid, "status": "valid", "computed_total_cents": comp, "summary_0001_cents": s1, "total_tieout_ok": tok, "invalid_rev_line_nos": sorted(ir), "missing_hcpcs_line_nos": sorted(mh), "pass_all": tok and not ir and not mh}


def _v_fl48(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = d["lines"]
    if not _shape_ok(ls, {"line_no", "rev_code", "fl47_total_cents", "fl48_noncov_cents"}):
        return _bad(tid, "bad_shape")
    s47, s48 = _ib(d["summary_0001_fl47_cents"], 0, 10**12), _ib(d["summary_0001_fl48_cents"], 0, 10**12)
    if s47 is None or s48 is None or type(ls) is not list or not (1 <= len(ls) <= 64):
        return _bad(tid, "bad_value")
    seen, c47, c48, ex = set(), 0, 0, []
    for ln in ls:
        lno, rc, a, b = _ib(ln["line_no"], 1, 999), ln["rev_code"], _ib(ln["fl47_total_cents"], 0, 10**11), _ib(ln["fl48_noncov_cents"], 0, 10**11)
        if lno is None or lno in seen or _s(rc, 8) is None or len(rc) != 4 or not _is_dig(rc) or not (100 <= int(rc) <= 999) or a is None or b is None:
            return _bad(tid, "bad_value")
        seen.add(lno)
        c47 += a
        c48 += b
        if b > a:
            ex.append(lno)
    o47, o48 = c47 == s47, c48 == s48
    return {"task_id": tid, "status": "valid", "computed_fl47_cents": c47, "computed_fl48_cents": c48, "total_covered_cents": c47 - c48, "fl47_tieout_ok": o47, "fl48_tieout_ok": o48, "exceeds_total_line_nos": sorted(ex), "pass_all": o47 and o48 and not ex}


def _v_fl50(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = d["payers"]
    tot = _ib(d["total_charges_cents"], 0, 10**12)
    if type(ps) is not dict or set(ps.keys()) != {"A", "B", "C"}:
        return _bad(tid, "bad_shape")
    pks = {"payer_name", "roi", "aob", "prior_payment_cents", "estimated_due_cents"}
    for k in ("A", "B", "C"):
        pv = ps[k]
        if pv is not None and (type(pv) is not dict or set(pv.keys()) != pks):
            return _bad(tid, "bad_shape")
    if tot is None:
        return _bad(tid, "bad_value")
    pop, ierrs, tp, te = [], [], 0, 0
    for k in ("A", "B", "C"):
        pv = ps[k]
        if pv is None:
            continue
        pn, roi, aob, pp, ed = _s(pv["payer_name"], 64), pv["roi"], pv["aob"], _ib(pv["prior_payment_cents"], 0, 10**12), _ib(pv["estimated_due_cents"], 0, 10**12)
        if pn is None or not pn.strip() or _s(roi, 4) is None or _s(aob, 4) is None or pp is None or ed is None:
            return _bad(tid, "bad_value")
        pop.append(k)
        if roi not in ("Y", "I", "N"):
            ierrs.append(f"{k}:bad_roi")
        if aob not in ("Y", "N"):
            ierrs.append(f"{k}:bad_aob")
        tp += pp
        te += ed
    sok = ("A" in pop) and not ("C" in pop and "B" not in pop)
    er = tot - tp
    bok = te == er
    return {"task_id": tid, "status": "valid", "populated_slots": pop, "sequence_gap_ok": sok, "indicator_errors": sorted(ierrs), "total_prior_payments_cents": tp, "total_estimated_due_cents": te, "expected_remaining_due_cents": er, "balance_tieout_ok": bok, "pass_all": sok and not ierrs and bok}


VERIFIERS = {
    "med-cms1500-box1-program-check": _v_box1,
    "med-cms1500-box9-secondary-policy": _v_box9,
    "med-cms1500-box14-16-date-window": _v_box14,
    "med-cms1500-box17-referring-npi": _v_box17,
    "med-cms1500-box21-dx-pointers": _v_box21,
    "med-cms1500-box24-line-reconcile": _v_box24,
    "med-cms1500-box32-33-facility-npi": _v_box32,
    "med-ub04-fl4-type-of-bill-lint": _v_fl4,
    "med-ub04-fl6-12-45-date-bounds": _v_fl6,
    "med-ub04-fl14-17-admit-discharge": _v_fl14,
    "med-ub04-fl18-28-condition-codes": _v_fl18,
    "med-ub04-fl42-47-rev-code-tieout": _v_fl42,
    "med-ub04-fl48-noncovered-charges": _v_fl48,
    "med-ub04-fl50-55-payer-sequence": _v_fl50,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    req = REQ_BY_TASK[tid]
    opt = OPTIONAL_BY_TASK.get(tid, frozenset())
    nullable = NULLABLE_BY_TASK.get(tid, frozenset())
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(set(req) | opt):
        return tid, _bad(tid, "bad_shape")
    missing = sorted(k for k in req if (k not in payload) or (payload[k] is None and k not in nullable))
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return tid, VERIFIERS[tid](tid, payload)


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or not in the 15 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify med-cms1500-box24-line-reconcile output")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
