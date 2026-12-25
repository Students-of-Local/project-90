#!/usr/bin/env python3
"""Clean-room independent verifier for sw-game-quest-dag-softlock-qa."""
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
  "sw-game-quest-dag-softlock-qa": "sw-game-quest-dag-softlock-qa",
  "sw-game-render-pass-target-dag": "sw-game-render-pass-target-dag",
  "sw-game-replay-input-desync-diff": "sw-game-replay-input-desync-diff",
  "sw-game-rubberband-curve-bounds": "sw-game-rubberband-curve-bounds",
  "sw-game-save-slot-crc-rotation": "sw-game-save-slot-crc-rotation",
  "sw-game-texel-density-uniform-qa": "sw-game-texel-density-uniform-qa",
  "sw-game-tutorial-trigger-order-qa": "sw-game-tutorial-trigger-order-qa",
  "sw-game-tv-overscan-safezone-qa": "sw-game-tv-overscan-safezone-qa",
  "sw-game-unity-addressables-dup-qa": "sw-game-unity-addressables-dup-qa",
  "sw-game-unreal-asset-redirectors": "sw-game-unreal-asset-redirectors",
  "sw-game-vendor-arbitrage-audit": "sw-game-vendor-arbitrage-audit",
  "sw-game-voxel-greedy-mesh-budget": "sw-game-voxel-greedy-mesh-budget",
  "sw-game-wang-autotile-bitmask": "sw-game-wang-autotile-bitmask",
  "sw-game-world-chunk-stream-budget": "sw-game-world-chunk-stream-budget",
  "sw-game-xp-curve-monotonic-qa": "sw-game-xp-curve-monotonic-qa",
  "tiled-map-integrity-qa": "tiled-map-integrity-qa",
  "unit-balance-dps-sheet": "unit-balance-dps-sheet"
}
REQ_FIELDS = {
  "sw-game-quest-dag-softlock-qa": [
    "quests",
    "items"
  ],
  "sw-game-render-pass-target-dag": [
    "passes",
    "targets"
  ],
  "sw-game-replay-input-desync-diff": [
    "a",
    "b"
  ],
  "sw-game-rubberband-curve-bounds": [
    "segs"
  ],
  "sw-game-save-slot-crc-rotation": [
    "slots",
    "max_save_kb",
    "quota_mb",
    "header_magic",
    "crc32",
    "atomic_mode"
  ],
  "sw-game-texel-density-uniform-qa": [
    "target_px_per_m",
    "meshes"
  ],
  "sw-game-tutorial-trigger-order-qa": [
    "player_flags",
    "hints"
  ],
  "sw-game-tv-overscan-safezone-qa": [
    "width",
    "height",
    "widgets"
  ],
  "sw-game-unity-addressables-dup-qa": [
    "records"
  ],
  "sw-game-unreal-asset-redirectors": [
    "assets"
  ],
  "sw-game-vendor-arbitrage-audit": [
    "goods",
    "recipes"
  ],
  "sw-game-voxel-greedy-mesh-budget": [
    "chunk_dim",
    "palette_size",
    "view_distance",
    "chunk_height",
    "vertex_bytes"
  ],
  "sw-game-wang-autotile-bitmask": [
    "masks_hex",
    "tileset_size"
  ],
  "sw-game-world-chunk-stream-budget": [
    "chunk_edge_m",
    "chunk_mb",
    "sprint_cm_s",
    "budget_mbps"
  ],
  "sw-game-xp-curve-monotonic-qa": [
    "max_level",
    "base_xp",
    "growth_pct",
    "kill_xp",
    "quest_xp"
  ],
  "tiled-map-integrity-qa": [
    "width",
    "height",
    "layer_len",
    "gid_max",
    "tileset_firstgid",
    "tileset_lastgid",
    "spawn_count",
    "exit_count"
  ],
  "unit-balance-dps-sheet": [
    "army"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-game-quest-dag-softlock-qa": [
    "items",
    "quests"
  ],
  "sw-game-render-pass-target-dag": [
    "passes",
    "targets"
  ],
  "sw-game-replay-input-desync-diff": [
    "a",
    "b"
  ],
  "sw-game-rubberband-curve-bounds": [
    "segs"
  ],
  "sw-game-save-slot-crc-rotation": [
    "atomic_mode",
    "crc32",
    "header_magic",
    "max_save_kb",
    "quota_mb",
    "slots"
  ],
  "sw-game-texel-density-uniform-qa": [
    "meshes",
    "target_px_per_m"
  ],
  "sw-game-tutorial-trigger-order-qa": [
    "hints",
    "player_flags"
  ],
  "sw-game-tv-overscan-safezone-qa": [
    "height",
    "widgets",
    "width"
  ],
  "sw-game-unity-addressables-dup-qa": [
    "records"
  ],
  "sw-game-unreal-asset-redirectors": [
    "assets"
  ],
  "sw-game-vendor-arbitrage-audit": [
    "goods",
    "recipes"
  ],
  "sw-game-voxel-greedy-mesh-budget": [
    "chunk_dim",
    "chunk_height",
    "palette_size",
    "vertex_bytes",
    "view_distance"
  ],
  "sw-game-wang-autotile-bitmask": [
    "masks_hex",
    "tileset_size"
  ],
  "sw-game-world-chunk-stream-budget": [
    "budget_mbps",
    "chunk_edge_m",
    "chunk_mb",
    "sprint_cm_s"
  ],
  "sw-game-xp-curve-monotonic-qa": [
    "base_xp",
    "growth_pct",
    "kill_xp",
    "max_level",
    "quest_xp"
  ],
  "tiled-map-integrity-qa": [
    "exit_count",
    "gid_max",
    "height",
    "layer_len",
    "spawn_count",
    "tileset_firstgid",
    "tileset_lastgid",
    "width"
  ],
  "unit-balance-dps-sheet": [
    "army",
    "units",
    "units_csv"
  ]
}.items()}
CSV_MODES = {
  "unit-balance-dps-sheet": [
    "units",
    "units_csv"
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
    def fn_check_quest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in ("quests", "items") if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        qs, its = d["quests"], d["items"]
        if not isinstance(qs, list) or not isinstance(its, list):
            return u.inv(tid, "BAD_TYPE")
        if not 1 <= len(qs) <= 500 or len(its) > 500:
            return u.inv(tid, "BAD_VALUE")
        req, term, ids = {}, {}, []
        for row in qs:
            if not isinstance(row, dict):
                return u.inv(tid, "BAD_TYPE")
            qid = u.str_id(row.get("id"), 40)
            if qid is None:
                return u.inv(tid, "BAD_TYPE")
            if qid in req:
                return u.inv(tid, "DUP_ID")
            rr = row.get("req", [])
            if rr is None:
                rr = []
            if not isinstance(rr, list):
                return u.inv(tid, "BAD_TYPE")
            loc, seen = [], set()
            for x in rr:
                xid = u.str_id(x, 40)
                if xid is None:
                    return u.inv(tid, "BAD_TYPE")
                if xid in seen:
                    return u.inv(tid, "BAD_VALUE")
                seen.add(xid)
                loc.append(xid)
            tf = row.get("terminal", False)
            if not isinstance(tf, bool):
                return u.inv(tid, "BAD_TYPE")
            req[qid], term[qid] = loc, tf
            ids.append(qid)
        for qid in ids:
            for r in req[qid]:
                if r not in req:
                    return u.inv(tid, "UNKNOWN_REF")
        iids, keys = set(), 0
        for it in its:
            if not isinstance(it, dict):
                return u.inv(tid, "BAD_TYPE")
            iid = u.str_id(it.get("id"), 40)
            if iid is None:
                return u.inv(tid, "BAD_TYPE")
            if iid in iids:
                return u.inv(tid, "DUP_ID")
            iids.add(iid)
            k, s = it.get("key"), it.get("sellable")
            if not isinstance(k, bool) or not isinstance(s, bool):
                return u.inv(tid, "BAD_TYPE")
            ca = it.get("consume_at")
            if ca is not None:
                cid = u.str_id(ca, 40)
                if cid is None:
                    return u.inv(tid, "BAD_TYPE")
                if cid not in req:
                    return u.inv(tid, "UNKNOWN_REF")
            else:
                cid = None
            if k:
                keys += 1
                if s:
                    return u.inv(tid, "KEY_SELL")
                if cid is not None and not term[cid]:
                    return u.inv(tid, "KEY_EARLY")
        if not any(term[q] for q in ids):
            return u.inv(tid, "NO_TERMINAL")
        state = {}
        for start in ids:
            if state.get(start, 0) != 0:
                continue
            stack = [(start, 0)]
            while stack:
                node, idx = stack[-1]
                if idx == 0:
                    state[node] = 1
                nbrs = req[node]
                if idx < len(nbrs):
                    stack[-1] = (node, idx + 1)
                    nxt = nbrs[idx]
                    st = state.get(nxt, 0)
                    if st == 1:
                        return u.inv(tid, "CYCLE")
                    if st == 0:
                        stack.append((nxt, 0))
                else:
                    state[node] = 2
                    stack.pop()
        reach, stack = set(), []
        for qid in ids:
            if term[qid]:
                reach.add(qid)
                stack.append(qid)
        while stack:
            y = stack.pop()
            for r in req[y]:
                if r not in reach:
                    reach.add(r)
                    stack.append(r)
        if len(reach) != len(ids):
            return u.inv(tid, "DEAD_END")
        return {"task_id": tid, "status": "valid", "quest_count": len(ids), "item_count": len(its), "key_count": keys}

    def fn_check_render(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in ("passes", "targets") if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        ps, ts = d["passes"], d["targets"]
        if not isinstance(ps, list) or not isinstance(ts, list):
            return u.inv(tid, "BAD_TYPE")
        if not 1 <= len(ps) <= 500 or len(ts) > 500:
            return u.inv(tid, "BAD_VALUE")
        smp = {}
        for t in ts:
            if not isinstance(t, dict):
                return u.inv(tid, "BAD_TYPE")
            k = u.str_id(t.get("id"), 40)
            if k is None:
                return u.inv(tid, "BAD_TYPE")
            if k in smp:
                return u.inv(tid, "DUP_ID")
            fmt = t.get("fmt")
            if not isinstance(fmt, str):
                return u.inv(tid, "BAD_TYPE")
            if fmt not in ("rgba8", "rgba16f", "rgba32f", "d24s8", "d32f"):
                return u.inv(tid, "BAD_FMT")
            n = u.int_in(t.get("samples"), -10 ** 9, 10 ** 9)
            if n is None:
                return u.inv(tid, "BAD_TYPE")
            if n not in (1, 2, 4, 8):
                return u.inv(tid, "BAD_VALUE")
            smp[k] = n
        pmap, order = {}, []
        for row in ps:
            if not isinstance(row, dict):
                return u.inv(tid, "BAD_TYPE")
            pid = u.str_id(row.get("id"), 40)
            if pid is None:
                return u.inv(tid, "BAD_TYPE")
            if pid in pmap:
                return u.inv(tid, "DUP_ID")
            ms = u.int_in(row.get("msaa"), -10 ** 9, 10 ** 9)
            if ms is None:
                return u.inv(tid, "BAD_TYPE")
            if ms not in (1, 2, 4, 8):
                return u.inv(tid, "BAD_VALUE")
            rd, wr = row.get("reads", []), row.get("writes", [])
            if rd is None:
                rd = []
            if wr is None:
                wr = []
            if not isinstance(rd, list) or not isinstance(wr, list):
                return u.inv(tid, "BAD_TYPE")
            rl, wl = [], []
            for r in rd:
                rid = u.str_id(r, 40)
                if rid is None:
                    return u.inv(tid, "BAD_TYPE")
                rl.append(rid)
            for w in wr:
                wid = u.str_id(w, 40)
                if wid is None:
                    return u.inv(tid, "BAD_TYPE")
                wl.append(wid)
            pmap[pid] = (rl, wl, ms)
            order.append(pid)
        writers, used = {}, set()
        for pid in order:
            rl, wl, ms = pmap[pid]
            for r in rl:
                if r not in smp:
                    return u.inv(tid, "UNKNOWN_REF")
                if smp[r] != ms:
                    return u.inv(tid, "MSAA_MISMATCH")
                used.add(r)
            for w in wl:
                if w not in smp:
                    return u.inv(tid, "UNKNOWN_REF")
                if smp[w] != ms:
                    return u.inv(tid, "MSAA_MISMATCH")
                used.add(w)
                writers.setdefault(w, []).append(pid)
        for w in writers:
            if len(writers[w]) > 1:
                return u.inv(tid, "MULTI_WRITER")
        edges = []
        indeg = {pid: 0 for pid in order}
        for pid in order:
            for r in pmap[pid][0]:
                for src in writers.get(r, []):
                    edges.append((src, pid))
                    indeg[pid] += 1
        ready = [pid for pid in order if indeg[pid] == 0]
        seen = 0
        while ready:
            cur = ready.pop()
            seen += 1
            for a, b in edges:
                if a == cur:
                    indeg[b] -= 1
                    if indeg[b] == 0:
                        ready.append(b)
        if seen != len(order):
            return u.inv(tid, "CYCLE")
        unused = sorted([k for k in smp if k not in used])
        return {"task_id": tid, "status": "valid", "pass_count": len(order), "target_count": len(smp), "unused": unused}

    def fn_check_replay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        miss = [f for f in ("a", "b") if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        a, b = d["a"], d["b"]
        if not isinstance(a, list) or not isinstance(b, list):
            return u.inv(tid, "BAD_TYPE")
        if len(a) > 2000 or len(b) > 2000:
            return u.inv(tid, "BAD_VALUE")
        parsed = []
        for log in (a, b):
            rows, last = [], -1
            for e in log:
                if not isinstance(e, dict):
                    return u.inv(tid, "BAD_TYPE")
                t = u.int_in(e.get("t"), -10 ** 9, 10 ** 9)
                if t is None:
                    return u.inv(tid, "BAD_TYPE")
                if t < 0:
                    return u.inv(tid, "BAD_VALUE")
                c = u.int_in(e.get("crc"), -10 ** 12, 10 ** 12)
                if c is None:
                    return u.inv(tid, "BAD_TYPE")
                if c < 0 or c > 4294967295:
                    return u.inv(tid, "BAD_VALUE")
                if t <= last:
                    return u.inv(tid, "TICK_ORDER")
                last = t
                sub = e.get("sub", "unknown")
                if not isinstance(sub, str):
                    return u.inv(tid, "BAD_TYPE")
                sid = u.str_id(sub, 40)
                if sid is None:
                    return u.inv(tid, "BAD_TYPE")
                rows.append((t, c, sid))
            parsed.append(rows)
        lm = {t: (c, s) for t, c, s in parsed[0]}
        rm = {t: (c, s) for t, c, s in parsed[1]}
        ticks = sorted(set(lm) | set(rm))
        match, ft, sub = True, None, None
        for t in ticks:
            if t not in lm or t not in rm:
                match, ft = False, t
                sub = lm[t][1] if t in lm else rm[t][1]
                break
            if lm[t][0] != rm[t][0]:
                match, ft = False, t
                sub = lm[t][1] if lm[t][1] != "unknown" else rm[t][1]
                break
        return {"task_id": tid, "status": "valid", "match": match, "first_tick": ft, "subsystem": sub}

    def fn_check_curve(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        s_raw = d.get("segs")
        if s_raw is None:
            return u.need(tid, ["segs"])
        if type(s_raw) is not list:
            return u.inv(tid, "BAD_TYPE")
        if not (1 <= len(s_raw) <= 200):
            return u.inv(tid, "BAD_VALUE")
        pts = []
        for rec in s_raw:
            if type(rec) is not dict:
                return u.inv(tid, "BAD_TYPE")
            quad = tuple(u.int_in(rec.get(k), -10**9, 10**9) for k in ("x0", "x1", "y0", "y1"))
            if any(v is None for v in quad):
                return u.inv(tid, "BAD_TYPE")
            x0, x1, y0, y1 = quad
            if not (-100 <= x0 < x1 <= 100) or not (0 <= y0 <= 3000 and 0 <= y1 <= 3000):
                return u.inv(tid, "BAD_VALUE")
            pts.append(quad)
        if pts[0][0] != -100 or pts[-1][1] != 100:
            return u.inv(tid, "BAD_RANGE")
        for a, b in zip(pts, pts[1:]):
            if b[0] != a[1]:
                return u.inv(tid, "BAD_GAP")
            if b[2] != a[3]:
                return u.inv(tid, "BAD_C0")
        return {"task_id": tid, "status": "valid", "segments": len(pts), "y_at_min": pts[0][2], "y_at_max": pts[-1][3], "clamped": True, "c0": True}

    def fn_check_save(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        req_k = ("slots", "max_save_kb", "quota_mb", "header_magic", "crc32", "atomic_mode")
        lacking = [k for k in req_k if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        bounds = (("slots", 1, 64), ("max_save_kb", 1, 1000000), ("quota_mb", 1, 1000000))
        nums = {}
        for k, lo, hi in bounds:
            v = u.int_in(d[k], -10**12, 10**12)
            if v is None:
                return u.inv(tid, "BAD_TYPE")
            if not (lo <= v <= hi):
                return u.inv(tid, "BAD_VALUE")
            nums[k] = v
        mg = u.str_id(d["header_magic"], 8)
        if mg is None:
            return u.inv(tid, "BAD_TYPE")
        if not mg or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in mg):
            return u.inv(tid, "BAD_MAGIC")
        if type(d["crc32"]) is not bool:
            return u.inv(tid, "BAD_TYPE")
        if not d["crc32"]:
            return u.inv(tid, "CRC_REQUIRED")
        if type(d["atomic_mode"]) is not str:
            return u.inv(tid, "BAD_TYPE")
        if d["atomic_mode"] != "temp_rename":
            return u.inv(tid, "ATOMIC_MODE")
        used_kb = nums["slots"] * nums["max_save_kb"]
        cap_kb = nums["quota_mb"] * 1024
        if used_kb > cap_kb:
            return u.inv(tid, "QUOTA_EXCEEDED")
        return {"task_id": tid, "status": "valid", "slots": nums["slots"], "total_kb": used_kb, "quota_kb": cap_kb, "headroom_kb": cap_kb - used_kb, "atomic_ok": True, "crc_ok": True}

    CHECK_FNS = {
        "sw-game-quest-dag-softlock-qa": fn_check_quest,
        "sw-game-render-pass-target-dag": fn_check_render,
        "sw-game-replay-input-desync-diff": fn_check_replay,
        "sw-game-rubberband-curve-bounds": fn_check_curve,
        "sw-game-save-slot-crc-rotation": fn_check_save,
    }
    return CHECK_FNS


def _init_b1():
    def chk_texel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ("target_px_per_m", "meshes"):
                return u.inv(tid, "bad_input")
        miss = []
        if "target_px_per_m" not in d:
            miss.append("target_px_per_m")
        if "meshes" not in d:
            miss.append("meshes")
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d.get("target_px_per_m"), 1, 100000)
        arr = d.get("meshes")
        if target is None or not isinstance(arr, list) or len(arr) > 200:
            return u.inv(tid, "bad_input")
        over = blur = good = 0
        seen = set()
        for item in arr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            if len(item) != 3 or "id" not in item or "area_m2" not in item or "texels" not in item:
                return u.inv(tid, "bad_input")
            ident = u.str_id(item.get("id"), 80)
            area = u.int_in(item.get("area_m2"), 1, 10 ** 9)
            tex = u.int_in(item.get("texels"), 1, 10 ** 15)
            if ident is None or area is None or tex is None or ident in seen:
                return u.inv(tid, "bad_input")
            seen.add(ident)
            t2a = target * target * area
            if tex > 4 * t2a:
                over += 1
            elif 4 * tex < t2a:
                blur += 1
            else:
                good += 1
        return {"task_id": tid, "status": "valid", "over_detailed": over,
                "blurry": blur, "ok": good, "total": len(arr)}

    def chk_tutorial(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ("player_flags", "hints"):
                return u.inv(tid, "bad_input")
        miss = []
        if "player_flags" not in d:
            miss.append("player_flags")
        if "hints" not in d:
            miss.append("hints")
        if miss:
            return u.need(tid, miss)
        fraw = d.get("player_flags")
        hraw = d.get("hints")
        if not isinstance(fraw, list) or len(fraw) > 200:
            return u.inv(tid, "bad_input")
        flags = set()
        for f in fraw:
            fid = u.str_id(f, 80)
            if fid is None:
                return u.inv(tid, "bad_input")
            flags.add(fid)
        if not isinstance(hraw, list) or len(hraw) > 200:
            return u.inv(tid, "bad_input")
        seen = set()
        stored = []
        priorities = set()
        for h in hraw:
            if not isinstance(h, dict):
                return u.inv(tid, "bad_input")
            if len(h) != 4 or "id" not in h or "flag" not in h or "priority" not in h or "modal" not in h:
                return u.inv(tid, "bad_input")
            hid = u.str_id(h.get("id"), 80)
            flag = u.str_id(h.get("flag"), 80)
            pri = u.int_in(h.get("priority"), 0, 100000)
            modal = h.get("modal")
            if hid is None or flag is None or pri is None or type(modal) is not bool:
                return u.inv(tid, "bad_input")
            if hid in seen:
                return u.inv(tid, "bad_input")
            seen.add(hid)
            priorities.add(pri)
            stored.append((flag, pri, modal))
        active = []
        modal_count = 0
        for flag, pri, modal in stored:
            if flag in flags:
                active.append(pri)
                if modal:
                    modal_count += 1
        return {"task_id": tid, "status": "valid", "active": len(active),
                "modal_conflict": modal_count > 1,
                "priority_duplicate": len(priorities) != len(hraw),
                "winner_priority": min(active) if active else -1}

    def chk_tv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if key not in ("width", "height", "widgets"):
                return u.inv(tid, "bad_input")
        miss = []
        if "width" not in d:
            miss.append("width")
        if "height" not in d:
            miss.append("height")
        if "widgets" not in d:
            miss.append("widgets")
        if miss:
            return u.need(tid, miss)
        w = u.int_in(d.get("width"), 320, 100000)
        h = u.int_in(d.get("height"), 240, 100000)
        arr = d.get("widgets")
        if w is None or h is None or not isinstance(arr, list) or len(arr) > 500:
            return u.inv(tid, "bad_input")
        seen = set()
        action = title = 0
        for g in arr:
            if not isinstance(g, dict):
                return u.inv(tid, "bad_input")
            if len(g) != 5 or "id" not in g or "x" not in g or "y" not in g or "w" not in g or "h" not in g:
                return u.inv(tid, "bad_input")
            gid = u.str_id(g.get("id"), 80)
            x = u.int_in(g.get("x"), 0, 100000)
            y = u.int_in(g.get("y"), 0, 100000)
            gw = u.int_in(g.get("w"), 1, 100000)
            gh = u.int_in(g.get("h"), 1, 100000)
            if gid is None or x is None or y is None or gw is None or gh is None or gid in seen:
                return u.inv(tid, "bad_input")
            seen.add(gid)
            right = x + gw
            bottom = y + gh
            if x * 100 < w * 5 or right * 100 > w * 95 or y * 100 < h * 5 or bottom * 100 > h * 95:
                action += 1
            if x * 200 < w * 15 or right * 200 > w * 185 or y * 200 < h * 15 or bottom * 200 > h * 185:
                title += 1
        return {"task_id": tid, "status": "valid", "action_violations": action,
                "title_violations": title, "total": len(arr)}

    def chk_addr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if key != "records":
                return u.inv(tid, "bad_input")
        if "records" not in d:
            return u.need(tid, ["records"])
        arr = d.get("records")
        if not isinstance(arr, list) or len(arr) > 500:
            return u.inv(tid, "bad_input")
        table = {}
        for r in arr:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            if len(r) != 3 or "asset" not in r or "bundle" not in r or "bytes" not in r:
                return u.inv(tid, "bad_input")
            asset = u.str_id(r.get("asset"), 80)
            bundle = u.str_id(r.get("bundle"), 80)
            size = u.int_in(r.get("bytes"), 1, 10 ** 15)
            if asset is None or bundle is None or size is None:
                return u.inv(tid, "bad_input")
            if asset not in table:
                table[asset] = {"bs": set(), "sum": 0, "hi": 0}
            row = table[asset]
            row["bs"].add(bundle)
            row["sum"] += size
            if size > row["hi"]:
                row["hi"] = size
        dups = 0
        extra = 0
        for row in table.values():
            if len(row["bs"]) > 1:
                dups += 1
                extra += row["sum"] - row["hi"]
        return {"task_id": tid, "status": "valid", "duplicate_assets": dups,
                "extra_bytes": extra, "total_records": len(arr)}

    def chk_unreal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for key in d.keys():
            if key != "assets":
                return u.inv(tid, "bad_input")
        if "assets" not in d:
            return u.need(tid, ["assets"])
        arr = d.get("assets")
        if not isinstance(arr, list) or len(arr) > 200:
            return u.inv(tid, "bad_input")
        ids = []
        seen = set()
        dep_map = {}
        stubs = missing_chunk = 0
        for a in arr:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_input")
            if len(a) != 4 or "id" not in a or "redirector" not in a or "dep" not in a or "chunk" not in a:
                return u.inv(tid, "bad_input")
            aid = u.str_id(a.get("id"), 80)
            if aid is None or aid in seen:
                return u.inv(tid, "bad_input")
            seen.add(aid)
            red = a.get("redirector")
            if type(red) is not bool:
                return u.inv(tid, "bad_input")
            dep_raw = a.get("dep")
            chunk_raw = a.get("chunk")
            if not isinstance(dep_raw, str) or not isinstance(chunk_raw, str):
                return u.inv(tid, "bad_input")
            if dep_raw == "":
                dep = None
            else:
                dep = u.str_id(dep_raw, 80)
                if dep is None:
                    return u.inv(tid, "bad_input")
            if chunk_raw == "":
                chunk = ""
            else:
                chunk = u.str_id(chunk_raw, 80)
                if chunk is None:
                    return u.inv(tid, "bad_input")
                chunk = chunk
            ids.append(aid)
            dep_map[aid] = dep
            if red:
                stubs += 1
            if chunk == "":
                missing_chunk += 1
        cycles = 0
        limit = len(ids) + 1
        for start in ids:
            cur = start
            found = False
            for _ in range(limit):
                nxt = dep_map.get(cur)
                if nxt is None:
                    break
                cur = nxt
                if cur == start:
                    found = True
                    break
            if found:
                cycles += 1
        return {"task_id": tid, "status": "valid", "stubs": stubs,
                "cycles": cycles, "missing_chunk": missing_chunk, "total": len(ids)}

    CHECK_FNS = {
        "sw-game-texel-density-uniform-qa": chk_texel,
        "sw-game-tutorial-trigger-order-qa": chk_tutorial,
        "sw-game-tv-overscan-safezone-qa": chk_tv,
        "sw-game-unity-addressables-dup-qa": chk_addr,
        "sw-game-unreal-asset-redirectors": chk_unreal,
    }
    return CHECK_FNS


def _init_b2():
    def check_vendor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for key in ("goods", "recipes"):
            if key not in d or d.get(key) is None:
                miss.append(key)
        if miss:
            return u.need(tid, miss)
        gl = d.get("goods")
        rl = d.get("recipes")
        if not isinstance(gl, list) or not isinstance(rl, list):
            return u.inv(tid, "invalid_input")
        if len(gl) > 64 or len(rl) > 64 or len(gl) == 0:
            return u.inv(tid, "invalid_input")
        table = {}
        for row in gl:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            k = u.str_id(row.get("id"))
            bp = u.int_in(row.get("buy"), 0, 10 ** 9)
            sp = u.int_in(row.get("sell"), 0, 10 ** 9)
            if k is None or bp is None or sp is None or k in table:
                return u.inv(tid, "invalid_input")
            table[k] = (bp, sp)
        arcs = []
        direct = False
        for k in table:
            bp, sp = table[k]
            if bp < sp:
                direct = True
                arcs.append((k, k, bp - sp))
        craft = False
        for r in rl:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            src = u.str_id(r.get("from"))
            dst = u.str_id(r.get("to"))
            n1 = u.int_in(r.get("in_qty"), 1, 10 ** 6)
            n2 = u.int_in(r.get("out_qty"), 1, 10 ** 6)
            if src is None or dst is None or n1 is None or n2 is None or src not in table or dst not in table:
                return u.inv(tid, "invalid_input")
            spend = table[src][0] * n1
            gain = table[dst][1] * n2
            arcs.append((src, dst, spend - gain))
            if gain > spend:
                craft = True
        verts = list(table.keys())
        dmap = {v: 0 for v in verts}
        cycle = False
        for step in range(len(verts)):
            moved = False
            for a, b, w in arcs:
                if dmap[a] + w < dmap[b]:
                    dmap[b] = dmap[a] + w
                    moved = True
            if not moved:
                break
            if step == len(verts) - 1:
                cycle = True
        return {"task_id": tid, "status": "valid", "result": {
            "infinite_gold": cycle, "direct_arbitrage": direct,
            "craft_profit": craft, "exploit": bool(cycle or direct or craft)}}

    def check_voxel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("chunk_dim", "palette_size", "view_distance", "chunk_height", "vertex_bytes")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dim = u.int_in(d.get("chunk_dim"), 16, 32)
        pal = u.int_in(d.get("palette_size"), 2, 4096)
        vd = u.int_in(d.get("view_distance"), 1, 32)
        ch = u.int_in(d.get("chunk_height"), 1, 64)
        vb = u.int_in(d.get("vertex_bytes"), 4, 64)
        if dim not in (16, 32) or None in (dim, pal, vd, ch, vb):
            return u.inv(tid, "invalid_input")
        b = 0
        t = pal - 1
        while t > 0:
            b += 1
            t >>= 1
        nvox = dim ** 3
        pbytes = (nvox * b + 7) // 8
        nfaces = ((nvox + 1) // 2) * 6
        nverts = nfaces * 4
        mbytes = nverts * vb
        act = (2 * vd + 1) ** 2 * ch
        return {"task_id": tid, "status": "valid", "result": {
            "palette_bits": b, "palette_bytes_per_chunk": pbytes,
            "worst_faces": nfaces, "worst_vertices": nverts,
            "mesh_bytes_per_chunk": mbytes, "active_chunks": act,
            "active_mesh_bytes": act * mbytes}}

    def check_wang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("masks_hex", "tileset_size") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        hx = d.get("masks_hex")
        ts = u.int_in(d.get("tileset_size"), 1, 4096)
        if ts is None or not isinstance(hx, str) or len(hx) % 2 != 0 or not (2 <= len(hx) <= 512):
            return u.inv(tid, "invalid_input")
        if any(ch not in "0123456789abcdefABCDEF" for ch in hx):
            return u.inv(tid, "invalid_input")
        canon_set = set()
        for m in range(256):
            bits = [((m >> j) & 1) for j in range(8)]
            if not (bits[0] and bits[1]):
                bits[4] = 0
            if not (bits[2] and bits[1]):
                bits[5] = 0
            if not (bits[2] and bits[3]):
                bits[6] = 0
            if not (bits[0] and bits[3]):
                bits[7] = 0
            canon_set.add(sum(bits[j] << j for j in range(8)))
        vals = [int(hx[j:j + 2], 16) for j in range(0, len(hx), 2)]
        seen = set()
        covered = set()
        dup = False
        bad = 0
        for v in vals:
            if v in seen:
                dup = True
            seen.add(v)
            bits = [((v >> j) & 1) for j in range(8)]
            if not (bits[0] and bits[1]):
                bits[4] = 0
            if not (bits[2] and bits[1]):
                bits[5] = 0
            if not (bits[2] and bits[3]):
                bits[6] = 0
            if not (bits[0] and bits[3]):
                bits[7] = 0
            if sum(bits[j] << j for j in range(8)) != v:
                bad += 1
            else:
                covered.add(v)
        oob = len(vals) > ts
        missing = len(canon_set) - len(covered)
        complete = (not dup) and (not oob) and bad == 0 and len(vals) == 47 and len(covered) == 47
        return {"task_id": tid, "status": "valid", "result": {
            "tile_count": len(vals), "canonical_count": len(canon_set),
            "covered_count": len(covered), "duplicate_masks": dup,
            "invalid_masks": bad, "out_of_bounds": oob,
            "missing_count": missing, "complete": complete}}

    def check_stream(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("chunk_edge_m", "chunk_mb", "sprint_cm_s", "budget_mbps")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        edge = u.int_in(d.get("chunk_edge_m"), 1, 10000)
        cmb = u.int_in(d.get("chunk_mb"), 1, 10000)
        speed = u.int_in(d.get("sprint_cm_s"), 1, 1000000)
        budget = u.int_in(d.get("budget_mbps"), 1, 1000000)
        if None in (edge, cmb, speed, budget):
            return u.inv(tid, "invalid_input")
        need = u.div_he(speed * cmb * 2, edge * 100)
        return {"task_id": tid, "status": "valid", "result": {
            "required_mbps": need, "within_budget": need <= budget,
            "over_by_mbps": 0 if need <= budget else need - budget}}

    def check_xp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("max_level", "base_xp", "growth_pct", "kill_xp", "quest_xp")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        lv = u.int_in(d.get("max_level"), 1, 100)
        base = u.int_in(d.get("base_xp"), 1, 10 ** 9)
        growth = u.int_in(d.get("growth_pct"), 0, 1000)
        kill = u.int_in(d.get("kill_xp"), 1, 10 ** 9)
        quest = u.int_in(d.get("quest_xp"), 1, 10 ** 9)
        if None in (lv, base, growth, kill, quest):
            return u.inv(tid, "invalid_input")
        ds = []
        cs = []
        ks = []
        qs = []
        last = None
        run = 0
        ok_d = True
        ok_c = True
        ovf = False
        for level in range(1, lv + 1):
            if level == 1:
                cur = base
            else:
                cur = u.div_he(last * (100 + growth), 100)
            if last is not None and cur <= last:
                ok_d = False
            last = cur
            nxt = run + cur
            if level > 1 and nxt <= run:
                ok_c = False
            run = nxt
            if cur > 10 ** 18 or run > 10 ** 18:
                ovf = True
            ds.append(cur)
            cs.append(run)
            ks.append((run + kill - 1) // kill)
            qs.append((run + quest - 1) // quest)
        return {"task_id": tid, "status": "valid", "result": {
            "monotonic_delta": ok_d, "monotonic_cumulative": ok_c,
            "overflow": ovf, "deltas": ds, "cumulative": cs,
            "kills_to_level": ks, "quests_to_level": qs}}

    CHECK_FNS = {
        "sw-game-vendor-arbitrage-audit": check_vendor,
        "sw-game-voxel-greedy-mesh-budget": check_voxel,
        "sw-game-wang-autotile-bitmask": check_wang,
        "sw-game-world-chunk-stream-budget": check_stream,
        "sw-game-xp-curve-monotonic-qa": check_xp,
    }

    _MASKS_A = "000102030405060708090a0b0c0d0e0f13171b1f26272e2f373f4c4d4e4f5f6e6f7f898b8d8f9b9fafbfcdcfdfefff"

    _MASKS_B = "ffefdfcfcdbfaf9f9b8f8d8b897f6f6e5f4f4e4d4c3f372f2e27261f1b17130f0e0d0c0b0a09080706050403020100"

    _MASKS_C = "0708090a0b0c0d0e0f13171b1f26272e2f373f4c4d4e4f5f6e6f7f898b8d8f9b9fafbfcdcfdfefff00010203040506"
    return CHECK_FNS


def _init_b3():
    def fn_check_tiled_qa(tid, d, u):
        fields = [
            "width",
            "height",
            "layer_len",
            "gid_max",
            "tileset_firstgid",
            "tileset_lastgid",
            "spawn_count",
            "exit_count",
        ]
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        miss = []
        for f in fields:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in fields:
                return u.inv(tid, "bad_value")
        width = u.int_in(d["width"], 1, 100000)
        height = u.int_in(d["height"], 1, 100000)
        layer_len = u.int_in(d["layer_len"], 0, 10000000000)
        gid_max = u.int_in(d["gid_max"], 0, 10000000000)
        first = u.int_in(d["tileset_firstgid"], 1, 1000000000)
        last = u.int_in(d["tileset_lastgid"], 1, 1000000000)
        spawns = u.int_in(d["spawn_count"], 0, 1000000)
        exits = u.int_in(d["exit_count"], 0, 1000000)
        if (
            width is None
            or height is None
            or layer_len is None
            or gid_max is None
            or first is None
            or last is None
            or spawns is None
            or exits is None
        ):
            return u.inv(tid, "bad_value")
        if last < first:
            return u.inv(tid, "bad_value")
        tiles = width * height
        if layer_len != tiles:
            return u.inv(tid, "bad_value")
        if gid_max != 0 and not (first <= gid_max <= last):
            return u.inv(tid, "bad_value")
        if spawns < 1:
            return u.inv(tid, "bad_value")
        if exits < 1:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid,
            "status": "valid",
            "tiles": tiles,
            "gid_ok": True,
            "spawn_ok": True,
            "exit_ok": True,
        }

    def fn_check_unit_dps(tid, d, u):
        header = ("name", "dmg", "rate", "armor", "hp", "cost")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        if "army" not in d or d["army"] is None:
            return u.need(tid, ["army"])
        for k in d.keys():
            if k not in {"army", "units", "units_csv"}:
                return u.inv(tid, "bad_value")
        if u.str_id(d["army"]) is None:
            return u.inv(tid, "bad_value")
        parsed = []
        csv_val = d.get("units_csv")
        json_val = d.get("units")
        if csv_val is not None:
            if not isinstance(csv_val, str):
                return u.inv(tid, "bad_value")
            rows = u.parse_csv(csv_val, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_value")
            for row in rows:
                if not isinstance(row, (list, tuple)):
                    return u.inv(tid, "bad_value")
                if len(row) == 6 and tuple(row) == header:
                    continue
                if len(row) != 6:
                    return u.inv(tid, "bad_value")
                nm = u.str_id(row[0])
                dm = u.csv_int(row[1], 1, 1000000)
                rt = u.csv_int(row[2], 1, 1000)
                ar = u.csv_int(row[3], 0, 1000000)
                hp = u.csv_int(row[4], 1, 10000000)
                cs = u.csv_int(row[5], 1, 100000000)
                if nm is None or dm is None or rt is None or ar is None or hp is None or cs is None:
                    return u.inv(tid, "bad_value")
                parsed.append((nm, dm, rt, ar, hp, cs))
        elif json_val is not None:
            if not isinstance(json_val, list):
                return u.inv(tid, "bad_value")
            if len(json_val) > 50:
                return u.inv(tid, "bad_value")
            for item in json_val:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_value")
                if len(item) > 6:
                    return u.inv(tid, "bad_value")
                for k in item.keys():
                    if k not in header:
                        return u.inv(tid, "bad_value")
                for k in header:
                    if k not in item or item[k] is None:
                        return u.inv(tid, "bad_value")
                nm = u.str_id(item["name"])
                dm = u.int_in(item["dmg"], 1, 1000000)
                rt = u.int_in(item["rate"], 1, 1000)
                ar = u.int_in(item["armor"], 0, 1000000)
                hp = u.int_in(item["hp"], 1, 10000000)
                cs = u.int_in(item["cost"], 1, 100000000)
                if nm is None or dm is None or rt is None or ar is None or hp is None or cs is None:
                    return u.inv(tid, "bad_value")
                parsed.append((nm, dm, rt, ar, hp, cs))
        else:
            return u.need(tid, ["units"])
        if not parsed:
            return u.inv(tid, "bad_value")
        rows_out = []
        tot_dps = 0
        tot_ehp = 0
        tot_cost = 0
        best = None
        best_val = None
        for nm, dm, rt, ar, hp, cs in parsed:
            dps_x10 = dm * rt
            ehp = u.div_he(hp * (100 + ar), 100)
            shots = (ehp + dm - 1) // dm
            ttk_x10 = u.div_he(shots * 10, rt)
            eff = u.div_he(dps_x10 * 100, cs)
            rows_out.append(
                {
                    "name": nm,
                    "dps_x10": dps_x10,
                    "ehp": ehp,
                    "shots": shots,
                    "ttk_x10": ttk_x10,
                    "eff": eff,
                }
            )
            tot_dps += dps_x10
            tot_ehp += ehp
            tot_cost += cs
            if best_val is None or eff > best_val:
                best_val = eff
                best = nm
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(rows_out),
            "total_dps_x10": tot_dps,
            "total_ehp": tot_ehp,
            "total_cost": tot_cost,
            "best_unit": best,
            "rows": rows_out,
        }

    CHECK_FNS = {
        "tiled-map-integrity-qa": fn_check_tiled_qa,
        "unit-balance-dps-sheet": fn_check_unit_dps,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Quest step graph + item rewards/consumes to soft-lock & dead-end audit": "sw-game-quest-dag-softlock-qa",
  "Deferred/forward render-graph pass specs to read-write hazard & DAG QA": "sw-game-render-pass-target-dag",
  "Two deterministic replay state-hash logs (tick, crc32) to first desync": "sw-game-replay-input-desync-diff",
  "Racing/AI dynamic difficulty piecewise curve JSON to clamp & NaN proof": "sw-game-rubberband-curve-bounds",
  "Auto-save ring spec + max cloud quota MB to slot count & header check": "sw-game-save-slot-crc-rotation",
  "3D prop bounding surface area & texture dims to texel/meter consistency": "sw-game-texel-density-uniform-qa",
  "Onboarding tutorial hint rules + player state flags to precedence QA": "sw-game-tutorial-trigger-order-qa",
  "HUD widget layout rects across 16:9/21:9/16:10 to 90% TV safe-zone QA": "sw-game-tv-overscan-safezone-qa",
  "Unity Addressables build layout JSON to cross-group duplicate asset QA": "sw-game-unity-addressables-dup-qa",
  "Unreal Content asset manifest & dependency map to unfixed redirectors": "sw-game-unreal-asset-redirectors",
  "Shop buy/sell prices + crafting recipes to infinite-gold exploit audit": "sw-game-vendor-arbitrage-audit",
  "Voxel chunk dims (16/32), bit-palette & max visible chunks to RAM/verts": "sw-game-voxel-greedy-mesh-budget",
  "47-tile blob/Wang autotile tileset metadata to bitmask completeness QA": "sw-game-wang-autotile-bitmask",
  "Open-world grid chunk asset MB + max player sprint m/s to streaming MB/s": "sw-game-world-chunk-stream-budget",
  "Level 1..N XP thresholds + quest/kill XP rates to pacing & softlock QA": "sw-game-xp-curve-monotonic-qa",
  "Tiled JSON/TMX map to GID bounds, layer dims & spawn-point audit": "tiled-map-integrity-qa",
  "RTS/RPG unit stats CSV to exact DPS, EHP, TTK & cost-efficiency CSV": "unit-balance-dps-sheet"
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
