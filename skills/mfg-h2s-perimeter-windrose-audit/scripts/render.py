#!/usr/bin/env python3
"""Deterministic renderer for mfg-h2s-perimeter-windrose-audit."""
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
  "mfg-h2s-perimeter-windrose-audit": "mfg-h2s-perimeter-windrose-audit",
  "mfg-hatchery-incubator-fertility": "mfg-hatchery-incubator-fertility",
  "mfg-hemp-total-thc-coa-audit": "mfg-hemp-total-thc-coa-audit",
  "mfg-herbicide-carryover-plantback": "mfg-herbicide-carryover-plantback",
  "mfg-hooghoudt-tile-drain-spacing": "mfg-hooghoudt-tile-drain-spacing",
  "mfg-npdes-dmr-limit-load-audit": "mfg-npdes-dmr-limit-load-audit",
  "mfg-nsps-iiii-diesel-gen-100hr": "mfg-nsps-iiii-diesel-gen-100hr",
  "mfg-orchard-chill-hours-utah-calc": "mfg-orchard-chill-hours-utah-calc",
  "mfg-orchard-frost-wetbulb-gpm": "mfg-orchard-frost-wetbulb-gpm",
  "mfg-paint-booth-voc-hap-neshap": "mfg-paint-booth-voc-hap-neshap",
  "mfg-pesticide-tank-mix-ai-cap-qa": "mfg-pesticide-tank-mix-ai-cap-qa",
  "mfg-phase2-esa-rsl-exceedance": "mfg-phase2-esa-rsl-exceedance",
  "mfg-plastic-bale-moisture-grade": "mfg-plastic-bale-moisture-grade",
  "mfg-pollinator-bloom-spray-gate": "mfg-pollinator-bloom-spray-gate",
  "mfg-pond-fish-feed-biomass-curve": "mfg-pond-fish-feed-biomass-curve",
  "mfg-riparian-buffer-fence-audit": "mfg-riparian-buffer-fence-audit",
  "mfg-rotational-grazing-aum-days": "mfg-rotational-grazing-aum-days",
  "mfg-sawmill-log-scale-overrun-kiln": "mfg-sawmill-log-scale-overrun-kiln",
  "mfg-seed-population-planter-order": "mfg-seed-population-planter-order",
  "mfg-septic-perc-trench-dose-calc": "mfg-septic-perc-trench-dose-calc"
}
REQ_FIELDS = {
  "mfg-h2s-perimeter-windrose-audit": [
    "site",
    "h2s_lim",
    "bz_lim"
  ],
  "mfg-hatchery-incubator-fertility": [
    "flock",
    "set_eggs",
    "temp_f10",
    "rh"
  ],
  "mfg-hemp-total-thc-coa-audit": [
    "lab"
  ],
  "mfg-herbicide-carryover-plantback": [
    "field",
    "soil_ph10",
    "rain_in10",
    "sprays",
    "crops"
  ],
  "mfg-hooghoudt-tile-drain-spacing": [
    "field",
    "k100",
    "q100",
    "h_in",
    "de_in",
    "depth_in",
    "main_ft"
  ],
  "mfg-npdes-dmr-limit-load-audit": [
    "flow_mgd",
    "limit_lbs"
  ],
  "mfg-nsps-iiii-diesel-gen-100hr": [
    "logs"
  ],
  "mfg-orchard-chill-hours-utah-calc": [],
  "mfg-orchard-frost-wetbulb-gpm": [
    "bud_temp_f",
    "wind_mph",
    "temp_f",
    "rh_pct"
  ],
  "mfg-paint-booth-voc-hap-neshap": [
    "gal",
    "dens_cs",
    "voc_pct",
    "water_pct",
    "exempt_pct",
    "hap_pct",
    "solids_pct",
    "xfer_pct"
  ],
  "mfg-pesticide-tank-mix-ai-cap-qa": [
    "tank_gal",
    "oz_gal",
    "ai_pct",
    "fills",
    "acres",
    "prior_oz",
    "cap_lb"
  ],
  "mfg-phase2-esa-rsl-exceedance": [
    "matrix",
    "basis",
    "unit",
    "samples"
  ],
  "mfg-plastic-bale-moisture-grade": [
    "gross_lb",
    "moisture_pct",
    "prohibitive_pct",
    "price_cents"
  ],
  "mfg-pollinator-bloom-spray-gate": [
    "tox",
    "bloom_start",
    "bloom_end",
    "spray_date",
    "hour",
    "hives"
  ],
  "mfg-pond-fish-feed-biomass-curve": [
    "species",
    "weight_g",
    "temp_c",
    "count",
    "mortality",
    "fcr_x100",
    "bag_kg"
  ],
  "mfg-riparian-buffer-fence-audit": [
    "stream_id",
    "buffer_ft"
  ],
  "mfg-rotational-grazing-aum-days": [
    "paddock_id",
    "acres",
    "forage_dm",
    "residual_dm",
    "util_pct",
    "bw_lbs",
    "head",
    "start_date"
  ],
  "mfg-sawmill-log-scale-overrun-kiln": [
    "log_lot_id",
    "log_bf",
    "lumber_bf",
    "target_mc",
    "core_mc"
  ],
  "mfg-seed-population-planter-order": [
    "field_id",
    "acres",
    "target_seeds",
    "germ_pct",
    "row_in",
    "bag_seeds"
  ],
  "mfg-septic-perc-trench-dose-calc": [
    "system_id",
    "bedrooms",
    "gpd_per_bed",
    "ltar_x100",
    "trench_w_ft"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-h2s-perimeter-windrose-audit": [
    "bz_lim",
    "events",
    "events_csv",
    "h2s_lim",
    "site"
  ],
  "mfg-hatchery-incubator-fertility": [
    "candling",
    "candling_csv",
    "flock",
    "rh",
    "set_eggs",
    "temp_f10"
  ],
  "mfg-hemp-total-thc-coa-audit": [
    "lab",
    "lots",
    "lots_csv"
  ],
  "mfg-herbicide-carryover-plantback": [
    "crops",
    "field",
    "rain_in10",
    "soil_ph10",
    "sprays"
  ],
  "mfg-hooghoudt-tile-drain-spacing": [
    "de_in",
    "depth_in",
    "field",
    "h_in",
    "k100",
    "main_ft",
    "q100"
  ],
  "mfg-npdes-dmr-limit-load-audit": [
    "flow_mgd",
    "limit_lbs",
    "samples",
    "samples_csv"
  ],
  "mfg-nsps-iiii-diesel-gen-100hr": [
    "logs",
    "notes"
  ],
  "mfg-orchard-chill-hours-utah-calc": [
    "hours",
    "hours_csv"
  ],
  "mfg-orchard-frost-wetbulb-gpm": [
    "bud_temp_f",
    "rh_pct",
    "temp_f",
    "wind_mph"
  ],
  "mfg-paint-booth-voc-hap-neshap": [
    "dens_cs",
    "exempt_pct",
    "gal",
    "hap_pct",
    "solids_pct",
    "voc_pct",
    "water_pct",
    "xfer_pct"
  ],
  "mfg-pesticide-tank-mix-ai-cap-qa": [
    "acres",
    "ai_pct",
    "cap_lb",
    "fills",
    "oz_gal",
    "prior_oz",
    "tank_gal"
  ],
  "mfg-phase2-esa-rsl-exceedance": [
    "basis",
    "matrix",
    "samples",
    "samples_csv",
    "unit"
  ],
  "mfg-plastic-bale-moisture-grade": [
    "gross_lb",
    "moisture_pct",
    "price_cents",
    "prohibitive_pct"
  ],
  "mfg-pollinator-bloom-spray-gate": [
    "bloom_end",
    "bloom_start",
    "hives",
    "hour",
    "spray_date",
    "tox"
  ],
  "mfg-pond-fish-feed-biomass-curve": [
    "bag_kg",
    "count",
    "fcr_x100",
    "mortality",
    "species",
    "temp_c",
    "weight_g"
  ],
  "mfg-riparian-buffer-fence-audit": [
    "buffer_ft",
    "stations",
    "stations_csv",
    "stream_id"
  ],
  "mfg-rotational-grazing-aum-days": [
    "acres",
    "bw_lbs",
    "forage_dm",
    "head",
    "paddock_id",
    "residual_dm",
    "start_date",
    "util_pct"
  ],
  "mfg-sawmill-log-scale-overrun-kiln": [
    "core_mc",
    "log_bf",
    "log_lot_id",
    "lumber_bf",
    "target_mc"
  ],
  "mfg-seed-population-planter-order": [
    "acres",
    "bag_seeds",
    "field_id",
    "germ_pct",
    "row_in",
    "target_seeds"
  ],
  "mfg-septic-perc-trench-dose-calc": [
    "bedrooms",
    "gpd_per_bed",
    "ltar_x100",
    "system_id",
    "trench_w_ft"
  ]
}.items()}
CSV_MODES = {
  "mfg-h2s-perimeter-windrose-audit": [
    "events",
    "events_csv"
  ],
  "mfg-hatchery-incubator-fertility": [
    "candling",
    "candling_csv"
  ],
  "mfg-hemp-total-thc-coa-audit": [
    "lots",
    "lots_csv"
  ],
  "mfg-npdes-dmr-limit-load-audit": [
    "samples",
    "samples_csv"
  ],
  "mfg-orchard-chill-hours-utah-calc": [
    "hours",
    "hours_csv"
  ],
  "mfg-phase2-esa-rsl-exceedance": [
    "samples",
    "samples_csv"
  ],
  "mfg-riparian-buffer-fence-audit": [
    "stations",
    "stations_csv"
  ]
}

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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_windrose(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("site", "h2s_lim", "bz_lim") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        site = u.str_id(d["site"], 40)
        hlim = u.int_in(d["h2s_lim"], 1, 1000000)
        blim = u.int_in(d["bz_lim"], 1, 1000000)
        if site is None or hlim is None or blim is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("m", "h", "b", "w")
        if d.get("events") is not None:
            raw = d["events"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                v = [u.int_in(r.get(k), lo, hi) for k, lo, hi in (("m", 0, 1439), ("h", 0, 1000000), ("b", 0, 1000000), ("w", 0, 359))]
                if any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append(tuple(v))
        elif d.get("events_csv") is not None:
            raw = d["events_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if not parsed or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                v = [u.csv_int(row[i], lo, hi) for i, (lo, hi) in enumerate(((0, 1439), (0, 1000000), (0, 1000000), (0, 359)))]
                if any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append(tuple(v))
        else:
            return u.need(tid, ["events"])
        exc = 0
        peak = 0
        cnt = [0, 0, 0, 0]
        for m, h, b, w in rows:
            peak = max(peak, h)
            if h > hlim or b > blim:
                exc += 1
                cnt[w // 90] += 1
        dq = -1
        if exc:
            dq = cnt.index(max(cnt))
        return {"task_id": tid, "status": "valid", "site": site, "exceed_minutes": exc, "dominant_quadrant": dq, "peak_h2s": peak}

    def fn_render_hatchery(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("flock", "set_eggs", "temp_f10", "rh") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        flock = u.str_id(d["flock"], 40)
        set_eggs = u.int_in(d["set_eggs"], 1, 1000000)
        temp = u.int_in(d["temp_f10"], 850, 1150)
        rh = u.int_in(d["rh"], 0, 100)
        if flock is None or set_eggs is None or temp is None or rh is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("fertile", "chicks")
        if d.get("candling") is not None:
            raw = d["candling"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                f = u.int_in(r.get("fertile"), 0, 1000000)
                c = u.int_in(r.get("chicks"), 0, 1000000)
                if f is None or c is None:
                    return u.inv(tid, "bad_input")
                rows.append((f, c))
        elif d.get("candling_csv") is not None:
            raw = d["candling_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if not parsed or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                f = u.csv_int(row[0], 0, 1000000)
                c = u.csv_int(row[1], 0, 1000000)
                if f is None or c is None:
                    return u.inv(tid, "bad_input")
                rows.append((f, c))
        else:
            return u.need(tid, ["candling"])
        fertile = sum(x[0] for x in rows)
        chicks = sum(x[1] for x in rows)
        if fertile > set_eggs or chicks > fertile:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "flock": flock, "fertile": fertile,
                "chicks": chicks, "fertility_pct": u.div_he(fertile * 100, set_eggs),
                "hatch_of_set_pct": u.div_he(chicks * 100, set_eggs),
                "hatch_of_fertile_pct": u.div_he(chicks * 100, fertile) if fertile else 0,
                "env_ok": 970 <= temp <= 1030 and 40 <= rh <= 70}

    def fn_render_hemp(tid, d, u):
        def pdec(x):
            if not isinstance(x, str) or not x or len(x) > 20 or x.count(".") > 1:
                return None
            a, dot, b = x.partition(".")
            if not a or any(ch < "0" or ch > "9" for ch in a):
                return None
            if dot:
                if not b or len(b) > 4 or any(ch < "0" or ch > "9" for ch in b):
                    return None
                f = b.ljust(4, "0")
            else:
                f = "0000"
            return int(a) * 10000 + int(f)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("lab") is None:
            return u.need(tid, ["lab"])
        lab = u.str_id(d["lab"], 40)
        if lab is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("lot", "d9", "thca", "h2o", "mu")
        if d.get("lots") is not None:
            raw = d["lots"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_input")
            for r in raw:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                lot = u.str_id(r.get("lot"), 20)
                v = [pdec(r.get(k)) for k in ("d9", "thca", "h2o", "mu")]
                if lot is None or any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append((lot, v[0], v[1], v[2], v[3]))
        elif d.get("lots_csv") is not None:
            raw = d["lots_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if not parsed or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                lot = u.str_id(row[0], 20)
                v = [pdec(row[i]) for i in (1, 2, 3, 4)]
                if lot is None or any(x is None for x in v):
                    return u.inv(tid, "bad_input")
                rows.append((lot, v[0], v[1], v[2], v[3]))
        else:
            return u.need(tid, ["lots"])
        max_t = -1
        max_lot = ""
        all_ok = True
        qa = True
        for lot, d9, thca, h2o, mu in rows:
            if d9 > 1000000 or thca > 1000000 or mu > 1000000 or h2o >= 1000000:
                return u.inv(tid, "bad_input")
            total = u.div_he((d9 * 1000 + 877 * thca) * 1000, 1000000 - h2o)
            if total > max_t:
                max_t = total
                max_lot = lot
            all_ok = all_ok and total <= 3000
            qa = qa and total + mu <= 3000
        return {"task_id": tid, "status": "valid", "lab": lab, "lots": len(rows),
                "max_total_thc_x10000": max_t, "max_lot": max_lot, "all_thc_ok": all_ok, "qa_pass": qa}

    def fn_render_plantback(tid, d, u):
        rules = {"atrazine": {"corn": (0, 58, 0), "soybean": (10, 58, 150), "cotton": (12, 58, 150)},
                 "clopyralid": {"soybean": (12, 60, 0), "sunflower": (18, 62, 0)},
                 "picloram": {"soybean": (18, 60, 100), "corn": (12, 58, 100)}}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("field", "soil_ph10", "rain_in10", "sprays", "crops") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        field = u.str_id(d["field"], 40)
        ph = u.int_in(d["soil_ph10"], 40, 90)
        rain = u.int_in(d["rain_in10"], 0, 2000)
        if field is None or ph is None or rain is None:
            return u.inv(tid, "bad_input")
        sraw = d["sprays"]
        craw = d["crops"]
        if not isinstance(sraw, list) or not (1 <= len(sraw) <= 100) or not isinstance(craw, list) or not (1 <= len(craw) <= 50):
            return u.inv(tid, "bad_input")
        sprays = []
        for item in sraw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            h = u.str_id(item.get("h"), 20)
            m = u.int_in(item.get("m"), 0, 240)
            if h is None or m is None:
                return u.inv(tid, "bad_input")
            sprays.append((h, m))
        crops = []
        for item in craw:
            crop = u.str_id(item, 20)
            if crop is None:
                return u.inv(tid, "bad_input")
            crops.append(crop)
        attempts = 0
        failed = 0
        margins = []
        for h, m in sprays:
            for crop in crops:
                attempts += 1
                rule = rules.get(h, {}).get(crop)
                if rule is None:
                    failed += 1
                    continue
                req_m, ph_min, rain_min = rule
                if m < req_m or ph < ph_min or rain < rain_min:
                    failed += 1
                margins.append(m - req_m)
        return {"task_id": tid, "status": "valid", "field": field, "cleared": failed == 0 and attempts > 0,
                "checks": attempts, "failed": failed, "worst_margin_months": min(margins) if margins else 0}

    def fn_render_hooghoudt(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("field", "k100", "q100", "h_in", "de_in", "depth_in", "main_ft") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        field = u.str_id(d["field"], 40)
        k = u.int_in(d["k100"], 1, 100000)
        q = u.int_in(d["q100"], 1, 10000)
        h = u.int_in(d["h_in"], 1, 240)
        de = u.int_in(d["de_in"], 1, 1200)
        depth = u.int_in(d["depth_in"], 12, 240)
        main = u.int_in(d["main_ft"], 10, 5000)
        if None in (field, k, q, h, de, depth, main):
            return u.inv(tid, "bad_input")
        num = 8 * k * de * h + 4 * k * h * h
        lin = math.isqrt((num * 100000000) // q)
        sp10 = u.div_he(lin * 10, 120000)
        flow = u.div_he(q * sp10 * main, 12000)
        if flow <= 5000:
            pid = 4
        elif flow <= 12000:
            pid = 6
        elif flow <= 25000:
            pid = 8
        elif flow <= 45000:
            pid = 10
        elif flow <= 75000:
            pid = 12
        else:
            pid = 15
        return {"task_id": tid, "status": "valid", "field": field, "spacing_ft_x10": sp10,
                "pipe_id_in": pid, "cover_ok": depth >= h + 12}

    RENDER_FNS = {
        "mfg-h2s-perimeter-windrose-audit": fn_render_windrose,
        "mfg-hatchery-incubator-fertility": fn_render_hatchery,
        "mfg-hemp-total-thc-coa-audit": fn_render_hemp,
        "mfg-herbicide-carryover-plantback": fn_render_plantback,
        "mfg-hooghoudt-tile-drain-spacing": fn_render_hooghoudt,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_npdes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("flow_mgd", "limit_lbs"):
            if k not in d:
                miss.append(k)
        if "samples" not in d and "samples_csv" not in d:
            miss.append("samples")
        if miss:
            return u.need(tid, miss)
        f = d.get("flow_mgd")
        lm = d.get("limit_lbs")
        if not isinstance(f, str) or not isinstance(lm, str):
            return u.inv(tid, "bad_input")
        flow = u.csv_int(f, 1, 100000)
        limit = u.csv_int(lm, 0, 10000000)
        if flow is None or limit is None:
            return u.inv(tid, "bad_input")
        vals = []
        if "samples_csv" in d:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("mg_l",), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "bad_input")
                v = u.csv_int(row[0], 0, 1000000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        else:
            arr = d.get("samples")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                mg = item.get("mg_l")
                if not isinstance(mg, str):
                    return u.inv(tid, "bad_input")
                v = u.csv_int(mg, 0, 1000000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        n = len(vals)
        mean = u.div_he(sum(vals), n)
        maxv = max(vals)
        prod = 1
        for v in vals:
            prod = prod * v
        if prod == 0:
            gm = 0
        else:
            lo = 0
            hi = 1
            while pow(hi, n) <= prod:
                hi = hi * 2
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if pow(mid, n) <= prod:
                    lo = mid
                else:
                    hi = mid
            left = prod << n
            right = pow(2 * lo + 1, n)
            if left < right:
                gm = lo
            elif left > right:
                gm = lo + 1
            else:
                gm = lo if lo % 2 == 0 else lo + 1
        max_lbs = u.div_he(maxv * flow * 834, 100)
        mean_lbs = u.div_he(mean * flow * 834, 100)
        gm_lbs = u.div_he(gm * flow * 834, 100)
        em = mean_lbs > limit
        ex = max_lbs > limit
        eg = gm_lbs > limit
        return {
            "task_id": tid, "status": "valid", "count": n,
            "mean_mg_l": mean, "gm_mg_l": gm, "max_mg_l": maxv,
            "mean_lbs_day": mean_lbs, "gm_lbs_day": gm_lbs, "max_lbs_day": max_lbs,
            "exceed_mean": em, "exceed_max": ex, "exceed_gm": eg, "exceed": em or ex or eg,
        }

    def fn_render_nsps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "logs" not in d:
            return u.need(tid, ["logs"])
        logs = d.get("logs")
        if not isinstance(logs, list) or len(logs) > 200:
            return u.inv(tid, "bad_input")
        outage = 0
        maint = 0
        test = 0
        for item in logs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            k = item.get("kind")
            h = item.get("hours")
            if not isinstance(k, str) or not isinstance(h, str):
                return u.inv(tid, "bad_input")
            kk = u.str_id(k, 20)
            hh = u.csv_int(h, 0, 8784)
            if kk is None or hh is None:
                return u.inv(tid, "bad_input")
            if kk == "outage":
                outage += hh
            elif kk == "maintenance":
                maint += hh
            elif kk == "test":
                test += hh
            else:
                return u.inv(tid, "bad_input")
        non_emerg = maint + test
        return {
            "task_id": tid, "status": "valid",
            "outage_hours": outage, "non_emergency_hours": non_emerg,
            "non_maintenance_hours": test,
            "compliant": non_emerg <= 100 and test <= 50,
        }

    def fn_render_chill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "hours" not in d and "hours_csv" not in d:
            return u.need(tid, ["hours"])
        temps = []
        if "hours_csv" in d:
            raw = d.get("hours_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("temp_f",), max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "bad_input")
                t = u.csv_int(row[0], 0, 150)
                if t is None:
                    return u.inv(tid, "bad_input")
                temps.append(t)
        else:
            arr = d.get("hours")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                tv = item.get("temp_f")
                if not isinstance(tv, str):
                    return u.inv(tid, "bad_input")
                t = u.csv_int(tv, 0, 150)
                if t is None:
                    return u.inv(tid, "bad_input")
                temps.append(t)
        chill = 0
        utah = 0
        for t in temps:
            if 32 <= t <= 45:
                chill += 1
            if t < 35:
                utah += 0
            elif t <= 36:
                utah += 1
            elif t <= 48:
                utah += 2
            elif t <= 54:
                utah += 1
            elif t <= 55:
                utah += 0
            elif t <= 60:
                utah += -1
            elif t <= 65:
                utah += -2
            else:
                utah += 0
        return {
            "task_id": tid, "status": "valid", "observations": len(temps),
            "chill_hours": chill, "utah_half_units": utah,
        }

    def fn_render_frost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("bud_temp_f", "wind_mph", "temp_f", "rh_pct"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k, lo, hi in (
            ("bud_temp_f", 0, 120), ("wind_mph", 0, 100),
            ("temp_f", 0, 150), ("rh_pct", 0, 100),
        ):
            raw = d.get(k)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            v = u.csv_int(raw, lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        bud = vals["bud_temp_f"]
        wind = vals["wind_mph"]
        temp = vals["temp_f"]
        rh = vals["rh_pct"]
        wet = temp - u.div_he((100 - rh) * 18, 100)
        start = bud + 2
        stop = bud + 4
        rate_centi = 10 + 2 * wind
        if wet < 32:
            rate_centi += 32 - wet
        gpm = u.div_he(rate_centi * 27154, 6000)
        return {
            "task_id": tid, "status": "valid",
            "wet_bulb_f": wet, "start_wetbulb_f": start, "stop_wetbulb_f": stop,
            "rate_centi_in_hr": rate_centi, "gpm_per_acre": gpm,
            "run_required": wet <= start,
        }

    def fn_render_paint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("gal", "dens_cs", "voc_pct", "water_pct", "exempt_pct",
                  "hap_pct", "solids_pct", "xfer_pct"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bounds = (
            ("gal", 1, 100000), ("dens_cs", 100, 2000),
            ("voc_pct", 0, 100), ("water_pct", 0, 100), ("exempt_pct", 0, 100),
            ("hap_pct", 0, 100), ("solids_pct", 1, 100), ("xfer_pct", 0, 100),
        )
        vals = {}
        for k, lo, hi in bounds:
            raw = d.get(k)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            v = u.csv_int(raw, lo, hi)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        eff = vals["voc_pct"] - vals["water_pct"] - vals["exempt_pct"]
        if eff < 0:
            eff = 0
        voc_coat = u.div_he(vals["dens_cs"] * eff, 100)
        hap_coat = u.div_he(vals["dens_cs"] * vals["hap_pct"], 100)
        solids = vals["solids_pct"]
        voc_solids = u.div_he(voc_coat * 100, solids)
        hap_solids = u.div_he(hap_coat * 100, solids)
        emitted = u.div_he(vals["gal"] * voc_coat * (100 - vals["xfer_pct"]), 10000)
        return {
            "task_id": tid, "status": "valid",
            "voc_coat_hg": voc_coat, "hap_coat_hg": hap_coat,
            "voc_solids_hg": voc_solids, "hap_solids_hg": hap_solids,
            "emitted_voc_lb": emitted,
            "voc_exceed": voc_solids > 350, "hap_exceed": hap_solids > 100,
        }

    RENDER_FNS = {
        "mfg-npdes-dmr-limit-load-audit": fn_render_npdes,
        "mfg-nsps-iiii-diesel-gen-100hr": fn_render_nsps,
        "mfg-orchard-chill-hours-utah-calc": fn_render_chill,
        "mfg-orchard-frost-wetbulb-gpm": fn_render_frost,
        "mfg-paint-booth-voc-hap-neshap": fn_render_paint,
    }
    return RENDER_FNS


def _init_b2():
    ALLOWED_FIELDS["mfg-phase2-esa-rsl-exceedance"].add("samples_csv")

    def r_tank(tid, d, u):
        req = ("tank_gal", "oz_gal", "ai_pct", "fills", "acres", "prior_oz", "cap_lb")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tank = u.int_in(d["tank_gal"], 1, 1000)
        rate = u.int_in(d["oz_gal"], 1, 128)
        ai = u.int_in(d["ai_pct"], 1, 100)
        fills = u.int_in(d["fills"], 1, 50)
        acres = u.int_in(d["acres"], 1, 10000)
        prior = u.int_in(d["prior_oz"], 0, 10000000)
        cap_lb = u.int_in(d["cap_lb"], 1, 100)
        if None in (tank, rate, ai, fills, acres, prior, cap_lb):
            return u.inv(tid, "bad_field")
        prod_fill = tank * rate
        total_ai = prior + u.div_he(prod_fill * fills * ai, 100)
        cap_oz = cap_lb * acres * 16
        return {
            "task_id": tid, "status": "valid",
            "water_gal_fill": tank, "product_oz_fill": prod_fill,
            "total_ai_oz": total_ai, "cap_ai_oz": cap_oz,
            "cap_ok": total_ai <= cap_oz, "headroom_oz": cap_oz - total_ai,
        }

    def r_esa(tid, d, u):
        req = ("matrix", "basis", "unit", "samples")
        allowed = set(req) | {"samples_csv"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        if "samples" in d and "samples_csv" in d:
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k != "samples" and (k not in d or d[k] is None)]
        if "samples_csv" in d:
            if d["samples_csv"] is None:
                miss.append("samples_csv")
        elif "samples" not in d or d["samples"] is None:
            miss.append("samples")
        if miss:
            return u.need(tid, miss)
        matrix, basis, unit = d["matrix"], d["basis"], d["unit"]
        if type(matrix) is not str or matrix not in ("soil", "gw"):
            return u.inv(tid, "bad_field")
        if type(basis) is not str or basis not in ("residential", "industrial"):
            return u.inv(tid, "bad_field")
        if type(unit) is not str:
            return u.inv(tid, "bad_field")
        if matrix == "soil" and unit not in ("mg_kg", "ug_kg"):
            return u.inv(tid, "bad_field")
        if matrix == "gw" and unit not in ("mg_l", "ug_l"):
            return u.inv(tid, "bad_field")
        table = {
            "soil": {"arsenic": (680, 3000), "lead": (400000, 800000), "benzo(a)pyrene": (110, 1100),
                     "tph-diesel": (500000, 2500000), "pce": (3000, 30000)},
            "gw": {"arsenic": (10, 50), "lead": (15, 100), "benzo(a)pyrene": (1, 5),
                   "tph-diesel": (500, 2500), "pce": (5, 50)},
        }
        parsed = []
        if "samples_csv" in d:
            rows = u.parse_csv(d["samples_csv"], ("analyte", "conc", "depth_ft"), 20)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if len(row) != 3:
                    return u.inv(tid, "bad_field")
                name = u.str_id(row[0], 40)
                conc = u.csv_int(row[1], 0, 100000000)
                depth = u.csv_int(row[2], 0, 10000)
                if name is None or conc is None or depth is None:
                    return u.inv(tid, "bad_field")
                parsed.append((name, conc, depth))
        else:
            samples = d["samples"]
            if type(samples) is not list or not (1 <= len(samples) <= 20):
                return u.inv(tid, "bad_field")
            for item in samples:
                if type(item) is not dict or set(item.keys()) != {"analyte", "conc", "depth"}:
                    return u.inv(tid, "bad_field")
                name = u.str_id(item["analyte"], 40)
                conc = u.int_in(item["conc"], 0, 100000000)
                depth = u.int_in(item["depth"], 0, 10000)
                if name is None or conc is None or depth is None:
                    return u.inv(tid, "bad_field")
                parsed.append((name, conc, depth))
        rows_out = []
        flagged = []
        idx = 0 if basis == "residential" else 1
        for name, conc, depth in parsed:
            if name not in table[matrix]:
                return u.inv(tid, "bad_field")
            ug = conc * 1000 if unit in ("mg_kg", "mg_l") else conc
            rsl = table[matrix][name][idx]
            ex = ug > rsl
            if ex and name not in flagged:
                flagged.append(name)
            rows_out.append({"analyte": name, "depth": depth, "conc_ug": ug,
                             "conc_mg": u.div_he(ug, 1000), "rsl_ug": rsl, "exceeds": ex})
        return {
            "task_id": tid, "status": "valid", "matrix": matrix, "basis": basis,
            "rows": rows_out, "exceed_count": sum(1 for r in rows_out if r["exceeds"]),
            "flagged": sorted(flagged),
        }

    def r_bale(tid, d, u):
        req = ("gross_lb", "moisture_pct", "prohibitive_pct", "price_cents")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        gross = u.int_in(d["gross_lb"], 1, 200000)
        moist = u.int_in(d["moisture_pct"], 0, 50)
        prohib = u.int_in(d["prohibitive_pct"], 0, 100)
        price = u.int_in(d["price_cents"], 1, 500)
        if None in (gross, moist, prohib, price):
            return u.inv(tid, "bad_field")
        excess = moist - 2 if moist > 2 else 0
        m_ded = u.div_he(gross * excess, 100)
        adj = gross - m_ded
        if prohib <= 2:
            grade = "A"
            o_ded = 0
        elif prohib <= 5:
            grade = "B"
            o_ded = u.div_he(adj * 3, 100)
        else:
            grade = "C"
            o_ded = u.div_he(adj * 10, 100)
        net_lb = adj - o_ded
        return {
            "task_id": tid, "status": "valid", "grade": grade,
            "moisture_deduction_lb": m_ded, "adjusted_lb": adj,
            "outthrow_deduction_lb": o_ded, "net_lb": net_lb,
            "net_pay_cents": net_lb * price,
        }

    def r_bloom(tid, d, u):
        req = ("tox", "bloom_start", "bloom_end", "spray_date", "hour", "hives")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tox = d["tox"]
        if type(tox) is not str or tox not in ("low", "moderate", "high"):
            return u.inv(tid, "bad_field")
        bs = u.parse_date(d["bloom_start"])
        be = u.parse_date(d["bloom_end"])
        sd = u.parse_date(d["spray_date"])
        hour = u.int_in(d["hour"], 0, 23)
        hives = d["hives"]
        if bs is None or be is None or sd is None or hour is None or type(hives) is not bool or be < bs:
            return u.inv(tid, "bad_field")
        open_bloom = bs <= sd <= be
        daytime = 7 <= hour <= 18
        blocked = hives and tox == "high" and (open_bloom or daytime)
        return {
            "task_id": tid, "status": "valid", "open_bloom": open_bloom,
            "daytime_foraging": daytime, "hives_present": hives,
            "blocked": blocked, "action": "block" if blocked else "allow",
        }

    def r_pond(tid, d, u):
        req = ("species", "weight_g", "temp_c", "count", "mortality", "fcr_x100", "bag_kg")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        species = d["species"]
        if type(species) is not str or species not in ("tilapia", "catfish"):
            return u.inv(tid, "bad_field")
        weight = u.int_in(d["weight_g"], 1, 100000)
        temp = u.int_in(d["temp_c"], 0, 45)
        count = u.int_in(d["count"], 1, 1000000)
        mort = u.int_in(d["mortality"], 0, 1000000)
        fcr = u.int_in(d["fcr_x100"], 100, 400)
        bag = u.int_in(d["bag_kg"], 1, 1000)
        if None in (weight, temp, count, mort, fcr, bag) or mort > count:
            return u.inv(tid, "bad_field")
        def r_interp(x, xs, ys):
            if x <= xs[0]:
                return ys[0]
            if x >= xs[-1]:
                return ys[-1]
            for i in range(len(xs) - 1):
                if xs[i] <= x <= xs[i + 1]:
                    return ys[i] + u.div_he((ys[i + 1] - ys[i]) * (x - xs[i]), xs[i + 1] - xs[i])
            return ys[-1]
        if species == "tilapia":
            wxs = (0, 100, 500, 1000, 5000)
            wys = (500, 300, 200, 120, 60)
        else:
            wxs = (0, 100, 500, 1000, 5000)
            wys = (400, 250, 150, 90, 50)
        txs = (10, 20, 30, 40)
        tys = (50, 100, 100, 60)
        rate_bp = u.div_he(r_interp(weight, wxs, wys) * r_interp(temp, txs, tys), 100)
        alive = count - mort
        biomass_g = weight * alive
        daily_g = u.div_he(biomass_g * rate_bp, 10000)
        weekly_g = daily_g * 7
        weekly_kg = u.div_he(weekly_g, 1000)
        bags = (weekly_kg + bag - 1) // bag
        gain_g = u.div_he(weekly_g * 100, fcr)
        return {
            "task_id": tid, "status": "valid", "survivors": alive,
            "biomass_kg": u.div_he(biomass_g, 1000), "rate_pct_x100": rate_bp,
            "daily_feed_g": daily_g, "weekly_feed_kg": weekly_kg,
            "feed_bags": bags, "next_biomass_kg": u.div_he(biomass_g + gain_g, 1000),
        }

    RENDER_FNS = {
        "mfg-pesticide-tank-mix-ai-cap-qa": r_tank,
        "mfg-phase2-esa-rsl-exceedance": r_esa,
        "mfg-plastic-bale-moisture-grade": r_bale,
        "mfg-pollinator-bloom-spray-gate": r_bloom,
        "mfg-pond-fish-feed-biomass-curve": r_pond,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_riparian(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in ("stream_id", "buffer_ft") if d.get(k) is None]
        csv_v = d.get("stations_csv")
        json_v = d.get("stations")
        if csv_v is None and json_v is None:
            miss.append("stations_csv")
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("stream_id"), 80)
        buf = u.int_in(d.get("buffer_ft"), 1, 1000)
        if sid is None or buf not in (35, 50, 100):
            return u.inv(tid, "bad_value")
        pairs = []
        if csv_v is not None:
            if not isinstance(csv_v, str):
                return u.inv(tid, "bad_value")
            rows = u.parse_csv(csv_v, ("station_ft", "offset_ft"), max_rows=50)
            if rows is None or not rows:
                return u.inv(tid, "bad_value")
            for r in rows:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_value")
                st = u.csv_int(r[0], 0, 1000000)
                off = u.csv_int(r[1], 0, 10000)
                if st is None or off is None:
                    return u.inv(tid, "bad_value")
                pairs.append((st, off))
        else:
            if not isinstance(json_v, list) or not json_v or len(json_v) > 50:
                return u.inv(tid, "bad_value")
            for it in json_v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                st = u.int_in(it.get("station_ft"), 0, 1000000)
                off = u.int_in(it.get("offset_ft"), 0, 10000)
                if st is None or off is None:
                    return u.inv(tid, "bad_value")
                pairs.append((st, off))
        offs = [p[1] for p in pairs]
        sts = [p[0] for p in pairs]
        mn = min(offs)
        return {"task_id": tid, "status": "valid", "stream_id": sid, "buffer_ft": buf,
                "min_offset_ft": mn, "compliant": mn >= buf,
                "fence_lf": max(sts) - min(sts), "station_count": len(pairs)}

    def fn_render_grazing(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("paddock_id", "acres", "forage_dm", "residual_dm", "util_pct", "bw_lbs", "head", "start_date")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("paddock_id"), 80)
        acres = u.int_in(d.get("acres"), 1, 100000)
        forage = u.int_in(d.get("forage_dm"), 0, 20000)
        resid = u.int_in(d.get("residual_dm"), 0, 20000)
        util = u.int_in(d.get("util_pct"), 1, 100)
        bw = u.int_in(d.get("bw_lbs"), 100, 3000)
        head = u.int_in(d.get("head"), 1, 10000)
        start = u.parse_date(d.get("start_date"))
        vals = (pid, acres, forage, resid, util, bw, head, start)
        if any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        diff = forage - resid
        avail_per = 0 if diff <= 0 else u.div_he(diff * util, 100)
        total = avail_per * acres
        daily = u.div_he(bw * head * 25, 1000)
        if daily <= 0:
            return u.inv(tid, "bad_value")
        days = u.div_he(total, daily)
        import datetime
        if days > (datetime.date.max - start).days:
            return u.inv(tid, "bad_value")
        move = (start + datetime.timedelta(days=days)).isoformat()
        return {"task_id": tid, "status": "valid", "paddock_id": pid, "grazing_days": days,
                "move_date": move, "available_dm_lbs": total, "daily_intake_lbs": daily}

    def fn_render_sawmill(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("log_lot_id", "log_bf", "lumber_bf", "target_mc", "core_mc")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        lot = u.str_id(d.get("log_lot_id"), 80)
        log_bf = u.int_in(d.get("log_bf"), 1, 10000000)
        lumber = u.int_in(d.get("lumber_bf"), 0, 10000000)
        target = u.int_in(d.get("target_mc"), 1, 100)
        core = u.int_in(d.get("core_mc"), 0, 100)
        if lot is None or log_bf is None or lumber is None or target is None or core is None or target not in (8, 19):
            return u.inv(tid, "bad_value")
        over = u.div_he((lumber - log_bf) * 10000, log_bf)
        return {"task_id": tid, "status": "valid", "log_lot_id": lot,
                "overrun_pct_x100": over, "kiln_ok": core <= target,
                "target_mc": target, "core_mc": core}

    def fn_render_seed(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("field_id", "acres", "target_seeds", "germ_pct", "row_in", "bag_seeds")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fid = u.str_id(d.get("field_id"), 80)
        acres = u.int_in(d.get("acres"), 1, 100000)
        target = u.int_in(d.get("target_seeds"), 1000, 1000000)
        germ = u.int_in(d.get("germ_pct"), 1, 100)
        row_in = u.int_in(d.get("row_in"), 1, 120)
        bag = u.int_in(d.get("bag_seeds"), 1000, 10000000)
        if fid is None or acres is None or target is None or germ is None or row_in is None or bag is None:
            return u.inv(tid, "bad_value")
        total = acres * target
        adjusted = (total * 100 + germ - 1) // germ
        bags = (adjusted + bag - 1) // bag
        spacing = u.div_he(627264000, target * row_in)
        return {"task_id": tid, "status": "valid", "field_id": fid, "adjusted_seeds": adjusted,
                "bags": bags, "spacing_in_x100": spacing}

    def fn_render_septic(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("system_id", "bedrooms", "gpd_per_bed", "ltar_x100", "trench_w_ft")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("system_id"), 80)
        beds = u.int_in(d.get("bedrooms"), 1, 20)
        gpd_bed = u.int_in(d.get("gpd_per_bed"), 1, 1000)
        ltar = u.int_in(d.get("ltar_x100"), 1, 1000)
        width = u.int_in(d.get("trench_w_ft"), 1, 20)
        if sid is None or beds is None or gpd_bed is None or ltar is None or width is None:
            return u.inv(tid, "bad_value")
        design = beds * gpd_bed
        sqft = (design * 100 + ltar - 1) // ltar
        lf = (sqft + width - 1) // width
        gravel = u.div_he(lf * width, 2)
        return {"task_id": tid, "status": "valid", "system_id": sid, "design_gpd": design,
                "required_sqft": sqft, "trench_lf": lf, "gravel_tons_x10": gravel, "dose_gal": design}

    RENDER_FNS = {
        "mfg-riparian-buffer-fence-audit": fn_render_riparian,
        "mfg-rotational-grazing-aum-days": fn_render_grazing,
        "mfg-sawmill-log-scale-overrun-kiln": fn_render_sawmill,
        "mfg-seed-population-planter-order": fn_render_seed,
        "mfg-septic-perc-trench-dose-calc": fn_render_septic,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
