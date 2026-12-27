#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_doc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, rn = f["module"], f["rev_n"]
    if not _ok_text(md) or type(rn) is not int or rn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "module": md.strip(), "rev_n": rn}

def _r_man(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gd, sn = f["guide"], f["steps_n"]
    if not _ok_text(gd) or type(sn) is not int or sn <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "guide": gd.strip(), "steps_n": sn}

def _r_flow(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nn, en = f["nodes_n"], f["edges_n"]
    if type(nn) is not int or type(en) is not int or nn <= 0 or en < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "connected_ok": en >= nn - 1}

def _r_sys(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sy, isn = f["system"], f["issues_n"]
    if not _ok_text(sy) or type(isn) is not int or isn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "system": sy.strip(), "needs_fix": isn > 0}

def _r_rev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, pn = f["devs_n"], f["prs_n"]
    if type(dn) is not int or type(pn) is not int or dn <= 0 or pn < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "prs_per_dev": (pn + dn - 1) // dn}

def _r_cmd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cm, ec = f["cmd"], f["exit_code"]
    if not _ok_text(cm) or type(ec) is not int:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "cmd": cm.strip(), "ok": ec == 0}

def _r_eval(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, mp = f["score"], f["min_pass"]
    if type(sc) is not int or type(mp) is not int or sc < 0 or mp < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "recommended": sc >= mp}

def _r_read(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, nt = f["pages_n"], f["notes_n"]
    if type(pg) is not int or type(nt) is not int or pg < 0 or nt < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "pages_n": pg, "notes_n": nt}

def _r_prob(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, hr = f["severity"], f["has_repro"]
    if sv not in ("low", "med", "high") or type(hr) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "escalate": sv == "high" and hr}

def _r_sch(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tn, ch = f["tasks_n"], f["cap_hr"]
    if type(tn) is not int or type(ch) is not int or tn < 0 or ch <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "tasks_n": tn, "avg_hr": ch // tn if tn > 0 else 0}

def _r_hw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, rg = f["cores_n"], f["ram_gb"]
    if type(cn) is not int or type(rg) is not int or cn <= 0 or rg <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "gb_per_core": rg // cn}

def _r_spec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    si, hi = f["spec_id"], f["has_install"]
    if not _ok_text(si) or type(hi) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "spec_id": si.strip(), "complete": hi}

def _r_game(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, it = _plist(f["currencies"]), f["items_n"]
    if not cu or type(it) is not int or it < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "currency_n": len(set(cu)), "items_n": it}

def _r_ctx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ci, st = f["ctx_idx"], f["stored_in_struct"]
    if type(ci) is not int or ci < 0 or type(st) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "ctx_ok": ci == 0 and (not st)}

def _r_def(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    il, ec = f["in_loop"], f["err_checked"]
    if type(il) is not bool or type(ec) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "defer_ok": (not il) and ec}

def _r_emb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, fl = _plist(f["patterns"]), _plist(f["files"])
    if not pt or fl is None:
        return _inv(wf)
    miss = len(set(pt) - set(fl))
    return {"task_id": wf, "status": "valid", "missing_n": miss, "embed_ok": miss == 0}

def _r_err(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    eq, as_ = f["eq_err_n"], f["assert_n"]
    if type(eq) is not int or type(as_) is not int or eq < 0 or as_ < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "rewrites_n": eq + as_}

def _r_alg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz = _pints(f["sizes"])
    if not sz or any(s not in (1, 2, 4, 8) for s in sz):
        return _inv(wf)
    def calc_bytes(seq: list[int]) -> int:
        off = 0
        mx = 1
        for a in seq:
            mx = max(mx, a)
            pad = (-off) % a
            off += pad + a
        return off + ((-off) % mx)
    orig = calc_bytes(sz)
    opt = calc_bytes(sorted(sz, reverse=True))
    return {"task_id": wf, "status": "valid", "orig_bytes": orig, "opt_bytes": opt}

def _r_work(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wv, mv = f["work_ver"], _plist(f["mod_vers"])
    if not _ok_text(wv) or not mv:
        return _inv(wf)
    drift = sum(1 for v in mv if v != wv.strip())
    return {"task_id": wf, "status": "valid", "drift_n": drift}

def _r_java(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ou, rt = f["opt_unguarded"], f["raw_types"]
    if type(ou) is not int or type(rt) is not int or ou < 0 or rt < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "issues_total": ou + rt, "clean": (ou + rt) == 0}

HANDLERS = {
    "onet-1269-compile-write-documentation-program-development": _r_doc,
    "onet-1274-write-contribute-instructions-manuals-guide": _r_man,
    "onet-1276-prepare-detailed-workflow-charts-diagrams": _r_flow,
    "onet-1277-perform-analysis-programming-tasks-maintain": _r_sys,
    "onet-1279-assign-coordinate-review-programming-personnel": _r_rev,
    "onet-1283-enter-commands-observe-functioning-verify": _r_cmd,
    "onet-1292-prepare-evaluations-software-hardware-recommend": _r_eval,
    "onet-1293-read-trade-magazines-technical-manuals": _r_read,
    "onet-14623-analyze-problems-develop-solutions-involving": _r_prob,
    "onet-14624-assign-schedule-tasks-meet-priorities": _r_sch,
    "onet-14633-design-computers-software-runs-them": _r_hw,
    "onet-14668-document-design-specifications-installation-instr": _r_spec,
    "onet-16210-supplementary-virtual-features-currency-item": _r_game,
    "sw-go-context-param-audit": _r_ctx,
    "sw-go-defer-close-err-check": _r_def,
    "sw-go-embed-glob-verify": _r_emb,
    "sw-go-errors-is-as-refactor": _r_err,
    "sw-go-struct-fieldalignment": _r_alg,
    "sw-go-work-mod-consistency": _r_work,
    "sw-java-optional-rawtype-audit": _r_java,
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
