#!/usr/bin/env python3
"""Clean-room independent verifier for sw-game-lua-mod-sandbox-audit."""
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
  "sw-game-lua-mod-sandbox-audit": "sw-game-lua-mod-sandbox-audit",
  "sw-game-matchmaking-mmr-bucket-qa": "sw-game-matchmaking-mmr-bucket-qa",
  "sw-game-music-stem-loop-samples": "sw-game-music-stem-loop-samples",
  "sw-game-navmesh-doorway-audit": "sw-game-navmesh-doorway-audit",
  "sw-game-netcode-bitpack-struct-qa": "sw-game-netcode-bitpack-struct-qa",
  "sw-game-nineslice-border-audit": "sw-game-nineslice-border-audit",
  "sw-game-occlusion-portal-leak-qa": "sw-game-occlusion-portal-leak-qa",
  "sw-game-orm-normal-convention-qa": "sw-game-orm-normal-convention-qa",
  "sw-game-parallax-tile-seam-qa": "sw-game-parallax-tile-seam-qa",
  "sw-game-particle-pool-overdraw-qa": "sw-game-particle-pool-overdraw-qa",
  "sw-game-pbr-albedo-range-lint": "sw-game-pbr-albedo-range-lint",
  "sw-game-physics-fixed-dt-audit": "sw-game-physics-fixed-dt-audit",
  "sw-game-pixelart-palette-lut": "sw-game-pixelart-palette-lut",
  "sw-game-procedural-loot-seed-test": "sw-game-procedural-loot-seed-test",
  "sw-game-projectile-kiting-balance": "sw-game-projectile-kiting-balance",
  "sw-game-skeleton-bone-map-lint": "sw-game-skeleton-bone-map-lint",
  "sw-game-skill-tree-dag-reach": "sw-game-skill-tree-dag-reach",
  "sw-game-spatial-audio-atten-qa": "sw-game-spatial-audio-atten-qa",
  "sw-game-spawn-wave-budget-qa": "sw-game-spawn-wave-budget-qa",
  "sw-game-sprite-atlas-trim-waste": "sw-game-sprite-atlas-trim-waste"
}
REQ_FIELDS = {
  "sw-game-lua-mod-sandbox-audit": [
    "script",
    "timeout_ms",
    "allowed_imports"
  ],
  "sw-game-matchmaking-mmr-bucket-qa": [
    "max_mmr",
    "cutoffs",
    "party_max_gap",
    "wait_initial_ms",
    "wait_max_ms",
    "wait_step_ms"
  ],
  "sw-game-music-stem-loop-samples": [
    "bars",
    "beats",
    "bpm",
    "sample_rate",
    "actual_samples"
  ],
  "sw-game-navmesh-doorway-audit": [
    "agent_radius_mm",
    "margin_mm",
    "narrowest_doorway_mm",
    "max_slope_deg",
    "walkable_ramp_deg",
    "step_height_mm",
    "stair_riser_mm"
  ],
  "sw-game-netcode-bitpack-struct-qa": [
    "pos_min",
    "pos_max",
    "pos_step",
    "angle_min",
    "angle_max",
    "angle_step",
    "health_min",
    "health_max",
    "health_step"
  ],
  "sw-game-nineslice-border-audit": [
    "panels"
  ],
  "sw-game-occlusion-portal-leak-qa": [
    "cells",
    "portals"
  ],
  "sw-game-orm-normal-convention-qa": [
    "shader_target",
    "textures",
    "factors"
  ],
  "sw-game-parallax-tile-seam-qa": [
    "layers",
    "view_w",
    "view_h",
    "tolerance"
  ],
  "sw-game-particle-pool-overdraw-qa": [
    "emitters"
  ],
  "sw-game-pbr-albedo-range-lint": [
    "material",
    "samples"
  ],
  "sw-game-physics-fixed-dt-audit": [
    "code",
    "frame_dt_ms",
    "fixed_dt_ms"
  ],
  "sw-game-pixelart-palette-lut": [
    "palette",
    "pixels",
    "team_lut"
  ],
  "sw-game-procedural-loot-seed-test": [
    "seed",
    "draws",
    "modulo"
  ],
  "sw-game-projectile-kiting-balance": [
    "pairs"
  ],
  "sw-game-skeleton-bone-map-lint": [
    "bones",
    "map"
  ],
  "sw-game-skill-tree-dag-reach": [
    "nodes",
    "max"
  ],
  "sw-game-spatial-audio-atten-qa": [
    "sfx"
  ],
  "sw-game-spawn-wave-budget-qa": [
    "spawners",
    "spawns",
    "cap"
  ],
  "sw-game-sprite-atlas-trim-waste": [
    "aw",
    "ah",
    "pad",
    "rects"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-game-lua-mod-sandbox-audit": [
    "allowed_imports",
    "instruction_limit",
    "script",
    "timeout_ms"
  ],
  "sw-game-matchmaking-mmr-bucket-qa": [
    "cutoffs",
    "max_mmr",
    "party_max_gap",
    "wait_initial_ms",
    "wait_max_ms",
    "wait_step_ms"
  ],
  "sw-game-music-stem-loop-samples": [
    "actual_samples",
    "bars",
    "beats",
    "bpm",
    "sample_rate"
  ],
  "sw-game-navmesh-doorway-audit": [
    "agent_radius_mm",
    "margin_mm",
    "max_slope_deg",
    "narrowest_doorway_mm",
    "stair_riser_mm",
    "step_height_mm",
    "walkable_ramp_deg"
  ],
  "sw-game-netcode-bitpack-struct-qa": [
    "angle_max",
    "angle_min",
    "angle_step",
    "health_max",
    "health_min",
    "health_step",
    "pos_max",
    "pos_min",
    "pos_step"
  ],
  "sw-game-nineslice-border-audit": [
    "panels"
  ],
  "sw-game-occlusion-portal-leak-qa": [
    "cells",
    "portals"
  ],
  "sw-game-orm-normal-convention-qa": [
    "factors",
    "shader_target",
    "textures"
  ],
  "sw-game-parallax-tile-seam-qa": [
    "layers",
    "tolerance",
    "view_h",
    "view_w"
  ],
  "sw-game-particle-pool-overdraw-qa": [
    "emitters"
  ],
  "sw-game-pbr-albedo-range-lint": [
    "material",
    "samples"
  ],
  "sw-game-physics-fixed-dt-audit": [
    "code",
    "fixed_dt_ms",
    "frame_dt_ms"
  ],
  "sw-game-pixelart-palette-lut": [
    "palette",
    "pixels",
    "team_lut"
  ],
  "sw-game-procedural-loot-seed-test": [
    "draws",
    "modulo",
    "seed"
  ],
  "sw-game-projectile-kiting-balance": [
    "pairs",
    "pairs_csv"
  ],
  "sw-game-skeleton-bone-map-lint": [
    "bones",
    "map"
  ],
  "sw-game-skill-tree-dag-reach": [
    "max",
    "nodes"
  ],
  "sw-game-spatial-audio-atten-qa": [
    "sfx"
  ],
  "sw-game-spawn-wave-budget-qa": [
    "cap",
    "spawners",
    "spawns"
  ],
  "sw-game-sprite-atlas-trim-waste": [
    "ah",
    "aw",
    "pad",
    "rects"
  ]
}.items()}
CSV_MODES = {
  "sw-game-projectile-kiting-balance": [
    "pairs",
    "pairs_csv"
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
    def fn_check_lua_sandbox(tid, d, u):
        if type(d) is not dict and not isinstance(d, dict):
            return u.inv(tid, "not_object")
        keys = {"script", "timeout_ms", "allowed_imports", "instruction_limit"}
        bad = False
        for key in d.keys():
            if key not in keys:
                bad = True
        if bad:
            return u.inv(tid, "unknown_field")
        need = []
        for key in ("script", "timeout_ms", "allowed_imports"):
            if not (key in d) or d[key] is None:
                need.append(key)
        if len(need):
            return u.need(tid, need)
        src = d["script"]
        if not isinstance(src, str) or len(src) == 0 or len(src) > 2000:
            return u.inv(tid, "bad_script")
        tmo = u.int_in(d["timeout_ms"], 100, 60000)
        if tmo is None:
            return u.inv(tid, "bad_timeout")
        al = d["allowed_imports"]
        if not isinstance(al, list) or len(al) > 64:
            return u.inv(tid, "bad_allowed_imports")
        names = []
        for item in al:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 32:
                return u.inv(tid, "bad_allowed_imports")
            names.append(item)
        ins = 1000000
        if "instruction_limit" in d and d["instruction_limit"] is not None:
            ins = u.int_in(d["instruction_limit"], 1000, 10000000)
            if ins is None:
                return u.inv(tid, "bad_instruction_limit")
        permits = set(["math", "string", "table", "utf8", "bit", "coroutine"])
        dis = any(item not in permits for item in names)
        found = []
        if src.find("io.") >= 0:
            found.append("io_call")
        if src.find("os.") >= 0:
            found.append("os_call")
        if src.find("debug.") >= 0:
            found.append("debug_call")
        if src.find("loadstring") >= 0:
            found.append("loadstring")
        if src.find("ffi") >= 0:
            found.append("ffi")
        if dis:
            found.append("disallowed_import")
        found = sorted(found)
        return {
            "task_id": tid,
            "status": "valid",
            "violations": found,
            "safe": len(found) == 0,
            "timeout_ms": tmo,
            "instruction_limit": ins,
            "script_len": len(src),
        }

    def fn_check_mmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = set(["max_mmr", "cutoffs", "party_max_gap", "wait_initial_ms", "wait_max_ms", "wait_step_ms"])
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        missing = []
        for key in ("max_mmr", "cutoffs", "party_max_gap", "wait_initial_ms", "wait_max_ms", "wait_step_ms"):
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        top = u.int_in(d["max_mmr"], 1, 10000000)
        if top is None:
            return u.inv(tid, "bad_max_mmr")
        lst = d["cutoffs"]
        if not isinstance(lst, list) or len(lst) < 1 or len(lst) > 64:
            return u.inv(tid, "bad_cutoffs")
        bounds = []
        for elem in lst:
            n = u.int_in(elem, 0, 10000000)
            if n is None or n > top:
                return u.inv(tid, "bad_cutoffs")
            bounds.append(n)
        max_gap = u.int_in(d["party_max_gap"], 0, 10000000)
        if max_gap is None:
            return u.inv(tid, "bad_party_gap")
        start = u.int_in(d["wait_initial_ms"], 100, 600000)
        end = u.int_in(d["wait_max_ms"], 100, 600000)
        step = u.int_in(d["wait_step_ms"], 1, 600000)
        if start is None or end is None or step is None:
            return u.inv(tid, "bad_wait")
        ordered = bounds[0] == 0
        prev = bounds[0]
        for cur in bounds[1:]:
            if cur <= prev:
                ordered = False
            prev = cur
        widths = []
        if ordered:
            for idx in range(1, len(bounds)):
                widths.append(bounds[idx] - bounds[idx - 1])
            widths.append(top - bounds[-1] + 1)
        part = ordered and len(widths) > 0 and sum(widths) == top + 1
        party = max_gap <= top
        wait = start <= end and step > 0 and (end - start) % step == 0
        steps = -1 if (start > end or step <= 0) else (end - start) // step
        return {
            "task_id": tid,
            "status": "valid",
            "division_count": len(bounds),
            "widths": widths,
            "partition_ok": part,
            "party_ok": party,
            "wait_ok": wait,
            "wait_steps": steps,
            "all_ok": part and party and wait,
        }

    def fn_check_stem_loop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = set(["bars", "beats", "bpm", "sample_rate", "actual_samples"])
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        missing = []
        for key in ("bars", "beats", "bpm", "sample_rate", "actual_samples"):
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        bars = u.int_in(d["bars"], 1, 100000)
        if bars is None:
            return u.inv(tid, "bad_bars")
        beats = u.int_in(d["beats"], 1, 32)
        if beats is None:
            return u.inv(tid, "bad_beats")
        bpm = u.int_in(d["bpm"], 20, 600)
        if bpm is None:
            return u.inv(tid, "bad_bpm")
        rate = u.int_in(d["sample_rate"], 8000, 192000)
        if rate is None:
            return u.inv(tid, "bad_sample_rate")
        actual = u.int_in(d["actual_samples"], 0, 10000000000)
        if actual is None:
            return u.inv(tid, "bad_actual_samples")
        total = bars * beats * 60 * rate
        q, r = divmod(total, bpm)
        twice = 2 * r
        if twice > bpm or (twice == bpm and q % 2 == 1):
            q += 1
        drift = actual - q
        delta = -drift if drift < 0 else drift
        return {
            "task_id": tid,
            "status": "valid",
            "expected_samples": q,
            "remainder": r,
            "drift": drift,
            "abs_drift": delta,
            "seam": delta > 1,
            "exact": r == 0,
        }

    def fn_check_navmesh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = set(["agent_radius_mm", "margin_mm", "narrowest_doorway_mm", "max_slope_deg", "walkable_ramp_deg", "step_height_mm", "stair_riser_mm"])
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        req = ("agent_radius_mm", "margin_mm", "narrowest_doorway_mm", "max_slope_deg", "walkable_ramp_deg", "step_height_mm", "stair_riser_mm")
        missing = []
        for key in req:
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        r = u.int_in(d["agent_radius_mm"], 10, 5000)
        if r is None:
            return u.inv(tid, "bad_agent_radius")
        m = u.int_in(d["margin_mm"], 0, 5000)
        if m is None:
            return u.inv(tid, "bad_margin")
        door = u.int_in(d["narrowest_doorway_mm"], 1, 20000)
        if door is None:
            return u.inv(tid, "bad_doorway")
        ms = u.int_in(d["max_slope_deg"], 0, 90)
        rs = u.int_in(d["walkable_ramp_deg"], 0, 90)
        if ms is None or rs is None:
            return u.inv(tid, "bad_slope")
        sh = u.int_in(d["step_height_mm"], 1, 5000)
        sr = u.int_in(d["stair_riser_mm"], 0, 5000)
        if sh is None or sr is None:
            return u.inv(tid, "bad_step")
        need = 2 * r + m
        d_ok = need <= door
        s_ok = ms >= rs
        t_ok = sh >= sr
        return {
            "task_id": tid,
            "status": "valid",
            "clearance_mm": need,
            "doorway_ok": d_ok,
            "slope_ok": s_ok,
            "step_ok": t_ok,
            "all_ok": d_ok and s_ok and t_ok,
        }

    def fn_check_bitpack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = set(["pos_min", "pos_max", "pos_step", "angle_min", "angle_max", "angle_step", "health_min", "health_max", "health_step"])
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        req = ("pos_min", "pos_max", "pos_step", "angle_min", "angle_max", "angle_step", "health_min", "health_max", "health_step")
        missing = []
        for key in req:
            if key not in d or d[key] is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        pmn = u.int_in(d["pos_min"], -10000000, 10000000)
        pmx = u.int_in(d["pos_max"], -10000000, 10000000)
        pst = u.int_in(d["pos_step"], 1, 1000000)
        amn = u.int_in(d["angle_min"], -3600, 3600)
        amx = u.int_in(d["angle_max"], -3600, 3600)
        ast = u.int_in(d["angle_step"], 1, 1000000)
        hmn = u.int_in(d["health_min"], 0, 1000000)
        hmx = u.int_in(d["health_max"], 0, 1000000)
        hst = u.int_in(d["health_step"], 1, 1000000)
        if pmn is None or pmx is None or pst is None or amn is None or amx is None or ast is None or hmn is None or hmx is None or hst is None:
            return u.inv(tid, "bad_field")
        if pmn > pmx or amn > amx or hmn > hmx:
            return u.inv(tid, "bad_range")
        psteps = -(-(pmx - pmn) // pst)
        asteps = -(-(amx - amn) // ast)
        hsteps = -(-(hmx - hmn) // hst)
        pbits = (psteps).bit_length()
        abits = (asteps).bit_length()
        hbits = (hsteps).bit_length()
        top_step = max(pst, ast, hst)
        return {
            "task_id": tid,
            "status": "valid",
            "field_bits": {"position": pbits, "angle": abits, "health": hbits},
            "total_bits": pbits + abits + hbits,
            "max_quant_error_num": top_step,
            "max_quant_error_den": 2,
        }

    CHECK_FNS = {
        "sw-game-lua-mod-sandbox-audit": fn_check_lua_sandbox,
        "sw-game-matchmaking-mmr-bucket-qa": fn_check_mmr,
        "sw-game-music-stem-loop-samples": fn_check_stem_loop,
        "sw-game-navmesh-doorway-audit": fn_check_navmesh,
        "sw-game-netcode-bitpack-struct-qa": fn_check_bitpack,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_nineslice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in REQ_FIELDS["sw-game-nineslice-border-audit"]:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        arr = d["panels"]
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 64:
            return u.inv(tid, "bad_panels")
        cws = []
        chs = []
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_panel")
            vals = []
            for key, lo in (("width", 1), ("height", 1), ("left", 0), ("right", 0), ("top", 0), ("bottom", 0)):
                v = u.int_in(item.get(key), lo, 1000000)
                if v is None:
                    return u.inv(tid, "bad_panel_field")
                vals.append(v)
            w, h, l, r, t, b = vals
            if l + r >= w or t + b >= h:
                return u.inv(tid, "border_exceeds_dim")
            cws.append(w - l - r)
            chs.append(h - t - b)
        return {"task_id": tid, "status": "valid", "panel_count": len(arr), "min_center_w": min(cws), "min_center_h": min(chs)}

    def fn_check_portal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in REQ_FIELDS["sw-game-occlusion-portal-leak-qa"] if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        cs = d["cells"]
        ps = d["portals"]
        if not isinstance(cs, list) or len(cs) == 0 or len(cs) > 64:
            return u.inv(tid, "bad_cells")
        if not isinstance(ps, list) or len(ps) == 0 or len(ps) > 256:
            return u.inv(tid, "bad_portals")
        rooms = {}
        for row in cs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_cell")
            cid = u.str_id(row.get("id"))
            bounds = [u.int_in(row.get(k), -1000000, 1000000) for k in ("x0", "y0", "x1", "y1")]
            if cid is None or any(v is None for v in bounds):
                return u.inv(tid, "bad_cell")
            x0, y0, x1, y1 = bounds
            if x0 >= x1 or y0 >= y1:
                return u.inv(tid, "bad_cell_bounds")
            if cid in rooms:
                return u.inv(tid, "duplicate_cell")
            rooms[cid] = [x0, y0, x1, y1]
        area = 0
        for row in ps:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_portal")
            a = u.str_id(row.get("a"))
            b = u.str_id(row.get("b"))
            axis = row.get("axis")
            pos = u.int_in(row.get("pos"), -1000000, 1000000)
            lo = u.int_in(row.get("lo"), -1000000, 1000000)
            hi = u.int_in(row.get("hi"), -1000000, 1000000)
            if a is None or b is None or axis not in ("x", "y") or pos is None or lo is None or hi is None:
                return u.inv(tid, "bad_portal")
            if a == b:
                return u.inv(tid, "same_room")
            if a not in rooms or b not in rooms:
                return u.inv(tid, "unknown_cell")
            if lo >= hi:
                return u.inv(tid, "empty_opening")
            ra = rooms[a]
            rb = rooms[b]
            if axis == "x":
                ok_plane = (ra[2] == pos and rb[0] == pos) or (rb[2] == pos and ra[0] == pos)
                low = ra[1] if ra[1] > rb[1] else rb[1]
                high = ra[3] if ra[3] < rb[3] else rb[3]
            else:
                ok_plane = (ra[3] == pos and rb[1] == pos) or (rb[3] == pos and ra[1] == pos)
                low = ra[0] if ra[0] > rb[0] else rb[0]
                high = ra[2] if ra[2] < rb[2] else rb[2]
            if not ok_plane:
                return u.inv(tid, "portal_not_on_shared_plane")
            if low >= high or lo < low or hi > high:
                return u.inv(tid, "opening_outside_shared_plane")
            area += hi - lo
        return {"task_id": tid, "status": "valid", "cell_count": len(cs), "portal_count": len(ps), "total_area": area}

    def fn_check_orm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in REQ_FIELDS["sw-game-orm-normal-convention-qa"] if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        target = d["shader_target"]
        tex = d["textures"]
        fac = d["factors"]
        if not isinstance(target, str) or target not in ("opengl", "directx"):
            return u.inv(tid, "bad_shader_target")
        if not isinstance(tex, list) or len(tex) < 1 or len(tex) > 128:
            return u.inv(tid, "bad_textures")
        if not isinstance(fac, dict):
            return u.inv(tid, "bad_factors")
        total = 0
        for name in ("roughness", "metalness", "ao"):
            val = u.int_in(fac.get(name), 0, 1000)
            if val is None:
                return u.inv(tid, "factor_out_of_range")
            total += val
        oc = 0
        nc = 0
        wanted = "+y" if target == "opengl" else "-y"
        for entry in tex:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_texture")
            kind = entry.get("kind")
            srgb = entry.get("srgb")
            if kind not in ("orm", "normal", "albedo") or not isinstance(srgb, bool):
                return u.inv(tid, "bad_texture")
            if kind == "orm":
                if srgb is True:
                    return u.inv(tid, "orm_srgb_enabled")
                oc += 1
            if kind == "normal":
                ny = entry.get("normal_y")
                if ny not in ("+y", "-y"):
                    return u.inv(tid, "bad_normal_y")
                if ny != wanted:
                    return u.inv(tid, "normal_handedness_mismatch")
                nc += 1
        return {"task_id": tid, "status": "valid", "texture_count": len(tex), "orm_count": oc, "normal_count": nc, "factor_sum": total}

    def fn_check_parallax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in REQ_FIELDS["sw-game-parallax-tile-seam-qa"] if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        rows = d["layers"]
        vw = u.int_in(d["view_w"], 1, 1000000)
        vh = u.int_in(d["view_h"], 1, 1000000)
        tol = u.int_in(d["tolerance"], 0, 1000000)
        if vw is None or vh is None or tol is None:
            return u.inv(tid, "bad_dimensions")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 64:
            return u.inv(tid, "bad_layers")
        last = -1
        peak = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_layer")
            sp = u.int_in(row.get("speed"), 0, 1000)
            df = u.int_in(row.get("edge_diff"), 0, 1000000)
            tw = u.int_in(row.get("tile_w"), 1, 1000000)
            th = u.int_in(row.get("tile_h"), 1, 1000000)
            if sp is None or df is None or tw is None or th is None:
                return u.inv(tid, "bad_layer")
            if sp < last:
                return u.inv(tid, "scroll_not_monotonic")
            last = sp
            if sp > peak:
                peak = sp
            if df > tol:
                return u.inv(tid, "seam_mismatch")
            if vw % tw != 0 or vh % th != 0:
                return u.inv(tid, "aspect_not_fit")
        return {"task_id": tid, "status": "valid", "layer_count": len(rows), "max_speed": peak, "seams_ok": True, "ratio_ok": True}

    def fn_check_particles(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in REQ_FIELDS["sw-game-particle-pool-overdraw-qa"] if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        rows = d["emitters"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 64:
            return u.inv(tid, "bad_emitters")
        sum_peak = 0
        top_peak = 0
        top_steady = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_emitter")
            sr = u.int_in(row.get("spawn_rate"), 0, 10000000)
            lm = u.int_in(row.get("lifetime_ms"), 1, 600000)
            bu = u.int_in(row.get("burst"), 0, 1000000)
            cp = u.int_in(row.get("cap"), 1, 10000000)
            sz = u.int_in(row.get("size"), 1, 1000000)
            if sr is None or lm is None or bu is None or cp is None or sz is None:
                return u.inv(tid, "bad_emitter_field")
            if cp > 1000000 or sz > 4096:
                return u.inv(tid, "emitter_oom")
            steady = u.div_he(sr * lm, 1000)
            peak = steady + bu
            if peak > cp:
                return u.inv(tid, "emitter_cap_clipped")
            sum_peak += peak
            if peak > top_peak:
                top_peak = peak
            if steady > top_steady:
                top_steady = steady
        return {"task_id": tid, "status": "valid", "emitter_count": len(rows), "total_peak": sum_peak, "max_peak": top_peak, "max_steady": top_steady}

    CHECK_FNS = {
        "sw-game-nineslice-border-audit": fn_check_nineslice,
        "sw-game-occlusion-portal-leak-qa": fn_check_portal,
        "sw-game-orm-normal-convention-qa": fn_check_orm,
        "sw-game-parallax-tile-seam-qa": fn_check_parallax,
        "sw-game-particle-pool-overdraw-qa": fn_check_particles,
    }
    return CHECK_FNS


def _init_b2():
    T_PBR = "sw-game-pbr-albedo-range-lint"

    T_FIX = "sw-game-physics-fixed-dt-audit"

    T_PAL = "sw-game-pixelart-palette-lut"

    T_SEED = "sw-game-procedural-loot-seed-test"

    T_KITE = "sw-game-projectile-kiting-balance"

    def check_pbr(tid, d, u):
        material = u.str_id(d.get("material"), 24)
        if material != "dielectric" and material != "metal":
            return u.inv(tid, "bad_value")
        samples = d.get("samples")
        if type(samples) is not list or len(samples) < 1 or len(samples) > 64:
            return u.inv(tid, "bad_value")
        clean = []
        for item in samples:
            num = u.int_in(item, 0, 255)
            if num is None:
                return u.inv(tid, "bad_value")
            clean.append(num)
        total = len(clean)
        if material == "dielectric":
            floor_v, ceil_v = 30, 240
        else:
            floor_v, ceil_v = 0, 255
        below = sum(1 for num in clean if num < floor_v)
        above = sum(1 for num in clean if num > ceil_v)
        if below > 0 and above > 0:
            tag = "clip_both"
        elif below > 0:
            tag = "clip_low"
        elif above > 0:
            tag = "clip_high"
        else:
            tag = "pass"
        avg = u.div_he(sum(clean), total)
        return {"task_id": tid, "status": "valid", "material": material, "count": total,
                "min_srgb": min(clean), "max_srgb": max(clean), "mean_srgb": avg,
                "low_count": below, "high_count": above, "verdict": tag}

    def check_fixed(tid, d, u):
        source = d.get("code")
        if type(source) is not str or len(source) < 1 or len(source) > 2000:
            return u.inv(tid, "bad_value")
        for c in source:
            cp = ord(c)
            if (cp < 32 and c not in "\n\t\r") or cp == 127:
                return u.inv(tid, "bad_value")
        fdt = u.int_in(d.get("frame_dt_ms"), 1, 1000)
        sdt = u.int_in(d.get("fixed_dt_ms"), 1, 100)
        if fdt is None or sdt is None:
            return u.inv(tid, "bad_value")
        text = source.lower()
        has_clamp = ("clamp" in text) or ("mathf.min" in text) or ("min(dt" in text) or ("min(frame_dt" in text)
        mode = 0
        in_var = False
        in_fixed = False
        for ln in text.splitlines():
            if "fixedupdate" in ln:
                mode = 2
            elif "update(" in ln or "update (" in ln:
                mode = 1
            moves = ("+=" in ln or "integrate" in ln) and ("velocity" in ln or "position" in ln)
            if moves:
                if mode == 2:
                    in_fixed = True
                elif mode == 1:
                    in_var = True
        if in_var and not has_clamp:
            label = "tunnel_risk"
        elif in_var:
            label = "var_update"
        elif not in_fixed:
            label = "no_fixed"
        else:
            label = "ok"
        max_steps = (fdt + sdt - 1) // sdt
        return {"task_id": tid, "status": "valid", "verdict": label,
                "variable_integration": in_var, "fixed_integration": in_fixed,
                "dt_clamped": has_clamp, "max_steps": max_steps}

    def check_palette(tid, d, u):
        base_raw = d.get("palette")
        if type(base_raw) is not list or len(base_raw) < 1 or len(base_raw) > 32:
            return u.inv(tid, "bad_value")
        base = []
        for e in base_raw:
            q = u.int_in(e, 0, 0xFFFFFF)
            if q is None:
                return u.inv(tid, "bad_value")
            base.append(q)
        if len(set(base)) != len(base):
            return u.inv(tid, "bad_value")
        px_raw = d.get("pixels")
        if type(px_raw) is not list or len(px_raw) < 1 or len(px_raw) > 64:
            return u.inv(tid, "bad_value")
        px = []
        for e in px_raw:
            if type(e) is int and e == -1:
                px.append(-1)
            else:
                q = u.int_in(e, 0, 0xFFFFFF)
                if q is None:
                    return u.inv(tid, "bad_value")
                px.append(q)
        size = len(base)
        lut_raw = d.get("team_lut")
        if type(lut_raw) is not list or len(lut_raw) != size:
            return u.inv(tid, "bad_value")
        mapping = []
        for e in lut_raw:
            q = u.int_in(e, 0, size - 1)
            if q is None:
                return u.inv(tid, "bad_value")
            mapping.append(q)
        if len(set(mapping)) != size:
            return u.inv(tid, "bad_value")
        baseset = set(base)
        shown = 0
        missing = 0
        for q in px:
            if q != -1:
                shown += 1
                if q not in baseset:
                    missing += 1
        tag = "unmapped" if missing else "ok"
        return {"task_id": tid, "status": "valid", "palette_size": size, "opaque": shown,
                "unmapped": missing, "lut_bijection": True, "verdict": tag}

    def check_seed(tid, d, u):
        sd = u.int_in(d.get("seed"), 0, 4294967295)
        n = u.int_in(d.get("draws"), 1, 16)
        mod = u.int_in(d.get("modulo"), 2, 1000)
        if sd is None or n is None or mod is None:
            return u.inv(tid, "bad_value")
        m64 = 0xFFFFFFFFFFFFFFFF
        st = sd & m64
        add = 1442695040888963407
        mul = 6364136223846793005
        output_list = []
        drop_list = []
        fnv = 2166136261
        for unused in range(n):
            prev = st
            st = (prev * mul + add) & m64
            shifted = (((prev >> 18) ^ prev) >> 27) & 0xFFFFFFFF
            r = (prev >> 59) & 31
            out = ((shifted >> r) | (shifted << ((32 - r) & 31))) & 0xFFFFFFFF
            output_list.append(out)
            drop = out % mod
            drop_list.append(drop)
            fnv = ((fnv ^ drop) * 16777619) & 0xFFFFFFFF
        return {"task_id": tid, "status": "valid", "algorithm": "pcg32", "seed": sd,
                "draws": n, "modulo": mod, "outputs": output_list, "drops": drop_list,
                "checksum": fnv}

    def check_kiting(tid, d, u):
        cols = ("unit", "atk", "range", "windup", "proj", "defense", "radius", "cancel")
        entries = []
        if "pairs_csv" in d:
            table = u.parse_csv(d.get("pairs_csv"), cols, max_rows=16)
            if table is None:
                return u.inv(tid, "bad_value")
            for row in table:
                unit = u.str_id(row[0], 32)
                atk = u.csv_int(row[1], 1, 2000)
                rng = u.csv_int(row[2], 0, 50000)
                wind = u.csv_int(row[3], 0, 10000)
                proj = u.csv_int(row[4], 1, 100000)
                dfs = u.csv_int(row[5], 1, 2000)
                rad = u.csv_int(row[6], 0, 5000)
                can = u.csv_bool(row[7])
                if (unit is None or atk is None or rng is None or wind is None
                        or proj is None or dfs is None or rad is None or can is None):
                    return u.inv(tid, "bad_value")
                entries.append((unit, atk, rng, wind, proj, dfs, rad, can))
        else:
            pairs = d.get("pairs")
            if type(pairs) is not list or len(pairs) < 1 or len(pairs) > 16:
                return u.inv(tid, "bad_value")
            required = set(cols)
            for item in pairs:
                if type(item) is not dict or set(item.keys()) != required:
                    return u.inv(tid, "bad_value")
                unit = u.str_id(item.get("unit"), 32)
                atk = u.int_in(item.get("atk"), 1, 2000)
                rng = u.int_in(item.get("range"), 0, 50000)
                wind = u.int_in(item.get("windup"), 0, 10000)
                proj = u.int_in(item.get("proj"), 1, 100000)
                dfs = u.int_in(item.get("defense"), 1, 2000)
                rad = u.int_in(item.get("radius"), 0, 5000)
                can = item.get("cancel")
                if type(can) is not bool:
                    return u.inv(tid, "bad_value")
                if (unit is None or atk is None or rng is None or wind is None
                        or proj is None or dfs is None or rad is None):
                    return u.inv(tid, "bad_value")
                entries.append((unit, atk, rng, wind, proj, dfs, rad, can))
        seen = set()
        results = []
        for unit, atk, rng, wind, proj, dfs, rad, can in entries:
            if unit in seen:
                return u.inv(tid, "bad_value")
            seen.add(unit)
            if rng < rad:
                return u.inv(tid, "bad_value")
            flight = u.div_he((rng - rad) * 1000, proj)
            cancel_ms = wind if can else 0
            closure = dfs - atk
            tag = "caught" if closure > 0 else "kite_ok"
            results.append({"unit": unit, "flight_ms": flight, "cancel_ms": cancel_ms,
                            "closure_mms": closure, "verdict": tag})
        return {"task_id": tid, "status": "valid", "count": len(results), "rows": results}

    CHECK_FNS = {
        T_PBR: check_pbr,
        T_FIX: check_fixed,
        T_PAL: check_palette,
        T_SEED: check_seed,
        T_KITE: check_kiting,
    }
    return CHECK_FNS


def _init_b3():
    def ck_bone(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        required = ("bones", "map")
        missing = []
        for k in required:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        raw = d["bones"]
        m = d["map"]
        if type(raw) is not list or len(raw) == 0 or len(raw) > 200:
            return u.inv(tid, "bones_invalid")
        table = {}
        for row in raw:
            if type(row) is not dict:
                return u.inv(tid, "bones_invalid")
            name = u.str_id(row.get("n"), 80)
            if name is None:
                return u.inv(tid, "bone_name")
            if name in table:
                return u.inv(tid, "dup_bone")
            parent = row.get("p", "")
            if type(parent) is not str or len(parent) > 80:
                return u.inv(tid, "parent_invalid")
            length = u.int_in(row.get("l"), 1, 1000000)
            if length is None:
                return u.inv(tid, "bone_len")
            table[name] = [parent, length]
        for name in table:
            parent = table[name][0]
            if parent and parent not in table:
                return u.inv(tid, "parent_missing")
            if parent == name:
                return u.inv(tid, "cycle")
        for name in table:
            walk = name
            visited = set()
            while walk:
                if walk in visited:
                    return u.inv(tid, "cycle")
                visited.add(walk)
                walk = table[walk][0]
        for name in table:
            if name.endswith("_L"):
                pair = name[:-2] + "_R"
                if pair not in table or table[pair][1] != table[name][1]:
                    return u.inv(tid, "lr_mismatch")
            elif name.endswith("_R"):
                pair = name[:-2] + "_L"
                if pair not in table or table[pair][1] != table[name][1]:
                    return u.inv(tid, "lr_mismatch")
        if type(m) is not dict:
            return u.inv(tid, "humanoid_invalid")
        for slot in ("root", "la", "ra"):
            target = m.get(slot)
            if type(target) is not str or target not in table:
                return u.inv(tid, "humanoid_invalid")
            if slot == "la" and not target.endswith("_L"):
                return u.inv(tid, "humanoid_invalid")
            if slot == "ra" and not target.endswith("_R"):
                return u.inv(tid, "humanoid_invalid")
        root_count = 0
        for parent, length in table.values():
            if parent == "":
                root_count += 1
        if root_count != 1:
            return u.inv(tid, "disconnected")
        return {"task_id": tid, "status": "valid", "bones": len(table), "roots": root_count}

    def ck_skill(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("nodes", "max") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        raw = d["nodes"]
        budget = u.int_in(d.get("max"), 0, 1000000000)
        if budget is None:
            return u.inv(tid, "points_invalid")
        if type(raw) is not list or len(raw) == 0 or len(raw) > 500:
            return u.inv(tid, "nodes_invalid")
        table = {}
        for row in raw:
            if type(row) is not dict:
                return u.inv(tid, "nodes_invalid")
            key = u.str_id(row.get("id"), 80)
            if key is None:
                return u.inv(tid, "node_id")
            if key in table:
                return u.inv(tid, "dup_id")
            cost = u.int_in(row.get("c"), 0, 1000000)
            if cost is None:
                return u.inv(tid, "cost_invalid")
            pre = row.get("p", "")
            if type(pre) is not str or len(pre) > 80:
                return u.inv(tid, "prereq_invalid")
            table[key] = (pre, cost)
        for key in table:
            pre = table[key][0]
            if pre and pre not in table:
                return u.inv(tid, "prereq_missing")
            if pre == key:
                return u.inv(tid, "cycle")
        indeg = {}
        for key in table:
            indeg[key] = 0
        for key in table:
            pre = table[key][0]
            if pre:
                indeg[key] += 1
        roots = 0
        total = 0
        for pre, cost in table.values():
            if not pre:
                roots += 1
            total += cost
        seen = set()
        frontier = [k for k in table if table[k][0] == ""]
        children = {}
        for key in table:
            pre = table[key][0]
            if pre:
                children.setdefault(pre, []).append(key)
        while frontier:
            cur = frontier.pop()
            if cur in seen:
                return u.inv(tid, "cycle")
            seen.add(cur)
            for nxt in children.get(cur, ()):
                frontier.append(nxt)
        if len(seen) != len(table):
            return u.inv(tid, "cycle")
        if roots < 1:
            return u.inv(tid, "unreachable")
        if total > budget:
            return u.inv(tid, "over_budget")
        return {"task_id": tid, "status": "valid", "nodes": len(table), "roots": roots,
                "total_cost": total, "max_points": budget}

    def ck_audio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "sfx" not in d or d["sfx"] is None:
            return u.need(tid, ["sfx"])
        raw = d["sfx"]
        if type(raw) is not list or len(raw) == 0 or len(raw) > 500:
            return u.inv(tid, "sfx_invalid")
        ok_roll = ("linear", "inverse", "logarithmic")
        for row in raw:
            if type(row) is not dict:
                return u.inv(tid, "sfx_invalid")
            if u.str_id(row.get("id"), 80) is None:
                return u.inv(tid, "sfx_invalid")
            lo = u.int_in(row.get("mn"), 1, 1000000000)
            hi = u.int_in(row.get("mx"), 1, 1000000000)
            if lo is None or hi is None or hi <= lo:
                return u.inv(tid, "dist_invalid")
            looping = row.get("lp")
            if type(looping) is not bool:
                return u.inv(tid, "loop_invalid")
            voices = u.int_in(row.get("vc"), -1, 64)
            if voices is None or voices == 0:
                return u.inv(tid, "voices_invalid")
            if not looping and voices < 0:
                return u.inv(tid, "infinite_voices")
            spatial = row.get("pos")
            if type(spatial) is not bool:
                return u.inv(tid, "spatial_invalid")
            chans = u.int_in(row.get("ch"), 1, 8)
            if chans is None:
                return u.inv(tid, "channels_invalid")
            if spatial and chans != 1:
                return u.inv(tid, "channels_invalid")
            roll = row.get("ro", "linear")
            if type(roll) is not str or roll not in ok_roll:
                return u.inv(tid, "rolloff_invalid")
        return {"task_id": tid, "status": "valid", "count": len(raw)}

    def ck_wave(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("spawners", "spawns", "cap"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        raw_sp = d["spawners"]
        raw_w = d["spawns"]
        cap = u.int_in(d.get("cap"), 1, 1000000)
        if cap is None:
            return u.inv(tid, "cap_invalid")
        if type(raw_sp) is not list or len(raw_sp) == 0 or len(raw_sp) > 500:
            return u.inv(tid, "spawners_invalid")
        ids = set()
        for item in raw_sp:
            s = u.str_id(item, 80)
            if s is None:
                return u.inv(tid, "spawners_invalid")
            ids.add(s)
        if type(raw_w) is not list or len(raw_w) == 0 or len(raw_w) > 5000:
            return u.inv(tid, "spawns_invalid")
        points = []
        for row in raw_w:
            if type(row) is not dict:
                return u.inv(tid, "spawns_invalid")
            sid = u.str_id(row.get("s"), 80)
            if sid is None:
                return u.inv(tid, "sid_missing")
            if sid not in ids:
                return u.inv(tid, "sid_missing")
            t0 = u.int_in(row.get("t"), 0, 1000000000)
            life = u.int_in(row.get("l"), 1, 1000000000)
            if t0 is None or life is None:
                return u.inv(tid, "time_invalid")
            points.append((t0, 1))
            points.append((t0 + life, -1))
        points.sort()
        cur = 0
        top = 0
        for tm, dlt in points:
            cur = cur + dlt
            if cur > top:
                top = cur
        if top > cap:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "count": len(raw_w),
                "peak": top, "cap": cap}

    def ck_atlas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("aw", "ah", "pad", "rects"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        aw = u.int_in(d.get("aw"), 1, 65536)
        ah = u.int_in(d.get("ah"), 1, 65536)
        if aw is None or ah is None:
            return u.inv(tid, "atlas_invalid")
        pad = u.int_in(d.get("pad"), 0, 64)
        if pad is None or pad < 2:
            return u.inv(tid, "padding_invalid")
        raw = d["rects"]
        if type(raw) is not list or len(raw) == 0 or len(raw) > 2000:
            return u.inv(tid, "rects_invalid")
        boxes = []
        packed = 0
        for row in raw:
            if type(row) is not dict:
                return u.inv(tid, "rects_invalid")
            x = u.int_in(row.get("x"), 0, 65536)
            y = u.int_in(row.get("y"), 0, 65536)
            w = u.int_in(row.get("w"), 1, 65536)
            h = u.int_in(row.get("h"), 1, 65536)
            if x is None or y is None or w is None or h is None:
                return u.inv(tid, "rect_invalid")
            if x + w > aw or y + h > ah:
                return u.inv(tid, "rect_invalid")
            boxes.append((x, y, w, h))
            packed = packed + w * h
        for i in range(len(boxes)):
            x1, y1, w1, h1 = boxes[i]
            for j in range(i + 1, len(boxes)):
                x2, y2, w2, h2 = boxes[j]
                if x1 + w1 <= x2:
                    gx = x2 - (x1 + w1)
                elif x2 + w2 <= x1:
                    gx = x1 - (x2 + w2)
                else:
                    gx = -1
                if y1 + h1 <= y2:
                    gy = y2 - (y1 + h1)
                elif y2 + h2 <= y1:
                    gy = y1 - (y2 + h2)
                else:
                    gy = -1
                if gx < pad and gy < pad:
                    return u.inv(tid, "padding")
        area = aw * ah
        fill = u.div_he(packed * 10000, area)
        return {"task_id": tid, "status": "valid", "count": len(boxes), "packed": packed,
                "waste": area - packed, "fill_x100": fill}

    CHECK_FNS = {
        "sw-game-skeleton-bone-map-lint": ck_bone,
        "sw-game-skill-tree-dag-reach": ck_skill,
        "sw-game-spatial-audio-atten-qa": ck_audio,
        "sw-game-spawn-wave-budget-qa": ck_wave,
        "sw-game-sprite-atlas-trim-waste": ck_atlas,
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
