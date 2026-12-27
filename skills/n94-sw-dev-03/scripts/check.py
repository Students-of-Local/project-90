#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Compile and write documentation of program development and subsequent revisions": "onet-1269-compile-write-documentation-program-development",
    "Write or contribute to instructions or manuals to guide end users": "onet-1274-write-contribute-instructions-manuals-guide",
    "Prepare detailed workflow charts and diagrams that describe input, output, and logical operation": "onet-1276-prepare-detailed-workflow-charts-diagrams",
    "Perform systems analysis and programming tasks": "onet-1277-perform-analysis-programming-tasks-maintain",
    "Assign, coordinate, and review work and activities of programming personnel": "onet-1279-assign-coordinate-review-programming-personnel",
    "Enter commands and observe system functioning to verify correct operations and detect errors": "onet-1283-enter-commands-observe-functioning-verify",
    "Prepare evaluations of software or hardware, and recommend improvements or upgrades": "onet-1292-prepare-evaluations-software-hardware-recommend",
    "Read trade magazines and technical manuals": "onet-1293-read-trade-magazines-technical-manuals",
    "Analyze problems to develop solutions involving computer hardware and software": "onet-14623-analyze-problems-develop-solutions-involving",
    "Assign or schedule tasks to meet work priorities and goals": "onet-14624-assign-schedule-tasks-meet-priorities",
    "Design computers and the software that runs them": "onet-14633-design-computers-software-runs-them",
    "Document design specifications, installation instructions, and other system-related information": "onet-14668-document-design-specifications-installation-instr",
    "Determine supplementary virtual features, such as currency, item catalog, menu design, and audio direction": "onet-16210-supplementary-virtual-features-currency-item",
    "Go package AST functions to context.Context placement & leak audit": "sw-go-context-param-audit",
    "Go AST defer Close() statements to unchecked-close & loop-defer report": "sw-go-defer-close-err-check",
    "Go //go:embed directives + repo file tree to missing-asset build check": "sw-go-embed-glob-verify",
    "Legacy Go == err & type-assertion checks to errors.Is / errors.As patch": "sw-go-errors-is-as-refactor",
    "Go struct field sizes & alignments to minimal-padding field layout": "sw-go-struct-fieldalignment",
    "go.work + member go.mod files to toolchain & module-replace drift JSON": "sw-go-work-mod-consistency",
    "Java source AST to unsafe Optional.get() & raw generic type report": "sw-java-optional-rawtype-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "onet-1269-compile-write-documentation-program-development": ('module', 'rev_n'),
    "onet-1274-write-contribute-instructions-manuals-guide": ('guide', 'steps_n'),
    "onet-1276-prepare-detailed-workflow-charts-diagrams": ('nodes_n', 'edges_n'),
    "onet-1277-perform-analysis-programming-tasks-maintain": ('system', 'issues_n'),
    "onet-1279-assign-coordinate-review-programming-personnel": ('devs_n', 'prs_n'),
    "onet-1283-enter-commands-observe-functioning-verify": ('cmd', 'exit_code'),
    "onet-1292-prepare-evaluations-software-hardware-recommend": ('score', 'min_pass'),
    "onet-1293-read-trade-magazines-technical-manuals": ('pages_n', 'notes_n'),
    "onet-14623-analyze-problems-develop-solutions-involving": ('severity', 'has_repro'),
    "onet-14624-assign-schedule-tasks-meet-priorities": ('tasks_n', 'cap_hr'),
    "onet-14633-design-computers-software-runs-them": ('cores_n', 'ram_gb'),
    "onet-14668-document-design-specifications-installation-instr": ('spec_id', 'has_install'),
    "onet-16210-supplementary-virtual-features-currency-item": ('currencies', 'items_n'),
    "sw-go-context-param-audit": ('ctx_idx', 'stored_in_struct'),
    "sw-go-defer-close-err-check": ('in_loop', 'err_checked'),
    "sw-go-embed-glob-verify": ('patterns', 'files'),
    "sw-go-errors-is-as-refactor": ('eq_err_n', 'assert_n'),
    "sw-go-struct-fieldalignment": ('sizes',),
    "sw-go-work-mod-consistency": ('work_ver', 'mod_vers'),
    "sw-java-optional-rawtype-audit": ('opt_unguarded', 'raw_types'),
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
    if wf == "onet-1269-compile-write-documentation-program-development":
        md, rn = f["module"], f["rev_n"]
        if not _str_ok(md) or type(rn) is not int or rn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "module": md.strip(), "rev_n": rn}
    if wf == "onet-1274-write-contribute-instructions-manuals-guide":
        gd, sn = f["guide"], f["steps_n"]
        if not _str_ok(gd) or type(sn) is not int or sn <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "guide": gd.strip(), "steps_n": sn}
    if wf == "onet-1276-prepare-detailed-workflow-charts-diagrams":
        nn, en = f["nodes_n"], f["edges_n"]
        if type(nn) is not int or type(en) is not int or nn <= 0 or en < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "connected_ok": en >= nn - 1}
    if wf == "onet-1277-perform-analysis-programming-tasks-maintain":
        sy, isn = f["system"], f["issues_n"]
        if not _str_ok(sy) or type(isn) is not int or isn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "system": sy.strip(), "needs_fix": isn > 0}
    if wf == "onet-1279-assign-coordinate-review-programming-personnel":
        dn, pn = f["devs_n"], f["prs_n"]
        if type(dn) is not int or type(pn) is not int or dn <= 0 or pn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "prs_per_dev": (pn + dn - 1) // dn}
    if wf == "onet-1283-enter-commands-observe-functioning-verify":
        cm, ec = f["cmd"], f["exit_code"]
        if not _str_ok(cm) or type(ec) is not int:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cmd": cm.strip(), "ok": ec == 0}
    if wf == "onet-1292-prepare-evaluations-software-hardware-recommend":
        sc, mp = f["score"], f["min_pass"]
        if type(sc) is not int or type(mp) is not int or sc < 0 or mp < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "recommended": sc >= mp}
    if wf == "onet-1293-read-trade-magazines-technical-manuals":
        pg, nt = f["pages_n"], f["notes_n"]
        if type(pg) is not int or type(nt) is not int or pg < 0 or nt < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pages_n": pg, "notes_n": nt}
    if wf == "onet-14623-analyze-problems-develop-solutions-involving":
        sv, hr = f["severity"], f["has_repro"]
        if sv not in ("low", "med", "high") or type(hr) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "escalate": sv == "high" and hr}
    if wf == "onet-14624-assign-schedule-tasks-meet-priorities":
        tn, ch = f["tasks_n"], f["cap_hr"]
        if type(tn) is not int or type(ch) is not int or tn < 0 or ch <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tasks_n": tn, "avg_hr": ch // tn if tn > 0 else 0}
    if wf == "onet-14633-design-computers-software-runs-them":
        cn, rg = f["cores_n"], f["ram_gb"]
        if type(cn) is not int or type(rg) is not int or cn <= 0 or rg <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "gb_per_core": rg // cn}
    if wf == "onet-14668-document-design-specifications-installation-instr":
        si, hi = f["spec_id"], f["has_install"]
        if not _str_ok(si) or type(hi) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "spec_id": si.strip(), "complete": hi}
    if wf == "onet-16210-supplementary-virtual-features-currency-item":
        cu, it = _tok_pipe(f["currencies"]), f["items_n"]
        if not cu or type(it) is not int or it < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "currency_n": len(set(cu)), "items_n": it}
    if wf == "sw-go-context-param-audit":
        ci, st = f["ctx_idx"], f["stored_in_struct"]
        if type(ci) is not int or ci < 0 or type(st) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ctx_ok": ci == 0 and (not st)}
    if wf == "sw-go-defer-close-err-check":
        il, ec = f["in_loop"], f["err_checked"]
        if type(il) is not bool or type(ec) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "defer_ok": (not il) and ec}
    if wf == "sw-go-embed-glob-verify":
        pt, fl = _tok_pipe(f["patterns"]), _tok_pipe(f["files"])
        if not pt or fl is None:
            return _fail_rec(wf)
        m = len(set(pt) - set(fl))
        return {"task_id": wf, "status": "valid", "missing_n": m, "embed_ok": m == 0}
    if wf == "sw-go-errors-is-as-refactor":
        eq, as_ = f["eq_err_n"], f["assert_n"]
        if type(eq) is not int or type(as_) is not int or eq < 0 or as_ < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rewrites_n": eq + as_}
    if wf == "sw-go-struct-fieldalignment":
        sz = _num_pipe(f["sizes"])
        if not sz or any(v not in (1, 2, 4, 8) for v in sz):
            return _fail_rec(wf)
        def pack(vals: list[int]) -> int:
            pos = 0
            al = 1
            for v in vals:
                al = max(al, v)
                rem = pos % v
                if rem:
                    pos += v - rem
                pos += v
            rem = pos % al
            return pos + (al - rem if rem else 0)
        return {"task_id": wf, "status": "valid", "orig_bytes": pack(sz), "opt_bytes": pack(sorted(sz, reverse=True))}
    if wf == "sw-go-work-mod-consistency":
        wv, mv = f["work_ver"], _tok_pipe(f["mod_vers"])
        if not _str_ok(wv) or not mv:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drift_n": sum(1 for v in mv if v != wv.strip())}
    if wf == "sw-java-optional-rawtype-audit":
        ou, rt = f["opt_unguarded"], f["raw_types"]
        if type(ou) is not int or type(rt) is not int or ou < 0 or rt < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "issues_total": ou + rt, "clean": (ou + rt) == 0}
    return _fail_rec(wf)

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
            if any(type(v) is str and '"' in v for v in obj.values()) and not any(type(v) is str and '"' in v for v in bullets.values()):
                return [f"FIX: Remove stray double-quote characters inside string values (NO backslash-escaped quotes). Emit ONLY bullet key(s): [{pkeys}]."]
            if any(type(v) is str and "|" in v for v in bullets.values()):
                return [f"FIX: Pipe-delimited string mismatch. Copy EVERY item inside quotes in exact order, keeping ALL duplicate tokens and exact uppercase/lowercase verbatim (do NOT deduplicate, sort, or lowercase). Emit ONLY bullet key(s): [{pkeys}]."]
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
