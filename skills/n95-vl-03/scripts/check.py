#!/usr/bin/env python3
"""Clean-room independent verifier for n95-vl-03 (13 multimodal-vl workflows + unreadable refusal)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

REGISTRY: dict[str, dict[str, str]] = {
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

OUT_SCHEMA: dict[str, dict[str, str]] = {
    "chemical-bottle-label-ocr": {"name": "str", "cas_ok": "bool", "exp_yr": "int"},
    "gradebook-sheet-ocr": {"student": "str", "calc_avg": "int", "ok": "bool"},
    "multimodal-check-register-ocr": {"calc_bal_c": "int", "diff_c": "int", "ok": "bool"},
    "ops-vl-airline-baggage-tag-ocr": {"route": "str", "tag_ok": "bool", "overweight": "bool"},
    "ops-vl-driver-license-mrz-check": {"dob_ok": "bool", "exp_ok": "bool", "all_ok": "bool"},
    "ops-vl-gantt-screenshot-csv-ocr": {"task": "str", "calc_span": "int", "ok": "bool"},
    "ops-vl-paycheck-ytd-delta-ocr": {"bucket": "str", "calc_new_c": "int", "ok": "bool"},
    "ops-vl-receipt-tax-tip-reconcile": {"calc_c": "int", "diff_c": "int", "ok": "bool"},
    "ops-vl-toll-parking-receipt-ocr": {"elapsed_min": "int", "calc_c": "int", "ok": "bool"},
    "ops-vl-w2-box-crosswalk-audit": {"ss_ok": "bool", "med_ok": "bool", "all_ok": "bool"},
    "ops-vl-wiring-harness-pinout-qa": {"pin": "int", "signal": "str", "awg_ok": "bool"},
    "schematic-bom-ocr": {"desig": "str", "kind_ok": "bool", "value": "str"},
    "vaccine-record-ocr": {"vax": "str", "dose_ok": "bool", "lot": "str"},
}


def _is_num(txt: str) -> bool:
    return len(txt) > 0 and all("0" <= ch <= "9" for ch in txt)


def _str_clean(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _money_to_cents(raw: Any) -> int | None:
    if not _str_clean(raw):
        return None
    txt = raw.replace("$", "").replace(",", "").strip()
    if not txt:
        return None
    sign = -1 if txt.startswith("-") else 1
    body = txt[1:].strip() if sign == -1 else txt
    if "." in body:
        seg = body.split(".")
        if len(seg) != 2 or not _is_num(seg[0]) or not _is_num(seg[1]) or len(seg[1]) > 2:
            return None
        return sign * (int(seg[0]) * 100 + int(seg[1].ljust(2, "0")))
    if not _is_num(body):
        return None
    return sign * int(body) * 100


def _norm_hyphen(txt: str) -> str:
    return txt.replace("–", "-").replace("—", "-").strip()


def _check_kind(val: Any, expected: str) -> bool:
    if expected == "int":
        return type(val) is int
    if expected == "bool":
        return type(val) is bool
    if expected == "usd":
        return _money_to_cents(val) is not None
    return _str_clean(val)


def _exact_match(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left.keys()) == set(right.keys()) and all(_exact_match(left[k], right[k]) for k in left)
    if type(left) is list:
        return len(left) == len(right) and all(_exact_match(x, y) for x, y in zip(left, right))
    return left == right


def _validate_cas_rn(token: str) -> bool:
    chunks = token.split("-")
    if len(chunks) != 3 or len(chunks[2]) != 1:
        return False
    if not (_is_num(chunks[0]) and _is_num(chunks[1]) and _is_num(chunks[2])):
        return False
    rev = (chunks[0] + chunks[1])[::-1]
    acc = 0
    for pos, ch in enumerate(rev, 1):
        acc += pos * int(ch)
    return (acc % 10) == int(chunks[2])


def _icao_sum(seq: str) -> int:
    wts = (7, 3, 1)
    total = 0
    for idx, ch in enumerate(seq):
        total += int(ch) * wts[idx % 3]
    return total % 10


def compute_expected(doc: Any) -> dict[str, Any]:
    if type(doc) is not dict or set(doc.keys()) != {"workflow", "fields"}:
        slug0 = doc.get("workflow") if type(doc) is dict else None
        return {"task_id": slug0 if type(slug0) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    w = doc["workflow"]
    d = doc["fields"]
    if type(w) is not str or w not in REGISTRY or type(d) is not dict:
        return {"task_id": w if type(w) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    spec = REGISTRY[w]
    if set(d.keys()) != set(spec.keys()):
        return {"task_id": w, "status": "invalid", "error": "bad_shape"}
    if w == "unreadable-image":
        return {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}
    for k, kind in spec.items():
        if not _check_kind(d[k], kind):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
    if w == "chemical-bottle-label-ocr":
        good = _validate_cas_rn(d["cas"])
        return {"task_id": w, "status": "valid" if good else "invalid", "name": d["name"], "cas_ok": good, "exp_yr": d["exp_yr"]}
    if w == "gradebook-sheet-ocr":
        mean = (d["s1"] + d["s2"] + d["s3"]) // 3
        good = mean == d["avg"]
        return {"task_id": w, "status": "valid" if good else "invalid", "student": d["student"], "calc_avg": mean, "ok": good}
    if w == "multimodal-check-register-ocr":
        pv, db, cr, bl = _money_to_cents(d["prev_c"]), _money_to_cents(d["debit_c"]), _money_to_cents(d["credit_c"]), _money_to_cents(d["bal_c"])
        if any(x is None for x in (pv, db, cr, bl)):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        bal = pv - db + cr
        gap = bal - bl
        return {"task_id": w, "status": "valid" if gap == 0 else "invalid", "calc_bal_c": bal, "diff_c": gap, "ok": gap == 0}
    if w == "ops-vl-airline-baggage-tag-ocr":
        good = len(d["tag10"]) == 10 and _is_num(d["tag10"])
        return {"task_id": w, "status": "valid" if good else "invalid", "route": _norm_hyphen(d["route"]), "tag_ok": good, "overweight": d["wt_kg"] > d["limit_kg"]}
    if w == "ops-vl-driver-license-mrz-check":
        b_ok = len(d["dob6"]) == 6 and _is_num(d["dob6"]) and _icao_sum(d["dob6"]) == d["dob_cd"]
        e_ok = len(d["exp6"]) == 6 and _is_num(d["exp6"]) and _icao_sum(d["exp6"]) == d["exp_cd"]
        both = b_ok and e_ok
        return {"task_id": w, "status": "valid" if both else "invalid", "dob_ok": b_ok, "exp_ok": e_ok, "all_ok": both}
    if w == "ops-vl-gantt-screenshot-csv-ocr":
        span = d["end_day"] - d["start_day"]
        good = span >= 0 and span == d["span_days"]
        return {"task_id": w, "status": "valid" if good else "invalid", "task": d["task"].strip(), "calc_span": span, "ok": good}
    if w == "ops-vl-paycheck-ytd-delta-ocr":
        pr, cu, nw = _money_to_cents(d["prior_c"]), _money_to_cents(d["curr_c"]), _money_to_cents(d["new_c"])
        if any(x is None for x in (pr, cu, nw)):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        nxt = pr + cu
        good = nxt == nw
        return {"task_id": w, "status": "valid" if good else "invalid", "bucket": d["bucket"].strip(), "calc_new_c": nxt, "ok": good}
    if w == "ops-vl-receipt-tax-tip-reconcile":
        sb, tx, tp, tt = _money_to_cents(d["sub_c"]), _money_to_cents(d["tax_c"]), _money_to_cents(d["tip_c"]), _money_to_cents(d["total_c"])
        if any(x is None for x in (sb, tx, tp, tt)):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        tot = sb + tx + tp
        gap = tot - tt
        return {"task_id": w, "status": "valid" if gap == 0 else "invalid", "calc_c": tot, "diff_c": gap, "ok": gap == 0}
    if w == "ops-vl-toll-parking-receipt-ocr":
        mins = d["out_min"] - d["in_min"]
        fe, tx, tt = _money_to_cents(d["fee_c"]), _money_to_cents(d["tax_c"]), _money_to_cents(d["total_c"])
        if any(x is None for x in (fe, tx, tt)):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        tot = fe + tx
        good = mins > 0 and tot == tt
        return {"task_id": w, "status": "valid" if good else "invalid", "elapsed_min": mins, "calc_c": tot, "ok": good}
    if w == "ops-vl-w2-box-crosswalk-audit":
        b3, b4, b5, b6 = _money_to_cents(d["box3_c"]), _money_to_cents(d["box4_c"]), _money_to_cents(d["box5_c"]), _money_to_cents(d["box6_c"])
        if any(x is None for x in (b3, b4, b5, b6)):
            return {"task_id": w, "status": "invalid", "error": "bad_input"}
        ss = int(round(b3 * 0.062))
        med = int(round(b5 * 0.0145))
        ok1 = abs(b4 - ss) <= 2
        ok2 = abs(b6 - med) <= 2
        ok_all = ok1 and ok2
        return {"task_id": w, "status": "valid" if ok_all else "invalid", "ss_ok": ok1, "med_ok": ok2, "all_ok": ok_all}
    if w == "ops-vl-wiring-harness-pinout-qa":
        good = 10 <= d["awg"] <= 30
        return {"task_id": w, "status": "valid" if good else "invalid", "pin": d["pin"], "signal": d["signal"], "awg_ok": good}
    if w == "schematic-bom-ocr":
        good = len(d["desig"]) >= 2 and d["desig"][0] in ("R", "C", "L", "U", "J") and _is_num(d["desig"][1:])
        return {"task_id": w, "status": "valid" if good else "invalid", "desig": d["desig"], "kind_ok": good, "value": d["value"]}
    if w == "vaccine-record-ocr":
        good = d["dose"] >= 1
        return {"task_id": w, "status": "valid" if good else "invalid", "vax": d["vax"], "dose_ok": good, "lot": d["lot"]}
    return {"task_id": w, "status": "invalid", "error": "bad_shape"}


def check_runtime(case: Any, output: str) -> list[str]:
    del case
    raw = (output or "").strip()
    if not raw:
        return ['FIX: Empty output; return minified JSON {"workflow":"...","fields":{...}}.']
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: Malformed JSON; output one compact JSON object only."]
    if type(obj) is not dict:
        return ["FIX: Root value must be a JSON object."]
    if "task_id" in obj and "status" in obj:
        tid = obj.get("task_id")
        st = obj.get("status")
        if tid == "unreadable-image":
            if obj == {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"}:
                return []
            return ['FIX: Unreadable refusal must be exactly {"task_id":"unreadable-image","status":"needs_more_data","reason":"unreadable_image"}.']
        if type(tid) is not str or tid not in OUT_SCHEMA:
            return ["FIX: Unknown task_id slug; copy an exact slug from SKILL.md."]
        if st == "invalid":
            if set(obj.keys()) == {"task_id", "status", "error"} and obj.get("error") in ("bad_input", "bad_shape"):
                return ["FIX: One or more fields had wrong type or format. Copy dollar amounts as quoted strings like '$450.00' (NOT bare integers), keep integer counts/minutes bare, and copy exact IDs."]
        if st not in ("valid", "invalid"):
            return ["FIX: Unrecognized status value."]
        spec = OUT_SCHEMA[tid]
        if set(obj.keys()) != set(spec.keys()) | {"task_id", "status"}:
            return [f"FIX: Output keys for {tid} must be {sorted(set(spec.keys()) | {'task_id', 'status'})}."]
        for k, kind in spec.items():
            if not _check_kind(obj[k], kind):
                return [f"FIX: Field {k!r} has wrong type or control characters (expected {kind})."]
        if tid == "ops-vl-toll-parking-receipt-ocr" and type(obj.get("elapsed_min")) is int and obj["elapsed_min"] <= 0:
            return ["FIX: elapsed_min must be strictly positive; re-read distinct ENTRY and EXIT minute integers from the ticket."]
        return []
    if set(obj.keys()) != {"workflow", "fields"}:
        return ["FIX: Root object must contain exactly keys 'workflow' and 'fields'."]
    slug = obj["workflow"]
    if type(slug) is not str or slug not in REGISTRY:
        return ["FIX: Unknown workflow slug; copy an exact slug from SKILL.md."]
    data = obj["fields"]
    if type(data) is not dict:
        return ["FIX: 'fields' must be a JSON object."]
    if slug == "unreadable-image":
        if data == {}:
            return []
        return ['FIX: For unreadable-image, emit {"workflow":"unreadable-image","fields":{}}.']
    spec = REGISTRY[slug]
    miss = sorted(set(spec) - set(data))
    extra = sorted(set(data) - set(spec))
    errs: list[str] = []
    if miss:
        errs.append(f"FIX: Missing fields {miss} for {slug}.")
    if extra:
        errs.append(f"FIX: Extra fields {extra} for {slug}.")
    for k, kind in spec.items():
        if k in data and not _check_kind(data[k], kind):
            if kind == "usd":
                errs.append(f"FIX: Field {k!r} must be a quoted dollar string with cents (e.g. '$450.00'), NOT a bare integer.")
            elif kind == "int":
                errs.append(f"FIX: Field {k!r} must be a bare unquoted integer.")
            else:
                errs.append(f"FIX: Field {k!r} must be non-empty clean {kind}.")
    if slug == "ops-vl-toll-parking-receipt-ocr" and "in_min" in data and "out_min" in data:
        if type(data["in_min"]) is int and type(data["out_min"]) is int and data["out_min"] <= data["in_min"]:
            errs.append("FIX: out_min must be strictly greater than in_min; re-read ENTRY and EXIT minutes from the ticket.")
    if "tag10" in data and slug == "ops-vl-airline-baggage-tag-ocr":
        t10 = data["tag10"]
        if not (type(t10) is str and len(t10.strip()) == 10 and _is_num(t10.strip())):
            errs.append("FIX: Field 'tag10' must be EXACTLY 10 ASCII digits including leading zeros.")
    return errs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    rt = check_runtime(case, output)
    if rt:
        return rt
    doc = json.loads(output.strip())
    got = compute_expected(doc) if set(doc.keys()) == {"workflow", "fields"} else doc
    exp = case.get("expected")
    if not _exact_match(got, exp):
        return ["FIX: Computed result does not match expected."]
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
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
