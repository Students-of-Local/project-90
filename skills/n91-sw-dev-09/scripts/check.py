#!/usr/bin/env python3
"""Independent checker for n91-sw-dev-09."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'android alarmmanager / workmanager calls vs manifest to exact-alarm audit': 'sw-mob-android-exact-alarm-audit', 'mobile audio playback state spec to audiosession/audiofocus test matrix': 'sw-mob-audio-session-interruption', 'mobile screen ui hierarchy json to voiceover/talkback focus-order qa': 'sw-mob-a11y-focus-order-audit', 'daily mobile crash telemetry csv to crash-free session vs user % rollup': 'sw-mob-crash-session-vs-user-tie', 'deferred deep-link install referrer payloads to sanitized routing json': 'sw-mob-deferred-deeplink-utm-clean', 'ios app attest / android play integrity config to challenge & key qa': 'sw-mob-app-attest-devicecheck-lint', 'skstorereviewcontroller / play review trigger spec to cooldown audit': 'sw-mob-inapp-review-throttle-lint', 'jetpack compose compiler metrics csv to unstable-param recomposition audit': 'sw-mob-android-compose-stability', 'androidmanifest intent-filters to explicit autoverify & hijacking audit': 'sw-mob-android-intent-filter-hijack', 'testflight / play beta user feedback csv to os/device cluster & bug queue': 'sw-mob-beta-feedback-device-triage', 'android workmanager periodic/one-time specs to constraint & backoff qa': 'sw-mob-android-workmanager-backoff', 'esp-idf partitions.csv / mcuboot layout to erase-sector & a/b ota qa': 'sw-fw-ota-partition-table-qa', 'audio sample rate, bit depth, tdm channels & pll mhz to bclk/mclk': 'sw-fw-i2s-tdm-audio-clock-calc', 'raw bom + cpl files to jlcpcb/pcbway assembly csv column & unit lint': 'sw-fw-kicad-bom-cpl-jlc-format', 'heavy-duty sae j1939 pgn/spn csv specs to bit-slot, scale & range qa': 'sw-fw-j1939-pgn-spn-lint', '3d mesh morph-target/blendshape metadata to vertex count & name audit': 'sw-game-blendshape-vertex-parity', 'scene renderable instances json to gpu instancing & batch break audit': 'sw-game-drawcall-batching-audit', 'engine physics layer names & pairs to symmetric collision bitmask table': 'sw-game-collision-layer-matrix', 'procedural level graph + door socket tags to spawn-to-boss connectivity': 'sw-game-dungeon-room-reachability', 'fmod/wwise/godot audio bus routing json to cycle, limiter & cap qa': 'sw-game-audio-bus-dag-limiter'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _v_alarm(f: dict[str, Any]) -> dict[str, Any]:
    calls, d = f["calls"], f["declared_perm"]
    if not bool(_ok_s(calls) and type(d) is bool): return _err("sw-mob-android-exact-alarm-audit")
    cl = _items(calls)
    if cl is None: return _err("sw-mob-android-exact-alarm-audit")
    ex = sum(1 for c in cl if "exact" in c.lower())
    return {"task_id": "sw-mob-android-exact-alarm-audit", "status": "valid", "compliant": (ex == 0) or d, "exact_calls": ex}

def _v_audio_sess(f: dict[str, Any]) -> dict[str, Any]:
    cat, duck = f["category"], f["duck_enabled"]
    if not bool(_ok_s(cat) and type(duck) is bool): return _err("sw-mob-audio-session-interruption")
    cl = cat.strip().lower()
    if cl not in ("playback", "record", "ambient"): return _err("sw-mob-audio-session-interruption")
    return {"task_id": "sw-mob-audio-session-interruption", "status": "valid", "category": cl, "resume_required": cl == "playback", "duck_enabled": duck}

def _v_a11y(f: dict[str, Any]) -> dict[str, Any]:
    nodes = f["nodes"]
    if not _ok_s(nodes): return _err("sw-mob-a11y-focus-order-audit")
    rs = _tbl(nodes, ":", 2)
    if rs is None: return _err("sw-mob-a11y-focus-order-audit")
    bad_lbl = sum(1 for _, lbl in rs if lbl.lower() in ("none", "empty", "-"))
    n = len(rs)
    return {"task_id": "sw-mob-a11y-focus-order-audit", "status": "valid", "labeled_pct": ((n - bad_lbl) * 100) // n, "a11y_pass": bad_lbl == 0}

def _v_crash(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["daily_log"]
    if not _ok_s(raw): return _err("sw-mob-crash-session-vs-user-tie")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sw-mob-crash-session-vs-user-tie")
    sess = cr_s = 0
    for s_s, c_s in rs:
        sv, cv = _to_int(s_s), _to_int(c_s)
        if sv is None or cv is None or sv <= 0 or cv < 0 or cv > sv: return _err("sw-mob-crash-session-vs-user-tie")
        sess += sv
        cr_s += cv
    return {"task_id": "sw-mob-crash-session-vs-user-tie", "status": "valid", "crash_free_bps": ((sess - cr_s) * 10000) // sess}

def _v_utm(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["params"]
    if not _ok_s(raw): return _err("sw-mob-deferred-deeplink-utm-clean")
    rs = _tbl(raw, "=", 2)
    if rs is None: return _err("sw-mob-deferred-deeplink-utm-clean")
    kept = [k for k, _ in rs if k.lower().startswith("utm_")]
    return {"task_id": "sw-mob-deferred-deeplink-utm-clean", "status": "valid", "utm_count": len(kept), "dropped_count": len(rs) - len(kept)}

def _v_attest(f: dict[str, Any]) -> dict[str, Any]:
    chal, hw = f["challenge_bytes"], f["hardware_backed"]
    if not bool(_ok_i(chal) and chal >= 0 and type(hw) is bool): return _err("sw-mob-app-attest-devicecheck-lint")
    return {"task_id": "sw-mob-app-attest-devicecheck-lint", "status": "valid", "strong_attest": chal >= 16 and hw}

def _v_review(f: dict[str, Any]) -> dict[str, Any]:
    days, cnt = f["days_since_last"], f["prompts_this_year"]
    if not bool(_ok_i(days) and days >= 0 and _ok_i(cnt) and cnt >= 0): return _err("sw-mob-inapp-review-throttle-lint")
    return {"task_id": "sw-mob-inapp-review-throttle-lint", "status": "valid", "eligible": days >= 120 and cnt < 3}

def _v_compose(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["metrics"]
    if not _ok_s(raw): return _err("sw-mob-android-compose-stability")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sw-mob-android-compose-stability")
    tot = len(rs)
    unstab = sum(1 for _, st in rs if st.lower() == "unstable")
    return {"task_id": "sw-mob-android-compose-stability", "status": "valid", "stable_pct": ((tot - unstab) * 100) // tot, "recomp_risk": unstab > 0}

def _v_intent(f: dict[str, Any]) -> dict[str, Any]:
    exp, auto_v = f["exported"], f["auto_verify"]
    if not bool(type(exp) is bool and type(auto_v) is bool): return _err("sw-mob-android-intent-filter-hijack")
    return {"task_id": "sw-mob-android-intent-filter-hijack", "status": "valid", "hijack_risk": exp and not auto_v}

def _v_beta(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reports"]
    if not _ok_s(raw): return _err("sw-mob-beta-feedback-device-triage")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sw-mob-beta-feedback-device-triage")
    os_set = sorted({os_n for os_n, _ in rs})
    return {"task_id": "sw-mob-beta-feedback-device-triage", "status": "valid", "report_count": len(rs), "os_clusters": len(os_set)}

def _v_wm(f: dict[str, Any]) -> dict[str, Any]:
    iv, back = f["interval_min"], f["backoff_s"]
    if not bool(_ok_i(iv) and iv >= 0 and _ok_i(back) and back >= 0): return _err("sw-mob-android-workmanager-backoff")
    return {"task_id": "sw-mob-android-workmanager-backoff", "status": "valid", "interval_ok": iv >= 15, "backoff_ok": back >= 10}

def _v_ota(f: dict[str, Any]) -> dict[str, Any]:
    sz, sec = f["slot_kb"], f["sector_kb"]
    if not bool(_ok_i(sz) and sz > 0 and _ok_i(sec) and sec > 0): return _err("sw-fw-ota-partition-table-qa")
    return {"task_id": "sw-fw-ota-partition-table-qa", "status": "valid", "sector_aligned": (sz % sec) == 0, "slots_count": 2}

def _v_i2s(f: dict[str, Any]) -> dict[str, Any]:
    fs, bits, ch = f["sample_hz"], f["bit_depth"], f["channels"]
    if not bool(_ok_i(fs) and fs > 0 and _ok_i(bits) and bits > 0 and _ok_i(ch) and ch > 0): return _err("sw-fw-i2s-tdm-audio-clock-calc")
    bclk = fs * bits * ch
    return {"task_id": "sw-fw-i2s-tdm-audio-clock-calc", "status": "valid", "bclk_hz": bclk, "mclk_hz": fs * 256}

def _v_kicad(f: dict[str, Any]) -> dict[str, Any]:
    bom, cpl = f["bom_refs"], f["cpl_refs"]
    if not bool(_ok_s(bom) and _ok_s(cpl)): return _err("sw-fw-kicad-bom-cpl-jlc-format")
    bl, cl = _items(bom), _items(cpl)
    if bl is None or cl is None: return _err("sw-fw-kicad-bom-cpl-jlc-format")
    miss = len(set(bl) - set(cl))
    return {"task_id": "sw-fw-kicad-bom-cpl-jlc-format", "status": "valid", "missing_cpl_count": miss, "assembly_ready": miss == 0}

def _v_j1939(f: dict[str, Any]) -> dict[str, Any]:
    start_b, len_b = f["start_bit"], f["bit_len"]
    if not bool(_ok_i(start_b) and 0 <= start_b <= 63 and _ok_i(len_b) and 1 <= len_b <= 64): return _err("sw-fw-j1939-pgn-spn-lint")
    end_b = start_b + len_b - 1
    return {"task_id": "sw-fw-j1939-pgn-spn-lint", "status": "valid", "end_bit": end_b, "fits_frame": end_b <= 63}

def _v_blend(f: dict[str, Any]) -> dict[str, Any]:
    base_v, morph_v = f["base_verts"], f["morph_verts"]
    if not bool(_ok_i(base_v) and base_v > 0 and _ok_i(morph_v) and morph_v >= 0): return _err("sw-game-blendshape-vertex-parity")
    return {"task_id": "sw-game-blendshape-vertex-parity", "status": "valid", "parity_ok": base_v == morph_v, "delta_verts": morph_v - base_v}

def _v_batch(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["meshes"]
    if not _ok_s(raw): return _err("sw-game-drawcall-batching-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("sw-game-drawcall-batching-audit")
    inst = len(rs)
    mats = len({m for _, m in rs})
    return {"task_id": "sw-game-drawcall-batching-audit", "status": "valid", "saved_calls": inst - mats, "batch_ratio": inst // mats}

def _v_coll(f: dict[str, Any]) -> dict[str, Any]:
    layers, asym = f["layer_count"], f["asymmetric_pairs"]
    if not bool(_ok_i(layers) and layers >= 1 and _ok_i(asym) and asym >= 0): return _err("sw-game-collision-layer-matrix")
    return {"task_id": "sw-game-collision-layer-matrix", "status": "valid", "symmetric": asym == 0, "layer_count": layers}

def _v_dungeon(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["edges"]
    if not _ok_s(raw): return _err("sw-game-dungeon-room-reachability")
    rs = _tbl(raw, "->", 2)
    if rs is None: return _err("sw-game-dungeon-room-reachability")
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

def _v_bus(f: dict[str, Any]) -> dict[str, Any]:
    raw, lim = f["routes"], f["has_limiter"]
    if not bool(_ok_s(raw) and type(lim) is bool): return _err("sw-game-audio-bus-dag-limiter")
    rs = _tbl(raw, "->", 2)
    if rs is None: return _err("sw-game-audio-bus-dag-limiter")
    graph: dict[str, list[str]] = {}
    verts: set[str] = set()
    for src, dst in rs:
        graph.setdefault(src, []).append(dst)
        verts.add(src)
        verts.add(dst)
    state: dict[str, int] = {}
    has_cycle = False
    for root in verts:
        if state.get(root, 0) != 0:
            continue
        frames: list[tuple[str, int]] = [(root, 0)]
        state[root] = 1
        while frames and not has_cycle:
            u, pos = frames[-1]
            outs = graph.get(u, [])
            if pos < len(outs):
                frames[-1] = (u, pos + 1)
                v = outs[pos]
                c = state.get(v, 0)
                if c == 1:
                    has_cycle = True
                    break
                if c == 0:
                    state[v] = 1
                    frames.append((v, 0))
            else:
                state[u] = 2
                frames.pop()
        if has_cycle:
            break
    return {"task_id": "sw-game-audio-bus-dag-limiter", "status": "valid", "dag_safe": lim and not has_cycle}

DISPATCH = {
    "sw-mob-android-exact-alarm-audit": (("calls", "declared_perm"), _v_alarm),
    "sw-mob-audio-session-interruption": (("category", "duck_enabled"), _v_audio_sess),
    "sw-mob-a11y-focus-order-audit": (("nodes",), _v_a11y),
    "sw-mob-crash-session-vs-user-tie": (("daily_log",), _v_crash),
    "sw-mob-deferred-deeplink-utm-clean": (("params",), _v_utm),
    "sw-mob-app-attest-devicecheck-lint": (("challenge_bytes", "hardware_backed"), _v_attest),
    "sw-mob-inapp-review-throttle-lint": (("days_since_last", "prompts_this_year"), _v_review),
    "sw-mob-android-compose-stability": (("metrics",), _v_compose),
    "sw-mob-android-intent-filter-hijack": (("auto_verify", "exported"), _v_intent),
    "sw-mob-beta-feedback-device-triage": (("reports",), _v_beta),
    "sw-mob-android-workmanager-backoff": (("backoff_s", "interval_min"), _v_wm),
    "sw-fw-ota-partition-table-qa": (("sector_kb", "slot_kb"), _v_ota),
    "sw-fw-i2s-tdm-audio-clock-calc": (("bit_depth", "channels", "sample_hz"), _v_i2s),
    "sw-fw-kicad-bom-cpl-jlc-format": (("bom_refs", "cpl_refs"), _v_kicad),
    "sw-fw-j1939-pgn-spn-lint": (("bit_len", "start_bit"), _v_j1939),
    "sw-game-blendshape-vertex-parity": (("base_verts", "morph_verts"), _v_blend),
    "sw-game-drawcall-batching-audit": (("meshes",), _v_batch),
    "sw-game-collision-layer-matrix": (("asymmetric_pairs", "layer_count"), _v_coll),
    "sw-game-dungeon-room-reachability": (("edges",), _v_dungeon),
    "sw-game-audio-bus-dag-limiter": (("has_limiter", "routes"), _v_bus),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
                continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt = check_runtime(case_or_input, output_text)
    if rt:
        return rt
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
