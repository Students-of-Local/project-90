#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-h2s-perimeter-windrose-audit."""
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
    def fn_check_windrose(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("site", "h2s_lim", "bz_lim") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        site = u.str_id(d.get("site"), 40)
        hlim = u.int_in(d.get("h2s_lim"), 1, 1000000)
        blim = u.int_in(d.get("bz_lim"), 1, 1000000)
        if site is None or hlim is None or blim is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("m", "h", "b", "w")
        if d.get("events") is not None:
            src = d.get("events")
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_input")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                vals = [u.int_in(item.get(k), lo, hi) for k, lo, hi in (("m", 0, 1439), ("h", 0, 1000000), ("b", 0, 1000000), ("w", 0, 359))]
                if any(x is None for x in vals):
                    return u.inv(tid, "bad_input")
                rows.append(tuple(vals))
        elif d.get("events_csv") is not None:
            src = d.get("events_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                vals = [u.csv_int(row[i], lo, hi) for i, (lo, hi) in enumerate(((0, 1439), (0, 1000000), (0, 1000000), (0, 359)))]
                if any(x is None for x in vals):
                    return u.inv(tid, "bad_input")
                rows.append(tuple(vals))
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
        dq = -1 if not exc else cnt.index(max(cnt))
        return {"task_id": tid, "status": "valid", "site": site, "exceed_minutes": exc, "dominant_quadrant": dq, "peak_h2s": peak}

    def fn_check_hatchery(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("flock", "set_eggs", "temp_f10", "rh") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        flock = u.str_id(d.get("flock"), 40)
        set_eggs = u.int_in(d.get("set_eggs"), 1, 1000000)
        temp = u.int_in(d.get("temp_f10"), 850, 1150)
        rh = u.int_in(d.get("rh"), 0, 100)
        if flock is None or set_eggs is None or temp is None or rh is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("fertile", "chicks")
        if d.get("candling") is not None:
            src = d.get("candling")
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_input")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                f = u.int_in(item.get("fertile"), 0, 1000000)
                c = u.int_in(item.get("chicks"), 0, 1000000)
                if f is None or c is None:
                    return u.inv(tid, "bad_input")
                rows.append((f, c))
        elif d.get("candling_csv") is not None:
            src = d.get("candling_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if len(parsed) < 1 or len(parsed) > 50:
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
        fertile = 0
        chicks = 0
        for f, c in rows:
            fertile += f
            chicks += c
        if fertile > set_eggs or chicks > fertile:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "flock": flock, "fertile": fertile,
                "chicks": chicks, "fertility_pct": u.div_he(fertile * 100, set_eggs),
                "hatch_of_set_pct": u.div_he(chicks * 100, set_eggs),
                "hatch_of_fertile_pct": u.div_he(chicks * 100, fertile) if fertile else 0,
                "env_ok": (970 <= temp <= 1030) and (40 <= rh <= 70)}

    def fn_check_hemp(tid, d, u):
        def dec(cell):
            if not isinstance(cell, str) or not cell or len(cell) > 20 or cell.count(".") > 1:
                return None
            head, sep, tail = cell.partition(".")
            if not head or any(ch < "0" or ch > "9" for ch in head):
                return None
            if sep:
                if not tail or len(tail) > 4 or any(ch < "0" or ch > "9" for ch in tail):
                    return None
                frac = tail.ljust(4, "0")
            else:
                frac = "0000"
            return int(head) * 10000 + int(frac)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("lab") is None:
            return u.need(tid, ["lab"])
        lab = u.str_id(d.get("lab"), 40)
        if lab is None:
            return u.inv(tid, "bad_input")
        rows = []
        hdr = ("lot", "d9", "thca", "h2o", "mu")
        if d.get("lots") is not None:
            src = d.get("lots")
            if not isinstance(src, list) or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_input")
            for item in src:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                lot = u.str_id(item.get("lot"), 20)
                d9 = dec(item.get("d9"))
                thca = dec(item.get("thca"))
                h2o = dec(item.get("h2o"))
                mu = dec(item.get("mu"))
                if lot is None or None in (d9, thca, h2o, mu):
                    return u.inv(tid, "bad_input")
                rows.append((lot, d9, thca, h2o, mu))
        elif d.get("lots_csv") is not None:
            src = d.get("lots_csv")
            if not isinstance(src, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(src, hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            if parsed and list(parsed[0]) == list(hdr):
                parsed = parsed[1:]
            if len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                lot = u.str_id(row[0], 20)
                d9 = dec(row[1])
                thca = dec(row[2])
                h2o = dec(row[3])
                mu = dec(row[4])
                if lot is None or None in (d9, thca, h2o, mu):
                    return u.inv(tid, "bad_input")
                rows.append((lot, d9, thca, h2o, mu))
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

    def fn_check_plantback(tid, d, u):
        rules = {"atrazine": {"corn": (0, 58, 0), "soybean": (10, 58, 150), "cotton": (12, 58, 150)},
                 "clopyralid": {"soybean": (12, 60, 0), "sunflower": (18, 62, 0)},
                 "picloram": {"soybean": (18, 60, 100), "corn": (12, 58, 100)}}
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("field", "soil_ph10", "rain_in10", "sprays", "crops") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        field = u.str_id(d.get("field"), 40)
        ph = u.int_in(d.get("soil_ph10"), 40, 90)
        rain = u.int_in(d.get("rain_in10"), 0, 2000)
        if field is None or ph is None or rain is None:
            return u.inv(tid, "bad_input")
        sraw = d.get("sprays")
        craw = d.get("crops")
        if not isinstance(sraw, list) or len(sraw) < 1 or len(sraw) > 100:
            return u.inv(tid, "bad_input")
        if not isinstance(craw, list) or len(craw) < 1 or len(craw) > 50:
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
                if not (m >= req_m and ph >= ph_min and rain >= rain_min):
                    failed += 1
                margins.append(m - req_m)
        return {"task_id": tid, "status": "valid", "field": field, "cleared": (failed == 0 and attempts > 0),
                "checks": attempts, "failed": failed, "worst_margin_months": min(margins) if margins else 0}

    def fn_check_hooghoudt(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("field", "k100", "q100", "h_in", "de_in", "depth_in", "main_ft") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        field = u.str_id(d.get("field"), 40)
        k = u.int_in(d.get("k100"), 1, 100000)
        q = u.int_in(d.get("q100"), 1, 10000)
        h = u.int_in(d.get("h_in"), 1, 240)
        de = u.int_in(d.get("de_in"), 1, 1200)
        depth = u.int_in(d.get("depth_in"), 12, 240)
        main = u.int_in(d.get("main_ft"), 10, 5000)
        if None in (field, k, q, h, de, depth, main):
            return u.inv(tid, "bad_input")
        num = 4 * k * (2 * de * h + h * h)
        lin = math.isqrt((num * 100000000) // q)
        sp10 = u.div_he(lin * 10, 120000)
        flow = u.div_he(q * sp10 * main, 12000)
        table = ((5000, 4), (12000, 6), (25000, 8), (45000, 10), (75000, 12))
        pid = 15
        for cap, size in table:
            if flow <= cap:
                pid = size
                break
        return {"task_id": tid, "status": "valid", "field": field, "spacing_ft_x10": sp10,
                "pipe_id_in": pid, "cover_ok": depth >= h + 12}

    CHECK_FNS = {
        "mfg-h2s-perimeter-windrose-audit": fn_check_windrose,
        "mfg-hatchery-incubator-fertility": fn_check_hatchery,
        "mfg-hemp-total-thc-coa-audit": fn_check_hemp,
        "mfg-herbicide-carryover-plantback": fn_check_plantback,
        "mfg-hooghoudt-tile-drain-spacing": fn_check_hooghoudt,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_npdes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "flow_mgd" not in d:
            missing.append("flow_mgd")
        if "limit_lbs" not in d:
            missing.append("limit_lbs")
        if "samples" not in d and "samples_csv" not in d:
            missing.append("samples")
        if missing:
            return u.need(tid, missing)
        fv = d.get("flow_mgd")
        lv = d.get("limit_lbs")
        if not isinstance(fv, str) or not isinstance(lv, str):
            return u.inv(tid, "bad_input")
        flow_mgd = u.csv_int(fv, 1, 100000)
        limit_lbs = u.csv_int(lv, 0, 10000000)
        if flow_mgd is None or limit_lbs is None:
            return u.inv(tid, "bad_input")
        values = []
        if "samples_csv" in d:
            raw = d.get("samples_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("mg_l",), max_rows=50)
            if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, (list, tuple)) or len(r) != 1:
                    return u.inv(tid, "bad_input")
                x = u.csv_int(r[0], 0, 1000000)
                if x is None:
                    return u.inv(tid, "bad_input")
                values.append(x)
        else:
            rows = d.get("samples")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for obj in rows:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                cell = obj.get("mg_l")
                if not isinstance(cell, str):
                    return u.inv(tid, "bad_input")
                x = u.csv_int(cell, 0, 1000000)
                if x is None:
                    return u.inv(tid, "bad_input")
                values.append(x)
        count = len(values)
        mean_mg = u.div_he(sum(values), count)
        max_mg = max(values)
        product = 1
        zero = False
        for x in values:
            if x == 0:
                zero = True
            product = product * x
        if zero:
            gm_mg = 0
        else:
            low = 0
            high = 1
            while high ** count <= product:
                high = high * 2
            while low + 1 < high:
                mid = (low + high) // 2
                if mid ** count <= product:
                    low = mid
                else:
                    high = mid
            lhs = product * (2 ** count)
            rhs = (2 * low + 1) ** count
            if lhs < rhs:
                gm_mg = low
            elif lhs > rhs:
                gm_mg = low + 1
            else:
                gm_mg = low + (low % 2)
        max_lbs_day = u.div_he(max_mg * flow_mgd * 834, 100)
        mean_lbs_day = u.div_he(mean_mg * flow_mgd * 834, 100)
        gm_lbs_day = u.div_he(gm_mg * flow_mgd * 834, 100)
        over_mean = mean_lbs_day > limit_lbs
        over_max = max_lbs_day > limit_lbs
        over_gm = gm_lbs_day > limit_lbs
        return {
            "task_id": tid, "status": "valid", "count": count,
            "mean_mg_l": mean_mg, "gm_mg_l": gm_mg, "max_mg_l": max_mg,
            "mean_lbs_day": mean_lbs_day, "gm_lbs_day": gm_lbs_day, "max_lbs_day": max_lbs_day,
            "exceed_mean": over_mean, "exceed_max": over_max, "exceed_gm": over_gm,
            "exceed": over_mean or over_max or over_gm,
        }

    def fn_check_nsps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "logs" not in d:
            return u.need(tid, ["logs"])
        entries = d.get("logs")
        if not isinstance(entries, list) or len(entries) > 200:
            return u.inv(tid, "bad_input")
        outage_hours = 0
        maintenance_hours = 0
        test_hours = 0
        for entry in entries:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_input")
            kind = entry.get("kind")
            hours = entry.get("hours")
            if not isinstance(kind, str) or not isinstance(hours, str):
                return u.inv(tid, "bad_input")
            kind_id = u.str_id(kind, 20)
            hrs = u.csv_int(hours, 0, 8784)
            if kind_id is None or hrs is None:
                return u.inv(tid, "bad_input")
            if kind_id == "outage":
                outage_hours += hrs
            elif kind_id == "maintenance":
                maintenance_hours += hrs
            elif kind_id == "test":
                test_hours += hrs
            else:
                return u.inv(tid, "bad_input")
        non_emergency = maintenance_hours + test_hours
        return {
            "task_id": tid, "status": "valid",
            "outage_hours": outage_hours, "non_emergency_hours": non_emergency,
            "non_maintenance_hours": test_hours,
            "compliant": non_emergency <= 100 and test_hours <= 50,
        }

    def fn_check_chill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "hours" not in d and "hours_csv" not in d:
            return u.need(tid, ["hours"])
        readings = []
        if "hours_csv" in d:
            raw = d.get("hours_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("temp_f",), max_rows=50)
            if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "bad_input")
            for r in table:
                if not isinstance(r, (list, tuple)) or len(r) != 1:
                    return u.inv(tid, "bad_input")
                val = u.csv_int(r[0], 0, 150)
                if val is None:
                    return u.inv(tid, "bad_input")
                readings.append(val)
        else:
            rows = d.get("hours")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for obj in rows:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                cell = obj.get("temp_f")
                if not isinstance(cell, str):
                    return u.inv(tid, "bad_input")
                val = u.csv_int(cell, 0, 150)
                if val is None:
                    return u.inv(tid, "bad_input")
                readings.append(val)
        standard = 0
        half_units = 0
        for val in readings:
            if val >= 32 and val <= 45:
                standard += 1
            if val <= 34:
                pass
            elif val <= 36:
                half_units += 1
            elif val <= 48:
                half_units += 2
            elif val <= 54:
                half_units += 1
            elif val <= 55:
                pass
            elif val <= 60:
                half_units -= 1
            elif val <= 65:
                half_units -= 2
        return {
            "task_id": tid, "status": "valid", "observations": len(readings),
            "chill_hours": standard, "utah_half_units": half_units,
        }

    def fn_check_frost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("bud_temp_f", "wind_mph", "temp_f", "rh_pct"):
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        parsed = {}
        for k, lo, hi in (
            ("bud_temp_f", 0, 120), ("wind_mph", 0, 100),
            ("temp_f", 0, 150), ("rh_pct", 0, 100),
        ):
            cell = d.get(k)
            if not isinstance(cell, str):
                return u.inv(tid, "bad_input")
            num = u.csv_int(cell, lo, hi)
            if num is None:
                return u.inv(tid, "bad_input")
            parsed[k] = num
        wet_bulb = parsed["temp_f"] - u.div_he((100 - parsed["rh_pct"]) * 18, 100)
        start_f = parsed["bud_temp_f"] + 2
        stop_f = parsed["bud_temp_f"] + 4
        centi = 10 + 2 * parsed["wind_mph"]
        if wet_bulb < 32:
            centi += 32 - wet_bulb
        gpm_acre = u.div_he(centi * 27154, 6000)
        return {
            "task_id": tid, "status": "valid",
            "wet_bulb_f": wet_bulb, "start_wetbulb_f": start_f, "stop_wetbulb_f": stop_f,
            "rate_centi_in_hr": centi, "gpm_per_acre": gpm_acre,
            "run_required": wet_bulb <= start_f,
        }

    def fn_check_paint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("gal", "dens_cs", "voc_pct", "water_pct", "exempt_pct",
               "hap_pct", "solids_pct", "xfer_pct")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        bounds = (
            ("gal", 1, 100000), ("dens_cs", 100, 2000),
            ("voc_pct", 0, 100), ("water_pct", 0, 100), ("exempt_pct", 0, 100),
            ("hap_pct", 0, 100), ("solids_pct", 1, 100), ("xfer_pct", 0, 100),
        )
        nums = {}
        for k, lo, hi in bounds:
            cell = d.get(k)
            if not isinstance(cell, str):
                return u.inv(tid, "bad_input")
            x = u.csv_int(cell, lo, hi)
            if x is None:
                return u.inv(tid, "bad_input")
            nums[k] = x
        effective = nums["voc_pct"] - nums["water_pct"] - nums["exempt_pct"]
        if effective < 0:
            effective = 0
        voc_gal = u.div_he(nums["dens_cs"] * effective, 100)
        hap_gal = u.div_he(nums["dens_cs"] * nums["hap_pct"], 100)
        voc_solid = u.div_he(voc_gal * 100, nums["solids_pct"])
        hap_solid = u.div_he(hap_gal * 100, nums["solids_pct"])
        voc_emit = u.div_he(nums["gal"] * voc_gal * (100 - nums["xfer_pct"]), 10000)
        return {
            "task_id": tid, "status": "valid",
            "voc_coat_hg": voc_gal, "hap_coat_hg": hap_gal,
            "voc_solids_hg": voc_solid, "hap_solids_hg": hap_solid,
            "emitted_voc_lb": voc_emit,
            "voc_exceed": voc_solid > 350, "hap_exceed": hap_solid > 100,
        }

    CHECK_FNS = {
        "mfg-npdes-dmr-limit-load-audit": fn_check_npdes,
        "mfg-nsps-iiii-diesel-gen-100hr": fn_check_nsps,
        "mfg-orchard-chill-hours-utah-calc": fn_check_chill,
        "mfg-orchard-frost-wetbulb-gpm": fn_check_frost,
        "mfg-paint-booth-voc-hap-neshap": fn_check_paint,
    }
    return CHECK_FNS


def _init_b2():
    ALLOWED_FIELDS["mfg-phase2-esa-rsl-exceedance"].add("samples_csv")

    def c_tank(tid, d, u):
        req = ("tank_gal", "oz_gal", "ai_pct", "fills", "acres", "prior_oz", "cap_lb")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vals = {}
        limits = {"tank_gal": (1, 1000), "oz_gal": (1, 128), "ai_pct": (1, 100),
                  "fills": (1, 50), "acres": (1, 10000), "prior_oz": (0, 10000000), "cap_lb": (1, 100)}
        for k, (lo, hi) in limits.items():
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[k] = v
        prod_fill = vals["tank_gal"] * vals["oz_gal"]
        new_ai = u.div_he(prod_fill * vals["fills"] * vals["ai_pct"], 100)
        total_ai = vals["prior_oz"] + new_ai
        cap_oz = vals["cap_lb"] * vals["acres"] * 16
        return {
            "task_id": tid, "status": "valid",
            "water_gal_fill": vals["tank_gal"], "product_oz_fill": prod_fill,
            "total_ai_oz": total_ai, "cap_ai_oz": cap_oz,
            "cap_ok": total_ai <= cap_oz, "headroom_oz": cap_oz - total_ai,
        }

    def c_esa(tid, d, u):
        req = ("matrix", "basis", "unit", "samples")
        allowed = set(req) | {"samples_csv"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        if "samples" in d and "samples_csv" in d:
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k != "samples" and (k not in d or d[k] is None)]
        if "samples_csv" in d:
            if d["samples_csv"] is None:
                missing.append("samples_csv")
        elif "samples" not in d or d["samples"] is None:
            missing.append("samples")
        if missing:
            return u.need(tid, missing)
        matrix = d["matrix"]
        basis = d["basis"]
        unit = d["unit"]
        if type(matrix) is not str or matrix not in ("soil", "gw"):
            return u.inv(tid, "bad_field")
        if type(basis) is not str or basis not in ("residential", "industrial"):
            return u.inv(tid, "bad_field")
        if type(unit) is not str:
            return u.inv(tid, "bad_field")
        if (matrix == "soil" and unit not in ("mg_kg", "ug_kg")) or (matrix == "gw" and unit not in ("mg_l", "ug_l")):
            return u.inv(tid, "bad_field")
        rsls = {
            "soil": {"arsenic": (680, 3000), "lead": (400000, 800000), "benzo(a)pyrene": (110, 1100),
                     "tph-diesel": (500000, 2500000), "pce": (3000, 30000)},
            "gw": {"arsenic": (10, 50), "lead": (15, 100), "benzo(a)pyrene": (1, 5),
                   "tph-diesel": (500, 2500), "pce": (5, 50)},
        }
        records = []
        if "samples_csv" in d:
            raw = d["samples_csv"]
            parsed = u.parse_csv(raw, ("analyte", "conc", "depth_ft"), 20)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if len(row) != 3:
                    return u.inv(tid, "bad_field")
                a = u.str_id(row[0], 40)
                cv = u.csv_int(row[1], 0, 100000000)
                dv = u.csv_int(row[2], 0, 10000)
                if a is None or cv is None or dv is None:
                    return u.inv(tid, "bad_field")
                records.append((a, cv, dv))
        else:
            items = d["samples"]
            if type(items) is not list or len(items) < 1 or len(items) > 20:
                return u.inv(tid, "bad_field")
            for it in items:
                if type(it) is not dict or set(it.keys()) != {"analyte", "conc", "depth"}:
                    return u.inv(tid, "bad_field")
                a = u.str_id(it["analyte"], 40)
                cv = u.int_in(it["conc"], 0, 100000000)
                dv = u.int_in(it["depth"], 0, 10000)
                if a is None or cv is None or dv is None:
                    return u.inv(tid, "bad_field")
                records.append((a, cv, dv))
        out_rows = []
        flagged = []
        col = 0 if basis == "residential" else 1
        for a, cv, dv in records:
            if a not in rsls[matrix]:
                return u.inv(tid, "bad_field")
            ug = cv * 1000 if unit.startswith("mg_") else cv
            limit = rsls[matrix][a][col]
            over = ug > limit
            if over and a not in flagged:
                flagged.append(a)
            out_rows.append({"analyte": a, "depth": dv, "conc_ug": ug,
                             "conc_mg": u.div_he(ug, 1000), "rsl_ug": limit, "exceeds": over})
        return {
            "task_id": tid, "status": "valid", "matrix": matrix, "basis": basis,
            "rows": out_rows, "exceed_count": sum(1 for r in out_rows if r["exceeds"]),
            "flagged": sorted(flagged),
        }

    def c_bale(tid, d, u):
        req = ("gross_lb", "moisture_pct", "prohibitive_pct", "price_cents")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        bounds = {"gross_lb": (1, 200000), "moisture_pct": (0, 50),
                  "prohibitive_pct": (0, 100), "price_cents": (1, 500)}
        v = {}
        for k, (lo, hi) in bounds.items():
            x = u.int_in(d[k], lo, hi)
            if x is None:
                return u.inv(tid, "bad_field")
            v[k] = x
        over_moist = max(0, v["moisture_pct"] - 2)
        mded = u.div_he(v["gross_lb"] * over_moist, 100)
        adjusted = v["gross_lb"] - mded
        p = v["prohibitive_pct"]
        if p <= 2:
            grade, oded = "A", 0
        elif p <= 5:
            grade, oded = "B", u.div_he(adjusted * 3, 100)
        else:
            grade, oded = "C", u.div_he(adjusted * 10, 100)
        net = adjusted - oded
        return {
            "task_id": tid, "status": "valid", "grade": grade,
            "moisture_deduction_lb": mded, "adjusted_lb": adjusted,
            "outthrow_deduction_lb": oded, "net_lb": net,
            "net_pay_cents": net * v["price_cents"],
        }

    def c_bloom(tid, d, u):
        req = ("tox", "bloom_start", "bloom_end", "spray_date", "hour", "hives")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        if type(d["tox"]) is not str or d["tox"] not in ("low", "moderate", "high"):
            return u.inv(tid, "bad_field")
        bs = u.parse_date(d["bloom_start"])
        be = u.parse_date(d["bloom_end"])
        sd = u.parse_date(d["spray_date"])
        hour = u.int_in(d["hour"], 0, 23)
        hives = d["hives"]
        if bs is None or be is None or sd is None or hour is None or type(hives) is not bool or be < bs:
            return u.inv(tid, "bad_field")
        bloom_now = bs <= sd <= be
        day_forage = 7 <= hour <= 18
        block = hives and d["tox"] == "high" and (bloom_now or day_forage)
        return {
            "task_id": tid, "status": "valid", "open_bloom": bloom_now,
            "daytime_foraging": day_forage, "hives_present": hives,
            "blocked": block, "action": "block" if block else "allow",
        }

    def c_pond(tid, d, u):
        req = ("species", "weight_g", "temp_c", "count", "mortality", "fcr_x100", "bag_kg")
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(set(req)):
            return u.inv(tid, "bad_shape")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        sp = d["species"]
        if type(sp) is not str or sp not in ("tilapia", "catfish"):
            return u.inv(tid, "bad_field")
        bounds = {"weight_g": (1, 100000), "temp_c": (0, 45), "count": (1, 1000000),
                  "mortality": (0, 1000000), "fcr_x100": (100, 400), "bag_kg": (1, 1000)}
        vals = {}
        for k, (lo, hi) in bounds.items():
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[k] = v
        if vals["mortality"] > vals["count"]:
            return u.inv(tid, "bad_field")
        def c_interp(x, xs, ys):
            if x <= xs[0]:
                return ys[0]
            if x >= xs[-1]:
                return ys[-1]
            for i in range(len(xs) - 1):
                if xs[i] <= x <= xs[i + 1]:
                    return ys[i] + u.div_he((ys[i + 1] - ys[i]) * (x - xs[i]), xs[i + 1] - xs[i])
            return ys[-1]
        wt_x = (0, 100, 500, 1000, 5000)
        wt_til = (500, 300, 200, 120, 60)
        wt_cat = (400, 250, 150, 90, 50)
        tp_x = (10, 20, 30, 40)
        tp_y = (50, 100, 100, 60)
        base_rate = c_interp(vals["weight_g"], wt_x, wt_til if sp == "tilapia" else wt_cat)
        temp_factor = c_interp(vals["temp_c"], tp_x, tp_y)
        rate_bp = u.div_he(base_rate * temp_factor, 100)
        alive = vals["count"] - vals["mortality"]
        biomass_g = vals["weight_g"] * alive
        daily_g = u.div_he(biomass_g * rate_bp, 10000)
        weekly_g = daily_g * 7
        weekly_kg = u.div_he(weekly_g, 1000)
        bags = (weekly_kg + vals["bag_kg"] - 1) // vals["bag_kg"]
        gain_g = u.div_he(weekly_g * 100, vals["fcr_x100"])
        return {
            "task_id": tid, "status": "valid", "survivors": alive,
            "biomass_kg": u.div_he(biomass_g, 1000), "rate_pct_x100": rate_bp,
            "daily_feed_g": daily_g, "weekly_feed_kg": weekly_kg,
            "feed_bags": bags, "next_biomass_kg": u.div_he(biomass_g + gain_g, 1000),
        }

    CHECK_FNS = {
        "mfg-pesticide-tank-mix-ai-cap-qa": c_tank,
        "mfg-phase2-esa-rsl-exceedance": c_esa,
        "mfg-plastic-bale-moisture-grade": c_bale,
        "mfg-pollinator-bloom-spray-gate": c_bloom,
        "mfg-pond-fish-feed-biomass-curve": c_pond,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_riparian(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        missing = []
        for k in ("stream_id", "buffer_ft"):
            if d.get(k) is None:
                missing.append(k)
        cv = d.get("stations_csv")
        jv = d.get("stations")
        if cv is None and jv is None:
            missing.append("stations_csv")
        if missing:
            return u.need(tid, missing)
        sid = u.str_id(d.get("stream_id"), 80)
        if sid is None:
            return u.inv(tid, "bad_value")
        buf = u.int_in(d.get("buffer_ft"), 1, 1000)
        if buf is None or buf not in (35, 50, 100):
            return u.inv(tid, "bad_value")
        pts = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_csv(cv, ("station_ft", "offset_ft"), max_rows=50)
            if not parsed:
                return u.inv(tid, "bad_value")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_value")
                a = u.csv_int(row[0], 0, 1000000)
                b = u.csv_int(row[1], 0, 10000)
                if a is None or b is None:
                    return u.inv(tid, "bad_value")
                pts.append((a, b))
        else:
            if not isinstance(jv, list) or len(jv) == 0 or len(jv) > 50:
                return u.inv(tid, "bad_value")
            for rec in jv:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_value")
                a = u.int_in(rec.get("station_ft"), 0, 1000000)
                b = u.int_in(rec.get("offset_ft"), 0, 10000)
                if a is None or b is None:
                    return u.inv(tid, "bad_value")
                pts.append((a, b))
        stations = [p[0] for p in pts]
        offsets = [p[1] for p in pts]
        low = min(offsets)
        return {"task_id": tid, "status": "valid", "stream_id": sid, "buffer_ft": buf,
                "min_offset_ft": low, "compliant": low >= buf,
                "fence_lf": max(stations) - min(stations), "station_count": len(pts)}

    def fn_check_grazing(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        keys = ("paddock_id", "acres", "forage_dm", "residual_dm", "util_pct", "bw_lbs", "head", "start_date")
        missing = [k for k in keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("paddock_id"), 80)
        acres = u.int_in(d.get("acres"), 1, 100000)
        forage = u.int_in(d.get("forage_dm"), 0, 20000)
        resid = u.int_in(d.get("residual_dm"), 0, 20000)
        util = u.int_in(d.get("util_pct"), 1, 100)
        bw = u.int_in(d.get("bw_lbs"), 100, 3000)
        head = u.int_in(d.get("head"), 1, 10000)
        start = u.parse_date(d.get("start_date"))
        if pid is None or acres is None or forage is None or resid is None or util is None or bw is None or head is None or start is None:
            return u.inv(tid, "bad_value")
        diff = forage - resid
        avail = 0 if diff <= 0 else u.div_he(diff * util, 100)
        total = avail * acres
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

    def fn_check_sawmill(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = ("log_lot_id", "log_bf", "lumber_bf", "target_mc", "core_mc")
        missing = [k for k in need if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_check_seed(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        keys = ("field_id", "acres", "target_seeds", "germ_pct", "row_in", "bag_seeds")
        missing = [k for k in keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        fid = u.str_id(d.get("field_id"), 80)
        acres = u.int_in(d.get("acres"), 1, 100000)
        target = u.int_in(d.get("target_seeds"), 1000, 1000000)
        germ = u.int_in(d.get("germ_pct"), 1, 100)
        row_in = u.int_in(d.get("row_in"), 1, 120)
        bag = u.int_in(d.get("bag_seeds"), 1000, 10000000)
        if fid is None or acres is None or target is None or germ is None or row_in is None or bag is None:
            return u.inv(tid, "bad_value")
        adjusted = (acres * target * 100 + germ - 1) // germ
        bags = (adjusted + bag - 1) // bag
        spacing = u.div_he(627264000, target * row_in)
        return {"task_id": tid, "status": "valid", "field_id": fid, "adjusted_seeds": adjusted,
                "bags": bags, "spacing_in_x100": spacing}

    def fn_check_septic(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        keys = ("system_id", "bedrooms", "gpd_per_bed", "ltar_x100", "trench_w_ft")
        missing = [k for k in keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "mfg-riparian-buffer-fence-audit": fn_check_riparian,
        "mfg-rotational-grazing-aum-days": fn_check_grazing,
        "mfg-sawmill-log-scale-overrun-kiln": fn_check_sawmill,
        "mfg-seed-population-planter-order": fn_check_seed,
        "mfg-septic-perc-trench-dose-calc": fn_check_septic,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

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
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
