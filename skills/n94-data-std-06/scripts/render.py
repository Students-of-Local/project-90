#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-06 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-csv-encoding-delimiter-sniff": ('delim', 'has_bom', 'has_header'),
    "std-csv-functional-dependency": ('pairs',),
    "std-csv-monotonic-sequence-audit": ('ids',),
    "std-csv-ragged-row-repair": ('expected_cols', 'row_counts'),
    "std-csv-referential-integrity": ('parent_ids', 'child_fks'),
    "std-csv-to-typed-parquet-plan": ('col_name', 'sample', 'has_lead_zero'),
    "std-date-ambiguous-dmy-mdy-detect": ('parts_a', 'parts_b'),
    "std-dbt-source-freshness-yaml": ('source_name', 'warn_hr', 'err_hr'),
    "std-dbt-sqlfluff-style-fix": ('has_select', 'kw_upper'),
    "std-dbt-unit-test-yaml-gen": ('model', 'input_rows', 'expect_rows'),
    "std-debezium-cdc-event-apply": ('ops',),
    "std-delta-log-checkpoint-audit": ('added', 'removed'),
    "std-parquet-rowgroup-sizing": ('row_bytes', 'target_mb'),
    "std-percentage-ratio-normalize": ('raw_val', 'unit'),
    "std-person-name-parse-split": ('full_name',),
    "std-pii-k-anonymity-check": ('group_sizes', 'k_min'),
    "std-pii-regex-luhn-scanner": ('text_tag', 'has_email', 'has_key'),
    "std-rfm-customer-segmentation": ('rec_days', 'freq', 'mon_cents'),
    "std-scientific-eng-num-normalize": ('mantissa', 'exp'),
    "std-si-prefix-unit-parse": ('val', 'prefix'),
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



def _r_sniff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, bm, hd = f["delim"], f["has_bom"], f["has_header"]
    if dm not in ("comma", "tab", "semi", "pipe") or type(bm) is not bool or type(hd) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "delim": dm, "bom": bm, "header": hd}

def _r_fd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _plist(f["pairs"])
    if not ps:
        return _inv(wf)
    seen: dict[str, str] = {}
    viol = 0
    for item in ps:
        if "=" not in item:
            return _inv(wf)
        x, y = item.split("=", 1)
        if x in seen and seen[x] != y:
            viol += 1
        seen[x] = y
    return {"task_id": wf, "status": "valid", "violations": viol, "fd_holds": viol == 0}

def _r_seq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ids = _pints(f["ids"])
    if not ids:
        return _inv(wf)
    dups = len(ids) - len(set(ids))
    gaps = sum(max(0, b - a - 1) for a, b in zip(sorted(set(ids)), sorted(set(ids))[1:]))
    return {"task_id": wf, "status": "valid", "dups": dups, "gaps": gaps}

def _r_rag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, rc = f["expected_cols"], _pints(f["row_counts"])
    if type(ec) is not int or ec <= 0 or not rc:
        return _inv(wf)
    bad = sum(1 for c in rc if c != ec)
    return {"task_id": wf, "status": "valid", "repaired_rows": bad, "rect_ok": bad == 0}

def _r_fk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pa, ch = _plist(f["parent_ids"]), _plist(f["child_fks"])
    if not pa or not ch:
        return _inv(wf)
    orph = [x for x in ch if x not in set(pa)]
    return {"task_id": wf, "status": "valid", "orphan_n": len(orph), "ri_ok": len(orph) == 0}

def _r_ptyp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, sm, lz = f["col_name"], f["sample"], f["has_lead_zero"]
    if not _ok_text(cn) or not _ok_text(sm) or type(lz) is not bool:
        return _inv(wf)
    inferred = "string" if lz else ("int64" if _is_digits(sm.strip(), allow_neg=True) else "string")
    return {"task_id": wf, "status": "valid", "col_name": cn.strip(), "parquet_type": inferred}

def _r_dmy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["parts_a"], f["parts_b"]
    if type(a) is not int or type(b) is not int or not (1 <= a <= 31) or not (1 <= b <= 31):
        return _inv(wf)
    fmt = "DMY" if a > 12 else ("MDY" if b > 12 else "AMBIGUOUS")
    return {"task_id": wf, "status": "valid", "date_fmt": fmt}

def _r_dbt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, wh, eh = f["source_name"], f["warn_hr"], f["err_hr"]
    if not _ok_text(sn) or type(wh) is not int or type(eh) is not int or wh <= 0 or eh < wh:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "source_name": sn.strip(), "sla_ok": eh > wh}

