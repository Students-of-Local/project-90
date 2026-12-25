#!/usr/bin/env python3
"""Deterministic renderer for mfg-drip-tape-lateral-eu-check."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _sql_ident(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap:
        return None
    c0 = v[0]
    if not (("A" <= c0 <= "Z") or ("a" <= c0 <= "z") or c0 == "_"):
        return None
    for c in v[1:]:
        if not (("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c == "_"):
            return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "hr-comp-exec-pay-ratio-sec": "hr-comp-exec-pay-ratio-sec",
  "hr-comp-proxy-peer-percentile": "hr-comp-proxy-peer-percentile",
  "hr-comp-spiif-sales-contest-tax": "hr-comp-spiif-sales-contest-tax",
  "hr-compliance-osha-temp-worker": "hr-compliance-osha-temp-worker",
  "hr-compliance-whistleblower-sla": "hr-compliance-whistleblower-sla",
  "mfg-drip-tape-lateral-eu-check": "mfg-drip-tape-lateral-eu-check",
  "mfg-drought-hay-days-destock-calc": "mfg-drought-hay-days-destock-calc",
  "mfg-epa-lcr-lead-90th-pct-calc": "mfg-epa-lcr-lead-90th-pct-calc",
  "mfg-epa608-refrigerant-leak-rate": "mfg-epa608-refrigerant-leak-rate",
  "mfg-epcra-tier2-tri-threshold": "mfg-epcra-tier2-tri-threshold",
  "mfg-equine-barn-ration-deworm-ics": "mfg-equine-barn-ration-deworm-ics",
  "mfg-fao56-eto-kc-water-balance": "mfg-fao56-eto-kc-water-balance",
  "mfg-farm-pond-seepage-stage-bal": "mfg-farm-pond-seepage-stage-bal",
  "mfg-feedlot-adg-fcr-breakeven": "mfg-feedlot-adg-fcr-breakeven",
  "mfg-field-coc-preserv-hold-qa": "mfg-field-coc-preserv-hold-qa",
  "std-sql-cte-to-subquery-inline": "std-sql-cte-to-subquery-inline",
  "std-sql-data-masking-view-gen": "std-sql-data-masking-view-gen",
  "std-sql-dedup-latest-tiebreak": "std-sql-dedup-latest-tiebreak",
  "std-sql-distinct-count-exact-rollups": "std-sql-distinct-count-exact-rollups",
  "std-sql-duckdb-parquet-glob-copy": "std-sql-duckdb-parquet-glob-copy"
}
REQ_FIELDS = {
  "hr-comp-exec-pay-ratio-sec": [
    "ceo_comp_cents"
  ],
  "hr-comp-proxy-peer-percentile": [
    "peer_group"
  ],
  "hr-comp-spiif-sales-contest-tax": [
    "plan_id"
  ],
  "hr-compliance-osha-temp-worker": [
    "day_to_day_supervision",
    "injuries"
  ],
  "hr-compliance-whistleblower-sla": [
    "policy_id"
  ],
  "mfg-drip-tape-lateral-eu-check": [
    "emitter_gph",
    "emitter_spacing_in",
    "row_length_ft",
    "inlet_pressure_psi",
    "slope_pct",
    "lateral_id_mils"
  ],
  "mfg-drought-hay-days-destock-calc": [
    "bale_count",
    "avg_bale_weight_lb",
    "dry_matter_pct",
    "waste_pct",
    "herd_head",
    "lb_dm_per_head_day"
  ],
  "mfg-epa-lcr-lead-90th-pct-calc": [
    "samples"
  ],
  "mfg-epa608-refrigerant-leak-rate": [
    "charge_lb",
    "leak_lb",
    "period_days",
    "repair_days",
    "verify_days"
  ],
  "mfg-epcra-tier2-tri-threshold": [
    "chemicals"
  ],
  "mfg-equine-barn-ration-deworm-ics": [
    "stall_id",
    "weight_lb",
    "grain_scoop_lb",
    "grain_scoops_am",
    "grain_scoops_pm",
    "farrier_date",
    "coggins_date",
    "deworm_date"
  ],
  "mfg-fao56-eto-kc-water-balance": [
    "kc_x1000",
    "depletion_mm"
  ],
  "mfg-farm-pond-seepage-stage-bal": [
    "pond_id",
    "stage_cm",
    "table",
    "inflow_m3",
    "pan_evap_mm",
    "kp_x100",
    "seepage_m3",
    "withdrawals_m3",
    "low_pool_m3"
  ],
  "mfg-feedlot-adg-fcr-breakeven": [
    "lot_id",
    "head_in",
    "head_out",
    "in_wt_lb",
    "out_wt_lb",
    "feed_lb",
    "feed_cost_c",
    "other_cost_c",
    "days"
  ],
  "mfg-field-coc-preserv-hold-qa": [
    "samples"
  ],
  "std-sql-cte-to-subquery-inline": [
    "ctes",
    "main"
  ],
  "std-sql-data-masking-view-gen": [
    "table",
    "columns",
    "rules"
  ],
  "std-sql-dedup-latest-tiebreak": [
    "table",
    "keys"
  ],
  "std-sql-distinct-count-exact-rollups": [
    "table",
    "user_col",
    "date_col",
    "grains"
  ],
  "std-sql-duckdb-parquet-glob-copy": [
    "target",
    "partition_by"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-comp-exec-pay-ratio-sec": [
    "ceo_comp_cents",
    "de_minimis_declared",
    "employees",
    "employees_csv"
  ],
  "hr-comp-proxy-peer-percentile": [
    "companies",
    "companies_csv",
    "peer_group"
  ],
  "hr-comp-spiif-sales-contest-tax": [
    "plan_id",
    "rewards",
    "rewards_csv"
  ],
  "hr-compliance-osha-temp-worker": [
    "day_to_day_supervision",
    "injuries"
  ],
  "hr-compliance-whistleblower-sla": [
    "cases",
    "cases_csv",
    "policy_id"
  ],
  "mfg-drip-tape-lateral-eu-check": [
    "emitter_gph",
    "emitter_spacing_in",
    "inlet_pressure_psi",
    "lateral_id_mils",
    "row_length_ft",
    "slope_pct"
  ],
  "mfg-drought-hay-days-destock-calc": [
    "avg_bale_weight_lb",
    "bale_count",
    "dry_matter_pct",
    "herd_head",
    "lb_dm_per_head_day",
    "waste_pct"
  ],
  "mfg-epa-lcr-lead-90th-pct-calc": [
    "samples",
    "samples_csv"
  ],
  "mfg-epa608-refrigerant-leak-rate": [
    "charge_lb",
    "leak_lb",
    "period_days",
    "repair_days",
    "verify_days"
  ],
  "mfg-epcra-tier2-tri-threshold": [
    "chemicals",
    "chemicals_csv"
  ],
  "mfg-equine-barn-ration-deworm-ics": [
    "coggins_date",
    "deworm_date",
    "farrier_date",
    "grain_scoop_lb",
    "grain_scoops_am",
    "grain_scoops_pm",
    "stall_id",
    "weight_lb"
  ],
  "mfg-fao56-eto-kc-water-balance": [
    "depletion_mm",
    "kc_x1000",
    "weather",
    "weather_csv"
  ],
  "mfg-farm-pond-seepage-stage-bal": [
    "inflow_m3",
    "kp_x100",
    "low_pool_m3",
    "pan_evap_mm",
    "pond_id",
    "seepage_m3",
    "stage_cm",
    "table",
    "withdrawals_m3"
  ],
  "mfg-feedlot-adg-fcr-breakeven": [
    "days",
    "feed_cost_c",
    "feed_lb",
    "head_in",
    "head_out",
    "in_wt_lb",
    "lot_id",
    "other_cost_c",
    "out_wt_lb"
  ],
  "mfg-field-coc-preserv-hold-qa": [
    "receipt_csv",
    "receipts",
    "samples"
  ],
  "std-sql-cte-to-subquery-inline": [
    "ctes",
    "main"
  ],
  "std-sql-data-masking-view-gen": [
    "columns",
    "rules",
    "table"
  ],
  "std-sql-dedup-latest-tiebreak": [
    "keys",
    "table"
  ],
  "std-sql-distinct-count-exact-rollups": [
    "date_col",
    "grains",
    "table",
    "user_col"
  ],
  "std-sql-duckdb-parquet-glob-copy": [
    "partition_by",
    "sources",
    "sources_csv",
    "target"
  ]
}.items()}
CSV_MODES = {
  "hr-comp-exec-pay-ratio-sec": [
    "employees",
    "employees_csv"
  ],
  "hr-comp-proxy-peer-percentile": [
    "companies",
    "companies_csv"
  ],
  "hr-comp-spiif-sales-contest-tax": [
    "rewards",
    "rewards_csv"
  ],
  "hr-compliance-whistleblower-sla": [
    "cases",
    "cases_csv"
  ],
  "mfg-epa-lcr-lead-90th-pct-calc": [
    "samples",
    "samples_csv"
  ],
  "mfg-epcra-tier2-tri-threshold": [
    "chemicals",
    "chemicals_csv"
  ],
  "mfg-fao56-eto-kc-water-balance": [
    "weather",
    "weather_csv"
  ],
  "mfg-field-coc-preserv-hold-qa": [
    "receipts",
    "receipt_csv"
  ],
  "std-sql-duckdb-parquet-glob-copy": [
    "sources",
    "sources_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    sql_ident = staticmethod(_sql_ident)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_drip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("emitter_gph", "emitter_spacing_in", "row_length_ft", "inlet_pressure_psi", "slope_pct", "lateral_id_mils")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        try:
            eg = u.int_in(d.get("emitter_gph"), 1, 20)
            if eg is None:
                return u.inv(tid, "bad_emitter_gph")
            sp = u.int_in(d.get("emitter_spacing_in"), 4, 60)
            if sp is None:
                return u.inv(tid, "bad_emitter_spacing_in")
            rl = u.int_in(d.get("row_length_ft"), 10, 5000)
            if rl is None:
                return u.inv(tid, "bad_row_length_ft")
            ip = u.int_in(d.get("inlet_pressure_psi"), 1, 100)
            if ip is None:
                return u.inv(tid, "bad_inlet_pressure_psi")
            sl = u.int_in(d.get("slope_pct"), -20, 20)
            if sl is None:
                return u.inv(tid, "bad_slope_pct")
            lid = u.int_in(d.get("lateral_id_mils"), 300, 3000)
            if lid is None:
                return u.inv(tid, "bad_lateral_id_mils")
        except Exception:
            return u.inv(tid, "bad_payload")
        n = (rl * 12) // sp
        if n < 2:
            return u.inv(tid, "bad_lateral")
        scale = 1000000
        f_scaled = u.div_he(scale, 3) + u.div_he(scale, 2 * n) + u.div_he(scale, 6 * n * n)
        f_milli = u.div_he(f_scaled, 1000)
        total_gph = eg * n
        hf_milli = u.div_he(total_gph * total_gph * rl * f_scaled * 12, 1000000 * 1000 * lid)
        sraw = sl * rl * 433
        if sraw >= 0:
            slope_milli = u.div_he(sraw, 100)
        else:
            slope_milli = -u.div_he(-sraw, 100)
        var_milli = hf_milli + slope_milli
        if var_milli < 0:
            var_milli = -var_milli
        var_pct = u.div_he(var_milli * 100, ip * 1000)
        eu = 100 - u.div_he(var_pct * 127, 100)
        if eu < 0:
            eu = 0
        if eu > 100:
            eu = 100
        return {"task_id": tid, "status": "valid", "emitter_count": n, "christiansen_f_milli": f_milli, "friction_loss_psi_milli": hf_milli, "slope_effect_psi_milli": slope_milli, "pressure_variation_pct": var_pct, "emission_uniformity_pct": eu, "passes_eu_90": eu >= 90}

    def fn_render_hay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("bale_count", "avg_bale_weight_lb", "dry_matter_pct", "waste_pct", "herd_head", "lb_dm_per_head_day")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        try:
            bc = u.int_in(d.get("bale_count"), 1, 100000)
            if bc is None:
                return u.inv(tid, "bad_bale_count")
            bw = u.int_in(d.get("avg_bale_weight_lb"), 100, 3000)
            if bw is None:
                return u.inv(tid, "bad_avg_bale_weight_lb")
            dm = u.int_in(d.get("dry_matter_pct"), 1, 100)
            if dm is None:
                return u.inv(tid, "bad_dry_matter_pct")
            wp = u.int_in(d.get("waste_pct"), 0, 60)
            if wp is None:
                return u.inv(tid, "bad_waste_pct")
            hh = u.int_in(d.get("herd_head"), 1, 100000)
            if hh is None:
                return u.inv(tid, "bad_herd_head")
            daily_head = u.int_in(d.get("lb_dm_per_head_day"), 1, 100)
            if daily_head is None:
                return u.inv(tid, "bad_lb_dm_per_head_day")
        except Exception:
            return u.inv(tid, "bad_payload")
        net_lbs = u.div_he(bc * bw * dm * (100 - wp), 10000)
        net_tons = u.div_he(net_lbs, 2000)
        daily_lbs = hh * daily_head
        runway = u.div_he(net_lbs, daily_lbs)
        return {"task_id": tid, "status": "valid", "net_dm_lbs": net_lbs, "net_dm_tons": net_tons, "daily_herd_dm_lbs": daily_lbs, "runway_days": runway, "winter_ready": runway >= 180}

    def fn_render_lcr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        pj = "samples" in d and d.get("samples") is not None
        pc = "samples_csv" in d and d.get("samples_csv") is not None
        if not pj and not pc:
            return u.need(tid, ["samples"])
        pb = []
        cu = []
        try:
            if pj:
                raw = d.get("samples")
                if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                    return u.inv(tid, "bad_samples")
                for rec in raw:
                    if not isinstance(rec, dict):
                        return u.inv(tid, "bad_samples")
                    p = u.int_in(rec.get("pb"), 0, 100000)
                    c = u.int_in(rec.get("cu"), 0, 2000000)
                    if p is None or c is None:
                        return u.inv(tid, "bad_samples")
                    pb.append(p)
                    cu.append(c)
            else:
                raw = d.get("samples_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_samples_csv")
                rows = u.parse_csv(raw, ("id", "pb", "cu"), max_rows=50)
                if rows is None or len(rows) < 1:
                    return u.inv(tid, "bad_samples_csv")
                for row in rows:
                    if not isinstance(row, list) or len(row) < 3:
                        return u.inv(tid, "bad_samples_csv")
                    if u.str_id(row[0]) is None:
                        return u.inv(tid, "bad_samples_csv")
                    p = u.csv_int(row[1], 0, 100000)
                    c = u.csv_int(row[2], 0, 2000000)
                    if p is None or c is None:
                        return u.inv(tid, "bad_samples_csv")
                    pb.append(p)
                    cu.append(c)
        except Exception:
            return u.inv(tid, "bad_samples")
        n = len(pb)
        pb_s = sorted(pb)
        cu_s = sorted(cu)
        num = 9 * n
        k = num // 10
        rem = num % 10
        out = []
        for vals in (pb_s, cu_s):
            if k <= 0:
                v = vals[0]
            elif rem == 0:
                idx = k - 1
                if idx >= len(vals):
                    idx = len(vals) - 1
                v = vals[idx]
            elif k >= len(vals):
                v = vals[-1]
            else:
                lo = vals[k - 1]
                hi = vals[k]
                v = lo + u.div_he(rem * (hi - lo), 10)
            out.append(v)
        pb90 = out[0]
        cu90 = out[1]
        return {"task_id": tid, "status": "valid", "sample_count": n, "pb_90th_ppb": pb90, "cu_90th_ppb": cu90, "pb_al_exceed": pb90 > 15, "cu_al_exceed": cu90 > 1300}

    def fn_render_608(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("charge_lb", "leak_lb", "period_days", "repair_days", "verify_days")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        try:
            ch = u.int_in(d.get("charge_lb"), 50, 1000000)
            if ch is None:
                return u.inv(tid, "bad_charge_lb")
            lk = u.int_in(d.get("leak_lb"), 0, 1000000)
            if lk is None:
                return u.inv(tid, "bad_leak_lb")
            pd = u.int_in(d.get("period_days"), 1, 366)
            if pd is None:
                return u.inv(tid, "bad_period_days")
            rd = u.int_in(d.get("repair_days"), 0, 365)
            if rd is None:
                return u.inv(tid, "bad_repair_days")
            vd = u.int_in(d.get("verify_days"), 0, 365)
            if vd is None:
                return u.inv(tid, "bad_verify_days")
        except Exception:
            return u.inv(tid, "bad_payload")
        bp = u.div_he(lk * 365 * 10000, ch * pd)
        return {"task_id": tid, "status": "valid", "annual_leak_rate_bp": bp, "exceeds_10pct": bp >= 1000, "exceeds_20pct": bp >= 2000, "exceeds_30pct": bp >= 3000, "repair_within_30d": rd <= 30, "verification_within_30d": vd <= 30}

    def fn_render_epcra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        pj = "chemicals" in d and d.get("chemicals") is not None
        pc = "chemicals_csv" in d and d.get("chemicals_csv") is not None
        if not pj and not pc:
            return u.need(tid, ["chemicals"])
        recs = []
        try:
            if pj:
                raw = d.get("chemicals")
                if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 100:
                    return u.inv(tid, "bad_chemicals")
                for rec in raw:
                    if not isinstance(rec, dict):
                        return u.inv(tid, "bad_chemicals")
                    if u.str_id(rec.get("chem")) is None:
                        return u.inv(tid, "bad_chemicals")
                    daily = u.int_in(rec.get("daily"), 0, 1000000000)
                    mfg = u.int_in(rec.get("mfg"), 0, 1000000000)
                    used = u.int_in(rec.get("used"), 0, 1000000000)
                    tpq = u.int_in(rec.get("tpq"), 0, 1000000000)
                    if daily is None or mfg is None or used is None or tpq is None:
                        return u.inv(tid, "bad_chemicals")
                    recs.append((daily, mfg, used, tpq))
            else:
                raw = d.get("chemicals_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_chemicals_csv")
                rows = u.parse_csv(raw, ("chem", "daily", "mfg", "used", "tpq"), max_rows=100)
                if rows is None or len(rows) < 1:
                    return u.inv(tid, "bad_chemicals_csv")
                for row in rows:
                    if not isinstance(row, list) or len(row) < 5:
                        return u.inv(tid, "bad_chemicals_csv")
                    if u.str_id(row[0]) is None:
                        return u.inv(tid, "bad_chemicals_csv")
                    daily = u.csv_int(row[1], 0, 1000000000)
                    mfg = u.csv_int(row[2], 0, 1000000000)
                    used = u.csv_int(row[3], 0, 1000000000)
                    tpq = u.csv_int(row[4], 0, 1000000000)
                    if daily is None or mfg is None or used is None or tpq is None:
                        return u.inv(tid, "bad_chemicals_csv")
                    recs.append((daily, mfg, used, tpq))
        except Exception:
            return u.inv(tid, "bad_chemicals")
        t2 = 0
        tr = 0
        for daily, mfg, used, tpq in recs:
            limit = 10000
            if tpq > 0 and tpq < limit:
                limit = tpq
            if daily >= limit:
                t2 += 1
            if mfg >= 25000 or used >= 10000:
                tr += 1
        return {"task_id": tid, "status": "valid", "chemical_count": len(recs), "tier2_trigger_count": t2, "tri_trigger_count": tr, "tier2_required": t2 > 0, "tri_required": tr > 0}

    RENDER_FNS = {
        "mfg-drip-tape-lateral-eu-check": fn_render_drip,
        "mfg-drought-hay-days-destock-calc": fn_render_hay,
        "mfg-epa-lcr-lead-90th-pct-calc": fn_render_lcr,
        "mfg-epa608-refrigerant-leak-rate": fn_render_608,
        "mfg-epcra-tier2-tri-threshold": fn_render_epcra,
    }
    return RENDER_FNS


def _init_b1():
    def render_equine(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("stall_id", "weight_lb", "grain_scoop_lb", "grain_scoops_am", "grain_scoops_pm", "farrier_date", "coggins_date", "deworm_date")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("stall_id"))
        w = u.int_in(d.get("weight_lb"), 100, 4000)
        gs = u.int_in(d.get("grain_scoop_lb"), 1, 20)
        am = u.int_in(d.get("grain_scoops_am"), 0, 30)
        pm = u.int_in(d.get("grain_scoops_pm"), 0, 30)
        fd = u.parse_date(d.get("farrier_date"))
        cd = u.parse_date(d.get("coggins_date"))
        dd = u.parse_date(d.get("deworm_date"))
        if None in (sid, w, gs, am, pm, fd, cd, dd):
            return u.inv(tid, "invalid_input")
        gam = gs * am
        gpm = gs * pm
        fmn = u.div_he(w * 15, 1000)
        fmx = u.div_he(w * 2, 100)
        ev = []
        for nm, dt in (("Farrier", fd), ("Coggins", cd), ("Deworming", dd)):
            ds = dt.isoformat().replace("-", "")
            ev.append("BEGIN:VEVENT\nSUMMARY:" + nm + " " + sid + "\nDTSTART;VALUE=DATE:" + ds + "\nEND:VEVENT")
        ics = "\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//equine//EN"] + ev + ["END:VCALENDAR"])
        return {"task_id": tid, "status": "valid", "stall_id": sid, "grain_am_lb": gam, "grain_pm_lb": gpm, "grain_day_lb": gam + gpm, "forage_min_lb": fmn, "forage_max_lb": fmx, "ics": ics}

    def render_fao(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("kc_x1000", "depletion_mm") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if d.get("weather") is None and d.get("weather_csv") is None:
            return u.need(tid, ["weather"])
        kc = u.int_in(d.get("kc_x1000"), 1, 3000)
        dep = u.int_in(d.get("depletion_mm"), 0, 100000)
        if kc is None or dep is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if d.get("weather_csv") is not None:
            raw = d.get("weather_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            pr = u.parse_csv(raw, ("tmax", "tmin", "rh", "u2", "rs"), max_rows=50)
            if not pr:
                return u.inv(tid, "invalid_input")
            for r in pr:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "invalid_input")
                vals = [u.csv_int(r[0], -60, 60), u.csv_int(r[1], -60, 60), u.csv_int(r[2], 1, 100), u.csv_int(r[3], 0, 60), u.csv_int(r[4], 0, 60)]
                if None in vals:
                    return u.inv(tid, "invalid_input")
                rows.append(vals)
        else:
            wl = d.get("weather")
            if not isinstance(wl, list) or len(wl) == 0 or len(wl) > 50:
                return u.inv(tid, "invalid_input")
            for it in wl:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                vals = [u.int_in(it.get("tmax"), -60, 60), u.int_in(it.get("tmin"), -60, 60), u.int_in(it.get("rh"), 1, 100), u.int_in(it.get("u2"), 0, 60), u.int_in(it.get("rs"), 0, 60)]
                if None in vals:
                    return u.inv(tid, "invalid_input")
                rows.append(vals)
        te = 0
        tc = 0
        for tmax, tmin, rh, u2, rs in rows:
            if tmin > tmax:
                return u.inv(tid, "invalid_input")
            tx2 = tmax + tmin
            es = 61 + u.div_he(22 * tx2, 10) + u.div_he(35 * tx2 * tx2, 1000) + u.div_he(tx2 * tx2 * tx2, 4000)
            if es < 10:
                es = 10
            ea = u.div_he(es * rh, 100)
            vpd = es - ea
            if vpd < 0:
                vpd = 0
            dl = 44 + u.div_he(14 * tx2, 10) + u.div_he(15 * tx2 * tx2, 1000)
            if dl < 1:
                dl = 1
            rn10 = u.div_he(rs * 77, 10)
            n1 = 408 * dl * rn10
            n2 = 118800 * u2 * vpd
            d2 = 100000 * (tx2 + 546)
            den = 100 * dl + 6600 + 2244 * u2
            eto = u.div_he(n1 * d2 + n2 * 10000000, d2 * den)
            if eto < 0:
                eto = 0
            etc = u.div_he(eto * kc, 1000)
            te += eto
            tc += etc
        return {"task_id": tid, "status": "valid", "days": len(rows), "eto_mm_x100": te, "etc_mm_x100": tc, "new_depletion_mm_x100": dep * 100 + tc}

    def render_pond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("pond_id", "stage_cm", "table", "inflow_m3", "pan_evap_mm", "kp_x100", "seepage_m3", "withdrawals_m3", "low_pool_m3")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pid = u.str_id(d.get("pond_id"))
        stg = u.int_in(d.get("stage_cm"), 0, 100000)
        inf = u.int_in(d.get("inflow_m3"), 0, 1000000000)
        ev = u.int_in(d.get("pan_evap_mm"), 0, 1000)
        kp = u.int_in(d.get("kp_x100"), 1, 200)
        sp = u.int_in(d.get("seepage_m3"), 0, 1000000000)
        wd = u.int_in(d.get("withdrawals_m3"), 0, 1000000000)
        low = u.int_in(d.get("low_pool_m3"), 0, 1000000000)
        if None in (pid, stg, inf, ev, kp, sp, wd, low):
            return u.inv(tid, "invalid_input")
        tbl = d.get("table")
        if not isinstance(tbl, list) or len(tbl) < 2 or len(tbl) > 20:
            return u.inv(tid, "invalid_input")
        pts = []
        for it in tbl:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            s = u.int_in(it.get("s"), 0, 100000)
            a = u.int_in(it.get("a"), 0, 1000000000)
            v = u.int_in(it.get("v"), 0, 1000000000000)
            if None in (s, a, v):
                return u.inv(tid, "invalid_input")
            pts.append((s, a, v))
        for i in range(1, len(pts)):
            if pts[i][0] <= pts[i - 1][0] or pts[i][1] <= pts[i - 1][1] or pts[i][2] <= pts[i - 1][2]:
                return u.inv(tid, "invalid_input")
        if stg < pts[0][0] or stg > pts[-1][0]:
            return u.inv(tid, "invalid_input")
        area = pts[-1][1]
        svol = pts[-1][2]
        for i in range(len(pts) - 1):
            s1, a1, v1 = pts[i]
            s2, a2, v2 = pts[i + 1]
            if s1 <= stg <= s2:
                ds = s2 - s1
                area = a1 + u.div_he((a2 - a1) * (stg - s1), ds)
                svol = v1 + u.div_he((v2 - v1) * (stg - s1), ds)
                break
        el = u.div_he(area * ev * kp, 100000)
        dl = inf - el - sp - wd
        endv = svol + dl
        return {"task_id": tid, "status": "valid", "pond_id": pid, "start_vol_m3": svol, "area_m2": area, "evap_loss_m3": el, "delta_vol_m3": dl, "end_vol_m3": endv, "low_pool_alert": endv < low}

    def render_feedlot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("lot_id", "head_in", "head_out", "in_wt_lb", "out_wt_lb", "feed_lb", "feed_cost_c", "other_cost_c", "days")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lid = u.str_id(d.get("lot_id"))
        hi = u.int_in(d.get("head_in"), 1, 100000)
        ho = u.int_in(d.get("head_out"), 0, 100000)
        iw = u.int_in(d.get("in_wt_lb"), 1, 1000000000)
        ow = u.int_in(d.get("out_wt_lb"), 1, 1000000000)
        fl = u.int_in(d.get("feed_lb"), 1, 1000000000)
        fc = u.int_in(d.get("feed_cost_c"), 0, 1000000000000)
        oc = u.int_in(d.get("other_cost_c"), 0, 1000000000000)
        dy = u.int_in(d.get("days"), 1, 5000)
        if None in (lid, hi, ho, iw, ow, fl, fc, oc, dy):
            return u.inv(tid, "invalid_input")
        if ho > hi or ow <= iw:
            return u.inv(tid, "invalid_input")
        dpct = u.div_he((hi - ho) * 10000, hi)
        hdays = u.div_he((hi + ho) * dy, 2)
        if hdays <= 0:
            return u.inv(tid, "invalid_input")
        gain = ow - iw
        adg = u.div_he(gain * 1000, hdays)
        fcr = u.div_he(fl * 1000, gain)
        bke = u.div_he((fc + oc) * 100, ow)
        return {"task_id": tid, "status": "valid", "lot_id": lid, "head_days": hdays, "death_loss_pct_x100": dpct, "adg_x1000_lb": adg, "fcr_dm_x1000": fcr, "breakeven_cents_per_cwt": bke}

    def render_coc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("samples",) if k not in d or d[k] is None]
        if d.get("receipts") is None and d.get("receipt_csv") is None:
            miss.append("receipts")
        if miss:
            return u.need(tid, miss)
        sl = d.get("samples")
        if not isinstance(sl, list) or len(sl) == 0 or len(sl) > 50:
            return u.inv(tid, "invalid_input")
        samples = []
        for it in sl:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            sid = u.str_id(it.get("id"))
            an = it.get("an")
            pr = it.get("pr")
            cd = u.parse_date(it.get("c"))
            rd = u.parse_date(it.get("r"))
            if sid is None or an not in ("metal", "cyanide", "nutrient") or pr not in ("HCl", "HNO3", "NaOH") or cd is None or rd is None:
                return u.inv(tid, "invalid_input")
            samples.append((sid, an, pr, cd, rd))
        ids = [x[0] for x in samples]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "invalid_input")
        recs = []
        if d.get("receipt_csv") is not None:
            raw = d.get("receipt_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("id", "temp_c"), max_rows=50)
            if not rows:
                return u.inv(tid, "invalid_input")
            for r in rows:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(r[0])
                tp = u.csv_int(r[1], 0, 6)
                if rid is None or tp is None:
                    return u.inv(tid, "invalid_input")
                recs.append((rid, tp))
        else:
            rl = d.get("receipts")
            if not isinstance(rl, list) or len(rl) == 0 or len(rl) > 50:
                return u.inv(tid, "invalid_input")
            for it in rl:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                rid = u.str_id(it.get("id"))
                tp = u.int_in(it.get("temp_c"), 0, 6)
                if rid is None or tp is None:
                    return u.inv(tid, "invalid_input")
                recs.append((rid, tp))
        rids = [x[0] for x in recs]
        if len(set(rids)) != len(rids) or set(rids) != set(ids):
            return u.inv(tid, "invalid_input")
        reqp = {"metal": "HNO3", "cyanide": "NaOH", "nutrient": "HCl"}
        mxh = 0
        for sid, an, pr, cd, rd in samples:
            if pr != reqp[an] or rd < cd:
                return u.inv(tid, "invalid_input")
            h = (rd - cd).days * 24
            lim = 336 if an == "metal" else 48
            if h > lim:
                return u.inv(tid, "invalid_input")
            if h > mxh:
                mxh = h
        mxt = max(x[1] for x in recs)
        return {"task_id": tid, "status": "valid", "sample_count": len(samples), "max_temp_c": mxt, "max_hold_hours": mxh, "ok": True}

    RENDER_FNS = {
        "mfg-equine-barn-ration-deworm-ics": render_equine,
        "mfg-fao56-eto-kc-water-balance": render_fao,
        "mfg-farm-pond-seepage-stage-bal": render_pond,
        "mfg-feedlot-adg-fcr-breakeven": render_feedlot,
        "mfg-field-coc-preserv-hold-qa": render_coc,
    }
    return RENDER_FNS


def _init_b2():
    H1 = ("employee_id", "country", "comp_cents", "new_hire_months")

    H2 = ("company", "approved", "base_cents", "target_cash_cents", "lti_cents")

    H3 = ("reward_id", "payer_type", "amount_cents", "is_cash")

    H5 = ("case_id", "reported", "acked", "assigned", "subject", "investigator", "conflict", "recused")

    def fn_render_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = [k for k in ("ceo_comp_cents",) if k not in d or d.get(k) is None]
        if "employees" not in d and "employees_csv" not in d:
            missing.append("employees")
        if missing:
            return u.need(tid, missing)
        ceo = u.int_in(d.get("ceo_comp_cents"), 1, 10**15)
        if ceo is None:
            return u.inv(tid, "bad_ceo_comp")
        dm = d.get("de_minimis_declared", False)
        if not isinstance(dm, bool):
            return u.inv(tid, "bad_de_minimis")
        comps = []
        if d.get("employees_csv") is not None:
            raw = d.get("employees_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, H1, 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                if u.str_id(row[0]) is None or u.str_id(row[1]) is None:
                    return u.inv(tid, "bad_row")
                c = u.csv_int(row[2], 0, 10**15)
                m = u.csv_int(row[3], 0, 12)
                if c is None or m is None:
                    return u.inv(tid, "bad_row")
                comps.append((u.str_id(row[1]), c if m == 0 else u.div_he(c * 12, m)))
        else:
            rows = d.get("employees")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_employees")
            for item in rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                cid = u.str_id(item.get("employee_id"))
                ctry = u.str_id(item.get("country"))
                c = u.int_in(item.get("comp_cents"), 0, 10**15)
                m = u.int_in(item.get("new_hire_months"), 0, 12)
                if cid is None or ctry is None or c is None or m is None:
                    return u.inv(tid, "bad_row")
                comps.append((ctry, c if m == 0 else u.div_he(c * 12, m)))
        if not comps:
            return u.inv(tid, "no_employees")
        n = len(comps)
        non_us = sum(1 for ctry, _ in comps if ctry != "US")
        if dm:
            if non_us * 100 > n * 5:
                return u.inv(tid, "de_minimis_exceeds_5pct")
            vals = sorted(c for ctry, c in comps if ctry == "US")
        else:
            vals = sorted(c for _, c in comps)
        if not vals:
            return u.inv(tid, "no_us_employees")
        m = len(vals)
        med = vals[m // 2] if m % 2 else u.div_he(vals[m // 2 - 1] + vals[m // 2], 2)
        if med <= 0:
            return u.inv(tid, "zero_median")
        import math
        g = math.gcd(ceo, med)
        return {"task_id": tid, "status": "valid", "employee_count": m, "de_minimis_applied": dm,
                "median_comp_cents": med, "ceo_comp_cents": ceo, "ceo_ratio": f"{ceo // g}:{med // g}"}

    def fn_render_pct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = []
        if d.get("peer_group") is None:
            missing.append("peer_group")
        if d.get("companies") is None and d.get("companies_csv") is None:
            missing.append("companies")
        if missing:
            return u.need(tid, missing)
        pg = u.str_id(d.get("peer_group"))
        if pg is None:
            return u.inv(tid, "bad_peer_group")
        base, cash, lti = [], [], []
        if d.get("companies_csv") is not None:
            raw = d["companies_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, H2, 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 5 or u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_row")
                ap = u.csv_bool(row[1])
                b = u.csv_int(row[2], 0, 10**15)
                c = u.csv_int(row[3], 0, 10**15)
                l = u.csv_int(row[4], 0, 10**15)
                if ap is None or b is None or c is None or l is None:
                    return u.inv(tid, "bad_row")
                if ap:
                    base.append(b); cash.append(c); lti.append(l)
        else:
            rows = d["companies"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_companies")
            for item in rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                ap = item.get("approved")
                b = u.int_in(item.get("base_cents"), 0, 10**15)
                c = u.int_in(item.get("target_cash_cents"), 0, 10**15)
                l = u.int_in(item.get("lti_cents"), 0, 10**15)
                if not isinstance(ap, bool) or u.str_id(item.get("company")) is None or b is None or c is None or l is None:
                    return u.inv(tid, "bad_row")
                if ap:
                    base.append(b); cash.append(c); lti.append(l)
        if not base:
            return u.inv(tid, "no_approved_peers")
        def rk(a, p):
            i = (p * len(a) + 99) // 100 - 1
            return a[0 if i < 0 else (len(a) - 1 if i >= len(a) else i)]
        base.sort(); cash.sort(); lti.sort()
        return {"task_id": tid, "status": "valid", "peer_group": pg, "approved_count": len(base),
                "base_p25": rk(base, 25), "base_p50": rk(base, 50), "base_p75": rk(base, 75),
                "target_cash_p25": rk(cash, 25), "target_cash_p50": rk(cash, 50), "target_cash_p75": rk(cash, 75),
                "lti_p25": rk(lti, 25), "lti_p50": rk(lti, 50), "lti_p75": rk(lti, 75)}

    def fn_render_spiif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = []
        if d.get("plan_id") is None:
            missing.append("plan_id")
        if d.get("rewards") is None and d.get("rewards_csv") is None:
            missing.append("rewards")
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("plan_id"))
        if pid is None:
            return u.inv(tid, "bad_plan_id")
        rows = []
        if d.get("rewards_csv") is not None:
            raw = d["rewards_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, H3, 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4 or u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_row")
                pt = u.str_id(row[1])
                amt = u.csv_int(row[2], 0, 10**15)
                cash = u.csv_bool(row[3])
                if pt is None or amt is None or cash is None:
                    return u.inv(tid, "bad_row")
                rows.append((pt, amt, cash))
        else:
            data = d["rewards"]
            if not isinstance(data, list):
                return u.inv(tid, "bad_rewards")
            for it in data:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                pt = u.str_id(it.get("payer_type"))
                amt = u.int_in(it.get("amount_cents"), 0, 10**15)
                cash = it.get("is_cash")
                if u.str_id(it.get("reward_id")) is None or pt is None or amt is None or not isinstance(cash, bool):
                    return u.inv(tid, "bad_row")
                rows.append((pt, amt, cash))
        if not rows:
            return u.inv(tid, "no_rewards")
        w2 = reg = nec = w2c = necc = 0
        for pt, amt, cash in rows:
            if pt == "employer":
                w2 += amt; w2c += 1
                if cash:
                    reg += amt
            elif pt == "third_party":
                nec += amt; necc += 1
            else:
                return u.inv(tid, "bad_payer_type")
        return {"task_id": tid, "status": "valid", "plan_id": pid, "reward_count": len(rows),
                "w2_wages_cents": w2, "regular_rate_included_cents": reg, "nec_1099_cents": nec,
                "w2_reward_count": w2c, "nec_reward_count": necc}

    def fn_render_osha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = [k for k in ("day_to_day_supervision", "injuries") if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        dds = d.get("day_to_day_supervision")
        if not isinstance(dds, bool):
            return u.inv(tid, "bad_day_to_day")
        items = d.get("injuries")
        if not isinstance(items, list):
            return u.inv(tid, "bad_injuries")
        host_n = ag_n = dc = mis = 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            wid = u.str_id(it.get("injury_id"))
            wt = u.str_id(it.get("worker_type"))
            hl = it.get("host_logged")
            al = it.get("agency_logged")
            if wid is None or wt not in ("temp", "direct") or not isinstance(hl, bool) or not isinstance(al, bool):
                return u.inv(tid, "bad_row")
            if hl:
                host_n += 1
            if al:
                ag_n += 1
            if hl and al:
                dc += 1
            exp_host = (wt == "direct") or dds
            if exp_host:
                if not (hl and not al):
                    mis += 1
            else:
                if not (al and not hl):
                    mis += 1
        return {"task_id": tid, "status": "valid", "day_to_day_supervision": dds,
                "injury_count": len(items), "host_osha300_count": host_n, "agency_osha300_count": ag_n,
                "double_count": dc, "misassigned_count": mis, "compliant": dc == 0 and mis == 0}

    def fn_render_wb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = []
        if d.get("policy_id") is None:
            missing.append("policy_id")
        if d.get("cases") is None and d.get("cases_csv") is None:
            missing.append("cases")
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d.get("policy_id"))
        if pid is None:
            return u.inv(tid, "bad_policy_id")
        import datetime
        def bdays(a, b):
            if b < a:
                return -1
            cur = a + datetime.timedelta(days=1)
            n = 0
            while cur <= b:
                if cur.weekday() < 5:
                    n += 1
                cur += datetime.timedelta(days=1)
            return n
        rows = []
        if d.get("cases_csv") is not None:
            raw = d["cases_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, H5, 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 8:
                    return u.inv(tid, "bad_row")
                cid = u.str_id(row[0]); subj = u.str_id(row[4]); inv = u.str_id(row[5])
                rd = u.parse_date(row[1]); ad = u.parse_date(row[2]); sd = u.parse_date(row[3])
                cf = u.csv_bool(row[6]); rc = u.csv_bool(row[7])
                if None in (cid, subj, inv, rd, ad, sd, cf, rc):
                    return u.inv(tid, "bad_row")
                rows.append((cid, rd, ad, sd, subj, inv, cf, rc))
        else:
            data = d["cases"]
            if not isinstance(data, list):
                return u.inv(tid, "bad_cases")
            for it in data:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                cid = u.str_id(it.get("case_id")); subj = u.str_id(it.get("subject")); inv = u.str_id(it.get("investigator"))
                rd = u.parse_date(it.get("reported")); ad = u.parse_date(it.get("acked")); sd = u.parse_date(it.get("assigned"))
                cf = it.get("conflict"); rc = it.get("recused")
                if None in (cid, subj, inv, rd, ad, sd) or not isinstance(cf, bool) or not isinstance(rc, bool):
                    return u.inv(tid, "bad_row")
                rows.append((cid, rd, ad, sd, subj, inv, cf, rc))
        if not rows:
            return u.inv(tid, "no_cases")
        ack_m = asg_m = rec_m = 0
        bad = []
        for cid, rd, ad, sd, subj, inv, cf, rc in rows:
            a_days = bdays(rd, ad); s_days = bdays(rd, sd)
            if a_days < 0 or s_days < 0:
                return u.inv(tid, "bad_dates")
            ao = a_days <= 2; so = s_days <= 5
            ro = not ((cf or subj == inv) and not rc)
            if ao:
                ack_m += 1
            if so:
                asg_m += 1
            if ro:
                rec_m += 1
            if not (ao and so and ro):
                bad.append(cid)
        bad.sort()
        return {"task_id": tid, "status": "valid", "policy_id": pid, "case_count": len(rows),
                "ack_sla_met_count": ack_m, "assign_sla_met_count": asg_m, "recusal_ok_count": rec_m,
                "violation_count": len(bad), "violations": bad, "overall_ok": len(bad) == 0}

    RENDER_FNS = {
        "hr-comp-exec-pay-ratio-sec": fn_render_pay,
        "hr-comp-proxy-peer-percentile": fn_render_pct,
        "hr-comp-spiif-sales-contest-tax": fn_render_spiif,
        "hr-compliance-osha-temp-worker": fn_render_osha,
        "hr-compliance-whistleblower-sla": fn_render_wb,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "std-sql-cte-to-subquery-inline"

    T2 = "std-sql-data-masking-view-gen"

    T3 = "std-sql-dedup-latest-tiebreak"

    T4 = "std-sql-distinct-count-exact-rollups"

    T5 = "std-sql-duckdb-parquet-glob-copy"

    def fn_render_cte(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("ctes", "main") if k not in d]
        if missing:
            return u.need(tid, missing)
        ctes, main = d.get("ctes"), d.get("main")
        if not isinstance(ctes, list) or not (1 <= len(ctes) <= 8):
            return u.inv(tid, "bad_input")
        if not isinstance(main, str) or not main.strip() or len(main) > 160 or ";" in main:
            return u.inv(tid, "bad_input")
        names, pairs = [], []
        for item in ctes:
            if not isinstance(item, list) or len(item) != 2:
                return u.inv(tid, "bad_input")
            name = u.sql_ident(item[0])
            expr = item[1]
            if (name is None or not isinstance(expr, str) or not expr.strip()
                    or len(expr) > 160 or ";" in expr or name in names):
                return u.inv(tid, "bad_input")
            names.append(name)
            pairs.append((name, expr))
        def _has_cte_ref(sql_text, target):
            tlow = target.lower()
            tlen = len(tlow)
            n = len(sql_text)
            end_w = bool(target) and (target[-1].isalnum() or target[-1] == "_")
            for m in re.finditer(r"(?i)\b(?:FROM|JOIN)\s+", sql_text):
                end = m.end()
                if end + tlen <= n and sql_text[end:end + tlen].lower() == tlow:
                    after = end + tlen
                    after_w = after < n and (sql_text[after].isalnum() or sql_text[after] == "_")
                    if end_w != after_w:
                        return True
            return False

        def _sub_cte_ref(sql_text, target, repl):
            tlow = target.lower()
            tlen = len(tlow)
            n = len(sql_text)
            end_w = bool(target) and (target[-1].isalnum() or target[-1] == "_")
            out = []
            last = 0
            total = 0
            def _append(part):
                nonlocal total
                if total + len(part) > 16384:
                    return False
                out.append(part)
                total += len(part)
                return True
            for m in re.finditer(r"(?i)\b(FROM|JOIN)(\s+)", sql_text):
                if m.start() < last:
                    continue
                end = m.end()
                if end + tlen <= n and sql_text[end:end + tlen].lower() == tlow:
                    after = end + tlen
                    after_w = after < n and (sql_text[after].isalnum() or sql_text[after] == "_")
                    if end_w != after_w:
                        if not _append(sql_text[last:m.start()]):
                            return None
                        if not _append(m.group(1) + m.group(2) + "(" + repl + ") AS " + target):
                            return None
                        last = after
            if not _append(sql_text[last:]):
                return None
            return "".join(out)

        for i, (_, expr) in enumerate(pairs):
            for later in names[i:]:
                if _has_cte_ref(expr, later):
                    return u.inv(tid, "bad_input")
        resolved = {}
        for name, expr in pairs:
            cur = expr
            for prev in names:
                if prev == name:
                    break
                nxt = _sub_cte_ref(cur, prev, resolved[prev])
                if nxt is None or len(nxt) > 16384:
                    return u.inv(tid, "bad_input")
                cur = nxt
            resolved[name] = cur
        query = main
        for name in names:
            c = resolved[name]
            nxt = _sub_cte_ref(query, name, c)
            if nxt is None or len(nxt) > 16384:
                return u.inv(tid, "bad_input")
            query = nxt
        return {"task_id": tid, "status": "valid", "query": query, "subquery_count": len(pairs)}

    def fn_render_mask(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("table", "columns", "rules") if k not in d]
        if missing:
            return u.need(tid, missing)
        table = u.sql_ident(d.get("table"))
        columns, rules = d.get("columns"), d.get("rules")
        if table is None or not isinstance(columns, list) or not (1 <= len(columns) <= 12) or not isinstance(rules, dict):
            return u.inv(tid, "bad_input")
        cols = []
        for c in columns:
            if not isinstance(c, str):
                return u.inv(tid, "bad_input")
            cid = u.sql_ident(c)
            if cid is None or cid in cols:
                return u.inv(tid, "bad_input")
            cols.append(cid)
        allowed = ("keep", "hash", "redact_email", "truncate_date", "drop")
        for k, v in rules.items():
            if not isinstance(k, str) or k not in cols or not isinstance(v, str) or v not in allowed:
                return u.inv(tid, "bad_input")
        exprs, out, dropped = [], [], []
        for c in cols:
            r = rules.get(c, "keep")
            if r == "drop":
                dropped.append(c)
                continue
            if r == "keep":
                e = c
            elif r == "hash":
                e = "sha256(CAST(" + c + " AS TEXT))"
            elif r == "redact_email":
                e = "'***@***'"
            else:
                e = "substr(CAST(" + c + " AS TEXT), 1, 7)"
            exprs.append(e + " AS " + c)
            out.append(c)
        if not out:
            return u.inv(tid, "bad_input")
        view = table + "_masked"
        sql = "CREATE VIEW " + view + " AS SELECT " + ", ".join(exprs) + " FROM " + table
        return {"task_id": tid, "status": "valid", "view": view, "sql": sql, "columns": out, "dropped": dropped}

    def fn_render_dedup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("table", "keys") if k not in d]
        if missing:
            return u.need(tid, missing)
        table, keys = u.sql_ident(d.get("table")), d.get("keys")
        if table is None or not isinstance(keys, list) or not (1 <= len(keys) <= 8):
            return u.inv(tid, "bad_input")
        cols = []
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_input")
            kid = u.sql_ident(k)
            if kid is None or kid in cols:
                return u.inv(tid, "bad_input")
            cols.append(kid)
        part = ", ".join(cols)
        sql = ("SELECT * FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY " + part +
               " ORDER BY updated_at DESC, seq_no DESC, is_deleted ASC) AS rn FROM " + table +
               ") AS dedup WHERE rn = 1")
        return {"task_id": tid, "status": "valid", "sql": sql, "partition_by": cols,
                "tiebreak": ["updated_at", "seq_no", "is_deleted"]}

    def fn_render_distinct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("table", "user_col", "date_col", "grains") if k not in d]
        if missing:
            return u.need(tid, missing)
        table, user, date = u.sql_ident(d.get("table")), u.sql_ident(d.get("user_col")), u.sql_ident(d.get("date_col"))
        grains = d.get("grains")
        if table is None or user is None or date is None or user == date:
            return u.inv(tid, "bad_input")
        if not isinstance(grains, list) or not (1 <= len(grains) <= 3):
            return u.inv(tid, "bad_input")
        gs = set()
        for g in grains:
            if not isinstance(g, str) or g not in ("day", "week", "month") or g in gs:
                return u.inv(tid, "bad_input")
            gs.add(g)
        ordered = [g for g in ("day", "week", "month") if g in gs]
        parts = []
        for g in ordered:
            if g == "day":
                bucket = "CAST(" + date + " AS DATE)"
            elif g == "week":
                bucket = "date_trunc('week', " + date + ")"
            else:
                bucket = "date_trunc('month', " + date + ")"
            parts.append(g + " AS (SELECT '" + g + "' AS grain, " + bucket +
                         " AS bucket, COUNT(DISTINCT " + user + ") AS users FROM " + table + " GROUP BY 1, 2)")
        sql = "WITH " + ", ".join(parts) + " " + " UNION ALL ".join("SELECT grain, bucket, users FROM " + g for g in ordered)
        return {"task_id": tid, "status": "valid", "sql": sql, "grains": ordered}

    def fn_render_parquet(tid, d, u):
        def ok_path(x):
            return isinstance(x, str) and 1 <= len(x) <= 120 and all(ch.isalnum() or ch in "._-/" for ch in x)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("target", "partition_by") if k not in d]
        if missing:
            return u.need(tid, missing)
        target, parts_in = d.get("target"), d.get("partition_by")
        if not isinstance(target, str) or not ok_path(target) or not isinstance(parts_in, list) or not (1 <= len(parts_in) <= 4):
            return u.inv(tid, "bad_input")
        parts = []
        for p in parts_in:
            if not isinstance(p, str):
                return u.inv(tid, "bad_input")
            pid = u.sql_ident(p)
            if pid is None or pid in parts:
                return u.inv(tid, "bad_input")
            parts.append(pid)
        srcs = []
        if "sources_csv" in d and d.get("sources_csv") is not None:
            raw = d.get("sources_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("path", "format", "rows", "compressed"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                p, fmt, rc, cc = row
                if not ok_path(p) or not isinstance(fmt, str) or fmt not in ("csv", "jsonl", "parquet"):
                    return u.inv(tid, "bad_input")
                rv, cv = u.csv_int(rc, 0, 1000000000), u.csv_bool(cc)
                if rv is None or cv is None:
                    return u.inv(tid, "bad_input")
                srcs.append((p, fmt, rv, cv))
        elif "sources" in d and d.get("sources") is not None:
            rows = d.get("sources")
            if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_input")
            for row in rows:
                if isinstance(row, dict):
                    if not all(k in row for k in ("path", "format", "rows", "compressed")):
                        return u.inv(tid, "bad_input")
                    p, fmt, rv, cv = row["path"], row["format"], row["rows"], row["compressed"]
                elif isinstance(row, list) and len(row) == 4:
                    p, fmt, rv, cv = row
                else:
                    return u.inv(tid, "bad_input")
                if not ok_path(p) or not isinstance(fmt, str) or fmt not in ("csv", "jsonl", "parquet"):
                    return u.inv(tid, "bad_input")
                r = u.int_in(rv, 0, 1000000000)
                if r is None or not isinstance(cv, bool):
                    return u.inv(tid, "bad_input")
                srcs.append((p, fmt, r, cv))
        else:
            return u.need(tid, ["sources"])
        if len(srcs) == 0:
            return u.inv(tid, "bad_input")
        selects = []
        for p, fmt, _, _ in srcs:
            if fmt == "csv":
                e = "read_csv_auto('" + p + "')"
            elif fmt == "jsonl":
                e = "read_json_auto('" + p + "')"
            else:
                e = "read_parquet('" + p + "')"
            selects.append("SELECT * FROM " + e)
        inner = " UNION ALL ".join(selects)
        sql = ("COPY (" + inner + ") TO '" + target + "' (FORMAT PARQUET, PARTITION_BY (" +
               ", ".join(parts) + "), COMPRESSION ZSTD)")
        return {"task_id": tid, "status": "valid", "sql": sql, "source_count": len(srcs),
                "total_rows": sum(r for _, _, r, _ in srcs),
                "compressed_count": sum(1 for _, _, _, c in srcs if c), "partition_by": parts}

    RENDER_FNS = {
        T1: fn_render_cte,
        T2: fn_render_mask,
        T3: fn_render_dedup,
        T4: fn_render_distinct,
        T5: fn_render_parquet,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
