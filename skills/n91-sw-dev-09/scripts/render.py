#!/usr/bin/env python3
"""Deterministic renderer for n91-sw-dev-09."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _c_alarm(f: dict[str, Any]) -> dict[str, Any]:
    calls, d = f["calls"], f["declared_perm"]
    if not (_is_str(calls) and type(d) is bool): return _bad("sw-mob-android-exact-alarm-audit")
    cl = _list(calls)
    if cl is None: return _bad("sw-mob-android-exact-alarm-audit")
    ex = sum(1 for c in cl if "exact" in c.lower())
    return {"task_id": "sw-mob-android-exact-alarm-audit", "status": "valid", "compliant": (ex == 0) or d, "exact_calls": ex}

def _c_audio_sess(f: dict[str, Any]) -> dict[str, Any]:
    cat, duck = f["category"], f["duck_enabled"]
    if not (_is_str(cat) and type(duck) is bool): return _bad("sw-mob-audio-session-interruption")
    cl = cat.strip().lower()
    if cl not in ("playback", "record", "ambient"): return _bad("sw-mob-audio-session-interruption")
    return {"task_id": "sw-mob-audio-session-interruption", "status": "valid", "category": cl, "resume_required": cl == "playback", "duck_enabled": duck}

def _c_a11y(f: dict[str, Any]) -> dict[str, Any]:
    nodes = f["nodes"]
    if not _is_str(nodes): return _bad("sw-mob-a11y-focus-order-audit")
    rs = _rows(nodes, ":", 2)
    if rs is None: return _bad("sw-mob-a11y-focus-order-audit")
    bad_lbl = sum(1 for _, lbl in rs if lbl.lower() in ("none", "empty", "-"))
    n = len(rs)
    return {"task_id": "sw-mob-a11y-focus-order-audit", "status": "valid", "labeled_pct": ((n - bad_lbl) * 100) // n, "a11y_pass": bad_lbl == 0}

def _c_crash(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["daily_log"]
    if not _is_str(raw): return _bad("sw-mob-crash-session-vs-user-tie")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sw-mob-crash-session-vs-user-tie")
    sess = cr_s = 0
    for s_s, c_s in rs:
        sv, cv = _as_int(s_s), _as_int(c_s)
        if sv is None or cv is None or sv <= 0 or cv < 0 or cv > sv: return _bad("sw-mob-crash-session-vs-user-tie")
        sess += sv
        cr_s += cv
    return {"task_id": "sw-mob-crash-session-vs-user-tie", "status": "valid", "crash_free_bps": ((sess - cr_s) * 10000) // sess}

def _c_utm(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["params"]
    if not _is_str(raw): return _bad("sw-mob-deferred-deeplink-utm-clean")
    rs = _rows(raw, "=", 2)
    if rs is None: return _bad("sw-mob-deferred-deeplink-utm-clean")
    kept = [k for k, _ in rs if k.lower().startswith("utm_")]
    return {"task_id": "sw-mob-deferred-deeplink-utm-clean", "status": "valid", "utm_count": len(kept), "dropped_count": len(rs) - len(kept)}

def _c_attest(f: dict[str, Any]) -> dict[str, Any]:
    chal, hw = f["challenge_bytes"], f["hardware_backed"]
    if not (_is_int(chal) and chal >= 0 and type(hw) is bool): return _bad("sw-mob-app-attest-devicecheck-lint")
    return {"task_id": "sw-mob-app-attest-devicecheck-lint", "status": "valid", "strong_attest": chal >= 16 and hw}

def _c_review(f: dict[str, Any]) -> dict[str, Any]:
    days, cnt = f["days_since_last"], f["prompts_this_year"]
    if not (_is_int(days) and days >= 0 and _is_int(cnt) and cnt >= 0): return _bad("sw-mob-inapp-review-throttle-lint")
    return {"task_id": "sw-mob-inapp-review-throttle-lint", "status": "valid", "eligible": days >= 120 and cnt < 3}

def _c_compose(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["metrics"]
    if not _is_str(raw): return _bad("sw-mob-android-compose-stability")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sw-mob-android-compose-stability")
    tot = len(rs)
    unstab = sum(1 for _, st in rs if st.lower() == "unstable")
    return {"task_id": "sw-mob-android-compose-stability", "status": "valid", "stable_pct": ((tot - unstab) * 100) // tot, "recomp_risk": unstab > 0}

def _c_intent(f: dict[str, Any]) -> dict[str, Any]:
    exp, auto_v = f["exported"], f["auto_verify"]
    if not (type(exp) is bool and type(auto_v) is bool): return _bad("sw-mob-android-intent-filter-hijack")
    return {"task_id": "sw-mob-android-intent-filter-hijack", "status": "valid", "hijack_risk": exp and not auto_v}

def _c_beta(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reports"]
    if not _is_str(raw): return _bad("sw-mob-beta-feedback-device-triage")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sw-mob-beta-feedback-device-triage")
    os_set = sorted({os_n for os_n, _ in rs})
    return {"task_id": "sw-mob-beta-feedback-device-triage", "status": "valid", "report_count": len(rs), "os_clusters": len(os_set)}

def _c_wm(f: dict[str, Any]) -> dict[str, Any]:
    iv, back = f["interval_min"], f["backoff_s"]
    if not (_is_int(iv) and iv >= 0 and _is_int(back) and back >= 0): return _bad("sw-mob-android-workmanager-backoff")
    return {"task_id": "sw-mob-android-workmanager-backoff", "status": "valid", "interval_ok": iv >= 15, "backoff_ok": back >= 10}

def _c_ota(f: dict[str, Any]) -> dict[str, Any]:
    sz, sec = f["slot_kb"], f["sector_kb"]
    if not (_is_int(sz) and sz > 0 and _is_int(sec) and sec > 0): return _bad("sw-fw-ota-partition-table-qa")
    return {"task_id": "sw-fw-ota-partition-table-qa", "status": "valid", "sector_aligned": (sz % sec) == 0, "slots_count": 2}

def _c_i2s(f: dict[str, Any]) -> dict[str, Any]:
    fs, bits, ch = f["sample_hz"], f["bit_depth"], f["channels"]
    if not (_is_int(fs) and fs > 0 and _is_int(bits) and bits > 0 and _is_int(ch) and ch > 0): return _bad("sw-fw-i2s-tdm-audio-clock-calc")
    bclk = fs * bits * ch
    return {"task_id": "sw-fw-i2s-tdm-audio-clock-calc", "status": "valid", "bclk_hz": bclk, "mclk_hz": fs * 256}

def _c_kicad(f: dict[str, Any]) -> dict[str, Any]:
    bom, cpl = f["bom_refs"], f["cpl_refs"]
    if not (_is_str(bom) and _is_str(cpl)): return _bad("sw-fw-kicad-bom-cpl-jlc-format")
    bl, cl = _list(bom), _list(cpl)
    if bl is None or cl is None: return _bad("sw-fw-kicad-bom-cpl-jlc-format")
    miss = len(set(bl) - set(cl))
    return {"task_id": "sw-fw-kicad-bom-cpl-jlc-format", "status": "valid", "missing_cpl_count": miss, "assembly_ready": miss == 0}

def _c_j1939(f: dict[str, Any]) -> dict[str, Any]:
    start_b, len_b = f["start_bit"], f["bit_len"]
    if not (_is_int(start_b) and 0 <= start_b <= 63 and _is_int(len_b) and 1 <= len_b <= 64): return _bad("sw-fw-j1939-pgn-spn-lint")
    end_b = start_b + len_b - 1
    return {"task_id": "sw-fw-j1939-pgn-spn-lint", "status": "valid", "end_bit": end_b, "fits_frame": end_b <= 63}

def _c_blend(f: dict[str, Any]) -> dict[str, Any]:
    base_v, morph_v = f["base_verts"], f["morph_verts"]
    if not (_is_int(base_v) and base_v > 0 and _is_int(morph_v) and morph_v >= 0): return _bad("sw-game-blendshape-vertex-parity")
    return {"task_id": "sw-game-blendshape-vertex-parity", "status": "valid", "parity_ok": base_v == morph_v, "delta_verts": morph_v - base_v}

def _c_batch(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["meshes"]
    if not _is_str(raw): return _bad("sw-game-drawcall-batching-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("sw-game-drawcall-batching-audit")
    inst = len(rs)
    mats = len({m for _, m in rs})
    return {"task_id": "sw-game-drawcall-batching-audit", "status": "valid", "saved_calls": inst - mats, "batch_ratio": inst // mats}

def _c_coll(f: dict[str, Any]) -> dict[str, Any]:
    layers, asym = f["layer_count"], f["asymmetric_pairs"]
    if not (_is_int(layers) and layers >= 1 and _is_int(asym) and asym >= 0): return _bad("sw-game-collision-layer-matrix")
    return {"task_id": "sw-game-collision-layer-matrix", "status": "valid", "symmetric": asym == 0, "layer_count": layers}

def _c_dungeon(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["edges"]
    if not _is_str(raw): return _bad("sw-game-dungeon-room-reachability")
    rs = _rows(raw, "->", 2)
    if rs is None: return _bad("sw-game-dungeon-room-reachability")
    adj: dict[str, list[str]] = {}
    for a, b in rs:
        adj.setdefault(a, []).append(b)
    seen = {"spawn"}
    stack = ["spawn"]
    while stack:
        cur = stack.pop()
        for nxt in adj.get(cur, []):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return {"task_id": "sw-game-dungeon-room-reachability", "status": "valid", "boss_reachable": "boss" in seen, "reachable_count": len(seen)}

def _c_bus(f: dict[str, Any]) -> dict[str, Any]:
    raw, lim = f["routes"], f["has_limiter"]
    if not (_is_str(raw) and type(lim) is bool): return _bad("sw-game-audio-bus-dag-limiter")
    rs = _rows(raw, "->", 2)
    if rs is None: return _bad("sw-game-audio-bus-dag-limiter")
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in rs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    cyc = False
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack and not cyc:
            node, idx = stack[-1]
            nbrs = adj.get(node, [])
            if idx < len(nbrs):
                stack[-1] = (node, idx + 1)
                nxt = nbrs[idx]
                st = color.get(nxt, 0)
                if st == 1:
                    cyc = True
                    break
                if st == 0:
                    color[nxt] = 1
                    stack.append((nxt, 0))
            else:
                color[node] = 2
                stack.pop()
        if cyc:
            break
    return {"task_id": "sw-game-audio-bus-dag-limiter", "status": "valid", "dag_safe": lim and not cyc}

SPECS = {
    "sw-mob-android-exact-alarm-audit": (("calls", "declared_perm"), _c_alarm),
    "sw-mob-audio-session-interruption": (("category", "duck_enabled"), _c_audio_sess),
    "sw-mob-a11y-focus-order-audit": (("nodes",), _c_a11y),
    "sw-mob-crash-session-vs-user-tie": (("daily_log",), _c_crash),
    "sw-mob-deferred-deeplink-utm-clean": (("params",), _c_utm),
    "sw-mob-app-attest-devicecheck-lint": (("challenge_bytes", "hardware_backed"), _c_attest),
    "sw-mob-inapp-review-throttle-lint": (("days_since_last", "prompts_this_year"), _c_review),
    "sw-mob-android-compose-stability": (("metrics",), _c_compose),
    "sw-mob-android-intent-filter-hijack": (("auto_verify", "exported"), _c_intent),
    "sw-mob-beta-feedback-device-triage": (("reports",), _c_beta),
    "sw-mob-android-workmanager-backoff": (("backoff_s", "interval_min"), _c_wm),
    "sw-fw-ota-partition-table-qa": (("sector_kb", "slot_kb"), _c_ota),
    "sw-fw-i2s-tdm-audio-clock-calc": (("bit_depth", "channels", "sample_hz"), _c_i2s),
    "sw-fw-kicad-bom-cpl-jlc-format": (("bom_refs", "cpl_refs"), _c_kicad),
    "sw-fw-j1939-pgn-spn-lint": (("bit_len", "start_bit"), _c_j1939),
    "sw-game-blendshape-vertex-parity": (("base_verts", "morph_verts"), _c_blend),
    "sw-game-drawcall-batching-audit": (("meshes",), _c_batch),
    "sw-game-collision-layer-matrix": (("asymmetric_pairs", "layer_count"), _c_coll),
    "sw-game-dungeon-room-reachability": (("edges",), _c_dungeon),
    "sw-game-audio-bus-dag-limiter": (("has_limiter", "routes"), _c_bus),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
