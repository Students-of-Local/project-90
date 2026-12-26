#!/usr/bin/env python3
"""Deterministic domain renderer for n95-vl-03 (13 multimodal-vl workflows + unreadable refusal)."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

SCHEMA: dict[str, dict[str, str]] = {
    "chemical-bottle-label-ocr": {"name": "str", "cas": "str", "lot": "str", "exp_yr": "int"},
    "gradebook-sheet-ocr": {"student": "str", "s1": "int", "s2": "int", "s3": "int", "avg": "int"},
    "multimodal-check-register-ocr": {"prev_c": "usd", "debit_c": "usd", "credit_c": "usd", "bal_c": "usd"},
    "ops-vl-airline-baggage-tag-ocr": {"tag10": "str", "route": "str", "wt_kg": "int", "limit_kg": "int"},
    "ops-vl-driver-license-mrz-check": {"dob6": "str", "dob_cd": "int", "exp6": "str", "exp_cd": "int"},
    "ops-vl-gantt-screenshot-csv-ocr": {"task": "str", "start_day": "int", "end_day": "int", "span_days": "int"},
    "ops-vl-paycheck-ytd-delta-ocr": {"bucket": "str", "prior_c": "usd", "curr_c": "usd", "new_c": "usd"},
    "ops-vl-receipt-tax-tip-reconcile": {"sub_c": "usd", "tax_c": "usd", "tip_c": "usd", "total_c": "usd"},
    "ops-vl-toll-parking-receipt-ocr": {"in_min": "int", "out_min": "int", "fee_c": "usd", "tax_c": "usd", "total_c": "usd"},
    "ops-vl-w2-box-crosswalk-audit": {"box3_c": "usd", "box4_c": "usd", "box5_c": "usd", "box6_c": "usd"},
    "ops-vl-wiring-harness-pinout-qa": {"pin": "int", "signal": "str", "color": "str", "awg": "int"},
    "schematic-bom-ocr": {"desig": "str", "value": "str", "pkg": "str"},
    "vaccine-record-ocr": {"vax": "str", "dose": "int", "lot": "str", "year": "int"},
    "unreadable-image": {},
}


def _ascii_digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _ok_str(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and all(unicodedata.category(c) not in ("Cc", "Cf") for c in v)


def _parse_usd(v: Any) -> int | None:
    if not _ok_str(v):
        return None
    s = v.strip().replace("$", "").replace(",", "").strip()
    if not s:
        return None
    neg = s.startswith("-")
    if neg:
        s = s[1:].strip()
    if "." in s:
        parts = s.split(".")
        if len(parts) != 2 or not _ascii_digits(parts[0]) or not _ascii_digits(parts[1]) or len(parts[1]) > 2:
            return None
        val = int(parts[0]) * 100 + int(parts[1].ljust(2, "0"))
    else:
        if not _ascii_digits(s):
            return None
        val = int(s) * 100
    return -val if neg else val


def _type_ok(v: Any, kind: str) -> bool:
    if kind == "int":
        return type(v) is int
    if kind == "bool":
        return type(v) is bool
    if kind == "usd":
        return _parse_usd(v) is not None
    return _ok_str(v)


def _clean_dash(s: str) -> str:
    return s.replace("–", "-").replace("—", "-").strip()


def _cas_check(cas: str) -> bool:
    segs = cas.split("-")
    if len(segs) != 3 or len(segs[2]) != 1 or not all(_ascii_digits(p) for p in segs):
        return False
    tot = sum((idx + 1) * int(ch) for idx, ch in enumerate(reversed(segs[0] + segs[1])))
    return (tot % 10) == int(segs[2])


def _mrz_cd(text: str) -> int:
    w = (7, 3, 1)
    return sum(int(ch) * w[i % 3] for i, ch in enumerate(text)) % 10


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return _inv("unknown", "bad_shape")
    if set(payload.keys()) != {"workflow", "fields"}:
        wf0 = payload.get("workflow")
        return _inv(wf0 if type(wf0) is str else "unknown", "bad_shape")
    wf = payload.get("workflow")
    f = payload.get("fields")
    if type(wf) is not str or wf not in SCHEMA or type(f) is not dict:
        return _inv(wf if type(wf) is str else "unknown", "bad_shape")
    spec = SCHEMA[wf]
    if set(f.keys()) != set(spec.keys()):
        return _inv(wf, "bad_shape")
    if wf == "unreadable-image":
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    for k, kind in spec.items():
        if not _type_ok(f[k], kind):
            return _inv(wf, "bad_input")
    if wf == "chemical-bottle-label-ocr":
        ok = _cas_check(f["cas"])
        return {"task_id": wf, "status": "valid" if ok else "invalid", "name": f["name"], "cas_ok": ok, "exp_yr": f["exp_yr"]}
    if wf == "gradebook-sheet-ocr":
        calc = (f["s1"] + f["s2"] + f["s3"]) // 3
        ok = calc == f["avg"]
        return {"task_id": wf, "status": "valid" if ok else "invalid", "student": f["student"], "calc_avg": calc, "ok": ok}
    if wf == "multimodal-check-register-ocr":
        pv, db, cr, bl = _parse_usd(f["prev_c"]), _parse_usd(f["debit_c"]), _parse_usd(f["credit_c"]), _parse_usd(f["bal_c"])
        if any(x is None for x in (pv, db, cr, bl)):
            return _inv(wf, "bad_input")
        cb = pv - db + cr
        d = cb - bl
        return {"task_id": wf, "status": "valid" if d == 0 else "invalid", "calc_bal_c": cb, "diff_c": d, "ok": d == 0}
    if wf == "ops-vl-airline-baggage-tag-ocr":
        tok = len(f["tag10"]) == 10 and _ascii_digits(f["tag10"])
        return {"task_id": wf, "status": "valid" if tok else "invalid", "route": _clean_dash(f["route"]), "tag_ok": tok, "overweight": f["wt_kg"] > f["limit_kg"]}
    if wf == "ops-vl-driver-license-mrz-check":
        dok = len(f["dob6"]) == 6 and _ascii_digits(f["dob6"]) and _mrz_cd(f["dob6"]) == f["dob_cd"]
        eok = len(f["exp6"]) == 6 and _ascii_digits(f["exp6"]) and _mrz_cd(f["exp6"]) == f["exp_cd"]
        aok = dok and eok
        return {"task_id": wf, "status": "valid" if aok else "invalid", "dob_ok": dok, "exp_ok": eok, "all_ok": aok}
    if wf == "ops-vl-gantt-screenshot-csv-ocr":
        cs = f["end_day"] - f["start_day"]
        ok = cs >= 0 and cs == f["span_days"]
        return {"task_id": wf, "status": "valid" if ok else "invalid", "task": f["task"].strip(), "calc_span": cs, "ok": ok}
    if wf == "ops-vl-paycheck-ytd-delta-ocr":
        pr, cu, nw = _parse_usd(f["prior_c"]), _parse_usd(f["curr_c"]), _parse_usd(f["new_c"])
        if any(x is None for x in (pr, cu, nw)):
            return _inv(wf, "bad_input")
        cn = pr + cu
        ok = cn == nw
        return {"task_id": wf, "status": "valid" if ok else "invalid", "bucket": f["bucket"].strip(), "calc_new_c": cn, "ok": ok}
    if wf == "ops-vl-receipt-tax-tip-reconcile":
        sb, tx, tp, tt = _parse_usd(f["sub_c"]), _parse_usd(f["tax_c"]), _parse_usd(f["tip_c"]), _parse_usd(f["total_c"])
        if any(x is None for x in (sb, tx, tp, tt)):
            return _inv(wf, "bad_input")
        c = sb + tx + tp
        d = c - tt
        return {"task_id": wf, "status": "valid" if d == 0 else "invalid", "calc_c": c, "diff_c": d, "ok": d == 0}
    if wf == "ops-vl-toll-parking-receipt-ocr":
        el = f["out_min"] - f["in_min"]
        fe, tx, tt = _parse_usd(f["fee_c"]), _parse_usd(f["tax_c"]), _parse_usd(f["total_c"])
        if any(x is None for x in (fe, tx, tt)):
            return _inv(wf, "bad_input")
        c = fe + tx
        ok = el > 0 and c == tt
        return {"task_id": wf, "status": "valid" if ok else "invalid", "elapsed_min": el, "calc_c": c, "ok": ok}
    if wf == "ops-vl-w2-box-crosswalk-audit":
        b3, b4, b5, b6 = _parse_usd(f["box3_c"]), _parse_usd(f["box4_c"]), _parse_usd(f["box5_c"]), _parse_usd(f["box6_c"])
        if any(x is None for x in (b3, b4, b5, b6)):
            return _inv(wf, "bad_input")
        ss_exp = int(round(b3 * 0.062))
        med_exp = int(round(b5 * 0.0145))
        sok = abs(b4 - ss_exp) <= 2
        mok = abs(b6 - med_exp) <= 2
        aok = sok and mok
        return {"task_id": wf, "status": "valid" if aok else "invalid", "ss_ok": sok, "med_ok": mok, "all_ok": aok}
    if wf == "ops-vl-wiring-harness-pinout-qa":
        aok = 10 <= f["awg"] <= 30
        return {"task_id": wf, "status": "valid" if aok else "invalid", "pin": f["pin"], "signal": f["signal"], "awg_ok": aok}
    if wf == "schematic-bom-ocr":
        kok = len(f["desig"]) >= 2 and f["desig"][0] in ("R", "C", "L", "U", "J") and _ascii_digits(f["desig"][1:])
        return {"task_id": wf, "status": "valid" if kok else "invalid", "desig": f["desig"], "kind_ok": kok, "value": f["value"]}
    if wf == "vaccine-record-ocr":
        dok = f["dose"] >= 1
        return {"task_id": wf, "status": "valid" if dok else "invalid", "vax": f["vax"], "dose_ok": dok, "lot": f["lot"]}
    return _inv(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=None)
    parser.add_argument("--output", default=None)
    parser.add_argument("--case", default=None)
    args = parser.parse_args(argv)
    if args.input:
        raw = Path(args.input).read_text(encoding="utf-8")
    elif args.output:
        raw = Path(args.output).read_text(encoding="utf-8")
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
    print(json.dumps(render(obj), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
