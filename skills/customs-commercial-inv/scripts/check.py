#!/usr/bin/env python3
"""Clean-room independent verifier for customs-commercial-inv."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "customs-commercial-inv": "customs-commercial-inv",
  "edi-850-po-to-json": "edi-850-po-to-json",
  "mfg-3d-binpack-orientation-plan": "mfg-3d-binpack-orientation-plan",
  "mfg-cat-a-b-bio-triple-pack": "mfg-cat-a-b-bio-triple-pack",
  "mfg-cbp-7501-mpf-hmf-calc": "mfg-cbp-7501-mpf-hmf-calc",
  "mfg-cercla-rq-mixture-calc": "mfg-cercla-rq-mixture-calc",
  "mfg-duty-drawback-99pct-claim": "mfg-duty-drawback-99pct-claim",
  "mfg-dvir-oos-defect-clearance": "mfg-dvir-oos-defect-clearance",
  "mfg-eccn-ear99-license-screen": "mfg-eccn-ear99-license-screen",
  "mfg-fleet-tire-tread-psi-audit": "mfg-fleet-tire-tread-psi-audit",
  "mfg-fmcsa-eld-hos-11-14-audit": "mfg-fmcsa-eld-hos-11-14-audit",
  "mfg-forklift-battery-osha-log": "mfg-forklift-battery-osha-log",
  "mfg-ftl-multistop-detention-calc": "mfg-ftl-multistop-detention-calc",
  "mfg-fuel-surcharge-index-audit": "mfg-fuel-surcharge-index-audit",
  "mfg-fulfillment-sla-cutoff-qa": "mfg-fulfillment-sla-cutoff-qa",
  "mfg-gs1-128-zpl-label-lint": "mfg-gs1-128-zpl-label-lint",
  "mfg-intercompany-in-transit-tie": "mfg-intercompany-in-transit-tie",
  "mfg-isf-10plus2-deadline-audit": "mfg-isf-10plus2-deadline-audit",
  "mfg-iso-container-vgm-floorload": "mfg-iso-container-vgm-floorload",
  "mfg-ispm15-wood-packaging-audit": "mfg-ispm15-wood-packaging-audit"
}
REQ_FIELDS = {
  "customs-commercial-inv": [
    "hs_code",
    "qty",
    "unit_cents",
    "incoterm"
  ],
  "edi-850-po-to-json": [
    "st_type",
    "seg_cnt",
    "line_cnt"
  ],
  "mfg-3d-binpack-orientation-plan": [
    "pack_spec"
  ],
  "mfg-cat-a-b-bio-triple-pack": [
    "cat",
    "vol_ml",
    "dry_ice_kg"
  ],
  "mfg-cbp-7501-mpf-hmf-calc": [
    "val_cents",
    "duty_bps",
    "ocean"
  ],
  "mfg-cercla-rq-mixture-calc": [
    "ship_lb",
    "conc_bps",
    "rq_lb"
  ],
  "mfg-duty-drawback-99pct-claim": [
    "paid_cents",
    "exp_qty",
    "imp_qty"
  ],
  "mfg-dvir-oos-defect-clearance": [
    "crit_def",
    "minor_def",
    "mech_signed"
  ],
  "mfg-eccn-ear99-license-screen": [
    "eccn",
    "dest_iso"
  ],
  "mfg-fleet-tire-tread-psi-audit": [
    "axle",
    "tread_32",
    "psi",
    "min_psi"
  ],
  "mfg-fmcsa-eld-hos-11-14-audit": [
    "drive_min",
    "window_min",
    "break_min"
  ],
  "mfg-forklift-battery-osha-log": [
    "pre_ok",
    "eyewash_ok",
    "charge_pct"
  ],
  "mfg-ftl-multistop-detention-calc": [
    "dwell_min",
    "free_min",
    "rate_hr_cents",
    "extra_stops",
    "stop_fee"
  ],
  "mfg-fuel-surcharge-index-audit": [
    "base_cents",
    "sched_bps",
    "billed_cents"
  ],
  "mfg-fulfillment-sla-cutoff-qa": [
    "pay_min",
    "cut_min",
    "same_day_scan"
  ],
  "mfg-gs1-128-zpl-label-lint": [
    "gtin14",
    "has_lot"
  ],
  "mfg-intercompany-in-transit-tie": [
    "ship_cents",
    "recv_cents",
    "gl_cents"
  ],
  "mfg-isf-10plus2-deadline-audit": [
    "elems_ok",
    "hrs_prior"
  ],
  "mfg-iso-container-vgm-floorload": [
    "cargo_kg",
    "tare_kg",
    "max_gross_kg",
    "len_m"
  ],
  "mfg-ispm15-wood-packaging-audit": [
    "wood_cnt",
    "stamped_cnt",
    "ht_cert"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "customs-commercial-inv": [
    "hs_code",
    "incoterm",
    "qty",
    "unit_cents"
  ],
  "edi-850-po-to-json": [
    "line_cnt",
    "seg_cnt",
    "st_type"
  ],
  "mfg-3d-binpack-orientation-plan": [
    "pack_spec"
  ],
  "mfg-cat-a-b-bio-triple-pack": [
    "cat",
    "dry_ice_kg",
    "vol_ml"
  ],
  "mfg-cbp-7501-mpf-hmf-calc": [
    "duty_bps",
    "ocean",
    "val_cents"
  ],
  "mfg-cercla-rq-mixture-calc": [
    "conc_bps",
    "rq_lb",
    "ship_lb"
  ],
  "mfg-duty-drawback-99pct-claim": [
    "exp_qty",
    "imp_qty",
    "paid_cents"
  ],
  "mfg-dvir-oos-defect-clearance": [
    "crit_def",
    "mech_signed",
    "minor_def"
  ],
  "mfg-eccn-ear99-license-screen": [
    "dest_iso",
    "eccn"
  ],
  "mfg-fleet-tire-tread-psi-audit": [
    "axle",
    "min_psi",
    "psi",
    "tread_32"
  ],
  "mfg-fmcsa-eld-hos-11-14-audit": [
    "break_min",
    "drive_min",
    "window_min"
  ],
  "mfg-forklift-battery-osha-log": [
    "charge_pct",
    "eyewash_ok",
    "pre_ok"
  ],
  "mfg-ftl-multistop-detention-calc": [
    "dwell_min",
    "extra_stops",
    "free_min",
    "rate_hr_cents",
    "stop_fee"
  ],
  "mfg-fuel-surcharge-index-audit": [
    "base_cents",
    "billed_cents",
    "sched_bps"
  ],
  "mfg-fulfillment-sla-cutoff-qa": [
    "cut_min",
    "pay_min",
    "same_day_scan"
  ],
  "mfg-gs1-128-zpl-label-lint": [
    "gtin14",
    "has_lot"
  ],
  "mfg-intercompany-in-transit-tie": [
    "gl_cents",
    "recv_cents",
    "ship_cents"
  ],
  "mfg-isf-10plus2-deadline-audit": [
    "elems_ok",
    "hrs_prior"
  ],
  "mfg-iso-container-vgm-floorload": [
    "cargo_kg",
    "len_m",
    "max_gross_kg",
    "tare_kg"
  ],
  "mfg-ispm15-wood-packaging-audit": [
    "ht_cert",
    "stamped_cnt",
    "wood_cnt"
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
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
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "com_inv": "customs-commercial-inv",
        "edi_850": "edi-850-po-to-json",
        "bin_3d": "mfg-3d-binpack-orientation-plan",
        "bio_pkg": "mfg-cat-a-b-bio-triple-pack",
        "cbp_750": "mfg-cbp-7501-mpf-hmf-calc",
    }

    def fn_check_cinv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        hs = d["hs_code"]
        q = u.int_in(d["qty"], 1, 100000)
        p = u.int_in(d["unit_cents"], 1, 10**8)
        inc = d["incoterm"]
        if type(hs) is not str or len(hs) < 6 or len(hs) > 10 or any(ch < "0" or ch > "9" for ch in hs):
            return u.inv(tid, "bad_input")
        if any(x is None for x in (q, p)) or type(inc) is not str or inc not in {"EXW", "FOB", "CIF", "DDP", "DAP", "FCA"}:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "hs6": hs[0:6],
            "ext_cents": q * p,
            "seller_ins": inc == "CIF" or inc == "DDP",
        }

    def fn_check_edi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        st = d["st_type"]
        sc = u.int_in(d["seg_cnt"], 2, 100000)
        lc = u.int_in(d["line_cnt"], 1, 50000)
        if st == "850":
            dk = "purchase_order"
        elif st == "810":
            dk = "invoice"
        elif st == "856":
            dk = "asn"
        else:
            return u.inv(tid, "bad_input")
        if sc is None or lc is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "doc_kind": dk,
            "body_segs": sc - 2,
            "se_ok": (sc - 2) >= lc,
        }

    def fn_check_bin3d(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["pack_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in body.split(";"):
            it = seg.strip()
            ep = it.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k = it[:ep].strip()
            v = it[ep + 1:].strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 2 or "cont" not in kv or "items" not in kv:
            return u.inv(tid, "bad_input")
        cs = kv["cont"].split("x")
        if len(cs) != 3:
            return u.inv(tid, "bad_input")
        L = u.csv_int(cs[0], 10, 2000)
        W = u.csv_int(cs[1], 10, 2000)
        H = u.csv_int(cs[2], 10, 2000)
        if any(v is None for v in (L, W, H)):
            return u.inv(tid, "bad_input")
        raw_items = kv["items"].split(",")
        if len(raw_items) < 1 or len(raw_items) > 20:
            return u.inv(tid, "bad_input")
        skus = set()
        non_f = []
        only_f = []
        cnt = 0
        for ri in raw_items:
            tok = ri.strip()
            ai = tok.find("@")
            si = tok.find("/")
            if ai <= 0 or si <= ai + 1 or tok.find("@", ai + 1) != -1 or tok.find("/", si + 1) != -1:
                return u.inv(tid, "bad_input")
            sku = tok[:ai]
            if len(sku) > 20 or sku in skus:
                return u.inv(tid, "bad_input")
            for c in sku:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            fl = tok[si + 1:]
            if fl not in {"N", "U", "F", "UF"}:
                return u.inv(tid, "bad_input")
            ds = tok[ai + 1:si].split("x")
            if len(ds) != 4:
                return u.inv(tid, "bad_input")
            l = u.csv_int(ds[0], 1, 2000)
            w = u.csv_int(ds[1], 1, 2000)
            h = u.csv_int(ds[2], 1, 2000)
            q = u.csv_int(ds[3], 1, 20)
            if any(v is None for v in (l, w, h, q)):
                return u.inv(tid, "bad_input")
            skus.add(sku)
            cnt += q
            if cnt > 40:
                return u.inv(tid, "bad_input")
            target = only_f if (fl == "F" or fl == "UF") else non_f
            for _ in range(q):
                target.append((sku, l, w, h))
        cx = cy = cz = rw = lh = 0
        vol = 0
        miss_n = 0
        out = []
        for sku, l, w, h in non_f + only_f:
            if l > L or w > W or h > H:
                miss_n += 1
                continue
            tx, ty, tz, trw, tlh = cx, cy, cz, rw, lh
            if tx + l > L:
                tx = 0
                ty += trw
                trw = 0
            if ty + w > W:
                tx = 0
                ty = 0
                tz += tlh
                trw = 0
                tlh = 0
            if tz + h > H:
                miss_n += 1
                continue
            out.append(sku + "@" + str(tx) + "," + str(ty) + "," + str(tz) + "/" + str(l) + "x" + str(w) + "x" + str(h))
            vol += l * w * h
            cx = tx + l
            cy = ty
            cz = tz
            rw = max(trw, w)
            lh = max(tlh, h)
        return {
            "task_id": tid,
            "status": "valid",
            "placed_count": len(out),
            "unplaced_count": miss_n,
            "util_bps": rhe(vol * 10000, L * W * H),
            "all_fit": miss_n == 0,
            "placements": out,
        }

    def fn_check_bio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        cat = d["cat"]
        v = u.int_in(d["vol_ml"], 1, 5000)
        ice = u.int_in(d["dry_ice_kg"], 0, 200)
        if type(cat) is not str or cat not in {"A", "B"} or v is None or ice is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "un_code": "UN2814" if cat == "A" else "UN3373",
            "pax_air_ok": v <= (50 if cat == "A" else 1000),
            "un1845_req": ice >= 1,
        }

    def fn_check_cbp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["val_cents"], 100, 10**10)
        b = u.int_in(d["duty_bps"], 0, 5000)
        o = d["ocean"]
        if any(x is None for x in (v, b)) or not isinstance(o, bool):
            return u.inv(tid, "bad_input")
        dt = rhe(v * b, 10000)
        mr = rhe(v * 3464, 1000000)
        mp = 3167 if mr < 3167 else (61435 if mr > 61435 else mr)
        hm = rhe(v * 125, 100000) if o else 0
        return {
            "task_id": tid,
            "status": "valid",
            "duty_cents": dt,
            "mpf_cents": mp,
            "hmf_cents": hm,
            "total_cents": dt + mp + hm,
        }

    CHECK_FNS = {
        "customs-commercial-inv": fn_check_cinv,
        "edi-850-po-to-json": fn_check_edi,
        "mfg-3d-binpack-orientation-plan": fn_check_bin3d,
        "mfg-cat-a-b-bio-triple-pack": fn_check_bio,
        "mfg-cbp-7501-mpf-hmf-calc": fn_check_cbp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "cercla": "mfg-cercla-rq-mixture-calc",
        "drawbk": "mfg-duty-drawback-99pct-claim",
        "dvir_q": "mfg-dvir-oos-defect-clearance",
        "eccn_s": "mfg-eccn-ear99-license-screen",
        "tire_q": "mfg-fleet-tire-tread-psi-audit",
    }

    def fn_check_cercla(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["ship_lb"], 1, 500000)
        c = u.int_in(d["conc_bps"], 1, 10000)
        r = u.int_in(d["rq_lb"], 1, 50000)
        if any(x is None for x in (s, c, r)):
            return u.inv(tid, "bad_input")
        amt = rhe(s * c, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "chem_lb": amt,
            "rq_triggered": amt >= r,
        }

    def fn_check_draw(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["paid_cents"], 100, 10**10)
        e = u.int_in(d["exp_qty"], 1, 1000000)
        i = u.int_in(d["imp_qty"], 1, 1000000)
        if any(x is None for x in (p, e, i)) or e > i:
            return u.inv(tid, "bad_input")
        al = rhe(p * e, i)
        cl = rhe(al * 99, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "alloc_cents": al,
            "claim_cents": cl,
        }

    def fn_check_dvir(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["crit_def"], 0, 50)
        m = u.int_in(d["minor_def"], 0, 50)
        s = d["mech_signed"]
        if any(x is None for x in (c, m)) or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        hold = (c >= 1) and (not s)
        return {
            "task_id": tid,
            "status": "valid",
            "total_def": c + m,
            "oos_hold": hold,
            "dispatch_ok": not hold,
        }

    def fn_check_eccn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ec = d["eccn"]
        cc = d["dest_iso"]
        if type(ec) is not str or len(ec) not in (5, 6) or type(cc) is not str or len(cc) != 2:
            return u.inv(tid, "bad_input")
        if not (cc[0] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" and cc[1] in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
            return u.inv(tid, "bad_input")
        if cc in ("CU", "IR", "KP", "SY"):
            r = "prohibited"
        elif ec == "EAR99":
            r = "nlr"
        else:
            r = "license_review"
        return {
            "task_id": tid,
            "status": "valid",
            "ear99": ec == "EAR99",
            "screen_result": r,
        }

    def fn_check_tire(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ax = d["axle"]
        t = u.int_in(d["tread_32"], 0, 32)
        p = u.int_in(d["psi"], 20, 150)
        mp = u.int_in(d["min_psi"], 50, 130)
        if type(ax) is not str or ax not in {"steer", "drive", "trailer"} or any(x is None for x in (t, p, mp)):
            return u.inv(tid, "bad_input")
        req_t = 4 if ax == "steer" else 2
        ok1 = t >= req_t
        ok2 = p >= mp
        return {
            "task_id": tid,
            "status": "valid",
            "tread_ok": ok1,
            "psi_ok": ok2,
            "oos": (not ok1) or (not ok2),
        }

    CHECK_FNS = {
        "mfg-cercla-rq-mixture-calc": fn_check_cercla,
        "mfg-duty-drawback-99pct-claim": fn_check_draw,
        "mfg-dvir-oos-defect-clearance": fn_check_dvir,
        "mfg-eccn-ear99-license-screen": fn_check_eccn,
        "mfg-fleet-tire-tread-psi-audit": fn_check_tire,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "eld_hos": "mfg-fmcsa-eld-hos-11-14-audit",
        "mhe_bat": "mfg-forklift-battery-osha-log",
        "ftl_det": "mfg-ftl-multistop-detention-calc",
        "fsc_aud": "mfg-fuel-surcharge-index-audit",
        "sla_cut": "mfg-fulfillment-sla-cutoff-qa",
    }

    def fn_check_eld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["drive_min"], 0, 1440)
        b = u.int_in(d["window_min"], 0, 1440)
        c = u.int_in(d["break_min"], 0, 600)
        if any(x is None for x in (a, b, c)) or a > b:
            return u.inv(tid, "bad_input")
        p1 = a <= 660
        p2 = b <= 840
        p3 = True if a <= 480 else (c >= 30)
        return {
            "task_id": tid,
            "status": "valid",
            "ok_11hr": p1,
            "ok_14hr": p2,
            "ok_break": p3,
            "compliant": p1 and p2 and p3,
        }

    def fn_check_mhe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = d["pre_ok"]
        e = d["eyewash_ok"]
        c = u.int_in(d["charge_pct"], 0, 100)
        if not isinstance(p, bool) or not isinstance(e, bool) or c is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "swap_due": c < 21,
            "osha_pass": p and e,
        }

    def fn_check_ftl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["dwell_min"], 0, 2880)
        fr = u.int_in(d["free_min"], 0, 480)
        rt = u.int_in(d["rate_hr_cents"], 100, 100000)
        es = u.int_in(d["extra_stops"], 0, 20)
        sf = u.int_in(d["stop_fee"], 0, 100000)
        if any(x is None for x in (dw, fr, rt, es, sf)):
            return u.inv(tid, "bad_input")
        over = dw - fr if dw > fr else 0
        dc = rhe(over * rt, 60)
        sc = es * sf
        return {
            "task_id": tid,
            "status": "valid",
            "det_cents": dc,
            "stop_cents": sc,
            "total_cents": dc + sc,
        }

    def fn_check_fsc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_cents"], 100, 10**8)
        s = u.int_in(d["sched_bps"], 0, 6000)
        c = u.int_in(d["billed_cents"], 0, 10**8)
        if any(x is None for x in (b, s, c)):
            return u.inv(tid, "bad_input")
        ex = rhe(b * s, 10000)
        ov = c - ex if c > ex else 0
        return {
            "task_id": tid,
            "status": "valid",
            "sched_cents": ex,
            "overcharge": ov,
            "dispute": c > ex,
        }

    def fn_check_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pay_min"], 0, 1439)
        c = u.int_in(d["cut_min"], 0, 1439)
        s = d["same_day_scan"]
        if p is None or c is None or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        el = p <= c
        return {
            "task_id": tid,
            "status": "valid",
            "same_day_elig": el,
            "sla_met": True if (not el or s) else False,
        }

    CHECK_FNS = {
        "mfg-fmcsa-eld-hos-11-14-audit": fn_check_eld,
        "mfg-forklift-battery-osha-log": fn_check_mhe,
        "mfg-ftl-multistop-detention-calc": fn_check_ftl,
        "mfg-fuel-surcharge-index-audit": fn_check_fsc,
        "mfg-fulfillment-sla-cutoff-qa": fn_check_sla,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "gs1_ai": "mfg-gs1-128-zpl-label-lint",
        "ic_tie": "mfg-intercompany-in-transit-tie",
        "isf_24": "mfg-isf-10plus2-deadline-audit",
        "iso_vg": "mfg-iso-container-vgm-floorload",
        "ispm15": "mfg-ispm15-wood-packaging-audit",
    }

    def fn_check_gs1(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["gtin14"]
        hl = d["has_lot"]
        if type(s) is not str or len(s) != 14 or any(ch < "0" or ch > "9" for ch in s) or not isinstance(hl, bool):
            return u.inv(tid, "bad_input")
        acc = 0
        for idx in range(13):
            w = 3 if (idx & 1) == 0 else 1
            acc += int(s[idx]) * w
        cd = (10 - acc % 10) % 10
        ok = cd == int(s[13])
        return {
            "task_id": tid,
            "status": "valid",
            "check_ok": ok,
            "exp_check": cd,
            "zpl_ready": ok and hl,
        }

    def fn_check_ictie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["ship_cents"], 0, 10**10)
        r = u.int_in(d["recv_cents"], 0, 10**10)
        g = u.int_in(d["gl_cents"], 0, 10**10)
        if any(x is None for x in (s, r, g)) or r > s:
            return u.inv(tid, "bad_input")
        it = s - r
        df = g - it
        return {
            "task_id": tid,
            "status": "valid",
            "in_transit": it,
            "gl_var": df,
            "tied": df == 0,
        }

    def fn_check_isf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["elems_ok"], 0, 10)
        h = u.int_in(d["hrs_prior"], -48, 720)
        if e is None or h is None:
            return u.inv(tid, "bad_input")
        p1 = e == 10
        p2 = h >= 24
        return {
            "task_id": tid,
            "status": "valid",
            "elems_complete": p1,
            "deadline_ok": p2,
            "isf_pass": p1 and p2,
        }

    def fn_check_vgm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cargo_kg"], 1, 40000)
        t = u.int_in(d["tare_kg"], 1000, 6000)
        m = u.int_in(d["max_gross_kg"], 10000, 40000)
        l = u.int_in(d["len_m"], 6, 14)
        if any(x is None for x in (c, t, m, l)):
            return u.inv(tid, "bad_input")
        tot = c + t
        return {
            "task_id": tid,
            "status": "valid",
            "vgm_kg": tot,
            "kg_per_m": rhe(c, l),
            "solas_ok": tot <= m,
        }

    def fn_check_ispm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wood_cnt"], 1, 1000)
        s = u.int_in(d["stamped_cnt"], 0, 1000)
        h = d["ht_cert"]
        if w is None or s is None or s > w or not isinstance(h, bool):
            return u.inv(tid, "bad_input")
        rem = w - s
        return {
            "task_id": tid,
            "status": "valid",
            "unstamped": rem,
            "ispm15_ok": (rem == 0) and h,
        }

    CHECK_FNS = {
        "mfg-gs1-128-zpl-label-lint": fn_check_gs1,
        "mfg-intercompany-in-transit-tie": fn_check_ictie,
        "mfg-isf-10plus2-deadline-audit": fn_check_isf,
        "mfg-iso-container-vgm-floorload": fn_check_vgm,
        "mfg-ispm15-wood-packaging-audit": fn_check_ispm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Export shipment items to HS-code & Incoterms commercial invoice JSON": "customs-commercial-inv",
  "Raw X12 EDI 850/810/856 segments to schema-verified order/ASN JSON": "edi-850-po-to-json",
  "Mixed-SKU upright/fragile cartons to 3D container packing coordinate manifest": "mfg-3d-binpack-orientation-plan",
  "Diagnostic specimen manifest to Category A UN2814 vs Category B UN3373 audit": "mfg-cat-a-b-bio-triple-pack",
  "CBP Form 7501 line values to ad-valorem duty, MPF cap and HMF cent tie-out": "mfg-cbp-7501-mpf-hmf-calc",
  "Hazardous chemical mixture % & shipment weight to CERCLA RQ trigger calc": "mfg-cercla-rq-mixture-calc",
  "Import 7501 entries + export BOLs to 99% duty-drawback claim worksheet": "mfg-duty-drawback-99pct-claim",
  "Daily DVIR inspection logs to safety-critical OOS hold & mechanic sign-off QA": "mfg-dvir-oos-defect-clearance",
  "Export order SKUs + destination ISO country to ECCN & Commerce Country Chart QA": "mfg-eccn-ear99-license-screen",
  "Fleet tire inspection log to 4/32 steer, 2/32 drive & dual-mismatch OOS audit": "mfg-fleet-tire-tread-psi-audit",
  "ELD driver duty-status logs to FMCSA 11-hr drive, 14-hr window & 30m break audit": "mfg-fmcsa-eld-hos-11-14-audit",
  "MHE shift pre-use inspection & battery-swap logs to OSHA compliance audit": "mfg-forklift-battery-osha-log",
  "FTL dispatch GPS arrival/depart logs + ratecon to stop-off & detention bill": "mfg-ftl-multistop-detention-calc",
  "DOE/carrier weekly fuel index table + invoices to FSC % overcharge audit": "mfg-fuel-surcharge-index-audit",
  "Order payment timestamps vs carrier pickup scans to same-day SLA compliance": "mfg-fulfillment-sla-cutoff-qa",
  "GS1-128 barcode strings & ZPL templates to Application Identifier lint": "mfg-gs1-128-zpl-label-lint",
  "Month-end intercompany ship vs receive logs to GL Inventory-in-Transit tie": "mfg-intercompany-in-transit-tie",
  "Ocean import shipment file to CBP ISF 10+2 element and 24-hr deadline audit": "mfg-isf-10plus2-deadline-audit",
  "Ocean container cargo plan to SOLAS VGM, door-clearance & floor kg/m load": "mfg-iso-container-vgm-floorload",
  "Pallet/crate supplier certs + shipment log to ISPM-15 HT stamp compliance": "mfg-ispm15-wood-packaging-audit"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
