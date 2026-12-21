#!/usr/bin/env python3
"""Clean-room independent verifier for sw-game-bmfont-fnt-atlas-qa."""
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
    def fn_check_bmfont(tid, d, u):
        fields = ("atlas_w", "atlas_h", "glyphs", "kernings", "required")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str): return u.inv(tid, "bad_input")
        if not set(d.keys()) <= set(fields): return u.inv(tid, "bad_input")
        absent = [f for f in fields if f not in d]
        if absent: return u.need(tid, absent)
        W = u.int_in(d["atlas_w"], 1, 16384); H = u.int_in(d["atlas_h"], 1, 16384)
        if W is None or H is None: return u.inv(tid, "bad_input")
        gl = d["glyphs"]
        if not isinstance(gl, list) or len(gl) < 1 or len(gl) > 200: return u.inv(tid, "bad_input")
        table = set(); mr = 0; mb = 0
        for row in gl:
            if not isinstance(row, dict): return u.inv(tid, "bad_input")
            for k in row:
                if not isinstance(k, str): return u.inv(tid, "bad_input")
            if set(row.keys()) != {"id", "x", "y", "w", "h"}: return u.inv(tid, "bad_input")
            vals = [u.int_in(row["id"], 0, 1114111), u.int_in(row["x"], 0, W), u.int_in(row["y"], 0, H), u.int_in(row["w"], 1, W), u.int_in(row["h"], 1, H)]
            if any(v is None for v in vals): return u.inv(tid, "bad_input")
            cid, x, y, w, h = vals
            if cid in table or x + w > W or y + h > H: return u.inv(tid, "bad_input")
            table.add(cid); mr = max(mr, x + w); mb = max(mb, y + h)
        ks = d["kernings"]
        if not isinstance(ks, list) or len(ks) > 500: return u.inv(tid, "bad_input")
        for pair in ks:
            if not isinstance(pair, dict): return u.inv(tid, "bad_input")
            for k in pair:
                if not isinstance(k, str): return u.inv(tid, "bad_input")
            if set(pair.keys()) != {"first", "second"}: return u.inv(tid, "bad_input")
            f = u.int_in(pair["first"], 0, 1114111); s = u.int_in(pair["second"], 0, 1114111)
            if f is None or s is None or f not in table or s not in table: return u.inv(tid, "bad_input")
        rq = d["required"]
        if not isinstance(rq, list) or len(rq) < 1 or len(rq) > 500: return u.inv(tid, "bad_input")
        cov = set()
        for c in rq:
            cv = u.int_in(c, 0, 1114111)
            if cv is None or cv not in table: return u.inv(tid, "bad_input")
            cov.add(cv)
        return {"task_id": tid, "status": "valid", "glyphs": len(gl), "kernings": len(ks), "covered": len(cov), "max_right": mr, "max_bottom": mb}

    def fn_check_buff(tid, d, u):
        req = ("max_stacks", "refresh_policy", "armor_cap", "resist_cap", "base_hp")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d.keys()) <= set(req): return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        stacks = u.int_in(d["max_stacks"], 1, 999); policy = d["refresh_policy"]
        if not isinstance(policy, str): return u.inv(tid, "bad_input")
        if policy not in ("refresh", "extend", "stack", "ignore"): return u.inv(tid, "bad_input")
        armor = u.int_in(d["armor_cap"], 0, 95); resist = u.int_in(d["resist_cap"], 0, 95); hp = u.int_in(d["base_hp"], 1, 1000000)
        if stacks is None or armor is None or resist is None or hp is None: return u.inv(tid, "bad_input")
        top = max(armor, resist)
        return {"task_id": tid, "status": "valid", "max_stacks": stacks, "cap_max": top, "eff_hp": u.div_he(hp * 100, 100 - top)}

    def fn_check_camera(tid, d, u):
        names = ("points", "floor_y", "min_clearance", "min_radius", "max_yaw_deg")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d.keys()) <= set(names): return u.inv(tid, "bad_input")
        missing = [n for n in names if n not in d]
        if missing: return u.need(tid, missing)
        floor = u.int_in(d["floor_y"], -100000, 100000); clear = u.int_in(d["min_clearance"], 0, 10000); radius = u.int_in(d["min_radius"], 1, 100000); yaw = u.int_in(d["max_yaw_deg"], 1, 90)
        if floor is None or clear is None or radius is None or yaw is None: return u.inv(tid, "bad_input")
        raw = d["points"]
        if not isinstance(raw, list) or len(raw) < 3 or len(raw) > 50: return u.inv(tid, "bad_input")
        pp = []; low = None
        for node in raw:
            if not isinstance(node, dict): return u.inv(tid, "bad_input")
            for k in node:
                if not isinstance(k, str): return u.inv(tid, "bad_input")
            if set(node.keys()) != {"x", "y", "z"}: return u.inv(tid, "bad_input")
            px = u.int_in(node["x"], -100000, 100000); py = u.int_in(node["y"], -100000, 100000); pz = u.int_in(node["z"], -100000, 100000)
            if px is None or py is None or pz is None: return u.inv(tid, "bad_input")
            gap = py - floor
            if gap < clear: return u.inv(tid, "bad_input")
            low = gap if low is None or gap < low else low
            pp.append((px, py, pz))
        for j in range(len(pp) - 2):
            ax, ay, az = pp[j]; bx, by, bz = pp[j + 1]; cx, cy, cz = pp[j + 2]
            dux = bx - ax; duz = bz - az; dvx = cx - bx; dvz = cz - bz; dwx = cx - ax; dwz = cz - az
            cross = dux * dvz - duz * dvx
            if cross != 0:
                aa = dux * dux + duz * duz; bb = dvx * dvx + dvz * dvz; cc = dwx * dwx + dwz * dwz
                lim = 2 * radius * abs(cross)
                if aa * bb * cc < lim * lim: return u.inv(tid, "bad_input")
            if (dux == 0 and duz == 0) or (dvx == 0 and dvz == 0): return u.inv(tid, "bad_input")
            dp = dux * dvx + duz * dvz; cp = dux * dvz - duz * dvx
            if yaw <= 45:
                if dp <= 0 or abs(cp) > dp: return u.inv(tid, "bad_input")
            elif dp < 0: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "points": len(pp), "clearance": low, "triples": len(pp) - 2}

    def fn_check_cards(tid, d, u):
        fields = ("cards", "keywords")
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for key in d:
            if not isinstance(key, str): return u.inv(tid, "bad_input")
        if not set(d.keys()) <= set(fields): return u.inv(tid, "bad_input")
        absent = [f for f in fields if f not in d]
        if absent: return u.need(tid, absent)
        words = d["keywords"]
        if not isinstance(words, list) or len(words) < 1 or len(words) > 50: return u.inv(tid, "bad_input")
        vocab = set()
        for item in words:
            word = u.str_id(item, 20)
            if word is None: return u.inv(tid, "bad_input")
            vocab.add(word)
        deck = d["cards"]
        if not isinstance(deck, list) or len(deck) < 1 or len(deck) > 100: return u.inv(tid, "bad_input")
        seen = set(); rarity = {"common": 0, "uncommon": 0, "rare": 0, "mythic": 0}; costs = {}
        for card in deck:
            if not isinstance(card, dict): return u.inv(tid, "bad_input")
            for k in card:
                if not isinstance(k, str): return u.inv(tid, "bad_input")
            if set(card.keys()) != {"id", "cost", "rarity", "tags"}: return u.inv(tid, "bad_input")
            name = u.str_id(card["id"], 20); mana = u.int_in(card["cost"], 0, 20); tier = card["rarity"]
            if name is None or mana is None or name in seen: return u.inv(tid, "bad_input")
            if not isinstance(tier, str) or tier not in rarity: return u.inv(tid, "bad_input")
            labels = card["tags"]
            if not isinstance(labels, list) or len(labels) > 20: return u.inv(tid, "bad_input")
            used = set()
            for label in labels:
                tag = u.str_id(label, 20)
                if tag is None or tag not in vocab or tag in used: return u.inv(tid, "bad_input")
                used.add(tag)
            seen.add(name); rarity[tier] += 1; costs[mana] = costs.get(mana, 0) + 1
        curve = [{"cost": k, "n": costs[k]} for k in sorted(costs)]
        return {"task_id": tid, "status": "valid", "cards": len(deck), "rarity_hist": rarity, "cost_hist": curve}

    def fn_check_collider(tid, d, u):
        names = ("colliders",)
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        for k in d:
            if not isinstance(k, str): return u.inv(tid, "bad_input")
        if not set(d.keys()) <= set(names): return u.inv(tid, "bad_input")
        missing = [n for n in names if n not in d]
        if missing: return u.need(tid, missing)
        items = d["colliders"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 100: return u.inv(tid, "bad_input")
        hull_count = 0; top_verts = 0; moving = 0
        for item in items:
            if not isinstance(item, dict): return u.inv(tid, "bad_input")
            for k in item:
                if not isinstance(k, str): return u.inv(tid, "bad_input")
            if set(item.keys()) != {"id", "shape", "verts", "dynamic", "scale"}: return u.inv(tid, "bad_input")
            ident = u.int_in(item["id"], 0, 999999); kind = item["shape"]; live = item["dynamic"]; vcount = u.int_in(item["verts"], 3, 100000); scl = u.int_in(item["scale"], -10, 10)
            if ident is None or vcount is None or scl is None: return u.inv(tid, "bad_input")
            if not isinstance(live, bool) or not isinstance(kind, str): return u.inv(tid, "bad_input")
            if kind not in ("convex_hull", "triangle_mesh"): return u.inv(tid, "bad_input")
            if scl <= 0: return u.inv(tid, "bad_input")
            if live and kind == "triangle_mesh": return u.inv(tid, "bad_input")
            if kind == "convex_hull":
                if vcount > 255: return u.inv(tid, "bad_input")
                hull_count += 1; top_verts = max(top_verts, vcount)
            if live: moving += 1
        return {"task_id": tid, "status": "valid", "colliders": len(items), "hulls": hull_count, "max_hull_verts": top_verts, "dynamic": moving}

    CHECK_FNS = {
        "sw-game-bmfont-fnt-atlas-qa": fn_check_bmfont,
        "sw-game-buff-stacking-matrix": fn_check_buff,
        "sw-game-camera-spline-curvature": fn_check_camera,
        "sw-game-cardgame-mana-curve-qa": fn_check_cards,
        "sw-game-collider-convex-hull-qa": fn_check_collider,
    }
    return CHECK_FNS


def _init_b1():
    def check_gacha(tid, d, u):
        from fractions import Fraction
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("base_bps", "soft_start", "soft_inc_bps", "hard_pity")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        base = u.int_in(d.get("base_bps"), 1, 10000)
        soft = u.int_in(d.get("soft_start"), 1, 200)
        inc = u.int_in(d.get("soft_inc_bps"), 0, 10000)
        hard = u.int_in(d.get("hard_pity"), 1, 200)
        if None in (base, soft, inc, hard):
            return u.inv(tid, "BAD_FIELD")
        if soft > hard:
            return u.inv(tid, "BAD_RANGE")
        p_reach = Fraction(1)
        exp = Fraction(0)
        for pull in range(1, hard + 1):
            exp += p_reach
            if pull == hard:
                rate = 10000
            elif pull >= soft:
                rate = base + (pull - soft + 1) * inc
                if rate > 10000:
                    rate = 10000
            else:
                rate = base
            p_reach = p_reach * Fraction(10000 - rate, 10000)
        eff = u.div_he(1000000 * exp.denominator, exp.numerator)
        return {"task_id": tid, "status": "valid", "expected_num": exp.numerator,
                "expected_den": exp.denominator, "effective_rate_ppm": eff,
                "hard_pity_guaranteed": p_reach.numerator == 0}

    def check_gltf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("edges", "buf_bytes", "bv_off", "bv_len", "acc_off", "acc_count", "comp_bytes", "wsums")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        buf = u.int_in(d.get("buf_bytes"), 1, 10**9)
        bvo = u.int_in(d.get("bv_off"), 0, 10**9)
        bvl = u.int_in(d.get("bv_len"), 1, 10**9)
        aco = u.int_in(d.get("acc_off"), 0, 10**9)
        acc = u.int_in(d.get("acc_count"), 1, 10**6)
        cmp = u.int_in(d.get("comp_bytes"), 1, 64)
        if None in (buf, bvo, bvl, aco, acc, cmp):
            return u.inv(tid, "BAD_FIELD")
        wsums = d.get("wsums")
        if not isinstance(wsums, list) or len(wsums) == 0 or len(wsums) > 10000:
            return u.inv(tid, "BAD_FIELD")
        good_w = True
        for elem in wsums:
            val = u.int_in(elem, -10**9, 10**9)
            if val is None:
                return u.inv(tid, "BAD_FIELD")
            if val != 10000:
                good_w = False
        edges = d.get("edges")
        if not isinstance(edges, list) or len(edges) > 500:
            return u.inv(tid, "BAD_FIELD")
        parent = {}
        indeg = {}
        adj = {}
        for item in edges:
            if not isinstance(item, dict):
                return u.inv(tid, "BAD_FIELD")
            p = u.str_id(item.get("p"), 80)
            c = u.str_id(item.get("c"), 80)
            if p is None or c is None:
                return u.inv(tid, "BAD_FIELD")
            if p == c:
                return u.inv(tid, "CYCLE")
            parent.setdefault(p, None)
            parent.setdefault(c, p)
            adj.setdefault(p, []).append(c)
            indeg.setdefault(p, 0)
            indeg[c] = indeg.get(c, 0) + 1
        q = [n for n in parent if indeg.get(n, 0) == 0]
        visited = 0
        while q:
            cur = q.pop(0)
            visited += 1
            for nxt in adj.get(cur, ()):
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        if visited != len(parent):
            return u.inv(tid, "CYCLE")
        if bvo + bvl > buf or aco + acc * cmp > bvl:
            return u.inv(tid, "OUT_OF_BOUNDS")
        if not good_w:
            return u.inv(tid, "BAD_WEIGHTS")
        return {"task_id": tid, "status": "valid", "acyclic": True, "node_count": len(parent),
                "buffer_ok": True, "accessor_ok": True, "weights_ok": True}

    def check_tscn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("nodes", "conns", "cbs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        nodes, conns, cbs = d.get("nodes"), d.get("conns"), d.get("cbs")
        if not (isinstance(nodes, list) and isinstance(conns, list) and isinstance(cbs, list)):
            return u.inv(tid, "BAD_FIELD")
        if max(len(nodes), len(conns), len(cbs)) > 500:
            return u.inv(tid, "BAD_FIELD")
        nset = set()
        for x in nodes:
            if not isinstance(x, str) or len(x) == 0 or len(x) > 120:
                return u.inv(tid, "BAD_FIELD")
            for ch in x:
                if ord(ch) < 33 or ord(ch) > 126:
                    return u.inv(tid, "BAD_FIELD")
            nset.add(x)
        cset = set()
        for x in cbs:
            if not isinstance(x, str) or len(x) == 0 or len(x) > 200:
                return u.inv(tid, "BAD_FIELD")
            for ch in x:
                if ord(ch) < 33 or ord(ch) > 126:
                    return u.inv(tid, "BAD_FIELD")
            cset.add(x)
        broken = False
        for item in conns:
            if not isinstance(item, dict):
                return u.inv(tid, "BAD_FIELD")
            fr, to, me = item.get("from"), item.get("to"), item.get("method")
            for x in (fr, to, me):
                if not isinstance(x, str) or len(x) == 0 or len(x) > 120:
                    return u.inv(tid, "BAD_FIELD")
                for ch in x:
                    if ord(ch) < 33 or ord(ch) > 126:
                        return u.inv(tid, "BAD_FIELD")
            if fr not in nset or to not in nset or (to + "|" + me) not in cset:
                broken = True
        if broken:
            return u.inv(tid, "BROKEN_SIGNAL")
        return {"task_id": tid, "status": "valid", "connection_count": len(conns), "all_resolved": True}

    def check_heightmap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("hm_w", "hm_h", "world_m", "bit_depth")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d.get("hm_w"), 3, 20000)
        h = u.int_in(d.get("hm_h"), 3, 20000)
        wm = u.int_in(d.get("world_m"), 1, 10**7)
        bd = u.int_in(d.get("bit_depth"), 1, 64)
        if None in (w, h, wm, bd):
            return u.inv(tid, "BAD_FIELD")
        x, y = w - 1, h - 1
        if x <= 0 or y <= 0 or (x & (x - 1)) or (y & (y - 1)):
            return u.inv(tid, "BAD_DIM")
        if bd != 16:
            return u.inv(tid, "BAD_BITDEPTH")
        if (wm * 1000) % x or (wm * 1000) % y:
            return u.inv(tid, "BAD_TEXEL")
        return {"task_id": tid, "status": "valid", "pow2_w": (x).bit_length() - 1,
                "pow2_h": (y).bit_length() - 1, "texel_mm": (wm * 1000) // x,
                "texel_mm_h": (wm * 1000) // y}

    def check_hitbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("hit_mask", "hurt_mask", "ff", "life_ms", "kx", "ky", "kz")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        hm = u.int_in(d.get("hit_mask"), 0, 65535)
        um = u.int_in(d.get("hurt_mask"), 0, 65535)
        life = u.int_in(d.get("life_ms"), 0, 100000)
        kx = u.int_in(d.get("kx"), -100000, 100000)
        ky = u.int_in(d.get("ky"), -100000, 100000)
        kz = u.int_in(d.get("kz"), -100000, 100000)
        ff = d.get("ff")
        if None in (hm, um, life, kx, ky, kz) or not isinstance(ff, bool):
            return u.inv(tid, "BAD_FIELD")
        if (hm & um) and not ff:
            return u.inv(tid, "SELF_HIT")
        if life == 0:
            return u.inv(tid, "BAD_LIFETIME")
        sq = kx * kx + ky * ky + kz * kz
        if sq == 0:
            return u.inv(tid, "ZERO_KNOCKBACK")
        return {"task_id": tid, "status": "valid", "self_hit_ok": True, "lifetime_ok": True,
                "norm_ok": True, "norm_sq": sq}

    CHECK_FNS = {
        "sw-game-gacha-pity-prob-proof": check_gacha,
        "sw-game-gltf-skin-accessor-qa": check_gltf,
        "sw-game-godot-tscn-signal-audit": check_tscn,
        "sw-game-heightmap-pow2plus1-qa": check_heightmap,
        "sw-game-hitbox-hurtbox-layer-qa": check_hitbox,
    }
    return CHECK_FNS


def _init_b2():
    def ck_hitstop(tid, d, u):
        fields = ("startup", "active", "recovery", "clip_frames", "hitbox_start", "hitbox_end", "block_stun", "block_adv")
        if not isinstance(d, dict):
            return u.need(tid, sorted(fields))
        absent = sorted(k for k in fields if k not in d or d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        v = []
        limits = ((0, 1000), (1, 1000), (0, 1000), (1, 3000), (0, 3000), (0, 3000), (0, 2000), (-1000, 1000))
        for k, (lo, hi) in zip(fields, limits):
            val = u.int_in(d[k], lo, hi)
            if val is None:
                return u.inv(tid, "bad_input")
            v.append(val)
        startup, active, recovery, clip_frames, hs, he, stun, adv = v
        if startup + active + recovery != clip_frames:
            return u.inv(tid, "check_failed")
        if hs < startup or he > startup + active - 1 or hs > he:
            return u.inv(tid, "check_failed")
        if stun - recovery != adv:
            return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "total_frames": clip_frames, "block_adv": adv}

    def ck_ik(tid, d, u):
        fields = ("thigh_len", "shin_len", "max_step_height", "pelvis_offset_margin")
        if not isinstance(d, dict):
            return u.need(tid, sorted(fields))
        absent = sorted(k for k in fields if k not in d or d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        thigh = u.int_in(d["thigh_len"], 1, 10000)
        shin = u.int_in(d["shin_len"], 1, 10000)
        step = u.int_in(d["max_step_height"], 0, 5000)
        margin = u.int_in(d["pelvis_offset_margin"], 0, 1000)
        if thigh is None or shin is None or step is None or margin is None:
            return u.inv(tid, "bad_input")
        reach = thigh + shin
        required = step + margin
        if reach <= required:
            return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "max_reach": reach, "required_reach": required}

    def ck_glyph(tid, d, u):
        fields = ("tokens", "kb", "xbox", "ps", "switch")
        if not isinstance(d, dict):
            return u.need(tid, sorted(fields))
        absent = sorted(k for k in fields if k not in d or d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        clean = {}
        for k in fields:
            arr = d[k]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            vals = []
            for element in arr:
                if not isinstance(element, str):
                    return u.inv(tid, "bad_input")
                sid = u.str_id(element)
                if sid is None:
                    return u.inv(tid, "bad_input")
                vals.append(sid)
            clean[k] = vals
        tokens = clean["tokens"]
        if not tokens or len(set(tokens)) != len(tokens):
            return u.inv(tid, "check_failed")
        need_set = set(tokens)
        for k in ("kb", "xbox", "ps", "switch"):
            atlas = clean[k]
            if len(set(atlas)) != len(atlas) or not need_set <= set(atlas):
                return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "resolved": len(tokens), "platforms": 4}

    def ck_inv(tid, d, u):
        fields = ("bw", "bh", "slots", "items", "starter")
        if not isinstance(d, dict):
            return u.need(tid, sorted(fields))
        absent = sorted(k for k in fields if k not in d or d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        bw = u.int_in(d["bw"], 1, 100)
        bh = u.int_in(d["bh"], 1, 100)
        if bw is None or bh is None:
            return u.inv(tid, "bad_input")
        raw_slots = d["slots"]
        if not isinstance(raw_slots, list) or len(raw_slots) == 0 or len(raw_slots) > 100:
            return u.inv(tid, "bad_input")
        slot_vals = []
        for raw in raw_slots:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            sid = u.str_id(raw)
            if sid is None:
                return u.inv(tid, "bad_input")
            slot_vals.append(sid)
        if len(set(slot_vals)) != len(slot_vals):
            return u.inv(tid, "check_failed")
        allowed = set(slot_vals)
        raw_items = d["items"]
        if not isinstance(raw_items, list) or len(raw_items) > 200:
            return u.inv(tid, "bad_input")
        catalog = {}
        for raw in raw_items:
            if not isinstance(raw, dict):
                return u.inv(tid, "bad_input")
            for key in ("id", "w", "h", "ms", "slot"):
                if key not in raw or raw.get(key) is None:
                    return u.inv(tid, "bad_input")
            iid = u.str_id(raw["id"])
            iw = u.int_in(raw["w"], 1, 100)
            ih = u.int_in(raw["h"], 1, 100)
            ims = u.int_in(raw["ms"], 1, 9999)
            islot = u.str_id(raw["slot"])
            if iid is None or iw is None or ih is None or ims is None or islot is None:
                return u.inv(tid, "bad_input")
            if iid in catalog:
                return u.inv(tid, "check_failed")
            if iw > bw or ih > bh or islot not in allowed:
                return u.inv(tid, "check_failed")
            catalog[iid] = (iw, ih, ims)
        raw_starter = d["starter"]
        if not isinstance(raw_starter, list) or len(raw_starter) > 200:
            return u.inv(tid, "bad_input")
        reqs = []
        for raw in raw_starter:
            if not isinstance(raw, dict):
                return u.inv(tid, "bad_input")
            for key in ("id", "n"):
                if key not in raw or raw.get(key) is None:
                    return u.inv(tid, "bad_input")
            iid = u.str_id(raw["id"])
            count = u.int_in(raw["n"], 1, 9999)
            if iid is None or count is None:
                return u.inv(tid, "bad_input")
            if iid not in catalog:
                return u.inv(tid, "check_failed")
            iw, ih, ims = catalog[iid]
            stack_count = (count + ims - 1) // ims
            reqs.append((iw, ih, iid, stack_count))
        used = 0
        cap = bw * bh
        for iw, ih, _iid, stack_count in reqs:
            used += stack_count * iw * ih
            if used > cap:
                return u.inv(tid, "check_failed")
        pending = []
        for iw, ih, iid, stack_count in reqs:
            for _ in range(stack_count):
                pending.append((iw, ih, iid))
        board = [[False] * bw for _ in range(bh)]
        for iw, ih, _iid in sorted(pending, key=lambda t: (-t[1], -t[0], t[2])):
            put = False
            for oy in range(bh - ih + 1):
                for ox in range(bw - iw + 1):
                    free = True
                    for dy in range(ih):
                        for dx in range(iw):
                            if board[oy + dy][ox + dx]:
                                free = False
                                break
                        if not free:
                            break
                    if free:
                        for dy in range(ih):
                            for dx in range(iw):
                                board[oy + dy][ox + dx] = True
                        put = True
                        break
                if put:
                    break
            if not put:
                return u.inv(tid, "check_failed")
        return {"task_id": tid, "status": "valid", "stacks": len(pending), "used_area": used, "capacity": bw * bh}

    def ck_iso(tid, d, u):
        fields = ("mw", "mh", "props")
        if not isinstance(d, dict):
            return u.need(tid, sorted(fields))
        absent = sorted(k for k in fields if k not in d or d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        mw = u.int_in(d["mw"], 1, 1000)
        mh = u.int_in(d["mh"], 1, 1000)
        if mw is None or mh is None:
            return u.inv(tid, "bad_input")
        raw_props = d["props"]
        if not isinstance(raw_props, list) or len(raw_props) == 0 or len(raw_props) > 500:
            return u.inv(tid, "bad_input")
        shapes = []
        used_ids = set()
        for raw in raw_props:
            if not isinstance(raw, dict):
                return u.inv(tid, "bad_input")
            for key in ("id", "x", "y", "w", "h", "py"):
                if key not in raw or raw.get(key) is None:
                    return u.inv(tid, "bad_input")
            pid = u.str_id(raw["id"])
            px = u.int_in(raw["x"], 0, 1000)
            py0 = u.int_in(raw["y"], 0, 1000)
            pw = u.int_in(raw["w"], 1, 100)
            ph = u.int_in(raw["h"], 1, 100)
            pbase = u.int_in(raw["py"], 0, 2000)
            if pid is None or px is None or py0 is None or pw is None or ph is None or pbase is None:
                return u.inv(tid, "bad_input")
            if pid in used_ids:
                return u.inv(tid, "check_failed")
            used_ids.add(pid)
            if px + pw > mw or py0 + ph > mh or pbase != py0 + ph - 1:
                return u.inv(tid, "check_failed")
            shapes.append((pid, px, py0, pw, ph, pbase))
        for a in range(len(shapes)):
            aid, ax, ay, aw, ah, abase = shapes[a]
            for b in range(a + 1, len(shapes)):
                bid, bx, by, bw2, bh2, bbase = shapes[b]
                if ax < bx + bw2 and bx < ax + aw and ay < by + bh2 and by < ay + ah:
                    if abase == bbase:
                        return u.inv(tid, "check_failed")
        ordered = [s[0] for s in sorted(shapes, key=lambda s: (s[5], s[0]))]
        return {"task_id": tid, "status": "valid", "count": len(shapes), "order": ordered}

    CHECK_FNS = {
        "sw-game-hitstop-frames-60hz-sync": ck_hitstop,
        "sw-game-ik-foot-raycast-bounds": ck_ik,
        "sw-game-input-glyph-prompt-sync": ck_glyph,
        "sw-game-inventory-grid-item-qa": ck_inv,
        "sw-game-isometric-zsort-depth-qa": ck_iso,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_guid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("refs") is None or d.get("assets") is None:
            return u.need(tid, [k for k in ("refs", "assets") if d.get(k) is None])
        if any(k not in ("refs", "assets", "note") for k in d):
            return u.inv(tid, "bad_field")
        refs = d.get("refs")
        assets = d.get("assets")
        if not isinstance(refs, list) or not isinstance(assets, list):
            return u.inv(tid, "bad_container")
        all_refs = set()
        scripts = set()
        textures = set()
        for item in refs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_ref")
            guid = u.str_id(item.get("guid"), 64)
            kind = u.str_id(item.get("kind"), 16)
            if guid is None or kind is None or kind not in ("script", "texture", "other"):
                return u.inv(tid, "bad_ref")
            all_refs.add(guid)
            if kind == "script":
                scripts.add(guid)
            if kind == "texture":
                textures.add(guid)
        known = set()
        for raw in assets:
            guid = u.str_id(raw, 64)
            if guid is None:
                return u.inv(tid, "bad_asset")
            known.add(guid)
        return {
            "task_id": tid, "status": "valid",
            "dangling": sorted(all_refs.difference(known)),
            "broken_scripts": sorted(scripts.difference(known)),
            "missing_textures": sorted(textures.difference(known)),
            "orphan_assets": sorted(known.difference(all_refs)),
        }

    def fn_check_mtu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tick_hz", "max_players", "entity_count", "bits_per_entity", "header_bytes")
        miss = []
        for k in req:
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in ("tick_hz", "max_players", "entity_count", "bits_per_entity", "header_bytes", "note"):
                return u.inv(tid, "bad_field")
        vals = [
            u.int_in(d["tick_hz"], 1, 240),
            u.int_in(d["max_players"], 1, 4096),
            u.int_in(d["entity_count"], 0, 100000),
            u.int_in(d["bits_per_entity"], 1, 8192),
            u.int_in(d["header_bytes"], 0, 128),
        ]
        if None in vals:
            return u.inv(tid, "bad_value")
        th, mp, ec, be, hb = vals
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

    def fn_check_settings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fov", "volume", "width", "height", "vsync", "aspects")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in ("fov", "volume", "width", "height", "vsync", "aspects", "note"):
                return u.inv(tid, "bad_field")
        aspects = d["aspects"]
        if not isinstance(aspects, list):
            return u.inv(tid, "bad_aspects")
        fallback = False
        fv = d["fov"]
        if type(fv) is int:
            fov = 60 if fv < 60 else (120 if fv > 120 else fv)
        else:
            fov = 90
            fallback = True
        vv = d["volume"]
        perm = None
        if type(vv) is int:
            perm = 0 if vv == 0 else (1000 if vv == 1 else None)
        elif isinstance(vv, str):
            s = vv.strip()
            if s and s.isascii() and s.count(".") <= 1:
                whole, dot, frac = s.partition(".")
                if whole.isdigit() and len(whole) <= 3 and (not dot or (frac.isdigit() and len(frac) <= 3)):
                    perm = int(whole) * 1000 + (int(frac.ljust(3, "0")) if frac else 0)
        if perm is None:
            vol = 800
            fallback = True
        else:
            vol = 1000 if perm > 1000 else perm
        wv = d["width"]
        if type(wv) is int and wv > 0:
            width = 16384 if wv > 16384 else wv
        else:
            width = 1280
            fallback = True
        hv = d["height"]
        if type(hv) is int and hv > 0:
            height = 16384 if hv > 16384 else hv
        else:
            height = 720
            fallback = True
        vs = d["vsync"]
        if type(vs) is bool:
            vsync = vs
        else:
            vsync = True
            fallback = True
        clean = set()
        for x in aspects:
            if isinstance(x, str):
                sx = x.strip()
                if sx in ("16:9", "16:10", "4:3", "21:9", "5:4", "32:9"):
                    clean.add(sx)
        return {
            "task_id": tid, "status": "valid",
            "fov": fov, "volume_permille": vol, "width": width, "height": height,
            "vsync": vsync, "aspects": sorted(clean), "fallback_used": fallback,
        }

    def fn_check_align(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("layout") is None or d.get("fields") is None:
            return u.need(tid, [k for k in ("layout", "fields") if d.get(k) is None])
        if any(k not in ("layout", "fields", "note") for k in d):
            return u.inv(tid, "bad_field")
        layout = u.str_id(d.get("layout"), 8)
        if layout is None or layout not in ("std140", "std430"):
            return u.inv(tid, "bad_layout")
        fields = d.get("fields")
        if not isinstance(fields, list):
            return u.inv(tid, "bad_fields")
        table = {
            "float": (4, 4), "int": (4, 4),
            "vec2": (8, 8), "ivec2": (8, 8),
            "vec3": (12, 16), "ivec3": (12, 16),
            "vec4": (16, 16), "ivec4": (16, 16),
            "mat4": (64, 16),
        }
        cursor = 0
        biggest = 1
        result = []
        for f in fields:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_field")
            if any(fk not in ("name", "type", "count") for fk in f):
                return u.inv(tid, "bad_field")
            name = u.str_id(f.get("name"), 64)
            typ = u.str_id(f.get("type"), 16)
            if name is None or typ is None:
                return u.inv(tid, "bad_field")
            if typ not in table:
                return u.inv(tid, "bad_type")
            bsize, balign = table[typ]
            cnt = 1
            if f.get("count") is not None:
                cnt = u.int_in(f.get("count"), 1, 64)
                if cnt is None:
                    return u.inv(tid, "bad_count")
            if cnt > 1:
                if layout == "std140":
                    malign = ((balign + 15) // 16) * 16
                else:
                    malign = balign
                msize = (((bsize + malign - 1) // malign) * malign) * cnt
            else:
                malign = balign
                msize = bsize
            offset = ((cursor + malign - 1) // malign) * malign
            result.append({"name": name, "offset": offset, "size": msize, "align": malign})
            cursor = offset + msize
            if malign > biggest:
                biggest = malign
        if layout == "std140":
            salign = 16
        else:
            salign = biggest
        total = ((cursor + salign - 1) // salign) * salign
        return {
            "task_id": tid, "status": "valid",
            "layout": layout, "offsets": result, "total_size": total,
        }

    def fn_check_variants(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("shader") is None or d.get("passes") is None:
            return u.need(tid, [k for k in ("shader", "passes") if d.get(k) is None])
        if any(k not in ("shader", "passes", "note") for k in d):
            return u.inv(tid, "bad_field")
        shader = u.str_id(d.get("shader"), 64)
        if shader is None:
            return u.inv(tid, "bad_shader")
        passes = d.get("passes")
        if not isinstance(passes, list) or len(passes) > 64:
            return u.inv(tid, "bad_passes")
        out = []
        product = 1
        for p in passes:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_pass")
            if any(pk not in ("name", "groups") for pk in p):
                return u.inv(tid, "bad_pass")
            name = u.str_id(p.get("name"), 64)
            if name is None:
                return u.inv(tid, "bad_pass")
            groups = p.get("groups")
            if not isinstance(groups, list) or len(groups) > 16:
                return u.inv(tid, "bad_groups")
            count = 1
            for g in groups:
                gv = u.int_in(g, 1, 64)
                if gv is None:
                    return u.inv(tid, "bad_group")
                count = count * gv
            out.append({"name": name, "variants": count})
            product = product * count
        return {
            "task_id": tid, "status": "valid",
            "pass_variants": out, "total_variants": product, "exploded": product > 256,
        }

    CHECK_FNS = {
        "sw-game-scene-guid-broken-ref": fn_check_guid,
        "sw-game-server-bandwidth-mtu-calc": fn_check_mtu,
        "sw-game-settings-ini-clamp-qa": fn_check_settings,
        "sw-game-shader-std140-align-calc": fn_check_align,
        "sw-game-shader-variant-explosion": fn_check_variants,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "BMFont .fnt descriptor + texture WxH + string corpus to glyph QA JSON": "sw-game-bmfont-fnt-atlas-qa",
  "Status-effect / buff specs to stacking rule, cap & zero-divide math": "sw-game-buff-stacking-matrix",
  "Cutscene camera spline control points to velocity jerk & floor clip QA": "sw-game-camera-spline-curvature",
  "Deckbuilder/TCG card catalog JSON to ID uniqueness, keyword & curve QA": "sw-game-cardgame-mana-curve-qa",
  "Physics collider manifest to dynamic non-convex mesh & 255-vert audit": "sw-game-collider-convex-hull-qa",
  "Banner drop rates + soft/hard pity rules to exact expected pulls & cap": "sw-game-gacha-pity-prob-proof",
  "glTF 2.0 JSON chunk metadata to node DAG, accessor bounds & weight QA": "sw-game-gltf-skin-accessor-qa",
  "Godot .tscn scene connections + GDScript AST to broken signal report": "sw-game-godot-tscn-signal-audit",
  "Terrain heightmap specs & world size to (2^N)+1 dim & slope audit": "sw-game-heightmap-pow2plus1-qa",
  "Combat hitbox/hurtbox capsule specs + team flags to self-hit & leak QA": "sw-game-hitbox-hurtbox-layer-qa",
  "Action-combat attack frame data (startup/active/recovery) to 60Hz check": "sw-game-hitstop-frames-60hz-sync",
  "Character rig leg lengths + IK step-up/pelvis bounds to slope QA JSON": "sw-game-ik-foot-raycast-bounds",
  "UI prompt tokens + Xbox/PS5/Switch/KB glyph atlases to parity audit": "sw-game-input-glyph-prompt-sync",
  "Item catalog (WxH grid, stack, equip slot) + starter kits to fit proof": "sw-game-inventory-grid-item-qa",
  "Isometric tile/prop footprints & pivot Y JSON to topological Z-sort QA": "sw-game-isometric-zsort-depth-qa",
  "Unity/Godot scene & asset GUID registry to dangling-ref & missing-script": "sw-game-scene-guid-broken-ref",
  "Tick Hz, max players, entity snapshot bits & MTU to server kbps math": "sw-game-server-bandwidth-mtu-calc",
  "Game user_settings.ini / config JSON schema to FOV, audio & vsync QA": "sw-game-settings-ini-clamp-qa",
  "WGSL/GLSL/HLSL uniform struct fields to std140/std430 byte-offset map": "sw-game-shader-std140-align-calc",
  "Shader #pragma multi_compile / #ifdef keywords to variant count audit": "sw-game-shader-variant-explosion"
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
