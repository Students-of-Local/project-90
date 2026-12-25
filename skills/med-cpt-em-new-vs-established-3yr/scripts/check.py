#!/usr/bin/env python3
"""Clean-room independent verifier for med-cpt-em-new-vs-established-3yr."""
from __future__ import annotations
import re
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "med-cpt-em-new-vs-established-3yr": "med-cpt-em-new-vs-established-3yr",
  "med-cpt-em-time-threshold-check": "med-cpt-em-time-threshold-check",
  "med-cpt-g2211-visit-complexity-audit": "med-cpt-g2211-visit-complexity-audit",
  "med-cpt-hcpcs-annual-code-diff": "med-cpt-hcpcs-annual-code-diff",
  "med-cpt-lab-mo-pathology-81xxx-tier": "med-cpt-lab-mo-pathology-81xxx-tier",
  "med-cpt-mod25-57-global-em-audit": "med-cpt-mod25-57-global-em-audit",
  "med-cpt-mod50-vs-ltrt-mutex-lint": "med-cpt-mod50-vs-ltrt-mutex-lint",
  "med-cpt-mod58-78-79-postop-audit": "med-cpt-mod58-78-79-postop-audit",
  "med-cpt-mod59-to-xepsu-upgrade": "med-cpt-mod59-to-xepsu-upgrade",
  "med-cpt-mod76-77-repeat-npi-audit": "med-cpt-mod76-77-repeat-npi-audit",
  "med-cpt-modifier-91-vs-76-lab-vs-diag": "med-cpt-modifier-91-vs-76-lab-vs-diag",
  "med-cpt-modifier-95-gt-gq-fs-audit": "med-cpt-modifier-95-gt-gq-fs-audit",
  "med-cpt-modifier-gq-gt-93-tele-pair": "med-cpt-modifier-gq-gt-93-tele-pair",
  "med-cpt-modifier-pricing-seq-sort": "med-cpt-modifier-pricing-seq-sort",
  "med-cpt-modifier-qw-clia-waived": "med-cpt-modifier-qw-clia-waived",
  "med-hipaa-breach-60day-clock-calc": "med-hipaa-breach-60day-clock-calc",
  "med-hipaa-disclosure-accounting-6yr": "med-hipaa-disclosure-accounting-6yr",
  "med-hipaa-fax-misdirected-log-triage": "med-hipaa-fax-misdirected-log-triage",
  "med-hipaa-media-destruction-cert-tie": "med-hipaa-media-destruction-cert-tie",
  "med-hipaa-right-of-access-30d-sla": "med-hipaa-right-of-access-30d-sla"
}
REQ_FIELDS = {
  "med-cpt-em-new-vs-established-3yr": [
    "patient_id",
    "tin",
    "taxonomy",
    "date",
    "cpt",
    "prior_dates"
  ],
  "med-cpt-em-time-threshold-check": [
    "cpt",
    "minutes"
  ],
  "med-cpt-g2211-visit-complexity-audit": [
    "cpt",
    "g2211",
    "modifier25",
    "payer"
  ],
  "med-cpt-hcpcs-annual-code-diff": [
    "prior",
    "new"
  ],
  "med-cpt-lab-mo-pathology-81xxx-tier": [
    "cpt",
    "zcode",
    "gene_count",
    "tier2_code"
  ],
  "med-cpt-mod25-57-global-em-audit": [
    "cpt",
    "global_indicator",
    "em_modifier"
  ],
  "med-cpt-mod50-vs-ltrt-mutex-lint": [
    "cpt",
    "modifiers",
    "units"
  ],
  "med-cpt-mod58-78-79-postop-audit": [
    "cpt",
    "global_days",
    "days_since",
    "modifiers"
  ],
  "med-cpt-mod59-to-xepsu-upgrade": [
    "cpt",
    "modifier",
    "distinct_session",
    "distinct_site",
    "distinct_npi",
    "non_overlapping"
  ],
  "med-cpt-mod76-77-repeat-npi-audit": [
    "cpt",
    "dos",
    "prior_dos",
    "npi",
    "prior_npi",
    "modifier"
  ],
  "med-cpt-modifier-91-vs-76-lab-vs-diag": [
    "cpt",
    "modifier"
  ],
  "med-cpt-modifier-95-gt-gq-fs-audit": [
    "modifier",
    "modality"
  ],
  "med-cpt-modifier-gq-gt-93-tele-pair": [
    "modifier",
    "pos",
    "system"
  ],
  "med-cpt-modifier-pricing-seq-sort": [
    "line_no",
    "mods"
  ],
  "med-cpt-modifier-qw-clia-waived": [
    "specimen_no",
    "cert_type",
    "cpt",
    "modifier",
    "service_date"
  ],
  "med-hipaa-breach-60day-clock-calc": [
    "discovery_date",
    "affected_residents"
  ],
  "med-hipaa-disclosure-accounting-6yr": [
    "disclosure_date",
    "purpose"
  ],
  "med-hipaa-fax-misdirected-log-triage": [
    "fax_number",
    "directory_faxes",
    "misdirected"
  ],
  "med-hipaa-media-destruction-cert-tie": [
    "asset_serials",
    "destruction_serials",
    "wipe_method"
  ],
  "med-hipaa-right-of-access-30d-sla": [
    "request_date",
    "extension_documented",
    "fee_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-cpt-em-new-vs-established-3yr": [
    "cpt",
    "date",
    "patient_id",
    "prior_dates",
    "taxonomy",
    "tin"
  ],
  "med-cpt-em-time-threshold-check": [
    "addon",
    "addon_units",
    "cpt",
    "minutes"
  ],
  "med-cpt-g2211-visit-complexity-audit": [
    "cpt",
    "g2211",
    "modifier25",
    "payer"
  ],
  "med-cpt-hcpcs-annual-code-diff": [
    "new",
    "prior"
  ],
  "med-cpt-lab-mo-pathology-81xxx-tier": [
    "cpt",
    "gene_count",
    "tier2_code",
    "zcode"
  ],
  "med-cpt-mod25-57-global-em-audit": [
    "cpt",
    "em_modifier",
    "global_indicator"
  ],
  "med-cpt-mod50-vs-ltrt-mutex-lint": [
    "cpt",
    "modifiers",
    "units"
  ],
  "med-cpt-mod58-78-79-postop-audit": [
    "cpt",
    "days_since",
    "global_days",
    "modifiers"
  ],
  "med-cpt-mod59-to-xepsu-upgrade": [
    "cpt",
    "distinct_npi",
    "distinct_session",
    "distinct_site",
    "modifier",
    "non_overlapping"
  ],
  "med-cpt-mod76-77-repeat-npi-audit": [
    "cpt",
    "dos",
    "modifier",
    "npi",
    "prior_dos",
    "prior_npi"
  ],
  "med-cpt-modifier-91-vs-76-lab-vs-diag": [
    "cpt",
    "modifier"
  ],
  "med-cpt-modifier-95-gt-gq-fs-audit": [
    "modality",
    "modifier"
  ],
  "med-cpt-modifier-gq-gt-93-tele-pair": [
    "modifier",
    "pos",
    "system"
  ],
  "med-cpt-modifier-pricing-seq-sort": [
    "line_no",
    "mods"
  ],
  "med-cpt-modifier-qw-clia-waived": [
    "cert_type",
    "cpt",
    "modifier",
    "service_date",
    "specimen_no"
  ],
  "med-hipaa-breach-60day-clock-calc": [
    "affected_residents",
    "discovery_date"
  ],
  "med-hipaa-disclosure-accounting-6yr": [
    "disclosure_date",
    "purpose"
  ],
  "med-hipaa-fax-misdirected-log-triage": [
    "directory_faxes",
    "fax_number",
    "misdirected"
  ],
  "med-hipaa-media-destruction-cert-tie": [
    "asset_serials",
    "destruction_serials",
    "wipe_method"
  ],
  "med-hipaa-right-of-access-30d-sla": [
    "extension_documented",
    "fee_cents",
    "request_date"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def chk_em_new_est_3yr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("patient_id", "tin", "taxonomy", "date", "cpt", "prior_dates")
        missing = [k for k in keys if (k not in d or d[k] is None)]
        if missing:
            return u.need(tid, missing)
        a = u.str_id(d["patient_id"])
        b = u.str_id(d["tin"])
        c = u.str_id(d["taxonomy"])
        if a is None:
            return u.inv(tid, "bad_patient_id")
        if b is None:
            return u.inv(tid, "bad_tin")
        if c is None:
            return u.inv(tid, "bad_taxonomy")
        when = u.parse_date(d["date"])
        if when is None:
            return u.inv(tid, "bad_date")
        code = u.str_id(d["cpt"])
        allowed_new = ("99202", "99203", "99204", "99205")
        allowed_est = ("99211", "99212", "99213", "99214", "99215")
        if code is None or (code not in allowed_new and code not in allowed_est):
            return u.inv(tid, "bad_cpt")
        hist = d["prior_dates"]
        if not isinstance(hist, list):
            return u.inv(tid, "bad_prior_dates")
        if len(hist) > 64:
            return u.inv(tid, "too_many_prior_dates")
        dates = []
        for entry in hist:
            if not isinstance(entry, str):
                return u.inv(tid, "bad_prior_date")
            dt = u.parse_date(entry)
            if dt is None:
                return u.inv(tid, "bad_prior_date")
            dates.append(dt)
        uniq = set(dates)
        est = False
        for dt in uniq:
            diff = (when - dt).days
            if 0 <= diff <= 1095:
                est = True
                break
        viol = False
        if code in allowed_new and est:
            viol = True
        return {"task_id": tid, "status": "valid", "established": est, "violation": viol, "window_days": 1095}

    def chk_em_time_threshold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("cpt", "minutes") if (k not in d or d[k] is None)]
        if missing:
            return u.need(tid, missing)
        code = u.str_id(d["cpt"])
        floor_map = {"99202": 15, "99203": 30, "99204": 45, "99205": 60, "99212": 10, "99213": 20, "99214": 30, "99215": 40, "99221": 40, "99222": 55, "99223": 75, "99231": 25, "99232": 35, "99233": 50}
        if code is None or code not in floor_map:
            return u.inv(tid, "bad_cpt")
        mins = u.int_in(d["minutes"], 0, 1440)
        if mins is None:
            return u.inv(tid, "bad_minutes")
        raw_addon = d.get("addon")
        if raw_addon is None:
            addon = "none"
        else:
            addon = u.str_id(raw_addon)
            if addon not in ("none", "99417", "G2212"):
                return u.inv(tid, "bad_addon")
        raw_units = d.get("addon_units")
        if raw_units is None:
            units = 0
        else:
            units = u.int_in(raw_units, 0, 100)
            if units is None:
                return u.inv(tid, "bad_addon_units")
        meet = mins >= floor_map[code]
        expected = 0
        if addon == "none":
            aok = units == 0
        elif code == "99205" or code == "99215":
            cap = 74 if code == "99205" else 54
            extra = mins - cap
            if extra > 0:
                expected = (extra + 14) // 15
            aok = expected > 0 and units == expected
        else:
            aok = False
        return {"task_id": tid, "status": "valid", "meets_threshold": meet, "expected_addon_units": expected, "addon_ok": aok, "ok": bool(meet and aok)}

    def chk_g2211_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("cpt", "g2211", "modifier25", "payer") if (k not in d or d[k] is None)]
        if missing:
            return u.need(tid, missing)
        code = u.str_id(d["cpt"])
        valid_codes = ("99202", "99203", "99204", "99205", "99211", "99212", "99213", "99214", "99215")
        if code is None or code not in valid_codes:
            return u.inv(tid, "bad_cpt")
        present_flag = u.int_in(d["g2211"], 0, 1)
        if present_flag is None:
            return u.inv(tid, "bad_g2211")
        mod_flag = u.int_in(d["modifier25"], 0, 1)
        if mod_flag is None:
            return u.inv(tid, "bad_modifier25")
        payer = u.str_id(d["payer"])
        if payer not in ("medicare", "commercial"):
            return u.inv(tid, "bad_payer")
        has = present_flag == 1
        allowed = True
        if has:
            allowed = (payer == "medicare" and mod_flag == 0)
        return {"task_id": tid, "status": "valid", "allowed": allowed, "violation": bool(has and not allowed), "g2211_present": has}

    def chk_cpt_hcpcs_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("prior", "new") if (k not in d or d[k] is None)]
        if missing:
            return u.need(tid, missing)
        tables = {}
        for label in ("prior", "new"):
            rows = d[label]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_" + label)
            if len(rows) > 64:
                return u.inv(tid, "too_many_" + label)
            table = {}
            for row in rows:
                if not isinstance(row, str):
                    return u.inv(tid, "bad_entry")
                fields = row.split("|")
                if len(fields) != 3:
                    return u.inv(tid, "bad_entry")
                code = u.str_id(fields[0])
                desc = u.str_id(fields[1])
                xw = u.str_id(fields[2])
                if code is None or desc is None or xw is None:
                    return u.inv(tid, "bad_entry")
                if code in table:
                    return u.inv(tid, "duplicate_code")
                table[code] = (desc, xw)
            tables[label] = table
        old = tables["prior"]
        cur = tables["new"]
        added = sorted([k for k in cur if k not in old])
        deleted = sorted([k for k in old if k not in cur])
        revised = []
        crossed = []
        for k in sorted(old):
            if k in cur and old[k][0] != cur[k][0]:
                revised.append(k)
            if k in cur and old[k][1] != cur[k][1]:
                crossed.append(k)
        return {"task_id": tid, "status": "valid", "added": added, "deleted": deleted, "descriptor_revised": revised, "crosswalked": crossed, "added_count": len(added), "deleted_count": len(deleted), "descriptor_revised_count": len(revised), "crosswalked_count": len(crossed)}

    def chk_mol_path_tier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("cpt", "zcode", "gene_count", "tier2_code") if (k not in d or d[k] is None)]
        if missing:
            return u.need(tid, missing)
        digits = "0123456789"
        code = u.str_id(d["cpt"])
        if code is None or len(code) != 5 or any(ch not in digits for ch in code):
            return u.inv(tid, "bad_cpt")
        n = int(code)
        is_t1 = 81161 <= n <= 81383
        is_t2 = 81400 <= n <= 81408
        if not (is_t1 or is_t2):
            return u.inv(tid, "bad_cpt")
        z = u.str_id(d["zcode"])
        if z is None or len(z) < 5 or len(z) > 7 or z[0] != "Z" or any(ch not in digits for ch in z[1:]):
            return u.inv(tid, "bad_zcode")
        count = u.int_in(d["gene_count"], 1, 500)
        if count is None:
            return u.inv(tid, "bad_gene_count")
        t2 = u.str_id(d["tier2_code"])
        if t2 is None or len(t2) != 5 or any(ch not in digits for ch in t2):
            return u.inv(tid, "bad_tier2")
        t2num = int(t2)
        if not (81400 <= t2num <= 81408):
            return u.inv(tid, "bad_tier2")
        if count <= 1:
            expected = "81400"
        elif count == 2:
            expected = "81401"
        elif count == 3:
            expected = "81402"
        elif count <= 5:
            expected = "81403"
        elif count <= 7:
            expected = "81404"
        elif count <= 10:
            expected = "81405"
        elif count <= 15:
            expected = "81406"
        elif count <= 25:
            expected = "81407"
        else:
            expected = "81408"
        matched = (t2 == expected) and ((not is_t2) or n == t2num)
        return {"task_id": tid, "status": "valid", "expected_tier2": expected, "match": matched, "cpt_tier": 1 if is_t1 else 2}

    CHECK_FNS = {
        "med-cpt-em-new-vs-established-3yr": chk_em_new_est_3yr,
        "med-cpt-em-time-threshold-check": chk_em_time_threshold,
        "med-cpt-g2211-visit-complexity-audit": chk_g2211_audit,
        "med-cpt-hcpcs-annual-code-diff": chk_cpt_hcpcs_diff,
        "med-cpt-lab-mo-pathology-81xxx-tier": chk_mol_path_tier,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_mod25(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "global_indicator", "em_modifier")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        gi = u.str_id(d["global_indicator"], 80)
        em = u.str_id(d["em_modifier"], 80)
        if gi is None or em is None:
            return u.inv(tid, "bad_field")
        if gi == "000":
            days, need_mod = 0, "25"
        elif gi == "010":
            days, need_mod = 10, "25"
        elif gi == "090":
            days, need_mod = 90, "57"
        else:
            return u.inv(tid, "bad_field")
        if em != "25" and em != "57":
            return u.inv(tid, "bad_field")
        if em != need_mod:
            return u.inv(tid, "modifier_mismatch")
        return {"task_id": tid, "status": "valid", "global_days": days}

    def fn_check_mod50(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "modifiers", "units")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        raw = d["modifiers"]
        if type(raw) is not list:
            return u.inv(tid, "bad_field")
        vals = []
        for item in raw:
            if type(item) is not str:
                return u.inv(tid, "bad_field")
            s = u.str_id(item, 20)
            if s is None:
                return u.inv(tid, "bad_field")
            vals.append(s)
        mods = set(vals)
        units = u.int_in(d["units"], 1, 999)
        if units is None:
            return u.inv(tid, "bad_field")
        has50 = "50" in mods
        if has50 and bool({"LT", "RT"} & mods):
            return u.inv(tid, "mod50_lt_rt_conflict")
        if has50 and units > 1:
            return u.inv(tid, "mod50_units_not_one")
        return {"task_id": tid, "status": "valid", "bilateral": has50}

    def fn_check_postop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "global_days", "days_since", "modifiers")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        gd = u.int_in(d["global_days"], 0, 365)
        ds = u.int_in(d["days_since"], 0, 365)
        if gd is None or ds is None or (gd != 10 and gd != 90):
            return u.inv(tid, "bad_field")
        raw = d["modifiers"]
        if type(raw) is not list:
            return u.inv(tid, "bad_field")
        vals = []
        for item in raw:
            if type(item) is not str:
                return u.inv(tid, "bad_field")
            s = u.str_id(item, 20)
            if s is None:
                return u.inv(tid, "bad_field")
            vals.append(s)
        mods = set(vals)
        post = set()
        for m in mods:
            if m == "58" or m == "78" or m == "79":
                post.add(m)
        in_win = ds <= gd
        if in_win and not post:
            return u.inv(tid, "missing_postop_modifier")
        if in_win and len(post) > 1:
            return u.inv(tid, "conflicting_postop_modifiers")
        if in_win and bool(mods & {"25", "57"}):
            return u.inv(tid, "conflicting_postop_modifiers")
        if (not in_win) and post:
            return u.inv(tid, "postop_outside_window")
        return {"task_id": tid, "status": "valid", "in_window": in_win, "postop_count": len(post)}

    def fn_check_mod59(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "modifier", "distinct_session", "distinct_site", "distinct_npi", "non_overlapping")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        mod = u.str_id(d["modifier"], 20)
        if mod is None:
            return u.inv(tid, "bad_field")
        ds = d["distinct_session"]
        dsite = d["distinct_site"]
        dnpi = d["distinct_npi"]
        nonov = d["non_overlapping"]
        if type(ds) is not bool or type(dsite) is not bool or type(dnpi) is not bool or type(nonov) is not bool:
            return u.inv(tid, "bad_field")
        if mod != "59":
            return u.inv(tid, "bad_field")
        sel = None
        if ds:
            sel = "XE"
        elif dsite:
            sel = "XS"
        elif dnpi:
            sel = "XP"
        elif nonov:
            sel = "XU"
        if sel is None:
            return u.inv(tid, "no_distinct_basis")
        return {"task_id": tid, "status": "valid", "selected_modifier": sel}

    def fn_check_mod76(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "dos", "prior_dos", "npi", "prior_npi", "modifier")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cpt = u.str_id(d["cpt"], 80)
        npi = u.str_id(d["npi"], 80)
        pnpi = u.str_id(d["prior_npi"], 80)
        mod = u.str_id(d["modifier"], 20)
        if cpt is None or npi is None or pnpi is None or mod is None:
            return u.inv(tid, "bad_field")
        a = d["dos"]
        b = d["prior_dos"]
        if type(a) is not str or type(b) is not str:
            return u.inv(tid, "bad_field")
        da = u.parse_date(a)
        db = u.parse_date(b)
        if da is None or db is None:
            return u.inv(tid, "bad_field")
        if da != db:
            return u.inv(tid, "not_same_dos")
        same = npi == pnpi
        expected = "76" if same else "77"
        if mod != expected:
            return u.inv(tid, "modifier_mismatch")
        return {"task_id": tid, "status": "valid", "same_npi": same}

    CHECK_FNS = {
        "med-cpt-mod25-57-global-em-audit": fn_check_mod25,
        "med-cpt-mod50-vs-ltrt-mutex-lint": fn_check_mod50,
        "med-cpt-mod58-78-79-postop-audit": fn_check_postop,
        "med-cpt-mod59-to-xepsu-upgrade": fn_check_mod59,
        "med-cpt-mod76-77-repeat-npi-audit": fn_check_mod76,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_mod91(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("cpt", "modifier"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        v1 = d.get("cpt")
        v2 = d.get("modifier")
        if not isinstance(v1, str) or not isinstance(v2, str):
            return u.inv(tid, "invalid_input")
        c = u.str_id(v1, cap=80)
        m = u.str_id(v2, cap=80)
        if c is None or m is None:
            return u.inv(tid, "invalid_input")
        if not (u.digits(c) and len(c) == 5):
            return u.inv(tid, "invalid_input")
        if m not in ("91", "76", "77"):
            return u.inv(tid, "invalid_input")
        code = int(c)
        is_lab = code >= 80047 and code <= 89398
        ok = (is_lab and m == "91") or ((not is_lab) and (m == "76" or m == "77"))
        if not ok:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "lab": is_lab}

    def fn_check_telehealth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("modifier", "modality"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        v1 = d.get("modifier")
        v2 = d.get("modality")
        if not isinstance(v1, str) or not isinstance(v2, str):
            return u.inv(tid, "invalid_input")
        mod = u.str_id(v1, cap=80)
        modality = u.str_id(v2, cap=80)
        if mod is None or modality is None:
            return u.inv(tid, "invalid_input")
        mapping = {
            "95": "video",
            "GT": "video",
            "GQ": "store_forward",
            "G0": "telestroke",
            "FS": "facility",
            "FR": "home",
        }
        if mod not in mapping or modality != mapping[mod]:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "asynchronous": mod == "GQ"}

    def fn_check_tele_pair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("modifier", "pos", "system"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        v1 = d.get("modifier")
        v2 = d.get("pos")
        v3 = d.get("system")
        if not isinstance(v1, str) or not isinstance(v2, str) or not isinstance(v3, str):
            return u.inv(tid, "invalid_input")
        mod = u.str_id(v1, cap=80)
        pos = u.str_id(v2, cap=80)
        system = u.str_id(v3, cap=80)
        if mod is None or pos is None or system is None:
            return u.inv(tid, "invalid_input")
        if system == "ama":
            allowed = mod == "93" or mod == "95"
        elif system == "medicare":
            allowed = mod == "FQ" or mod == "95" or mod == "GT" or mod == "G0"
        else:
            allowed = False
        if not allowed:
            return u.inv(tid, "invalid_input")
        if not (pos == "02" or pos == "10"):
            return u.inv(tid, "invalid_input")
        audio_only = mod == "93" or mod == "FQ"
        if audio_only and pos != "10":
            return u.inv(tid, "invalid_input")
        if mod == "G0" and pos != "02":
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "audio_only": audio_only}

    def fn_check_mod_sort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("line_no", "mods"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        raw_line = d.get("line_no")
        if not isinstance(raw_line, int) or isinstance(raw_line, bool):
            return u.inv(tid, "invalid_input")
        if u.int_in(raw_line, 1, 9999) is None:
            return u.inv(tid, "invalid_input")
        mods = d.get("mods")
        if not isinstance(mods, list):
            return u.inv(tid, "invalid_input")
        if len(mods) == 0 or len(mods) > 4:
            return u.inv(tid, "invalid_input")
        items = []
        for entry in mods:
            if not isinstance(entry, str):
                return u.inv(tid, "invalid_input")
            val = u.str_id(entry, cap=8)
            if val is None:
                return u.inv(tid, "invalid_input")
            if not val.isalnum() or val != val.upper():
                return u.inv(tid, "invalid_input")
            items.append(val)
        pricing = ("26", "TC", "50", "51", "52", "53", "54", "55", "78", "79", "80")
        out = []
        for m in items:
            if m in pricing:
                out.append(m)
        for m in items:
            if m not in pricing:
                out.append(m)
        return {"task_id": tid, "status": "valid", "sorted": out}

    def fn_check_clia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("specimen_no", "cert_type", "cpt", "modifier", "service_date"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        raw_spec = d.get("specimen_no")
        if not isinstance(raw_spec, int) or isinstance(raw_spec, bool):
            return u.inv(tid, "invalid_input")
        if u.int_in(raw_spec, 1, 9999) is None:
            return u.inv(tid, "invalid_input")
        v_cert = d.get("cert_type")
        v_cpt = d.get("cpt")
        v_mod = d.get("modifier")
        v_date = d.get("service_date")
        if not isinstance(v_cert, str) or not isinstance(v_cpt, str) or not isinstance(v_mod, str) or not isinstance(v_date, str):
            return u.inv(tid, "invalid_input")
        cert = u.str_id(v_cert, cap=80)
        cpt = u.str_id(v_cpt, cap=80)
        mod = u.str_id(v_mod, cap=80)
        svc = u.parse_date(v_date)
        if cert is None or cpt is None or mod is None or svc is None:
            return u.inv(tid, "invalid_input")
        if not (u.digits(cpt) and len(cpt) == 5):
            return u.inv(tid, "invalid_input")
        waived = ("81002", "82270", "82947", "83036", "87880", "87804", "87426", "80305")
        if cert != "W" or mod != "QW" or cpt not in waived:
            return u.inv(tid, "invalid_input")
        if not (svc.year == 2026 and svc.month >= 10 and svc.month <= 12):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "quarter": "2026Q4"}

    CHECK_FNS = {
        "med-cpt-modifier-91-vs-76-lab-vs-diag": fn_check_mod91,
        "med-cpt-modifier-95-gt-gq-fs-audit": fn_check_telehealth,
        "med-cpt-modifier-gq-gt-93-tele-pair": fn_check_tele_pair,
        "med-cpt-modifier-pricing-seq-sort": fn_check_mod_sort,
        "med-cpt-modifier-qw-clia-waived": fn_check_clia,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_breach(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        needs = []
        for field in ("discovery_date", "affected_residents"):
            if field not in d or d.get(field) is None:
                needs.append(field)
        if len(needs) > 0:
            return u.need(tid, needs)
        found = u.parse_date(d.get("discovery_date"))
        if found is None:
            return u.inv(tid, "bad_date")
        count = u.int_in(d.get("affected_residents"), 0, 100000000)
        if count is None:
            return u.inv(tid, "bad_count")
        due = found + timedelta(days=60)
        big = count >= 500
        out = {}
        out["task_id"] = tid
        out["status"] = "valid"
        out["discovery_date"] = found.isoformat()
        out["deadline_60d"] = due.isoformat()
        out["affected_residents"] = count
        out["threshold_ge_500"] = big
        out["state_media_alert"] = big
        out["hhs_annual_log"] = not big
        return out

    def fn_check_disclosure(tid, d, u):
        from datetime import date
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("disclosure_date", "purpose"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(d.get("disclosure_date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        purpose = u.str_id(d.get("purpose"), 40)
        allowed = ("treatment", "payment", "operations", "public_health", "legal")
        if purpose is None or purpose not in allowed:
            return u.inv(tid, "bad_purpose")
        exempt = purpose in ("treatment", "payment", "operations")
        year = dt.year + 6
        try:
            retain = date(year, dt.month, dt.day)
        except ValueError:
            retain = date(year, 2, 28)
        return {
            "task_id": tid,
            "status": "valid",
            "disclosure_date": dt.isoformat(),
            "retain_until": retain.isoformat(),
            "tpo_exempt": exempt,
            "accounting_required": (not exempt),
            "retention_years": 6,
        }

    def fn_check_fax(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        absent = []
        for k in ("fax_number", "directory_faxes", "misdirected"):
            if k not in d or d.get(k) is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        fax = u.str_id(d.get("fax_number"), 40)
        if fax is None:
            return u.inv(tid, "bad_fax")
        listing = d.get("directory_faxes")
        if type(listing) is not list:
            return u.inv(tid, "bad_directory")
        known = set()
        for entry in listing:
            val = u.str_id(entry, 40)
            if val is None:
                return u.inv(tid, "bad_directory")
            known.add(val)
        flag = u.csv_bool(d.get("misdirected"))
        if flag is None:
            return u.inv(tid, "bad_misdirected")
        match = fax in known
        return {
            "task_id": tid,
            "status": "valid",
            "fax_verified": match,
            "unverified_ad_hoc": not match,
            "misdirected": flag,
            "breach_assessment_required": flag,
        }

    def fn_check_destruction(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("asset_serials", "destruction_serials", "wipe_method"):
            if k not in d or d.get(k) is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        raw_assets = d.get("asset_serials")
        if type(raw_assets) is not list:
            return u.inv(tid, "bad_asset_serials")
        asset_set = set()
        for element in raw_assets:
            sid = u.str_id(element, 60)
            if sid is None:
                return u.inv(tid, "bad_asset_serials")
            asset_set.add(sid)
        raw_certs = d.get("destruction_serials")
        if type(raw_certs) is not list:
            return u.inv(tid, "bad_destruction_serials")
        cert_set = set()
        for element in raw_certs:
            sid = u.str_id(element, 60)
            if sid is None:
                return u.inv(tid, "bad_destruction_serials")
            cert_set.add(sid)
        method = u.str_id(d.get("wipe_method"), 20)
        if method is None or method not in ("clear", "purge", "crypto_erase"):
            return u.inv(tid, "bad_wipe_method")
        lacking = asset_set - cert_set
        surplus = cert_set - asset_set
        gaps = len(lacking) + len(surplus)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": len(asset_set),
            "certificate_count": len(cert_set),
            "missing_certificate_count": len(lacking),
            "unmatched_certificate_count": len(surplus),
            "gap_count": gaps,
            "zero_gap": gaps == 0,
            "nist_800_88_method": method,
        }

    def fn_check_roi(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("request_date", "extension_documented", "fee_cents"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        req_date = u.parse_date(d.get("request_date"))
        if req_date is None:
            return u.inv(tid, "bad_date")
        ext = u.csv_bool(d.get("extension_documented"))
        if ext is None:
            return u.inv(tid, "bad_extension")
        fee = u.int_in(d.get("fee_cents"), 0, 100000000)
        if fee is None:
            return u.inv(tid, "bad_fee")
        first_due = req_date + timedelta(days=30)
        deadline = first_due + timedelta(days=30) if ext else first_due
        return {
            "task_id": tid,
            "status": "valid",
            "request_date": req_date.isoformat(),
            "deadline": deadline.isoformat(),
            "extension_used": ext,
            "total_days": 60 if ext else 30,
            "fee_cents": fee,
            "fee_cap_cents": 650,
            "fee_within_cap": fee <= 650,
            "fee_cap_exceeded": fee > 650,
        }

    CHECK_FNS = {
        "med-hipaa-breach-60day-clock-calc": fn_check_breach,
        "med-hipaa-disclosure-accounting-6yr": fn_check_disclosure,
        "med-hipaa-fax-misdirected-log-triage": fn_check_fax,
        "med-hipaa-media-destruction-cert-tie": fn_check_destruction,
        "med-hipaa-right-of-access-30d-sla": fn_check_roi,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Office E/M 99202-99205 vs 99211-99215 3-year same-specialty TIN check": "med-cpt-em-new-vs-established-3yr",
  "Time-based 2021/2023 AMA E/M outpatient/inpatient CPT vs logged minutes": "med-cpt-em-time-threshold-check",
  "Medicare G2211 visit complexity add-on vs modifier 25 & 99202-99215 check": "med-cpt-g2211-visit-complexity-audit",
  "Annual AMA CPT & CMS HCPCS Level II quarterly release delta classifier": "med-cpt-hcpcs-annual-code-diff",
  "Molecular pathology Tier-1 (81161-81383) vs Tier-2 (81400-81408) & Z-code": "med-cpt-lab-mo-pathology-81xxx-tier",
  "Same-day E/M + surgical procedure CPT claims to mod 25 (0/10d) vs 57 (90d)": "med-cpt-mod25-57-global-em-audit",
  "Bilateral modifier 50 vs anatomical LT/RT conflict & unit=1 audit": "med-cpt-mod50-vs-ltrt-mutex-lint",
  "Post-op surgical CPTs inside 10/90d global window to 58/78/79 modifier check": "med-cpt-mod58-78-79-postop-audit",
  "Generic modifier 59 lines + encounter metadata to XE/XS/XP/XU selector": "med-cpt-mod59-to-xepsu-upgrade",
  "Repeat procedure modifier 76 vs 77 rendering-NPI parity & timestamp audit": "med-cpt-mod76-77-repeat-npi-audit",
  "Same-day repeat test modifier 91 (8xxxx lab) vs 76/77 (imaging/cardiology)": "med-cpt-modifier-91-vs-76-lab-vs-diag",
  "Telehealth modifiers 95/GT/GQ/G0/FS/FR site-and-asynchronous validator": "med-cpt-modifier-95-gt-gq-fs-audit",
  "Telehealth CPT modifier 93/95/GT/FQ pairing against POS 02/10 rules": "med-cpt-modifier-gq-gt-93-tele-pair",
  "4-slot claim line CPT modifiers to pricing-first canonical order sorter": "med-cpt-modifier-pricing-seq-sort",
  "CMS CLIA-waived test list vs CPT modifier QW enforcement & date window": "med-cpt-modifier-qw-clia-waived",
  "HIPAA Breach Notification (45 CFR 164.404-408) 60-day & >=500 threshold": "med-hipaa-breach-60day-clock-calc",
  "HIPAA Accounting of Disclosures (45 CFR 164.528) 6-year log & TPO filter": "med-hipaa-disclosure-accounting-6yr",
  "Clinic outbound medical-records fax log vs recipient verification audit": "med-hipaa-fax-misdirected-log-triage",
  "Retired medical-device/server asset disposal log vs NIST 800-88 wipe log": "med-hipaa-media-destruction-cert-tie",
  "Patient ROI / HIPAA Right-of-Access (45 CFR 164.524) 30-day & fee cap": "med-hipaa-right-of-access-30d-sla"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
    ap = argparse.ArgumentParser()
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
