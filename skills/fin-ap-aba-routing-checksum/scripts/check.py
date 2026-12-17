#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ap-aba-routing-checksum."""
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
    def fn_check_aba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        nums = []
        if "routing_numbers_csv" in d:
            raw = d.get("routing_numbers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("routing_number",), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 1:
                    return u.inv(tid, "bad_row")
                val = u.csv_int(row[0], 0, 999999999)
                if val is None:
                    return u.inv(tid, "bad_row")
                nums.append(val)
        elif "routing_numbers" in d:
            seq = d.get("routing_numbers")
            if not isinstance(seq, list) or len(seq) > 50:
                return u.inv(tid, "bad_list")
            for item in seq:
                val = u.int_in(item, 0, 999999999)
                if val is None:
                    return u.inv(tid, "bad_row")
                nums.append(val)
        else:
            return u.need(tid, ["routing_numbers"])
        good = 0
        bad = []
        for val in nums:
            txt = f"{val:09d}"
            total = 3 * (int(txt[0]) + int(txt[3]) + int(txt[6])) + 7 * (int(txt[1]) + int(txt[4]) + int(txt[7])) + int(txt[2]) + int(txt[5]) + int(txt[8])
            prefix = int(txt[0:2])
            allowed_prefix = prefix <= 12 or (prefix >= 21 and prefix <= 32) or (prefix >= 61 and prefix <= 72) or prefix == 80
            if total % 10 == 0 and allowed_prefix:
                good += 1
            else:
                bad.append(txt)
        return {"task_id": tid, "status": "valid", "total": len(nums), "passed": good, "failed": bad}

    def fn_check_net(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("counterparty", "ap_cents", "ar_cents") if f not in d]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("counterparty")) is None:
            return u.inv(tid, "bad_counterparty")
        ap_list = d.get("ap_cents")
        ar_list = d.get("ar_cents")
        if not isinstance(ap_list, list) or not isinstance(ar_list, list) or len(ap_list) > 100 or len(ar_list) > 100:
            return u.inv(tid, "bad_ledger")
        sum_ap = 0
        for item in ap_list:
            val = u.int_in(item, 0, 1000000000000000)
            if val is None:
                return u.inv(tid, "bad_amount")
            sum_ap += val
        sum_ar = 0
        for item in ar_list:
            val = u.int_in(item, 0, 1000000000000000)
            if val is None:
                return u.inv(tid, "bad_amount")
            sum_ar += val
        off = sum_ap if sum_ap <= sum_ar else sum_ar
        net = sum_ar - sum_ap
        return {"task_id": tid, "status": "valid", "ap_cents": sum_ap, "ar_cents": sum_ar, "offset_cents": off, "net_cash_cents": net, "cleared_ap_cents": sum_ap, "cleared_ar_cents": sum_ar, "proof": net + sum_ap == sum_ar}

    def fn_check_drawback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("imports", "bom", "exports") if f not in d]
        if miss:
            return u.need(tid, miss)
        imports = d.get("imports")
        bom = d.get("bom")
        exports = d.get("exports")
        if not isinstance(imports, list) or len(imports) > 50:
            return u.inv(tid, "bad_imports")
        if not isinstance(bom, list) or len(bom) > 50:
            return u.inv(tid, "bad_bom")
        if not isinstance(exports, list) or len(exports) > 50:
            return u.inv(tid, "bad_exports")
        imp = []
        for item in imports:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_imports")
            part = u.str_id(item.get("part"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            duty = u.int_in(item.get("duty_cents"), 0, 1000000000000000)
            hmf = u.int_in(item.get("hmf_cents"), 0, 1000000000000000)
            if part is None or qty is None or duty is None or hmf is None:
                return u.inv(tid, "bad_imports")
            imp.append((part, qty, duty, hmf))
        bom_list = []
        for item in bom:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_bom")
            fin = u.str_id(item.get("finished"))
            part = u.str_id(item.get("part"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            if fin is None or part is None or qty is None:
                return u.inv(tid, "bad_bom")
            bom_list.append((fin, part, qty))
        exp = []
        for item in exports:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_exports")
            fin = u.str_id(item.get("finished"))
            qty = u.int_in(item.get("qty"), 1, 1000000000)
            if fin is None or qty is None:
                return u.inv(tid, "bad_exports")
            exp.append((fin, qty))
        sold = {}
        for fin, qty in exp:
            sold[fin] = sold.get(fin, 0) + qty
        demand = {}
        for fin, part, qty in bom_list:
            if fin in sold:
                demand[part] = demand.get(part, 0) + qty * sold[fin]
        left = dict(demand)
        total_qty = total_duty = total_claim = total_hmf = 0
        for part, qty, duty, hmf in imp:
            avail = left.get(part, 0)
            take = qty if qty < avail else avail
            if take < 0:
                take = 0
            left[part] = avail - take
            total_qty += take
            duty_part = u.div_he(duty * take, qty)
            total_duty += duty_part
            total_claim += u.div_he(duty_part * 99, 100)
            total_hmf += hmf
        return {"task_id": tid, "status": "valid", "eligible_qty": total_qty, "eligible_duty_cents": total_duty, "claim_cents": total_claim, "hmf_excluded_cents": total_hmf}

    def fn_check_discount(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("hurdle_bps", "quotes") if f not in d]
        if miss:
            return u.need(tid, miss)
        hurdle = u.int_in(d.get("hurdle_bps"), 0, 100000)
        if hurdle is None:
            return u.inv(tid, "bad_hurdle")
        quotes = d.get("quotes")
        if not isinstance(quotes, list) or len(quotes) > 50:
            return u.inv(tid, "bad_quotes")
        table = []
        sum_dc = 0
        capture_count = 0
        for idx, item in enumerate(quotes):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_quote")
            amount = u.int_in(item.get("amount_cents"), 1, 1000000000000000)
            bps = u.int_in(item.get("discount_bps"), 0, 5000)
            dday = u.int_in(item.get("discount_day"), 1, 365)
            nday = u.int_in(item.get("net_day"), 1, 365)
            pday = u.int_in(item.get("pay_day"), 0, 365)
            if amount is None or bps is None or dday is None or nday is None or pday is None:
                return u.inv(tid, "bad_quote")
            if pday > dday or dday >= nday:
                return u.inv(tid, "bad_terms")
            disc = u.div_he(amount * bps * pday, 10000 * dday)
            if disc >= amount:
                return u.inv(tid, "bad_terms")
            net = amount - disc
            apr = u.div_he(disc * 10000 * 365, net * (nday - pday))
            hit = apr >= hurdle
            if hit:
                capture_count += 1
            sum_dc += disc
            table.append({"index": idx, "pay_day": pday, "discount_cents": disc, "net_cents": net, "apr_bps": apr, "capture": hit})
        table.sort(key=lambda r: (-r["apr_bps"], r["index"]))
        return {"task_id": tid, "status": "valid", "hurdle_bps": hurdle, "candidates": table, "total_discount_cents": sum_dc, "capture_count": capture_count}

    def fn_check_iban(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "ibans" not in d:
            return u.need(tid, ["ibans"])
        ibans = d.get("ibans")
        if not isinstance(ibans, list) or len(ibans) > 50:
            return u.inv(tid, "bad_ibans")
        lens = {"AT":20,"BE":16,"BG":22,"CH":21,"CY":28,"CZ":24,"DE":22,"DK":18,"EE":20,"ES":24,"FI":18,"FR":27,"GB":22,"GR":27,"HR":21,"HU":28,"IE":22,"IS":26,"IT":27,"LI":21,"LT":20,"LU":20,"LV":21,"MC":27,"MT":31,"NL":18,"NO":15,"PL":28,"PT":25,"RO":24,"SE":24,"SI":19,"SK":24,"SM":27,"TR":26,"AE":23,"AL":28,"AZ":28,"BA":20,"BH":22,"BR":29,"CR":22,"DO":28,"GE":22,"IL":23,"JO":30,"KW":30,"KZ":20,"LB":28,"MA":28,"MD":24,"ME":22,"MK":19,"MU":30,"PK":24,"QA":29,"RS":22,"SA":24,"TN":24,"UA":29,"VA":22}
        good = 0
        bad = []
        for idx, v in enumerate(ibans):
            if not isinstance(v, str):
                return u.inv(tid, "bad_iban")
            code = v.replace(" ", "").upper()
            valid = len(code) >= 4 and lens.get(code[0:2]) == len(code)
            if valid:
                for ch in code:
                    if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                        valid = False
                        break
            if valid:
                moved = code[4:] + code[0:4]
                rem = 0
                for ch in moved:
                    if "0" <= ch <= "9":
                        rem = (rem * 10 + ord(ch) - 48) % 97
                    else:
                        rem = (rem * 100 + ord(ch) - 55) % 97
                valid = rem == 1
            if valid:
                good += 1
            else:
                bad.append(idx)
        return {"task_id": tid, "status": "valid", "total": len(ibans), "passed": good, "failed": bad}

    CHECK_FNS = {
        "fin-ap-aba-routing-checksum": fn_check_aba,
        "fin-ap-ar-bilateral-netting": fn_check_net,
        "fin-ap-duty-drawback-99pct-claim": fn_check_drawback,
        "fin-ap-dynamic-discount-yield": fn_check_discount,
        "fin-ap-iban-iso13616-mod97": fn_check_iban,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_chips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        names = ("uetr", "currency", "settlement_cents", "deduction_cents", "nostro_cents")
        missing = [x for x in names if x not in d]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if k not in names:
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
        expected = st - de
        return {"task_id": tid, "status": "valid", "uetr": uetr, "currency": cur,
                "expected_nostro_cents": expected, "reconciled": no == expected}

    def fn_check_asu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        fields = ("par_cents", "coupon_bp", "issue_cost_cents", "eff_bp", "tax_bp",
                  "net_income_cents", "basic_shares", "conv_shares")
        missing = [x for x in fields if x not in d]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if k not in fields:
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
        carrying = par - iss
        interest = u.div_he(carrying * ebp, 10000)
        coupon = u.div_he(par * cbp, 10000)
        amort = interest - coupon
        end = carrying + amort
        after_tax = interest - u.div_he(interest * tbp, 10000)
        basic_eps = u.div_he(ni * 10000, sh)
        if csh == 0:
            conv_eps = basic_eps
        else:
            conv_eps = u.div_he((ni + after_tax) * 10000, sh + csh)
        return {"task_id": tid, "status": "valid", "carrying_end_cents": end,
                "interest_expense_cents": interest, "coupon_cents": coupon,
                "amortization_cents": amort, "basic_eps_micros": basic_eps,
                "ifconv_eps_micros": conv_eps}

    def fn_check_eps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        names = ("net_income_cents", "pref_div_cents", "basic_shares", "option_shares",
                 "strike_cents", "avg_price_cents", "conv_shares", "conv_addback_cents")
        missing = [x for x in names if x not in d]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if k not in names:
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
        num = ni - pd
        basic = u.div_he(num * 10000, bs)
        extra = 0
        if op and ap > sk:
            extra = op - u.div_he(op * sk, ap)
            if extra < 0:
                extra = 0
        tshares = bs + extra
        dil = False
        if cs > 0 and ca * tshares < num * cs:
            dil = True
        if dil:
            final_num, final_shares = num + ca, tshares + cs
        else:
            final_num, final_shares = num, tshares
        return {"task_id": tid, "status": "valid", "basic_eps_micros": basic,
                "tsm_incremental_shares": extra, "converts_dilutive": dil,
                "diluted_shares": final_shares,
                "diluted_eps_micros": u.div_he(final_num * 10000, final_shares)}

    def fn_check_cutoff(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        names = ("utc_ts", "tz_offset_min", "cutoff_min", "erp_date")
        missing = [x for x in names if x not in d]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if k not in names:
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
        local = datetime.datetime(ud.year, ud.month, ud.day, hh, mm) + datetime.timedelta(minutes=off)
        posting = local.date()
        if local.hour * 60 + local.minute >= cut:
            posting = posting + datetime.timedelta(days=1)
        while posting.weekday() >= 5:
            posting = posting + datetime.timedelta(days=1)
        expected = posting.isoformat()
        return {"task_id": tid, "status": "valid", "expected_erp_date": expected,
                "reconciled": erp.isoformat() == expected}

    def fn_check_fedwire(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = list(d.keys())
        for k in keys:
            if not isinstance(k, str):
                return u.inv(tid, "bad_payload")
        names = ("message", "direction", "gl_cents", "gl_ref")
        missing = [x for x in names if x not in d]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if k not in names:
                return u.inv(tid, "unknown_field")
        msg = d["message"]
        if not isinstance(msg, str) or len(msg) == 0 or len(msg) > 200:
            return u.inv(tid, "bad_message")
        found = {}
        start = 0
        while True:
            op = msg.find("{", start)
            if op < 0:
                break
            cl = msg.find("}", op + 1)
            if cl < 0:
                return u.inv(tid, "bad_message")
            k = msg[op + 1:cl]
            if len(k) != 4 or not all("0" <= c <= "9" for c in k) or k in found:
                return u.inv(tid, "bad_message")
            nxt = msg.find("{", cl + 1)
            v = msg[cl + 1:(nxt if nxt >= 0 else len(msg))]
            if not v:
                return u.inv(tid, "bad_message")
            found[k] = v
            start = cl + 1
        for t in ("1520", "2000", "3100", "4200"):
            if t not in found:
                return u.inv(tid, "bad_message")
        ref = found["1520"]
        raw = found["2000"]
        if len(ref) > 64 or len(raw) < 4 or len(raw) > 18:
            return u.inv(tid, "bad_message")
        cur = raw[:3]
        if not cur.isascii() or not cur.isalpha() or cur != cur.upper():
            return u.inv(tid, "bad_message")
        digits = raw[3:]
        if not all("0" <= c <= "9" for c in digits):
            return u.inv(tid, "bad_message")
        amount = int(digits)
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
                "currency": cur, "amount_cents": amount, "sender": found["3100"],
                "receiver": found["4200"], "direction": direction,
                "matched": amount == gl and ref == gref}

    CHECK_FNS = {
        "fin-gl-chips-pacs008-nostro": fn_check_chips,
        "fin-gl-conv-debt-asu2020-06": fn_check_asu,
        "fin-gl-eps-basic-diluted-tsm": fn_check_eps,
        "fin-gl-fednow-rtp-24x7-cutoff": fn_check_cutoff,
        "fin-gl-fedwire-imad-omad-tie": fn_check_fedwire,
    }
    return CHECK_FNS


def _init_b2():
    def c_arr_pareto(tid, d, u):
        pairs = []
        if "customers_csv" in d:
            table = u.parse_csv(d.get("customers_csv"), ("customer_id", "arr_cents"), 50)
            if table is None:
                return u.inv(tid, "bad_val")
            for row in table:
                ident = u.str_id(row[0], 80)
                value = u.csv_int(row[1], 0, 10**15)
                if ident is None or value is None:
                    return u.inv(tid, "bad_val")
                pairs.append((ident, value))
        elif "customers" in d:
            items = d.get("customers")
            if type(items) is not list or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "bad_val")
            for item in items:
                if type(item) is not dict or set(item.keys()) != {"id", "arr_cents"}:
                    return u.inv(tid, "bad_val")
                ident = u.str_id(item.get("id"), 80)
                value = u.int_in(item.get("arr_cents"), 0, 10**15)
                if ident is None or value is None:
                    return u.inv(tid, "bad_val")
                pairs.append((ident, value))
        else:
            return u.inv(tid, "bad_val")
        ids = set()
        for ident, value in pairs:
            if ident in ids:
                return u.inv(tid, "dup_id")
            ids.add(ident)
        total = sum(value for _, value in pairs)
        if total <= 0:
            return u.inv(tid, "bad_val")
        ranked = sorted(pairs, key=lambda p: (-p[1], p[0]))
        amounts = [value for _, value in ranked]
        head = {}
        for pct in (1, 5, 10, 20):
            take = (len(amounts) * pct + 99) // 100
            take = max(1, min(len(amounts), take))
            head[pct] = u.div_he(sum(amounts[:take]) * 10000, total)
        hhi = u.div_he(10000 * sum(v * v for v in amounts), total * total)
        band = "high" if hhi > 2500 else ("moderate" if hhi >= 1500 else "low")
        return {
            "task_id": tid,
            "status": "valid",
            "customer_count": len(amounts),
            "total_arr_cents": total,
            "hhi": hhi,
            "top_1pct_bp": head[1],
            "top_5pct_bp": head[5],
            "top_10pct_bp": head[10],
            "top_20pct_bp": head[20],
            "risk_band": band,
        }

    def c_burn_multiple(tid, d, u):
        change = u.int_in(d.get("cash_change_cents"), -(10**15), 10**15)
        financing = u.int_in(d.get("financing_cents"), 0, 10**15)
        borrowing = u.int_in(d.get("debt_cents"), 0, 10**15)
        new_arr = u.int_in(d.get("net_new_arr_cents"), 1, 10**15)
        if change is None or financing is None or borrowing is None or new_arr is None:
            return u.inv(tid, "bad_val")
        operating = change - financing - borrowing
        burn = -operating if operating < 0 else 0
        multiple = u.div_he(burn * 100, new_arr)
        if multiple < 100:
            band = "lt_1x"
        elif multiple <= 200:
            band = "bt_1_2"
        elif multiple <= 300:
            band = "bt_2_3"
        else:
            band = "gt_3"
        return {
            "task_id": tid,
            "status": "valid",
            "operating_cfo_cents": operating,
            "burn_cents": burn,
            "burn_multiple_centi_x": multiple,
            "band": band,
        }

    def c_carr_bridge(tid, d, u):
        live = u.int_in(d.get("live_arr_cents"), 0, 10**15)
        bl = d.get("backlog")
        ch = d.get("churn")
        if type(bl) is not list or type(ch) is not list or live is None:
            return u.inv(tid, "bad_val")
        if len(bl) > 50 or len(ch) > 50:
            return u.inv(tid, "bad_val")
        ids = set()
        signed = 0
        for entry in bl:
            if type(entry) is not dict or set(entry.keys()) != {"id", "acv_cents"}:
                return u.inv(tid, "bad_val")
            key = u.str_id(entry.get("id"), 80)
            val = u.int_in(entry.get("acv_cents"), 0, 10**15)
            if key is None or val is None:
                return u.inv(tid, "bad_val")
            if key in ids:
                return u.inv(tid, "dup_id")
            ids.add(key)
            signed += val
        lost = 0
        for entry in ch:
            if type(entry) is not dict or set(entry.keys()) != {"id", "acv_cents"}:
                return u.inv(tid, "bad_val")
            key = u.str_id(entry.get("id"), 80)
            val = u.int_in(entry.get("acv_cents"), 0, 10**15)
            if key is None or val is None:
                return u.inv(tid, "bad_val")
            if key in ids:
                return u.inv(tid, "dup_id")
            ids.add(key)
            lost += val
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
            "lineage_ids": sorted(ids),
        }

    def c_channel_cac(tid, d, u):
        sm = u.int_in(d.get("sm_cents"), 1, 10**15)
        gm = u.int_in(d.get("gm_bp"), 1, 10000)
        chans = d.get("channels")
        if type(chans) is not list or sm is None or gm is None:
            return u.inv(tid, "bad_val")
        if len(chans) < 1 or len(chans) > 50:
            return u.inv(tid, "bad_val")
        names = set()
        output = []
        total_spend = 0
        total_arr = 0
        total_cust = 0
        for item in chans:
            if type(item) is not dict:
                return u.inv(tid, "bad_val")
            if set(item.keys()) != {"name", "spend_cents", "arr_cents", "new_custs"}:
                return u.inv(tid, "bad_val")
            label = u.str_id(item.get("name"), 80)
            spend = u.int_in(item.get("spend_cents"), 1, 10**15)
            arr = u.int_in(item.get("arr_cents"), 1, 10**15)
            cust = u.int_in(item.get("new_custs"), 1, 10**15)
            if label is None or spend is None or arr is None or cust is None:
                return u.inv(tid, "bad_val")
            if label in names:
                return u.inv(tid, "dup_id")
            names.add(label)
            total_spend += spend
            total_arr += arr
            total_cust += cust
            output.append(
                {
                    "name": label,
                    "cac_cents": u.div_he(spend, cust),
                    "magic_centi_x": u.div_he(arr * 100, spend),
                    "payback_centi_months": u.div_he(spend * 12000000, arr * gm),
                }
            )
        if total_spend != sm:
            return u.inv(tid, "bad_sum")
        return {
            "task_id": tid,
            "status": "valid",
            "sm_cents": sm,
            "total_arr_cents": total_arr,
            "total_cac_cents": u.div_he(sm, total_cust),
            "total_magic_centi_x": u.div_he(total_arr * 100, sm),
            "total_payback_centi_months": u.div_he(sm * 12000000, total_arr * gm),
            "channels": output,
        }

    def c_cogs_opex_gm(tid, d, u):
        rev = u.int_in(d.get("rev_cents"), 1, 10**15)
        host = u.int_in(d.get("host_cents"), 0, 10**15)
        api = u.int_in(d.get("api_cents"), 0, 10**15)
        support = u.int_in(d.get("support_cents"), 0, 10**15)
        ret = u.int_in(d.get("csm_ret_cents"), 0, 10**15)
        up = u.int_in(d.get("csm_up_cents"), 0, 10**15)
        amort = u.int_in(d.get("amort_cents"), 0, 10**15)
        for value in (rev, host, api, support, ret, up, amort):
            if value is None:
                return u.inv(tid, "bad_val")
        cogs = host + api + support + ret + amort
        gp = rev - cogs
        return {
            "task_id": tid,
            "status": "valid",
            "revenue_cents": rev,
            "cogs_cents": cogs,
            "opex_cents": up,
            "gross_profit_cents": gp,
            "gm_bp": u.div_he(gp * 10000, rev),
        }

    CHECK_FNS = {
        "fin-saas-arr-pareto-hhi-risk": c_arr_pareto,
        "fin-saas-burn-multiple-hype": c_burn_multiple,
        "fin-saas-carr-vs-live-arr-bridge": c_carr_bridge,
        "fin-saas-channel-cac-payback": c_channel_cac,
        "fin-saas-cogs-opex-gross-margin": c_cogs_opex_gm,
    }
    return CHECK_FNS


def _init_b3():
    def check_pillar2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("jurisdiction", "globe_income", "covered_taxes", "payroll", "tangible_assets")
        missing = sorted(k for k in keys if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        jurisdiction = u.str_id(d["jurisdiction"], 80)
        if jurisdiction is None:
            return u.inv(tid, "bad_id")
        income = u.int_in(d["globe_income"], 1, 10**15)
        taxes = u.int_in(d["covered_taxes"], 0, 10**15)
        payroll = u.int_in(d["payroll"], 0, 10**15)
        assets = u.int_in(d["tangible_assets"], 0, 10**15)
        if income is None or taxes is None or payroll is None or assets is None:
            return u.inv(tid, "bad_int")
        sbie = u.div_he(payroll * 500 + assets * 500, 10000)
        prof = income - sbie
        if prof < 0:
            prof = 0
        etr = u.div_he(taxes * 10000, income)
        top = 0
        if etr < 1500:
            top = u.div_he((1500 - etr) * prof, 10000)
        return {"task_id": tid, "status": "valid", "jurisdiction": jurisdiction, "globe_income": income,
                "covered_taxes": taxes, "sbie": sbie, "excess_profit": prof,
                "etr_bps": etr, "top_up_tax": top}

    def check_ptet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("entity_income", "state_rate_bps", "federal_rate_bps", "resident_pct", "salt_cap")
        missing = sorted(k for k in keys if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        income = u.int_in(d["entity_income"], 0, 10**15)
        state_rate = u.int_in(d["state_rate_bps"], 0, 10000)
        fed_rate = u.int_in(d["federal_rate_bps"], 0, 10000)
        resident = u.int_in(d["resident_pct"], 0, 100)
        salt_cap = u.int_in(d["salt_cap"], 0, 10**15)
        if income is None or state_rate is None or fed_rate is None or resident is None or salt_cap is None:
            return u.inv(tid, "bad_int")
        state_tax = u.div_he(income * state_rate, 10000)
        capped = min(state_tax, salt_cap)
        fed_ind = u.div_he((income - capped) * fed_rate, 10000)
        fed_ptet = u.div_he((income - state_tax) * fed_rate, 10000)
        total_ind = state_tax + fed_ind
        total_ptet = state_tax + fed_ptet
        savings = total_ind - total_ptet
        net_savings = u.div_he(savings * resident, 100)
        return {"task_id": tid, "status": "valid", "state_tax": state_tax, "fed_individual": fed_ind,
                "fed_ptet": fed_ptet, "total_individual": total_ind, "total_ptet": total_ptet,
                "savings": savings, "net_savings_resident": net_savings}

    def check_scorp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("total_profit", "salary", "health_ins")
        missing = sorted(k for k in keys if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d["total_profit"], 0, 10**15)
        wage = u.int_in(d["salary"], 0, 10**15)
        health = u.int_in(d["health_ins"], 0, 10**15)
        if total is None or wage is None or health is None:
            return u.inv(tid, "bad_int")
        if wage > total:
            return u.inv(tid, "bad_range")
        k1 = total - wage
        employee = u.div_he(wage * 765, 10000)
        employer = employee
        w2 = wage + health
        qbi = u.div_he(k1 * 20, 100)
        return {"task_id": tid, "status": "valid", "k1": k1, "employee_fica": employee,
                "employer_fica": employer, "fica_total": employee + employer,
                "w2_wages": w2, "qbi_deduction": qbi}

    def check_apportion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "state" not in d or d["state"] is None:
            return u.need(tid, ["state"])
        state = u.str_id(d["state"], 80)
        if state is None:
            return u.inv(tid, "bad_id")
        pairs = []
        if d.get("factors") is not None:
            raw = d["factors"]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_int")
            for obj in raw:
                if isinstance(obj, dict):
                    name = obj.get("factor")
                    a = obj.get("num")
                    b = obj.get("den")
                elif isinstance(obj, (list, tuple)) and len(obj) == 3:
                    name, a, b = obj[0], obj[1], obj[2]
                else:
                    return u.inv(tid, "bad_int")
                na = u.int_in(a, 0, 10**15)
                nb = u.int_in(b, 1, 10**15)
                if not isinstance(name, str) or na is None or nb is None:
                    return u.inv(tid, "bad_int")
                pairs.append((name, na, nb))
        elif d.get("factors_csv") is not None:
            raw = d["factors_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            csv_rows = u.parse_csv(raw, ("factor", "num", "den"), max_rows=50)
            if csv_rows is None:
                return u.inv(tid, "bad_csv")
            for row in csv_rows:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                name = row[0]
                na = u.csv_int(row[1], 0, 10**15)
                nb = u.csv_int(row[2], 1, 10**15)
                if not isinstance(name, str) or na is None or nb is None:
                    return u.inv(tid, "bad_int")
                pairs.append((name, na, nb))
        else:
            return u.need(tid, ["factors"])
        out = {}
        for name, na, nb in pairs:
            if name not in ("property", "payroll", "sales") or name in out:
                return u.inv(tid, "bad_int")
            out[name] = u.div_he(na * 10000, nb)
        miss = sorted(x for x in ("property", "payroll", "sales") if x not in out)
        if miss:
            return u.need(tid, miss)
        avg = u.div_he(out["property"] + out["payroll"] + out["sales"], 3)
        return {"task_id": tid, "status": "valid", "state": state,
                "property_bps": out["property"], "payroll_bps": out["payroll"],
                "sales_bps": out["sales"], "ssf_bps": out["sales"],
                "three_factor_bps": avg}

    def check_tp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("revenue", "costs", "comparables")
        missing = sorted(k for k in keys if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        revenue = u.int_in(d["revenue"], 1, 10**15)
        costs = u.int_in(d["costs"], 0, 10**15)
        if revenue is None or costs is None:
            return u.inv(tid, "bad_int")
        comparables = d["comparables"]
        if not isinstance(comparables, list):
            return u.inv(tid, "bad_int")
        cleaned = []
        for x in comparables:
            iv = u.int_in(x, -1000000, 1000000)
            if iv is None:
                return u.inv(tid, "bad_int")
            cleaned.append(iv)
        if len(cleaned) < 3:
            return u.inv(tid, "bad_range")

        def hd(num, den):
            return u.div_he(num, den) if num >= 0 else -u.div_he(-num, den)

        arr = sorted(cleaned)
        cnt = len(arr)
        half = cnt // 2
        med = arr[half] if cnt % 2 == 1 else hd(arr[half - 1] + arr[half], 2)
        low_arr = arr[:half]
        high_arr = arr[half:] if cnt % 2 == 0 else arr[half + 1:]
        lc = len(low_arr)
        q1 = low_arr[lc // 2] if lc % 2 == 1 else hd(low_arr[lc // 2 - 1] + low_arr[lc // 2], 2)
        hc = len(high_arr)
        q3 = high_arr[hc // 2] if hc % 2 == 1 else hd(high_arr[hc // 2 - 1] + high_arr[hc // 2], 2)
        entity_ros = hd((revenue - costs) * 10000, revenue)
        outside = entity_ros < q1 or entity_ros > q3
        adjustment = hd((med - entity_ros) * revenue, 10000) if outside else 0
        return {"task_id": tid, "status": "valid", "entity_ros_bps": entity_ros, "q1_bps": q1,
                "median_bps": med, "q3_bps": q3, "outside_iqr": outside, "adjustment": adjustment}

    CHECK_FNS = {
        "fin-tax-pillar2-globe-15pct": check_pillar2,
        "fin-tax-ptet-salt-workaround": check_ptet,
        "fin-tax-scorp-reasonable-salary": check_scorp,
        "fin-tax-state-apportion-ssf-3f": check_apportion,
        "fin-tax-transfer-pricing-iqr": check_tp,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
    return []

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
