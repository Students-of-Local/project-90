#!/usr/bin/env python3
"""Deterministic renderer for sw-game-lua-mod-sandbox-audit."""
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
    def fn_render_lua_sandbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = {"script", "timeout_ms", "allowed_imports", "instruction_limit"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        missing = [k for k in ("script", "timeout_ms", "allowed_imports") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        script = d["script"]
        if not isinstance(script, str) or len(script) < 1 or len(script) > 2000:
            return u.inv(tid, "bad_script")
        timeout_ms = u.int_in(d["timeout_ms"], 100, 60000)
        if timeout_ms is None:
            return u.inv(tid, "bad_timeout")
        imports = d["allowed_imports"]
        if not isinstance(imports, list) or len(imports) > 64:
            return u.inv(tid, "bad_allowed_imports")
        clean_imports = []
        for x in imports:
            if not isinstance(x, str) or len(x) < 1 or len(x) > 32:
                return u.inv(tid, "bad_allowed_imports")
            clean_imports.append(x)
        limit = 1000000
        if "instruction_limit" in d and d["instruction_limit"] is not None:
            limit = u.int_in(d["instruction_limit"], 1000, 10000000)
            if limit is None:
                return u.inv(tid, "bad_instruction_limit")
        safe_imports = {"math", "string", "table", "utf8", "bit", "coroutine"}
        bad_import = False
        for x in clean_imports:
            if x not in safe_imports:
                bad_import = True
        violations = []
        if "io." in script:
            violations.append("io_call")
        if "os." in script:
            violations.append("os_call")
        if "debug." in script:
            violations.append("debug_call")
        if "loadstring" in script:
            violations.append("loadstring")
        if "ffi" in script:
            violations.append("ffi")
        if bad_import:
            violations.append("disallowed_import")
        violations.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "violations": violations,
            "safe": len(violations) == 0,
            "timeout_ms": timeout_ms,
            "instruction_limit": limit,
            "script_len": len(script),
        }

    def fn_render_mmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = {"max_mmr", "cutoffs", "party_max_gap", "wait_initial_ms", "wait_max_ms", "wait_step_ms"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("max_mmr", "cutoffs", "party_max_gap", "wait_initial_ms", "wait_max_ms", "wait_step_ms")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        max_mmr = u.int_in(d["max_mmr"], 1, 10000000)
        if max_mmr is None:
            return u.inv(tid, "bad_max_mmr")
        raw_cuts = d["cutoffs"]
        if not isinstance(raw_cuts, list) or len(raw_cuts) < 1 or len(raw_cuts) > 64:
            return u.inv(tid, "bad_cutoffs")
        cuts = []
        for x in raw_cuts:
            v = u.int_in(x, 0, 10000000)
            if v is None or v > max_mmr:
                return u.inv(tid, "bad_cutoffs")
            cuts.append(v)
        gap = u.int_in(d["party_max_gap"], 0, 10000000)
        if gap is None:
            return u.inv(tid, "bad_party_gap")
        wi = u.int_in(d["wait_initial_ms"], 100, 600000)
        wm = u.int_in(d["wait_max_ms"], 100, 600000)
        ws = u.int_in(d["wait_step_ms"], 1, 600000)
        if wi is None or wm is None or ws is None:
            return u.inv(tid, "bad_wait")
        inc = cuts[0] == 0
        for i in range(1, len(cuts)):
            if cuts[i] <= cuts[i - 1]:
                inc = False
        widths = []
        if inc:
            for i in range(1, len(cuts)):
                widths.append(cuts[i] - cuts[i - 1])
            widths.append(max_mmr - cuts[-1] + 1)
        partition_ok = inc and len(widths) > 0 and sum(widths) == max_mmr + 1
        party_ok = gap <= max_mmr
        wait_ok = wi <= wm and ws > 0 and (wm - wi) % ws == 0
        wait_steps = (wm - wi) // ws if wi <= wm and ws > 0 else -1
        return {
            "task_id": tid,
            "status": "valid",
            "division_count": len(cuts),
            "widths": widths,
            "partition_ok": partition_ok,
            "party_ok": party_ok,
            "wait_ok": wait_ok,
            "wait_steps": wait_steps,
            "all_ok": partition_ok and party_ok and wait_ok,
        }

    def fn_render_stem_loop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = {"bars", "beats", "bpm", "sample_rate", "actual_samples"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("bars", "beats", "bpm", "sample_rate", "actual_samples")
        missing = [k for k in req if k not in d or d[k] is None]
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
        num = bars * beats * 60 * rate
        expected = u.div_he(num, bpm)
        rem = num % bpm
        drift = actual - expected
        abs_drift = abs(drift)
        return {
            "task_id": tid,
            "status": "valid",
            "expected_samples": expected,
            "remainder": rem,
            "drift": drift,
            "abs_drift": abs_drift,
            "seam": abs_drift > 1,
            "exact": rem == 0,
        }

    def fn_render_navmesh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = {"agent_radius_mm", "margin_mm", "narrowest_doorway_mm", "max_slope_deg", "walkable_ramp_deg", "step_height_mm", "stair_riser_mm"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("agent_radius_mm", "margin_mm", "narrowest_doorway_mm", "max_slope_deg", "walkable_ramp_deg", "step_height_mm", "stair_riser_mm")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        radius = u.int_in(d["agent_radius_mm"], 10, 5000)
        if radius is None:
            return u.inv(tid, "bad_agent_radius")
        margin = u.int_in(d["margin_mm"], 0, 5000)
        if margin is None:
            return u.inv(tid, "bad_margin")
        doorway = u.int_in(d["narrowest_doorway_mm"], 1, 20000)
        if doorway is None:
            return u.inv(tid, "bad_doorway")
        max_slope = u.int_in(d["max_slope_deg"], 0, 90)
        walk_slope = u.int_in(d["walkable_ramp_deg"], 0, 90)
        if max_slope is None or walk_slope is None:
            return u.inv(tid, "bad_slope")
        step = u.int_in(d["step_height_mm"], 1, 5000)
        riser = u.int_in(d["stair_riser_mm"], 0, 5000)
        if step is None or riser is None:
            return u.inv(tid, "bad_step")
        clearance = 2 * radius + margin
        doorway_ok = clearance <= doorway
        slope_ok = max_slope >= walk_slope
        step_ok = step >= riser
        return {
            "task_id": tid,
            "status": "valid",
            "clearance_mm": clearance,
            "doorway_ok": doorway_ok,
            "slope_ok": slope_ok,
            "step_ok": step_ok,
            "all_ok": doorway_ok and slope_ok and step_ok,
        }

    def fn_render_bitpack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = {"pos_min", "pos_max", "pos_step", "angle_min", "angle_max", "angle_step", "health_min", "health_max", "health_step"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("pos_min", "pos_max", "pos_step", "angle_min", "angle_max", "angle_step", "health_min", "health_max", "health_step")
        missing = [k for k in req if k not in d or d[k] is None]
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
        if None in (pmn, pmx, pst, amn, amx, ast, hmn, hmx, hst):
            return u.inv(tid, "bad_field")
        if pmn > pmx or amn > amx or hmn > hmx:
            return u.inv(tid, "bad_range")
        pspan = pmx - pmn
        aspan = amx - amn
        hspan = hmx - hmn
        plevels = (pspan + pst - 1) // pst + 1
        alevels = (aspan + ast - 1) // ast + 1
        hlevels = (hspan + hst - 1) // hst + 1
        pbits = (plevels - 1).bit_length()
        abits = (alevels - 1).bit_length()
        hbits = (hlevels - 1).bit_length()
        max_step = max(pst, ast, hst)
        return {
            "task_id": tid,
            "status": "valid",
            "field_bits": {"position": pbits, "angle": abits, "health": hbits},
            "total_bits": pbits + abits + hbits,
            "max_quant_error_num": max_step,
            "max_quant_error_den": 2,
        }

    RENDER_FNS = {
        "sw-game-lua-mod-sandbox-audit": fn_render_lua_sandbox,
        "sw-game-matchmaking-mmr-bucket-qa": fn_render_mmr,
        "sw-game-music-stem-loop-samples": fn_render_stem_loop,
        "sw-game-navmesh-doorway-audit": fn_render_navmesh,
        "sw-game-netcode-bitpack-struct-qa": fn_render_bitpack,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_nineslice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in REQ_FIELDS["sw-game-nineslice-border-audit"] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        panels = d["panels"]
        if not isinstance(panels, list) or len(panels) == 0 or len(panels) > 64:
            return u.inv(tid, "bad_panels")
        min_w = None
        min_h = None
        for p in panels:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_panel")
            w = u.int_in(p.get("width"), 1, 1000000)
            h = u.int_in(p.get("height"), 1, 1000000)
            l = u.int_in(p.get("left"), 0, 1000000)
            r = u.int_in(p.get("right"), 0, 1000000)
            t = u.int_in(p.get("top"), 0, 1000000)
            b = u.int_in(p.get("bottom"), 0, 1000000)
            if None in (w, h, l, r, t, b):
                return u.inv(tid, "bad_panel_field")
            if l + r >= w or t + b >= h:
                return u.inv(tid, "border_exceeds_dim")
            cw = w - l - r
            ch = h - t - b
            if min_w is None or cw < min_w:
                min_w = cw
            if min_h is None or ch < min_h:
                min_h = ch
        return {"task_id": tid, "status": "valid", "panel_count": len(panels), "min_center_w": min_w, "min_center_h": min_h}

    def fn_render_portal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in REQ_FIELDS["sw-game-occlusion-portal-leak-qa"] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cells = d["cells"]
        portals = d["portals"]
        if not isinstance(cells, list) or len(cells) == 0 or len(cells) > 64:
            return u.inv(tid, "bad_cells")
        if not isinstance(portals, list) or len(portals) == 0 or len(portals) > 256:
            return u.inv(tid, "bad_portals")
        cmap = {}
        for c in cells:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_cell")
            cid = u.str_id(c.get("id"))
            x0 = u.int_in(c.get("x0"), -1000000, 1000000)
            y0 = u.int_in(c.get("y0"), -1000000, 1000000)
            x1 = u.int_in(c.get("x1"), -1000000, 1000000)
            y1 = u.int_in(c.get("y1"), -1000000, 1000000)
            if cid is None or None in (x0, y0, x1, y1):
                return u.inv(tid, "bad_cell")
            if x0 >= x1 or y0 >= y1:
                return u.inv(tid, "bad_cell_bounds")
            if cid in cmap:
                return u.inv(tid, "duplicate_cell")
            cmap[cid] = (x0, y0, x1, y1)
        total_area = 0
        for p in portals:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_portal")
            a = u.str_id(p.get("a"))
            b = u.str_id(p.get("b"))
            axis = p.get("axis")
            pos = u.int_in(p.get("pos"), -1000000, 1000000)
            lo = u.int_in(p.get("lo"), -1000000, 1000000)
            hi = u.int_in(p.get("hi"), -1000000, 1000000)
            if a is None or b is None or axis not in ("x", "y") or None in (pos, lo, hi):
                return u.inv(tid, "bad_portal")
            if a == b:
                return u.inv(tid, "same_room")
            if a not in cmap or b not in cmap:
                return u.inv(tid, "unknown_cell")
            if lo >= hi:
                return u.inv(tid, "empty_opening")
            ax0, ay0, ax1, ay1 = cmap[a]
            bx0, by0, bx1, by1 = cmap[b]
            if axis == "x":
                on_plane = (ax1 == pos and bx0 == pos) or (bx1 == pos and ax0 == pos)
                o0 = max(ay0, by0)
                o1 = min(ay1, by1)
            else:
                on_plane = (ay1 == pos and by0 == pos) or (by1 == pos and ay0 == pos)
                o0 = max(ax0, bx0)
                o1 = min(ax1, bx1)
            if not on_plane:
                return u.inv(tid, "portal_not_on_shared_plane")
            if o0 >= o1 or lo < o0 or hi > o1:
                return u.inv(tid, "opening_outside_shared_plane")
            total_area += hi - lo
        return {"task_id": tid, "status": "valid", "cell_count": len(cells), "portal_count": len(portals), "total_area": total_area}

    def fn_render_orm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in REQ_FIELDS["sw-game-orm-normal-convention-qa"] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        target = d["shader_target"]
        textures = d["textures"]
        factors = d["factors"]
        if target not in ("opengl", "directx"):
            return u.inv(tid, "bad_shader_target")
        if not isinstance(textures, list) or len(textures) == 0 or len(textures) > 128:
            return u.inv(tid, "bad_textures")
        if not isinstance(factors, dict):
            return u.inv(tid, "bad_factors")
        fsum = 0
        for k in ("roughness", "metalness", "ao"):
            v = u.int_in(factors.get(k), 0, 1000)
            if v is None:
                return u.inv(tid, "factor_out_of_range")
            fsum += v
        orm_count = 0
        normal_count = 0
        expect_y = "+y" if target == "opengl" else "-y"
        for t in textures:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_texture")
            kind = t.get("kind")
            srgb = t.get("srgb")
            if kind not in ("orm", "normal", "albedo") or not isinstance(srgb, bool):
                return u.inv(tid, "bad_texture")
            if kind == "orm":
                if srgb:
                    return u.inv(tid, "orm_srgb_enabled")
                orm_count += 1
            if kind == "normal":
                ny = t.get("normal_y")
                if ny not in ("+y", "-y"):
                    return u.inv(tid, "bad_normal_y")
                if ny != expect_y:
                    return u.inv(tid, "normal_handedness_mismatch")
                normal_count += 1
        return {"task_id": tid, "status": "valid", "texture_count": len(textures), "orm_count": orm_count, "normal_count": normal_count, "factor_sum": fsum}

    def fn_render_parallax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in REQ_FIELDS["sw-game-parallax-tile-seam-qa"] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        layers = d["layers"]
        view_w = u.int_in(d["view_w"], 1, 1000000)
        view_h = u.int_in(d["view_h"], 1, 1000000)
        tol = u.int_in(d["tolerance"], 0, 1000000)
        if view_w is None or view_h is None or tol is None:
            return u.inv(tid, "bad_dimensions")
        if not isinstance(layers, list) or len(layers) == 0 or len(layers) > 64:
            return u.inv(tid, "bad_layers")
        prev = -1
        max_speed = 0
        for layer in layers:
            if not isinstance(layer, dict):
                return u.inv(tid, "bad_layer")
            speed = u.int_in(layer.get("speed"), 0, 1000)
            diff = u.int_in(layer.get("edge_diff"), 0, 1000000)
            tw = u.int_in(layer.get("tile_w"), 1, 1000000)
            th = u.int_in(layer.get("tile_h"), 1, 1000000)
            if None in (speed, diff, tw, th):
                return u.inv(tid, "bad_layer")
            if speed < prev:
                return u.inv(tid, "scroll_not_monotonic")
            prev = speed
            if speed > max_speed:
                max_speed = speed
            if diff > tol:
                return u.inv(tid, "seam_mismatch")
            if view_w % tw != 0 or view_h % th != 0:
                return u.inv(tid, "aspect_not_fit")
        return {"task_id": tid, "status": "valid", "layer_count": len(layers), "max_speed": max_speed, "seams_ok": True, "ratio_ok": True}

    def fn_render_particles(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in REQ_FIELDS["sw-game-particle-pool-overdraw-qa"] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        emitters = d["emitters"]
        if not isinstance(emitters, list) or len(emitters) == 0 or len(emitters) > 64:
            return u.inv(tid, "bad_emitters")
        total_peak = 0
        max_peak = 0
        max_steady = 0
        for e in emitters:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_emitter")
            rate = u.int_in(e.get("spawn_rate"), 0, 10000000)
            life = u.int_in(e.get("lifetime_ms"), 1, 600000)
            burst = u.int_in(e.get("burst"), 0, 1000000)
            cap = u.int_in(e.get("cap"), 1, 10000000)
            size = u.int_in(e.get("size"), 1, 1000000)
            if None in (rate, life, burst, cap, size):
                return u.inv(tid, "bad_emitter_field")
            if cap > 1000000 or size > 4096:
                return u.inv(tid, "emitter_oom")
            steady = u.div_he(rate * life, 1000)
            peak = steady + burst
            if peak > cap:
                return u.inv(tid, "emitter_cap_clipped")
            total_peak += peak
            if peak > max_peak:
                max_peak = peak
            if steady > max_steady:
                max_steady = steady
        return {"task_id": tid, "status": "valid", "emitter_count": len(emitters), "total_peak": total_peak, "max_peak": max_peak, "max_steady": max_steady}

    RENDER_FNS = {
        "sw-game-nineslice-border-audit": fn_render_nineslice,
        "sw-game-occlusion-portal-leak-qa": fn_render_portal,
        "sw-game-orm-normal-convention-qa": fn_render_orm,
        "sw-game-parallax-tile-seam-qa": fn_render_parallax,
        "sw-game-particle-pool-overdraw-qa": fn_render_particles,
    }
    return RENDER_FNS


def _init_b2():
    T_PBR = "sw-game-pbr-albedo-range-lint"

    T_FIX = "sw-game-physics-fixed-dt-audit"

    T_PAL = "sw-game-pixelart-palette-lut"

    T_SEED = "sw-game-procedural-loot-seed-test"

    T_KITE = "sw-game-projectile-kiting-balance"

    def render_pbr(tid, d, u):
        mat = u.str_id(d.get("material"), 24)
        if mat not in ("dielectric", "metal"):
            return u.inv(tid, "bad_value")
        raw = d.get("samples")
        if type(raw) is not list or not (1 <= len(raw) <= 64):
            return u.inv(tid, "bad_value")
        vals = []
        for x in raw:
            v = u.int_in(x, 0, 255)
            if v is None:
                return u.inv(tid, "bad_value")
            vals.append(v)
        n = len(vals)
        lo_lim, hi_lim = (30, 240) if mat == "dielectric" else (0, 255)
        lowc = 0
        highc = 0
        for v in vals:
            if v < lo_lim:
                lowc += 1
            if v > hi_lim:
                highc += 1
        if lowc and highc:
            verdict = "clip_both"
        elif lowc:
            verdict = "clip_low"
        elif highc:
            verdict = "clip_high"
        else:
            verdict = "pass"
        mean = u.div_he(sum(vals), n)
        return {"task_id": tid, "status": "valid", "material": mat, "count": n,
                "min_srgb": min(vals), "max_srgb": max(vals), "mean_srgb": mean,
                "low_count": lowc, "high_count": highc, "verdict": verdict}

    def render_fixed(tid, d, u):
        code = d.get("code")
        if type(code) is not str or not (1 <= len(code) <= 2000):
            return u.inv(tid, "bad_value")
        for ch in code:
            oc = ord(ch)
            if (oc < 32 and ch not in "\n\t\r") or oc == 127:
                return u.inv(tid, "bad_value")
        frame = u.int_in(d.get("frame_dt_ms"), 1, 1000)
        fixed = u.int_in(d.get("fixed_dt_ms"), 1, 100)
        if frame is None or fixed is None:
            return u.inv(tid, "bad_value")
        low = code.lower()
        clamped = ("clamp" in low) or ("mathf.min" in low) or ("min(dt" in low) or ("min(frame_dt" in low)
        scope = 0
        var_int = False
        fixed_int = False
        for line in low.splitlines():
            if "fixedupdate" in line:
                scope = 2
            elif "update(" in line or "update (" in line:
                scope = 1
            integrating = ("+=" in line or "integrate" in line) and ("velocity" in line or "position" in line)
            if integrating:
                if scope == 2:
                    fixed_int = True
                elif scope == 1:
                    var_int = True
        if var_int and not clamped:
            verdict = "tunnel_risk"
        elif var_int:
            verdict = "var_update"
        elif not fixed_int:
            verdict = "no_fixed"
        else:
            verdict = "ok"
        steps = (frame + fixed - 1) // fixed
        return {"task_id": tid, "status": "valid", "verdict": verdict,
                "variable_integration": var_int, "fixed_integration": fixed_int,
                "dt_clamped": clamped, "max_steps": steps}

    def render_palette(tid, d, u):
        pal_raw = d.get("palette")
        if type(pal_raw) is not list or not (1 <= len(pal_raw) <= 32):
            return u.inv(tid, "bad_value")
        pal = []
        for x in pal_raw:
            v = u.int_in(x, 0, 0xFFFFFF)
            if v is None:
                return u.inv(tid, "bad_value")
            pal.append(v)
        if len(set(pal)) != len(pal):
            return u.inv(tid, "bad_value")
        pix_raw = d.get("pixels")
        if type(pix_raw) is not list or not (1 <= len(pix_raw) <= 64):
            return u.inv(tid, "bad_value")
        pix = []
        for x in pix_raw:
            if type(x) is int and x == -1:
                pix.append(-1)
            else:
                v = u.int_in(x, 0, 0xFFFFFF)
                if v is None:
                    return u.inv(tid, "bad_value")
                pix.append(v)
        n = len(pal)
        lut_raw = d.get("team_lut")
        if type(lut_raw) is not list or len(lut_raw) != n:
            return u.inv(tid, "bad_value")
        lut = []
        for x in lut_raw:
            v = u.int_in(x, 0, n - 1)
            if v is None:
                return u.inv(tid, "bad_value")
            lut.append(v)
        if len(set(lut)) != n:
            return u.inv(tid, "bad_value")
        pset = set(pal)
        opaque = 0
        unmapped = 0
        for v in pix:
            if v != -1:
                opaque += 1
                if v not in pset:
                    unmapped += 1
        verdict = "unmapped" if unmapped else "ok"
        return {"task_id": tid, "status": "valid", "palette_size": n, "opaque": opaque,
                "unmapped": unmapped, "lut_bijection": True, "verdict": verdict}

    def render_seed(tid, d, u):
        seed = u.int_in(d.get("seed"), 0, 4294967295)
        draws = u.int_in(d.get("draws"), 1, 16)
        modulo = u.int_in(d.get("modulo"), 2, 1000)
        if seed is None or draws is None or modulo is None:
            return u.inv(tid, "bad_value")
        mask = 0xFFFFFFFFFFFFFFFF
        state = seed & mask
        inc = 1442695040888963407
        mult = 6364136223846793005
        outs = []
        drops = []
        checksum = 2166136261
        for _ in range(draws):
            old = state
            state = (old * mult + inc) & mask
            xs = (((old >> 18) ^ old) >> 27) & 0xFFFFFFFF
            rot = (old >> 59) & 31
            val = ((xs >> rot) | (xs << ((32 - rot) & 31))) & 0xFFFFFFFF
            outs.append(val)
            dr = val % modulo
            drops.append(dr)
            checksum = ((checksum ^ dr) * 16777619) & 0xFFFFFFFF
        return {"task_id": tid, "status": "valid", "algorithm": "pcg32", "seed": seed,
                "draws": draws, "modulo": modulo, "outputs": outs, "drops": drops,
                "checksum": checksum}

    def render_kiting(tid, d, u):
        hdr = ("unit", "atk", "range", "windup", "proj", "defense", "radius", "cancel")
        rows = []
        if "pairs_csv" in d:
            parsed = u.parse_csv(d.get("pairs_csv"), hdr, max_rows=16)
            if parsed is None:
                return u.inv(tid, "bad_value")
            for r in parsed:
                unit = u.str_id(r[0], 32)
                atk = u.csv_int(r[1], 1, 2000)
                rng = u.csv_int(r[2], 0, 50000)
                wind = u.csv_int(r[3], 0, 10000)
                proj = u.csv_int(r[4], 1, 100000)
                dfs = u.csv_int(r[5], 1, 2000)
                rad = u.csv_int(r[6], 0, 5000)
                can = u.csv_bool(r[7])
                if (unit is None or atk is None or rng is None or wind is None
                        or proj is None or dfs is None or rad is None or can is None):
                    return u.inv(tid, "bad_value")
                rows.append((unit, atk, rng, wind, proj, dfs, rad, can))
        else:
            pairs = d.get("pairs")
            if type(pairs) is not list or not (1 <= len(pairs) <= 16):
                return u.inv(tid, "bad_value")
            for item in pairs:
                if type(item) is not dict or set(item.keys()) != set(hdr):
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
                rows.append((unit, atk, rng, wind, proj, dfs, rad, can))
        seen = set()
        out = []
        for unit, atk, rng, wind, proj, dfs, rad, can in rows:
            if unit in seen:
                return u.inv(tid, "bad_value")
            seen.add(unit)
            if rng < rad:
                return u.inv(tid, "bad_value")
            flight = u.div_he((rng - rad) * 1000, proj)
            cancel_ms = wind if can else 0
            closure = dfs - atk
            verdict = "caught" if closure > 0 else "kite_ok"
            out.append({"unit": unit, "flight_ms": flight, "cancel_ms": cancel_ms,
                        "closure_mms": closure, "verdict": verdict})
        return {"task_id": tid, "status": "valid", "count": len(out), "rows": out}

    RENDER_FNS = {
        T_PBR: render_pbr,
        T_FIX: render_fixed,
        T_PAL: render_palette,
        T_SEED: render_seed,
        T_KITE: render_kiting,
    }
    return RENDER_FNS


def _init_b3():
    def fn_bone(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("bones", "map") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        bones = d.get("bones")
        amap = d.get("map")
        if not isinstance(bones, list) or not bones or len(bones) > 200:
            return u.inv(tid, "bones_invalid")
        info = {}
        for b in bones:
            if not isinstance(b, dict):
                return u.inv(tid, "bones_invalid")
            nm = u.str_id(b.get("n"), 80)
            if nm is None:
                return u.inv(tid, "bone_name")
            if nm in info:
                return u.inv(tid, "dup_bone")
            par = b.get("p", "")
            if not isinstance(par, str) or len(par) > 80:
                return u.inv(tid, "parent_invalid")
            ln = u.int_in(b.get("l"), 1, 1000000)
            if ln is None:
                return u.inv(tid, "bone_len")
            info[nm] = (par, ln)
        for nm, (par, ln) in info.items():
            if par != "" and par not in info:
                return u.inv(tid, "parent_missing")
            if par == nm:
                return u.inv(tid, "cycle")
        for start in info:
            cur = start
            seen = set()
            while cur != "":
                if cur in seen:
                    return u.inv(tid, "cycle")
                seen.add(cur)
                cur = info[cur][0]
        for nm, (par, ln) in info.items():
            if nm.endswith("_L"):
                other = nm[:-2] + "_R"
                if other not in info or info[other][1] != ln:
                    return u.inv(tid, "lr_mismatch")
            elif nm.endswith("_R"):
                other = nm[:-2] + "_L"
                if other not in info or info[other][1] != ln:
                    return u.inv(tid, "lr_mismatch")
        if not isinstance(amap, dict):
            return u.inv(tid, "humanoid_invalid")
        for slot, suf in (("root", None), ("la", "_L"), ("ra", "_R")):
            val = amap.get(slot)
            if not isinstance(val, str) or val not in info:
                return u.inv(tid, "humanoid_invalid")
            if suf is not None and not val.endswith(suf):
                return u.inv(tid, "humanoid_invalid")
        roots = 0
        for par, ln in info.values():
            if par == "":
                roots += 1
        if roots != 1:
            return u.inv(tid, "disconnected")
        return {"task_id": tid, "status": "valid", "bones": len(info), "roots": roots}

    def fn_skill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("nodes", "max") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        nodes = d.get("nodes")
        mx = u.int_in(d.get("max"), 0, 1000000000)
        if mx is None:
            return u.inv(tid, "points_invalid")
        if not isinstance(nodes, list) or not nodes or len(nodes) > 500:
            return u.inv(tid, "nodes_invalid")
        info = {}
        for nd in nodes:
            if not isinstance(nd, dict):
                return u.inv(tid, "nodes_invalid")
            nid = u.str_id(nd.get("id"), 80)
            if nid is None:
                return u.inv(tid, "node_id")
            if nid in info:
                return u.inv(tid, "dup_id")
            cost = u.int_in(nd.get("c"), 0, 1000000)
            if cost is None:
                return u.inv(tid, "cost_invalid")
            pre = nd.get("p", "")
            if not isinstance(pre, str) or len(pre) > 80:
                return u.inv(tid, "prereq_invalid")
            info[nid] = (pre, cost)
        for nid, (pre, cost) in info.items():
            if pre != "" and pre not in info:
                return u.inv(tid, "prereq_missing")
            if pre == nid:
                return u.inv(tid, "cycle")
        for start in info:
            cur = start
            seen = set()
            while cur != "":
                if cur in seen:
                    return u.inv(tid, "cycle")
                seen.add(cur)
                cur = info[cur][0]
        roots = 0
        total = 0
        for pre, cost in info.values():
            if pre == "":
                roots += 1
            total += cost
        if roots < 1:
            return u.inv(tid, "unreachable")
        if total > mx:
            return u.inv(tid, "over_budget")
        return {"task_id": tid, "status": "valid", "nodes": len(info), "roots": roots,
                "total_cost": total, "max_points": mx}

    def fn_audio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("sfx",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        sfx = d.get("sfx")
        if not isinstance(sfx, list) or not sfx or len(sfx) > 500:
            return u.inv(tid, "sfx_invalid")
        allowed_ro = {"linear", "inverse", "logarithmic"}
        for s in sfx:
            if not isinstance(s, dict):
                return u.inv(tid, "sfx_invalid")
            if u.str_id(s.get("id"), 80) is None:
                return u.inv(tid, "sfx_invalid")
            mn = u.int_in(s.get("mn"), 1, 1000000000)
            mx = u.int_in(s.get("mx"), 1, 1000000000)
            if mn is None or mx is None or mx <= mn:
                return u.inv(tid, "dist_invalid")
            lp = s.get("lp")
            if not isinstance(lp, bool):
                return u.inv(tid, "loop_invalid")
            vc = u.int_in(s.get("vc"), -1, 64)
            if vc is None or vc == 0:
                return u.inv(tid, "voices_invalid")
            if not lp and vc < 0:
                return u.inv(tid, "infinite_voices")
            pos = s.get("pos")
            if not isinstance(pos, bool):
                return u.inv(tid, "spatial_invalid")
            ch = u.int_in(s.get("ch"), 1, 8)
            if ch is None:
                return u.inv(tid, "channels_invalid")
            if pos and ch != 1:
                return u.inv(tid, "channels_invalid")
            ro = s.get("ro", "linear")
            if not isinstance(ro, str) or ro not in allowed_ro:
                return u.inv(tid, "rolloff_invalid")
        return {"task_id": tid, "status": "valid", "count": len(sfx)}

    def fn_wave(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("spawners", "spawns", "cap") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        sps = d.get("spawners")
        spawns = d.get("spawns")
        cap = u.int_in(d.get("cap"), 1, 1000000)
        if cap is None:
            return u.inv(tid, "cap_invalid")
        if not isinstance(sps, list) or not sps or len(sps) > 500:
            return u.inv(tid, "spawners_invalid")
        known = set()
        for x in sps:
            sid = u.str_id(x, 80)
            if sid is None:
                return u.inv(tid, "spawners_invalid")
            known.add(sid)
        if not isinstance(spawns, list) or not spawns or len(spawns) > 5000:
            return u.inv(tid, "spawns_invalid")
        events = []
        for s in spawns:
            if not isinstance(s, dict):
                return u.inv(tid, "spawns_invalid")
            sid = u.str_id(s.get("s"), 80)
            if sid is None:
                return u.inv(tid, "sid_missing")
            if sid not in known:
                return u.inv(tid, "sid_missing")
            t = u.int_in(s.get("t"), 0, 1000000000)
            lf = u.int_in(s.get("l"), 1, 1000000000)
            if t is None or lf is None:
                return u.inv(tid, "time_invalid")
            events.append((t, 1))
            events.append((t + lf, -1))
        events.sort(key=lambda e: (e[0], e[1]))
        active = 0
        peak = 0
        for tm, delta in events:
            active += delta
            if active > peak:
                peak = active
        if peak > cap:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "count": len(spawns),
                "peak": peak, "cap": cap}

    def fn_atlas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("aw", "ah", "pad", "rects") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        aw = u.int_in(d.get("aw"), 1, 65536)
        ah = u.int_in(d.get("ah"), 1, 65536)
        if aw is None or ah is None:
            return u.inv(tid, "atlas_invalid")
        pad = u.int_in(d.get("pad"), 0, 64)
        if pad is None or pad < 2:
            return u.inv(tid, "padding_invalid")
        rects = d.get("rects")
        if not isinstance(rects, list) or not rects or len(rects) > 2000:
            return u.inv(tid, "rects_invalid")
        rs = []
        packed = 0
        for r in rects:
            if not isinstance(r, dict):
                return u.inv(tid, "rects_invalid")
            x = u.int_in(r.get("x"), 0, 65536)
            y = u.int_in(r.get("y"), 0, 65536)
            rw = u.int_in(r.get("w"), 1, 65536)
            rh = u.int_in(r.get("h"), 1, 65536)
            if x is None or y is None or rw is None or rh is None:
                return u.inv(tid, "rect_invalid")
            if x + rw > aw or y + rh > ah:
                return u.inv(tid, "rect_invalid")
            rs.append((x, y, rw, rh))
            packed += rw * rh
        n = len(rs)
        for i in range(n):
            ax, ay, awid, ahgt = rs[i]
            for j in range(i + 1, n):
                bx, by, bw, bh = rs[j]
                if ax + awid <= bx:
                    xgap = bx - (ax + awid)
                elif bx + bw <= ax:
                    xgap = ax - (bx + bw)
                else:
                    xgap = -1
                if ay + ahgt <= by:
                    ygap = by - (ay + ahgt)
                elif by + bh <= ay:
                    ygap = ay - (by + bh)
                else:
                    ygap = -1
                if xgap < pad and ygap < pad:
                    return u.inv(tid, "padding")
        area = aw * ah
        fill = u.div_he(packed * 10000, area)
        return {"task_id": tid, "status": "valid", "count": n, "packed": packed,
                "waste": area - packed, "fill_x100": fill}

    RENDER_FNS = {
        "sw-game-skeleton-bone-map-lint": fn_bone,
        "sw-game-skill-tree-dag-reach": fn_skill,
        "sw-game-spatial-audio-atten-qa": fn_audio,
        "sw-game-spawn-wave-budget-qa": fn_wave,
        "sw-game-sprite-atlas-trim-waste": fn_atlas,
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
