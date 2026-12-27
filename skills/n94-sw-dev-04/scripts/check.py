#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Immutable Java POJO class AST to concise Java 17+ record declaration": "sw-java-pojo-to-record",
    "CommonJS require()/module.exports AST to valid ES Module syntax": "sw-js-cjs-to-esm-refactor",
    "Workspace package.json files to peerDependencies & engines mismatch JSON": "sw-js-monorepo-peer-dep-audit",
    "Node.js AST calls to deprecated Buffer/url.parse/crypto API replacements": "sw-js-node-deprecated-api-scan",
    "JS/TS import statements vs package.json deps to phantom-dependency report": "sw-js-phantom-dep-detector",
    "Python wheel file inventory + RECORD CSV to SHA-256 & byte-size check": "sw-py-wheel-record-verify",
    "tsconfig.json paths vs vite/webpack alias config to drift audit JSON": "sw-ts-alias-tsconfig-bundler-sync",
    "TS/JS index.ts barrel export graph to circular re-export & bloat map": "sw-ts-barrel-cycle-audit",
    "TypeScript string/numeric enum AST to as-const object + union type": "sw-ts-enum-to-as-const",
    "Relative TypeScript ESM imports to NodeNext .js specifier rewrite patch": "sw-ts-nodenext-import-ext-fix",
    "React PropTypes + defaultProps AST to strict TypeScript Props interface": "sw-ts-proptypes-to-interface",
    "TypeScript source tree to any, !, and @ts-ignore suppression inventory": "sw-ts-suppression-debt-audit",
    "Generate TypeScript interfaces from JSON sample": "ts-interface-from-json",
    "TypeScript tsconfig.json + extends chain to effective strictness report": "tsconfig-strict-audit",
    "Add Python type annotations to untyped module": "type-hints-add",
    "CSS color pairs to WCAG AA/AAA compliant hex overrides": "wcag-contrast-fix",
    "JSON samples & constraints to strict TypeScript Zod schema": "zod-schema-gen",
    "Game achievements CSV to Steam/iOS/Console ID & char-limit validator": "achievement-schema-lint",
    "Crafting recipe JSON to raw-material rollup & infinite-loop exploit check": "game-crafting-dag-check",
    "Game dialogue CSV to speaker-ID, textbox char-cap & variable parity": "game-dialogue-l10n-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sw-java-pojo-to-record": ('class_name', 'fields'),
    "sw-js-cjs-to-esm-refactor": ('imports', 'has_default'),
    "sw-js-monorepo-peer-dep-audit": ('peers', 'mismatches'),
    "sw-js-node-deprecated-api-scan": ('apis', 'fix_avail'),
    "sw-js-phantom-dep-detector": ('used_pkgs', 'declared'),
    "sw-py-wheel-record-verify": ('files_cnt', 'bad_hash'),
    "sw-ts-alias-tsconfig-bundler-sync": ('ts_paths', 'bnd_paths'),
    "sw-ts-barrel-cycle-audit": ('exports', 'cycles'),
    "sw-ts-enum-to-as-const": ('enum_name', 'members'),
    "sw-ts-nodenext-import-ext-fix": ('specifiers', 'fixed_cnt'),
    "sw-ts-proptypes-to-interface": ('comp_name', 'prop_cnt'),
    "sw-ts-suppression-debt-audit": ('any_cnt', 'ignore_cnt'),
    "ts-interface-from-json": ('iface_name', 'keys'),
    "tsconfig-strict-audit": ('strict', 'no_impl_any'),
    "type-hints-add": ('fn_cnt', 'typed_cnt'),
    "wcag-contrast-fix": ('ratio_x10', 'is_large'),
    "zod-schema-gen": ('schema_name', 'req_keys'),
    "achievement-schema-lint": ('ach_id', 'title_len'),
    "game-crafting-dag-check": ('recipes', 'has_loop'),
    "game-dialogue-l10n-lint": ('line_len', 'max_len'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "sw-java-pojo-to-record":
        cn, fs = data["class_name"], _tok_pipe(data["fields"])
        if not _str_ok(cn) or not fs: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "record": cn.strip(), "field_cnt": len(fs)}
    if slug == "sw-js-cjs-to-esm-refactor":
        im, hd = _tok_pipe(data["imports"]), data["has_default"]
        if not im or type(hd) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "import_cnt": len(im), "esm_default": hd}
    if slug == "sw-js-monorepo-peer-dep-audit":
        ps, mm = _tok_pipe(data["peers"]), data["mismatches"]
        if not ps or type(mm) is not int or mm < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "peer_cnt": len(ps), "clean": mm == 0}
    if slug == "sw-js-node-deprecated-api-scan":
        ap, fa = _tok_pipe(data["apis"]), data["fix_avail"]
        if not ap or type(fa) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "finding_cnt": len(ap), "fix_avail": fa}
    if slug == "sw-js-phantom-dep-detector":
        us, dc = _tok_pipe(data["used_pkgs"]), _tok_pipe(data["declared"])
        if not us or not dc: return _fail_rec(slug)
        m = len(set(us) - set(dc))
        return {"task_id": slug, "status": "valid", "phantom_cnt": m, "clean": m == 0}
    if slug == "sw-py-wheel-record-verify":
        fc, bh = data["files_cnt"], data["bad_hash"]
        if type(fc) is not int or type(bh) is not int or fc < 1 or bh < 0 or bh > fc: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "files_cnt": fc, "verified": bh == 0}
    if slug == "sw-ts-alias-tsconfig-bundler-sync":
        tp, bp = _tok_pipe(data["ts_paths"]), _tok_pipe(data["bnd_paths"])
        if not tp or not bp: return _fail_rec(slug)
        d = len(set(tp).symmetric_difference(set(bp)))
        return {"task_id": slug, "status": "valid", "drift_cnt": d, "synced": d == 0}
    if slug == "sw-ts-barrel-cycle-audit":
        ex, cy = _tok_pipe(data["exports"]), data["cycles"]
        if not ex or type(cy) is not int or cy < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "export_cnt": len(ex), "cycle_free": cy == 0}
    if slug == "sw-ts-enum-to-as-const":
        en, mb = data["enum_name"], _tok_pipe(data["members"])
        if not _str_ok(en) or not mb: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "const_name": en.strip(), "member_cnt": len(mb)}
    if slug == "sw-ts-nodenext-import-ext-fix":
        sp, fc = _tok_pipe(data["specifiers"]), data["fixed_cnt"]
        if not sp or type(fc) is not int or fc < 0 or fc > len(sp): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "total_imp": len(sp), "fixed_cnt": fc}
    if slug == "sw-ts-proptypes-to-interface":
        cn, pc = data["comp_name"], data["prop_cnt"]
        if not _str_ok(cn) or type(pc) is not int or pc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "iface": f"{cn.strip()}Props", "prop_cnt": pc}
    if slug == "sw-ts-suppression-debt-audit":
        ac, ic = data["any_cnt"], data["ignore_cnt"]
        if type(ac) is not int or type(ic) is not int or ac < 0 or ic < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "debt_total": ac + ic, "clean": (ac == 0) and (ic == 0)}
    if slug == "ts-interface-from-json":
        nm, ks = data["iface_name"], _tok_pipe(data["keys"])
        if not _str_ok(nm) or not ks: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "iface_name": nm.strip(), "key_cnt": len(ks)}
    if slug == "tsconfig-strict-audit":
        st, ni = data["strict"], data["no_impl_any"]
        if type(st) is not bool or type(ni) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "strict_ok": st and ni}
    if slug == "type-hints-add":
        fn, tc = data["fn_cnt"], data["typed_cnt"]
        if type(fn) is not int or type(tc) is not int or fn < 1 or tc < 0 or tc > fn: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cov_pct": (tc * 100) // fn}
    if slug == "wcag-contrast-fix":
        rx, lg = data["ratio_x10"], data["is_large"]
        if type(rx) is not int or rx < 1 or type(lg) is not bool: return _fail_rec(slug)
        aa = 30 if lg else 45
        aaa = 45 if lg else 70
        return {"task_id": slug, "status": "valid", "aa_pass": rx >= aa, "aaa_pass": rx >= aaa}
    if slug == "zod-schema-gen":
        sn, rk = data["schema_name"], _tok_pipe(data["req_keys"])
        if not _str_ok(sn) or not rk: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "schema_name": sn.strip(), "req_cnt": len(rk)}
    if slug == "achievement-schema-lint":
        ai, tl = data["ach_id"], data["title_len"]
        if not _str_ok(ai) or type(tl) is not int or tl < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "ach_id": ai.strip(), "len_ok": tl <= 32}
    if slug == "game-crafting-dag-check":
        rc, hl = data["recipes"], data["has_loop"]
        if type(rc) is not int or rc < 1 or type(hl) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "recipes": rc, "safe_dag": not hl}
    if slug == "game-dialogue-l10n-lint":
        ll, ml = data["line_len"], data["max_len"]
        if type(ll) is not int or type(ml) is not int or ll < 0 or ml < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "fits": ll <= ml, "overflow": max(0, ll - ml)}
    return _fail_rec(slug)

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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Match each type strictly: :str = JSON string in quotes (even if text says \"true\" or digits), :int = bare integer without quotes, :bool = bare true/false without quotes. Copy characters inside quotes verbatim (NO array [...], NO autocorrect/renaming)."]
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
