#!/usr/bin/env python3
"""Deterministic renderer for med-cms1500-box24-line-reconcile (14 CMS-1500 & UB-04 standards)."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "med-cms1500-box1-program-check": "cms1500_box1",
    "med-cms1500-box9-secondary-policy": "cms1500_box9_cob",
    "med-cms1500-box14-16-date-window": "cms1500_box14_16",
    "med-cms1500-box17-referring-npi": "cms1500_box17_npi",
    "med-cms1500-box21-dx-pointers": "cms1500_box21_dx",
    "med-cms1500-box24-line-reconcile": "cms1500_box24_lines",
    "med-cms1500-box32-33-facility-npi": "cms1500_box32_33",
    "med-ub04-fl4-type-of-bill-lint": "ub04_fl4_tob",
    "med-ub04-fl6-12-45-date-bounds": "ub04_fl6_12_45",
    "med-ub04-fl14-17-admit-discharge": "ub04_fl14_17",
    "med-ub04-fl18-28-condition-codes": "ub04_fl18_28",
    "med-ub04-fl42-47-rev-code-tieout": "ub04_fl42_47",
    "med-ub04-fl48-noncovered-charges": "ub04_fl48_noncov",
    "med-ub04-fl50-55-payer-sequence": "ub04_fl50_55",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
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

# Nullable top-level fields allowed to be explicitly null (not treated as needs_more_data)
NULLABLE_FIELDS: dict[str, frozenset[str]] = {
    "med-cms1500-box9-secondary-policy": frozenset({"box9_subscriber_name", "box9a_policy_group", "box9d_payer_name"}),
    "med-cms1500-box14-16-date-window": frozenset({"box14_date", "box14_qualifier", "box15_date", "box15_qualifier", "box16_from", "box16_through"}),
    "med-cms1500-box17-referring-npi": frozenset({"legacy_17a_qualifier", "legacy_17a_id"}),
    "med-ub04-fl6-12-45-date-bounds": frozenset({"fl12_admit"}),
}

OPTIONAL_FIELDS: dict[str, frozenset[str]] = {
    "med-cms1500-box32-33-facility-npi": frozenset({"facility_entity_type", "billing_entity_type"}),
}

PROGRAMS = frozenset({"Medicare", "Medicaid", "TRICARE", "CHAMPVA", "Group", "FECA", "Other"})
_MBI_RE = re.compile(r"\A[1-9][AC-HJKMNP-RT-Y][0-9AC-HJKMNP-RT-Y][0-9][AC-HJKMNP-RT-Y][0-9AC-HJKMNP-RT-Y][0-9][AC-HJKMNP-RT-Y]{2}[0-9]{2}\Z", re.ASCII)
_TRICARE_RE = re.compile(r"\A[0-9]{9,11}\Z", re.ASCII)
_CHAMPVA_RE = re.compile(r"\A[0-9]{8,9}\Z", re.ASCII)
_FECA_RE = re.compile(r"\A[0-9]{9}\Z", re.ASCII)
_GEN_ID_RE = re.compile(r"\A[A-Z0-9](?:[A-Z0-9-]{2,27}[A-Z0-9])\Z", re.ASCII)
_DATE_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z", re.ASCII)
_ICD10_RE = re.compile(r"\A[A-Z][0-9][0-9AB](?:\.[0-9A-Z]{1,4})?\Z", re.ASCII)
_CPT_HCPCS_RE = re.compile(r"\A(?:[0-9]{5}|[0-9]{4}[A-Z]|[A-V][0-9]{4})\Z", re.ASCII)
_MOD_RE = re.compile(r"\A[A-Z0-9]{2}\Z", re.ASCII)
_ZIP9_RE = re.compile(r"\A([0-9]{5})-?([0-9]{4})\Z", re.ASCII)
_PHONE_RE = re.compile(r"\A([2-9][0-9]{2})-?([2-9][0-9]{2})-?([0-9]{4})\Z", re.ASCII)
_CC_RE = re.compile(r"\A[A-Z0-9]{2}\Z", re.ASCII)
_REV_RE = re.compile(r"\A[0-9]{4}\Z", re.ASCII)

BOX14_QUALS = frozenset({"431", "484"})
BOX15_QUALS = frozenset({"454", "304", "453", "439", "455", "471", "090", "091"})
BOX17_QUALS = frozenset({"DN", "DK", "DQ"})
LEGACY_17A_QUALS = frozenset({"0B", "1G", "G2", "LU"})
DX_SLOT_KEYS = frozenset("ABCDEFGHIJKL")
POS_ALLOW = frozenset({
    "01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
    "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
    "21", "22", "23", "24", "25", "26", "27", "31", "32", "33",
    "34", "41", "42", "49", "50", "51", "52", "53", "54", "55",
    "56", "57", "58", "60", "61", "62", "65", "66", "71", "72", "81", "99",
})
TOB_FREQS = frozenset("01234578ABCDEFGHJKMPQ")
TOB_INPATIENT_FC = frozenset({"11", "12", "18", "21", "22", "28", "41", "82", "86"})
TOB_OUTPATIENT_FC = frozenset({
    "13", "14", "23", "32", "33", "34", "43",
    "71", "72", "73", "74", "75", "76", "77", "78", "79",
    "81", "83", "84", "85", "89",
})
ADMIT_TYPES = frozenset({"1", "2", "3", "4", "5", "9"})
ADMIT_ORIGINS = frozenset({"1", "2", "4", "5", "6", "8", "9", "D", "E", "F"})
NEWBORN_ORIGINS = frozenset({"5", "6"})
DISCHARGE_ALLOW = frozenset({
    "01", "02", "03", "04", "05", "06", "07", "09",
    "20", "21", "30", "40", "41", "42", "43", "50", "51",
    "61", "62", "63", "64", "65", "66", "69", "70",
    "81", "82", "83", "84", "85", "86", "87", "88", "89",
    "90", "91", "92", "93", "94", "95",
})
EXPIRED_STATUSES = frozenset({"20", "40", "41", "42"})
TRANSFER_STATUSES = frozenset({
    "02", "05", "09", "43", "61", "62", "63", "64", "65", "66", "70",
    "82", "85", "88", "89", "90", "91", "92", "93", "94", "95",
})


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _str_in(v: Any, max_len: int = 80) -> str | None:
    if type(v) is not str or len(v) > max_len:
        return None
    return v if all(0x20 <= ord(c) <= 0x7E for c in v) else None


def _iso_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or not _DATE_RE.fullmatch(v):
        return None
    try:
        return date(int(v[0:4]), int(v[5:7]), int(v[8:10]))
    except ValueError:
        return None


def _npi_valid(s: str) -> bool:
    if len(s) != 10 or not s.isascii() or not s.isdigit() or s[0] not in ("1", "2"):
        return False
    digits = [int(c) for c in ("80840" + s)]
    total = 0
    for idx, d in enumerate(reversed(digits)):
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (total % 10) == 0


def _rows_shape_ok(rows: Any, keys: set[str]) -> bool:
    return type(rows) is not list or all(type(r) is dict and set(r.keys()) == keys for r in rows)


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    opt = OPTIONAL_FIELDS.get(tid, frozenset())
    nullable = NULLABLE_FIELDS.get(tid, frozenset())
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(set(req) | opt):
        return _inv(tid, "bad_shape")
    missing = sorted(
        k for k in req
        if (k not in payload) or (payload[k] is None and k not in nullable)
    )
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


def _is_outpt_ancillary_rev(code: str) -> bool:
    n = int(code)
    return (300 <= n <= 499) or (610 <= n <= 639) or (730 <= n <= 759) or (920 <= n <= 929)


# 1. med-cms1500-box1-program-check
def _cms1500_box1(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    progs, iid = d["selected_programs"], d["insured_id"]
    if type(progs) is not list or len(progs) > 16 or _str_in(iid, 64) is None:
        return _inv(tid, "bad_value")
    if not all(_str_in(x, 32) is not None for x in progs):
        return _inv(tid, "bad_value")
    errs: list[str] = []
    single_ok = len(progs) == 1
    if not single_ok:
        errs.append("multi_program")
    prog = progs[0] if single_ok else None
    prog_ok = (prog in PROGRAMS) if prog is not None else False
    if single_ok and not prog_ok:
        errs.append("bad_program")
    id_ok = False
    if prog_ok:
        if prog == "Medicare":
            id_ok = bool(_MBI_RE.fullmatch(iid))
        elif prog == "TRICARE":
            id_ok = bool(_TRICARE_RE.fullmatch(iid))
        elif prog == "CHAMPVA":
            id_ok = bool(_CHAMPVA_RE.fullmatch(iid))
        elif prog == "FECA":
            id_ok = bool(_FECA_RE.fullmatch(iid))
        else:
            id_ok = bool(_GEN_ID_RE.fullmatch(iid))
        if not id_ok:
            errs.append("bad_insured_id")
    return {
        "task_id": tid, "status": "valid",
        "program": prog if prog_ok else None,
        "single_program_ok": single_ok, "program_valid": prog_ok,
        "insured_id_valid": id_ok, "errors": sorted(errs),
        "pass_all": not errs,
    }


# 2. med-cms1500-box9-secondary-policy
def _cms1500_box9_cob(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    flag = d["box11d_other_plan"]
    if type(flag) is not str or flag not in ("Y", "N"):
        return _inv(tid, "bad_value")
    fields = ("box9_subscriber_name", "box9a_policy_group", "box9d_payer_name")
    vals: dict[str, str | None] = {}
    for k in fields:
        v = d[k]
        if v is not None:
            sv = _str_in(v, 80)
            if sv is None:
                return _inv(tid, "bad_value")
            vals[k] = sv.strip()
        else:
            vals[k] = None
    cob = flag == "Y"
    missing_f = sorted(k for k in fields if cob and not vals[k])
    unexp_f = sorted(k for k in fields if (not cob) and bool(vals[k]))
    return {
        "task_id": tid, "status": "valid",
        "cob_expected": cob, "missing_box9_fields": missing_f,
        "unexpected_box9_fields": unexp_f,
        "pass_all": (not missing_f) and (not unexp_f),
    }


# 3. med-cms1500-box14-16-date-window
def _cms1500_box14_16(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sd_raw = d["service_dates"]
    if type(sd_raw) is not list or not (1 <= len(sd_raw) <= 64):
        return _inv(tid, "bad_value")
    sdates: list[date] = []
    for s in sd_raw:
        dt = _iso_date(s)
        if dt is None:
            return _inv(tid, "bad_value")
        sdates.append(dt)
    b14_d = None if d["box14_date"] is None else _iso_date(d["box14_date"])
    b15_d = None if d["box15_date"] is None else _iso_date(d["box15_date"])
    b16_f = None if d["box16_from"] is None else _iso_date(d["box16_from"])
    b16_t = None if d["box16_through"] is None else _iso_date(d["box16_through"])
    if (d["box14_date"] is not None and b14_d is None) or (d["box15_date"] is not None and b15_d is None) or (d["box16_from"] is not None and b16_f is None) or (d["box16_through"] is not None and b16_t is None):
        return _inv(tid, "bad_value")
    q14 = d["box14_qualifier"]
    q15 = d["box15_qualifier"]
    if (q14 is not None and _str_in(q14, 16) is None) or (q15 is not None and _str_in(q15, 16) is None):
        return _inv(tid, "bad_value")
    errs: list[str] = []
    earliest, latest = min(sdates), max(sdates)
    if (b14_d is None) != (q14 is None):
        errs.append("b14_unpaired")
    elif q14 is not None and q14 not in BOX14_QUALS:
        errs.append("b14_bad_qual")
    if b14_d is not None and b14_d > earliest:
        errs.append("b14_after_dos")
    if (b15_d is None) != (q15 is None):
        errs.append("b15_unpaired")
    elif q15 is not None and q15 not in BOX15_QUALS:
        errs.append("b15_bad_qual")
    if b15_d is not None and b15_d > earliest:
        errs.append("b15_after_dos")
    if b16_f is None and b16_t is not None:
        errs.append("b16_no_from")
    elif b16_f is not None and b16_t is not None and b16_f > b16_t:
        errs.append("b16_order")
    return {
        "task_id": tid, "status": "valid",
        "earliest_service_date": earliest.isoformat(), "latest_service_date": latest.isoformat(),
        "errors": sorted(errs), "pass_all": not errs,
    }


# 4. med-cms1500-box17-referring-npi
def _cms1500_box17_npi(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    qual, npi = d["qualifier"], d["npi_17b"]
    lq, lid = d["legacy_17a_qualifier"], d["legacy_17a_id"]
    if _str_in(qual, 16) is None or _str_in(npi, 32) is None:
        return _inv(tid, "bad_value")
    if (lq is not None and _str_in(lq, 16) is None) or (lid is not None and _str_in(lid, 32) is None):
        return _inv(tid, "bad_value")
    errs: list[str] = []
    q_ok = qual in BOX17_QUALS
    if not q_ok:
        errs.append("bad_b17_qual")
    n_ok = _npi_valid(npi)
    if not n_ok:
        errs.append("bad_npi_17b")
    has_lq = lq is not None and bool(lq.strip())
    has_lid = lid is not None and bool(lid.strip())
    leg_ok = True
    if has_lq != has_lid:
        leg_ok = False
        errs.append("b17a_unpaired")
    elif has_lq:
        if lq not in LEGACY_17A_QUALS:
            leg_ok = False
            errs.append("b17a_bad_qual")
        if not all(0x21 <= ord(c) <= 0x7E for c in lid):  # type: ignore[union-attr]
            leg_ok = False
            errs.append("b17a_bad_id")
    return {
        "task_id": tid, "status": "valid",
        "qualifier_valid": q_ok, "npi_valid": n_ok, "legacy_pair_valid": leg_ok,
        "errors": sorted(errs), "pass_all": not errs,
    }


# 5. med-cms1500-box21-dx-pointers
def _cms1500_box21_dx(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ind, slots, lps = d["icd_indicator"], d["dx_slots"], d["line_pointers"]
    if not _rows_shape_ok(lps, {"line_no", "pointers"}):
        return _inv(tid, "bad_shape")
    if _str_in(ind, 8) is None or type(slots) is not dict or not (1 <= len(slots) <= 12) or type(lps) is not list or not (1 <= len(lps) <= 50):
        return _inv(tid, "bad_value")
    if not set(slots.keys()).issubset(DX_SLOT_KEYS):
        return _inv(tid, "bad_value")
    inv_slots: list[str] = []
    code_counts: dict[str, int] = {}
    for k, v in slots.items():
        if _str_in(v, 16) is None:
            return _inv(tid, "bad_value")
        if not _ICD10_RE.fullmatch(v):
            inv_slots.append(k)
        code_counts[v] = code_counts.get(v, 0) + 1
    dup_codes = sorted(c for c, cnt in code_counts.items() if cnt > 1)
    seen_ln: set[int] = set()
    dangling: list[dict[str, Any]] = []
    used: set[str] = set()
    for lp in lps:
        lno = _int_in(lp["line_no"], 1, 999)
        pts = lp["pointers"]
        if lno is None or lno in seen_ln or type(pts) is not list or not (1 <= len(pts) <= 4):
            return _inv(tid, "bad_value")
        seen_ln.add(lno)
        seen_p: set[str] = set()
        for pt in pts:
            if type(pt) is not str or pt not in DX_SLOT_KEYS or pt in seen_p:
                return _inv(tid, "bad_value")
            seen_p.add(pt)
            if pt in slots:
                used.add(pt)
            else:
                dangling.append({"line_no": lno, "pointer": pt})
    dangling.sort(key=lambda x: (x["line_no"], x["pointer"]))
    ind_ok = ind == "0"
    return {
        "task_id": tid, "status": "valid",
        "indicator_ok": ind_ok, "invalid_dx_slots": sorted(inv_slots),
        "duplicate_dx_codes": dup_codes, "dangling_pointers": dangling,
        "used_slots": sorted(used), "unused_slots": sorted(set(slots) - used),
        "pass_all": ind_ok and (not inv_slots) and (not dup_codes) and (not dangling),
    }


# 6. med-cms1500-box24-line-reconcile
def _cms1500_box24_lines(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lns = d["lines"]
    if not _rows_shape_ok(lns, {"line_no", "dos_from", "dos_to", "pos", "cpt_hcpcs", "modifiers", "units_hundredths", "charge_cents", "rendering_npi"}):
        return _inv(tid, "bad_shape")
    b28 = _int_in(d["box28_total_cents"], 0, 10**12)
    if b28 is None or type(lns) is not list or not (1 <= len(lns) <= 50):
        return _inv(tid, "bad_value")
    seen_ln: set[int] = set()
    comp_tot = 0
    inv_nos: list[int] = []
    line_errs: list[dict[str, Any]] = []
    for ln in lns:
        lno = _int_in(ln["line_no"], 1, 999)
        df, dt = _iso_date(ln["dos_from"]), _iso_date(ln["dos_to"])
        pos, cpt, npi = ln["pos"], ln["cpt_hcpcs"], ln["rendering_npi"]
        mods = ln["modifiers"]
        uh = _int_in(ln["units_hundredths"], 1, 10**7)
        chg = _int_in(ln["charge_cents"], 0, 10**11)
        if lno is None or lno in seen_ln or df is None or dt is None or _str_in(pos, 8) is None or _str_in(cpt, 16) is None or _str_in(npi, 32) is None or type(mods) is not list or len(mods) > 4 or not all(_str_in(m, 8) is not None for m in mods) or uh is None or chg is None:
            return _inv(tid, "bad_value")
        seen_ln.add(lno)
        comp_tot += chg
        errs: list[str] = []
        if df > dt:
            errs.append("dos_order")
        if pos not in POS_ALLOW:
            errs.append("bad_pos")
        if not _CPT_HCPCS_RE.fullmatch(cpt):
            errs.append("bad_cpt_hcpcs")
        if len(set(mods)) != len(mods) or any(not _MOD_RE.fullmatch(m) for m in mods):
            errs.append("bad_modifiers")
        if not _npi_valid(npi):
            errs.append("bad_npi")
        if errs:
            inv_nos.append(lno)
            line_errs.append({"line_no": lno, "errors": sorted(errs)})
    line_errs.sort(key=lambda x: x["line_no"])
    tie_ok = comp_tot == b28
    return {
        "task_id": tid, "status": "valid",
        "computed_total_cents": comp_tot, "reported_box28_cents": b28,
        "total_tieout_ok": tie_ok, "invalid_line_nos": sorted(inv_nos),
        "line_errors": line_errs, "pass_all": tie_ok and not inv_nos,
    }


# 7. med-cms1500-box32-33-facility-npi
def _cms1500_box32_33(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fn, fz, bn, bz, bp = d["facility_npi"], d["facility_zip"], d["billing_npi"], d["billing_zip"], d["billing_phone"]
    if any(_str_in(x, 32) is None for x in (fn, fz, bn, bz, bp)):
        return _inv(tid, "bad_value")
    has_fe = "facility_entity_type" in d
    has_be = "billing_entity_type" in d
    if has_fe != has_be:
        return _inv(tid, "bad_value")
    policy_mode = has_fe and has_be
    fe = be = None
    if policy_mode:
        fe, be = d["facility_entity_type"], d["billing_entity_type"]
        if type(fe) is not int or fe not in (1, 2) or type(be) is not int or be not in (1, 2):
            return _inv(tid, "bad_value")
    fn_ok, bn_ok = _npi_valid(fn), _npi_valid(bn)
    dist = fn != bn
    mf = _ZIP9_RE.fullmatch(fz)
    mb = _ZIP9_RE.fullmatch(bz)
    fz_ok = bool(mf) and mf.group(2) != "0000"
    bz_ok = bool(mb) and mb.group(2) != "0000"
    mp = _PHONE_RE.fullmatch(bp)
    bp_ok = bool(mp)
    norm_p = f"({mp.group(1)}) {mp.group(2)}-{mp.group(3)}" if mp else None
    base_ok = fn_ok and bn_ok and fz_ok and bz_ok and bp_ok
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "facility_npi_valid": fn_ok, "billing_npi_valid": bn_ok, "distinct_npis": dist,
        "facility_zip9_valid": fz_ok, "billing_zip9_valid": bz_ok,
        "billing_phone_valid": bp_ok, "normalized_phone": norm_p,
        "pass_all": base_ok,
    }
    if policy_mode:
        both_t2 = (fe == 2) and (be == 2)
        dt2_ok = dist and both_t2
        out["both_type2"] = both_t2
        out["distinct_type2_ok"] = dt2_ok
        out["pass_all"] = base_ok and dt2_ok
    return out


# 9. med-ub04-fl4-type-of-bill-lint
def _ub04_fl4_tob(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tob, mode = d["tob"], d["claim_mode"]
    if _str_in(tob, 16) is None or type(mode) is not str or mode not in ("inpatient", "outpatient"):
        return _inv(tid, "bad_value")
    syn_ok = len(tob) == 4 and tob[0] == "0" and tob[1] in "12345678" and tob[2] in "123456789" and tob[3] in TOB_FREQS
    fc = tob[1:3] if syn_ok else ""
    if fc in TOB_INPATIENT_FC:
        dmode = "inpatient"
    elif fc in TOB_OUTPATIENT_FC:
        dmode = "outpatient"
    else:
        dmode = "unknown"
    compat = syn_ok and (dmode == mode)
    return {
        "task_id": tid, "status": "valid",
        "syntax_valid": syn_ok,
        "facility_digit": tob[1] if syn_ok else None,
        "class_digit": tob[2] if syn_ok else None,
        "frequency_code": tob[3] if syn_ok else None,
        "derived_mode": dmode, "mode_compatible": compat,
        "pass_all": compat,
    }


# 10. med-ub04-fl6-12-45-date-bounds
def _ub04_fl6_12_45(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lns = d["lines"]
    if not _rows_shape_ok(lns, {"line_no", "fl45_dos"}):
        return _inv(tid, "bad_shape")
    f6, t6 = _iso_date(d["fl6_from"]), _iso_date(d["fl6_through"])
    a12 = None if d["fl12_admit"] is None else _iso_date(d["fl12_admit"])
    if f6 is None or t6 is None or (d["fl12_admit"] is not None and a12 is None) or type(lns) is not list or not (1 <= len(lns) <= 64):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    oob: list[int] = []
    for ln in lns:
        lno, dos = _int_in(ln["line_no"], 1, 999), _iso_date(ln["fl45_dos"])
        if lno is None or lno in seen or dos is None:
            return _inv(tid, "bad_value")
        seen.add(lno)
        if not (f6 <= dos <= t6):
            oob.append(lno)
    per_ok = f6 <= t6
    adm_ok = True if a12 is None else (a12 <= t6)
    sdays = (t6 - f6).days if per_ok else 0
    icdays = (sdays + 1) if per_ok else 0
    return {
        "task_id": tid, "status": "valid",
        "period_order_ok": per_ok, "admit_order_ok": adm_ok,
        "out_of_bounds_line_nos": sorted(oob),
        "statement_days": sdays, "inclusive_calendar_days": icdays,
        "pass_all": per_ok and adm_ok and not oob,
    }


# 11. med-ub04-fl14-17-admit-discharge
def _ub04_fl14_17(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    at, ao, ds, tf = d["admit_type"], d["admit_origin"], d["discharge_status"], d["tob_frequency"]
    if any(_str_in(x, 8) is None for x in (at, ao, ds, tf)) or tf not in TOB_FREQS:
        return _inv(tid, "bad_value")
    at_ok = at in ADMIT_TYPES
    ao_ok = (ao in NEWBORN_ORIGINS) if at == "4" else (ao in ADMIT_ORIGINS)
    ds_ok = ds in DISCHARGE_ALLOW
    if tf in ("2", "3"):
        tf_ok = ds == "30"
    elif tf in ("1", "4"):
        tf_ok = ds != "30"
    else:
        tf_ok = True
    return {
        "task_id": tid, "status": "valid",
        "admit_type_valid": at_ok, "admit_origin_valid": ao_ok,
        "discharge_status_valid": ds_ok, "tob_frequency_consistent": tf_ok,
        "is_expired": ds in EXPIRED_STATUSES, "is_transfer": ds in TRANSFER_STATUSES,
        "pass_all": at_ok and ao_ok and ds_ok and tf_ok,
    }


# 12. med-ub04-fl18-28-condition-codes
def _ub04_fl18_28(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    tob, ccs = d["tob"], d["condition_codes"]
    if _str_in(tob, 16) is None or len(tob) != 4 or tob[0] != "0" or tob[1] not in "12345678" or tob[2] not in "123456789" or tob[3] not in TOB_FREQS:
        return _inv(tid, "bad_value")
    if type(ccs) is not list or len(ccs) > 20 or not all(_str_in(c, 8) is not None for c in ccs):
        return _inv(tid, "bad_value")
    slot_ok = len(ccs) <= 11
    inv_c = sorted(set(c for c in ccs if not _CC_RE.fullmatch(c)))
    seen: set[str] = set()
    dups: set[str] = set()
    for c in ccs:
        if c in seen:
            dups.add(c)
        seen.add(c)
    conflicts: list[str] = []
    if "44" in seen and tob[:3] in ("011", "012"):
        conflicts.append("cc44_inpt_tob")
    if any(c in seen for c in ("D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9")) and tob[3] not in ("7", "8"):
        conflicts.append("adj_needs_78")
    if "67" in seen and "68" in seen:
        conflicts.append("cc67_68_excl")
    return {
        "task_id": tid, "status": "valid",
        "slot_count_ok": slot_ok, "invalid_codes": inv_c,
        "duplicate_codes": sorted(dups), "rule_conflicts": sorted(conflicts),
        "pass_all": slot_ok and (not inv_c) and (not dups) and (not conflicts),
    }


# 13. med-ub04-fl42-47-rev-code-tieout
def _ub04_fl42_47(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lns = d["lines"]
    if not _rows_shape_ok(lns, {"line_no", "rev_code", "hcpcs", "units", "charge_cents"}):
        return _inv(tid, "bad_shape")
    mode = d["claim_mode"]
    s0001 = _int_in(d["summary_0001_cents"], 0, 10**12)
    if type(mode) is not str or mode not in ("inpatient", "outpatient") or s0001 is None or type(lns) is not list or not (1 <= len(lns) <= 64):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    comp = 0
    inv_rev: list[int] = []
    miss_hcpcs: list[int] = []
    for ln in lns:
        lno = _int_in(ln["line_no"], 1, 999)
        rc, hc = ln["rev_code"], ln["hcpcs"]
        un, chg = _int_in(ln["units"], 1, 10**7), _int_in(ln["charge_cents"], 0, 10**11)
        if lno is None or lno in seen or _str_in(rc, 8) is None or (hc is not None and _str_in(hc, 16) is None) or un is None or chg is None:
            return _inv(tid, "bad_value")
        seen.add(lno)
        comp += chg
        rc_ok = bool(_REV_RE.fullmatch(rc)) and 100 <= int(rc) <= 999
        if not rc_ok:
            inv_rev.append(lno)
        elif mode == "outpatient" and _is_outpt_ancillary_rev(rc):
            if hc is None or not _CPT_HCPCS_RE.fullmatch(hc):
                miss_hcpcs.append(lno)
        elif hc is not None and hc != "" and not _CPT_HCPCS_RE.fullmatch(hc):
            miss_hcpcs.append(lno)
    tie_ok = comp == s0001
    return {
        "task_id": tid, "status": "valid",
        "computed_total_cents": comp, "summary_0001_cents": s0001,
        "total_tieout_ok": tie_ok, "invalid_rev_line_nos": sorted(inv_rev),
        "missing_hcpcs_line_nos": sorted(miss_hcpcs),
        "pass_all": tie_ok and (not inv_rev) and (not miss_hcpcs),
    }


# 14. med-ub04-fl48-noncovered-charges
def _ub04_fl48_noncov(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    lns = d["lines"]
    if not _rows_shape_ok(lns, {"line_no", "rev_code", "fl47_total_cents", "fl48_noncov_cents"}):
        return _inv(tid, "bad_shape")
    s47 = _int_in(d["summary_0001_fl47_cents"], 0, 10**12)
    s48 = _int_in(d["summary_0001_fl48_cents"], 0, 10**12)
    if s47 is None or s48 is None or type(lns) is not list or not (1 <= len(lns) <= 64):
        return _inv(tid, "bad_value")
    seen: set[int] = set()
    c47 = c48 = 0
    exc: list[int] = []
    for ln in lns:
        lno = _int_in(ln["line_no"], 1, 999)
        rc = ln["rev_code"]
        t47, t48 = _int_in(ln["fl47_total_cents"], 0, 10**11), _int_in(ln["fl48_noncov_cents"], 0, 10**11)
        if lno is None or lno in seen or _str_in(rc, 8) is None or not (_REV_RE.fullmatch(rc) and 100 <= int(rc) <= 999) or t47 is None or t48 is None:
            return _inv(tid, "bad_value")
        seen.add(lno)
        c47 += t47
        c48 += t48
        if t48 > t47:
            exc.append(lno)
    ok47 = c47 == s47
    ok48 = c48 == s48
    return {
        "task_id": tid, "status": "valid",
        "computed_fl47_cents": c47, "computed_fl48_cents": c48,
        "total_covered_cents": c47 - c48,
        "fl47_tieout_ok": ok47, "fl48_tieout_ok": ok48,
        "exceeds_total_line_nos": sorted(exc),
        "pass_all": ok47 and ok48 and not exc,
    }


# 15. med-ub04-fl50-55-payer-sequence
def _ub04_fl50_55(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    payers = d["payers"]
    tot = _int_in(d["total_charges_cents"], 0, 10**12)
    if type(payers) is not dict or set(payers.keys()) != {"A", "B", "C"}:
        return _inv(tid, "bad_shape")
    req_pk = {"payer_name", "roi", "aob", "prior_payment_cents", "estimated_due_cents"}
    for slot in ("A", "B", "C"):
        pv = payers[slot]
        if pv is not None and (type(pv) is not dict or set(pv.keys()) != req_pk):
            return _inv(tid, "bad_shape")
    if tot is None:
        return _inv(tid, "bad_value")
    pop: list[str] = []
    ind_errs: list[str] = []
    t_prior = t_est = 0
    for slot in ("A", "B", "C"):
        pv = payers[slot]
        if pv is None:
            continue
        pn = _str_in(pv["payer_name"], 64)
        roi, aob = pv["roi"], pv["aob"]
        pp = _int_in(pv["prior_payment_cents"], 0, 10**12)
        ed = _int_in(pv["estimated_due_cents"], 0, 10**12)
        if pn is None or not pn.strip() or _str_in(roi, 4) is None or _str_in(aob, 4) is None or pp is None or ed is None:
            return _inv(tid, "bad_value")
        pop.append(slot)
        if roi not in ("Y", "I", "N"):
            ind_errs.append(f"{slot}:bad_roi")
        if aob not in ("Y", "N"):
            ind_errs.append(f"{slot}:bad_aob")
        t_prior += pp
        t_est += ed
    seq_ok = ("A" in pop) and (not ("C" in pop and "B" not in pop))
    exp_rem = tot - t_prior
    bal_ok = t_est == exp_rem
    return {
        "task_id": tid, "status": "valid",
        "populated_slots": pop, "sequence_gap_ok": seq_ok,
        "indicator_errors": sorted(ind_errs),
        "total_prior_payments_cents": t_prior, "total_estimated_due_cents": t_est,
        "expected_remaining_due_cents": exp_rem, "balance_tieout_ok": bal_ok,
        "pass_all": seq_ok and (not ind_errs) and bal_ok,
    }


HANDLERS = {
    "med-cms1500-box1-program-check": _cms1500_box1,
    "med-cms1500-box9-secondary-policy": _cms1500_box9_cob,
    "med-cms1500-box14-16-date-window": _cms1500_box14_16,
    "med-cms1500-box17-referring-npi": _cms1500_box17_npi,
    "med-cms1500-box21-dx-pointers": _cms1500_box21_dx,
    "med-cms1500-box24-line-reconcile": _cms1500_box24_lines,
    "med-cms1500-box32-33-facility-npi": _cms1500_box32_33,
    "med-ub04-fl4-type-of-bill-lint": _ub04_fl4_tob,
    "med-ub04-fl6-12-45-date-bounds": _ub04_fl6_12_45,
    "med-ub04-fl14-17-admit-discharge": _ub04_fl14_17,
    "med-ub04-fl18-28-condition-codes": _ub04_fl18_28,
    "med-ub04-fl42-47-rev-code-tieout": _ub04_fl42_47,
    "med-ub04-fl48-noncovered-charges": _ub04_fl48_noncov,
    "med-ub04-fl50-55-payer-sequence": _ub04_fl50_55,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return json.dumps(pre, sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for med-cms1500-box24-line-reconcile")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        print(f"RENDER_ERROR: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
