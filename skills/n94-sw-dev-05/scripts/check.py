#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Game drop/loot-table JSON to exact weight normalization & EV math": "loot-table-prob-audit",
    "Game mod manifest (Thunderstore/Curse/Modrinth/Steam) to dep & SemVer audit": "mod-manifest-dep-lint",
    "3D asset folder listing to PBR map completeness & power-of-2 check": "pbr-texture-set-audit",
    "v1 vs v2 game save JSON to lossless migration spec & fixture check": "save-schema-migration-test",
    "Sprite-sheet atlas JSON + sheet WxH to bounds & zero-overlap check": "sprite-atlas-uv-verify",
    "Game telemetry event catalog JSON to FTUE funnel order & PII-free QA": "sw-game-analytics-funnel-schema",
    "Animator controller states & transitions JSON to AnyState loop & trap QA": "sw-game-anim-state-machine-audit",
    "Raw asset textures (albedo/normal/UI/HDR) + target GPU to BCn/ASTC map": "sw-game-bcn-texture-compress-plan",
    "AI behavior-tree JSON/XML + blackboard keys to unreachable branch QA": "sw-game-behavior-tree-dead-branch",
    "Team/rarity/HUD hex palette to deuteranopia & protanopia delta-E QA": "sw-game-colorblind-palette-qa",
    "Game build features & platform flags to Steam/Switch/PS5/Xbox TRC gate": "sw-game-console-trc-checklist",
    "Scene resident textures, meshes, audio & heap stats to RAM/VRAM gate": "sw-game-console-vram-pool-budget",
    "1..4 player viewport split specs + UI HUD rects to overlap & aspect QA": "sw-game-coop-splitscreen-camera",
    "Game credits CSV (role/name/org) to deduped order & scroll-time JSON": "sw-game-credits-csv-scroll-qa",
    "Destructible prop shard specs + level prop counts to physics body cap": "sw-game-destructible-debris-cap",
    "Branching dialogue Yarn/Ink/JSON graph to dead-node & flag-typo audit": "sw-game-dialogue-ink-yarn-lint",
    "DLC/patch asset pak manifests to chunk SHA-256 & base-version check": "sw-game-dlc-bundle-sha256-check",
    "ECS component sizes + 16KB archetype chunk cap to entities/chunk math": "sw-game-ecs-archetype-chunk-math",
    "Elemental damage type multiplier matrix JSON to immunity soft-lock QA": "sw-game-elemental-table-qa",
    "Faction reputation tiers (Hated..Exalted) JSON to contiguous range QA": "sw-game-factions-rep-tier-bounds",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "loot-table-prob-audit":
        ws = _num_pipe(f["weights"])
        if not ws or min(ws) < 0 or sum(ws) == 0: return _fail_rec(wf)
        t = sum(ws)
        return {"task_id": wf, "status": "valid", "total_weight": t, "top_pct": (max(ws) * 100) // t}
    if wf == "mod-manifest-dep-lint":
        dp, ins = _tok_pipe(f["deps"]), _tok_pipe(f["installed"])
        if not dp or ins is None: return _fail_rec(wf)
        ms = len(set(dp) - set(ins))
        return {"task_id": wf, "status": "valid", "missing_deps": ms, "mod_ok": ms == 0}
    if wf == "pbr-texture-set-audit":
        mp, rs = _tok_pipe(f["maps"]), f["res"]
        if not mp or type(rs) is not int or rs <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "is_pot": (rs & (rs - 1)) == 0, "set_complete": {"albedo", "normal", "roughness"}.issubset({x.lower() for x in mp})}
    if wf == "save-schema-migration-test":
        v1, v2 = _tok_pipe(f["v1_keys"]), _tok_pipe(f["v2_keys"])
        if not v1 or not v2: return _fail_rec(wf)
        ls = len(set(v1) - set(v2))
        return {"task_id": wf, "status": "valid", "lost_keys": ls, "lossless": ls == 0}
    if wf == "sprite-atlas-uv-verify":
        sw, mx = f["sheet_w"], f["max_x"]
        if type(sw) is not int or type(mx) is not int or sw <= 0 or mx < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "in_bounds": mx <= sw, "overflow": max(0, mx - sw)}
    if wf == "sw-game-analytics-funnel-schema":
        st, hp = _tok_pipe(f["steps"]), f["has_pii"]
        if not st or type(hp) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "step_count": len(st), "funnel_ok": not hp}
    if wf == "sw-game-anim-state-machine-audit":
        st, tg = _tok_pipe(f["states"]), _tok_pipe(f["targets"])
        if not st or tg is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unreachable_n": len(set(st) - set(tg))}
    if wf == "sw-game-bcn-texture-compress-plan":
        kn, tg = f["kind"], f["target"]
        if not (_str_ok(kn) and _str_ok(tg)): return _fail_rec(wf)
        fm = "ASTC" if tg.strip().lower() == "mobile" else {"albedo": "BC7", "normal": "BC5", "hdr": "BC6H"}.get(kn.strip().lower(), "BC3")
        return {"task_id": wf, "status": "valid", "compress_fmt": fm}
    if wf == "sw-game-behavior-tree-dead-branch":
        rq, bb = _tok_pipe(f["req_keys"]), _tok_pipe(f["bb_keys"])
        if not rq or bb is None: return _fail_rec(wf)
        ms = len(set(rq) - set(bb))
        return {"task_id": wf, "status": "valid", "missing_bb": ms, "tree_ok": ms == 0}
    if wf == "sw-game-colorblind-palette-qa":
        a, b = f["hex_a"], f["hex_b"]
        if not (_str_ok(a) and _str_ok(b)): return _fail_rec(wf)
        ha, hb = a.strip().lstrip("#").lower(), b.strip().lstrip("#").lower()
        if len(ha) != 6 or len(hb) != 6: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "distinct": ha != hb}
    if wf == "sw-game-console-trc-checklist":
        rq, ps = _tok_pipe(f["reqs"]), _tok_pipe(f["passed"])
        if not rq or ps is None: return _fail_rec(wf)
        ms = len(set(rq) - set(ps))
        return {"task_id": wf, "status": "valid", "failed_trc": ms, "cert_ready": ms == 0}
    if wf == "sw-game-console-vram-pool-budget":
        us, bg = _num_pipe(f["used_mb"]), f["budget_mb"]
        if not us or type(bg) is not int or bg <= 0: return _fail_rec(wf)
        t = sum(us)
        return {"task_id": wf, "status": "valid", "total_mb": t, "over_budget": t > bg}
    if wf == "sw-game-coop-splitscreen-camera":
        pl, ok = f["players"], f["hud_ok"]
        if type(pl) is not int or pl < 1 or pl > 4 or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "split_ok": ok, "viewports": pl}
    if wf == "sw-game-credits-csv-scroll-qa":
        en, se = _tok_pipe(f["entries"]), f["sec_each"]
        if not en or type(se) is not int or se <= 0: return _fail_rec(wf)
        un = len(set(en))
        return {"task_id": wf, "status": "valid", "unique_credits": un, "scroll_secs": un * se}
    if wf == "sw-game-destructible-debris-cap":
        pr, sh, cp = f["props"], f["shards"], f["cap"]
        if any(type(x) is not int or x < 0 for x in (pr, sh, cp)) or cp == 0: return _fail_rec(wf)
        t = pr * sh
        return {"task_id": wf, "status": "valid", "bodies": t, "over_cap": t > cp}
    if wf == "sw-game-dialogue-ink-yarn-lint":
        nd, tg = _tok_pipe(f["nodes"]), _tok_pipe(f["targets"])
        if not nd or tg is None: return _fail_rec(wf)
        bd = len(set(tg) - set(nd))
        return {"task_id": wf, "status": "valid", "broken_links": bd, "graph_ok": bd == 0}
    if wf == "sw-game-dlc-bundle-sha256-check":
        eh, gh = f["exp_h"], f["got_h"]
        if not (_str_ok(eh) and _str_ok(gh)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "hash_match": eh.strip().lower() == gh.strip().lower()}
    if wf == "sw-game-ecs-archetype-chunk-math":
        cs = _num_pipe(f["comp_bytes"])
        if not cs or sum(cs) <= 0: return _fail_rec(wf)
        eb = sum(cs)
        return {"task_id": wf, "status": "valid", "entity_bytes": eb, "per_chunk": 16384 // eb}
    if wf == "sw-game-elemental-table-qa":
        ms = _num_pipe(f["mults"])
        if not ms: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "soft_lock": all(x == 0 for x in ms)}
    mn, mx, nm = f["min_rep"], f["max_rep"], f["next_min"]
    if any(type(x) is not int for x in (mn, mx, nm)) or mx < mn: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "contiguous": nm == mx + 1}

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
