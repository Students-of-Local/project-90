#!/usr/bin/env python3
"""Deterministic renderer for fin-ap-aba-routing-checksum."""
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
  "fin-ap-aba-routing-checksum": "fin-ap-aba-routing-checksum",
  "fin-ap-ar-bilateral-netting": "fin-ap-ar-bilateral-netting",
  "fin-ap-duty-drawback-99pct-claim": "fin-ap-duty-drawback-99pct-claim",
  "fin-ap-dynamic-discount-yield": "fin-ap-dynamic-discount-yield",
  "fin-ap-iban-iso13616-mod97": "fin-ap-iban-iso13616-mod97",
  "fin-gl-chips-pacs008-nostro": "fin-gl-chips-pacs008-nostro",
  "fin-gl-conv-debt-asu2020-06": "fin-gl-conv-debt-asu2020-06",
  "fin-gl-eps-basic-diluted-tsm": "fin-gl-eps-basic-diluted-tsm",
  "fin-gl-fednow-rtp-24x7-cutoff": "fin-gl-fednow-rtp-24x7-cutoff",
  "fin-gl-fedwire-imad-omad-tie": "fin-gl-fedwire-imad-omad-tie",
  "fin-saas-arr-pareto-hhi-risk": "fin-saas-arr-pareto-hhi-risk",
  "fin-saas-burn-multiple-hype": "fin-saas-burn-multiple-hype",
  "fin-saas-carr-vs-live-arr-bridge": "fin-saas-carr-vs-live-arr-bridge",
  "fin-saas-channel-cac-payback": "fin-saas-channel-cac-payback",
  "fin-saas-cogs-opex-gross-margin": "fin-saas-cogs-opex-gross-margin",
  "fin-tax-pillar2-globe-15pct": "fin-tax-pillar2-globe-15pct",
  "fin-tax-ptet-salt-workaround": "fin-tax-ptet-salt-workaround",
  "fin-tax-scorp-reasonable-salary": "fin-tax-scorp-reasonable-salary",
  "fin-tax-state-apportion-ssf-3f": "fin-tax-state-apportion-ssf-3f",
  "fin-tax-transfer-pricing-iqr": "fin-tax-transfer-pricing-iqr"
}
REQ_FIELDS = {
  "fin-ap-aba-routing-checksum": [
    "routing_numbers"
  ],
  "fin-ap-ar-bilateral-netting": [
    "counterparty",
    "ap_cents",
    "ar_cents"
  ],
  "fin-ap-duty-drawback-99pct-claim": [
    "imports",
    "bom",
    "exports"
  ],
  "fin-ap-dynamic-discount-yield": [
    "hurdle_bps",
    "quotes"
  ],
  "fin-ap-iban-iso13616-mod97": [
    "ibans"
  ],
  "fin-gl-chips-pacs008-nostro": [
    "uetr",
    "currency",
    "settlement_cents",
    "deduction_cents",
    "nostro_cents"
  ],
  "fin-gl-conv-debt-asu2020-06": [
    "par_cents",
    "coupon_bp",
    "issue_cost_cents",
    "eff_bp",
    "tax_bp",
    "net_income_cents",
    "basic_shares",
    "conv_shares"
  ],
  "fin-gl-eps-basic-diluted-tsm": [
    "net_income_cents",
    "pref_div_cents",
    "basic_shares",
    "option_shares",
    "strike_cents",
    "avg_price_cents",
    "conv_shares",
    "conv_addback_cents"
  ],
  "fin-gl-fednow-rtp-24x7-cutoff": [
    "utc_ts",
    "tz_offset_min",
    "cutoff_min",
    "erp_date"
  ],
  "fin-gl-fedwire-imad-omad-tie": [
    "message",
    "direction",
    "gl_cents",
    "gl_ref"
  ],
  "fin-saas-arr-pareto-hhi-risk": [
    "customers"
  ],
  "fin-saas-burn-multiple-hype": [
    "cash_change_cents",
    "financing_cents",
    "debt_cents",
    "net_new_arr_cents"
  ],
  "fin-saas-carr-vs-live-arr-bridge": [
    "live_arr_cents",
    "backlog",
    "churn"
  ],
  "fin-saas-channel-cac-payback": [
    "sm_cents",
    "gm_bp",
    "channels"
  ],
  "fin-saas-cogs-opex-gross-margin": [
    "rev_cents",
    "host_cents",
    "api_cents",
    "support_cents",
    "csm_ret_cents",
    "csm_up_cents",
    "amort_cents"
  ],
  "fin-tax-pillar2-globe-15pct": [
    "jurisdiction",
    "globe_income",
    "covered_taxes",
    "payroll",
    "tangible_assets"
  ],
  "fin-tax-ptet-salt-workaround": [
    "entity_income",
    "state_rate_bps",
    "federal_rate_bps",
    "resident_pct",
    "salt_cap"
  ],
  "fin-tax-scorp-reasonable-salary": [
    "total_profit",
    "salary",
    "health_ins"
  ],
  "fin-tax-state-apportion-ssf-3f": [
    "state"
  ],
  "fin-tax-transfer-pricing-iqr": [
    "revenue",
    "costs",
    "comparables"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ap-aba-routing-checksum": [
    "routing_numbers",
    "routing_numbers_csv"
  ],
  "fin-ap-ar-bilateral-netting": [
    "ap_cents",
    "ar_cents",
    "counterparty"
  ],
  "fin-ap-duty-drawback-99pct-claim": [
    "bom",
    "exports",
    "imports"
  ],
  "fin-ap-dynamic-discount-yield": [
    "hurdle_bps",
    "quotes"
  ],
  "fin-ap-iban-iso13616-mod97": [
    "ibans"
  ],
  "fin-gl-chips-pacs008-nostro": [
    "currency",
    "deduction_cents",
    "nostro_cents",
    "settlement_cents",
    "uetr"
  ],
  "fin-gl-conv-debt-asu2020-06": [
    "basic_shares",
    "conv_shares",
    "coupon_bp",
    "eff_bp",
    "issue_cost_cents",
    "net_income_cents",
    "par_cents",
    "tax_bp"
  ],
  "fin-gl-eps-basic-diluted-tsm": [
    "avg_price_cents",
    "basic_shares",
    "conv_addback_cents",
    "conv_shares",
    "net_income_cents",
    "option_shares",
    "pref_div_cents",
    "strike_cents"
  ],
  "fin-gl-fednow-rtp-24x7-cutoff": [
    "cutoff_min",
    "erp_date",
    "tz_offset_min",
    "utc_ts"
  ],
  "fin-gl-fedwire-imad-omad-tie": [
    "direction",
    "gl_cents",
    "gl_ref",
    "message"
  ],
  "fin-saas-arr-pareto-hhi-risk": [
    "customers",
    "customers_csv"
  ],
  "fin-saas-burn-multiple-hype": [
    "cash_change_cents",
    "debt_cents",
    "financing_cents",
    "net_new_arr_cents"
  ],
  "fin-saas-carr-vs-live-arr-bridge": [
    "backlog",
    "churn",
    "live_arr_cents"
  ],
  "fin-saas-channel-cac-payback": [
    "channels",
    "gm_bp",
    "sm_cents"
  ],
  "fin-saas-cogs-opex-gross-margin": [
    "amort_cents",
    "api_cents",
    "csm_ret_cents",
    "csm_up_cents",
    "host_cents",
    "rev_cents",
    "support_cents"
  ],
  "fin-tax-pillar2-globe-15pct": [
    "covered_taxes",
    "globe_income",
    "jurisdiction",
    "payroll",
    "tangible_assets"
  ],
  "fin-tax-ptet-salt-workaround": [
    "entity_income",
    "federal_rate_bps",
    "resident_pct",
    "salt_cap",
    "state_rate_bps"
  ],
  "fin-tax-scorp-reasonable-salary": [
    "health_ins",
    "salary",
    "total_profit"
  ],
  "fin-tax-state-apportion-ssf-3f": [
    "factors",
    "factors_csv",
    "state"
  ],
  "fin-tax-transfer-pricing-iqr": [
    "comparables",
    "costs",
    "revenue"
  ]
}.items()}
CSV_MODES = {
  "fin-ap-aba-routing-checksum": [
    "routing_numbers",
    "routing_numbers_csv"
  ],
  "fin-saas-arr-pareto-hhi-risk": [
    "customers",
    "customers_csv"
  ],
  "fin-tax-state-apportion-ssf-3f": [
    "factors",
    "factors_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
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
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_aba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "routing_numbers_csv" in d:
            raw = d.get("routing_numbers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("routing_number",), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            nums = []
            for row in rows:
                if not isinstance(row, list) or len(row) < 1:
                    return u.inv(tid, "bad_row")
                n = u.csv_int(row[0], 0, 999999999)
                if n is None:
                    return u.inv(tid, "bad_row")
                nums.append(n)
        elif "routing_numbers" in d:
            raw = d.get("routing_numbers")
            if not isinstance(raw, list) or len(raw) > 50:
                return u.inv(tid, "bad_list")
            nums = []
            for v in raw:
                n = u.int_in(v, 0, 999999999)
                if n is None:
                    return u.inv(tid, "bad_row")
                nums.append(n)
        else:
            return u.need(tid, ["routing_numbers"])
        passed = 0
        failed = []
        for n in nums:
            s = f"{n:09d}"
            chk = (3 * (int(s[0]) + int(s[3]) + int(s[6])) + 7 * (int(s[1]) + int(s[4]) + int(s[7])) + int(s[2]) + int(s[5]) + int(s[8])) % 10
            pre = int(s[:2])
            ok = chk == 0 and (pre <= 12 or 21 <= pre <= 32 or 61 <= pre <= 72 or pre == 80)
            if ok:
                passed += 1
            else:
                failed.append(s)
        return {"task_id": tid, "status": "valid", "total": len(nums), "passed": passed, "failed": failed}

    def fn_render_net(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("counterparty", "ap_cents", "ar_cents") if k not in d]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("counterparty")) is None:
            return u.inv(tid, "bad_counterparty")
        ap = d.get("ap_cents")
        ar = d.get("ar_cents")
        if not isinstance(ap, list) or not isinstance(ar, list) or len(ap) > 100 or len(ar) > 100:
            return u.inv(tid, "bad_ledger")
        total_ap = 0
        for v in ap:
            n = u.int_in(v, 0, 1000000000000000)
            if n is None:
                return u.inv(tid, "bad_amount")
            total_ap += n
        total_ar = 0
        for v in ar:
            n = u.int_in(v, 0, 1000000000000000)
            if n is None:
                return u.inv(tid, "bad_amount")
            total_ar += n
        offset = total_ap if total_ap < total_ar else total_ar
        net_cash = total_ar - total_ap
        return {"task_id": tid, "status": "valid", "ap_cents": total_ap, "ar_cents": total_ar, "offset_cents": offset, "net_cash_cents": net_cash, "cleared_ap_cents": total_ap, "cleared_ar_cents": total_ar, "proof": net_cash + total_ap == total_ar}

    def fn_render_drawback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("imports", "bom", "exports") if k not in d]
        if missing:
            return u.need(tid, missing)
        imports = d.get("imports")
        bom = d.get("bom")
        exports = d.get("exports")
        if not isinstance(imports, list) or len(imports) > 50:
            return u.inv(tid, "bad_imports")
        if not isinstance(bom, list) or len(bom) > 50:
            return u.inv(tid, "bad_bom")
        if not isinstance(exports, list) or len(exports) > 50:
            return u.inv(tid, "bad_exports")
        imp_rows = []
        for item in imports:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_imports")
            part = u.str_id(item.get("part"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            duty = u.int_in(item.get("duty_cents"), 0, 1000000000000000)
            hmf = u.int_in(item.get("hmf_cents"), 0, 1000000000000000)
            if part is None or qty is None or duty is None or hmf is None:
                return u.inv(tid, "bad_imports")
            imp_rows.append((part, qty, duty, hmf))
        bom_rows = []
        for item in bom:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_bom")
            fin = u.str_id(item.get("finished"))
            part = u.str_id(item.get("part"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            if fin is None or part is None or qty is None:
                return u.inv(tid, "bad_bom")
            bom_rows.append((fin, part, qty))
        exp_rows = []
        for item in exports:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_exports")
            fin = u.str_id(item.get("finished"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            if fin is None or qty is None:
                return u.inv(tid, "bad_exports")
            exp_rows.append((fin, qty))
        exp_qty = {}
        for fin, qty in exp_rows:
            exp_qty[fin] = exp_qty.get(fin, 0) + qty
        need = {}
        for fin, part, qty in bom_rows:
            if fin in exp_qty:
                need[part] = need.get(part, 0) + qty * exp_qty[fin]
        remaining = dict(need)
        eq = ed = claim_total = hmf_total = 0
        for part, qty, duty, hmf in imp_rows:
            avail = remaining.get(part, 0)
            elig = qty if qty < avail else avail
            if elig < 0:
                elig = 0
            remaining[part] = avail - elig
            eq += elig
            elig_duty = u.div_he(duty * elig, qty)
            ed += elig_duty
            claim_total += u.div_he(elig_duty * 99, 100)
            hmf_total += hmf
        return {"task_id": tid, "status": "valid", "eligible_qty": eq, "eligible_duty_cents": ed, "claim_cents": claim_total, "hmf_excluded_cents": hmf_total}

    def fn_render_discount(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("hurdle_bps", "quotes") if k not in d]
        if missing:
            return u.need(tid, missing)
        hurdle = u.int_in(d.get("hurdle_bps"), 0, 100000)
        if hurdle is None:
            return u.inv(tid, "bad_hurdle")
        quotes = d.get("quotes")
        if not isinstance(quotes, list) or len(quotes) > 50:
            return u.inv(tid, "bad_quotes")
        rows = []
        total_dc = 0
        caps = 0
        for idx, item in enumerate(quotes):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_quote")
            amount = u.int_in(item.get("amount_cents"), 1, 1000000000000000)
            dbps = u.int_in(item.get("discount_bps"), 0, 5000)
            dday = u.int_in(item.get("discount_day"), 1, 365)
            nday = u.int_in(item.get("net_day"), 1, 365)
            pday = u.int_in(item.get("pay_day"), 0, 365)
            if amount is None or dbps is None or dday is None or nday is None or pday is None:
                return u.inv(tid, "bad_quote")
            if pday > dday or dday >= nday:
                return u.inv(tid, "bad_terms")
            dc = u.div_he(amount * dbps * pday, 10000 * dday)
            if dc >= amount:
                return u.inv(tid, "bad_terms")
            net = amount - dc
            apr = u.div_he(dc * 10000 * 365, net * (nday - pday))
            cap = apr >= hurdle
            if cap:
                caps += 1
            total_dc += dc
            rows.append({"index": idx, "pay_day": pday, "discount_cents": dc, "net_cents": net, "apr_bps": apr, "capture": cap})
        rows.sort(key=lambda r: (-r["apr_bps"], r["index"]))
        return {"task_id": tid, "status": "valid", "hurdle_bps": hurdle, "candidates": rows, "total_discount_cents": total_dc, "capture_count": caps}

    def fn_render_iban(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "ibans" not in d:
            return u.need(tid, ["ibans"])
        ibans = d.get("ibans")
        if not isinstance(ibans, list) or len(ibans) > 50:
            return u.inv(tid, "bad_ibans")
        lens = {"AT":20,"BE":16,"BG":22,"CH":21,"CY":28,"CZ":24,"DE":22,"DK":18,"EE":20,"ES":24,"FI":18,"FR":27,"GB":22,"GR":27,"HR":21,"HU":28,"IE":22,"IS":26,"IT":27,"LI":21,"LT":20,"LU":20,"LV":21,"MC":27,"MT":31,"NL":18,"NO":15,"PL":28,"PT":25,"RO":24,"SE":24,"SI":19,"SK":24,"SM":27,"TR":26,"AE":23,"AL":28,"AZ":28,"BA":20,"BH":22,"BR":29,"CR":22,"DO":28,"GE":22,"IL":23,"JO":30,"KW":30,"KZ":20,"LB":28,"MA":28,"MD":24,"ME":22,"MK":19,"MU":30,"PK":24,"QA":29,"RS":22,"SA":24,"TN":24,"UA":29,"VA":22}
        passed = 0
        failed = []
        for idx, v in enumerate(ibans):
            if not isinstance(v, str):
                return u.inv(tid, "bad_iban")
            s = v.replace(" ", "").upper()
            ok = True
            if len(s) < 4 or lens.get(s[:2]) != len(s):
                ok = False
            if ok:
                for ch in s:
                    if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                        ok = False
                        break
            if ok:
                rear = s[4:] + s[:4]
                rem = 0
                for ch in rear:
                    if "0" <= ch <= "9":
                        rem = (rem * 10 + ord(ch) - 48) % 97
                    else:
                        rem = (rem * 100 + ord(ch) - 55) % 97
                if rem != 1:
                    ok = False
            if ok:
                passed += 1
            else:
                failed.append(idx)
        return {"task_id": tid, "status": "valid", "total": len(ibans), "passed": passed, "failed": failed}

    RENDER_FNS = {
        "fin-ap-aba-routing-checksum": fn_render_aba,
        "fin-ap-ar-bilateral-netting": fn_render_net,
        "fin-ap-duty-drawback-99pct-claim": fn_render_drawback,
        "fin-ap-dynamic-discount-yield": fn_render_discount,
        "fin-ap-iban-iso13616-mod97": fn_render_iban,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_chips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        if any(not isinstance(k, str) for k in keys):
            return u.inv(tid, "bad_payload")
        req = ("uetr", "currency", "settlement_cents", "deduction_cents", "nostro_cents")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in keys):
            return u.inv(tid, "unknown_field")
        uetr = u.str_id(d["uetr"], 64)
        if uetr is None:
            return u.inv(tid, "bad_id")
        cur = u.str_id(d["currency"], 3)
        if cur is None or len(cur) != 3 or not cur.isascii() or not cur.isalpha() or cur != cur.upper():
            return u.inv(tid, "bad_currency")
        st = u.int_in(d["settlement_cents"], 0, 10**15)
        de = u.int_in(d["deduction_cents"], 0, 10**15)
        no = u.int_in(d["nostro_cents"], 0, 10**15)
        if st is None or de is None or no is None or de > st:
            return u.inv(tid, "out_of_range")
        exp = st - de
        return {"task_id": tid, "status": "valid", "uetr": uetr, "currency": cur,
                "expected_nostro_cents": exp, "reconciled": no == exp}

    def fn_render_asu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        if any(not isinstance(k, str) for k in keys):
            return u.inv(tid, "bad_payload")
        req = ("par_cents", "coupon_bp", "issue_cost_cents", "eff_bp", "tax_bp",
               "net_income_cents", "basic_shares", "conv_shares")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in keys):
            return u.inv(tid, "unknown_field")
        par = u.int_in(d["par_cents"], 1, 10**15)
        cbp = u.int_in(d["coupon_bp"], 0, 10000)
        iss = u.int_in(d["issue_cost_cents"], 0, 10**15)
        ebp = u.int_in(d["eff_bp"], 0, 20000)
        tbp = u.int_in(d["tax_bp"], 0, 10000)
        ni = u.int_in(d["net_income_cents"], -10**15, 10**15)
        sh = u.int_in(d["basic_shares"], 1, 10**12)
        csh = u.int_in(d["conv_shares"], 0, 10**12)
        if None in (par, cbp, iss, ebp, tbp, ni, sh, csh) or iss >= par:
            return u.inv(tid, "out_of_range")
        c0 = par - iss
        intexp = u.div_he(c0 * ebp, 10000)
        cpn = u.div_he(par * cbp, 10000)
        amort = intexp - cpn
        c1 = c0 + amort
        shield = u.div_he(intexp * tbp, 10000)
        addback = intexp - shield
        beps = u.div_he(ni * 10000, sh)
        if csh > 0:
            ieps = u.div_he((ni + addback) * 10000, sh + csh)
        else:
            ieps = beps
        return {"task_id": tid, "status": "valid", "carrying_end_cents": c1,
                "interest_expense_cents": intexp, "coupon_cents": cpn,
                "amortization_cents": amort, "basic_eps_micros": beps,
                "ifconv_eps_micros": ieps}

    def fn_render_eps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        if any(not isinstance(k, str) for k in keys):
            return u.inv(tid, "bad_payload")
        req = ("net_income_cents", "pref_div_cents", "basic_shares", "option_shares",
               "strike_cents", "avg_price_cents", "conv_shares", "conv_addback_cents")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in keys):
            return u.inv(tid, "unknown_field")
        ni = u.int_in(d["net_income_cents"], 0, 10**15)
        pd = u.int_in(d["pref_div_cents"], 0, 10**15)
        bs = u.int_in(d["basic_shares"], 1, 10**12)
        op = u.int_in(d["option_shares"], 0, 10**12)
        sk = u.int_in(d["strike_cents"], 0, 10**15)
        ap = u.int_in(d["avg_price_cents"], 1, 10**15)
        cs = u.int_in(d["conv_shares"], 0, 10**12)
        ca = u.int_in(d["conv_addback_cents"], 0, 10**15)
        if None in (ni, pd, bs, op, sk, ap, cs, ca) or pd > ni:
            return u.inv(tid, "out_of_range")
        bnum = ni - pd
        beps = u.div_he(bnum * 10000, bs)
        inc = 0
        if op > 0 and ap > sk:
            bought = u.div_he(op * sk, ap)
            inc = op - bought
            if inc < 0:
                inc = 0
        tsh = bs + inc
        teps = u.div_he(bnum * 10000, tsh)
        dil = cs > 0 and ca * tsh < bnum * cs
        if dil:
            fnum = bnum + ca
            fsh = tsh + cs
        else:
            fnum = bnum
            fsh = tsh
        deps = u.div_he(fnum * 10000, fsh)
        return {"task_id": tid, "status": "valid", "basic_eps_micros": beps,
                "tsm_incremental_shares": inc, "converts_dilutive": dil,
                "diluted_shares": fsh, "diluted_eps_micros": deps}

    def fn_render_cutoff(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        if any(not isinstance(k, str) for k in keys):
            return u.inv(tid, "bad_payload")
        req = ("utc_ts", "tz_offset_min", "cutoff_min", "erp_date")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in keys):
            return u.inv(tid, "unknown_field")
        ts = d["utc_ts"]
        if not isinstance(ts, str) or len(ts) != 17 or ts[10] != "T" or ts[13] != ":" or ts[16] != "Z":
            return u.inv(tid, "bad_timestamp")
        for i in (0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15):
            if not ("0" <= ts[i] <= "9"):
                return u.inv(tid, "bad_timestamp")
        ud = u.parse_date(ts[:10])
        if ud is None:
            return u.inv(tid, "bad_timestamp")
        hh, mm = int(ts[11:13]), int(ts[14:16])
        if hh > 23 or mm > 59:
            return u.inv(tid, "bad_timestamp")
        off = u.int_in(d["tz_offset_min"], -840, 840)
        cut = u.int_in(d["cutoff_min"], 0, 1439)
        if off is None or cut is None:
            return u.inv(tid, "out_of_range")
        erp = u.parse_date(d["erp_date"])
        if erp is None:
            return u.inv(tid, "bad_date")
        loc = datetime.datetime(ud.year, ud.month, ud.day, hh, mm) + datetime.timedelta(minutes=off)
        post = loc.date()
        if loc.hour * 60 + loc.minute >= cut:
            post = post + datetime.timedelta(days=1)
        while post.weekday() >= 5:
            post = post + datetime.timedelta(days=1)
        exp = post.isoformat()
        return {"task_id": tid, "status": "valid", "expected_erp_date": exp,
                "reconciled": erp.isoformat() == exp}

    def fn_render_fedwire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        if any(not isinstance(k, str) for k in keys):
            return u.inv(tid, "bad_payload")
        req = ("message", "direction", "gl_cents", "gl_ref")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in keys):
            return u.inv(tid, "unknown_field")
        msg = d["message"]
        if not isinstance(msg, str) or len(msg) == 0 or len(msg) > 200:
            return u.inv(tid, "bad_message")
        tags = {}
        pos = 0
        while True:
            a = msg.find("{", pos)
            if a < 0:
                break
            b = msg.find("}", a + 1)
            if b < 0:
                return u.inv(tid, "bad_message")
            tag = msg[a + 1:b]
            if len(tag) != 4 or not all("0" <= c <= "9" for c in tag) or tag in tags:
                return u.inv(tid, "bad_message")
            c = msg.find("{", b + 1)
            val = msg[b + 1:(c if c >= 0 else len(msg))]
            if not val:
                return u.inv(tid, "bad_message")
            tags[tag] = val
            pos = b + 1
        for t in ("1520", "2000", "3100", "4200"):
            if t not in tags:
                return u.inv(tid, "bad_message")
        ref = tags["1520"]
        amt = tags["2000"]
        if len(ref) > 64 or len(amt) < 4 or len(amt) > 18:
            return u.inv(tid, "bad_message")
        if not amt[:3].isascii() or not amt[:3].isalpha() or amt[:3] != amt[:3].upper():
            return u.inv(tid, "bad_message")
        if not all("0" <= c <= "9" for c in amt[3:]):
            return u.inv(tid, "bad_message")
        amount = int(amt[3:])
        direction = d["direction"]
        if not isinstance(direction, str) or direction not in ("IN", "OUT"):
            return u.inv(tid, "bad_direction")
        gl = u.int_in(d["gl_cents"], 0, 10**15)
        gref = u.str_id(d["gl_ref"], 64)
        if gl is None:
            return u.inv(tid, "out_of_range")
        if gref is None:
            return u.inv(tid, "bad_id")
        return {"task_id": tid, "status": "valid", "imad_omad": ref,
                "currency": amt[:3], "amount_cents": amount, "sender": tags["3100"],
                "receiver": tags["4200"], "direction": direction,
                "matched": amount == gl and ref == gref}

    RENDER_FNS = {
        "fin-gl-chips-pacs008-nostro": fn_render_chips,
        "fin-gl-conv-debt-asu2020-06": fn_render_asu,
        "fin-gl-eps-basic-diluted-tsm": fn_render_eps,
        "fin-gl-fednow-rtp-24x7-cutoff": fn_render_cutoff,
        "fin-gl-fedwire-imad-omad-tie": fn_render_fedwire,
    }
    return RENDER_FNS


def _init_b2():
    def r_arr_pareto(tid, d, u):
        if "customers_csv" in d:
            rows = u.parse_csv(d.get("customers_csv"), ("customer_id", "arr_cents"), 50)
            if rows is None:
                return u.inv(tid, "bad_val")
            pairs = []
            for row in rows:
                cid = u.str_id(row[0], 80)
                amt = u.csv_int(row[1], 0, 10**15)
                if cid is None or amt is None:
                    return u.inv(tid, "bad_val")
                pairs.append((cid, amt))
        elif "customers" in d:
            cust = d.get("customers")
            if type(cust) is not list or not (1 <= len(cust) <= 50):
                return u.inv(tid, "bad_val")
            pairs = []
            for el in cust:
                if type(el) is not dict or set(el.keys()) != {"id", "arr_cents"}:
                    return u.inv(tid, "bad_val")
                cid = u.str_id(el.get("id"), 80)
                amt = u.int_in(el.get("arr_cents"), 0, 10**15)
                if cid is None or amt is None:
                    return u.inv(tid, "bad_val")
                pairs.append((cid, amt))
        else:
            return u.inv(tid, "bad_val")
        seen = set()
        for cid, amt in pairs:
            if cid in seen:
                return u.inv(tid, "dup_id")
            seen.add(cid)
        total = sum(a for _, a in pairs)
        if total <= 0:
            return u.inv(tid, "bad_val")
        ordered = sorted(pairs, key=lambda p: (-p[1], p[0]))
        amts = [a for _, a in ordered]
        n = len(pairs)
        sumsq = sum(a * a for a in amts)
        hhi = u.div_he(10000 * sumsq, total * total)
        tops = {}
        for pct in (1, 5, 10, 20):
            k = (n * pct + 99) // 100
            if k < 1:
                k = 1
            if k > n:
                k = n
            tops[pct] = u.div_he(sum(amts[:k]) * 10000, total)
        band = "high" if hhi > 2500 else ("moderate" if hhi >= 1500 else "low")
        return {
            "task_id": tid,
            "status": "valid",
            "customer_count": n,
            "total_arr_cents": total,
            "hhi": hhi,
            "top_1pct_bp": tops[1],
            "top_5pct_bp": tops[5],
            "top_10pct_bp": tops[10],
            "top_20pct_bp": tops[20],
            "risk_band": band,
        }

    def r_burn_multiple(tid, d, u):
        cc = u.int_in(d.get("cash_change_cents"), -(10**15), 10**15)
        fin = u.int_in(d.get("financing_cents"), 0, 10**15)
        debt = u.int_in(d.get("debt_cents"), 0, 10**15)
        nna = u.int_in(d.get("net_new_arr_cents"), 1, 10**15)
        if cc is None or fin is None or debt is None or nna is None:
            return u.inv(tid, "bad_val")
        op = cc - fin - debt
        burn = 0 if op >= 0 else -op
        mult = u.div_he(burn * 100, nna)
        if mult < 100:
            band = "lt_1x"
        elif mult <= 200:
            band = "bt_1_2"
        elif mult <= 300:
            band = "bt_2_3"
        else:
            band = "gt_3"
        return {
            "task_id": tid,
            "status": "valid",
            "operating_cfo_cents": op,
            "burn_cents": burn,
            "burn_multiple_centi_x": mult,
            "band": band,
        }

    def r_carr_bridge(tid, d, u):
        live = u.int_in(d.get("live_arr_cents"), 0, 10**15)
        backlog = d.get("backlog")
        churn = d.get("churn")
        if live is None or type(backlog) is not list or type(churn) is not list:
            return u.inv(tid, "bad_val")
        if len(backlog) > 50 or len(churn) > 50:
            return u.inv(tid, "bad_val")
        seen = set()
        signed = 0
        for el in backlog:
            if type(el) is not dict or set(el.keys()) != {"id", "acv_cents"}:
                return u.inv(tid, "bad_val")
            cid = u.str_id(el.get("id"), 80)
            amt = u.int_in(el.get("acv_cents"), 0, 10**15)
            if cid is None or amt is None:
                return u.inv(tid, "bad_val")
            if cid in seen:
                return u.inv(tid, "dup_id")
            seen.add(cid)
            signed += amt
        lost = 0
        for el in churn:
            if type(el) is not dict or set(el.keys()) != {"id", "acv_cents"}:
                return u.inv(tid, "bad_val")
            cid = u.str_id(el.get("id"), 80)
            amt = u.int_in(el.get("acv_cents"), 0, 10**15)
            if cid is None or amt is None:
                return u.inv(tid, "bad_val")
            if cid in seen:
                return u.inv(tid, "dup_id")
            seen.add(cid)
            lost += amt
        carr = live + signed - lost
        if carr < 0:
            return u.inv(tid, "bad_val")
        return {
            "task_id": tid,
            "status": "valid",
            "live_arr_cents": live,
            "signed_backlog_cents": signed,
            "churn_notice_cents": lost,
            "carr_cents": carr,
            "lineage_ids": sorted(seen),
        }

    def r_channel_cac(tid, d, u):
        sm = u.int_in(d.get("sm_cents"), 1, 10**15)
        gm = u.int_in(d.get("gm_bp"), 1, 10000)
        channels = d.get("channels")
        if sm is None or gm is None or type(channels) is not list:
            return u.inv(tid, "bad_val")
        if not (1 <= len(channels) <= 50):
            return u.inv(tid, "bad_val")
        seen = set()
        rows = []
        spend_sum = 0
        arr_sum = 0
        cust_sum = 0
        for el in channels:
            if type(el) is not dict:
                return u.inv(tid, "bad_val")
            if set(el.keys()) != {"name", "spend_cents", "arr_cents", "new_custs"}:
                return u.inv(tid, "bad_val")
            name = u.str_id(el.get("name"), 80)
            spend = u.int_in(el.get("spend_cents"), 1, 10**15)
            arr = u.int_in(el.get("arr_cents"), 1, 10**15)
            custs = u.int_in(el.get("new_custs"), 1, 10**15)
            if name is None or spend is None or arr is None or custs is None:
                return u.inv(tid, "bad_val")
            if name in seen:
                return u.inv(tid, "dup_id")
            seen.add(name)
            spend_sum += spend
            arr_sum += arr
            cust_sum += custs
            rows.append(
                {
                    "name": name,
                    "cac_cents": u.div_he(spend, custs),
                    "magic_centi_x": u.div_he(arr * 100, spend),
                    "payback_centi_months": u.div_he(spend * 12000000, arr * gm),
                }
            )
        if spend_sum != sm:
            return u.inv(tid, "bad_sum")
        return {
            "task_id": tid,
            "status": "valid",
            "sm_cents": sm,
            "total_arr_cents": arr_sum,
            "total_cac_cents": u.div_he(sm, cust_sum),
            "total_magic_centi_x": u.div_he(arr_sum * 100, sm),
            "total_payback_centi_months": u.div_he(sm * 12000000, arr_sum * gm),
            "channels": rows,
        }

    def r_cogs_opex_gm(tid, d, u):
        rev = u.int_in(d.get("rev_cents"), 1, 10**15)
        host = u.int_in(d.get("host_cents"), 0, 10**15)
        api = u.int_in(d.get("api_cents"), 0, 10**15)
        support = u.int_in(d.get("support_cents"), 0, 10**15)
        ret = u.int_in(d.get("csm_ret_cents"), 0, 10**15)
        up = u.int_in(d.get("csm_up_cents"), 0, 10**15)
        amort = u.int_in(d.get("amort_cents"), 0, 10**15)
        if None in (rev, host, api, support, ret, up, amort):
            return u.inv(tid, "bad_val")
        cogs = host + api + support + ret + amort
        opex = up
        gp = rev - cogs
        return {
            "task_id": tid,
            "status": "valid",
            "revenue_cents": rev,
            "cogs_cents": cogs,
            "opex_cents": opex,
            "gross_profit_cents": gp,
            "gm_bp": u.div_he(gp * 10000, rev),
        }

    RENDER_FNS = {
        "fin-saas-arr-pareto-hhi-risk": r_arr_pareto,
        "fin-saas-burn-multiple-hype": r_burn_multiple,
        "fin-saas-carr-vs-live-arr-bridge": r_carr_bridge,
        "fin-saas-channel-cac-payback": r_channel_cac,
        "fin-saas-cogs-opex-gross-margin": r_cogs_opex_gm,
    }
    return RENDER_FNS


def _init_b3():
    def render_pillar2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("jurisdiction", "globe_income", "covered_taxes", "payroll", "tangible_assets")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        jur = u.str_id(d["jurisdiction"], 80)
        if jur is None:
            return u.inv(tid, "bad_id")
        gi = u.int_in(d["globe_income"], 1, 10**15)
        cov = u.int_in(d["covered_taxes"], 0, 10**15)
        pay = u.int_in(d["payroll"], 0, 10**15)
        tan = u.int_in(d["tangible_assets"], 0, 10**15)
        if gi is None or cov is None or pay is None or tan is None:
            return u.inv(tid, "bad_int")
        sbie = u.div_he(pay * 500 + tan * 500, 10000)
        excess = gi - sbie if gi > sbie else 0
        etr = u.div_he(cov * 10000, gi)
        top = 0 if etr >= 1500 else u.div_he((1500 - etr) * excess, 10000)
        return {"task_id": tid, "status": "valid", "jurisdiction": jur, "globe_income": gi,
                "covered_taxes": cov, "sbie": sbie, "excess_profit": excess,
                "etr_bps": etr, "top_up_tax": top}

    def render_ptet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("entity_income", "state_rate_bps", "federal_rate_bps", "resident_pct", "salt_cap")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        inc = u.int_in(d["entity_income"], 0, 10**15)
        sr = u.int_in(d["state_rate_bps"], 0, 10000)
        fr = u.int_in(d["federal_rate_bps"], 0, 10000)
        rp = u.int_in(d["resident_pct"], 0, 100)
        cap = u.int_in(d["salt_cap"], 0, 10**15)
        if inc is None or sr is None or fr is None or rp is None or cap is None:
            return u.inv(tid, "bad_int")
        st = u.div_he(inc * sr, 10000)
        allowed = st if st < cap else cap
        fed_i = u.div_he((inc - allowed) * fr, 10000)
        fed_p = u.div_he((inc - st) * fr, 10000)
        ti = st + fed_i
        tp = st + fed_p
        sav = ti - tp
        net = u.div_he(sav * rp, 100)
        return {"task_id": tid, "status": "valid", "state_tax": st, "fed_individual": fed_i,
                "fed_ptet": fed_p, "total_individual": ti, "total_ptet": tp,
                "savings": sav, "net_savings_resident": net}

    def render_scorp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_profit", "salary", "health_ins")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        profit = u.int_in(d["total_profit"], 0, 10**15)
        salary = u.int_in(d["salary"], 0, 10**15)
        health = u.int_in(d["health_ins"], 0, 10**15)
        if profit is None or salary is None or health is None:
            return u.inv(tid, "bad_int")
        if salary > profit:
            return u.inv(tid, "bad_range")
        k1 = profit - salary
        emp = u.div_he(salary * 765, 10000)
        er = emp
        fica = emp + er
        w2 = salary + health
        qbi = u.div_he(k1 * 20, 100)
        return {"task_id": tid, "status": "valid", "k1": k1, "employee_fica": emp,
                "employer_fica": er, "fica_total": fica, "w2_wages": w2, "qbi_deduction": qbi}

    def render_apportion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "state" not in d or d["state"] is None:
            return u.need(tid, ["state"])
        st = u.str_id(d["state"], 80)
        if st is None:
            return u.inv(tid, "bad_id")
        rows = None
        if d.get("factors") is not None:
            raw = d["factors"]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_int")
            rows = []
            for item in raw:
                if isinstance(item, dict):
                    f = item.get("factor")
                    nv = item.get("num")
                    dv = item.get("den")
                elif isinstance(item, (list, tuple)) and len(item) == 3:
                    f, nv, dv = item[0], item[1], item[2]
                else:
                    return u.inv(tid, "bad_int")
                n = u.int_in(nv, 0, 10**15)
                den = u.int_in(dv, 1, 10**15)
                if not isinstance(f, str) or n is None or den is None:
                    return u.inv(tid, "bad_int")
                rows.append((f, n, den))
        elif d.get("factors_csv") is not None:
            raw = d["factors_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("factor", "num", "den"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            rows = []
            for r in parsed:
                if not isinstance(r, list) or len(r) != 3:
                    return u.inv(tid, "bad_csv")
                f = r[0]
                n = u.csv_int(r[1], 0, 10**15)
                den = u.csv_int(r[2], 1, 10**15)
                if not isinstance(f, str) or n is None or den is None:
                    return u.inv(tid, "bad_int")
                rows.append((f, n, den))
        else:
            return u.need(tid, ["factors"])
        vals = {}
        for f, n, den in rows:
            if f not in ("property", "payroll", "sales") or f in vals:
                return u.inv(tid, "bad_int")
            vals[f] = u.div_he(n * 10000, den)
        missing_filters = sorted(x for x in ("property", "payroll", "sales") if x not in vals)
        if missing_filters:
            return u.need(tid, missing_filters)
        three = u.div_he(vals["property"] + vals["payroll"] + vals["sales"], 3)
        return {"task_id": tid, "status": "valid", "state": st,
                "property_bps": vals["property"], "payroll_bps": vals["payroll"],
                "sales_bps": vals["sales"], "ssf_bps": vals["sales"],
                "three_factor_bps": three}

    def render_tp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("revenue", "costs", "comparables")
        miss = sorted(k for k in req if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        rev = u.int_in(d["revenue"], 1, 10**15)
        cost = u.int_in(d["costs"], 0, 10**15)
        if rev is None or cost is None:
            return u.inv(tid, "bad_int")
        comp = d["comparables"]
        if not isinstance(comp, list):
            return u.inv(tid, "bad_int")
        vals = []
        for item in comp:
            val = u.int_in(item, -1000000, 1000000)
            if val is None:
                return u.inv(tid, "bad_int")
            vals.append(val)
        if len(vals) < 3:
            return u.inv(tid, "bad_range")

        def rdiv(num, den):
            if num >= 0:
                return u.div_he(num, den)
            return -u.div_he(-num, den)

        s = sorted(vals)
        n = len(s)
        mid = n // 2
        med = s[mid] if n % 2 else rdiv(s[mid - 1] + s[mid], 2)
        low = s[:mid]
        high = s[mid:] if n % 2 == 0 else s[mid + 1:]
        m1 = len(low)
        q1 = low[m1 // 2] if m1 % 2 else rdiv(low[m1 // 2 - 1] + low[m1 // 2], 2)
        m3 = len(high)
        q3 = high[m3 // 2] if m3 % 2 else rdiv(high[m3 // 2 - 1] + high[m3 // 2], 2)
        ros = rdiv((rev - cost) * 10000, rev)
        outside = ros < q1 or ros > q3
        adj = rdiv((med - ros) * rev, 10000) if outside else 0
        return {"task_id": tid, "status": "valid", "entity_ros_bps": ros, "q1_bps": q1,
                "median_bps": med, "q3_bps": q3, "outside_iqr": outside, "adjustment": adj}

    RENDER_FNS = {
        "fin-tax-pillar2-globe-15pct": render_pillar2,
        "fin-tax-ptet-salt-workaround": render_ptet,
        "fin-tax-scorp-reasonable-salary": render_scorp,
        "fin-tax-state-apportion-ssf-3f": render_apportion,
        "fin-tax-transfer-pricing-iqr": render_tp,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