def _r_sqlf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, ku = f["has_select"], f["kw_upper"]
    if type(hs) is not bool or type(ku) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_fix": hs and ku}

def _r_dbtu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, ir, er = f["model"], f["input_rows"], f["expect_rows"]
    if not _ok_text(md) or type(ir) is not int or type(er) is not int or ir < 0 or er < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "model": md.strip(), "case_n": ir + er}

def _r_cdc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ops = _plist(f["ops"])
    if not ops or any(o not in ("c", "u", "d", "r") for o in ops):
        return _inv(wf)
    live = sum(1 for o in ops if o in ("c", "r")) - sum(1 for o in ops if o == "d")
    return {"task_id": wf, "status": "valid", "events_n": len(ops), "live_delta": live}

def _r_delta(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, rm = _plist(f["added"]), _plist(f["removed"])
    if not ad or rm is None:
        return _inv(wf)
    act = set(ad) - set(rm)
    return {"task_id": wf, "status": "valid", "active_n": len(act)}

def _r_pq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rb, tm = f["row_bytes"], f["target_mb"]
    if type(rb) is not int or type(tm) is not int or rb <= 0 or tm <= 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "est_rows": (tm * 1024 * 1024) // rb}

def _r_pct(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rv, un = f["raw_val"], f["unit"]
    if type(rv) is not int or un not in ("pct", "bps"):
        return _inv(wf)
    bps = rv * 100 if un == "pct" else rv
    return {"task_id": wf, "status": "valid", "bps": bps}

def _r_name(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn = f["full_name"]
    if not _ok_text(fn):
        return _inv(wf)
    toks = fn.strip().split()
    if not toks:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "first": toks[0], "last": toks[-1], "parts_n": len(toks)}

def _r_kanon(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs, km = _pints(f["group_sizes"]), f["k_min"]
    if not gs or type(km) is not int or km <= 0:
        return _inv(wf)
    bad = sum(1 for g in gs if g < km)
    return {"task_id": wf, "status": "valid", "viol_groups": bad, "k_anon_ok": bad == 0}

def _r_pii(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tt, he, hk = f["text_tag"], f["has_email"], f["has_key"]
    if not _ok_text(tt) or type(he) is not bool or type(hk) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "tag": tt.strip(), "pii_hits": int(he) + int(hk)}

def _r_rfm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, fr, mc = f["rec_days"], f["freq"], f["mon_cents"]
    if any(type(x) is not int or x < 0 for x in (rc, fr, mc)):
        return _inv(wf)
    seg = "champion" if rc <= 30 and fr >= 5 else ("at_risk" if rc > 90 else "regular")
    return {"task_id": wf, "status": "valid", "segment": seg}

def _r_sci(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, ex = f["mantissa"], f["exp"]
    if type(mt) is not int or type(ex) is not int or not (-12 <= ex <= 12):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "mantissa": mt, "exp": ex, "is_small": ex < 0}

def _r_si(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vl, pf = f["val"], f["prefix"]
    mult = {"": 1, "k": 1000, "M": 1000000, "Ki": 1024, "Mi": 1048576}
    if type(vl) is not int or vl < 0 or pf not in mult:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "base_val": vl * mult[pf]}

HANDLERS = {
    "std-csv-encoding-delimiter-sniff": _r_sniff,
    "std-csv-functional-dependency": _r_fd,
    "std-csv-monotonic-sequence-audit": _r_seq,
    "std-csv-ragged-row-repair": _r_rag,
    "std-csv-referential-integrity": _r_fk,
    "std-csv-to-typed-parquet-plan": _r_ptyp,
    "std-date-ambiguous-dmy-mdy-detect": _r_dmy,
    "std-dbt-source-freshness-yaml": _r_dbt,
    "std-dbt-sqlfluff-style-fix": _r_sqlf,
    "std-dbt-unit-test-yaml-gen": _r_dbtu,
    "std-debezium-cdc-event-apply": _r_cdc,
    "std-delta-log-checkpoint-audit": _r_delta,
    "std-parquet-rowgroup-sizing": _r_pq,
    "std-percentage-ratio-normalize": _r_pct,
    "std-person-name-parse-split": _r_name,
    "std-pii-k-anonymity-check": _r_kanon,
    "std-pii-regex-luhn-scanner": _r_pii,
    "std-rfm-customer-segmentation": _r_rfm,
    "std-scientific-eng-num-normalize": _r_sci,
    "std-si-prefix-unit-parse": _r_si,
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
