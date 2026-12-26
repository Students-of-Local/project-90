#!/usr/bin/env python3
"""Independent checker for n91-mfg-qa-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'iata air waybill dump to mod-7 serial check-digit and volumetric weight qa': 'mfg-awb-mod7-checkdigit-audit', 'commercial invoice and packing list csv pair to sku and net-gross tie-out': 'mfg-packing-list-invoice-tie', 'us export shipment lines to schedule b $2,500 aes/eei filing trigger json': 'mfg-aes-eei-schedule-b-check', 'ata carnet general list vs re-export scan log to serial and deadline tie-out': 'mfg-ata-carnet-serial-reconcile', 'foreign trade zone admission and withdrawal csv to fifo duty-balance ledger': 'mfg-ftz-bonded-fifo-ledger', 'shipment parties csv vs sdn/bis denied-entity list to deterministic match log': 'mfg-ofac-sdn-party-screen', 'edi x12 810 invoice vs 850 po and 856 asn to cent-verified 3-way match': 'mfg-edi-810-three-way-match', 'edi x12 204 motor carrier load tender to stop sequence and l11 ref json': 'mfg-edi-204-load-tender-parse', 'edi x12 214 carrier status stream to chronological milestone and detention log': 'mfg-edi-214-shipment-status', 'edi x12 210 motor carrier freight invoice to l1 accessorial and rate audit': 'mfg-edi-210-freight-bill-audit', 'edi x12 820 remittance advice to rmr invoice & adx chargeback cent tie-out': 'mfg-edi-820-remittance-deduct', 'product master gtin-8/12/13/14 and sscc-18 csv to mod-10 check-digit qa': 'mfg-gs1-gtin-sscc-checkdigit', 'chemical sku list to 49 cfr 172.101 un-number, class & packing-group audit': 'mfg-49cfr-hazmat-table-check', 'ltl truck manifest hazmat lines to 49 cfr 172.504 placarding trigger json': 'mfg-49cfr-placard-1001lb-calc', 'european adr road route & dg loads to tunnel-code (b/c/d/e) restriction audit': 'mfg-adr-tunnel-lq-road-check', 'pre-ship battery qc telemetry csv to <=30% state-of-charge un3480 release': 'mfg-lithium-soc30-air-gate', 'air freight uld actual kg & build-up list to pivot-weight & over-pivot billing': 'mfg-air-uld-pivot-weight-calc', 'tractor-trailer axle spacings & axle weights to federal bridge formula b check': 'mfg-bridge-formula-b-axle-calc', 'boxcar load diagram weights to aar lateral/longitudinal balance & doorway check': 'mfg-aar-rail-boxcar-load-audit', 'ocean container baf, eca & pss surcharges to sku-level pro-rata cost split': 'mfg-baf-pss-prorata-alloc'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _v_awb(f: dict[str, Any]) -> dict[str, Any]:
    ser, wt = f["serial8"], f["vol_kg"]
    if not bool(_ok_s(ser) and _ok_i(wt) and wt > 0): return _err("mfg-awb-mod7-checkdigit-audit")
    s = ser.strip()
    if len(s) != 8 or not all("0" <= c <= "9" for c in s): return _err("mfg-awb-mod7-checkdigit-audit")
    return {"task_id": "mfg-awb-mod7-checkdigit-audit", "status": "valid", "mod7_ok": (int(s[:7]) % 7) == int(s[7]), "vol_kg": wt}

def _v_pack(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["lines"]
    if not _ok_s(raw): return _err("mfg-packing-list-invoice-tie")
    rs = _tbl(raw, ":", 3)
    if rs is None: return _err("mfg-packing-list-invoice-tie")
    bad = sum(1 for _, i_s, p_s in rs if i_s != p_s)
    return {"task_id": "mfg-packing-list-invoice-tie", "status": "valid", "sku_count": len(rs), "mismatch_count": bad, "tied": bad == 0}

def _v_aes(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["lines"]
    if not _ok_s(raw): return _err("mfg-aes-eei-schedule-b-check")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-aes-eei-schedule-b-check")
    trig = 0
    for _, v_s in rs:
        v = _to_int(v_s)
        if v is None or v < 0: return _err("mfg-aes-eei-schedule-b-check")
        if v > 2500: trig += 1
    return {"task_id": "mfg-aes-eei-schedule-b-check", "status": "valid", "eei_required": trig > 0, "triggered_lines": trig}

def _v_carnet(f: dict[str, Any]) -> dict[str, Any]:
    g_s, r_s = f["general_list"], f["reexport_log"]
    if not bool(_ok_s(g_s) and _ok_s(r_s)): return _err("mfg-ata-carnet-serial-reconcile")
    gl, rl = _items(g_s), _items(r_s)
    if gl is None or rl is None: return _err("mfg-ata-carnet-serial-reconcile")
    miss = len(set(gl) - set(rl))
    return {"task_id": "mfg-ata-carnet-serial-reconcile", "status": "valid", "missing_serials": miss, "closed": miss == 0}

def _v_ftz(f: dict[str, Any]) -> dict[str, Any]:
    adm, wdr = f["admitted"], f["withdrawn"]
    if not bool(_ok_i(adm) and adm >= 0 and _ok_i(wdr) and 0 <= wdr <= adm): return _err("mfg-ftz-bonded-fifo-ledger")
    return {"task_id": "mfg-ftz-bonded-fifo-ledger", "status": "valid", "on_hand": adm - wdr}

def _v_ofac(f: dict[str, Any]) -> dict[str, Any]:
    p_s, d_s = f["parties"], f["denied"]
    if not bool(_ok_s(p_s) and _ok_s(d_s)): return _err("mfg-ofac-sdn-party-screen")
    pl, dl = _items(p_s), _items(d_s)
    if pl is None or dl is None: return _err("mfg-ofac-sdn-party-screen")
    hits = len({p.lower() for p in pl} & {d.lower() for d in dl})
    return {"task_id": "mfg-ofac-sdn-party-screen", "status": "valid", "hit_count": hits, "cleared": hits == 0}

def _v_edi810(f: dict[str, Any]) -> dict[str, Any]:
    inv, po, asn = f["inv_cents"], f["po_cents"], f["asn_qty"]
    if not bool(_ok_i(inv) and _ok_i(po) and _ok_i(asn) and asn >= 0): return _err("mfg-edi-810-three-way-match")
    return {"task_id": "mfg-edi-810-three-way-match", "status": "valid", "variance_cents": inv - po, "matched": inv == po and asn > 0}

def _v_edi204(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["stops"]
    if not _ok_s(raw): return _err("mfg-edi-204-load-tender-parse")
    st = _items(raw)
    if st is None: return _err("mfg-edi-204-load-tender-parse")
    return {"task_id": "mfg-edi-204-load-tender-parse", "status": "valid", "stop_count": len(st), "first_stop": st[0]}

def _v_edi214(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["events"]
    if not _ok_s(raw): return _err("mfg-edi-214-shipment-status")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-edi-214-shipment-status")
    return {"task_id": "mfg-edi-214-shipment-status", "status": "valid", "milestone_count": len(rs), "delivered": any(c.upper() == "D1" for c, _ in rs)}

def _v_edi210(f: dict[str, Any]) -> dict[str, Any]:
    base_c, acc_c, quote_c = f["base_cents"], f["acc_cents"], f["quoted_cents"]
    if not bool(_ok_i(base_c) and _ok_i(acc_c) and _ok_i(quote_c)): return _err("mfg-edi-210-freight-bill-audit")
    tot = base_c + acc_c
    return {"task_id": "mfg-edi-210-freight-bill-audit", "status": "valid", "billed_cents": tot, "overcharge_cents": max(0, tot - quote_c)}

def _v_edi820(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["items"]
    if not _ok_s(raw): return _err("mfg-edi-820-remittance-deduct")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-edi-820-remittance-deduct")
    net = 0
    for inv_s, ded_s in rs:
        iv, dv = _to_int(inv_s), _to_int(ded_s)
        if iv is None or dv is None: return _err("mfg-edi-820-remittance-deduct")
        net += iv - dv
    return {"task_id": "mfg-edi-820-remittance-deduct", "status": "valid", "net_paid_cents": net, "invoice_count": len(rs)}

def _v_gtin(f: dict[str, Any]) -> dict[str, Any]:
    code = f["gtin"]
    if not _ok_s(code): return _err("mfg-gs1-gtin-sscc-checkdigit")
    c = code.strip()
    if len(c) not in (8, 12, 13, 14, 18) or not all("0" <= ch <= "9" for ch in c): return _err("mfg-gs1-gtin-sscc-checkdigit")
    tot = 0
    for i, ch in enumerate(reversed(c[:-1])):
        tot += int(ch) * (3 if i % 2 == 0 else 1)
    chk = (10 - (tot % 10)) % 10
    return {"task_id": "mfg-gs1-gtin-sscc-checkdigit", "status": "valid", "digit_len": len(c), "check_ok": chk == int(c[-1])}

def _v_49cfr(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["skus"]
    if not _ok_s(raw): return _err("mfg-49cfr-hazmat-table-check")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-49cfr-hazmat-table-check")
    dg = sum(1 for _, un in rs if un.upper().startswith("UN"))
    return {"task_id": "mfg-49cfr-hazmat-table-check", "status": "valid", "sku_count": len(rs), "hazmat_count": dg}

def _v_placard(f: dict[str, Any]) -> dict[str, Any]:
    lb, tbl1 = f["gross_lb"], f["table1_present"]
    if not bool(_ok_i(lb) and lb >= 0 and type(tbl1) is bool): return _err("mfg-49cfr-placard-1001lb-calc")
    return {"task_id": "mfg-49cfr-placard-1001lb-calc", "status": "valid", "placard_required": tbl1 or lb >= 1001}

def _v_adr(f: dict[str, Any]) -> dict[str, Any]:
    tun, dg = f["tunnel_code"], f["load_code"]
    if not bool(_ok_s(tun) and _ok_s(dg)): return _err("mfg-adr-tunnel-lq-road-check")
    t, d = tun.strip().upper(), dg.strip().upper()
    if t not in ("B", "C", "D", "E") or d not in ("B", "C", "D", "E"): return _err("mfg-adr-tunnel-lq-road-check")
    return {"task_id": "mfg-adr-tunnel-lq-road-check", "status": "valid", "allowed": t < d}

def _v_lithium(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cells"]
    if not _ok_s(raw): return _err("mfg-lithium-soc30-air-gate")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-lithium-soc30-air-gate")
    bad = 0
    for _, soc_s in rs:
        soc = _to_int(soc_s)
        if soc is None or not (0 <= soc <= 100): return _err("mfg-lithium-soc30-air-gate")
        if soc > 30: bad += 1
    return {"task_id": "mfg-lithium-soc30-air-gate", "status": "valid", "over_30_count": bad, "air_ok": bad == 0}

def _v_uld(f: dict[str, Any]) -> dict[str, Any]:
    actual, pivot = f["actual_kg"], f["pivot_kg"]
    if not bool(_ok_i(actual) and actual >= 0 and _ok_i(pivot) and pivot > 0): return _err("mfg-air-uld-pivot-weight-calc")
    return {"task_id": "mfg-air-uld-pivot-weight-calc", "status": "valid", "over_pivot_kg": max(0, actual - pivot), "billable_kg": max(actual, pivot)}

def _v_bridge(f: dict[str, Any]) -> dict[str, Any]:
    gross, max_w = f["gross_lb"], f["limit_lb"]
    if not bool(_ok_i(gross) and gross >= 0 and _ok_i(max_w) and max_w > 0): return _err("mfg-bridge-formula-b-axle-calc")
    return {"task_id": "mfg-bridge-formula-b-axle-calc", "status": "valid", "compliant": gross <= max_w, "margin_lb": max_w - gross}

def _v_aar(f: dict[str, Any]) -> dict[str, Any]:
    left_kg, right_kg = f["left_kg"], f["right_kg"]
    if not bool(_ok_i(left_kg) and left_kg >= 0 and _ok_i(right_kg) and right_kg >= 0): return _err("mfg-aar-rail-boxcar-load-audit")
    imbal = abs(left_kg - right_kg)
    return {"task_id": "mfg-aar-rail-boxcar-load-audit", "status": "valid", "imbalance_kg": imbal, "balanced": imbal <= 1000}

def _v_baf(f: dict[str, Any]) -> dict[str, Any]:
    tot_c, raw = f["surcharge_cents"], f["sku_weights"]
    if not bool(_ok_i(tot_c) and tot_c >= 0 and _ok_s(raw)): return _err("mfg-baf-pss-prorata-alloc")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("mfg-baf-pss-prorata-alloc")
    wsum = 0
    for _, w_s in rs:
        w = _to_int(w_s)
        if w is None or w <= 0: return _err("mfg-baf-pss-prorata-alloc")
        wsum += w
    return {"task_id": "mfg-baf-pss-prorata-alloc", "status": "valid", "total_weight": wsum, "sku_count": len(rs), "per_unit_cents": tot_c // wsum}

DISPATCH = {
    "mfg-awb-mod7-checkdigit-audit": (("serial8", "vol_kg"), _v_awb),
    "mfg-packing-list-invoice-tie": (("lines",), _v_pack),
    "mfg-aes-eei-schedule-b-check": (("lines",), _v_aes),
    "mfg-ata-carnet-serial-reconcile": (("general_list", "reexport_log"), _v_carnet),
    "mfg-ftz-bonded-fifo-ledger": (("admitted", "withdrawn"), _v_ftz),
    "mfg-ofac-sdn-party-screen": (("denied", "parties"), _v_ofac),
    "mfg-edi-810-three-way-match": (("asn_qty", "inv_cents", "po_cents"), _v_edi810),
    "mfg-edi-204-load-tender-parse": (("stops",), _v_edi204),
    "mfg-edi-214-shipment-status": (("events",), _v_edi214),
    "mfg-edi-210-freight-bill-audit": (("acc_cents", "base_cents", "quoted_cents"), _v_edi210),
    "mfg-edi-820-remittance-deduct": (("items",), _v_edi820),
    "mfg-gs1-gtin-sscc-checkdigit": (("gtin",), _v_gtin),
    "mfg-49cfr-hazmat-table-check": (("skus",), _v_49cfr),
    "mfg-49cfr-placard-1001lb-calc": (("gross_lb", "table1_present"), _v_placard),
    "mfg-adr-tunnel-lq-road-check": (("load_code", "tunnel_code"), _v_adr),
    "mfg-lithium-soc30-air-gate": (("cells",), _v_lithium),
    "mfg-air-uld-pivot-weight-calc": (("actual_kg", "pivot_kg"), _v_uld),
    "mfg-bridge-formula-b-axle-calc": (("gross_lb", "limit_lb"), _v_bridge),
    "mfg-aar-rail-boxcar-load-audit": (("left_kg", "right_kg"), _v_aar),
    "mfg-baf-pss-prorata-alloc": (("sku_weights", "surcharge_cents"), _v_baf),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
                continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt = check_runtime(case_or_input, output_text)
    if rt:
        return rt
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
