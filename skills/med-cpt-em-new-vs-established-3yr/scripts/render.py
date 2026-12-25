#!/usr/bin/env python3
"""Deterministic renderer for med-cpt-em-new-vs-established-3yr."""
from __future__ import annotations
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
import sys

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
    def fn_em_new_est_3yr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("patient_id", "tin", "taxonomy", "date", "cpt", "prior_dates")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["patient_id"]) is None:
            return u.inv(tid, "bad_patient_id")
        if u.str_id(d["tin"]) is None:
            return u.inv(tid, "bad_tin")
        if u.str_id(d["taxonomy"]) is None:
            return u.inv(tid, "bad_taxonomy")
        svc = u.parse_date(d["date"])
        if svc is None:
            return u.inv(tid, "bad_date")
        cpt = u.str_id(d["cpt"])
        new_codes = {"99202", "99203", "99204", "99205"}
        est_codes = {"99211", "99212", "99213", "99214", "99215"}
        if cpt is None or (cpt not in new_codes and cpt not in est_codes):
            return u.inv(tid, "bad_cpt")
        raw = d["prior_dates"]
        if not isinstance(raw, list):
            return u.inv(tid, "bad_prior_dates")
        if len(raw) > 64:
            return u.inv(tid, "too_many_prior_dates")
        parsed = []
        for item in raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_prior_date")
            pdt = u.parse_date(item)
            if pdt is None:
                return u.inv(tid, "bad_prior_date")
            parsed.append(pdt)
        seen = set(parsed)
        established = False
        for pdt in seen:
            delta = (svc - pdt).days
            if delta >= 0 and delta <= 1095:
                established = True
                break
        violation = bool(established and cpt in new_codes)
        return {"task_id": tid, "status": "valid", "established": established, "violation": violation, "window_days": 1095}

    def fn_em_time_threshold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("cpt", "minutes"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d["cpt"])
        floors = {"99202": 15, "99203": 30, "99204": 45, "99205": 60, "99212": 10, "99213": 20, "99214": 30, "99215": 40, "99221": 40, "99222": 55, "99223": 75, "99231": 25, "99232": 35, "99233": 50}
        if cpt is None or cpt not in floors:
            return u.inv(tid, "bad_cpt")
        minutes = u.int_in(d["minutes"], 0, 1440)
        if minutes is None:
            return u.inv(tid, "bad_minutes")
        addon_raw = d.get("addon")
        if addon_raw is None:
            addon = "none"
        else:
            addon = u.str_id(addon_raw)
            if addon not in ("none", "99417", "G2212"):
                return u.inv(tid, "bad_addon")
        units_raw = d.get("addon_units")
        if units_raw is None:
            units = 0
        else:
            units = u.int_in(units_raw, 0, 100)
            if units is None:
                return u.inv(tid, "bad_addon_units")
        ceilings = {"99205": 74, "99215": 54}
        meets = minutes >= floors[cpt]
        expected = 0
        if addon == "none":
            addon_ok = units == 0
        else:
            if cpt in ceilings:
                excess = minutes - ceilings[cpt]
                if excess > 0:
                    expected = (excess + 14) // 15
                addon_ok = expected > 0 and units == expected
            else:
                addon_ok = False
        return {"task_id": tid, "status": "valid", "meets_threshold": meets, "expected_addon_units": expected, "addon_ok": addon_ok, "ok": bool(meets and addon_ok)}

    def fn_g2211_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("cpt", "g2211", "modifier25", "payer"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d["cpt"])
        codes = {"99202", "99203", "99204", "99205", "99211", "99212", "99213", "99214", "99215"}
        if cpt is None or cpt not in codes:
            return u.inv(tid, "bad_cpt")
        g = u.int_in(d["g2211"], 0, 1)
        if g is None:
            return u.inv(tid, "bad_g2211")
        m = u.int_in(d["modifier25"], 0, 1)
        if m is None:
            return u.inv(tid, "bad_modifier25")
        payer = u.str_id(d["payer"])
        if payer not in ("medicare", "commercial"):
            return u.inv(tid, "bad_payer")
        present = g == 1
        allowed = (not present) or (payer == "medicare" and m == 0)
        return {"task_id": tid, "status": "valid", "allowed": allowed, "violation": bool(present and not allowed), "g2211_present": present}

    def fn_cpt_hcpcs_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("prior", "new"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        maps = {}
        for label in ("prior", "new"):
            raw = d[label]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_" + label)
            if len(raw) > 64:
                return u.inv(tid, "too_many_" + label)
            m = {}
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_entry")
                parts = item.split("|")
                if len(parts) != 3:
                    return u.inv(tid, "bad_entry")
                code = u.str_id(parts[0])
                desc = u.str_id(parts[1])
                xw = u.str_id(parts[2])
                if code is None or desc is None or xw is None:
                    return u.inv(tid, "bad_entry")
                if code in m:
                    return u.inv(tid, "duplicate_code")
                m[code] = (desc, xw)
            maps[label] = m
        prior = maps["prior"]
        new = maps["new"]
        added = sorted([c for c in new if c not in prior])
        deleted = sorted([c for c in prior if c not in new])
        desc_rev = []
        cross = []
        for c in sorted(prior):
            if c in new:
                if prior[c][0] != new[c][0]:
                    desc_rev.append(c)
                if prior[c][1] != new[c][1]:
                    cross.append(c)
        return {"task_id": tid, "status": "valid", "added": added, "deleted": deleted, "descriptor_revised": desc_rev, "crosswalked": cross, "added_count": len(added), "deleted_count": len(deleted), "descriptor_revised_count": len(desc_rev), "crosswalked_count": len(cross)}

    def fn_mol_path_tier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("cpt", "zcode", "gene_count", "tier2_code"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        digits = "0123456789"
        cpt = u.str_id(d["cpt"])
        if cpt is None or len(cpt) != 5 or any(ch not in digits for ch in cpt):
            return u.inv(tid, "bad_cpt")
        num = int(cpt)
        tier1 = 81161 <= num <= 81383
        tier2 = 81400 <= num <= 81408
        if not (tier1 or tier2):
            return u.inv(tid, "bad_cpt")
        z = u.str_id(d["zcode"])
        if z is None or len(z) < 5 or len(z) > 7 or z[0] != "Z" or any(ch not in digits for ch in z[1:]):
            return u.inv(tid, "bad_zcode")
        gc = u.int_in(d["gene_count"], 1, 500)
        if gc is None:
            return u.inv(tid, "bad_gene_count")
        t2 = u.str_id(d["tier2_code"])
        if t2 is None or len(t2) != 5 or any(ch not in digits for ch in t2):
            return u.inv(tid, "bad_tier2")
        t2n = int(t2)
        if not (81400 <= t2n <= 81408):
            return u.inv(tid, "bad_tier2")
        if gc <= 1:
            exp = "81400"
        elif gc == 2:
            exp = "81401"
        elif gc == 3:
            exp = "81402"
        elif gc <= 5:
            exp = "81403"
        elif gc <= 7:
            exp = "81404"
        elif gc <= 10:
            exp = "81405"
        elif gc <= 15:
            exp = "81406"
        elif gc <= 25:
            exp = "81407"
        else:
            exp = "81408"
        match = (t2 == exp) and ((not tier2) or num == t2n)
        return {"task_id": tid, "status": "valid", "expected_tier2": exp, "match": match, "cpt_tier": 1 if tier1 else 2}

    RENDER_FNS = {
        "med-cpt-em-new-vs-established-3yr": fn_em_new_est_3yr,
        "med-cpt-em-time-threshold-check": fn_em_time_threshold,
        "med-cpt-g2211-visit-complexity-audit": fn_g2211_audit,
        "med-cpt-hcpcs-annual-code-diff": fn_cpt_hcpcs_diff,
        "med-cpt-lab-mo-pathology-81xxx-tier": fn_mol_path_tier,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_mod25(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "global_indicator", "em_modifier")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d["cpt"], 80)
        gi = u.str_id(d["global_indicator"], 80)
        em = u.str_id(d["em_modifier"], 80)
        if cpt is None or gi is None or em is None:
            return u.inv(tid, "bad_field")
        table = {"000": (0, "25"), "010": (10, "25"), "090": (90, "57")}
        if gi not in table:
            return u.inv(tid, "bad_field")
        days, need_mod = table[gi]
        if em not in {"25", "57"}:
            return u.inv(tid, "bad_field")
        if em != need_mod:
            return u.inv(tid, "modifier_mismatch")
        return {"task_id": tid, "status": "valid", "global_days": days}

    def fn_render_mod50(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "modifiers", "units")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        raw = d["modifiers"]
        if not isinstance(raw, list):
            return u.inv(tid, "bad_field")
        for m in raw:
            if type(m) is not str or u.str_id(m, 20) is None:
                return u.inv(tid, "bad_field")
        mods = set(raw)
        units = u.int_in(d["units"], 1, 999)
        if units is None:
            return u.inv(tid, "bad_field")
        if "50" in mods and ("LT" in mods or "RT" in mods):
            return u.inv(tid, "mod50_lt_rt_conflict")
        if "50" in mods and units != 1:
            return u.inv(tid, "mod50_units_not_one")
        return {"task_id": tid, "status": "valid", "bilateral": "50" in mods}

    def fn_render_postop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "global_days", "days_since", "modifiers")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        gd = u.int_in(d["global_days"], 0, 365)
        ds = u.int_in(d["days_since"], 0, 365)
        if gd is None or ds is None or gd not in (10, 90):
            return u.inv(tid, "bad_field")
        raw = d["modifiers"]
        if not isinstance(raw, list):
            return u.inv(tid, "bad_field")
        for m in raw:
            if type(m) is not str or u.str_id(m, 20) is None:
                return u.inv(tid, "bad_field")
        mods = set(raw)
        post = mods & {"58", "78", "79"}
        in_win = ds <= gd
        if in_win:
            if len(post) == 0:
                return u.inv(tid, "missing_postop_modifier")
            if len(post) > 1:
                return u.inv(tid, "conflicting_postop_modifiers")
            if mods & {"25", "57"}:
                return u.inv(tid, "conflicting_postop_modifiers")
        elif len(post) > 0:
            return u.inv(tid, "postop_outside_window")
        return {"task_id": tid, "status": "valid", "in_window": in_win, "postop_count": len(post)}

    def fn_render_mod59(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "modifier", "distinct_session", "distinct_site", "distinct_npi", "non_overlapping")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["cpt"], 80) is None:
            return u.inv(tid, "bad_field")
        mod = u.str_id(d["modifier"], 20)
        if mod is None:
            return u.inv(tid, "bad_field")
        flags = []
        for k in ("distinct_session", "distinct_site", "distinct_npi", "non_overlapping"):
            v = d[k]
            if type(v) is not bool:
                return u.inv(tid, "bad_field")
            flags.append(v)
        if mod != "59":
            return u.inv(tid, "bad_field")
        if flags[0]:
            sel = "XE"
        elif flags[1]:
            sel = "XS"
        elif flags[2]:
            sel = "XP"
        elif flags[3]:
            sel = "XU"
        else:
            return u.inv(tid, "no_distinct_basis")
        return {"task_id": tid, "status": "valid", "selected_modifier": sel}

    def fn_render_mod76(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cpt", "dos", "prior_dos", "npi", "prior_npi", "modifier")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cpt = u.str_id(d["cpt"], 80)
        npi = u.str_id(d["npi"], 80)
        pnpi = u.str_id(d["prior_npi"], 80)
        mod = u.str_id(d["modifier"], 20)
        if cpt is None or npi is None or pnpi is None or mod is None:
            return u.inv(tid, "bad_field")
        if type(d["dos"]) is not str or type(d["prior_dos"]) is not str:
            return u.inv(tid, "bad_field")
        dos = u.parse_date(d["dos"])
        pdos = u.parse_date(d["prior_dos"])
        if dos is None or pdos is None:
            return u.inv(tid, "bad_field")
        if dos != pdos:
            return u.inv(tid, "not_same_dos")
        same = npi == pnpi
        need = "76" if same else "77"
        if mod != need:
            return u.inv(tid, "modifier_mismatch")
        return {"task_id": tid, "status": "valid", "same_npi": same}

    RENDER_FNS = {
        "med-cpt-mod25-57-global-em-audit": fn_render_mod25,
        "med-cpt-mod50-vs-ltrt-mutex-lint": fn_render_mod50,
        "med-cpt-mod58-78-79-postop-audit": fn_render_postop,
        "med-cpt-mod59-to-xepsu-upgrade": fn_render_mod59,
        "med-cpt-mod76-77-repeat-npi-audit": fn_render_mod76,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_mod91(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("cpt", "modifier")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        raw_cpt = d.get("cpt")
        raw_mod = d.get("modifier")
        if not isinstance(raw_cpt, str) or not isinstance(raw_mod, str):
            return u.inv(tid, "invalid_input")
        cpt = u.str_id(raw_cpt, cap=80)
        mod = u.str_id(raw_mod, cap=80)
        if cpt is None or mod is None:
            return u.inv(tid, "invalid_input")
        if len(cpt) != 5 or not u.digits(cpt):
            return u.inv(tid, "invalid_input")
        if mod != "91" and mod != "76" and mod != "77":
            return u.inv(tid, "invalid_input")
        lab = 80047 <= int(cpt) <= 89398
        if (mod == "91" and not lab) or (mod != "91" and lab):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "lab": lab}

    def fn_render_telehealth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("modifier", "modality") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        raw_mod = d.get("modifier")
        raw_modality = d.get("modality")
        if not isinstance(raw_mod, str) or not isinstance(raw_modality, str):
            return u.inv(tid, "invalid_input")
        mod = u.str_id(raw_mod, cap=80)
        modality = u.str_id(raw_modality, cap=80)
        if mod is None or modality is None:
            return u.inv(tid, "invalid_input")
        if mod == "95" or mod == "GT":
            expected = "video"
        elif mod == "GQ":
            expected = "store_forward"
        elif mod == "G0":
            expected = "telestroke"
        elif mod == "FS":
            expected = "facility"
        elif mod == "FR":
            expected = "home"
        else:
            return u.inv(tid, "invalid_input")
        if modality != expected:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "asynchronous": mod == "GQ"}

    def fn_render_tele_pair(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("modifier", "pos", "system") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        raw_mod = d.get("modifier")
        raw_pos = d.get("pos")
        raw_sys = d.get("system")
        if not isinstance(raw_mod, str) or not isinstance(raw_pos, str) or not isinstance(raw_sys, str):
            return u.inv(tid, "invalid_input")
        mod = u.str_id(raw_mod, cap=80)
        pos = u.str_id(raw_pos, cap=80)
        system = u.str_id(raw_sys, cap=80)
        if mod is None or pos is None or system is None:
            return u.inv(tid, "invalid_input")
        if system == "ama":
            if mod not in ("93", "95"):
                return u.inv(tid, "invalid_input")
        elif system == "medicare":
            if mod not in ("FQ", "95", "GT", "G0"):
                return u.inv(tid, "invalid_input")
        else:
            return u.inv(tid, "invalid_input")
        if pos != "02" and pos != "10":
            return u.inv(tid, "invalid_input")
        if (mod == "93" or mod == "FQ") and pos != "10":
            return u.inv(tid, "invalid_input")
        if mod == "G0" and pos != "02":
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "audio_only": mod == "93" or mod == "FQ"}

    def fn_render_mod_sort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("line_no", "mods") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        raw_line = d.get("line_no")
        if not isinstance(raw_line, int) or isinstance(raw_line, bool):
            return u.inv(tid, "invalid_input")
        line = u.int_in(raw_line, 1, 9999)
        if line is None:
            return u.inv(tid, "invalid_input")
        raw_mods = d.get("mods")
        if not isinstance(raw_mods, list) or len(raw_mods) < 1 or len(raw_mods) > 4:
            return u.inv(tid, "invalid_input")
        clean = []
        for item in raw_mods:
            if not isinstance(item, str):
                return u.inv(tid, "invalid_input")
            s = u.str_id(item, cap=8)
            if s is None:
                return u.inv(tid, "invalid_input")
            if not s.isalnum() or s != s.upper():
                return u.inv(tid, "invalid_input")
            clean.append(s)
        pricing = ("26", "TC", "50", "51", "52", "53", "54", "55", "78", "79", "80")
        first = [x for x in clean if x in pricing]
        rest = [x for x in clean if x not in pricing]
        return {"task_id": tid, "status": "valid", "sorted": first + rest}

    def fn_render_clia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("specimen_no", "cert_type", "cpt", "modifier", "service_date")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        raw_spec = d.get("specimen_no")
        if not isinstance(raw_spec, int) or isinstance(raw_spec, bool):
            return u.inv(tid, "invalid_input")
        spec = u.int_in(raw_spec, 1, 9999)
        if spec is None:
            return u.inv(tid, "invalid_input")
        raw_cert = d.get("cert_type")
        raw_cpt = d.get("cpt")
        raw_mod = d.get("modifier")
        raw_date = d.get("service_date")
        if not isinstance(raw_cert, str) or not isinstance(raw_cpt, str) or not isinstance(raw_mod, str) or not isinstance(raw_date, str):
            return u.inv(tid, "invalid_input")
        cert = u.str_id(raw_cert, cap=80)
        cpt = u.str_id(raw_cpt, cap=80)
        mod = u.str_id(raw_mod, cap=80)
        svc = u.parse_date(raw_date)
        if cert is None or cpt is None or mod is None or svc is None:
            return u.inv(tid, "invalid_input")
        if cert != "W" or mod != "QW":
            return u.inv(tid, "invalid_input")
        if len(cpt) != 5 or not u.digits(cpt):
            return u.inv(tid, "invalid_input")
        waived = ("81002", "82270", "82947", "83036", "87880", "87804", "87426", "80305")
        if cpt not in waived:
            return u.inv(tid, "invalid_input")
        if svc.year != 2026 or svc.month < 10 or svc.month > 12:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "quarter": "2026Q4"}

    RENDER_FNS = {
        "med-cpt-modifier-91-vs-76-lab-vs-diag": fn_render_mod91,
        "med-cpt-modifier-95-gt-gq-fs-audit": fn_render_telehealth,
        "med-cpt-modifier-gq-gt-93-tele-pair": fn_render_tele_pair,
        "med-cpt-modifier-pricing-seq-sort": fn_render_mod_sort,
        "med-cpt-modifier-qw-clia-waived": fn_render_clia,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_breach(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("discovery_date", "affected_residents"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        disc = u.parse_date(d["discovery_date"])
        if disc is None:
            return u.inv(tid, "bad_date")
        n = u.int_in(d["affected_residents"], 0, 100000000)
        if n is None:
            return u.inv(tid, "bad_count")
        deadline = disc + timedelta(days=60)
        ge500 = n >= 500
        return {
            "task_id": tid,
            "status": "valid",
            "discovery_date": disc.isoformat(),
            "deadline_60d": deadline.isoformat(),
            "affected_residents": n,
            "threshold_ge_500": ge500,
            "state_media_alert": ge500,
            "hhs_annual_log": not ge500,
        }

    def fn_render_disclosure(tid, d, u):
        from datetime import date
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("disclosure_date", "purpose") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(d["disclosure_date"])
        if dt is None:
            return u.inv(tid, "bad_date")
        p = u.str_id(d["purpose"], 40)
        if p is None or p not in ("treatment", "payment", "operations", "public_health", "legal"):
            return u.inv(tid, "bad_purpose")
        tpo = p in ("treatment", "payment", "operations")
        yr = dt.year + 6
        try:
            keep = date(yr, dt.month, dt.day)
        except ValueError:
            keep = date(yr, 2, 28)
        return {
            "task_id": tid,
            "status": "valid",
            "disclosure_date": dt.isoformat(),
            "retain_until": keep.isoformat(),
            "tpo_exempt": tpo,
            "accounting_required": not tpo,
            "retention_years": 6,
        }

    def fn_render_fax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("fax_number", "directory_faxes", "misdirected") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fax = u.str_id(d["fax_number"], 40)
        if fax is None:
            return u.inv(tid, "bad_fax")
        raw_dir = d["directory_faxes"]
        if not isinstance(raw_dir, list):
            return u.inv(tid, "bad_directory")
        verified = set()
        for item in raw_dir:
            num = u.str_id(item, 40)
            if num is None:
                return u.inv(tid, "bad_directory")
            verified.add(num)
        mis = u.csv_bool(d["misdirected"])
        if mis is None:
            return u.inv(tid, "bad_misdirected")
        ok = fax in verified
        return {
            "task_id": tid,
            "status": "valid",
            "fax_verified": ok,
            "unverified_ad_hoc": not ok,
            "misdirected": mis,
            "breach_assessment_required": mis,
        }

    def fn_render_destruction(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("asset_serials", "destruction_serials", "wipe_method")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if not isinstance(d["asset_serials"], list):
            return u.inv(tid, "bad_asset_serials")
        assets = set()
        for item in d["asset_serials"]:
            serial = u.str_id(item, 60)
            if serial is None:
                return u.inv(tid, "bad_asset_serials")
            assets.add(serial)
        if not isinstance(d["destruction_serials"], list):
            return u.inv(tid, "bad_destruction_serials")
        certs = set()
        for item in d["destruction_serials"]:
            serial = u.str_id(item, 60)
            if serial is None:
                return u.inv(tid, "bad_destruction_serials")
            certs.add(serial)
        method = u.str_id(d["wipe_method"], 20)
        if method is None or method not in ("clear", "purge", "crypto_erase"):
            return u.inv(tid, "bad_wipe_method")
        missing_certs = assets - certs
        extra_certs = certs - assets
        gap = len(missing_certs) + len(extra_certs)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": len(assets),
            "certificate_count": len(certs),
            "missing_certificate_count": len(missing_certs),
            "unmatched_certificate_count": len(extra_certs),
            "gap_count": gap,
            "zero_gap": gap == 0,
            "nist_800_88_method": method,
        }

    def fn_render_roi(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("request_date", "extension_documented", "fee_cents")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        req_date = u.parse_date(d["request_date"])
        if req_date is None:
            return u.inv(tid, "bad_date")
        ext = u.csv_bool(d["extension_documented"])
        if ext is None:
            return u.inv(tid, "bad_extension")
        fee = u.int_in(d["fee_cents"], 0, 100000000)
        if fee is None:
            return u.inv(tid, "bad_fee")
        base_due = req_date + timedelta(days=30)
        due = base_due + timedelta(days=30) if ext else base_due
        return {
            "task_id": tid,
            "status": "valid",
            "request_date": req_date.isoformat(),
            "deadline": due.isoformat(),
            "extension_used": ext,
            "total_days": 60 if ext else 30,
            "fee_cents": fee,
            "fee_cap_cents": 650,
            "fee_within_cap": fee <= 650,
            "fee_cap_exceeded": fee > 650,
        }

    RENDER_FNS = {
        "med-hipaa-breach-60day-clock-calc": fn_render_breach,
        "med-hipaa-disclosure-accounting-6yr": fn_render_disclosure,
        "med-hipaa-fax-misdirected-log-triage": fn_render_fax,
        "med-hipaa-media-destruction-cert-tie": fn_render_destruction,
        "med-hipaa-right-of-access-30d-sla": fn_render_roi,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
