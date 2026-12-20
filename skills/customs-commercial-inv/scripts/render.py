#!/usr/bin/env python3
"""Deterministic renderer for customs-commercial-inv."""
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
import sys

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

    def fn_render_cinv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hs = d["hs_code"]
        qty = u.int_in(d["qty"], 1, 100000)
        uc = u.int_in(d["unit_cents"], 1, 10**8)
        inc = d["incoterm"]
        terms = ("EXW", "FOB", "CIF", "DDP", "DAP", "FCA")
        if not isinstance(hs, str) or not (6 <= len(hs) <= 10) or any(not ("0" <= ch <= "9") for ch in hs):
            return u.inv(tid, "bad_input")
        if None in (qty, uc) or not isinstance(inc, str) or inc not in terms:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "hs6": hs[:6],
            "ext_cents": qty * uc,
            "seller_ins": inc in ("CIF", "DDP"),
        }

    def fn_render_edi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = d["st_type"]
        sc = u.int_in(d["seg_cnt"], 2, 100000)
        lc = u.int_in(d["line_cnt"], 1, 50000)
        docs = {"850": "purchase_order", "810": "invoice", "856": "asn"}
        if not isinstance(st, str) or st not in docs or None in (sc, lc):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "doc_kind": docs[st],
            "body_segs": sc - 2,
            "se_ok": sc >= lc + 2,
        }

    def fn_render_bin3d(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["pack_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"cont", "items"}:
            return u.inv(tid, "bad_input")
        cdims = kv["cont"].split("x")
        if len(cdims) != 3:
            return u.inv(tid, "bad_input")
        cL = u.csv_int(cdims[0], 10, 2000)
        cW = u.csv_int(cdims[1], 10, 2000)
        cH = u.csv_int(cdims[2], 10, 2000)
        if None in (cL, cW, cH):
            return u.inv(tid, "bad_input")
        iparts = [t.strip() for t in kv["items"].split(",")]
        if not (1 <= len(iparts) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        base_boxes = []
        frag_boxes = []
        total_boxes = 0
        for ip in iparts:
            if ip.count("@") != 1 or ip.count("/") != 1:
                return u.inv(tid, "bad_input")
            sku, rest = ip.split("@", 1)
            if not (1 <= len(sku) <= 20) or sku in seen:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in sku):
                return u.inv(tid, "bad_input")
            dim_s, flg = rest.split("/", 1)
            if flg not in ("N", "U", "F", "UF"):
                return u.inv(tid, "bad_input")
            nums = dim_s.split("x")
            if len(nums) != 4:
                return u.inv(tid, "bad_input")
            bl = u.csv_int(nums[0], 1, 2000)
            bw = u.csv_int(nums[1], 1, 2000)
            bh = u.csv_int(nums[2], 1, 2000)
            qty = u.csv_int(nums[3], 1, 20)
            if None in (bl, bw, bh, qty):
                return u.inv(tid, "bad_input")
            seen.add(sku)
            total_boxes += qty
            if total_boxes > 40:
                return u.inv(tid, "bad_input")
            bucket = frag_boxes if "F" in flg else base_boxes
            for _ in range(qty):
                bucket.append((sku, bl, bw, bh))
        ordered = base_boxes + frag_boxes
        x = y = z = row_w = layer_h = 0
        placed_vol = 0
        unplaced = 0
        placements = []
        for sku, bl, bw, bh in ordered:
            if bl > cL or bw > cW or bh > cH:
                unplaced += 1
                continue
            nx, ny, nz, nrw, nlh = x, y, z, row_w, layer_h
            if nx + bl > cL:
                nx = 0
                ny = ny + nrw
                nrw = 0
            if ny + bw > cW:
                nx = 0
                ny = 0
                nz = nz + nlh
                nrw = 0
                nlh = 0
            if nz + bh > cH:
                unplaced += 1
                continue
            placements.append(f"{sku}@{nx},{ny},{nz}/{bl}x{bw}x{bh}")
            placed_vol += bl * bw * bh
            x = nx + bl
            y = ny
            z = nz
            row_w = bw if bw > nrw else nrw
            layer_h = bh if bh > nlh else nlh
        return {
            "task_id": tid,
            "status": "valid",
            "placed_count": len(placements),
            "unplaced_count": unplaced,
            "util_bps": u.div_he(placed_vol * 10000, cL * cW * cH),
            "all_fit": unplaced == 0,
            "placements": placements,
        }

    def fn_render_bio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = d["cat"]
        vm = u.int_in(d["vol_ml"], 1, 5000)
        di = u.int_in(d["dry_ice_kg"], 0, 200)
        if not isinstance(ct, str) or ct not in ("A", "B") or None in (vm, di):
            return u.inv(tid, "bad_input")
        un = "UN2814" if ct == "A" else "UN3373"
        max_ml = 50 if ct == "A" else 1000
        return {
            "task_id": tid,
            "status": "valid",
            "un_code": un,
            "pax_air_ok": vm <= max_ml,
            "un1845_req": di > 0,
        }

    def fn_render_cbp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["val_cents"], 100, 10**10)
        db = u.int_in(d["duty_bps"], 0, 5000)
        oc = d["ocean"]
        if None in (vc, db) or type(oc) is not bool:
            return u.inv(tid, "bad_input")
        duty = u.div_he(vc * db, 10000)
        # MPF = 0.3464% clamped to [$31.67, $614.35] = [3167, 61435] cents
        mpf_raw = u.div_he(vc * 3464, 1000000)
        mpf = max(3167, min(61435, mpf_raw))
        # HMF = 0.125% for ocean only
        hmf = u.div_he(vc * 125, 100000) if oc else 0
        return {
            "task_id": tid,
            "status": "valid",
            "duty_cents": duty,
            "mpf_cents": mpf,
            "hmf_cents": hmf,
            "total_cents": duty + mpf + hmf,
        }

    RENDER_FNS = {
        "customs-commercial-inv": fn_render_cinv,
        "edi-850-po-to-json": fn_render_edi,
        "mfg-3d-binpack-orientation-plan": fn_render_bin3d,
        "mfg-cat-a-b-bio-triple-pack": fn_render_bio,
        "mfg-cbp-7501-mpf-hmf-calc": fn_render_cbp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "cercla": "mfg-cercla-rq-mixture-calc",
        "drawbk": "mfg-duty-drawback-99pct-claim",
        "dvir_q": "mfg-dvir-oos-defect-clearance",
        "eccn_s": "mfg-eccn-ear99-license-screen",
        "tire_q": "mfg-fleet-tire-tread-psi-audit",
    }

    def fn_render_cercla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lb = u.int_in(d["ship_lb"], 1, 500000)
        cb = u.int_in(d["conc_bps"], 1, 10000)
        rq = u.int_in(d["rq_lb"], 1, 50000)
        if None in (lb, cb, rq):
            return u.inv(tid, "bad_input")
        chem_lb = u.div_he(lb * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "chem_lb": chem_lb,
            "rq_triggered": chem_lb >= rq,
        }

    def fn_render_draw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pd = u.int_in(d["paid_cents"], 100, 10**10)
        eq = u.int_in(d["exp_qty"], 1, 1000000)
        iq = u.int_in(d["imp_qty"], 1, 1000000)
        if None in (pd, eq, iq) or eq > iq:
            return u.inv(tid, "bad_input")
        alloc = u.div_he(pd * eq, iq)
        claim = u.div_he(alloc * 99, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "alloc_cents": alloc,
            "claim_cents": claim,
        }

    def fn_render_dvir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["crit_def"], 0, 50)
        md = u.int_in(d["minor_def"], 0, 50)
        ms = d["mech_signed"]
        if None in (cd, md) or type(ms) is not bool:
            return u.inv(tid, "bad_input")
        oos = cd > 0 and not ms
        return {
            "task_id": tid,
            "status": "valid",
            "total_def": cd + md,
            "oos_hold": oos,
            "dispatch_ok": not oos,
        }

    def fn_render_eccn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = d["eccn"]
        iso = d["dest_iso"]
        if not isinstance(ec, str) or not (5 <= len(ec) <= 6) or not isinstance(iso, str) or len(iso) != 2:
            return u.inv(tid, "bad_input")
        if any(not ("A" <= ch <= "Z") for ch in iso):
            return u.inv(tid, "bad_input")
        embargo = {"CU", "IR", "KP", "SY"}
        if iso in embargo:
            res = "prohibited"
        elif ec == "EAR99":
            res = "nlr"
        else:
            res = "license_review"
        return {
            "task_id": tid,
            "status": "valid",
            "ear99": ec == "EAR99",
            "screen_result": res,
        }

    def fn_render_tire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ax = d["axle"]
        tr = u.int_in(d["tread_32"], 0, 32)
        ps = u.int_in(d["psi"], 20, 150)
        mp = u.int_in(d["min_psi"], 50, 130)
        if not isinstance(ax, str) or ax not in ("steer", "drive", "trailer") or None in (tr, ps, mp):
            return u.inv(tid, "bad_input")
        min_tr = 4 if ax == "steer" else 2
        tread_ok = tr >= min_tr
        psi_ok = ps >= mp
        return {
            "task_id": tid,
            "status": "valid",
            "tread_ok": tread_ok,
            "psi_ok": psi_ok,
            "oos": not (tread_ok and psi_ok),
        }

    RENDER_FNS = {
        "mfg-cercla-rq-mixture-calc": fn_render_cercla,
        "mfg-duty-drawback-99pct-claim": fn_render_draw,
        "mfg-dvir-oos-defect-clearance": fn_render_dvir,
        "mfg-eccn-ear99-license-screen": fn_render_eccn,
        "mfg-fleet-tire-tread-psi-audit": fn_render_tire,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "eld_hos": "mfg-fmcsa-eld-hos-11-14-audit",
        "mhe_bat": "mfg-forklift-battery-osha-log",
        "ftl_det": "mfg-ftl-multistop-detention-calc",
        "fsc_aud": "mfg-fuel-surcharge-index-audit",
        "sla_cut": "mfg-fulfillment-sla-cutoff-qa",
    }

    def fn_render_eld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drive_min"], 0, 1440)
        wn = u.int_in(d["window_min"], 0, 1440)
        bk = u.int_in(d["break_min"], 0, 600)
        if None in (dr, wn, bk) or dr > wn:
            return u.inv(tid, "bad_input")
        ok_11 = dr <= 660
        ok_14 = wn <= 840
        ok_bk = (dr <= 480) or (bk >= 30)
        return {
            "task_id": tid,
            "status": "valid",
            "ok_11hr": ok_11,
            "ok_14hr": ok_14,
            "ok_break": ok_bk,
            "compliant": ok_11 and ok_14 and ok_bk,
        }

    def fn_render_mhe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        po = d["pre_ok"]
        ew = d["eyewash_ok"]
        ch = u.int_in(d["charge_pct"], 0, 100)
        if type(po) is not bool or type(ew) is not bool or ch is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "swap_due": ch <= 20,
            "osha_pass": po and ew,
        }

    def fn_render_ftl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["dwell_min"], 0, 2880)
        fr = u.int_in(d["free_min"], 0, 480)
        rt = u.int_in(d["rate_hr_cents"], 100, 100000)
        es = u.int_in(d["extra_stops"], 0, 20)
        sf = u.int_in(d["stop_fee"], 0, 100000)
        if None in (dw, fr, rt, es, sf):
            return u.inv(tid, "bad_input")
        bill_min = max(0, dw - fr)
        det_cents = u.div_he(bill_min * rt, 60)
        stop_cents = es * sf
        return {
            "task_id": tid,
            "status": "valid",
            "det_cents": det_cents,
            "stop_cents": stop_cents,
            "total_cents": det_cents + stop_cents,
        }

    def fn_render_fsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["base_cents"], 100, 10**8)
        sb = u.int_in(d["sched_bps"], 0, 6000)
        bl = u.int_in(d["billed_cents"], 0, 10**8)
        if None in (bc, sb, bl):
            return u.inv(tid, "bad_input")
        exp = u.div_he(bc * sb, 10000)
        diff = bl - exp
        return {
            "task_id": tid,
            "status": "valid",
            "sched_cents": exp,
            "overcharge": max(0, diff),
            "dispute": diff > 0,
        }

    def fn_render_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pm = u.int_in(d["pay_min"], 0, 1439)
        cm = u.int_in(d["cut_min"], 0, 1439)
        sd = d["same_day_scan"]
        if None in (pm, cm) or type(sd) is not bool:
            return u.inv(tid, "bad_input")
        elig = pm <= cm
        return {
            "task_id": tid,
            "status": "valid",
            "same_day_elig": elig,
            "sla_met": (not elig) or sd,
        }

    RENDER_FNS = {
        "mfg-fmcsa-eld-hos-11-14-audit": fn_render_eld,
        "mfg-forklift-battery-osha-log": fn_render_mhe,
        "mfg-ftl-multistop-detention-calc": fn_render_ftl,
        "mfg-fuel-surcharge-index-audit": fn_render_fsc,
        "mfg-fulfillment-sla-cutoff-qa": fn_render_sla,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "gs1_ai": "mfg-gs1-128-zpl-label-lint",
        "ic_tie": "mfg-intercompany-in-transit-tie",
        "isf_24": "mfg-isf-10plus2-deadline-audit",
        "iso_vg": "mfg-iso-container-vgm-floorload",
        "ispm15": "mfg-ispm15-wood-packaging-audit",
    }

    def fn_render_gs1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gt = d["gtin14"]
        hl = d["has_lot"]
        if not isinstance(gt, str) or len(gt) != 14 or any(not ("0" <= ch <= "9") for ch in gt) or type(hl) is not bool:
            return u.inv(tid, "bad_input")
        digits = [ord(ch) - 48 for ch in gt]
        tot = sum(digits[i] * (3 if i % 2 == 0 else 1) for i in range(13))
        chk = (10 - (tot % 10)) % 10
        return {
            "task_id": tid,
            "status": "valid",
            "check_ok": chk == digits[13],
            "exp_check": chk,
            "zpl_ready": (chk == digits[13]) and hl,
        }

    def fn_render_ictie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["ship_cents"], 0, 10**10)
        rc = u.int_in(d["recv_cents"], 0, 10**10)
        gl = u.int_in(d["gl_cents"], 0, 10**10)
        if None in (sh, rc, gl) or rc > sh:
            return u.inv(tid, "bad_input")
        in_tr = sh - rc
        var = gl - in_tr
        return {
            "task_id": tid,
            "status": "valid",
            "in_transit": in_tr,
            "gl_var": var,
            "tied": var == 0,
        }

    def fn_render_isf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        el = u.int_in(d["elems_ok"], 0, 10)
        hp = u.int_in(d["hrs_prior"], -48, 720)
        if None in (el, hp):
            return u.inv(tid, "bad_input")
        c_ok = el == 10
        t_ok = hp >= 24
        return {
            "task_id": tid,
            "status": "valid",
            "elems_complete": c_ok,
            "deadline_ok": t_ok,
            "isf_pass": c_ok and t_ok,
        }

    def fn_render_vgm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = u.int_in(d["cargo_kg"], 1, 40000)
        tr = u.int_in(d["tare_kg"], 1000, 6000)
        mg = u.int_in(d["max_gross_kg"], 10000, 40000)
        lm = u.int_in(d["len_m"], 6, 14)
        if None in (cg, tr, mg, lm):
            return u.inv(tid, "bad_input")
        vgm = cg + tr
        kg_m = u.div_he(cg, lm)
        return {
            "task_id": tid,
            "status": "valid",
            "vgm_kg": vgm,
            "kg_per_m": kg_m,
            "solas_ok": vgm <= mg,
        }

    def fn_render_ispm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wc = u.int_in(d["wood_cnt"], 1, 1000)
        sc = u.int_in(d["stamped_cnt"], 0, 1000)
        ht = d["ht_cert"]
        if None in (wc, sc) or sc > wc or type(ht) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unstamped": wc - sc,
            "ispm15_ok": (sc == wc) and ht,
        }

    RENDER_FNS = {
        "mfg-gs1-128-zpl-label-lint": fn_render_gs1,
        "mfg-intercompany-in-transit-tie": fn_render_ictie,
        "mfg-isf-10plus2-deadline-audit": fn_render_isf,
        "mfg-iso-container-vgm-floorload": fn_render_vgm,
        "mfg-ispm15-wood-packaging-audit": fn_render_ispm,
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
