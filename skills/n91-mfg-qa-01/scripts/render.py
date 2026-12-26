#!/usr/bin/env python3
"""Deterministic renderer for n91-mfg-qa-01."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _c_awb(f: dict[str, Any]) -> dict[str, Any]:
    ser, wt = f["serial8"], f["vol_kg"]
    if not (_is_str(ser) and _is_int(wt) and wt > 0): return _bad("mfg-awb-mod7-checkdigit-audit")
    s = ser.strip()
    if len(s) != 8 or not all("0" <= c <= "9" for c in s): return _bad("mfg-awb-mod7-checkdigit-audit")
    return {"task_id": "mfg-awb-mod7-checkdigit-audit", "status": "valid", "mod7_ok": (int(s[:7]) % 7) == int(s[7]), "vol_kg": wt}

def _c_pack(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["lines"]
    if not _is_str(raw): return _bad("mfg-packing-list-invoice-tie")
    rs = _rows(raw, ":", 3)
    if rs is None: return _bad("mfg-packing-list-invoice-tie")
    bad = sum(1 for _, i_s, p_s in rs if i_s != p_s)
    return {"task_id": "mfg-packing-list-invoice-tie", "status": "valid", "sku_count": len(rs), "mismatch_count": bad, "tied": bad == 0}

def _c_aes(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["lines"]
    if not _is_str(raw): return _bad("mfg-aes-eei-schedule-b-check")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-aes-eei-schedule-b-check")
    trig = 0
    for _, v_s in rs:
        v = _as_int(v_s)
        if v is None or v < 0: return _bad("mfg-aes-eei-schedule-b-check")
        if v > 2500: trig += 1
    return {"task_id": "mfg-aes-eei-schedule-b-check", "status": "valid", "eei_required": trig > 0, "triggered_lines": trig}

def _c_carnet(f: dict[str, Any]) -> dict[str, Any]:
    g_s, r_s = f["general_list"], f["reexport_log"]
    if not (_is_str(g_s) and _is_str(r_s)): return _bad("mfg-ata-carnet-serial-reconcile")
    gl, rl = _list(g_s), _list(r_s)
    if gl is None or rl is None: return _bad("mfg-ata-carnet-serial-reconcile")
    miss = len(set(gl) - set(rl))
    return {"task_id": "mfg-ata-carnet-serial-reconcile", "status": "valid", "missing_serials": miss, "closed": miss == 0}

def _c_ftz(f: dict[str, Any]) -> dict[str, Any]:
    adm, wdr = f["admitted"], f["withdrawn"]
    if not (_is_int(adm) and adm >= 0 and _is_int(wdr) and 0 <= wdr <= adm): return _bad("mfg-ftz-bonded-fifo-ledger")
    return {"task_id": "mfg-ftz-bonded-fifo-ledger", "status": "valid", "on_hand": adm - wdr}

def _c_ofac(f: dict[str, Any]) -> dict[str, Any]:
    p_s, d_s = f["parties"], f["denied"]
    if not (_is_str(p_s) and _is_str(d_s)): return _bad("mfg-ofac-sdn-party-screen")
    pl, dl = _list(p_s), _list(d_s)
    if pl is None or dl is None: return _bad("mfg-ofac-sdn-party-screen")
    hits = len({p.lower() for p in pl} & {d.lower() for d in dl})
    return {"task_id": "mfg-ofac-sdn-party-screen", "status": "valid", "hit_count": hits, "cleared": hits == 0}

def _c_edi810(f: dict[str, Any]) -> dict[str, Any]:
    inv, po, asn = f["inv_cents"], f["po_cents"], f["asn_qty"]
    if not (_is_int(inv) and _is_int(po) and _is_int(asn) and asn >= 0): return _bad("mfg-edi-810-three-way-match")
    return {"task_id": "mfg-edi-810-three-way-match", "status": "valid", "variance_cents": inv - po, "matched": inv == po and asn > 0}

def _c_edi204(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["stops"]
    if not _is_str(raw): return _bad("mfg-edi-204-load-tender-parse")
    st = _list(raw)
    if st is None: return _bad("mfg-edi-204-load-tender-parse")
    return {"task_id": "mfg-edi-204-load-tender-parse", "status": "valid", "stop_count": len(st), "first_stop": st[0]}

def _c_edi214(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["events"]
    if not _is_str(raw): return _bad("mfg-edi-214-shipment-status")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-edi-214-shipment-status")
    return {"task_id": "mfg-edi-214-shipment-status", "status": "valid", "milestone_count": len(rs), "delivered": any(c.upper() == "D1" for c, _ in rs)}

def _c_edi210(f: dict[str, Any]) -> dict[str, Any]:
    base_c, acc_c, quote_c = f["base_cents"], f["acc_cents"], f["quoted_cents"]
    if not (_is_int(base_c) and _is_int(acc_c) and _is_int(quote_c)): return _bad("mfg-edi-210-freight-bill-audit")
    tot = base_c + acc_c
    return {"task_id": "mfg-edi-210-freight-bill-audit", "status": "valid", "billed_cents": tot, "overcharge_cents": max(0, tot - quote_c)}

def _c_edi820(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["items"]
    if not _is_str(raw): return _bad("mfg-edi-820-remittance-deduct")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-edi-820-remittance-deduct")
    net = 0
    for inv_s, ded_s in rs:
        iv, dv = _as_int(inv_s), _as_int(ded_s)
        if iv is None or dv is None: return _bad("mfg-edi-820-remittance-deduct")
        net += iv - dv
    return {"task_id": "mfg-edi-820-remittance-deduct", "status": "valid", "net_paid_cents": net, "invoice_count": len(rs)}

def _c_gtin(f: dict[str, Any]) -> dict[str, Any]:
    code = f["gtin"]
    if not _is_str(code): return _bad("mfg-gs1-gtin-sscc-checkdigit")
    c = code.strip()
    if len(c) not in (8, 12, 13, 14, 18) or not all("0" <= ch <= "9" for ch in c): return _bad("mfg-gs1-gtin-sscc-checkdigit")
    tot = 0
    for i, ch in enumerate(reversed(c[:-1])):
        tot += int(ch) * (3 if i % 2 == 0 else 1)
    chk = (10 - (tot % 10)) % 10
    return {"task_id": "mfg-gs1-gtin-sscc-checkdigit", "status": "valid", "digit_len": len(c), "check_ok": chk == int(c[-1])}

def _c_49cfr(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["skus"]
    if not _is_str(raw): return _bad("mfg-49cfr-hazmat-table-check")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-49cfr-hazmat-table-check")
    dg = sum(1 for _, un in rs if un.upper().startswith("UN"))
    return {"task_id": "mfg-49cfr-hazmat-table-check", "status": "valid", "sku_count": len(rs), "hazmat_count": dg}

def _c_placard(f: dict[str, Any]) -> dict[str, Any]:
    lb, tbl1 = f["gross_lb"], f["table1_present"]
    if not (_is_int(lb) and lb >= 0 and type(tbl1) is bool): return _bad("mfg-49cfr-placard-1001lb-calc")
    return {"task_id": "mfg-49cfr-placard-1001lb-calc", "status": "valid", "placard_required": tbl1 or lb >= 1001}

def _c_adr(f: dict[str, Any]) -> dict[str, Any]:
    tun, dg = f["tunnel_code"], f["load_code"]
    if not (_is_str(tun) and _is_str(dg)): return _bad("mfg-adr-tunnel-lq-road-check")
    t, d = tun.strip().upper(), dg.strip().upper()
    if t not in ("B", "C", "D", "E") or d not in ("B", "C", "D", "E"): return _bad("mfg-adr-tunnel-lq-road-check")
    return {"task_id": "mfg-adr-tunnel-lq-road-check", "status": "valid", "allowed": t < d}

def _c_lithium(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cells"]
    if not _is_str(raw): return _bad("mfg-lithium-soc30-air-gate")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-lithium-soc30-air-gate")
    bad = 0
    for _, soc_s in rs:
        soc = _as_int(soc_s)
        if soc is None or not (0 <= soc <= 100): return _bad("mfg-lithium-soc30-air-gate")
        if soc > 30: bad += 1
    return {"task_id": "mfg-lithium-soc30-air-gate", "status": "valid", "over_30_count": bad, "air_ok": bad == 0}

def _c_uld(f: dict[str, Any]) -> dict[str, Any]:
    actual, pivot = f["actual_kg"], f["pivot_kg"]
    if not (_is_int(actual) and actual >= 0 and _is_int(pivot) and pivot > 0): return _bad("mfg-air-uld-pivot-weight-calc")
    return {"task_id": "mfg-air-uld-pivot-weight-calc", "status": "valid", "over_pivot_kg": max(0, actual - pivot), "billable_kg": max(actual, pivot)}

def _c_bridge(f: dict[str, Any]) -> dict[str, Any]:
    gross, max_w = f["gross_lb"], f["limit_lb"]
    if not (_is_int(gross) and gross >= 0 and _is_int(max_w) and max_w > 0): return _bad("mfg-bridge-formula-b-axle-calc")
    return {"task_id": "mfg-bridge-formula-b-axle-calc", "status": "valid", "compliant": gross <= max_w, "margin_lb": max_w - gross}

def _c_aar(f: dict[str, Any]) -> dict[str, Any]:
    left_kg, right_kg = f["left_kg"], f["right_kg"]
    if not (_is_int(left_kg) and left_kg >= 0 and _is_int(right_kg) and right_kg >= 0): return _bad("mfg-aar-rail-boxcar-load-audit")
    imbal = abs(left_kg - right_kg)
    return {"task_id": "mfg-aar-rail-boxcar-load-audit", "status": "valid", "imbalance_kg": imbal, "balanced": imbal <= 1000}

def _c_baf(f: dict[str, Any]) -> dict[str, Any]:
    tot_c, raw = f["surcharge_cents"], f["sku_weights"]
    if not (_is_int(tot_c) and tot_c >= 0 and _is_str(raw)): return _bad("mfg-baf-pss-prorata-alloc")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("mfg-baf-pss-prorata-alloc")
    wsum = 0
    for _, w_s in rs:
        w = _as_int(w_s)
        if w is None or w <= 0: return _bad("mfg-baf-pss-prorata-alloc")
        wsum += w
    return {"task_id": "mfg-baf-pss-prorata-alloc", "status": "valid", "total_weight": wsum, "sku_count": len(rs), "per_unit_cents": tot_c // wsum}

SPECS = {
    "mfg-awb-mod7-checkdigit-audit": (("serial8", "vol_kg"), _c_awb),
    "mfg-packing-list-invoice-tie": (("lines",), _c_pack),
    "mfg-aes-eei-schedule-b-check": (("lines",), _c_aes),
    "mfg-ata-carnet-serial-reconcile": (("general_list", "reexport_log"), _c_carnet),
    "mfg-ftz-bonded-fifo-ledger": (("admitted", "withdrawn"), _c_ftz),
    "mfg-ofac-sdn-party-screen": (("denied", "parties"), _c_ofac),
    "mfg-edi-810-three-way-match": (("asn_qty", "inv_cents", "po_cents"), _c_edi810),
    "mfg-edi-204-load-tender-parse": (("stops",), _c_edi204),
    "mfg-edi-214-shipment-status": (("events",), _c_edi214),
    "mfg-edi-210-freight-bill-audit": (("acc_cents", "base_cents", "quoted_cents"), _c_edi210),
    "mfg-edi-820-remittance-deduct": (("items",), _c_edi820),
    "mfg-gs1-gtin-sscc-checkdigit": (("gtin",), _c_gtin),
    "mfg-49cfr-hazmat-table-check": (("skus",), _c_49cfr),
    "mfg-49cfr-placard-1001lb-calc": (("gross_lb", "table1_present"), _c_placard),
    "mfg-adr-tunnel-lq-road-check": (("load_code", "tunnel_code"), _c_adr),
    "mfg-lithium-soc30-air-gate": (("cells",), _c_lithium),
    "mfg-air-uld-pivot-weight-calc": (("actual_kg", "pivot_kg"), _c_uld),
    "mfg-bridge-formula-b-axle-calc": (("gross_lb", "limit_lb"), _c_bridge),
    "mfg-aar-rail-boxcar-load-audit": (("left_kg", "right_kg"), _c_aar),
    "mfg-baf-pss-prorata-alloc": (("sku_weights", "surcharge_cents"), _c_baf),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
