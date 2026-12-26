#!/usr/bin/env python3
"""Strict deterministic renderer for n95-vl-05 (13 multimodal-vl workflows + unreadable-image refusal)."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_FIELDS: dict[str, dict[str, str]] = {
    "form-1099-photo-extract": {
        "form_type": "str",
        "tin": "str",
        "tax_yr": "int",
        "box1": "str"
    },
    "insurance-card-ocr": {
        "member": "str",
        "rxbin": "str",
        "rxpcn": "str",
        "copay": "str"
    },
    "multimodal-wiring-diagram-bom": {
        "from_pin": "str",
        "to_pin": "str",
        "color": "str",
        "awg": "int"
    },
    "ops-vl-bank-check-micr-routing": {
        "routing9": "str",
        "num_amt": "str",
        "words_amt": "str"
    },
    "ops-vl-expense-receipt-fx-pair": {
        "local_amt": "str",
        "fx_x100": "int",
        "usd_amt": "str"
    },
    "ops-vl-insurance-policy-dec-ocr": {
        "policy": "str",
        "cov_a": "str",
        "cov_b": "str",
        "total": "str"
    },
    "ops-vl-pharmacy-mar-chart-ocr": {
        "med": "str",
        "mg": "int",
        "checked": "int",
        "freq": "int"
    },
    "ops-vl-scanned-invoice-po-match": {
        "po": "str",
        "inv_amt": "str",
        "po_amt": "str"
    },
    "ops-vl-utility-meter-ocr-bounds": {
        "prev_r": "int",
        "curr_r": "int",
        "bill_days": "int"
    },
    "ops-vl-whiteboard-er-schema-sql": {
        "tbl": "str",
        "pk": "str",
        "fk_tbl": "str"
    },
    "paystub-photo-reconcile": {
        "gross": "str",
        "tax": "str",
        "ded": "str",
        "net": "str"
    },
    "server-rack-port-ocr": {
        "u_start": "int",
        "u_end": "int",
        "port": "str"
    },
    "w2-photo-extract": {
        "ein": "str",
        "box1": "str",
        "box3": "str",
        "box4": "str"
    }
}


def _has_ctl(val: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _ascii_num(tok: str) -> bool:
    return bool(tok) and all("0" <= c <= "9" for c in tok)


def _sql_ident(name: str) -> bool:
    if not name or len(name) > 64:
        return False
    first = name[0]
    if not (("A" <= first <= "Z") or ("a" <= first <= "z") or first == "_"):
        return False
    return all(("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" for ch in name[1:])


def _to_cents(raw: str) -> int | None:
    s = raw.strip()
    for pfx in ("USD", "EUR", "GBP", "CAD"):
        if s.upper().startswith(pfx):
            s = s[len(pfx):].strip()
            break
    if s.startswith("$"):
        s = s[1:].strip()
    s = s.replace(",", "")
    if not s or s.startswith("-"):
        return None
    if "." in s:
        parts = s.split(".")
        if len(parts) != 2 or not _ascii_num(parts[0]) or len(parts[0]) > 15 or not _ascii_num(parts[1]) or len(parts[1]) > 2:
            return None
        frac = parts[1] + ("0" * (2 - len(parts[1])))
        return int(parts[0]) * 100 + int(frac)
    if not _ascii_num(s) or len(s) > 15:
        return None
    return int(s) * 100


def _aba_check(r: str) -> bool:
    if len(r) != 9 or not _ascii_num(r):
        return False
    w = (3, 7, 1, 3, 7, 1, 3, 7, 1)
    return sum(int(ch) * wt for ch, wt in zip(r, w)) % 10 == 0


def _ein_check(s: str) -> bool:
    parts = s.split("-")
    return len(parts) == 2 and len(parts[0]) == 2 and len(parts[1]) == 7 and _ascii_num(parts[0]) and _ascii_num(parts[1])


def _valid_fields(slug: str, f: dict[str, Any]) -> bool:
    if type(f) is not dict:
        return False
    spec = SPEC_FIELDS[slug]
    if set(f.keys()) != set(spec.keys()):
        return False
    for k, kind in spec.items():
        v = f[k]
        if kind == "int" and type(v) is not int:
            return False
        if kind == "bool" and type(v) is not bool:
            return False
        if kind == "str" and (type(v) is not str or not v.strip() or _has_ctl(v)):
            return False
    return True


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return {"task_id": "invalid", "status": "invalid", "error": "bad_shape"}
    wf = payload["workflow"]
    f = payload["fields"]
    if type(wf) is not str or _has_ctl(wf):
        return {"task_id": "invalid", "status": "invalid", "error": "bad_shape"}
    if wf == "unreadable-image":
        if type(f) is not dict or len(f) != 0:
            return {"task_id": "unreadable-image", "status": "invalid", "error": "bad_input"}
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    if wf not in SPEC_FIELDS or not _valid_fields(wf, f):
        return {"task_id": wf if wf in SPEC_FIELDS else "invalid", "status": "invalid", "error": "bad_input"}
    if wf == "form-1099-photo-extract":
        b1 = _to_cents(f["box1"])
        if b1 is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        tok = _ein_check(f["tin"]) and b1 >= 0
        return {"task_id": wf, "status": "valid" if tok else "invalid", "form_type": f["form_type"], "tin_ok": tok, "box1_c": b1}
    if wf == "insurance-card-ocr":
        cp = _to_cents(f["copay"])
        if cp is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        bok = len(f["rxbin"]) == 6 and _ascii_num(f["rxbin"])
        return {"task_id": wf, "status": "valid" if bok else "invalid", "member": f["member"], "rxbin_ok": bok, "copay_c": cp}
    if wf == "multimodal-wiring-diagram-bom":
        dok = f["from_pin"] != f["to_pin"]
        aok = 10 <= f["awg"] <= 30
        return {"task_id": wf, "status": "valid" if (dok and aok) else "invalid", "route": f"{f['from_pin']}->{f['to_pin']}", "distinct_ok": dok, "awg_ok": aok}
    if wf == "ops-vl-bank-check-micr-routing":
        nc, wc = _to_cents(f["num_amt"]), _to_cents(f["words_amt"])
        if nc is None or wc is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        aok = _aba_check(f["routing9"])
        mok = nc == wc
        both = aok and mok
        return {"task_id": wf, "status": "valid" if both else "invalid", "aba_ok": aok, "amt_match": mok, "all_ok": both}
    if wf == "ops-vl-expense-receipt-fx-pair":
        lc, uc = _to_cents(f["local_amt"]), _to_cents(f["usd_amt"])
        if lc is None or uc is None or f["fx_x100"] <= 0:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        cu = (lc * f["fx_x100"] + 50) // 100
        d = cu - uc
        ok = abs(d) <= 2
        return {"task_id": wf, "status": "valid" if ok else "invalid", "calc_usd_c": cu, "diff_c": d, "ok": ok}
    if wf == "ops-vl-insurance-policy-dec-ocr":
        ca, cb, tot = _to_cents(f["cov_a"]), _to_cents(f["cov_b"]), _to_cents(f["total"])
        if ca is None or cb is None or tot is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        sc = ca + cb
        ok = sc == tot
        return {"task_id": wf, "status": "valid" if ok else "invalid", "policy": f["policy"], "sum_c": sc, "ok": ok}
    if wf == "ops-vl-pharmacy-mar-chart-ocr":
        if f["checked"] < 0 or f["freq"] <= 0:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        ok = f["checked"] == f["freq"]
        return {"task_id": wf, "status": "valid" if ok else "invalid", "med": f["med"], "slot_ok": ok, "freq": f["freq"]}
    if wf == "ops-vl-scanned-invoice-po-match":
        ic, pc = _to_cents(f["inv_amt"]), _to_cents(f["po_amt"])
        if ic is None or pc is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        po_norm = "-".join(part.strip() for part in f["po"].split("-"))
        ov = ic - pc
        return {"task_id": wf, "status": "valid" if ov == 0 else "invalid", "po": po_norm, "over_c": ov, "matched": ov == 0}
    if wf == "ops-vl-utility-meter-ocr-bounds":
        if f["prev_r"] < 0 or f["curr_r"] < 0:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        dl = f["curr_r"] - f["prev_r"]
        dok = 25 <= f["bill_days"] <= 36
        both = dl >= 0 and dok
        return {"task_id": wf, "status": "valid" if both else "invalid", "delta": dl, "days_ok": dok, "all_ok": both}
    if wf == "ops-vl-whiteboard-er-schema-sql":
        fkt = f["fk_tbl"].removesuffix("_id")
        if not fkt or not _sql_ident(f["tbl"]) or not _sql_ident(f["pk"]) or not _sql_ident(fkt):
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        ddl = f"CREATE TABLE {f['tbl']} ({f['pk']} INT PRIMARY KEY, {fkt}_id INT)"
        return {"task_id": wf, "status": "valid", "ddl": ddl, "has_fk": True}
    if wf == "paystub-photo-reconcile":
        gr, tx, dd, nt = _to_cents(f["gross"]), _to_cents(f["tax"]), _to_cents(f["ded"]), _to_cents(f["net"])
        if gr is None or tx is None or dd is None or nt is None:
            return {"task_id": wf, "status": "invalid", "error": "bad_input"}
        cn = gr - tx - dd
        d = cn - nt
        return {"task_id": wf, "status": "valid" if d == 0 else "invalid", "calc_net_c": cn, "diff_c": d, "ok": d == 0}
    if wf == "server-rack-port-ocr":
        rok = 1 <= f["u_start"] <= f["u_end"] <= 42
        return {"task_id": wf, "status": "valid" if rok else "invalid", "u_span": f["u_end"] - f["u_start"] + 1, "range_ok": rok, "port": f["port"]}
    b3, b4 = _to_cents(f["box3"]), _to_cents(f["box4"])
    if _to_cents(f["box1"]) is None or b3 is None or b4 is None:
        return {"task_id": wf, "status": "invalid", "error": "bad_input"}
    eok = _ein_check(f["ein"])
    ss = (b3 * 62 + 500) // 1000
    sok = abs(b4 - ss) <= 2
    both = eok and sok
    return {"task_id": wf, "status": "valid" if both else "invalid", "ein_ok": eok, "ss_ok": sok, "all_ok": both}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--input", default=None)
    args = parser.parse_args(argv)
    if args.input:
        raw = Path(args.input).read_text(encoding="utf-8")
    elif args.output:
        raw = Path(args.output).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else None
    except Exception:
        print("FIX: Malformed JSON input.")
        return 1
    out = render(data)
    if out.get("error") in ("bad_shape", "bad_input"):
        print(f"FIX: Invalid renderer payload ({out['error']}).")
        return 1
    print(json.dumps(out, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
