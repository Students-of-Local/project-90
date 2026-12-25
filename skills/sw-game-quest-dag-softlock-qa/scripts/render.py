#!/usr/bin/env python3
"""Deterministic renderer for sw-game-quest-dag-softlock-qa."""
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
    def fn_render_quest(tid, d, u):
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
        for q in qs:
            if not isinstance(q, dict):
                return u.inv(tid, "BAD_TYPE")
            qid = u.str_id(q.get("id"), 40)
            if qid is None:
                return u.inv(tid, "BAD_TYPE")
            if qid in req:
                return u.inv(tid, "DUP_ID")
            rr = q.get("req", [])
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
            tf = q.get("terminal", False)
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
        done = set()
        while True:
            grew = False
            for qid in ids:
                if qid not in done and all(r in done for r in req[qid]):
                    done.add(qid)
                    grew = True
            if not grew:
                break
        if len(done) != len(ids):
            return u.inv(tid, "CYCLE")
        reach = set()
        stack = []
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

    def fn_render_render(tid, d, u):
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
        for p in ps:
            if not isinstance(p, dict):
                return u.inv(tid, "BAD_TYPE")
            pid = u.str_id(p.get("id"), 40)
            if pid is None:
                return u.inv(tid, "BAD_TYPE")
            if pid in pmap:
                return u.inv(tid, "DUP_ID")
            ms = u.int_in(p.get("msaa"), -10 ** 9, 10 ** 9)
            if ms is None:
                return u.inv(tid, "BAD_TYPE")
            if ms not in (1, 2, 4, 8):
                return u.inv(tid, "BAD_VALUE")
            rd, wr = p.get("reads", []), p.get("writes", [])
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
        adj = {pid: set() for pid in order}
        indeg = {pid: 0 for pid in order}
        for pid in order:
            for r in pmap[pid][0]:
                for src in writers.get(r, []):
                    if pid not in adj[src]:
                        adj[src].add(pid)
                        indeg[pid] += 1
        queue = [pid for pid in order if indeg[pid] == 0]
        removed = 0
        while queue:
            x = queue.pop()
            removed += 1
            for y in adj[x]:
                indeg[y] -= 1
                if indeg[y] == 0:
                    queue.append(y)
        if removed != len(order):
            return u.inv(tid, "CYCLE")
        unused = sorted([k for k in smp if k not in used])
        return {"task_id": tid, "status": "valid", "pass_count": len(order), "target_count": len(smp), "unused": unused}

    def fn_render_replay(tid, d, u):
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
        logs = []
        for log in (a, b):
            rows, prev = [], -1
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
                if t <= prev:
                    return u.inv(tid, "TICK_ORDER")
                prev = t
                sub = e.get("sub", "unknown")
                if not isinstance(sub, str):
                    return u.inv(tid, "BAD_TYPE")
                sid = u.str_id(sub, 40)
                if sid is None:
                    return u.inv(tid, "BAD_TYPE")
                rows.append((t, c, sid))
            logs.append(rows)
        a1, b1 = logs
        i, j, match, ft, sub = 0, 0, True, None, None
        while i < len(a1) or j < len(b1):
            if i < len(a1) and j < len(b1):
                ta, ca, sa = a1[i]
                tb, cb, sb = b1[j]
                if ta == tb:
                    if ca != cb:
                        match, ft, sub = False, ta, sa if sa != "unknown" else sb
                        break
                    i += 1
                    j += 1
                elif ta < tb:
                    match, ft, sub = False, ta, sa
                    break
                else:
                    match, ft, sub = False, tb, sb
                    break
            elif i < len(a1):
                ta, ca, sa = a1[i]
                match, ft, sub = False, ta, sa
                break
            else:
                tb, cb, sb = b1[j]
                match, ft, sub = False, tb, sb
                break
        return {"task_id": tid, "status": "valid", "match": match, "first_tick": ft, "subsystem": sub}

    def fn_render_curve(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if d.get("segs") is None:
            return u.need(tid, ["segs"])
        segs = d["segs"]
        if not isinstance(segs, list):
            return u.inv(tid, "BAD_TYPE")
        if not 1 <= len(segs) <= 200:
            return u.inv(tid, "BAD_VALUE")
        rows = []
        for s in segs:
            if not isinstance(s, dict):
                return u.inv(tid, "BAD_TYPE")
            x0 = u.int_in(s.get("x0"), -10 ** 9, 10 ** 9)
            x1 = u.int_in(s.get("x1"), -10 ** 9, 10 ** 9)
            y0 = u.int_in(s.get("y0"), -10 ** 9, 10 ** 9)
            y1 = u.int_in(s.get("y1"), -10 ** 9, 10 ** 9)
            if x0 is None or x1 is None or y0 is None or y1 is None:
                return u.inv(tid, "BAD_TYPE")
            if not (-100 <= x0 <= 100) or not (-100 <= x1 <= 100) or not (0 <= y0 <= 3000) or not (0 <= y1 <= 3000):
                return u.inv(tid, "BAD_VALUE")
            if x0 >= x1:
                return u.inv(tid, "BAD_VALUE")
            rows.append((x0, x1, y0, y1))
        if rows[0][0] != -100 or rows[-1][1] != 100:
            return u.inv(tid, "BAD_RANGE")
        for i in range(1, len(rows)):
            if rows[i][0] != rows[i - 1][1]:
                return u.inv(tid, "BAD_GAP")
            if rows[i][2] != rows[i - 1][3]:
                return u.inv(tid, "BAD_C0")
        return {"task_id": tid, "status": "valid", "segments": len(rows), "y_at_min": rows[0][2], "y_at_max": rows[-1][3], "clamped": True, "c0": True}

    def fn_render_save(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        fs = ("slots", "max_save_kb", "quota_mb", "header_magic", "crc32", "atomic_mode")
        miss = [f for f in fs if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for f, lo, hi in (("slots", 1, 64), ("max_save_kb", 1, 1000000), ("quota_mb", 1, 1000000)):
            v = u.int_in(d.get(f), -10 ** 12, 10 ** 12)
            if v is None:
                return u.inv(tid, "BAD_TYPE")
            if v < lo or v > hi:
                return u.inv(tid, "BAD_VALUE")
            vals[f] = v
        magic = u.str_id(d.get("header_magic"), 8)
        if magic is None:
            return u.inv(tid, "BAD_TYPE")
        for ch in magic:
            if ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                return u.inv(tid, "BAD_MAGIC")
        if len(magic) == 0:
            return u.inv(tid, "BAD_MAGIC")
        crc = d.get("crc32")
        if not isinstance(crc, bool):
            return u.inv(tid, "BAD_TYPE")
        if not crc:
            return u.inv(tid, "CRC_REQUIRED")
        mode = d.get("atomic_mode")
        if not isinstance(mode, str):
            return u.inv(tid, "BAD_TYPE")
        if mode != "temp_rename":
            return u.inv(tid, "ATOMIC_MODE")
        total = vals["slots"] * vals["max_save_kb"]
        quota = vals["quota_mb"] * 1024
        if total > quota:
            return u.inv(tid, "QUOTA_EXCEEDED")
        return {"task_id": tid, "status": "valid", "slots": vals["slots"], "total_kb": total, "quota_kb": quota, "headroom_kb": quota - total, "atomic_ok": True, "crc_ok": True}

    RENDER_FNS = {
        "sw-game-quest-dag-softlock-qa": fn_render_quest,
        "sw-game-render-pass-target-dag": fn_render_render,
        "sw-game-replay-input-desync-diff": fn_render_replay,
        "sw-game-rubberband-curve-bounds": fn_render_curve,
        "sw-game-save-slot-crc-rotation": fn_render_save,
    }
    return RENDER_FNS


def _init_b1():
    def fn_texel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"target_px_per_m", "meshes"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in ("target_px_per_m", "meshes") if k not in d]
        if missing:
            return u.need(tid, missing)
        target = u.int_in(d.get("target_px_per_m"), 1, 100000)
        if target is None:
            return u.inv(tid, "bad_input")
        meshes = d.get("meshes")
        if not isinstance(meshes, list) or len(meshes) > 200:
            return u.inv(tid, "bad_input")
        over = blur = good = 0
        seen = set()
        for m in meshes:
            if not isinstance(m, dict) or set(m.keys()) != {"id", "area_m2", "texels"}:
                return u.inv(tid, "bad_input")
            mid = u.str_id(m.get("id"), 80)
            area = u.int_in(m.get("area_m2"), 1, 10 ** 9)
            tex = u.int_in(m.get("texels"), 1, 10 ** 15)
            if mid is None or area is None or tex is None or mid in seen:
                return u.inv(tid, "bad_input")
            seen.add(mid)
            if tex > 4 * target * target * area:
                over += 1
            elif tex * 4 < target * target * area:
                blur += 1
            else:
                good += 1
        return {"task_id": tid, "status": "valid", "over_detailed": over,
                "blurry": blur, "ok": good, "total": len(meshes)}

    def fn_tutorial(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"player_flags", "hints"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in ("player_flags", "hints") if k not in d]
        if missing:
            return u.need(tid, missing)
        flags_raw = d.get("player_flags")
        if not isinstance(flags_raw, list) or len(flags_raw) > 200:
            return u.inv(tid, "bad_input")
        flags = set()
        for f in flags_raw:
            fid = u.str_id(f, 80)
            if fid is None:
                return u.inv(tid, "bad_input")
            flags.add(fid)
        hints = d.get("hints")
        if not isinstance(hints, list) or len(hints) > 200:
            return u.inv(tid, "bad_input")
        rows = []
        seen = set()
        prios = set()
        for h in hints:
            if not isinstance(h, dict) or set(h.keys()) != {"id", "flag", "priority", "modal"}:
                return u.inv(tid, "bad_input")
            hid = u.str_id(h.get("id"), 80)
            hflag = u.str_id(h.get("flag"), 80)
            pri = u.int_in(h.get("priority"), 0, 100000)
            modal = h.get("modal")
            if hid is None or hflag is None or pri is None or type(modal) is not bool:
                return u.inv(tid, "bad_input")
            if hid in seen:
                return u.inv(tid, "bad_input")
            seen.add(hid)
            prios.add(pri)
            rows.append((hflag, pri, modal))
        active = 0
        modal_active = 0
        active_prios = []
        for hflag, pri, modal in rows:
            if hflag in flags:
                active += 1
                active_prios.append(pri)
                if modal:
                    modal_active += 1
        return {"task_id": tid, "status": "valid", "active": active,
                "modal_conflict": modal_active > 1,
                "priority_duplicate": len(prios) != len(rows),
                "winner_priority": min(active_prios) if active_prios else -1}

    def fn_tv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"width", "height", "widgets"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in ("width", "height", "widgets") if k not in d]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d.get("width"), 320, 100000)
        h = u.int_in(d.get("height"), 240, 100000)
        if w is None or h is None:
            return u.inv(tid, "bad_input")
        widgets = d.get("widgets")
        if not isinstance(widgets, list) or len(widgets) > 500:
            return u.inv(tid, "bad_input")
        seen = set()
        action = title = 0
        for g in widgets:
            if not isinstance(g, dict) or set(g.keys()) != {"id", "x", "y", "w", "h"}:
                return u.inv(tid, "bad_input")
            gid = u.str_id(g.get("id"), 80)
            x = u.int_in(g.get("x"), 0, 100000)
            y = u.int_in(g.get("y"), 0, 100000)
            gw = u.int_in(g.get("w"), 1, 100000)
            gh = u.int_in(g.get("h"), 1, 100000)
            if None in (gid, x, y, gw, gh) or gid in seen:
                return u.inv(tid, "bad_input")
            seen.add(gid)
            if (x * 100 < w * 5 or (x + gw) * 100 > w * 95 or
                    y * 100 < h * 5 or (y + gh) * 100 > h * 95):
                action += 1
            if (x * 200 < w * 15 or (x + gw) * 200 > w * 185 or
                    y * 200 < h * 15 or (y + gh) * 200 > h * 185):
                title += 1
        return {"task_id": tid, "status": "valid", "action_violations": action,
                "title_violations": title, "total": len(widgets)}

    def fn_addr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"records"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in ("records",) if k not in d]
        if missing:
            return u.need(tid, missing)
        records = d.get("records")
        if not isinstance(records, list) or len(records) > 500:
            return u.inv(tid, "bad_input")
        stats = {}
        for r in records:
            if not isinstance(r, dict) or set(r.keys()) != {"asset", "bundle", "bytes"}:
                return u.inv(tid, "bad_input")
            asset = u.str_id(r.get("asset"), 80)
            bundle = u.str_id(r.get("bundle"), 80)
            size = u.int_in(r.get("bytes"), 1, 10 ** 15)
            if asset is None or bundle is None or size is None:
                return u.inv(tid, "bad_input")
            entry = stats.get(asset)
            if entry is None:
                entry = [set(), 0, 0]
                stats[asset] = entry
            entry[0].add(bundle)
            entry[1] += size
            if size > entry[2]:
                entry[2] = size
        dups = 0
        extra = 0
        for bundles, total, largest in stats.values():
            if len(bundles) > 1:
                dups += 1
                extra += total - largest
        return {"task_id": tid, "status": "valid", "duplicate_assets": dups,
                "extra_bytes": extra, "total_records": len(records)}

    def fn_unreal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"assets"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in ("assets",) if k not in d]
        if missing:
            return u.need(tid, missing)
        assets = d.get("assets")
        if not isinstance(assets, list) or len(assets) > 200:
            return u.inv(tid, "bad_input")
        ids = []
        seen = set()
        deps = {}
        stubs = missing_chunk = 0
        for a in assets:
            if not isinstance(a, dict) or set(a.keys()) != {"id", "redirector", "dep", "chunk"}:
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
            dep = ""
            if dep_raw != "":
                dep = u.str_id(dep_raw, 80)
                if dep is None:
                    return u.inv(tid, "bad_input")
            chunk = ""
            if chunk_raw != "":
                chunk = u.str_id(chunk_raw, 80)
                if chunk is None:
                    return u.inv(tid, "bad_input")
            ids.append(aid)
            deps[aid] = dep if dep != "" else None
            if red:
                stubs += 1
            if chunk == "":
                missing_chunk += 1
        cycles = 0
        for start in ids:
            cur = start
            local = set()
            while cur is not None and cur in deps and cur not in local:
                local.add(cur)
                cur = deps[cur]
            if cur == start:
                cycles += 1
        return {"task_id": tid, "status": "valid", "stubs": stubs,
                "cycles": cycles, "missing_chunk": missing_chunk, "total": len(ids)}

    RENDER_FNS = {
        "sw-game-texel-density-uniform-qa": fn_texel,
        "sw-game-tutorial-trigger-order-qa": fn_tutorial,
        "sw-game-tv-overscan-safezone-qa": fn_tv,
        "sw-game-unity-addressables-dup-qa": fn_addr,
        "sw-game-unreal-asset-redirectors": fn_unreal,
    }
    return RENDER_FNS


