#!/usr/bin/env python3
"""Clean-room independent verifier for leg-state-insurance-rate-serff."""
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
  "leg-state-insurance-rate-serff": "leg-state-insurance-rate-serff",
  "leg-state-licensing-complaint": "leg-state-licensing-complaint",
  "leg-state-lobby-exp-itemization": "leg-state-lobby-exp-itemization",
  "leg-state-prevailing-certified-csv": "leg-state-prevailing-certified-csv",
  "leg-state-public-bid-tab-audit": "leg-state-public-bid-tab-audit",
  "leg-usda-organic-lot-mass-bal": "leg-usda-organic-lot-mass-bal",
  "leg-usda-snap-wic-compliance": "leg-usda-snap-wic-compliance",
  "leg-usps-certified-service-proof": "leg-usps-certified-service-proof",
  "leg-uspto-assignment-epas-lint": "leg-uspto-assignment-epas-lint",
  "leg-uspto-claim-fee-calc": "leg-uspto-claim-fee-calc",
  "leg-uspto-design-locarno-class": "leg-uspto-design-locarno-class",
  "leg-uspto-ex-parte-appeal-ics": "leg-uspto-ex-parte-appeal-ics",
  "leg-uspto-ids-197-fee-tier": "leg-uspto-ids-197-fee-tier",
  "leg-uspto-inventor-oath-assign": "leg-uspto-inventor-oath-assign",
  "leg-uspto-maint-35-75-115-calc": "leg-uspto-maint-35-75-115-calc",
  "leg-uspto-micro-small-entity": "leg-uspto-micro-small-entity",
  "leg-uspto-oa-3mo-6mo-clock": "leg-uspto-oa-3mo-6mo-clock",
  "leg-uspto-pta-abc-delay-calc": "leg-uspto-pta-abc-delay-calc",
  "leg-uspto-pte-156-cap-calc": "leg-uspto-pte-156-cap-calc",
  "leg-uspto-reissue-2yr-broaden": "leg-uspto-reissue-2yr-broaden"
}
REQ_FIELDS = {
  "leg-state-insurance-rate-serff": [
    "state_approval",
    "filing_date",
    "effective_date"
  ],
  "leg-state-licensing-complaint": [
    "docket"
  ],
  "leg-state-lobby-exp-itemization": [
    "lobbyist_id",
    "period"
  ],
  "leg-state-prevailing-certified-csv": [
    "week_start"
  ],
  "leg-state-public-bid-tab-audit": [
    "project_id"
  ],
  "leg-usda-organic-lot-mass-bal": [
    "lot_id",
    "as_of"
  ],
  "leg-usda-snap-wic-compliance": [
    "agency_id"
  ],
  "leg-usps-certified-service-proof": [
    "track_id",
    "mail_date",
    "response_days"
  ],
  "leg-uspto-assignment-epas-lint": [
    "assignor",
    "assignee",
    "execution_date",
    "app_number"
  ],
  "leg-uspto-claim-fee-calc": [
    "total_claims",
    "independent_claims",
    "multiple_dependent",
    "entity_status"
  ],
  "leg-uspto-design-locarno-class": [
    "locarno",
    "designations",
    "reproductions",
    "pages"
  ],
  "leg-uspto-ex-parte-appeal-ics": [
    "noa_date",
    "answer_date",
    "decision_date"
  ],
  "leg-uspto-ids-197-fee-tier": [
    "citations",
    "filing_date",
    "ids_date",
    "noa_date"
  ],
  "leg-uspto-inventor-oath-assign": [
    "assignee"
  ],
  "leg-uspto-maint-35-75-115-calc": [
    "patents"
  ],
  "leg-uspto-micro-small-entity": [
    "employees",
    "prior_apps",
    "gross_income",
    "median_income",
    "large_entity_obligation"
  ],
  "leg-uspto-oa-3mo-6mo-clock": [
    "notices"
  ],
  "leg-uspto-pta-abc-delay-calc": [
    "events"
  ],
  "leg-uspto-pte-156-cap-calc": [
    "ind_date",
    "nda_submit_date",
    "nda_approval_date",
    "issue_date",
    "lack_diligence_days"
  ],
  "leg-uspto-reissue-2yr-broaden": [
    "original_grant_date",
    "reissue_filing_date",
    "original_claim_elements",
    "reissue_claim_elements"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-state-insurance-rate-serff": [
    "effective_date",
    "filing_date",
    "state_approval",
    "territories",
    "territories_csv"
  ],
  "leg-state-licensing-complaint": [
    "docket"
  ],
  "leg-state-lobby-exp-itemization": [
    "disbursements",
    "disbursements_csv",
    "lobbyist_id",
    "period",
    "threshold_cents"
  ],
  "leg-state-prevailing-certified-csv": [
    "payroll",
    "payroll_csv",
    "week_start"
  ],
  "leg-state-public-bid-tab-audit": [
    "bid_rows",
    "bid_rows_csv",
    "project_id"
  ],
  "leg-usda-organic-lot-mass-bal": [
    "as_of",
    "entries",
    "entries_csv",
    "loss_lbs",
    "lot_id"
  ],
  "leg-usda-snap-wic-compliance": [
    "agency_id",
    "cases",
    "cases_csv"
  ],
  "leg-usps-certified-service-proof": [
    "delivered_date",
    "electronic_date",
    "green_card_date",
    "mail_date",
    "response_days",
    "track_id"
  ],
  "leg-uspto-assignment-epas-lint": [
    "app_number",
    "assignee",
    "assignor",
    "cover_assignee",
    "cover_assignor",
    "cover_date",
    "execution_date",
    "reel_frame"
  ],
  "leg-uspto-claim-fee-calc": [
    "entity_status",
    "independent_claims",
    "multiple_dependent",
    "total_claims"
  ],
  "leg-uspto-design-locarno-class": [
    "designations",
    "locarno",
    "pages",
    "reproductions"
  ],
  "leg-uspto-ex-parte-appeal-ics": [
    "answer_date",
    "decision_date",
    "noa_date"
  ],
  "leg-uspto-ids-197-fee-tier": [
    "citations",
    "filing_date",
    "ids_date",
    "noa_date"
  ],
  "leg-uspto-inventor-oath-assign": [
    "assignee",
    "inventors",
    "inventors_csv"
  ],
  "leg-uspto-maint-35-75-115-calc": [
    "patents",
    "patents_csv"
  ],
  "leg-uspto-micro-small-entity": [
    "employees",
    "gross_income",
    "large_entity_obligation",
    "median_income",
    "prior_apps"
  ],
  "leg-uspto-oa-3mo-6mo-clock": [
    "notices",
    "notices_csv"
  ],
  "leg-uspto-pta-abc-delay-calc": [
    "events",
    "events_csv"
  ],
  "leg-uspto-pte-156-cap-calc": [
    "ind_date",
    "issue_date",
    "lack_diligence_days",
    "nda_approval_date",
    "nda_submit_date"
  ],
  "leg-uspto-reissue-2yr-broaden": [
    "original_claim_elements",
    "original_grant_date",
    "reissue_claim_elements",
    "reissue_filing_date"
  ]
}.items()}
CSV_MODES = {
  "leg-state-insurance-rate-serff": [
    "territories",
    "territories_csv"
  ],
  "leg-state-lobby-exp-itemization": [
    "disbursements",
    "disbursements_csv"
  ],
  "leg-state-prevailing-certified-csv": [
    "payroll",
    "payroll_csv"
  ],
  "leg-state-public-bid-tab-audit": [
    "bid_rows",
    "bid_rows_csv"
  ],
  "leg-usda-organic-lot-mass-bal": [
    "entries",
    "entries_csv"
  ],
  "leg-usda-snap-wic-compliance": [
    "cases",
    "cases_csv"
  ],
  "leg-uspto-inventor-oath-assign": [
    "inventors",
    "inventors_csv"
  ],
  "leg-uspto-maint-35-75-115-calc": [
    "patents",
    "patents_csv"
  ],
  "leg-uspto-oa-3mo-6mo-clock": [
    "notices",
    "notices_csv"
  ],
  "leg-uspto-pta-abc-delay-calc": [
    "events",
    "events_csv"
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
    def fn_check_serff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("state_approval", "filing_date", "effective_date"):
            v = d.get(k)
            if k not in d or v is None or v == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        if d.get("territories") is None and d.get("territories_csv") is None:
            return u.need(tid, ["territories"])
        mode = d.get("state_approval")
        if not isinstance(mode, str) or mode not in ("file_and_use", "prior_approval"):
            return u.inv(tid, "bad_approval")
        filing, eff = u.parse_date(d.get("filing_date")), u.parse_date(d.get("effective_date"))
        if filing is None or eff is None:
            return u.inv(tid, "bad_date")
        days = (eff - filing).days
        if days < 0:
            return u.inv(tid, "effective_before_filing")
        data = []
        json_src = d.get("territories")
        if json_src is not None:
            if not isinstance(json_src, list) or len(json_src) == 0:
                return u.inv(tid, "bad_rows")
            for row in json_src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_rows")
                name = row.get("territory")
                prem = u.int_in(row.get("premium_bp"), 1, 10**9)
                rate = u.int_in(row.get("rate_bp"), -10**6, 10**6)
                if not isinstance(name, str) or len(name) == 0 or len(name) > 40 or prem is None or rate is None:
                    return u.inv(tid, "bad_rows")
                data.append((name, prem, rate))
        else:
            raw = d.get("territories_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("territory", "premium_bp", "rate_bp"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, list) or len(cells) != 3:
                    return u.inv(tid, "bad_rows")
                name = cells[0]
                prem = u.csv_int(cells[1], 1, 10**9)
                rate = u.csv_int(cells[2], -10**6, 10**6)
                if not isinstance(name, str) or len(name) == 0 or len(name) > 40 or prem is None or rate is None:
                    return u.inv(tid, "bad_rows")
                data.append((name, prem, rate))
        seen = set()
        for name, prem, rate in data:
            if name in seen:
                return u.inv(tid, "duplicate_territory")
            seen.add(name)
        data.sort(key=lambda z: z[0])
        floor = 0 if mode == "file_and_use" else 30
        weighted = u.div_he(sum(z[1] * z[2] for z in data), sum(z[1] for z in data))
        return {"task_id": tid, "status": "valid", "state_approval": mode, "waiting_days": days, "min_waiting_days": floor, "waiting_met": days >= floor, "weighted_rate_change_bp": weighted, "territories": [{"territory": z[0], "premium_bp": z[1], "rate_bp": z[2]} for z in data]}

    def fn_check_docket(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("docket") is None:
            return u.need(tid, ["docket"])
        src = d.get("docket")
        if not isinstance(src, list) or len(src) == 0:
            return u.inv(tid, "bad_docket")
        ids, out = set(), []
        for row in src:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_docket")
            cid = row.get("case_id")
            if not isinstance(cid, str) or len(cid) == 0 or len(cid) > 40:
                return u.inv(tid, "bad_docket")
            if cid in ids:
                return u.inv(tid, "duplicate_case_id")
            ids.add(cid)
            recv = u.parse_date(row.get("recv"))
            ack = u.parse_date(row.get("ack"))
            ans = u.parse_date(row.get("ans"))
            panel = u.parse_date(row.get("panel"))
            consent = u.parse_date(row.get("consent"))
            comp = u.parse_date(row.get("comp"))
            if recv is None or ack is None or ans is None or panel is None or consent is None or comp is None:
                return u.inv(tid, "bad_docket")
            a = (ack - recv).days
            b = (ans - recv).days
            p = (panel - ans).days
            q = (comp - consent).days
            if a < 0 or b < 0 or p < 0 or q < 0:
                return u.inv(tid, "bad_docket")
            out.append({"case_id": cid, "triage_ack_days": a, "answer_days": b, "panel_days": p, "consent_days": q, "ok": a <= 5 and b <= 20 and p <= 60 and q <= 30})
        out.sort(key=lambda x: x["case_id"])
        return {"task_id": tid, "status": "valid", "case_count": len(out), "case_ids": sorted(ids), "all_slas_met": all(x["ok"] for x in out), "cases": out}

    def fn_check_lobby(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in ("lobbyist_id", "period") if k not in d or d.get(k) is None or d.get(k) == ""]
        if need:
            return u.need(tid, need)
        lid, period = d.get("lobbyist_id"), d.get("period")
        if not isinstance(lid, str) or len(lid) == 0 or len(lid) > 80:
            return u.inv(tid, "bad_lobbyist_id")
        if not isinstance(period, str) or period not in ("H1", "H2"):
            return u.inv(tid, "bad_period")
        if d.get("disbursements") is None and d.get("disbursements_csv") is None:
            return u.need(tid, ["disbursements"])
        threshold = 5000
        if d.get("threshold_cents") is not None:
            threshold = u.int_in(d.get("threshold_cents"), 1, 10**8)
            if threshold is None:
                return u.inv(tid, "bad_threshold")
        entries = []
        json_src = d.get("disbursements")
        if json_src is not None:
            if not isinstance(json_src, list) or len(json_src) == 0:
                return u.inv(tid, "bad_rows")
            for row in json_src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_rows")
                b, k, p = row.get("bill_no"), row.get("kind"), row.get("payee")
                a = u.int_in(row.get("amount_cents"), 1, 10**9)
                if not isinstance(b, str) or len(b) == 0 or len(b) > 40 or not isinstance(k, str) or k not in ("direct", "grassroots", "official_benefit") or not isinstance(p, str) or len(p) > 80 or a is None:
                    return u.inv(tid, "bad_rows")
                entries.append((b, k, p, a))
        else:
            raw = d.get("disbursements_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("bill_no", "kind", "payee", "amount_cents"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, list) or len(cells) != 4:
                    return u.inv(tid, "bad_rows")
                b, k, p = cells[0], cells[1], cells[2]
                a = u.csv_int(cells[3], 1, 10**9)
                if not isinstance(b, str) or len(b) == 0 or len(b) > 40 or not isinstance(k, str) or k not in ("direct", "grassroots", "official_benefit") or not isinstance(p, str) or len(p) > 80 or a is None:
                    return u.inv(tid, "bad_rows")
                entries.append((b, k, p, a))
        bills, total = {}, 0
        for b, k, p, a in entries:
            if p.strip().lower() in ("", "unitemized") and a >= threshold:
                return u.inv(tid, "unitemized_over_threshold")
            rec = bills.setdefault(b, {"direct_cents": 0, "grassroots_cents": 0, "official_benefit_cents": 0, "total_cents": 0})
            rec[k + "_cents"] += a
            rec["total_cents"] += a
            total += a
        return {"task_id": tid, "status": "valid", "lobbyist_id": lid, "period": period, "threshold_cents": threshold, "itemized_compliant": True, "total_cents": total, "bills": [dict({"bill_no": b}, **bills[b]) for b in sorted(bills)]}

    def fn_check_payroll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("week_start") is None or d.get("week_start") == "":
            return u.need(tid, ["week_start"])
        week = u.parse_date(d.get("week_start"))
        if week is None:
            return u.inv(tid, "bad_week_start")
        if d.get("payroll") is None and d.get("payroll_csv") is None:
            return u.need(tid, ["payroll"])
        rows = []
        json_src = d.get("payroll")
        if json_src is not None:
            if not isinstance(json_src, list) or len(json_src) == 0 or len(json_src) > 50:
                return u.inv(tid, "bad_rows")
            for row in json_src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_rows")
                wid, trade, cls = row.get("wid"), row.get("trade"), row.get("cls")
                wd = u.parse_date(row.get("date"))
                hrs = u.int_in(row.get("hrs"), 0, 24)
                rate = u.int_in(row.get("rate"), 1, 10**8)
                if not isinstance(wid, str) or len(wid) == 0 or len(wid) > 40 or not isinstance(trade, str) or len(trade) == 0 or len(trade) > 40 or not isinstance(cls, str) or cls not in ("journeyman", "apprentice") or wd is None or hrs is None or rate is None:
                    return u.inv(tid, "bad_rows")
                delta = (wd - week).days
                if delta < 0 or delta > 6:
                    return u.inv(tid, "bad_work_date")
                rows.append((wid, trade, cls, wd, hrs, rate))
        else:
            raw = d.get("payroll_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("wid", "trade", "cls", "date", "hrs", "rate"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, list) or len(cells) != 6:
                    return u.inv(tid, "bad_rows")
                wid, trade, cls = cells[0], cells[1], cells[2]
                wd = u.parse_date(cells[3])
                hrs = u.csv_int(cells[4], 0, 24)
                rate = u.csv_int(cells[5], 1, 10**8)
                if not isinstance(wid, str) or len(wid) == 0 or len(wid) > 40 or not isinstance(trade, str) or len(trade) == 0 or len(trade) > 40 or not isinstance(cls, str) or cls not in ("journeyman", "apprentice") or wd is None or hrs is None or rate is None:
                    return u.inv(tid, "bad_rows")
                delta = (wd - week).days
                if delta < 0 or delta > 6:
                    return u.inv(tid, "bad_work_date")
                rows.append((wid, trade, cls, wd, hrs, rate))
        workers = {}
        for wid, trade, cls, wd, hrs, rate in rows:
            if wid not in workers:
                workers[wid] = {"t": trade, "c": cls, "r": rate, "h": 0, "ot": 0, "ds": set()}
            rec = workers[wid]
            if rec["t"] != trade or rec["c"] != cls or rec["r"] != rate:
                return u.inv(tid, "inconsistent_worker")
            if wd in rec["ds"]:
                return u.inv(tid, "duplicate_work_date")
            rec["ds"].add(wd)
            rec["h"] += hrs
            if hrs > 8:
                rec["ot"] += hrs - 8
        trades, total_ot, total_pay = {}, 0, 0
        for rec in workers.values():
            ot = max(rec["ot"], max(0, rec["h"] - 40))
            pay = (rec["h"] - ot) * rec["r"] + u.div_he(ot * rec["r"] * 3, 2)
            if rec["t"] not in trades:
                trades[rec["t"]] = {"journeymen": 0, "apprentices": 0, "overtime_hours": 0, "total_pay_cents": 0}
            tr = trades[rec["t"]]
            if rec["c"] == "journeyman":
                tr["journeymen"] += 1
            else:
                tr["apprentices"] += 1
            tr["overtime_hours"] += ot
            tr["total_pay_cents"] += pay
            total_ot += ot
            total_pay += pay
        result = []
        for t in sorted(trades):
            tr = trades[t]
            ok = tr["apprentices"] == 0 or tr["journeymen"] >= tr["apprentices"]
            result.append({"trade": t, "journeymen": tr["journeymen"], "apprentices": tr["apprentices"], "ratio_ok": ok, "overtime_hours": tr["overtime_hours"], "total_pay_cents": tr["total_pay_cents"]})
        return {"task_id": tid, "status": "valid", "week_start": week.isoformat(), "worker_count": len(workers), "total_ot_hours": total_ot, "total_pay_cents": total_pay, "ratio_compliant": all(x["ratio_ok"] for x in result), "trades": result}

    def fn_check_bids(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("project_id") is None or d.get("project_id") == "":
            return u.need(tid, ["project_id"])
        project = d.get("project_id")
        if not isinstance(project, str) or len(project) == 0 or len(project) > 80:
            return u.inv(tid, "bad_project_id")
        if d.get("bid_rows") is None and d.get("bid_rows_csv") is None:
            return u.need(tid, ["bid_rows"])
        rows = []
        json_src = d.get("bid_rows")
        if json_src is not None:
            if not isinstance(json_src, list) or len(json_src) == 0 or len(json_src) > 50:
                return u.inv(tid, "bad_rows")
            for row in json_src:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_rows")
                vendor, item = row.get("vendor"), row.get("item")
                qty = u.int_in(row.get("qty"), 1, 10**6)
                unit = u.int_in(row.get("unit"), 1, 10**9)
                line = u.int_in(row.get("line"), 0, 10**15)
                grand = u.int_in(row.get("grand"), 0, 10**15)
                if not isinstance(vendor, str) or len(vendor) == 0 or len(vendor) > 60 or not isinstance(item, str) or len(item) == 0 or len(item) > 60 or qty is None or unit is None or line is None or grand is None:
                    return u.inv(tid, "bad_rows")
                rows.append((vendor, item, qty, unit, line, grand))
        else:
            raw = d.get("bid_rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("vendor", "item", "qty", "unit", "line", "grand"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, list) or len(cells) != 6:
                    return u.inv(tid, "bad_rows")
                vendor, item = cells[0], cells[1]
                qty = u.csv_int(cells[2], 1, 10**6)
                unit = u.csv_int(cells[3], 1, 10**9)
                line = u.csv_int(cells[4], 0, 10**15)
                grand = u.csv_int(cells[5], 0, 10**15)
                if not isinstance(vendor, str) or len(vendor) == 0 or len(vendor) > 60 or not isinstance(item, str) or len(item) == 0 or len(item) > 60 or qty is None or unit is None or line is None or grand is None:
                    return u.inv(tid, "bad_rows")
                rows.append((vendor, item, qty, unit, line, grand))
        vendors = {}
        for vendor, item, qty, unit, line, grand in rows:
            if vendor not in vendors:
                vendors[vendor] = {"corrected": 0, "lines": 0, "grand": grand, "ok": True}
            rec = vendors[vendor]
            if rec["grand"] != grand:
                return u.inv(tid, "inconsistent_grand_total")
            corr = qty * unit
            if line != corr:
                rec["ok"] = False
            rec["corrected"] += corr
            rec["lines"] += line
        ordered = sorted(vendors.items(), key=lambda kv: (kv[1]["corrected"], kv[0]))
        bids, all_ok = [], True
        for idx, (vendor, rec) in enumerate(ordered, 1):
            if rec["grand"] != rec["lines"] or rec["grand"] != rec["corrected"]:
                rec["ok"] = False
            if not rec["ok"]:
                all_ok = False
            bids.append({"rank": idx, "vendor": vendor, "corrected_total_cents": rec["corrected"], "stated_grand_total_cents": rec["grand"], "math_ok": rec["ok"]})
        return {"task_id": tid, "status": "valid", "project_id": project, "low_bidder": bids[0]["vendor"], "all_math_ok": all_ok, "bids": bids}

    CHECK_FNS = {
        "leg-state-insurance-rate-serff": fn_check_serff,
        "leg-state-licensing-complaint": fn_check_docket,
        "leg-state-lobby-exp-itemization": fn_check_lobby,
        "leg-state-prevailing-certified-csv": fn_check_payroll,
        "leg-state-public-bid-tab-audit": fn_check_bids,
    }
    return CHECK_FNS


def _init_b1():
    def check_organic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("lot_id", "as_of"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        lv, av = d.get("lot_id"), d.get("as_of")
        if not isinstance(lv, str) or not isinstance(av, str):
            return u.inv(tid, "invalid_input")
        if u.str_id(lv) is None:
            return u.inv(tid, "invalid_input")
        as_of = u.parse_date(av)
        lr = d.get("loss_lbs", 0)
        if lr is None:
            lr = 0
        loss = u.int_in(lr, 0, 10**9)
        if as_of is None or loss is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if d.get("entries_csv") is not None:
            raw = d.get("entries_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            hdr = ("kind", "weight_lbs", "certified", "cert_date")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            if parsed and parsed[0] == list(hdr):
                parsed = parsed[1:]
            for r in parsed:
                if not isinstance(r, list) or len(r) != 4 or not isinstance(r[3], str):
                    return u.inv(tid, "invalid_input")
                if r[0] not in ("input", "output"):
                    return u.inv(tid, "invalid_input")
                w = u.csv_int(r[1], 1, 10**9)
                cb = u.csv_bool(r[2])
                if w is None or cb is None:
                    return u.inv(tid, "invalid_input")
                cert = None
                if r[3].strip() != "":
                    cert = u.parse_date(r[3])
                    if cert is None:
                        return u.inv(tid, "invalid_input")
                rows.append((r[0], w, cb, cert))
        elif d.get("entries") is not None:
            arr = d.get("entries")
            if not isinstance(arr, list) or not arr or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                kind, w, cb = it.get("kind"), u.int_in(it.get("weight_lbs"), 1, 10**9), it.get("certified")
                cs = it.get("cert_date", "")
                if cs is None:
                    cs = ""
                if kind not in ("input", "output") or w is None or not isinstance(cb, bool) or not isinstance(cs, str):
                    return u.inv(tid, "invalid_input")
                cert = None
                if cs.strip() != "":
                    cert = u.parse_date(cs)
                    if cert is None:
                        return u.inv(tid, "invalid_input")
                rows.append((kind, w, cb, cert))
        else:
            return u.need(tid, ["entries"])
        if not rows:
            return u.inv(tid, "invalid_input")
        in_cert, out_cert, bad = 0, 0, 0
        for kind, w, cb, cert in rows:
            if not cb:
                continue
            if cert is None or cert > as_of or (as_of - cert).days > 365:
                bad += 1
            elif kind == "input":
                in_cert += w
            else:
                out_cert += w
        return {"task_id": tid, "status": "valid", "input_certified_lbs": in_cert,
                "output_certified_lbs": out_cert, "processing_loss_lbs": loss,
                "mass_balance_ok": out_cert <= in_cert - loss,
                "bad_cert_date_count": bad, "cert_dates_ok": bad == 0}

    def check_snap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        av = d.get("agency_id")
        if av is None or (isinstance(av, str) and av.strip() == ""):
            return u.need(tid, ["agency_id"])
        if not isinstance(av, str) or u.str_id(av) is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if d.get("cases_csv") is not None:
            raw = d.get("cases_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            hdr = ("case_id", "income_cents", "liquid_cents", "app_date", "issue_date")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            if parsed and parsed[0] == list(hdr):
                parsed = parsed[1:]
            for r in parsed:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "invalid_input")
                if not all(isinstance(r[i], str) for i in (0, 3, 4)):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(r[0], 80)
                inc = u.csv_int(r[1], 0, 10**9)
                liq = u.csv_int(r[2], 0, 10**9)
                ad = u.parse_date(r[3])
                idt = u.parse_date(r[4])
                if cid is None or inc is None or liq is None or ad is None or idt is None:
                    return u.inv(tid, "invalid_input")
                rows.append((cid, inc, liq, ad, idt))
        elif d.get("cases") is not None:
            arr = d.get("cases")
            if not isinstance(arr, list) or not arr or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                cr, ar, ir = it.get("case_id"), it.get("app_date"), it.get("issue_date")
                if not all(isinstance(x, str) for x in (cr, ar, ir)):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(cr, 80)
                inc = u.int_in(it.get("income_cents"), 0, 10**9)
                liq = u.int_in(it.get("liquid_cents"), 0, 10**9)
                ad = u.parse_date(ar)
                idt = u.parse_date(ir)
                if cid is None or inc is None or liq is None or ad is None or idt is None:
                    return u.inv(tid, "invalid_input")
                rows.append((cid, inc, liq, ad, idt))
        else:
            return u.need(tid, ["cases"])
        if not rows:
            return u.inv(tid, "invalid_input")
        seen, ex, st, eb, sb = set(), 0, 0, 0, 0
        for cid, inc, liq, ad, idt in rows:
            if cid in seen or idt < ad:
                return u.inv(tid, "invalid_input")
            seen.add(cid)
            days = (idt - ad).days
            if inc < 15000 and liq <= 10000:
                ex += 1
                if days > 7:
                    eb += 1
            else:
                st += 1
                if days > 30:
                    sb += 1
        return {"task_id": tid, "status": "valid", "case_count": len(rows),
                "expedited_cases": ex, "standard_cases": st, "expedited_breaches": eb,
                "standard_breaches": sb, "sla_ok": eb == 0 and sb == 0}

    def check_usps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("track_id", "mail_date", "response_days"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        tv, mv, rv = d.get("track_id"), d.get("mail_date"), d.get("response_days")
        if not isinstance(tv, str) or not isinstance(mv, str) or u.str_id(tv) is None:
            return u.inv(tid, "invalid_input")
        mail = u.parse_date(mv)
        rd = u.int_in(rv, 1, 365)
        if mail is None or rd is None:
            return u.inv(tid, "invalid_input")
        dates = []
        for k in ("delivered_date", "green_card_date", "electronic_date"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                continue
            if not isinstance(v, str):
                return u.inv(tid, "invalid_input")
            dt = u.parse_date(v)
            if dt is None or dt < mail:
                return u.inv(tid, "invalid_input")
            dates.append(dt)
        if not dates:
            return u.need(tid, ["delivery_date"])
        sc = min(dates)
        dl = sc.fromordinal(sc.toordinal() + rd)
        return {"task_id": tid, "status": "valid", "service_complete_date": sc.isoformat(),
                "cure_deadline": dl.isoformat(), "response_days": rd, "evidence_count": len(dates)}

    def check_assign(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("assignor", "assignee", "execution_date", "app_number"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        av, bv, ev, nv = d.get("assignor"), d.get("assignee"), d.get("execution_date"), d.get("app_number")
        if not all(isinstance(x, str) for x in (av, bv, ev, nv)):
            return u.inv(tid, "invalid_input")
        if u.str_id(av) is None or u.str_id(bv) is None:
            return u.inv(tid, "invalid_input")
        ex = u.parse_date(ev)
        if ex is None:
            return u.inv(tid, "invalid_input")
        app_ok = (len(nv) in (7, 8) and nv.isdigit()) or (
            len(nv) == 10 and nv[2] == "/" and nv[6] == "," and nv[:2].isdigit() and nv[3:6].isdigit() and nv[7:].isdigit())
        party_ok = True
        for key, ref in (("cover_assignor", av), ("cover_assignee", bv)):
            cv = d.get(key)
            if cv is not None and not (isinstance(cv, str) and cv == ref):
                party_ok = False
        date_ok = True
        cd = d.get("cover_date")
        if cd is not None and not (isinstance(cd, str) and cd.strip() == ""):
            if not isinstance(cd, str):
                return u.inv(tid, "invalid_input")
            pdt = u.parse_date(cd)
            if pdt is None:
                return u.inv(tid, "invalid_input")
            date_ok = pdt == ex
        reel_ok = True
        rf = d.get("reel_frame")
        if rf is not None and not (isinstance(rf, str) and rf.strip() == ""):
            if not isinstance(rf, str):
                reel_ok = False
            else:
                reel_ok = len(rf) == 11 and rf[6] == "/" and rf[:6].isdigit() and rf[7:].isdigit()
        return {"task_id": tid, "status": "valid", "party_parity_ok": party_ok,
                "date_parity_ok": date_ok, "app_number_valid": app_ok,
                "reel_frame_valid": reel_ok,
                "lint_ok": party_ok and date_ok and app_ok and reel_ok}

    def check_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("total_claims", "independent_claims", "multiple_dependent", "entity_status"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        tot = u.int_in(d.get("total_claims"), 0, 2000)
        ind = u.int_in(d.get("independent_claims"), 0, 2000)
        md, ent = d.get("multiple_dependent"), d.get("entity_status")
        if tot is None or ind is None or ind > tot or not isinstance(md, bool) or not isinstance(ent, str):
            return u.inv(tid, "invalid_input")
        if ent == "large":
            fi, ft, fm = 60000, 20000, 92500
        elif ent == "small":
            fi, ft, fm = 24000, 8000, 37000
        elif ent == "micro":
            fi, ft, fm = 12000, 4000, 18500
        else:
            return u.inv(tid, "invalid_input")
        ei = ind - 3 if ind > 3 else 0
        et = tot - 20 if tot > 20 else 0
        ifi, eft, mf = ei * fi, et * ft, (fm if md else 0)
        return {"task_id": tid, "status": "valid", "excess_independent_claims": ei,
                "excess_total_claims": et, "multiple_dependent": md,
                "independent_surcharge_cents": ifi, "excess_claim_surcharge_cents": eft,
                "multiple_dependent_surcharge_cents": mf, "surcharge_cents": ifi + eft + mf}

    CHECK_FNS = {
        "leg-usda-organic-lot-mass-bal": check_organic,
        "leg-usda-snap-wic-compliance": check_snap,
        "leg-usps-certified-service-proof": check_usps,
        "leg-uspto-assignment-epas-lint": check_assign,
        "leg-uspto-claim-fee-calc": check_fee,
    }
    return CHECK_FNS


def _init_b2():
    def check_locarno(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("locarno", "designations", "reproductions", "pages")
        miss = sorted(k for k in req if d.get(k) is None or d.get(k) == "")
        if miss:
            return u.need(tid, miss)
        loc = d.get("locarno")
        if not isinstance(loc, str):
            return u.inv(tid, "invalid_input")
        dsn = u.int_in(d.get("designations"), 1, 50)
        rep = u.int_in(d.get("reproductions"), 1, 50)
        pgs = u.int_in(d.get("pages"), 1, 50)
        if dsn is None or rep is None or pgs is None:
            return u.inv(tid, "invalid_input")
        toks = loc.split(",")
        if len(toks) < 1 or len(toks) > 50:
            return u.inv(tid, "bad_locarno")
        cls = None
        for t in toks:
            if len(t) != 5 or t[2] != "-":
                return u.inv(tid, "bad_locarno")
            digits = t[0:2] + t[3:5]
            ok = True
            for c in digits:
                if c < "0" or c > "9":
                    ok = False
            if not ok:
                return u.inv(tid, "bad_locarno")
            cc = int(t[0:2])
            ss = int(t[3:5])
            if not (1 <= cc <= 32) or not (1 <= ss <= 32):
                return u.inv(tid, "bad_locarno")
            if cls is None:
                cls = t[0:2]
            elif cls != t[0:2]:
                return u.inv(tid, "unity_violation")
        n = len(toks)
        basic = 397 + 19 * (n - 1)
        pub = 17 * rep + 150 * (pgs - 1)
        des = 42 * dsn
        return {
            "task_id": tid,
            "status": "valid",
            "locarno_class": cls,
            "design_count": n,
            "basic_fee_chf": basic,
            "publication_fee_chf": pub,
            "designation_fee_chf": des,
            "total_fee_chf": basic + pub + des,
        }

    def check_appeal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("noa_date", "answer_date", "decision_date"):
            if d.get(k) is None or d.get(k) == "":
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        noa = u.parse_date(d.get("noa_date"))
        ans = u.parse_date(d.get("answer_date"))
        dec = u.parse_date(d.get("decision_date"))
        if noa is None or ans is None or dec is None:
            return u.inv(tid, "bad_date")
        from datetime import date, timedelta
        import calendar

        def addm(x, m):
            total = x.year * 12 + (x.month - 1) + m
            y = total // 12
            mo = total % 12 + 1
            last = calendar.monthrange(y, mo)[1]
            return date(y, mo, x.day if x.day <= last else last)

        return {
            "task_id": tid,
            "status": "valid",
            "appeal_brief_due": addm(noa, 2).isoformat(),
            "reply_brief_due": addm(ans, 2).isoformat(),
            "federal_circuit_deadline": (dec + timedelta(days=63)).isoformat(),
        }

    def check_ids(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("citations", "filing_date", "ids_date", "noa_date"):
            if d.get(k) is None or d.get(k) == "":
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        cit = d.get("citations")
        if not isinstance(cit, str):
            return u.inv(tid, "bad_citation")
        fil = u.parse_date(d.get("filing_date"))
        ids = u.parse_date(d.get("ids_date"))
        noa = u.parse_date(d.get("noa_date"))
        if fil is None or ids is None or noa is None:
            return u.inv(tid, "bad_date")
        seen = set()
        counts = {"US": 0, "FP": 0, "NPL": 0}
        for raw in cit.split(","):
            t = raw.strip()
            if ":" not in t:
                return u.inv(tid, "bad_citation")
            kind, val = t.split(":", 1)
            kind = kind.upper()
            val = val.strip().upper()
            if kind not in counts or not val:
                return u.inv(tid, "bad_citation")
            for c in val:
                if c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-":
                    continue
                return u.inv(tid, "bad_citation")
            key = kind + ":" + val
            if key in seen:
                continue
            seen.add(key)
            counts[kind] += 1
        if not seen:
            return u.inv(tid, "bad_citation")
        from datetime import date
        import calendar

        def addm(x, m):
            total = x.year * 12 + (x.month - 1) + m
            y = total // 12
            mo = total % 12 + 1
            last = calendar.monthrange(y, mo)[1]
            return date(y, mo, x.day if x.day <= last else last)

        lim = addm(fil, 3)
        if ids <= lim:
            tier, fee, cert = "1.97(b)", False, False
        elif ids <= noa:
            tier, fee, cert = "1.97(c)", True, True
        else:
            tier, fee, cert = "1.97(d)", True, True
        return {
            "task_id": tid,
            "status": "valid",
            "tier": tier,
            "fee_required": fee,
            "certification_required": cert,
            "unique_us": counts["US"],
            "unique_foreign": counts["FP"],
            "unique_npl": counts["NPL"],
            "total_unique": len(seen),
        }

    def check_inventor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        asg_raw = d.get("assignee")
        inv = d.get("inventors")
        csv = d.get("inventors_csv")
        miss = []
        if asg_raw is None or asg_raw == "":
            miss.append("assignee")
        if (inv is None or inv == []) and (csv is None or csv == ""):
            miss.append("inventors")
        if miss:
            return u.need(tid, sorted(miss))
        if not isinstance(asg_raw, str):
            return u.inv(tid, "invalid_input")
        asg = u.str_id(asg_raw)
        if asg is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if inv is not None and inv != []:
            if not isinstance(inv, list):
                return u.inv(tid, "invalid_input")
            for it in inv:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                nm = u.str_id(it.get("n"))
                if nm is None:
                    return u.inv(tid, "invalid_input")
                oh = it.get("o")
                if type(oh) is not bool:
                    return u.inv(tid, "invalid_input")
                ia_raw = it.get("a")
                if not isinstance(ia_raw, str):
                    return u.inv(tid, "invalid_input")
                ia = u.str_id(ia_raw)
                if ia is None:
                    return u.inv(tid, "invalid_input")
                rl = it.get("r")
                if rl is not None and not isinstance(rl, str):
                    return u.inv(tid, "invalid_input")
                rl = "" if rl is None else rl
                dt = it.get("d")
                if dt is not None and dt != "":
                    if u.parse_date(dt) is None:
                        return u.inv(tid, "bad_date")
                rows.append((nm, oh, ia, rl, dt))
        else:
            if not isinstance(csv, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(csv, ("inventor", "oath", "assignee", "reel_frame", "record_date"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.need(tid, ["inventors"])
            for r in parsed:
                nm = u.str_id(r[0])
                if nm is None:
                    return u.inv(tid, "invalid_input")
                oh = u.csv_bool(r[1])
                if oh is None:
                    return u.inv(tid, "invalid_input")
                ia = u.str_id(r[2])
                if ia is None:
                    return u.inv(tid, "invalid_input")
                rl = r[3]
                dt = r[4]
                if dt != "":
                    if u.parse_date(dt) is None:
                        return u.inv(tid, "bad_date")
                rows.append((nm, oh, ia, rl, dt))
        if len(rows) == 0:
            return u.need(tid, ["inventors"])
        seen = set()
        all_oath = True
        all_assigned = True
        for nm, oh, ia, rl, dt in rows:
            if nm in seen:
                return u.inv(tid, "duplicate_inventor")
            seen.add(nm)
            if not oh:
                all_oath = False
            has_rf = isinstance(rl, str) and rl.strip() != ""
            has_dt = isinstance(dt, str) and dt != ""
            if not (ia == asg and (has_rf or has_dt)):
                all_assigned = False
        return {
            "task_id": tid,
            "status": "valid",
            "inventor_count": len(rows),
            "all_oath": all_oath,
            "all_assigned": all_assigned,
            "complete": bool(all_oath and all_assigned),
        }

    def check_maint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        pats = d.get("patents")
        csv = d.get("patents_csv")
        if (pats is None or pats == []) and (csv is None or csv == ""):
            return u.need(tid, ["patents"])
        rows = []
        if pats is not None and pats != []:
            if not isinstance(pats, list):
                return u.inv(tid, "invalid_input")
            for it in pats:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                no = u.int_in(it.get("no"), 1, 99999999)
                if no is None:
                    return u.inv(tid, "invalid_input")
                g = u.parse_date(it.get("grant"))
                if g is None:
                    return u.inv(tid, "bad_date")
                sm = it.get("small")
                if type(sm) is not bool:
                    return u.inv(tid, "invalid_input")
                rows.append((no, g, sm))
        else:
            if not isinstance(csv, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(csv, ("patent_no", "grant_date", "small_entity"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.need(tid, ["patents"])
            for r in parsed:
                no = u.csv_int(r[0], 1, 99999999)
                if no is None:
                    return u.inv(tid, "invalid_input")
                g = u.parse_date(r[1])
                if g is None:
                    return u.inv(tid, "bad_date")
                sm = u.csv_bool(r[2])
                if sm is None:
                    return u.inv(tid, "invalid_input")
                rows.append((no, g, sm))
        from datetime import date
        import calendar

        def addm(x, m):
            total = x.year * 12 + (x.month - 1) + m
            y = total // 12
            mo = total % 12 + 1
            last = calendar.monthrange(y, mo)[1]
            return date(y, mo, x.day if x.day <= last else last)

        out = []
        for no, g, sm in rows:
            out.append({
                "patent_no": no,
                "small_entity": sm,
                "open_3_5": addm(g, 36).isoformat(),
                "close_3_5": addm(g, 42).isoformat(),
                "grace_3_5": addm(g, 48).isoformat(),
                "open_7_5": addm(g, 84).isoformat(),
                "close_7_5": addm(g, 90).isoformat(),
                "grace_7_5": addm(g, 96).isoformat(),
                "open_11_5": addm(g, 132).isoformat(),
                "close_11_5": addm(g, 138).isoformat(),
                "grace_11_5": addm(g, 144).isoformat(),
            })
        return {"task_id": tid, "status": "valid", "patents": out}

    CHECK_FNS = {
        "leg-uspto-design-locarno-class": check_locarno,
        "leg-uspto-ex-parte-appeal-ics": check_appeal,
        "leg-uspto-ids-197-fee-tier": check_ids,
        "leg-uspto-inventor-oath-assign": check_inventor,
        "leg-uspto-maint-35-75-115-calc": check_maint,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_entity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("employees", "prior_apps", "gross_income", "median_income", "large_entity_obligation")
        absent = sorted(k for k in fields if k not in d)
        if absent:
            return u.need(tid, absent)
        e = u.int_in(d["employees"], 0, 2000000)
        p = u.int_in(d["prior_apps"], 0, 100000)
        g = u.int_in(d["gross_income"], 0, 1000000000)
        m = u.int_in(d["median_income"], 1, 1000000000)
        le = d["large_entity_obligation"]
        if e is None or p is None or g is None or m is None or not isinstance(le, bool):
            return u.inv(tid, "bad_field")
        if le or e >= 500:
            t = "large"
        elif p <= 4 and g <= m * 3:
            t = "micro"
        else:
            t = "small"
        return {"task_id": tid, "status": "valid", "tier": t}

    def fn_check_oa(tid, d, u):
        import datetime
        import calendar
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "notices_csv" not in d and "notices" not in d:
            return u.need(tid, ["notices"])
        parsed_rows = []
        if "notices_csv" in d:
            raw = d["notices_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rws = u.parse_csv(raw, ("mailing_date", "ext_months", "small_entity"), 20)
            if rws is None:
                return u.inv(tid, "bad_csv")
            for row in rws:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                a = u.parse_date(row[0])
                b = u.csv_int(row[1], 0, 3)
                c = u.csv_bool(row[2])
                if a is None or b is None or c is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((a, b, c))
        else:
            arr = d["notices"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 20:
                return u.inv(tid, "bad_field")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                if not all(k in obj for k in ("mailing_date", "ext_months", "small_entity")):
                    return u.inv(tid, "bad_row")
                a = u.parse_date(obj["mailing_date"])
                b = u.int_in(obj["ext_months"], 0, 3)
                c = obj["small_entity"]
                if a is None or b is None or not isinstance(c, bool):
                    return u.inv(tid, "bad_row")
                parsed_rows.append((a, b, c))
        if len(parsed_rows) == 0:
            return u.inv(tid, "empty_rows")

        def plus_months(dt, n):
            idx = dt.year * 12 + dt.month - 1 + n
            yy = idx // 12
            mm = idx % 12 + 1
            dim = calendar.monthrange(yy, mm)[1]
            return datetime.date(yy, mm, dt.day if dt.day <= dim else dim)

        def weekday_nth(yy, mm, target, num):
            base = datetime.date(yy, mm, 1)
            return datetime.date(yy, mm, 1 + ((target - base.weekday()) % 7) + 7 * (num - 1))

        def weekday_last(yy, mm, target):
            dim = calendar.monthrange(yy, mm)[1]
            base = datetime.date(yy, mm, dim)
            return datetime.date(yy, mm, dim - ((base.weekday() - target) % 7))

        def is_fed_holiday(dt):
            s = set()
            for yy in (dt.year - 1, dt.year, dt.year + 1):
                def observed(x):
                    wd = x.weekday()
                    if wd == 5:
                        return x - datetime.timedelta(days=1)
                    if wd == 6:
                        return x + datetime.timedelta(days=1)
                    return x
                s.add(observed(datetime.date(yy, 1, 1)))
                s.add(observed(datetime.date(yy, 6, 19)))
                s.add(observed(datetime.date(yy, 7, 4)))
                s.add(observed(datetime.date(yy, 11, 11)))
                s.add(observed(datetime.date(yy, 12, 25)))
                s.add(weekday_nth(yy, 1, 0, 3))
                s.add(weekday_nth(yy, 2, 0, 3))
                s.add(weekday_last(yy, 5, 0))
                s.add(weekday_nth(yy, 9, 0, 1))
                s.add(weekday_nth(yy, 10, 0, 2))
                s.add(weekday_nth(yy, 11, 3, 4))
            return dt in s

        def business_roll(dt):
            while dt.weekday() >= 5 or is_fed_holiday(dt):
                dt = dt + datetime.timedelta(days=1)
            return dt

        base_fees = {0: 0, 1: 23500, 2: 69000, 3: 159000}
        out_rows = []
        for dt, em, se in parsed_rows:
            ssp = business_roll(plus_months(dt, 3))
            ext = business_roll(plus_months(dt, 3 + em))
            fc = base_fees[em] * 40 // 100 if se else base_fees[em]
            out_rows.append({
                "mailing_date": dt.isoformat(),
                "ext_months": em,
                "small_entity": se,
                "ssp_date": ssp.isoformat(),
                "deadline": ext.isoformat(),
                "fee_cents": fc,
            })
        return {"task_id": tid, "status": "valid", "count": len(out_rows), "results": out_rows}

    def fn_check_pta(tid, d, u):
        import datetime
        import calendar
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "events_csv" not in d and "events" not in d:
            return u.need(tid, ["events"])
        allowed = {"filing", "issue", "a_delay", "c_delay", "overlap", "applicant"}
        rows = []
        if "events_csv" in d:
            raw = d["events_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rws = u.parse_csv(raw, ("event", "date", "days"), 30)
            if rws is None:
                return u.inv(tid, "bad_csv")
            for row in rws:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                ev = row[0]
                if not isinstance(ev, str) or ev not in allowed:
                    return u.inv(tid, "bad_event")
                dt = u.parse_date(row[1])
                dd = u.csv_int(row[2], 0, 50000)
                if dt is None or dd is None:
                    return u.inv(tid, "bad_row")
                rows.append((ev, dt, dd))
        else:
            arr = d["events"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 30:
                return u.inv(tid, "bad_field")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                if not all(k in obj for k in ("event", "date", "days")):
                    return u.inv(tid, "bad_row")
                ev = obj["event"]
                if not isinstance(ev, str) or ev not in allowed:
                    return u.inv(tid, "bad_event")
                dt = u.parse_date(obj["date"])
                dd = u.int_in(obj["days"], 0, 50000)
                if dt is None or dd is None:
                    return u.inv(tid, "bad_row")
                rows.append((ev, dt, dd))
        if len(rows) == 0:
            return u.inv(tid, "empty_rows")
        filing = None
        issue = None
        a = c = ov = app = 0
        for ev, dt, dd in rows:
            if ev == "filing":
                if filing is not None:
                    return u.inv(tid, "duplicate_event")
                filing = dt
            elif ev == "issue":
                if issue is not None:
                    return u.inv(tid, "duplicate_event")
                issue = dt
            elif ev == "a_delay":
                a += dd
            elif ev == "c_delay":
                c += dd
            elif ev == "overlap":
                ov += dd
            elif ev == "applicant":
                app += dd
        if filing is None or issue is None:
            return u.inv(tid, "missing_event")
        if issue < filing:
            return u.inv(tid, "bad_order")

        def plus_years(dt, n):
            yy = dt.year + n
            dim = calendar.monthrange(yy, dt.month)[1]
            return datetime.date(yy, dt.month, dt.day if dt.day <= dim else dim)

        b = (issue - plus_years(filing, 3)).days
        if b < 0:
            b = 0
        gross = a + b + c
        net = gross - ov - app
        if net < 0:
            net = 0
        return {
            "task_id": tid,
            "status": "valid",
            "a_delay_days": a,
            "b_delay_days": b,
            "c_delay_days": c,
            "overlap_ab_days": ov,
            "applicant_delay_days": app,
            "gross_delay_days": gross,
            "pta_days": net,
        }

    def fn_check_pte(tid, d, u):
        import calendar
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("ind_date", "nda_submit_date", "nda_approval_date", "issue_date", "lack_diligence_days")
        absent = sorted(k for k in fields if k not in d)
        if absent:
            return u.need(tid, absent)
        ind = u.parse_date(d["ind_date"])
        sub = u.parse_date(d["nda_submit_date"])
        app = u.parse_date(d["nda_approval_date"])
        iss = u.parse_date(d["issue_date"])
        lack = u.int_in(d["lack_diligence_days"], 0, 50000)
        if ind is None or sub is None or app is None or iss is None or lack is None:
            return u.inv(tid, "bad_field")
        if ind > sub or sub > app:
            return u.inv(tid, "bad_order")

        def plus_years(dt, n):
            yy = dt.year + n
            dim = calendar.monthrange(yy, dt.month)[1]
            return datetime.date(yy, dt.month, dt.day if dt.day <= dim else dim)

        testing = (sub - ind).days
        approval = (app - sub).days
        half = u.div_he(testing, 2)
        adjusted = half + approval - lack
        if adjusted < 0:
            adjusted = 0
        cap5 = (plus_years(app, 5) - app).days
        expiry = plus_years(iss, 20)
        cap14 = (plus_years(app, 14) - expiry).days
        if cap14 < 0:
            cap14 = 0
        pte = min(adjusted, cap5, cap14)
        return {
            "task_id": tid,
            "status": "valid",
            "testing_days": testing,
            "approval_days": approval,
            "half_testing_days": half,
            "adjusted_days": adjusted,
            "cap_5yr_days": cap5,
            "cap_14yr_days": cap14,
            "pte_days": pte,
        }

    def fn_check_reissue(tid, d, u):
        import calendar
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("original_grant_date", "reissue_filing_date", "original_claim_elements", "reissue_claim_elements")
        absent = sorted(k for k in fields if k not in d)
        if absent:
            return u.need(tid, absent)
        grant = u.parse_date(d["original_grant_date"])
        filing = u.parse_date(d["reissue_filing_date"])
        if grant is None or filing is None:
            return u.inv(tid, "bad_date")
        o_raw = d["original_claim_elements"]
        r_raw = d["reissue_claim_elements"]
        if not isinstance(o_raw, list) or not isinstance(r_raw, list):
            return u.inv(tid, "bad_element")
        if len(o_raw) < 1 or len(o_raw) > 50 or len(r_raw) > 50:
            return u.inv(tid, "bad_element")
        oset = set()
        for el in o_raw:
            if not isinstance(el, str):
                return u.inv(tid, "bad_element")
            v = u.str_id(el, 40)
            if v is None:
                return u.inv(tid, "bad_element")
            oset.add(v)
        rset = set()
        for el in r_raw:
            if not isinstance(el, str):
                return u.inv(tid, "bad_element")
            v = u.str_id(el, 40)
            if v is None:
                return u.inv(tid, "bad_element")
            rset.add(v)
        removed = sorted(oset - rset)
        broadened = bool(removed)

        def plus_years(dt, n):
            yy = dt.year + n
            dim = calendar.monthrange(yy, dt.month)[1]
            return datetime.date(yy, dt.month, dt.day if dt.day <= dim else dim)

        deadline = plus_years(grant, 2)
        timely = filing <= deadline
        return {
            "task_id": tid,
            "status": "valid",
            "broadened": broadened,
            "removed_elements": removed,
            "deadline": deadline.isoformat(),
            "timely": timely,
            "barred": bool(broadened and not timely),
        }

    CHECK_FNS = {
        "leg-uspto-micro-small-entity": fn_check_entity,
        "leg-uspto-oa-3mo-6mo-clock": fn_check_oa,
        "leg-uspto-pta-abc-delay-calc": fn_check_pta,
        "leg-uspto-pte-156-cap-calc": fn_check_pte,
        "leg-uspto-reissue-2yr-broaden": fn_check_reissue,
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
