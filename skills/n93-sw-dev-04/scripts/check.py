#!/usr/bin/env python3
"""Independent clean-room verifier for n93-sw-dev-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Multi-module Maven pom.xml tree to version-conflict & BOM sync JSON": "sw-java-pom-dep-conflict",
    "Groovy build.gradle script to idiomatic Kotlin DSL build.gradle.kts": "sw-gradle-groovy-to-kts",
    "Package.swift manifest to target dependency DAG & platform floor check": "sw-swift-pm-target-dag-audit",
    "Swift concurrency AST to non-Sendable capture & DispatchQueue report": "sw-swift-sendable-closure-audit",
    "Justfile / Taskfile.yml recipes to cyclic-dep & undefined-var audit": "sw-justfile-taskfile-dag-check",
    "Fat interface/Trait definition + caller usage matrix to cohesive split": "sw-interface-segregation-split",
    "Exported symbols AST + docstrings to undocumented-API coverage CSV": "sw-public-api-doc-coverage",
    "Go module packages + import graph to public-vs-internal leak report": "sw-go-internal-boundary-audit",
    "Java package imports + module-info.java to split-package & export audit": "sw-java-jpms-module-info-audit",
    "JS file with JSDoc @param/@returns/@typedef to typed TypeScript AST": "sw-ts-jsdoc-to-ts-signatures",
    "Library ESM module ASTs to package.json sideEffects array verification": "sw-js-treeshake-sideeffects-audit",
    "Repetitive Go TestFoo1/TestFoo2 functions to subtest table-driven test": "sw-go-table-driven-test-refactor",
    "Unchecked JS/TS module + tsc strictNullChecks errors to fix plan": "sw-ts-strict-null-check-migration",
    "OpenAPI oneOf/anyOf schema components to discriminator mapping audit": "sw-api-openapi-discriminator-lint",
    "Read/write endpoint spec to ETag & If-Match concurrency contract": "sw-api-etag-conditional-check",
    "Upload endpoint MIME & size spec to multipart validation contract": "sw-api-multipart-upload-policy",
    "Quota window & remaining counts to IETF RateLimit-* response headers": "sw-api-ietf-ratelimit-headers",
    "GraphQL SDL + field resolvers to missing DataLoader N+1 batch map": "sw-api-graphql-dataloader-audit",
    "Old vs new GraphQL SDL schemas to breaking field & nullability diff": "sw-api-graphql-breaking-diff",
    "Apollo Federation subgraph SDLs to @key & entity ownership audit": "sw-api-graphql-federation-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sw-java-pom-dep-conflict": ('vers',),
    "sw-gradle-groovy-to-kts": ('deps',),
    "sw-swift-pm-target-dag-audit": ('edges',),
    "sw-swift-sendable-closure-audit": ('caps',),
    "sw-justfile-taskfile-dag-check": ('recipes', 'deps'),
    "sw-interface-segregation-split": ('methods', 'used'),
    "sw-public-api-doc-coverage": ('exports', 'docd'),
    "sw-go-internal-boundary-audit": ('imports',),
    "sw-java-jpms-module-info-audit": ('pkgs', 'exports'),
    "sw-ts-jsdoc-to-ts-signatures": ('tags',),
    "sw-js-treeshake-sideeffects-audit": ('files', 'side_fx'),
    "sw-go-table-driven-test-refactor": ('funcs',),
    "sw-ts-strict-null-check-migration": ('err_count', 'files_n'),
    "sw-api-openapi-discriminator-lint": ('variants', 'mapped'),
    "sw-api-etag-conditional-check": ('methods', 'has_etag'),
    "sw-api-multipart-upload-policy": ('size_mb', 'max_mb'),
    "sw-api-ietf-ratelimit-headers": ('limit', 'rem'),
    "sw-api-graphql-dataloader-audit": ('resolvers', 'batched'),
    "sw-api-graphql-breaking-diff": ('old_f', 'new_f'),
    "sw-api-graphql-federation-lint": ('entities', 'keyed'),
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



def _c_sw_cyc(es: list[str]) -> bool | None:
    g: dict[str, list[str]] = {}
    vs: set[str] = set()
    for item in es:
        if item.count(">") != 1: return None
        a, b = [x.strip() for x in item.split(">", 1)]
        if not a or not b: return None
        g.setdefault(a, []).append(b)
        vs.add(a); vs.add(b)
    cm: dict[str, int] = {}
    for r in sorted(vs):
        if cm.get(r, 0): continue
        cm[r] = 1
        dfs = [(r, 0)]
        while dfs:
            u, k = dfs[-1]
            nb = g.get(u, [])
            if k < len(nb):
                dfs[-1] = (u, k + 1)
                w = nb[k]
                if cm.get(w, 0) == 1: return True
                if cm.get(w, 0) == 0:
                    cm[w] = 1
                    dfs.append((w, 0))
            else:
                cm[u] = 2
                dfs.pop()
    return False

def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "sw-java-pom-dep-conflict":
        vs = _tok_pipe(f["vers"])
        if vs is None: return _fail_rec(wf)
        u = sorted(set(vs))
        return {"task_id": wf, "status": "valid", "versions": u, "conflict": len(u) > 1}
    if wf == "sw-gradle-groovy-to-kts":
        ds = _tok_pipe(f["deps"])
        if ds is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "kts": [f'implementation("{d}")' for d in ds]}
    if wf == "sw-swift-pm-target-dag-audit":
        es = _tok_pipe(f["edges"])
        if es is None: return _fail_rec(wf)
        cy = _c_sw_cyc(es)
        if cy is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "has_cycle": cy, "count": len(es)}
    if wf == "sw-swift-sendable-closure-audit":
        cs = _tok_pipe(f["caps"])
        if cs is None: return _fail_rec(wf)
        bd = sorted(c for c in set(cs) if c.startswith("var_"))
        return {"task_id": wf, "status": "valid", "unsafe": bd, "ok": not bd}
    if wf == "sw-justfile-taskfile-dag-check":
        rc, dp = _tok_pipe(f["recipes"]), _tok_pipe(f["deps"])
        if rc is None or dp is None: return _fail_rec(wf)
        ms = sorted(set(dp) - set(rc))
        return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}
    if wf == "sw-interface-segregation-split":
        mt, us = _tok_pipe(f["methods"]), _tok_pipe(f["used"])
        if mt is None or us is None: return _fail_rec(wf)
        un = sorted(set(mt) - set(us))
        return {"task_id": wf, "status": "valid", "unused": un, "split": len(un) > 0}
    if wf == "sw-public-api-doc-coverage":
        ex, dc = _tok_pipe(f["exports"]), _tok_pipe(f["docd"])
        if ex is None or dc is None: return _fail_rec(wf)
        ms = sorted(set(ex) - set(dc))
        return {"task_id": wf, "status": "valid", "undoc": ms, "pct": (len(set(ex) & set(dc)) * 100) // len(set(ex))}
    if wf == "sw-go-internal-boundary-audit":
        im = _tok_pipe(f["imports"])
        if im is None: return _fail_rec(wf)
        lk = sorted(x for x in set(im) if "/internal/" in x)
        return {"task_id": wf, "status": "valid", "leaks": lk, "ok": not lk}
    if wf == "sw-java-jpms-module-info-audit":
        pk, ex = _tok_pipe(f["pkgs"]), _tok_pipe(f["exports"])
        if pk is None or ex is None: return _fail_rec(wf)
        ms = sorted(set(pk) - set(ex))
        return {"task_id": wf, "status": "valid", "unexported": ms, "ok": not ms}
    if wf == "sw-ts-jsdoc-to-ts-signatures":
        ts = _tok_pipe(f["tags"])
        if ts is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "params": sum(1 for t in ts if t == "@param"), "returns": "@returns" in ts}
    if wf == "sw-js-treeshake-sideeffects-audit":
        fs, fx = _tok_pipe(f["files"]), _tok_pipe(f["side_fx"])
        if fs is None or fx is None: return _fail_rec(wf)
        pr = sorted(set(fs) - set(fx))
        return {"task_id": wf, "status": "valid", "pure": pr, "count": len(pr)}
    if wf == "sw-go-table-driven-test-refactor":
        fn = _tok_pipe(f["funcs"])
        if fn is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cases": len(fn), "refactor": len(fn) >= 2}
    if wf == "sw-ts-strict-null-check-migration":
        ec, fn = f["err_count"], f["files_n"]
        if type(ec) is not int or type(fn) is not int or ec < 0 or fn <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "per_file": (ec + fn - 1) // fn}
    if wf == "sw-api-openapi-discriminator-lint":
        vr, mp = _tok_pipe(f["variants"]), _tok_pipe(f["mapped"])
        if vr is None or mp is None: return _fail_rec(wf)
        ms = sorted(set(vr) - set(mp))
        return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}
    if wf == "sw-api-etag-conditional-check":
        mt, he = _tok_pipe(f["methods"]), f["has_etag"]
        if mt is None or type(he) is not bool: return _fail_rec(wf)
        wr = any(m.upper() in ("PUT", "PATCH", "DELETE") for m in mt)
        return {"task_id": wf, "status": "valid", "ok": (not wr) or he}
    if wf == "sw-api-multipart-upload-policy":
        sz, mx = f["size_mb"], f["max_mb"]
        if type(sz) is not int or type(mx) is not int or sz <= 0 or mx <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ok": sz <= mx}
    if wf == "sw-api-ietf-ratelimit-headers":
        lm, rm = f["limit"], f["rem"]
        if type(lm) is not int or type(rm) is not int or lm <= 0 or rm < 0 or rm > lm: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "throttled": rm == 0, "used": lm - rm}
    if wf == "sw-api-graphql-dataloader-audit":
        rs, bt = _tok_pipe(f["resolvers"]), _tok_pipe(f["batched"])
        if rs is None or bt is None: return _fail_rec(wf)
        ms = sorted(set(rs) - set(bt))
        return {"task_id": wf, "status": "valid", "n_plus_1": ms, "ok": not ms}
    if wf == "sw-api-graphql-breaking-diff":
        of, nf = _tok_pipe(f["old_f"]), _tok_pipe(f["new_f"])
        if of is None or nf is None: return _fail_rec(wf)
        rm = sorted(set(of) - set(nf))
        return {"task_id": wf, "status": "valid", "removed": rm, "compat": not rm}
    if wf == "sw-api-graphql-federation-lint":
        en, ky = _tok_pipe(f["entities"]), _tok_pipe(f["keyed"])
        if en is None or ky is None: return _fail_rec(wf)
        ms = sorted(set(en) - set(ky))
        return {"task_id": wf, "status": "valid", "unkeyed": ms, "ok": not ms}
    return _fail_rec(wf)

CHECKERS = {k: _expected_render for k in REQ_SCHEMA}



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
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
