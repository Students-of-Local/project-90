#!/usr/bin/env python3
"""Deterministic domain renderer for n92-mfg-qa-01."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    'mfg-brokerage-load-margin-tie': ('ar_cents', 'ap_cents'),
    'mfg-carmack-sdr-claim-cap-calc': ('claim_usd', 'pkgs'),
    'mfg-cdl-dqf-medical-expiry': ('exp_ord', 'asof_ord'),
    'mfg-irs-2290-hvut-weight-tax': ('gross_lbs',),
    'mfg-carrier-coi-csa-vetting': ('coi_active', 'csa_score'),
    'mfg-3pl-vas-handling-tieout': ('wms_ticks', 'inv_ticks'),
    'mfg-serial-imei-udi-scan-qa': ('serials_csv',),
    'mfg-asrs-vlm-tray-balance': ('load_kg', 'max_kg'),
    'mfg-blanket-po-rebate-tieout': ('po_qty', 'recv_qty'),
    'mfg-multilevel-bom-flatten-qty': ('bom_pairs',),
    'mfg-lot-genealogy-trace-graph': ('links_csv', 'root_lot'),
    'mfg-variant-bom-option-rules': ('selected_csv', 'conflict_csv'),
    'mfg-labor-rate-efficiency-var': ('actual_hrs', 'std_hrs'),
    'mfg-wo-kit-shortage-pegging': ('need_qty', 'on_hand'),
    'mfg-tool-life-shot-counter': ('cycles', 'limit_cycles'),
    'mfg-medical-dhr-udi-completeness': ('req_docs', 'got_docs'),
    'mfg-itar-tdp-marking-audit': ('marking', 'export_ctrl'),
    'mfg-kicad-netlist-erc-lint': ('nets_csv',),
    'mfg-stencil-area-ratio-dfm': ('ap_w', 'ap_l', 'thick'),
    'mfg-msl-floorlife-bake-clock': ('msl_lvl', 'exp_hrs'),
}

_DATE_PAT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _bad_text(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _is_txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_text(v)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _rows(raw: Any, arity: int) -> list[tuple[str, ...]] | None:
    if not _is_txt(raw):
        return None
    out: list[tuple[str, ...]] = []
    for part in raw.split("|"):
        p = part.strip()
        if not p:
            return None
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != arity or any(not c for c in cols):
            return None
        out.append(tuple(cols))
    return out if out else None


def _csv_items(raw: Any) -> list[str] | None:
    if not _is_txt(raw):
        return None
    parts = [p.strip() for p in raw.split(",")]
    if not parts or any(not p for p in parts):
        return None
    return parts


def _date_ord(raw: Any) -> int | None:
    if not _is_txt(raw):
        return None
    m = _DATE_PAT.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _fail(wf: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"error": reason, "status": "invalid", "task_id": wf}


_MSL_HRS = {2: 8760, 3: 168, 4: 72, 5: 48}
_ITAR_TAGS = {"ITAR", "CUI", "EAR99", "NOFORN"}


def render_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not payload:
        raise ValueError("FIX: input must be a non-empty JSON object")
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPEC_KEYS or not isinstance(fields, dict):
        return _fail("unknown" if type(wf) is not str else wf, "bad_shape")
    allowed = SPEC_KEYS[wf]
    for k in fields:
        if k not in allowed:
            return _fail(wf, "bad_input")
    missing = sorted(k for k in allowed if k not in fields or fields[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "mfg-brokerage-load-margin-tie":
        ar, ap = fields["ar_cents"], fields["ap_cents"]
        if not _is_int(ar) or not _is_int(ap) or ar < 0 or ap < 0:
            return _fail(wf)
        mg = ar - ap
        return {"margin_cents": mg, "profitable": mg > 0, "status": "valid", "task_id": wf}
    if wf == "mfg-carmack-sdr-claim-cap-calc":
        cl, pk = fields["claim_usd"], fields["pkgs"]
        if not _is_int(cl) or not _is_int(pk) or cl < 0 or pk <= 0:
            return _fail(wf)
        cap = pk * 500
        return {"capped_usd": min(cl, cap), "cogsa_cap": cap, "status": "valid", "task_id": wf}
    if wf == "mfg-cdl-dqf-medical-expiry":
        ex, ao = fields["exp_ord"], fields["asof_ord"]
        if not _is_int(ex) or not _is_int(ao):
            return _fail(wf)
        dr = ex - ao
        return {"days_rem": dr, "med_valid": dr >= 0, "status": "valid", "task_id": wf}
    if wf == "mfg-irs-2290-hvut-weight-tax":
        gw = fields["gross_lbs"]
        if not _is_int(gw) or gw <= 0:
            return _fail(wf)
        if gw < 55000:
            return {"annual_usd": 0, "status": "valid", "task_id": wf, "taxable_2290": False}
        tax = min(550, 100 + ((gw - 55000) // 1000) * 22)
        return {"annual_usd": tax, "status": "valid", "task_id": wf, "taxable_2290": True}
    if wf == "mfg-carrier-coi-csa-vetting":
        co, cs = fields["coi_active"], fields["csa_score"]
        if not _is_bool(co) or not _is_int(cs) or cs < 0 or cs > 100:
            return _fail(wf)
        ok = cs < 65
        return {"approved": co and ok, "csa_ok": ok, "status": "valid", "task_id": wf}
    if wf == "mfg-3pl-vas-handling-tieout":
        wm, iv = fields["wms_ticks"], fields["inv_ticks"]
        if not _is_int(wm) or not _is_int(iv) or wm < 0 or iv < 0:
            return _fail(wf)
        v = iv - wm
        return {"status": "valid", "task_id": wf, "tick_var": v, "tie_ok": v == 0}
    if wf == "mfg-serial-imei-udi-scan-qa":
        ss = _csv_items(fields["serials_csv"])
        if not ss:
            return _fail(wf)
        dp = len(ss) - len(set(ss))
        return {"dup_cnt": dp, "scan_clean": dp == 0, "status": "valid", "task_id": wf}
    if wf == "mfg-asrs-vlm-tray-balance":
        ld, mx = fields["load_kg"], fields["max_kg"]
        if not _is_int(ld) or not _is_int(mx) or ld < 0 or mx <= 0:
            return _fail(wf)
        hr = mx - ld
        return {"headroom_kg": hr, "status": "valid", "task_id": wf, "tray_safe": hr >= 0}
    if wf == "mfg-blanket-po-rebate-tieout":
        pq, rq = fields["po_qty"], fields["recv_qty"]
        if not _is_int(pq) or not _is_int(rq) or pq <= 0 or rq < 0:
            return _fail(wf)
        op = max(0, pq - rq)
        return {"closed_po": op == 0, "open_qty": op, "status": "valid", "task_id": wf}
    if wf == "mfg-multilevel-bom-flatten-qty":
        ps = _rows(fields["bom_pairs"], 2)
        if not ps:
            return _fail(wf)
        tot = 0
        for _, q in ps:
            if not re.fullmatch(r"[0-9]+", q):
                return _fail(wf)
            tot += int(q)
        return {"leaf_qty": tot, "part_cnt": len(ps), "status": "valid", "task_id": wf}
    if wf == "mfg-lot-genealogy-trace-graph":
        ls, rt = _rows(fields["links_csv"], 2), fields["root_lot"]
        if not ls or not _is_txt(rt):
            return _fail(wf)
        kids = len({dst for src, dst in ls if src == rt})
        return {"child_cnt": kids, "has_trace": kids > 0, "status": "valid", "task_id": wf}
    if wf == "mfg-variant-bom-option-rules":
        sl, cf = _csv_items(fields["selected_csv"]), _csv_items(fields["conflict_csv"])
        if not sl or not cf:
            return _fail(wf)
        hits = len(set(sl) & set(cf))
        return {"bom_valid": hits == 0, "conflict_cnt": hits, "status": "valid", "task_id": wf}
    if wf == "mfg-labor-rate-efficiency-var":
        ac, st = fields["actual_hrs"], fields["std_hrs"]
        if not _is_int(ac) or not _is_int(st) or ac < 0 or st < 0:
            return _fail(wf)
        ev = ac - st
        return {"eff_var_hrs": ev, "on_std": ev <= 0, "status": "valid", "task_id": wf}
    if wf == "mfg-wo-kit-shortage-pegging":
        nd, oh = fields["need_qty"], fields["on_hand"]
        if not _is_int(nd) or not _is_int(oh) or nd < 0 or oh < 0:
            return _fail(wf)
        sh = max(0, nd - oh)
        return {"kit_ready": sh == 0, "short_qty": sh, "status": "valid", "task_id": wf}
    if wf == "mfg-tool-life-shot-counter":
        cy, lm = fields["cycles"], fields["limit_cycles"]
        if not _is_int(cy) or not _is_int(lm) or cy < 0 or lm <= 0:
            return _fail(wf)
        rm = max(0, lm - cy)
        return {"rem_cycles": rm, "replace_now": rm == 0, "status": "valid", "task_id": wf}
    if wf == "mfg-medical-dhr-udi-completeness":
        rq, gt = _csv_items(fields["req_docs"]), _csv_items(fields["got_docs"])
        if not rq or not gt:
            return _fail(wf)
        ms = len(set(rq) - set(gt))
        return {"dhr_ok": ms == 0, "miss_docs": ms, "status": "valid", "task_id": wf}
    if wf == "mfg-itar-tdp-marking-audit":
        mk, ec = fields["marking"], fields["export_ctrl"]
        if not _is_txt(mk) or mk not in _ITAR_TAGS or not _is_bool(ec):
            return _fail(wf)
        ok = (not ec) or (mk in ("ITAR", "CUI", "NOFORN"))
        return {"itar_tag": mk, "mark_ok": ok, "status": "valid", "task_id": wf}
    if wf == "mfg-kicad-netlist-erc-lint":
        ns = _rows(fields["nets_csv"], 2)
        if not ns:
            return _fail(wf)
        sp = 0
        for _, cnt_s in ns:
            if not re.fullmatch(r"[0-9]+", cnt_s):
                return _fail(wf)
            if int(cnt_s) < 2:
                sp += 1
        return {"erc_clean": sp == 0, "single_pin": sp, "status": "valid", "task_id": wf}
    if wf == "mfg-stencil-area-ratio-dfm":
        w, l, t = fields["ap_w"], fields["ap_l"], fields["thick"]
        if not all(_is_int(x) for x in (w, l, t)) or w <= 0 or l <= 0 or t <= 0:
            return _fail(wf)
        pct = (w * l * 100) // (2 * (w + l) * t)
        return {"dfm_ok": pct >= 66, "ratio_pct": pct, "status": "valid", "task_id": wf}
    if wf == "mfg-msl-floorlife-bake-clock":
        ml, eh = fields["msl_lvl"], fields["exp_hrs"]
        if not _is_int(ml) or ml not in _MSL_HRS or not _is_int(eh) or eh < 0:
            return _fail(wf)
        lm = _MSL_HRS[ml]
        return {"bake_req": eh > lm, "limit_hrs": lm, "status": "valid", "task_id": wf}

    return _fail(wf, "bad_shape")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--input":
            raw = Path(args[1]).read_text(encoding="utf-8")
        elif len(args) == 1 and args[0] != "-":
            raw = Path(args[0]).read_text(encoding="utf-8")
        else:
            raw = sys.stdin.read()
        if not raw.strip():
            raise ValueError("FIX: empty input")
        data = json.loads(raw)
        if not isinstance(data, dict) or not data:
            raise ValueError("FIX: input must be a non-empty JSON object")
        res = render_payload(data)
    except Exception as exc:
        msg = str(exc)
        if not msg.startswith("FIX:"):
            msg = f"FIX: invalid JSON input ({msg})"
        print(msg, file=sys.stderr)
        return 1
    print(json.dumps(res, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
