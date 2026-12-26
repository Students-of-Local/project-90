#!/usr/bin/env python3
"""Clean-room independent verifier for n95-vl-05 (13 multimodal-vl workflows + unreadable-image refusal)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

IN_SCHEMA: dict[str, dict[str, str]] = {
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
OUT_SCHEMA: dict[str, dict[str, str]] = {
    "form-1099-photo-extract": {
        "task_id": "str",
        "status": "str",
        "form_type": "str",
        "tin_ok": "bool",
        "box1_c": "int"
    },
    "insurance-card-ocr": {
        "task_id": "str",
        "status": "str",
        "member": "str",
        "rxbin_ok": "bool",
        "copay_c": "int"
    },
    "multimodal-wiring-diagram-bom": {
        "task_id": "str",
        "status": "str",
        "route": "str",
        "distinct_ok": "bool",
        "awg_ok": "bool"
    },
    "ops-vl-bank-check-micr-routing": {
        "task_id": "str",
        "status": "str",
        "aba_ok": "bool",
        "amt_match": "bool",
        "all_ok": "bool"
    },
    "ops-vl-expense-receipt-fx-pair": {
        "task_id": "str",
        "status": "str",
        "calc_usd_c": "int",
        "diff_c": "int",
        "ok": "bool"
    },
    "ops-vl-insurance-policy-dec-ocr": {
        "task_id": "str",
        "status": "str",
        "policy": "str",
        "sum_c": "int",
        "ok": "bool"
    },
    "ops-vl-pharmacy-mar-chart-ocr": {
        "task_id": "str",
        "status": "str",
        "med": "str",
        "slot_ok": "bool",
        "freq": "int"
    },
    "ops-vl-scanned-invoice-po-match": {
        "task_id": "str",
        "status": "str",
        "po": "str",
        "over_c": "int",
        "matched": "bool"
    },
    "ops-vl-utility-meter-ocr-bounds": {
        "task_id": "str",
        "status": "str",
        "delta": "int",
        "days_ok": "bool",
        "all_ok": "bool"
    },
    "ops-vl-whiteboard-er-schema-sql": {
        "task_id": "str",
        "status": "str",
        "ddl": "str",
        "has_fk": "bool"
    },
    "paystub-photo-reconcile": {
        "task_id": "str",
        "status": "str",
        "calc_net_c": "int",
        "diff_c": "int",
        "ok": "bool"
    },
    "server-rack-port-ocr": {
        "task_id": "str",
        "status": "str",
        "u_span": "int",
        "range_ok": "bool",
        "port": "str"
    },
    "w2-photo-extract": {
        "task_id": "str",
        "status": "str",
        "ein_ok": "bool",
        "ss_ok": "bool",
        "all_ok": "bool"
    }
}


def _ctl_bad(s: str) -> bool:
    for c in s:
        cat = unicodedata.category(c)
        if cat == "Cc" or cat == "Cf":
            return True
    return False


MONEY_KEYS: dict[str, tuple[str, ...]] = {
    "form-1099-photo-extract": ("box1",),
    "insurance-card-ocr": ("copay",),
    "ops-vl-bank-check-micr-routing": ("num_amt", "words_amt"),
    "ops-vl-expense-receipt-fx-pair": ("local_amt", "usd_amt"),
    "ops-vl-insurance-policy-dec-ocr": ("cov_a", "cov_b", "total"),
    "ops-vl-scanned-invoice-po-match": ("inv_amt", "po_amt"),
    "paystub-photo-reconcile": ("gross", "tax", "ded", "net"),
    "w2-photo-extract": ("box1", "box3", "box4"),
}


def _ident_safe(tok: str) -> bool:
    if len(tok) == 0 or len(tok) > 64:
        return False
    c0 = tok[0]
    if not (("a" <= c0 <= "z") or ("A" <= c0 <= "Z") or c0 == "_"):
        return False
    for ch in tok[1:]:
        if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_"):
            return False
    return True


def _only_09(s: str) -> bool:
    if len(s) == 0:
        return False
    for c in s:
        if c < "0" or c > "9":
            return False
    return True


def _parse_money_cents(val: str) -> int | None:
    t = val.strip()
    for code in ("USD", "EUR", "GBP", "CAD"):
        if t.upper().startswith(code):
            t = t[len(code):].strip()
            break
    if t.startswith("$"):
        t = t[1:].strip()
    t = t.replace(",", "")
    if not t or t[0] == "-":
        return None
    if "." in t:
        seg = t.split(".")
        if len(seg) != 2 or not _only_09(seg[0]) or len(seg[0]) > 15 or not _only_09(seg[1]) or len(seg[1]) > 2:
            return None
        return int(seg[0]) * 100 + int(seg[1].ljust(2, "0"))
    return int(t) * 100 if (_only_09(t) and len(t) <= 15) else None


def _type_match(v: Any, k: str) -> bool:
    if k == "int":
        return type(v) is int
    if k == "bool":
        return type(v) is bool
    return type(v) is str and bool(v.strip()) and not _ctl_bad(v)


def _strict_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_strict_eq(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
    return a == b


def _routing_aba_valid(seq: str) -> bool:
    if len(seq) != 9 or not _only_09(seq):
        return False
    d = [int(ch) for ch in seq]
    tot = 3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5] + d[8])
    return tot % 10 == 0


def _tax_id_valid(txt: str) -> bool:
    return len(txt) == 10 and txt[2] == "-" and _only_09(txt[:2]) and _only_09(txt[3:])


def _validate_rendered(obj: dict[str, Any]) -> list[str]:
    tid = obj.get("task_id")
    st = obj.get("status")
    if type(tid) is not str or _ctl_bad(tid):
        return ["FIX: task_id must be a clean string."]
    if tid == "unreadable-image":
        if obj != {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}:
            return ['FIX: Refusal must be exact {"task_id":"unreadable-image","status":"needs_more_data","reason":"unreadable_image"}.']
        return []
    if tid not in OUT_SCHEMA:
        return ["FIX: Unknown task_id slug; copy an exact slug from SKILL.md."]
    if st not in ("valid", "invalid"):
        return ["FIX: status must be 'valid' or 'invalid'."]
    spec = OUT_SCHEMA[tid]
    if set(obj.keys()) != set(spec.keys()):
        return [f"FIX: Rendered keys mismatch for {tid}; expected {sorted(spec.keys())}."]
    for k, kind in spec.items():
        if not _type_match(obj[k], kind):
            return [f"FIX: Field {k!r} has wrong type or control characters."]
    return []


def check_runtime(case: dict[str, Any], output: str) -> list[str]:
    del case
    s = (output or "").strip()
    if not s:
        return ['FIX: Empty output; return minified JSON {"workflow":"...","fields":{...}}.']
    try:
        node = json.loads(s)
    except Exception as exc:
        return [f"FIX: Malformed JSON ({type(exc).__name__})."]
    if type(node) is not dict:
        return ["FIX: Root value must be a JSON object."]
    if "task_id" in node and "status" in node:
        return _validate_rendered(node)
    if set(node.keys()) != {"workflow", "fields"}:
        return ["FIX: Root object must contain exactly keys 'workflow' and 'fields'."]
    slug = node["workflow"]
    vals = node["fields"]
    if type(slug) is not str or _ctl_bad(slug):
        return ["FIX: workflow must be a clean string."]
    if type(vals) is not dict:
        return ["FIX: 'fields' must be a JSON object."]
    if slug == "unreadable-image":
        if len(vals) != 0:
            return ["FIX: unreadable-image must have empty fields {}."]
        return []
    if slug not in IN_SCHEMA:
        return ["FIX: Unknown workflow slug; copy an exact slug from SKILL.md."]
    spec = IN_SCHEMA[slug]
    miss = sorted(set(spec) - set(vals))
    extra = sorted(set(vals) - set(spec))
    errs: list[str] = []
    if miss:
        errs.append(f"FIX: Missing fields {miss} for {slug}.")
    if extra:
        errs.append(f"FIX: Extra fields {extra} for {slug}.")
    for k, kind in spec.items():
        if k in vals and not _type_match(vals[k], kind):
            errs.append(f"FIX: Field {k!r} must be bare unquoted {kind} with no control chars.")
    if slug == "ops-vl-bank-check-micr-routing" and "routing9" in vals and type(vals["routing9"]) is str:
        if len(vals["routing9"]) != 9 or not _only_09(vals["routing9"]):
            errs.append("FIX: routing9 must be EXACTLY 9 ASCII digits from the bottom ABA Routing line (NOT the top-right Check #).")
    for mk in MONEY_KEYS.get(slug, ()):
        if mk in vals and type(vals[mk]) is str and _parse_money_cents(vals[mk]) is None:
            errs.append(f"FIX: {mk} must be a valid non-negative currency amount (e.g. $X.XX), NOT label text.")
    return errs


def compute_expected(doc: dict[str, Any]) -> dict[str, Any]:
    if type(doc) is not dict or set(doc.keys()) != {"workflow", "fields"}:
        return {"task_id": "invalid", "status": "invalid", "error": "bad_shape"}
    w = doc["workflow"]
    x = doc["fields"]
    if type(w) is not str or _ctl_bad(w) or type(x) is not dict:
        return {"task_id": "invalid", "status": "invalid", "error": "bad_shape"}
    if w == "unreadable-image":
        if len(x) != 0:
            return {"task_id": "unreadable-image", "status": "invalid", "error": "bad_input"}
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    if w not in IN_SCHEMA:
        return {"task_id": "invalid", "status": "invalid", "error": "bad_input"}
    spec = IN_SCHEMA[w]
    if set(x.keys()) != set(spec.keys()) or any(not _type_match(x[k], kind) for k, kind in spec.items()):
        return {"task_id": w, "status": "invalid", "error": "bad_input"}
    if w == "form-1099-photo-extract":
        b1 = _parse_money_cents(x["box1"])
        if b1 is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        ok_t = _tax_id_valid(x["tin"]) and b1 >= 0
        return {"task_id": w, "status": "valid" if ok_t else "invalid", "form_type": x["form_type"], "tin_ok": ok_t, "box1_c": b1}
    if w == "insurance-card-ocr":
        cp = _parse_money_cents(x["copay"])
        if cp is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        ok_b = len(x["rxbin"]) == 6 and _only_09(x["rxbin"])
        return {"task_id": w, "status": "valid" if ok_b else "invalid", "member": x["member"], "rxbin_ok": ok_b, "copay_c": cp}
    if w == "multimodal-wiring-diagram-bom":
        ok_d = x["from_pin"] != x["to_pin"]
        ok_a = 10 <= x["awg"] <= 30
        return {"task_id": w, "status": "valid" if (ok_d and ok_a) else "invalid", "route": f"{x['from_pin']}->{x['to_pin']}", "distinct_ok": ok_d, "awg_ok": ok_a}
    if w == "ops-vl-bank-check-micr-routing":
        nc, wc = _parse_money_cents(x["num_amt"]), _parse_money_cents(x["words_amt"])
        if nc is None or wc is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        ok_a = _routing_aba_valid(x["routing9"])
        ok_m = nc == wc
        both = ok_a and ok_m
        return {"task_id": w, "status": "valid" if both else "invalid", "aba_ok": ok_a, "amt_match": ok_m, "all_ok": both}
    if w == "ops-vl-expense-receipt-fx-pair":
        lc, uc = _parse_money_cents(x["local_amt"]), _parse_money_cents(x["usd_amt"])
        if lc is None or uc is None or x["fx_x100"] <= 0:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        est = (lc * x["fx_x100"] + 50) // 100
        gap = est - uc
        good = abs(gap) <= 2
        return {"task_id": w, "status": "valid" if good else "invalid", "calc_usd_c": est, "diff_c": gap, "ok": good}
    if w == "ops-vl-insurance-policy-dec-ocr":
        ca, cb, tt = _parse_money_cents(x["cov_a"]), _parse_money_cents(x["cov_b"]), _parse_money_cents(x["total"])
        if ca is None or cb is None or tt is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        tot = ca + cb
        good = tot == tt
        return {"task_id": w, "status": "valid" if good else "invalid", "policy": x["policy"], "sum_c": tot, "ok": good}
    if w == "ops-vl-pharmacy-mar-chart-ocr":
        if x["checked"] < 0 or x["freq"] <= 0:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        good = x["checked"] == x["freq"]
        return {"task_id": w, "status": "valid" if good else "invalid", "med": x["med"], "slot_ok": good, "freq": x["freq"]}
    if w == "ops-vl-scanned-invoice-po-match":
        ic, pc = _parse_money_cents(x["inv_amt"]), _parse_money_cents(x["po_amt"])
        if ic is None or pc is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        po_clean = "-".join(seg.strip() for seg in x["po"].split("-"))
        diff = ic - pc
        return {"task_id": w, "status": "valid" if diff == 0 else "invalid", "po": po_clean, "over_c": diff, "matched": diff == 0}
    if w == "ops-vl-utility-meter-ocr-bounds":
        if x["prev_r"] < 0 or x["curr_r"] < 0:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        gap = x["curr_r"] - x["prev_r"]
        ok_d = 25 <= x["bill_days"] <= 36
        both = gap >= 0 and ok_d
        return {"task_id": w, "status": "valid" if both else "invalid", "delta": gap, "days_ok": ok_d, "all_ok": both}
    if w == "ops-vl-whiteboard-er-schema-sql":
        fkt = x["fk_tbl"].removesuffix("_id")
        if not fkt or not _ident_safe(x["tbl"]) or not _ident_safe(x["pk"]) or not _ident_safe(fkt):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        sql = f"CREATE TABLE {x['tbl']} ({x['pk']} INT PRIMARY KEY, {fkt}_id INT)"
        return {"task_id": w, "status": "valid", "ddl": sql, "has_fk": True}
    if w == "paystub-photo-reconcile":
        gr, tx, dd, nt = _parse_money_cents(x["gross"]), _parse_money_cents(x["tax"]), _parse_money_cents(x["ded"]), _parse_money_cents(x["net"])
        if gr is None or tx is None or dd is None or nt is None:
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        net = gr - tx - dd
        gap = net - nt
        return {"task_id": w, "status": "valid" if gap == 0 else "invalid", "calc_net_c": net, "diff_c": gap, "ok": gap == 0}
    if w == "server-rack-port-ocr":
        ok_r = 1 <= x["u_start"] <= x["u_end"] <= 42
        return {"task_id": w, "status": "valid" if ok_r else "invalid", "u_span": x["u_end"] - x["u_start"] + 1, "range_ok": ok_r, "port": x["port"]}
    b3, b4 = _parse_money_cents(x["box3"]), _parse_money_cents(x["box4"])
    if _parse_money_cents(x["box1"]) is None or b3 is None or b4 is None:
        return {"task_id": w, "status": "invalid", "error": "bad_input"}
    ok_e = _tax_id_valid(x["ein"])
    ss = (b3 * 62 + 500) // 1000
    ok_s = abs(b4 - ss) <= 2
    both = ok_e and ok_s
    return {"task_id": w, "status": "valid" if both else "invalid", "ein_ok": ok_e, "ss_ok": ok_s, "all_ok": both}


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    rt = check_runtime(case, output)
    if rt:
        return rt
    doc = json.loads(output.strip())
    got = compute_expected(doc) if set(doc.keys()) == {"workflow", "fields"} else doc
    exp = case.get("expected")
    if not _strict_eq(got, exp):
        return [f"FIX: Grade mismatch: got {json.dumps(got, separators=(',', ':'))}, expected {json.dumps(exp, separators=(',', ':'))}."]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case, out) if args.mode == "runtime" else check_grade(case, out)
    if errs:
        for e in errs:
            print(e)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
