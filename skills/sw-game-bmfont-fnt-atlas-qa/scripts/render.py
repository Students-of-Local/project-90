#!/usr/bin/env python3
"""Deterministic renderer for sw-game-bmfont-fnt-atlas-qa."""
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
  "sw-game-bmfont-fnt-atlas-qa": "sw-game-bmfont-fnt-atlas-qa",
  "sw-game-buff-stacking-matrix": "sw-game-buff-stacking-matrix",
  "sw-game-camera-spline-curvature": "sw-game-camera-spline-curvature",
  "sw-game-cardgame-mana-curve-qa": "sw-game-cardgame-mana-curve-qa",
  "sw-game-collider-convex-hull-qa": "sw-game-collider-convex-hull-qa",
  "sw-game-gacha-pity-prob-proof": "sw-game-gacha-pity-prob-proof",
  "sw-game-gltf-skin-accessor-qa": "sw-game-gltf-skin-accessor-qa",
  "sw-game-godot-tscn-signal-audit": "sw-game-godot-tscn-signal-audit",
  "sw-game-heightmap-pow2plus1-qa": "sw-game-heightmap-pow2plus1-qa",
  "sw-game-hitbox-hurtbox-layer-qa": "sw-game-hitbox-hurtbox-layer-qa",
  "sw-game-hitstop-frames-60hz-sync": "sw-game-hitstop-frames-60hz-sync",
  "sw-game-ik-foot-raycast-bounds": "sw-game-ik-foot-raycast-bounds",
  "sw-game-input-glyph-prompt-sync": "sw-game-input-glyph-prompt-sync",
  "sw-game-inventory-grid-item-qa": "sw-game-inventory-grid-item-qa",
  "sw-game-isometric-zsort-depth-qa": "sw-game-isometric-zsort-depth-qa",
  "sw-game-scene-guid-broken-ref": "sw-game-scene-guid-broken-ref",
  "sw-game-server-bandwidth-mtu-calc": "sw-game-server-bandwidth-mtu-calc",
  "sw-game-settings-ini-clamp-qa": "sw-game-settings-ini-clamp-qa",
  "sw-game-shader-std140-align-calc": "sw-game-shader-std140-align-calc",
  "sw-game-shader-variant-explosion": "sw-game-shader-variant-explosion"
}
REQ_FIELDS = {
  "sw-game-bmfont-fnt-atlas-qa": [
    "atlas_w",
    "atlas_h",
    "glyphs",
    "kernings",
    "required"
  ],
  "sw-game-buff-stacking-matrix": [
    "max_stacks",
    "refresh_policy",
    "armor_cap",
    "resist_cap",
    "base_hp"
  ],
  "sw-game-camera-spline-curvature": [
    "points",
    "floor_y",
    "min_clearance",
    "min_radius",
    "max_yaw_deg"
  ],
  "sw-game-cardgame-mana-curve-qa": [
    "cards",
    "keywords"
  ],
  "sw-game-collider-convex-hull-qa": [
    "colliders"
  ],
  "sw-game-gacha-pity-prob-proof": [
    "base_bps",
    "soft_start",
    "soft_inc_bps",
    "hard_pity"
  ],
  "sw-game-gltf-skin-accessor-qa": [
    "edges",
    "buf_bytes",
    "bv_off",
    "bv_len",
    "acc_off",
    "acc_count",
    "comp_bytes",
    "wsums"
  ],
  "sw-game-godot-tscn-signal-audit": [
    "nodes",
    "conns",
    "cbs"
  ],
  "sw-game-heightmap-pow2plus1-qa": [
    "hm_w",
    "hm_h",
    "world_m",
    "bit_depth"
  ],
  "sw-game-hitbox-hurtbox-layer-qa": [
    "hit_mask",
    "hurt_mask",
    "ff",
    "life_ms",
    "kx",
    "ky",
    "kz"
  ],
  "sw-game-hitstop-frames-60hz-sync": [
    "startup",
    "active",
    "recovery",
    "clip_frames",
    "hitbox_start",
    "hitbox_end",
    "block_stun",
    "block_adv"
  ],
  "sw-game-ik-foot-raycast-bounds": [
    "thigh_len",
    "shin_len",
    "max_step_height",
    "pelvis_offset_margin"
  ],
  "sw-game-input-glyph-prompt-sync": [
    "tokens",
    "kb",
    "xbox",
    "ps",
    "switch"
  ],
  "sw-game-inventory-grid-item-qa": [
    "bw",
    "bh",
    "slots",
    "items",
    "starter"
  ],
  "sw-game-isometric-zsort-depth-qa": [
    "mw",
    "mh",
    "props"
  ],
  "sw-game-scene-guid-broken-ref": [
    "refs",
    "assets"
  ],
  "sw-game-server-bandwidth-mtu-calc": [
    "tick_hz",
    "max_players",
    "entity_count",
    "bits_per_entity",
    "header_bytes"
  ],
  "sw-game-settings-ini-clamp-qa": [
    "fov",
    "volume",
    "width",
    "height",
    "vsync",
    "aspects"
  ],
  "sw-game-shader-std140-align-calc": [
    "layout",
    "fields"
  ],
  "sw-game-shader-variant-explosion": [
    "shader",
    "passes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-game-bmfont-fnt-atlas-qa": [
    "atlas_h",
    "atlas_w",
    "glyphs",
    "kernings",
    "required"
  ],
  "sw-game-buff-stacking-matrix": [
    "armor_cap",
    "base_hp",
    "max_stacks",
    "refresh_policy",
    "resist_cap"
  ],
  "sw-game-camera-spline-curvature": [
    "floor_y",
    "max_yaw_deg",
    "min_clearance",
    "min_radius",
    "points"
  ],
  "sw-game-cardgame-mana-curve-qa": [
    "cards",
    "keywords"
  ],
  "sw-game-collider-convex-hull-qa": [
    "colliders"
  ],
  "sw-game-gacha-pity-prob-proof": [
    "base_bps",
    "hard_pity",
    "soft_inc_bps",
    "soft_start"
  ],
  "sw-game-gltf-skin-accessor-qa": [
    "acc_count",
    "acc_off",
    "buf_bytes",
    "bv_len",
    "bv_off",
    "comp_bytes",
    "edges",
    "wsums"
  ],
  "sw-game-godot-tscn-signal-audit": [
    "cbs",
    "conns",
    "nodes"
  ],
  "sw-game-heightmap-pow2plus1-qa": [
    "bit_depth",
    "hm_h",
    "hm_w",
    "world_m"
  ],
  "sw-game-hitbox-hurtbox-layer-qa": [
    "ff",
    "hit_mask",
    "hurt_mask",
    "kx",
    "ky",
    "kz",
    "life_ms"
  ],
  "sw-game-hitstop-frames-60hz-sync": [
    "active",
    "block_adv",
    "block_stun",
    "clip_frames",
    "hitbox_end",
    "hitbox_start",
    "recovery",
    "startup"
  ],
  "sw-game-ik-foot-raycast-bounds": [
    "max_step_height",
    "pelvis_offset_margin",
    "shin_len",
    "thigh_len"
  ],
  "sw-game-input-glyph-prompt-sync": [
    "kb",
    "ps",
    "switch",
    "tokens",
    "xbox"
  ],
  "sw-game-inventory-grid-item-qa": [
    "bh",
    "bw",
    "items",
    "slots",
    "starter"
  ],
  "sw-game-isometric-zsort-depth-qa": [
    "mh",
    "mw",
    "props"
  ],
  "sw-game-scene-guid-broken-ref": [
    "assets",
    "note",
    "refs"
  ],
  "sw-game-server-bandwidth-mtu-calc": [
    "bits_per_entity",
    "entity_count",
    "header_bytes",
    "max_players",
    "note",
    "tick_hz"
  ],
  "sw-game-settings-ini-clamp-qa": [
    "aspects",
    "fov",
    "height",
    "note",
    "volume",
    "vsync",
    "width"
  ],
  "sw-game-shader-std140-align-calc": [
    "fields",
    "layout",
    "note"
  ],
  "sw-game-shader-variant-explosion": [
    "note",
    "passes",
    "shader"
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
    def fn_render_bmfont(tid, d, u):
        req = ("atlas_w", "atlas_h", "glyphs", "kernings", "required")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not all(isinstance(k, str) for k in d) or not set(d) <= set(req): return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        aw = u.int_in(d["atlas_w"], 1, 16384); ah = u.int_in(d["atlas_h"], 1, 16384)
        if aw is None or ah is None: return u.inv(tid, "bad_input")
        gs = d["glyphs"]
        if not isinstance(gs, list) or not (1 <= len(gs) <= 200): return u.inv(tid, "bad_input")
        ids = set(); maxr = 0; maxb = 0
        for g in gs:
            if not isinstance(g, dict) or not all(isinstance(k, str) for k in g) or set(g) != {"id", "x", "y", "w", "h"}: return u.inv(tid, "bad_input")
            cid = u.int_in(g["id"], 0, 1114111); x = u.int_in(g["x"], 0, aw); y = u.int_in(g["y"], 0, ah); w = u.int_in(g["w"], 1, aw); h = u.int_in(g["h"], 1, ah)
            if cid is None or x is None or y is None or w is None or h is None or cid in ids or x + w > aw or y + h > ah: return u.inv(tid, "bad_input")
            ids.add(cid); maxr = max(maxr, x + w); maxb = max(maxb, y + h)
        kern = d["kernings"]
        if not isinstance(kern, list) or len(kern) > 500: return u.inv(tid, "bad_input")
        for kp in kern:
            if not isinstance(kp, dict) or not all(isinstance(k, str) for k in kp) or set(kp) != {"first", "second"}: return u.inv(tid, "bad_input")
            a = u.int_in(kp["first"], 0, 1114111); b = u.int_in(kp["second"], 0, 1114111)
            if a is None or b is None or a not in ids or b not in ids: return u.inv(tid, "bad_input")
        rq = d["required"]
        if not isinstance(rq, list) or not (1 <= len(rq) <= 500): return u.inv(tid, "bad_input")
        seen = set()
        for v in rq:
            c = u.int_in(v, 0, 1114111)
            if c is None or c not in ids: return u.inv(tid, "bad_input")
            seen.add(c)
        return {"task_id": tid, "status": "valid", "glyphs": len(gs), "kernings": len(kern), "covered": len(seen), "max_right": maxr, "max_bottom": maxb}

    def fn_render_buff(tid, d, u):
        req = ("max_stacks", "refresh_policy", "armor_cap", "resist_cap", "base_hp")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not all(isinstance(k, str) for k in d) or not set(d) <= set(req): return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        ms = u.int_in(d["max_stacks"], 1, 999); pol = d["refresh_policy"]
        if not isinstance(pol, str) or pol not in {"refresh", "extend", "stack", "ignore"}: return u.inv(tid, "bad_input")
        ac = u.int_in(d["armor_cap"], 0, 95); rc = u.int_in(d["resist_cap"], 0, 95); hp = u.int_in(d["base_hp"], 1, 1000000)
        if ms is None or ac is None or rc is None or hp is None: return u.inv(tid, "bad_input")
        cm = ac if ac >= rc else rc
        return {"task_id": tid, "status": "valid", "max_stacks": ms, "cap_max": cm, "eff_hp": u.div_he(hp * 100, 100 - cm)}

    def fn_render_camera(tid, d, u):
        req = ("points", "floor_y", "min_clearance", "min_radius", "max_yaw_deg")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not all(isinstance(k, str) for k in d) or not set(d) <= set(req): return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        fy = u.int_in(d["floor_y"], -100000, 100000); mc = u.int_in(d["min_clearance"], 0, 10000); mr = u.int_in(d["min_radius"], 1, 100000); my = u.int_in(d["max_yaw_deg"], 1, 90)
        if fy is None or mc is None or mr is None or my is None: return u.inv(tid, "bad_input")
        pts = d["points"]
        if not isinstance(pts, list) or not (3 <= len(pts) <= 50): return u.inv(tid, "bad_input")
        coords = []; minclr = None
        for p in pts:
            if not isinstance(p, dict) or not all(isinstance(k, str) for k in p) or set(p) != {"x", "y", "z"}: return u.inv(tid, "bad_input")
            x = u.int_in(p["x"], -100000, 100000); y = u.int_in(p["y"], -100000, 100000); z = u.int_in(p["z"], -100000, 100000)
            if x is None or y is None or z is None: return u.inv(tid, "bad_input")
            clr = y - fy
            if clr < mc: return u.inv(tid, "bad_input")
            if minclr is None or clr < minclr: minclr = clr
            coords.append((x, y, z))
        for i in range(len(coords) - 2):
            x0, y0, z0 = coords[i]; x1, y1, z1 = coords[i + 1]; x2, y2, z2 = coords[i + 2]
            ux = x1 - x0; uz = z1 - z0; vx = x2 - x1; vz = z2 - z1; wx = x2 - x0; wz = z2 - z0
            cr = ux * vz - uz * vx
            if cr != 0:
                a2 = ux * ux + uz * uz; b2 = vx * vx + vz * vz; c2 = wx * wx + wz * wz
                rhs = 2 * mr * abs(cr)
                if a2 * b2 * c2 < rhs * rhs: return u.inv(tid, "bad_input")
            if (ux == 0 and uz == 0) or (vx == 0 and vz == 0): return u.inv(tid, "bad_input")
            dot = ux * vx + uz * vz; cross = ux * vz - uz * vx
            if my <= 45:
                if dot <= 0 or abs(cross) > dot: return u.inv(tid, "bad_input")
            elif dot < 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "points": len(coords), "clearance": minclr, "triples": len(coords) - 2}

    def fn_render_cards(tid, d, u):
        req = ("cards", "keywords")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not all(isinstance(k, str) for k in d) or not set(d) <= set(req): return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        kw = d["keywords"]
        if not isinstance(kw, list) or not (1 <= len(kw) <= 50): return u.inv(tid, "bad_input")
        allowed = set()
        for k in kw:
            s = u.str_id(k, 20)
            if s is None: return u.inv(tid, "bad_input")
            allowed.add(s)
        cs = d["cards"]
        if not isinstance(cs, list) or not (1 <= len(cs) <= 100): return u.inv(tid, "bad_input")
        ids = set(); rh = {"common": 0, "uncommon": 0, "rare": 0, "mythic": 0}; ch = {}
        for c in cs:
            if not isinstance(c, dict) or not all(isinstance(k, str) for k in c) or set(c) != {"id", "cost", "rarity", "tags"}: return u.inv(tid, "bad_input")
            cid = u.str_id(c["id"], 20); cost = u.int_in(c["cost"], 0, 20); rar = c["rarity"]
            if cid is None or cost is None or cid in ids or not isinstance(rar, str) or rar not in rh: return u.inv(tid, "bad_input")
            tags = c["tags"]
            if not isinstance(tags, list) or len(tags) > 20: return u.inv(tid, "bad_input")
            tseen = set()
            for t in tags:
                ts = u.str_id(t, 20)
                if ts is None or ts not in allowed or ts in tseen: return u.inv(tid, "bad_input")
                tseen.add(ts)
            ids.add(cid); rh[rar] += 1; ch[cost] = ch.get(cost, 0) + 1
        hist = [{"cost": k, "n": ch[k]} for k in sorted(ch)]
        return {"task_id": tid, "status": "valid", "cards": len(cs), "rarity_hist": rh, "cost_hist": hist}

    def fn_render_collider(tid, d, u):
        req = ("colliders",)
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if not all(isinstance(k, str) for k in d) or not set(d) <= set(req): return u.inv(tid, "bad_input")
        miss = [f for f in req if f not in d]
        if miss: return u.need(tid, miss)
        cs = d["colliders"]
        if not isinstance(cs, list) or not (1 <= len(cs) <= 100): return u.inv(tid, "bad_input")
        hulls = 0; maxv = 0; dyn = 0
        for c in cs:
            if not isinstance(c, dict) or not all(isinstance(k, str) for k in c) or set(c) != {"id", "shape", "verts", "dynamic", "scale"}: return u.inv(tid, "bad_input")
            cid = u.int_in(c["id"], 0, 999999); shape = c["shape"]; dv = c["dynamic"]; verts = u.int_in(c["verts"], 3, 100000); sc = u.int_in(c["scale"], -10, 10)
            if cid is None or verts is None or sc is None or not isinstance(dv, bool) or not isinstance(shape, str) or shape not in {"convex_hull", "triangle_mesh"}: return u.inv(tid, "bad_input")
            if sc <= 0: return u.inv(tid, "bad_input")
            if shape == "triangle_mesh" and dv: return u.inv(tid, "bad_input")
            if shape == "convex_hull":
                if verts > 255: return u.inv(tid, "bad_input")
                hulls += 1; maxv = max(maxv, verts)
            if dv: dyn += 1
        return {"task_id": tid, "status": "valid", "colliders": len(cs), "hulls": hulls, "max_hull_verts": maxv, "dynamic": dyn}

    RENDER_FNS = {
        "sw-game-bmfont-fnt-atlas-qa": fn_render_bmfont,
        "sw-game-buff-stacking-matrix": fn_render_buff,
        "sw-game-camera-spline-curvature": fn_render_camera,
        "sw-game-cardgame-mana-curve-qa": fn_render_cards,
        "sw-game-collider-convex-hull-qa": fn_render_collider,
    }
    return RENDER_FNS


def _init_b1():
    def fn_gacha(tid, d, u):
        from fractions import Fraction
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        keys = ("base_bps", "soft_start", "soft_inc_bps", "hard_pity")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d.get("base_bps"), 1, 10000)
        soft = u.int_in(d.get("soft_start"), 1, 200)
        inc = u.int_in(d.get("soft_inc_bps"), 0, 10000)
        hard = u.int_in(d.get("hard_pity"), 1, 200)
        if base is None or soft is None or inc is None or hard is None:
            return u.inv(tid, "BAD_FIELD")
        if soft > hard:
            return u.inv(tid, "BAD_RANGE")
        reach = Fraction(1, 1)
        total = Fraction(0, 1)
        for n in range(1, hard + 1):
            total += reach
            if n >= hard:
                r = 10000
            elif n < soft:
                r = base
            else:
                r = base + (n - soft + 1) * inc
                if r > 10000:
                    r = 10000
            reach *= Fraction(10000 - r, 10000)
        ppm = u.div_he(1000000 * total.denominator, total.numerator)
        return {"task_id": tid, "status": "valid", "expected_num": total.numerator,
                "expected_den": total.denominator, "effective_rate_ppm": ppm,
                "hard_pity_guaranteed": reach == 0}

    def fn_gltf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        keys = ("edges", "buf_bytes", "bv_off", "bv_len", "acc_off", "acc_count", "comp_bytes", "wsums")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        buf = u.int_in(d.get("buf_bytes"), 1, 10**9)
        bvo = u.int_in(d.get("bv_off"), 0, 10**9)
        bvl = u.int_in(d.get("bv_len"), 1, 10**9)
        aco = u.int_in(d.get("acc_off"), 0, 10**9)
        acc = u.int_in(d.get("acc_count"), 1, 10**6)
        cmp = u.int_in(d.get("comp_bytes"), 1, 64)
        if buf is None or bvo is None or bvl is None or aco is None or acc is None or cmp is None:
            return u.inv(tid, "BAD_FIELD")
        wsums = d.get("wsums")
        if not isinstance(wsums, list) or not wsums or len(wsums) > 10000:
            return u.inv(tid, "BAD_FIELD")
        weight_ok = True
        for w in wsums:
            wi = u.int_in(w, -10**9, 10**9)
            if wi is None:
                return u.inv(tid, "BAD_FIELD")
            if wi != 10000:
                weight_ok = False
        edges = d.get("edges")
        if not isinstance(edges, list) or len(edges) > 500:
            return u.inv(tid, "BAD_FIELD")
        nodes, indeg, adj = set(), {}, {}
        for e in edges:
            if not isinstance(e, dict):
                return u.inv(tid, "BAD_FIELD")
            p = u.str_id(e.get("p"), 80)
            c = u.str_id(e.get("c"), 80)
            if p is None or c is None:
                return u.inv(tid, "BAD_FIELD")
            if p == c:
                return u.inv(tid, "CYCLE")
            nodes.add(p)
            nodes.add(c)
            adj.setdefault(p, []).append(c)
            indeg[p] = indeg.get(p, 0)
            indeg[c] = indeg.get(c, 0) + 1
        stack = [n for n in nodes if indeg[n] == 0]
        seen = 0
        while stack:
            x = stack.pop()
            seen += 1
            for y in adj.get(x, []):
                indeg[y] -= 1
                if indeg[y] == 0:
                    stack.append(y)
        if seen != len(nodes):
            return u.inv(tid, "CYCLE")
        buffer_ok = bvo + bvl <= buf
        accessor_ok = aco + acc * cmp <= bvl
        if not buffer_ok or not accessor_ok:
            return u.inv(tid, "OUT_OF_BOUNDS")
        if not weight_ok:
            return u.inv(tid, "BAD_WEIGHTS")
        return {"task_id": tid, "status": "valid", "acyclic": True, "node_count": len(nodes),
                "buffer_ok": True, "accessor_ok": True, "weights_ok": True}

    def fn_tscn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        keys = ("nodes", "conns", "cbs")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        nodes, conns, cbs = d.get("nodes"), d.get("conns"), d.get("cbs")
        if not isinstance(nodes, list) or not isinstance(conns, list) or not isinstance(cbs, list):
            return u.inv(tid, "BAD_FIELD")
        if len(nodes) > 500 or len(conns) > 500 or len(cbs) > 500:
            return u.inv(tid, "BAD_FIELD")
        node_set = set()
        for x in nodes:
            if not isinstance(x, str) or not (1 <= len(x) <= 120):
                return u.inv(tid, "BAD_FIELD")
            if any(ord(ch) < 33 or ord(ch) > 126 for ch in x):
                return u.inv(tid, "BAD_FIELD")
            node_set.add(x)
        cb_set = set()
        for x in cbs:
            if not isinstance(x, str) or not (1 <= len(x) <= 200):
                return u.inv(tid, "BAD_FIELD")
            if any(ord(ch) < 33 or ord(ch) > 126 for ch in x):
                return u.inv(tid, "BAD_FIELD")
            cb_set.add(x)
        bad = False
        for c in conns:
            if not isinstance(c, dict):
                return u.inv(tid, "BAD_FIELD")
            fr, to, me = c.get("from"), c.get("to"), c.get("method")
            for x in (fr, to, me):
                if not isinstance(x, str) or not (1 <= len(x) <= 120):
                    return u.inv(tid, "BAD_FIELD")
                if any(ord(ch) < 33 or ord(ch) > 126 for ch in x):
                    return u.inv(tid, "BAD_FIELD")
            if fr not in node_set or to not in node_set or (to + "|" + me) not in cb_set:
                bad = True
        if bad:
            return u.inv(tid, "BROKEN_SIGNAL")
        return {"task_id": tid, "status": "valid", "connection_count": len(conns), "all_resolved": True}

    def fn_heightmap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        keys = ("hm_w", "hm_h", "world_m", "bit_depth")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d.get("hm_w"), 3, 20000)
        h = u.int_in(d.get("hm_h"), 3, 20000)
        wm = u.int_in(d.get("world_m"), 1, 10**7)
        bd = u.int_in(d.get("bit_depth"), 1, 64)
        if w is None or h is None or wm is None or bd is None:
            return u.inv(tid, "BAD_FIELD")
        x, y = w - 1, h - 1
        if x <= 0 or (x & (x - 1)) != 0 or y <= 0 or (y & (y - 1)) != 0:
            return u.inv(tid, "BAD_DIM")
        if bd != 16:
            return u.inv(tid, "BAD_BITDEPTH")
        if (wm * 1000) % x != 0 or (wm * 1000) % y != 0:
            return u.inv(tid, "BAD_TEXEL")
        return {"task_id": tid, "status": "valid", "pow2_w": x.bit_length() - 1,
                "pow2_h": y.bit_length() - 1, "texel_mm": (wm * 1000) // x,
                "texel_mm_h": (wm * 1000) // y}

    def fn_hitbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        keys = ("hit_mask", "hurt_mask", "ff", "life_ms", "kx", "ky", "kz")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        hm = u.int_in(d.get("hit_mask"), 0, 65535)
        um = u.int_in(d.get("hurt_mask"), 0, 65535)
        life = u.int_in(d.get("life_ms"), 0, 100000)
        kx = u.int_in(d.get("kx"), -100000, 100000)
        ky = u.int_in(d.get("ky"), -100000, 100000)
        kz = u.int_in(d.get("kz"), -100000, 100000)
        ff = d.get("ff")
        if hm is None or um is None or life is None or kx is None or ky is None or kz is None:
            return u.inv(tid, "BAD_FIELD")
        if not isinstance(ff, bool):
            return u.inv(tid, "BAD_FIELD")
        if (hm & um) != 0 and not ff:
            return u.inv(tid, "SELF_HIT")
        if life <= 0:
            return u.inv(tid, "BAD_LIFETIME")
        sq = kx * kx + ky * ky + kz * kz
        if sq == 0:
            return u.inv(tid, "ZERO_KNOCKBACK")
        return {"task_id": tid, "status": "valid", "self_hit_ok": True, "lifetime_ok": True,
                "norm_ok": True, "norm_sq": sq}

    RENDER_FNS = {
        "sw-game-gacha-pity-prob-proof": fn_gacha,
        "sw-game-gltf-skin-accessor-qa": fn_gltf,
        "sw-game-godot-tscn-signal-audit": fn_tscn,
        "sw-game-heightmap-pow2plus1-qa": fn_heightmap,
        "sw-game-hitbox-hurtbox-layer-qa": fn_hitbox,
    }
    return RENDER_FNS


def _init_b2():
    def fn_hitstop(tid, d, u):
        req = ("startup", "active", "recovery", "clip_frames", "hitbox_start", "hitbox_end", "block_stun", "block_adv")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        startup = u.int_in(d["startup"], 0, 1000)
        active = u.int_in(d["active"], 1, 1000)
        recovery = u.int_in(d["recovery"], 0, 1000)
        clip_frames = u.int_in(d["clip_frames"], 1, 3000)
        hitbox_start = u.int_in(d["hitbox_start"], 0, 3000)
        hitbox_end = u.int_in(d["hitbox_end"], 0, 3000)
        block_stun = u.int_in(d["block_stun"], 0, 2000)
        block_adv = u.int_in(d["block_adv"], -1000, 1000)
        if None in (startup, active, recovery, clip_frames, hitbox_start, hitbox_end, block_stun, block_adv):
            return u.inv(tid, "bad_input")
        if startup + active + recovery != clip_frames:
            return u.inv(tid, "check_failed")
        if hitbox_start < startup or hitbox_end > startup + active - 1 or hitbox_start > hitbox_end:
            return u.inv(tid, "check_failed")
        if block_stun - recovery != block_adv:
            return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "total_frames": clip_frames, "block_adv": block_adv}

    def fn_ik(tid, d, u):
        req = ("thigh_len", "shin_len", "max_step_height", "pelvis_offset_margin")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        thigh = u.int_in(d["thigh_len"], 1, 10000)
        shin = u.int_in(d["shin_len"], 1, 10000)
        step = u.int_in(d["max_step_height"], 0, 5000)
        margin = u.int_in(d["pelvis_offset_margin"], 0, 1000)
        if None in (thigh, shin, step, margin):
            return u.inv(tid, "bad_input")
        reach = thigh + shin
        required = step + margin
        if reach <= required:
            return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "max_reach": reach, "required_reach": required}

    def fn_glyph(tid, d, u):
        req = ("tokens", "kb", "xbox", "ps", "switch")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        lists = {}
        for key in req:
            raw = d[key]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            out = []
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_input")
                sid = u.str_id(item)
                if sid is None:
                    return u.inv(tid, "bad_input")
                out.append(sid)
            lists[key] = out
        tokens = lists["tokens"]
        if len(tokens) == 0 or len(set(tokens)) != len(tokens):
            return u.inv(tid, "check_failed")
        token_set = set(tokens)
        for key in ("kb", "xbox", "ps", "switch"):
            atlas = lists[key]
            if len(set(atlas)) != len(atlas):
                return u.inv(tid, "check_failed")
            if not token_set.issubset(set(atlas)):
                return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "resolved": len(tokens), "platforms": 4}

    def fn_inv(tid, d, u):
        req = ("bw", "bh", "slots", "items", "starter")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(d["bw"], 1, 100)
        bh = u.int_in(d["bh"], 1, 100)
        if bw is None or bh is None:
            return u.inv(tid, "bad_input")
        slots = d["slots"]
        if not isinstance(slots, list) or len(slots) == 0 or len(slots) > 100:
            return u.inv(tid, "bad_input")
        slot_list = []
        for s in slots:
            if not isinstance(s, str):
                return u.inv(tid, "bad_input")
            sid = u.str_id(s)
            if sid is None:
                return u.inv(tid, "bad_input")
            slot_list.append(sid)
        if len(set(slot_list)) != len(slot_list):
            return u.inv(tid, "check_failed")
        slot_set = set(slot_list)
        items = d["items"]
        if not isinstance(items, list) or len(items) > 200:
            return u.inv(tid, "bad_input")
        item_map = {}
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            for k in ("id", "w", "h", "ms", "slot"):
                if k not in it or it.get(k) is None:
                    return u.inv(tid, "bad_input")
            iid = u.str_id(it["id"])
            w = u.int_in(it["w"], 1, 100)
            h = u.int_in(it["h"], 1, 100)
            ms = u.int_in(it["ms"], 1, 9999)
            slot = u.str_id(it["slot"])
            if iid is None or w is None or h is None or ms is None or slot is None:
                return u.inv(tid, "bad_input")
            if iid in item_map:
                return u.inv(tid, "check_failed")
            if w > bw or h > bh or slot not in slot_set:
                return u.inv(tid, "check_failed")
            item_map[iid] = (w, h, ms)
        starter = d["starter"]
        if not isinstance(starter, list) or len(starter) > 200:
            return u.inv(tid, "bad_input")
        reqs = []
        for st in starter:
            if not isinstance(st, dict):
                return u.inv(tid, "bad_input")
            for k in ("id", "n"):
                if k not in st or st.get(k) is None:
                    return u.inv(tid, "bad_input")
            iid = u.str_id(st["id"])
            n = u.int_in(st["n"], 1, 9999)
            if iid is None or n is None:
                return u.inv(tid, "bad_input")
            if iid not in item_map:
                return u.inv(tid, "check_failed")
            w, h, ms = item_map[iid]
            k = (n + ms - 1) // ms
            reqs.append((w, h, iid, k))
        area = 0
        cap = bw * bh
        for w, h, _iid, k in reqs:
            area += k * w * h
            if area > cap:
                return u.inv(tid, "check_failed")
        stacks = []
        for w, h, iid, k in reqs:
            for _ in range(k):
                stacks.append((w, h, iid))
        grid = [[False] * bw for _ in range(bh)]
        for w, h, _iid in sorted(stacks, key=lambda t: (-t[1], -t[0], t[2])):
            placed = False
            for yy in range(bh - h + 1):
                for xx in range(bw - w + 1):
                    ok = True
                    for dy in range(h):
                        for dx in range(w):
                            if grid[yy + dy][xx + dx]:
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        for dy in range(h):
                            for dx in range(w):
                                grid[yy + dy][xx + dx] = True
                        placed = True
                        break
                if placed:
                    break
            if not placed:
                return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "stacks": len(stacks), "used_area": area, "capacity": bw * bh}

    def fn_iso(tid, d, u):
        req = ("mw", "mh", "props")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        mw = u.int_in(d["mw"], 1, 1000)
        mh = u.int_in(d["mh"], 1, 1000)
        if mw is None or mh is None:
            return u.inv(tid, "bad_input")
        props = d["props"]
        if not isinstance(props, list) or len(props) == 0 or len(props) > 500:
            return u.inv(tid, "bad_input")
        rects = []
        seen = set()
        for p in props:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_input")
            for k in ("id", "x", "y", "w", "h", "py"):
                if k not in p or p.get(k) is None:
                    return u.inv(tid, "bad_input")
            pid = u.str_id(p["id"])
            x = u.int_in(p["x"], 0, 1000)
            y = u.int_in(p["y"], 0, 1000)
            w = u.int_in(p["w"], 1, 100)
            h = u.int_in(p["h"], 1, 100)
            py = u.int_in(p["py"], 0, 2000)
            if None in (pid, x, y, w, h, py):
                return u.inv(tid, "bad_input")
            if pid in seen:
                return u.inv(tid, "check_failed")
            seen.add(pid)
            if x + w > mw or y + h > mh or py != y + h - 1:
                return u.inv(tid, "check_failed")
            rects.append((pid, x, y, w, h, py))
        for i in range(len(rects)):
            pid, x, y, w, h, py = rects[i]
            for j in range(i + 1, len(rects)):
                qid, qx, qy, qw, qh, qpy = rects[j]
                if x < qx + qw and qx < x + w and y < qy + qh and qy < y + h:
                    if py == qpy:
                        return u.inv(tid, "check_failed")
        order = [r[0] for r in sorted(rects, key=lambda r: (r[5], r[0]))]
        return {"task_id": tid, "status": "valid", "count": len(rects), "order": order}

    RENDER_FNS = {
        "sw-game-hitstop-frames-60hz-sync": fn_hitstop,
        "sw-game-ik-foot-raycast-bounds": fn_ik,
        "sw-game-input-glyph-prompt-sync": fn_glyph,
        "sw-game-inventory-grid-item-qa": fn_inv,
        "sw-game-isometric-zsort-depth-qa": fn_iso,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_guid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("refs", "assets")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"refs", "assets", "note"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        refs = d["refs"]
        assets = d["assets"]
        if not isinstance(refs, list) or not isinstance(assets, list):
            return u.inv(tid, "bad_container")
        referenced = set()
        script_refs = set()
        texture_refs = set()
        for r in refs:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_ref")
            g = u.str_id(r.get("guid"), 64)
            k = u.str_id(r.get("kind"), 16)
            if g is None or k is None or k not in ("script", "texture", "other"):
                return u.inv(tid, "bad_ref")
            referenced.add(g)
            if k == "script":
                script_refs.add(g)
            elif k == "texture":
                texture_refs.add(g)
        asset_set = set()
        for a in assets:
            g = u.str_id(a, 64)
            if g is None:
                return u.inv(tid, "bad_asset")
            asset_set.add(g)
        return {
            "task_id": tid, "status": "valid",
            "dangling": sorted(referenced - asset_set),
            "broken_scripts": sorted(script_refs - asset_set),
            "missing_textures": sorted(texture_refs - asset_set),
            "orphan_assets": sorted(asset_set - referenced),
        }

    def fn_render_mtu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tick_hz", "max_players", "entity_count", "bits_per_entity", "header_bytes")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"tick_hz", "max_players", "entity_count", "bits_per_entity", "header_bytes", "note"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        th = u.int_in(d["tick_hz"], 1, 240)
        mp = u.int_in(d["max_players"], 1, 4096)
        ec = u.int_in(d["entity_count"], 0, 100000)
        be = u.int_in(d["bits_per_entity"], 1, 8192)
        hb = u.int_in(d["header_bytes"], 0, 128)
        if th is None or mp is None or ec is None or be is None or hb is None:
            return u.inv(tid, "bad_value")
        payload = hb + (ec * be + 7) // 8
        client_bps = payload * 8 * th
        total_bps = client_bps * mp
        return {
            "task_id": tid, "status": "valid",
            "payload_bytes": payload,
            "mtu_ok": payload <= 1200,
            "client_kbps": u.div_he(client_bps, 1000),
            "aggregate_kbps": u.div_he(total_bps, 1000),
            "aggregate_mbps": u.div_he(total_bps, 1000000),
            "aggregate_bps": total_bps,
        }

    def fn_render_settings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fov", "volume", "width", "height", "vsync", "aspects")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"fov", "volume", "width", "height", "vsync", "aspects", "note"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        aspects = d["aspects"]
        if not isinstance(aspects, list):
            return u.inv(tid, "bad_aspects")
        fallback = False
        fov = 90
        fv = d["fov"]
        if type(fv) is int:
            if fv < 60:
                fov = 60
            elif fv > 120:
                fov = 120
            else:
                fov = fv
        else:
            fallback = True
        vol = 800
        vv = d["volume"]
        parsed = None
        if type(vv) is int:
            if vv == 0:
                parsed = 0
            elif vv == 1:
                parsed = 1000
        elif isinstance(vv, str):
            s = vv.strip()
            if s and s.isascii() and s.count(".") <= 1:
                whole, dot, frac = s.partition(".")
                if whole.isdigit() and len(whole) <= 3 and (not dot or (frac.isdigit() and len(frac) <= 3)):
                    parsed = int(whole) * 1000 + (int(frac.ljust(3, "0")) if frac else 0)
        if parsed is None:
            fallback = True
        elif parsed > 1000:
            vol = 1000
        else:
            vol = parsed
        width = 1280
        wv = d["width"]
        if type(wv) is int:
            if wv <= 0:
                fallback = True
            elif wv > 16384:
                width = 16384
            else:
                width = wv
        else:
            fallback = True
        height = 720
        hv = d["height"]
        if type(hv) is int:
            if hv <= 0:
                fallback = True
            elif hv > 16384:
                height = 16384
            else:
                height = hv
        else:
            fallback = True
        vs = d["vsync"]
        if type(vs) is bool:
            vsync = vs
        else:
            vsync = True
            fallback = True
        allowed_aspects = ("16:9", "16:10", "4:3", "21:9", "5:4", "32:9")
        clean = set()
        for x in aspects:
            if isinstance(x, str):
                sx = x.strip()
                if sx in allowed_aspects:
                    clean.add(sx)
        return {
            "task_id": tid, "status": "valid",
            "fov": fov, "volume_permille": vol, "width": width, "height": height,
            "vsync": vsync, "aspects": sorted(clean), "fallback_used": fallback,
        }

    def fn_render_align(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("layout", "fields")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"layout", "fields", "note"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        layout = u.str_id(d["layout"], 8)
        if layout is None or layout not in ("std140", "std430"):
            return u.inv(tid, "bad_layout")
        fields = d["fields"]
        if not isinstance(fields, list):
            return u.inv(tid, "bad_fields")
        cursor = 0
        max_align = 1
        offsets = []
        for f in fields:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_field")
            for fk in f:
                if fk not in ("name", "type", "count"):
                    return u.inv(tid, "bad_field")
            name = u.str_id(f.get("name"), 64)
            typ = u.str_id(f.get("type"), 16)
            if name is None or typ is None:
                return u.inv(tid, "bad_field")
            if typ in ("float", "int"):
                bsize, balign = 4, 4
            elif typ in ("vec2", "ivec2"):
                bsize, balign = 8, 8
            elif typ in ("vec3", "ivec3"):
                bsize, balign = 12, 16
            elif typ in ("vec4", "ivec4"):
                bsize, balign = 16, 16
            elif typ == "mat4":
                bsize, balign = 64, 16
            else:
                return u.inv(tid, "bad_type")
            cnt = 1
            if f.get("count") is not None:
                cnt = u.int_in(f["count"], 1, 64)
                if cnt is None:
                    return u.inv(tid, "bad_count")
            if cnt > 1:
                aalign = ((balign + 15) // 16) * 16 if layout == "std140" else balign
                stride = ((bsize + aalign - 1) // aalign) * aalign
                msize = stride * cnt
                malign = aalign
            else:
                msize = bsize
                malign = balign
            offset = ((cursor + malign - 1) // malign) * malign
            offsets.append({"name": name, "offset": offset, "size": msize, "align": malign})
            cursor = offset + msize
            if malign > max_align:
                max_align = malign
        struct_align = 16 if layout == "std140" else max_align
        total = ((cursor + struct_align - 1) // struct_align) * struct_align
        return {
            "task_id": tid, "status": "valid",
            "layout": layout, "offsets": offsets, "total_size": total,
        }

    def fn_render_variants(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("shader", "passes")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"shader", "passes", "note"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        shader = u.str_id(d["shader"], 64)
        if shader is None:
            return u.inv(tid, "bad_shader")
        passes = d["passes"]
        if not isinstance(passes, list) or len(passes) > 64:
            return u.inv(tid, "bad_passes")
        pv = []
        total = 1
        for p in passes:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_pass")
            for pk in p:
                if pk not in ("name", "groups"):
                    return u.inv(tid, "bad_pass")
            name = u.str_id(p.get("name"), 64)
            if name is None:
                return u.inv(tid, "bad_pass")
            groups = p.get("groups")
            if not isinstance(groups, list) or len(groups) > 16:
                return u.inv(tid, "bad_groups")
            prod = 1
            for g in groups:
                gv = u.int_in(g, 1, 64)
                if gv is None:
                    return u.inv(tid, "bad_group")
                prod *= gv
            pv.append({"name": name, "variants": prod})
            total *= prod
        return {
            "task_id": tid, "status": "valid",
            "pass_variants": pv, "total_variants": total, "exploded": total > 256,
        }

    RENDER_FNS = {
        "sw-game-scene-guid-broken-ref": fn_render_guid,
        "sw-game-server-bandwidth-mtu-calc": fn_render_mtu,
        "sw-game-settings-ini-clamp-qa": fn_render_settings,
        "sw-game-shader-std140-align-calc": fn_render_align,
        "sw-game-shader-variant-explosion": fn_render_variants,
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