def _init_b2():
    def render_vendor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("goods", "recipes")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        goods = d.get("goods")
        recipes = d.get("recipes")
        if not isinstance(goods, list) or not isinstance(recipes, list):
            return u.inv(tid, "invalid_input")
        if len(goods) > 64 or len(recipes) > 64 or not goods:
            return u.inv(tid, "invalid_input")
        prices = {}
        for g in goods:
            if not isinstance(g, dict):
                return u.inv(tid, "invalid_input")
            gid = u.str_id(g.get("id"))
            buy = u.int_in(g.get("buy"), 0, 10 ** 9)
            sell = u.int_in(g.get("sell"), 0, 10 ** 9)
            if gid is None or buy is None or sell is None or gid in prices:
                return u.inv(tid, "invalid_input")
            prices[gid] = (buy, sell)
        edges = []
        direct = False
        for gid in prices:
            buy, sell = prices[gid]
            if buy < sell:
                direct = True
                edges.append((gid, gid, buy - sell))
        craft = False
        for r in recipes:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            a = u.str_id(r.get("from"))
            b = u.str_id(r.get("to"))
            iq = u.int_in(r.get("in_qty"), 1, 10 ** 6)
            oq = u.int_in(r.get("out_qty"), 1, 10 ** 6)
            if a is None or b is None or iq is None or oq is None or a not in prices or b not in prices:
                return u.inv(tid, "invalid_input")
            cost = prices[a][0] * iq
            rev = prices[b][1] * oq
            edges.append((a, b, cost - rev))
            if rev > cost:
                craft = True
        names = list(prices.keys())
        dist = {n: 0 for n in names}
        neg = False
        for i in range(len(names)):
            changed = False
            for a, b, w in edges:
                if dist[a] + w < dist[b]:
                    dist[b] = dist[a] + w
                    changed = True
            if not changed:
                break
            if i == len(names) - 1:
                neg = True
        return {"task_id": tid, "status": "valid", "result": {
            "infinite_gold": neg, "direct_arbitrage": direct,
            "craft_profit": craft, "exploit": bool(neg or direct or craft)}}

    def render_voxel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("chunk_dim", "palette_size", "view_distance", "chunk_height", "vertex_bytes")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        dim = u.int_in(d.get("chunk_dim"), 16, 32)
        pal = u.int_in(d.get("palette_size"), 2, 4096)
        vd = u.int_in(d.get("view_distance"), 1, 32)
        ch = u.int_in(d.get("chunk_height"), 1, 64)
        vb = u.int_in(d.get("vertex_bytes"), 4, 64)
        if dim is None or dim not in (16, 32) or pal is None or vd is None or ch is None or vb is None:
            return u.inv(tid, "invalid_input")
        bits = (pal - 1).bit_length()
        voxels = dim * dim * dim
        pal_bytes = (voxels * bits + 7) // 8
        solid = (voxels + 1) // 2
        faces = solid * 6
        verts = faces * 4
        mesh_bytes = verts * vb
        active = (2 * vd + 1) * (2 * vd + 1) * ch
        return {"task_id": tid, "status": "valid", "result": {
            "palette_bits": bits, "palette_bytes_per_chunk": pal_bytes,
            "worst_faces": faces, "worst_vertices": verts,
            "mesh_bytes_per_chunk": mesh_bytes, "active_chunks": active,
            "active_mesh_bytes": active * mesh_bytes}}

    def render_wang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("masks_hex", "tileset_size")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        hx = d.get("masks_hex")
        ts = u.int_in(d.get("tileset_size"), 1, 4096)
        if ts is None or not isinstance(hx, str) or len(hx) < 2 or len(hx) > 512 or len(hx) % 2 != 0:
            return u.inv(tid, "invalid_input")
        for c in hx:
            if c not in "0123456789abcdefABCDEF":
                return u.inv(tid, "invalid_input")

        def canon(m):
            n = (m >> 0) & 1
            e = (m >> 1) & 1
            s = (m >> 2) & 1
            w = (m >> 3) & 1
            ne = (m >> 4) & 1
            se = (m >> 5) & 1
            sw = (m >> 6) & 1
            nw = (m >> 7) & 1
            if not (n and e):
                ne = 0
            if not (s and e):
                se = 0
            if not (s and w):
                sw = 0
            if not (n and w):
                nw = 0
            return n | (e << 1) | (s << 2) | (w << 3) | (ne << 4) | (se << 5) | (sw << 6) | (nw << 7)

        allc = set(canon(m) for m in range(256))
        vals = [int(hx[i:i + 2], 16) for i in range(0, len(hx), 2)]
        seen = set()
        covered = set()
        dup = False
        bad = 0
        for v in vals:
            if v in seen:
                dup = True
            seen.add(v)
            if canon(v) != v:
                bad += 1
            else:
                covered.add(v)
        oob = len(vals) > ts
        miss = len(allc) - len(covered)
        complete = (not dup) and (not oob) and bad == 0 and len(vals) == 47 and len(covered) == 47
        return {"task_id": tid, "status": "valid", "result": {
            "tile_count": len(vals), "canonical_count": len(allc),
            "covered_count": len(covered), "duplicate_masks": dup,
            "invalid_masks": bad, "out_of_bounds": oob,
            "missing_count": miss, "complete": complete}}

    def render_stream(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("chunk_edge_m", "chunk_mb", "sprint_cm_s", "budget_mbps")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        edge = u.int_in(d.get("chunk_edge_m"), 1, 10000)
        cmb = u.int_in(d.get("chunk_mb"), 1, 10000)
        speed = u.int_in(d.get("sprint_cm_s"), 1, 1000000)
        budget = u.int_in(d.get("budget_mbps"), 1, 1000000)
        if edge is None or cmb is None or speed is None or budget is None:
            return u.inv(tid, "invalid_input")
        req_mbps = u.div_he(speed * cmb * 2, edge * 100)
        return {"task_id": tid, "status": "valid", "result": {
            "required_mbps": req_mbps, "within_budget": req_mbps <= budget,
            "over_by_mbps": max(0, req_mbps - budget)}}

    def render_xp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("max_level", "base_xp", "growth_pct", "kill_xp", "quest_xp")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        lv = u.int_in(d.get("max_level"), 1, 100)
        base = u.int_in(d.get("base_xp"), 1, 10 ** 9)
        growth = u.int_in(d.get("growth_pct"), 0, 1000)
        kill = u.int_in(d.get("kill_xp"), 1, 10 ** 9)
        quest = u.int_in(d.get("quest_xp"), 1, 10 ** 9)
        if None in (lv, base, growth, kill, quest):
            return u.inv(tid, "invalid_input")
        deltas = []
        cum = []
        kills = []
        quests = []
        prev_d = None
        total = 0
        mono_d = True
        mono_c = True
        overflow = False
        for n in range(1, lv + 1):
            if n == 1:
                delta = base
            else:
                delta = u.div_he(prev_d * (100 + growth), 100)
            if prev_d is not None and delta <= prev_d:
                mono_d = False
            prev_d = delta
            new_total = total + delta
            if n > 1 and new_total <= total:
                mono_c = False
            total = new_total
            if delta > 10 ** 18 or total > 10 ** 18:
                overflow = True
            deltas.append(delta)
            cum.append(total)
            kills.append((total + kill - 1) // kill)
            quests.append((total + quest - 1) // quest)
        return {"task_id": tid, "status": "valid", "result": {
            "monotonic_delta": mono_d, "monotonic_cumulative": mono_c,
            "overflow": overflow, "deltas": deltas, "cumulative": cum,
            "kills_to_level": kills, "quests_to_level": quests}}

    RENDER_FNS = {
        "sw-game-vendor-arbitrage-audit": render_vendor,
        "sw-game-voxel-greedy-mesh-budget": render_voxel,
        "sw-game-wang-autotile-bitmask": render_wang,
        "sw-game-world-chunk-stream-budget": render_stream,
        "sw-game-xp-curve-monotonic-qa": render_xp,
    }

    _MASKS_A = "000102030405060708090a0b0c0d0e0f13171b1f26272e2f373f4c4d4e4f5f6e6f7f898b8d8f9b9fafbfcdcfdfefff"

    _MASKS_B = "ffefdfcfcdbfaf9f9b8f8d8b897f6f6e5f4f4e4d4c3f372f2e27261f1b17130f0e0d0c0b0a09080706050403020100"

    _MASKS_C = "0708090a0b0c0d0e0f13171b1f26272e2f373f4c4d4e4f5f6e6f7f898b8d8f9b9fafbfcdcfdfefff00010203040506"
    return RENDER_FNS


def _init_b3():
    def fn_render_tiled_qa(tid, d, u):
        req = (
            "width",
            "height",
            "layer_len",
            "gid_max",
            "tileset_firstgid",
            "tileset_lastgid",
            "spawn_count",
            "exit_count",
        )
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        allowed = {
            "width",
            "height",
            "layer_len",
            "gid_max",
            "tileset_firstgid",
            "tileset_lastgid",
            "spawn_count",
            "exit_count",
        }
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_value")
        w = u.int_in(d["width"], 1, 100000)
        h = u.int_in(d["height"], 1, 100000)
        ll = u.int_in(d["layer_len"], 0, 10000000000)
        gm = u.int_in(d["gid_max"], 0, 10000000000)
        fg = u.int_in(d["tileset_firstgid"], 1, 1000000000)
        lg = u.int_in(d["tileset_lastgid"], 1, 1000000000)
        sc = u.int_in(d["spawn_count"], 0, 1000000)
        ec = u.int_in(d["exit_count"], 0, 1000000)
        if None in (w, h, ll, gm, fg, lg, sc, ec):
            return u.inv(tid, "bad_value")
        if lg < fg:
            return u.inv(tid, "bad_value")
        if ll != w * h:
            return u.inv(tid, "bad_value")
        if gm != 0 and (gm < fg or gm > lg):
            return u.inv(tid, "bad_value")
        if sc < 1 or ec < 1:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid,
            "status": "valid",
            "tiles": w * h,
            "gid_ok": True,
            "spawn_ok": True,
            "exit_ok": True,
        }

    def fn_render_unit_dps(tid, d, u):
        header = ("name", "dmg", "rate", "armor", "hp", "cost")
        unit_keys = ("name", "dmg", "rate", "armor", "hp", "cost")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        if "army" not in d or d["army"] is None:
            return u.need(tid, ["army"])
        allowed = {"army", "units", "units_csv"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_value")
        if u.str_id(d["army"]) is None:
            return u.inv(tid, "bad_value")
        parsed = []
        if "units_csv" in d and d["units_csv"] is not None:
            raw = d["units_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            rows = u.parse_csv(raw, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_value")
            for row in rows:
                if not isinstance(row, (list, tuple)):
                    return u.inv(tid, "bad_value")
                if len(row) == len(header) and tuple(row) == header:
                    continue
                if len(row) != len(header):
                    return u.inv(tid, "bad_value")
                name = u.str_id(row[0])
                dmg = u.csv_int(row[1], 1, 1000000)
                rate = u.csv_int(row[2], 1, 1000)
                armor = u.csv_int(row[3], 0, 1000000)
                hp = u.csv_int(row[4], 1, 10000000)
                cost = u.csv_int(row[5], 1, 100000000)
                if name is None or None in (dmg, rate, armor, hp, cost):
                    return u.inv(tid, "bad_value")
                parsed.append((name, dmg, rate, armor, hp, cost))
        elif "units" in d and d["units"] is not None:
            arr = d["units"]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_value")
            if len(arr) > 50:
                return u.inv(tid, "bad_value")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_value")
                for k in item:
                    if k not in unit_keys:
                        return u.inv(tid, "bad_value")
                for k in unit_keys:
                    if k not in item or item[k] is None:
                        return u.inv(tid, "bad_value")
                name = u.str_id(item["name"])
                dmg = u.int_in(item["dmg"], 1, 1000000)
                rate = u.int_in(item["rate"], 1, 1000)
                armor = u.int_in(item["armor"], 0, 1000000)
                hp = u.int_in(item["hp"], 1, 10000000)
                cost = u.int_in(item["cost"], 1, 100000000)
                if name is None or None in (dmg, rate, armor, hp, cost):
                    return u.inv(tid, "bad_value")
                parsed.append((name, dmg, rate, armor, hp, cost))
        else:
            return u.need(tid, ["units"])
        if not parsed:
            return u.inv(tid, "bad_value")
        out_rows = []
        total_dps_x10 = 0
        total_ehp = 0
        total_cost = 0
        best_name = None
        best_eff = None
        for name, dmg, rate, armor, hp, cost in parsed:
            dps_x10 = dmg * rate
            ehp = u.div_he(hp * (100 + armor), 100)
            shots = (ehp + dmg - 1) // dmg
            ttk_x10 = u.div_he(shots * 10, rate)
            eff = u.div_he(dps_x10 * 100, cost)
            out_rows.append(
                {
                    "name": name,
                    "dps_x10": dps_x10,
                    "ehp": ehp,
                    "shots": shots,
                    "ttk_x10": ttk_x10,
                    "eff": eff,
                }
            )
            total_dps_x10 += dps_x10
            total_ehp += ehp
            total_cost += cost
            if best_eff is None or eff > best_eff:
                best_eff = eff
                best_name = name
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(out_rows),
            "total_dps_x10": total_dps_x10,
            "total_ehp": total_ehp,
            "total_cost": total_cost,
            "best_unit": best_name,
            "rows": out_rows,
        }

    RENDER_FNS = {
        "tiled-map-integrity-qa": fn_render_tiled_qa,
        "unit-balance-dps-sheet": fn_render_unit_dps,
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
