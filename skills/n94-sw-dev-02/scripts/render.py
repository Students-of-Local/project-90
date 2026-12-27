#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-fzf-preview-cmd-safe": ('uses_single_q', 'raw_interp'),
    "sec-gh-actions-rerun-audit": ('run_id', 'job_failed'),
    "sec-gh-cli-jq-query-argv": ('method', 'endpoint'),
    "sec-gpg-detach-verify-argv": ('has_asc', 'fpr_len'),
    "sec-helm-diff-upgrade-argv": ('atomic', 'dry_run'),
    "sec-hyperfine-bench-argv": ('warmup', 'runs'),
    "sec-imagemagick-vips-argv": ('width_px', 'strip_meta'),
    "sec-inotify-fswatch-debounce": ('debounce_ms', 'has_ignore'),
    "sec-ip-route-addr-parse": ('iface', 'is_up'),
    "sec-iperf3-json-summary": ('mbps', 'retrans'),
    "sec-justfile-recipe-gen": ('recipe', 'has_doc'),
    "sec-perf-stat-flame-parse": ('insns', 'cycles'),
    "sqlite-cli-import-sql": ('tbl', 'col_cnt'),
    "json-schema-from-sample": ('req_cnt', 'addl_props'),
    "json-to-go-struct-gen": ('struct_name', 'field_cnt'),
    "json-to-sql-ddl-gen": ('dialect', 'has_pk'),
    "lint-fix-explain": ('rule', 'changed_lines'),
    "makefile-targets-gen": ('targets', 'phony_ok'),
    "mock-fixture-gen": ('boundary_cnt', 'seed'),
    "npm-package-exports-lint": ('has_esm', 'has_cjs', 'has_types'),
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



def _r_fzf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sq, ri = f["uses_single_q"], f["raw_interp"]
    if type(sq) is not bool or type(ri) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_cmd": sq and not ri}

def _r_ghr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rid, jf = f["run_id"], f["job_failed"]
    if type(rid) is not int or rid <= 0 or type(jf) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "run_id": rid, "inspect_logs": jf}

def _r_ghjq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, ep = f["method"], f["endpoint"]
    if mt not in ("GET", "POST", "DELETE") or not _ok_text(ep): return _inv(wf)
    return {"task_id": wf, "status": "valid", "read_only": mt == "GET", "endpoint": ep.strip()}

def _r_gpg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ha, fl = f["has_asc"], f["fpr_len"]
    if type(ha) is not bool or type(fl) is not int or fl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "verify_ok": ha and fl == 40}

def _r_hlm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at, dr = f["atomic"], f["dry_run"]
    if type(at) is not bool or type(dr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_upgrade": at or dr}

def _r_hyp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wm, rn = f["warmup"], f["runs"]
    if type(wm) is not int or type(rn) is not int or wm < 0 or rn <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bench_ok": wm >= 1 and rn >= 5}

def _r_img(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wp, sm = f["width_px"], f["strip_meta"]
    if type(wp) is not int or wp <= 0 or type(sm) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "width_px": wp, "exif_safe": sm}

def _r_ino(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    db, hi = f["debounce_ms"], f["has_ignore"]
    if type(db) is not int or db < 0 or type(hi) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "watch_ok": db >= 100 and hi}

def _r_ip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ifc, up = f["iface"], f["is_up"]
    if not _ok_text(ifc) or type(up) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "iface": ifc.strip(), "active": up}

def _r_ipf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mb, rt = f["mbps"], f["retrans"]
    if type(mb) is not int or type(rt) is not int or mb < 0 or rt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gbps_x10": mb // 100, "clean_link": rt == 0}

def _r_jst(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, hd = f["recipe"], f["has_doc"]
    if not _ok_text(rc) or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "recipe": rc.strip().lower(), "documented": hd}

def _r_prf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ins, cyc = f["insns"], f["cycles"]
    if type(ins) is not int or type(cyc) is not int or ins < 0 or cyc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ipc_x100": (ins * 100) // cyc}

def _r_sqli(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tb, cc = f["tbl"], f["col_cnt"]
    if not _ok_text(tb) or type(cc) is not int or cc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "table": tb.strip().lower(), "col_cnt": cc}

def _r_jsc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, ap = f["req_cnt"], f["addl_props"]
    if type(rc) is not int or rc < 0 or type(ap) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "strict_schema": not ap, "req_cnt": rc}

def _r_go(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, fc = f["struct_name"], f["field_cnt"]
    if not _ok_text(sn) or type(fc) is not int or fc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "go_type": sn.strip(), "field_cnt": fc}

def _r_ddl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, hp = f["dialect"], f["has_pk"]
    if dl not in ("sqlite", "postgres") or type(hp) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dialect": dl, "pk_ok": hp}

def _r_lnt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rl, cl = f["rule"], f["changed_lines"]
    if not _ok_text(rl) or type(cl) is not int or cl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rule": rl.strip(), "minimal": cl <= 10}

def _r_mk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, po = _plist(f["targets"]), f["phony_ok"]
    if not ts or type(po) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "target_cnt": len(ts), "phony_ok": po}

def _r_fix(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bc, sd = f["boundary_cnt"], f["seed"]
    if type(bc) is not int or type(sd) is not int or bc < 0 or sd < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "boundary_cnt": bc, "det_ok": sd >= 0}

def _r_npm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    he, hc, ht = f["has_esm"], f["has_cjs"], f["has_types"]
    if type(he) is not bool or type(hc) is not bool or type(ht) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dual_pkg_ok": he and hc and ht}

HANDLERS = {
    "sec-fzf-preview-cmd-safe": _r_fzf, "sec-gh-actions-rerun-audit": _r_ghr,
    "sec-gh-cli-jq-query-argv": _r_ghjq, "sec-gpg-detach-verify-argv": _r_gpg,
    "sec-helm-diff-upgrade-argv": _r_hlm, "sec-hyperfine-bench-argv": _r_hyp,
    "sec-imagemagick-vips-argv": _r_img, "sec-inotify-fswatch-debounce": _r_ino,
    "sec-ip-route-addr-parse": _r_ip, "sec-iperf3-json-summary": _r_ipf,
    "sec-justfile-recipe-gen": _r_jst, "sec-perf-stat-flame-parse": _r_prf,
    "sqlite-cli-import-sql": _r_sqli, "json-schema-from-sample": _r_jsc,
    "json-to-go-struct-gen": _r_go, "json-to-sql-ddl-gen": _r_ddl,
    "lint-fix-explain": _r_lnt, "makefile-targets-gen": _r_mk,
    "mock-fixture-gen": _r_fix, "npm-package-exports-lint": _r_npm,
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
