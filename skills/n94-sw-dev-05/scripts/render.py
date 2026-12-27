#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-05 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "loot-table-prob-audit": ('weights',),
    "mod-manifest-dep-lint": ('deps', 'installed'),
    "pbr-texture-set-audit": ('maps', 'res'),
    "save-schema-migration-test": ('v1_keys', 'v2_keys'),
    "sprite-atlas-uv-verify": ('sheet_w', 'max_x'),
    "sw-game-analytics-funnel-schema": ('steps', 'has_pii'),
    "sw-game-anim-state-machine-audit": ('states', 'targets'),
    "sw-game-bcn-texture-compress-plan": ('kind', 'target'),
    "sw-game-behavior-tree-dead-branch": ('req_keys', 'bb_keys'),
    "sw-game-colorblind-palette-qa": ('hex_a', 'hex_b'),
    "sw-game-console-trc-checklist": ('reqs', 'passed'),
    "sw-game-console-vram-pool-budget": ('used_mb', 'budget_mb'),
    "sw-game-coop-splitscreen-camera": ('players', 'hud_ok'),
    "sw-game-credits-csv-scroll-qa": ('entries', 'sec_each'),
    "sw-game-destructible-debris-cap": ('props', 'shards', 'cap'),
    "sw-game-dialogue-ink-yarn-lint": ('nodes', 'targets'),
    "sw-game-dlc-bundle-sha256-check": ('exp_h', 'got_h'),
    "sw-game-ecs-archetype-chunk-math": ('comp_bytes',),
    "sw-game-elemental-table-qa": ('mults',),
    "sw-game-factions-rep-tier-bounds": ('min_rep', 'max_rep', 'next_min'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_lt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws = _pints(f["weights"])
    if not ws or min(ws) < 0 or sum(ws) == 0: return _inv(wf)
    tot = sum(ws)
    return {"task_id": wf, "status": "valid", "total_weight": tot, "top_pct": (max(ws) * 100) // tot}

def _r_mod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, ins = _plist(f["deps"]), _plist(f["installed"])
    if not dp or ins is None: return _inv(wf)
    miss = len(set(dp) - set(ins))
    return {"task_id": wf, "status": "valid", "missing_deps": miss, "mod_ok": miss == 0}

def _r_pbr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mp, rs = _plist(f["maps"]), f["res"]
    if not mp or type(rs) is not int or rs <= 0: return _inv(wf)
    pot = (rs & (rs - 1)) == 0
    full = {"albedo", "normal", "roughness"}.issubset({x.lower() for x in mp})
    return {"task_id": wf, "status": "valid", "is_pot": pot, "set_complete": full}

def _r_sav(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v1, v2 = _plist(f["v1_keys"]), _plist(f["v2_keys"])
    if not v1 or not v2: return _inv(wf)
    lost = len(set(v1) - set(v2))
    return {"task_id": wf, "status": "valid", "lost_keys": lost, "lossless": lost == 0}

def _r_uv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sw, mx = f["sheet_w"], f["max_x"]
    if type(sw) is not int or type(mx) is not int or sw <= 0 or mx < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_bounds": mx <= sw, "overflow": max(0, mx - sw)}

def _r_fn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, hp = _plist(f["steps"]), f["has_pii"]
    if not st or type(hp) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "step_count": len(st), "funnel_ok": not hp}

def _r_am(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, tg = _plist(f["states"]), _plist(f["targets"])
    if not st or tg is None: return _inv(wf)
    dead = len(set(st) - set(tg))
    return {"task_id": wf, "status": "valid", "unreachable_n": dead}

def _r_bcn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kn, tg = f["kind"], f["target"]
    if not (_ok_text(kn) and _ok_text(tg)): return _inv(wf)
    k = kn.strip().lower()
    if tg.strip().lower() == "mobile": fmt = "ASTC"
    else: fmt = {"albedo": "BC7", "normal": "BC5", "hdr": "BC6H"}.get(k, "BC3")
    return {"task_id": wf, "status": "valid", "compress_fmt": fmt}

def _r_bt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, bb = _plist(f["req_keys"]), _plist(f["bb_keys"])
    if not rq or bb is None: return _inv(wf)
    ms = len(set(rq) - set(bb))
    return {"task_id": wf, "status": "valid", "missing_bb": ms, "tree_ok": ms == 0}

def _r_cb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["hex_a"], f["hex_b"]
    if not (_ok_text(a) and _ok_text(b)): return _inv(wf)
    ha, hb = a.strip().lstrip("#").lower(), b.strip().lstrip("#").lower()
    if len(ha) != 6 or len(hb) != 6: return _inv(wf)
    return {"task_id": wf, "status": "valid", "distinct": ha != hb}

def _r_trc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, ps = _plist(f["reqs"]), _plist(f["passed"])
    if not rq or ps is None: return _inv(wf)
    ms = len(set(rq) - set(ps))
    return {"task_id": wf, "status": "valid", "failed_trc": ms, "cert_ready": ms == 0}

def _r_vr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, bg = _pints(f["used_mb"]), f["budget_mb"]
    if not us or type(bg) is not int or bg <= 0: return _inv(wf)
    tot = sum(us)
    return {"task_id": wf, "status": "valid", "total_mb": tot, "over_budget": tot > bg}

def _r_cp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, ok = f["players"], f["hud_ok"]
    if type(pl) is not int or pl < 1 or pl > 4 or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "split_ok": ok, "viewports": pl}

def _r_cr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, se = _plist(f["entries"]), f["sec_each"]
    if not en or type(se) is not int or se <= 0: return _inv(wf)
    un = len(set(en))
    return {"task_id": wf, "status": "valid", "unique_credits": un, "scroll_secs": un * se}

def _r_db(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, sh, cp = f["props"], f["shards"], f["cap"]
    if any(type(x) is not int or x < 0 for x in (pr, sh, cp)) or cp == 0: return _inv(wf)
    tot = pr * sh
    return {"task_id": wf, "status": "valid", "bodies": tot, "over_cap": tot > cp}

def _r_dg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nd, tg = _plist(f["nodes"]), _plist(f["targets"])
    if not nd or tg is None: return _inv(wf)
    bad = len(set(tg) - set(nd))
    return {"task_id": wf, "status": "valid", "broken_links": bad, "graph_ok": bad == 0}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    eh, gh = f["exp_h"], f["got_h"]
    if not (_ok_text(eh) and _ok_text(gh)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "hash_match": eh.strip().lower() == gh.strip().lower()}

def _r_ec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _pints(f["comp_bytes"])
    if not cs or sum(cs) <= 0: return _inv(wf)
    ent_b = sum(cs)
    return {"task_id": wf, "status": "valid", "entity_bytes": ent_b, "per_chunk": 16384 // ent_b}

def _r_el(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms = _pints(f["mults"])
    if not ms: return _inv(wf)
    return {"task_id": wf, "status": "valid", "soft_lock": all(x == 0 for x in ms)}

def _r_fc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, mx, nm = f["min_rep"], f["max_rep"], f["next_min"]
    if any(type(x) is not int for x in (mn, mx, nm)) or mx < mn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "contiguous": nm == mx + 1}

HANDLERS = {
    "loot-table-prob-audit": _r_lt,
    "mod-manifest-dep-lint": _r_mod,
    "pbr-texture-set-audit": _r_pbr,
    "save-schema-migration-test": _r_sav,
    "sprite-atlas-uv-verify": _r_uv,
    "sw-game-analytics-funnel-schema": _r_fn,
    "sw-game-anim-state-machine-audit": _r_am,
    "sw-game-bcn-texture-compress-plan": _r_bcn,
    "sw-game-behavior-tree-dead-branch": _r_bt,
    "sw-game-colorblind-palette-qa": _r_cb,
    "sw-game-console-trc-checklist": _r_trc,
    "sw-game-console-vram-pool-budget": _r_vr,
    "sw-game-coop-splitscreen-camera": _r_cp,
    "sw-game-credits-csv-scroll-qa": _r_cr,
    "sw-game-destructible-debris-cap": _r_db,
    "sw-game-dialogue-ink-yarn-lint": _r_dg,
    "sw-game-dlc-bundle-sha256-check": _r_dl,
    "sw-game-ecs-archetype-chunk-math": _r_ec,
    "sw-game-elemental-table-qa": _r_el,
    "sw-game-factions-rep-tier-bounds": _r_fc,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
