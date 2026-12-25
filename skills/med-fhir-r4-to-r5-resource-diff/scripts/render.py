#!/usr/bin/env python3
"""Deterministic renderer for med-fhir-r4-to-r5-resource-diff."""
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
  "med-fhir-r4-to-r5-resource-diff": "med-fhir-r4-to-r5-resource-diff",
  "med-fhir-schedule-slot-appointment": "med-fhir-schedule-slot-appointment",
  "med-fhir-search-query-string-parse": "med-fhir-search-query-string-parse",
  "med-fhir-structuredefinition-lint": "med-fhir-structuredefinition-lint",
  "med-fhir-subscription-topic-event": "med-fhir-subscription-topic-event",
  "med-fhir-task-servicerequest-loop": "med-fhir-task-servicerequest-loop",
  "med-fhir-terminology-tx-batch-check": "med-fhir-terminology-tx-batch-check",
  "med-fhir-uscore-patient-profile": "med-fhir-uscore-patient-profile",
  "med-fhir-valueset-expand-membership": "med-fhir-valueset-expand-membership",
  "med-fhirpath-deterministic-eval": "med-fhirpath-deterministic-eval",
  "med-hipaa-atna-btg-review-sla": "med-hipaa-atna-btg-review-sla",
  "med-hipaa-audit-log-snoop-anomaly": "med-hipaa-audit-log-snoop-anomaly",
  "med-hipaa-date-shift-delta-proof": "med-hipaa-date-shift-delta-proof",
  "med-hipaa-k-anonymity-l-diversity": "med-hipaa-k-anonymity-l-diversity",
  "med-hipaa-limited-dataset-lds-audit": "med-hipaa-limited-dataset-lds-audit",
  "med-hl7-phi-mask-log-sanitizer": "med-hl7-phi-mask-log-sanitizer",
  "med-hl7-table-0396-0078-dict-lint": "med-hl7-table-0396-0078-dict-lint",
  "med-hl7v2-ack-msa-err-correlator": "med-hl7v2-ack-msa-err-correlator",
  "med-hl7v2-adt-mrg-patient-merge": "med-hl7v2-adt-mrg-patient-merge",
  "med-hl7v2-adt-state-timeline-check": "med-hl7v2-adt-state-timeline-check"
}
REQ_FIELDS = {
  "med-fhir-r4-to-r5-resource-diff": [
    "res",
    "old",
    "new",
    "v4",
    "v5"
  ],
  "med-fhir-schedule-slot-appointment": [
    "sched",
    "hs",
    "he",
    "slots",
    "appts"
  ],
  "med-fhir-search-query-string-parse": [
    "res",
    "q"
  ],
  "med-fhir-structuredefinition-lint": [
    "el",
    "bmin",
    "bmax",
    "dmin",
    "dmax",
    "ms",
    "bind",
    "url"
  ],
  "med-fhir-subscription-topic-event": [
    "ev",
    "nt",
    "seqs",
    "last"
  ],
  "med-fhir-task-servicerequest-loop": [
    "status",
    "prev_status",
    "business_status",
    "focus_ref"
  ],
  "med-fhir-terminology-tx-batch-check": [
    "entries",
    "known"
  ],
  "med-fhir-uscore-patient-profile": [
    "identifier",
    "name",
    "gender",
    "birthDate",
    "race",
    "ethnicity",
    "birthsex"
  ],
  "med-fhir-valueset-expand-membership": [
    "cs",
    "inc"
  ],
  "med-fhirpath-deterministic-eval": [
    "resource",
    "expr"
  ],
  "med-hipaa-atna-btg-review-sla": [
    "events"
  ],
  "med-hipaa-audit-log-snoop-anomaly": [
    "roster",
    "events"
  ],
  "med-hipaa-date-shift-delta-proof": [
    "patients"
  ],
  "med-hipaa-k-anonymity-l-diversity": [
    "records"
  ],
  "med-hipaa-limited-dataset-lds-audit": [
    "rows"
  ],
  "med-hl7-phi-mask-log-sanitizer": [
    "log"
  ],
  "med-hl7-table-0396-0078-dict-lint": [
    "table",
    "value"
  ],
  "med-hl7v2-ack-msa-err-correlator": [
    "msh10",
    "ack"
  ],
  "med-hl7v2-adt-mrg-patient-merge": [
    "event",
    "pairs"
  ],
  "med-hl7v2-adt-state-timeline-check": [
    "events"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-fhir-r4-to-r5-resource-diff": [
    "new",
    "old",
    "res",
    "v4",
    "v5"
  ],
  "med-fhir-schedule-slot-appointment": [
    "appts",
    "he",
    "hs",
    "sched",
    "slots"
  ],
  "med-fhir-search-query-string-parse": [
    "q",
    "res"
  ],
  "med-fhir-structuredefinition-lint": [
    "bind",
    "bmax",
    "bmin",
    "dmax",
    "dmin",
    "el",
    "ms",
    "url"
  ],
  "med-fhir-subscription-topic-event": [
    "ev",
    "last",
    "nt",
    "seqs"
  ],
  "med-fhir-task-servicerequest-loop": [
    "business_status",
    "focus_ref",
    "period_end",
    "period_start",
    "prev_status",
    "status"
  ],
  "med-fhir-terminology-tx-batch-check": [
    "entries",
    "known"
  ],
  "med-fhir-uscore-patient-profile": [
    "birthDate",
    "birthsex",
    "ethnicity",
    "gender",
    "identifier",
    "name",
    "race"
  ],
  "med-fhir-valueset-expand-membership": [
    "cs",
    "exc",
    "inc"
  ],
  "med-fhirpath-deterministic-eval": [
    "expr",
    "resource"
  ],
  "med-hipaa-atna-btg-review-sla": [
    "events"
  ],
  "med-hipaa-audit-log-snoop-anomaly": [
    "events",
    "roster"
  ],
  "med-hipaa-date-shift-delta-proof": [
    "patients"
  ],
  "med-hipaa-k-anonymity-l-diversity": [
    "records"
  ],
  "med-hipaa-limited-dataset-lds-audit": [
    "rows",
    "rows_csv"
  ],
  "med-hl7-phi-mask-log-sanitizer": [
    "log"
  ],
  "med-hl7-table-0396-0078-dict-lint": [
    "ref",
    "table",
    "value"
  ],
  "med-hl7v2-ack-msa-err-correlator": [
    "ack",
    "msh10"
  ],
  "med-hl7v2-adt-mrg-patient-merge": [
    "event",
    "pairs"
  ],
  "med-hl7v2-adt-state-timeline-check": [
    "events"
  ]
}.items()}
CSV_MODES = {
  "med-hipaa-limited-dataset-lds-audit": [
    "rows",
    "rows_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_fhir_diff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        res = d.get("res")
        if type(res) is not str or res not in ("MedicationRequest", "Encounter"):
            return u.inv(tid, "bad_res")
        old = d.get("old")
        new = d.get("new")
        if type(old) is not str or type(new) is not str:
            return u.inv(tid, "bad_map")
        if res == "MedicationRequest":
            ok = (old == "medicationCodeableConcept" or old == "medicationReference") and new == "medication"
        else:
            ok = old == "period" and new == "actualPeriod"
        if not ok:
            return u.inv(tid, "bad_map")
        v4 = u.str_id(d.get("v4"), 80)
        v5 = u.str_id(d.get("v5"), 80)
        if v4 is None or v5 is None:
            return u.inv(tid, "bad_val")
        if v4 != v5:
            return u.inv(tid, "bad_val")
        return {"task_id": tid, "status": "valid", "res": res, "rename_ok": True, "preserved": True}

    def fn_render_slot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        sched = u.str_id(d.get("sched"), 40)
        if sched is None:
            return u.inv(tid, "bad_sched")
        hs = u.parse_date(d.get("hs"))
        he = u.parse_date(d.get("he"))
        if hs is None or he is None or hs >= he:
            return u.inv(tid, "bad_hor")
        slots = d.get("slots")
        if type(slots) is not list or not (1 <= len(slots) <= 20):
            return u.inv(tid, "bad_slot")
        ids = []
        items = []
        for s in slots:
            if type(s) is not dict:
                return u.inv(tid, "bad_slot")
            sid = u.str_id(s.get("id"), 40)
            if sid is None or sid in ids:
                return u.inv(tid, "bad_slot")
            busy = s.get("busy")
            if type(busy) is not bool:
                return u.inv(tid, "bad_slot")
            st = u.parse_date(s.get("start"))
            en = u.parse_date(s.get("end"))
            if st is None or en is None or st >= en:
                return u.inv(tid, "bad_time")
            if st < hs or en > he:
                return u.inv(tid, "bad_time")
            ids.append(sid)
            items.append((st, en, busy))
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a = items[i]
                b = items[j]
                if a[2] and b[2] and a[0] < b[1] and b[0] < a[1]:
                    return u.inv(tid, "bad_over")
        appts = d.get("appts")
        if type(appts) is not list or not (1 <= len(appts) <= 20):
            return u.inv(tid, "bad_ref")
        for x in appts:
            if type(x) is not str or x not in ids:
                return u.inv(tid, "bad_ref")
        busy_n = sum(1 for it in items if it[2])
        return {"task_id": tid, "status": "valid", "sched": sched, "slots": len(items), "busy": busy_n, "refs": len(appts)}

    def fn_render_search(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        res = u.str_id(d.get("res"), 40)
        if res is None:
            return u.inv(tid, "bad_res")
        q = d.get("q")
        if type(q) is not str or not (1 <= len(q) <= 300):
            return u.inv(tid, "bad_q")
        for ch in q:
            if ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_q")
        parts = q.split("&")
        if len(parts) > 20:
            return u.inv(tid, "bad_q")

        def id_ok(s):
            if not s:
                return False
            c0 = s[0]
            if not ("A" <= c0 <= "Z" or "a" <= c0 <= "z" or c0 == "_"):
                return False
            for c in s[1:]:
                if not ("A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9" or c == "_"):
                    return False
            return True

        pre_set = ("eq", "ne", "gt", "lt", "ge", "le", "sa", "eb")
        ast = []
        for part in parts:
            if part.count("=") != 1:
                return u.inv(tid, "bad_q")
            name, val = part.split("=", 1)
            if not name or not val:
                return u.inv(tid, "bad_q")
            if name.startswith("_"):
                if name not in ("_include", "_revinclude"):
                    return u.inv(tid, "bad_name")
                kv = val.split(":")
                if len(kv) != 2 or not id_ok(kv[0]) or not id_ok(kv[1]):
                    return u.inv(tid, "bad_val")
                ast.append({"k": "inc", "n": name, "m": "", "p": "", "v": val})
            elif "." in name:
                segs = name.split(".")
                if len(segs) > 6:
                    return u.inv(tid, "bad_name")
                for seg in segs:
                    if not seg:
                        return u.inv(tid, "bad_name")
                    if ":" in seg:
                        bc = seg.split(":")
                        if len(bc) != 2:
                            return u.inv(tid, "bad_name")
                        b, t = bc
                        if not id_ok(b) or not t:
                            return u.inv(tid, "bad_name")
                        if not ("A" <= t[0] <= "Z"):
                            return u.inv(tid, "bad_name")
                        for c in t[1:]:
                            if not ("A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9"):
                                return u.inv(tid, "bad_name")
                    else:
                        if not id_ok(seg):
                            return u.inv(tid, "bad_name")
                ast.append({"k": "chain", "n": name, "m": "", "p": "", "v": val})
            else:
                if ":" in name:
                    nc = name.split(":")
                    if len(nc) != 2:
                        return u.inv(tid, "bad_name")
                    base, mod = nc
                    if mod not in ("exact", "contains", "not"):
                        return u.inv(tid, "bad_mod")
                else:
                    base = name
                    mod = ""
                if not id_ok(base):
                    return u.inv(tid, "bad_name")
                if base.lower().endswith("date"):
                    if mod != "":
                        return u.inv(tid, "bad_mod")
                    if len(val) >= 2 and ("A" <= val[0] <= "Z" or "a" <= val[0] <= "z"):
                        pre = val[:2]
                        if pre not in pre_set:
                            return u.inv(tid, "bad_pre")
                        rest = val[2:]
                    else:
                        pre = "eq"
                        rest = val
                    if u.parse_date(rest) is None:
                        return u.inv(tid, "bad_date")
                    ast.append({"k": "date", "n": base, "m": mod, "p": pre, "v": rest})
                else:
                    if val.count("|") > 1:
                        return u.inv(tid, "bad_val")
                    if "|" in val:
                        sysv, code = val.split("|", 1)
                        if not sysv or not code:
                            return u.inv(tid, "bad_val")
                    ast.append({"k": "token", "n": base, "m": mod, "p": "", "v": val})
        return {"task_id": tid, "status": "valid", "res": res, "n": len(ast), "ast": ast}

    def fn_render_sd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        el = u.str_id(d.get("el"), 60)
        if el is None:
            return u.inv(tid, "bad_el")
        bmin = u.int_in(d.get("bmin"), 0, 99)
        dmin = u.int_in(d.get("dmin"), 0, 99)
        if bmin is None or dmin is None:
            return u.inv(tid, "bad_card")
        bm = d.get("bmax")
        dm = d.get("dmax")
        if type(bm) is not str or type(dm) is not str:
            return u.inv(tid, "bad_card")
        if bm == "*":
            bmax = None
        else:
            if not (1 <= len(bm) <= 2) or not all("0" <= c <= "9" for c in bm):
                return u.inv(tid, "bad_card")
            bmax = int(bm)
        if dm == "*":
            dmax = None
        else:
            if not (1 <= len(dm) <= 2) or not all("0" <= c <= "9" for c in dm):
                return u.inv(tid, "bad_card")
            dmax = int(dm)
        if bmax is not None and dmax is None:
            return u.inv(tid, "bad_card")
        if bmax is not None and dmax is not None and dmax > bmax:
            return u.inv(tid, "bad_card")
        if dmin < bmin:
            return u.inv(tid, "bad_card")
        if dmax is not None and dmin > dmax:
            return u.inv(tid, "bad_card")
        ms = d.get("ms")
        if type(ms) is not bool:
            return u.inv(tid, "bad_ms")
        bind = d.get("bind")
        if type(bind) is not str or bind not in ("required", "preferred", "example"):
            return u.inv(tid, "bad_bind")
        url = d.get("url")
        if type(url) is not str or len(url) > 150 or url != url.strip():
            return u.inv(tid, "bad_url")
        for ch in url:
            if ord(ch) < 33 or ord(ch) == 127:
                return u.inv(tid, "bad_url")
        if bind == "required":
            if not (url.startswith("http://") or url.startswith("https://")):
                return u.inv(tid, "bad_url")
        return {"task_id": tid, "status": "valid", "el": el, "narrow": True, "ms": ms, "bind": bind}

    def fn_render_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        nt = d.get("nt")
        if type(nt) is not str or nt not in ("handshake", "heartbeat", "event"):
            return u.inv(tid, "bad_type")
        ev = u.int_in(d.get("ev"), 0, 1000000000)
        last = u.int_in(d.get("last"), 0, 1000000000)
        if ev is None or last is None:
            return u.inv(tid, "bad_int")
        seqs = d.get("seqs")
        if type(seqs) is not list or len(seqs) > 50:
            return u.inv(tid, "bad_seqs")
        vals = []
        for x in seqs:
            y = u.int_in(x, 1, 1000000000)
            if y is None:
                return u.inv(tid, "bad_seqs")
            vals.append(y)
        if nt == "handshake":
            if len(vals) != 0 or ev != 0:
                return u.inv(tid, "bad_seq")
        elif nt == "heartbeat":
            if len(vals) != 0 or ev < last:
                return u.inv(tid, "bad_seq")
        else:
            if ev < last:
                return u.inv(tid, "bad_seq")
            expect = last + 1
            for y in vals:
                if y == expect:
                    expect += 1
                elif y < expect:
                    return u.inv(tid, "bad_seq")
                else:
                    return u.inv(tid, "bad_gap")
            if expect - 1 > ev:
                return u.inv(tid, "bad_seq")
            if expect - 1 < ev:
                return u.inv(tid, "bad_gap")
        return {"task_id": tid, "status": "valid", "nt": nt, "ev": ev, "gaps": 0, "mono": True}

    RENDER_FNS = {
        "med-fhir-r4-to-r5-resource-diff": fn_render_fhir_diff,
        "med-fhir-schedule-slot-appointment": fn_render_slot,
        "med-fhir-search-query-string-parse": fn_render_search,
        "med-fhir-structuredefinition-lint": fn_render_sd,
        "med-fhir-subscription-topic-event": fn_render_sub,
    }
    return RENDER_FNS


def _init_b1():
    def fn_fhir_task(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        req = ("status", "prev_status", "business_status", "focus_ref")
        miss = [k for k in req if d.get(k) is None or (isinstance(d.get(k), str) and d.get(k) == "")]
        if miss:
            return u.need(tid, miss)
        st, pr, bs, ref = d["status"], d["prev_status"], d["business_status"], d["focus_ref"]
        if not all(isinstance(x, str) for x in (st, pr, bs, ref)):
            return u.inv(tid, "INVALID")
        trans = {"requested": {"accepted", "rejected"}, "accepted": {"in-progress", "rejected"}, "in-progress": {"completed", "rejected"}}
        if pr not in trans or st not in trans[pr]:
            return u.inv(tid, "INVALID")
        if bs not in ("active", "completed", "entered-in-error", "in-progress", "abandoned", "on-hold", "failed", "planned", "unknown", "cancelled"):
            return u.inv(tid, "INVALID")
        if not ref.startswith("ServiceRequest/") or len(ref) <= len("ServiceRequest/"):
            return u.inv(tid, "INVALID")
        ps, pe = d.get("period_start"), d.get("period_end")
        if ps is not None or pe is not None:
            if not isinstance(ps, str) or not isinstance(pe, str):
                return u.inv(tid, "INVALID")
            ds, de = u.parse_date(ps), u.parse_date(pe)
            if ds is None or de is None or ds > de:
                return u.inv(tid, "INVALID")
        return {"task_id": tid, "status": "valid", "task_status": st, "transition": pr + ">" + st, "focus_ref": ref}

    def fn_fhir_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        req = ("entries", "known")
        miss = [k for k in req if d.get(k) is None or (isinstance(d.get(k), str) and d.get(k) == "")]
        if miss:
            return u.need(tid, miss)
        entries, known = d["entries"], d["known"]
        if not isinstance(entries, list) or not isinstance(known, list) or not entries:
            return u.inv(tid, "INVALID")
        kset = set()
        for k in known:
            if not isinstance(k, str) or k == "":
                return u.inv(tid, "INVALID")
            kset.add(k)
        results = []
        for e in entries:
            if not isinstance(e, list) or len(e) != 2:
                return u.inv(tid, "INVALID")
            sy, co = e[0], e[1]
            if not isinstance(sy, str) or not isinstance(co, str) or sy == "" or co == "":
                return u.inv(tid, "INVALID")
            ok = (sy + "|" + co) in kset
            results.append({"system": sy, "code": co, "valid": ok, "message": "" if ok else "unknown code"})
        return {"task_id": tid, "status": "valid", "results": results}

    def fn_uscore(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        req = ("identifier", "name", "gender", "birthDate", "race", "ethnicity", "birthsex")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == "") or (isinstance(v, (dict, list)) and len(v) == 0):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        ident, name = d["identifier"], d["name"]
        if not isinstance(ident, dict) or not isinstance(name, dict):
            return u.inv(tid, "INVALID")
        sysv, val = ident.get("system"), ident.get("value")
        if not isinstance(sysv, str) or not isinstance(val, str) or sysv == "" or val == "":
            return u.inv(tid, "INVALID")
        fam, giv = name.get("family"), name.get("given")
        if not isinstance(fam, str) or fam == "":
            return u.inv(tid, "INVALID")
        if isinstance(giv, str):
            if giv == "":
                return u.inv(tid, "INVALID")
        elif isinstance(giv, list) and giv:
            if not all(isinstance(x, str) and x != "" for x in giv):
                return u.inv(tid, "INVALID")
        else:
            return u.inv(tid, "INVALID")
        gender, bd = d["gender"], d["birthDate"]
        if not isinstance(gender, str) or gender not in ("male", "female", "other", "unknown"):
            return u.inv(tid, "INVALID")
        if not isinstance(bd, str) or u.parse_date(bd) is None:
            return u.inv(tid, "INVALID")
        race, eth, bs = d["race"], d["ethnicity"], d["birthsex"]
        if not all(isinstance(x, str) for x in (race, eth, bs)):
            return u.inv(tid, "INVALID")
        if race not in ("2106-3", "2054-5", "2028-9", "2076-8", "1002-5", "2131-1"):
            return u.inv(tid, "INVALID")
        if eth not in ("2186-5", "2135-2") or bs not in ("F", "M", "UNK"):
            return u.inv(tid, "INVALID")
        return {"task_id": tid, "status": "valid", "profile": "us-core-patient-6.1", "gender": gender, "birthDate": bd}

    def fn_valueset(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        miss = [k for k in ("cs", "inc") if d.get(k) is None or (isinstance(d.get(k), str) and d.get(k) == "")]
        if miss:
            return u.need(tid, miss)
        cs, inc, exc = d["cs"], d["inc"], d.get("exc")
        if not isinstance(cs, list) or not cs or not isinstance(inc, dict):
            return u.inv(tid, "INVALID")
        if exc is not None and not isinstance(exc, dict):
            return u.inv(tid, "INVALID")
        codes = {}
        for item in cs:
            if not isinstance(item, dict):
                return u.inv(tid, "INVALID")
            code = item.get("code")
            if not isinstance(code, str) or code == "" or code in codes:
                return u.inv(tid, "INVALID")
            parent = item.get("parent", "")
            if parent is None:
                parent = ""
            if not isinstance(parent, str):
                return u.inv(tid, "INVALID")
            codes[code] = item
        def ev(filt):
            if not isinstance(filt, dict):
                return None
            out = set()
            cl = filt.get("codes")
            if cl is not None:
                if not isinstance(cl, list):
                    return None
                for x in cl:
                    if not isinstance(x, str):
                        return None
                    out.add(x)
            isa = filt.get("isa")
            if isa is not None:
                if not isinstance(isa, str):
                    return None
                for c in codes:
                    cur, seen = c, set()
                    while isinstance(cur, str) and cur:
                        if cur == isa:
                            out.add(c)
                            break
                        if cur in seen:
                            break
                        seen.add(cur)
                        par = codes.get(cur, {}).get("parent", "")
                        cur = par if isinstance(par, str) else ""
            prop, rx = filt.get("prop"), filt.get("regex")
            if prop is not None or rx is not None:
                if not isinstance(prop, str) or not isinstance(rx, str) or prop == "" or rx == "":
                    return None
                def _compile_linear_regex(pat_str):
                    if not isinstance(pat_str, str) or len(pat_str) > 512:
                        return None
                    states = []
                    def new_st():
                        if len(states) > 4096:
                            raise ValueError("too large")
                        states.append([])
                        return len(states) - 1
                    def is_w(c):
                        return c == "_" or ("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9")
                    def cpred(ch, ic):
                        if ic:
                            lo = ch.lower()
                            return lambda c, lo=lo: c.lower() == lo
                        return lambda c, ch=ch: c == ch
                    def spred(code):
                        if code == "d": return lambda c: "0" <= c <= "9"
                        if code == "D": return lambda c: not ("0" <= c <= "9")
                        if code == "w": return is_w
                        if code == "W": return lambda c: not is_w(c)
                        if code == "s": return lambda c: c in " \t\n\r\f\v"
                        if code == "S": return lambda c: c not in " \t\n\r\f\v"
                        return None
                    def esc_ch(code):
                        return {"n": "\n", "r": "\r", "t": "\t", "f": "\f", "v": "\v", "a": "\a"}.get(code, code)
                    plen = len(pat_str)
                    pos = [0]
                    icase = [False]
                    dotall = [False]
                    def parse_alt():
                        brs = [parse_seq()]
                        while pos[0] < plen and pat_str[pos[0]] == "|":
                            pos[0] += 1
                            brs.append(parse_seq())
                        return brs[0] if len(brs) == 1 else ("alt", brs)
                    def parse_seq():
                        items = []
                        while pos[0] < plen and pat_str[pos[0]] not in "|)":
                            atom = parse_atom()
                            if atom is None:
                                continue
                            if pos[0] < plen and pat_str[pos[0]] in "*+?{":
                                q = pat_str[pos[0]]
                                if atom[0] == "anc":
                                    raise ValueError("repeat anchor")
                                if q == "*":
                                    pos[0] += 1; mn, mx = 0, None
                                elif q == "+":
                                    pos[0] += 1; mn, mx = 1, None
                                elif q == "?":
                                    pos[0] += 1; mn, mx = 0, 1
                                else:
                                    sv = pos[0]; pos[0] += 1; j = pos[0]
                                    while j < plen and "0" <= pat_str[j] <= "9": j += 1
                                    if j == pos[0] or j >= plen:
                                        pos[0] = sv; items.append(atom); continue
                                    mn = int(pat_str[pos[0]:j])
                                    if pat_str[j] == "}":
                                        mx = mn; pos[0] = j + 1
                                    elif pat_str[j] == ",":
                                        k = j + 1
                                        while k < plen and "0" <= pat_str[k] <= "9": k += 1
                                        if k >= plen or pat_str[k] != "}":
                                            pos[0] = sv; items.append(atom); continue
                                        mx = None if k == j + 1 else int(pat_str[j + 1:k])
                                        if mx is not None and mx < mn: raise ValueError("min>max")
                                        pos[0] = k + 1
                                    else:
                                        pos[0] = sv; items.append(atom); continue
                                    if mn > 200 or (mx is not None and mx > 200): raise ValueError("big rep")
                                if pos[0] < plen and pat_str[pos[0]] == "?": pos[0] += 1
                                if pos[0] < plen and pat_str[pos[0]] in "*+?": raise ValueError("dup rep")
                                atom = ("rep", atom, mn, mx)
                            items.append(atom)
                        return ("seq", items)
                    def parse_cls():
                        pos[0] += 1
                        neg = False
                        if pos[0] < plen and pat_str[pos[0]] == "^":
                            neg = True; pos[0] += 1
                        preds = []; first = True
                        while pos[0] < plen:
                            ch = pat_str[pos[0]]
                            if ch == "]" and not first:
                                pos[0] += 1
                                return ("pred", lambda c, ps=preds, ng=neg: (not any(p(c) for p in ps)) if ng else any(p(c) for p in ps))
                            first = False
                            if ch == "\\":
                                pos[0] += 1
                                if pos[0] >= plen: raise ValueError("bad esc")
                                e = pat_str[pos[0]]; pos[0] += 1
                                sp = spred(e)
                                if sp is not None: preds.append(sp); continue
                                c1 = esc_ch(e)
                            else:
                                c1 = ch; pos[0] += 1
                            if pos[0] + 1 < plen and pat_str[pos[0]] == "-" and pat_str[pos[0] + 1] != "]":
                                pos[0] += 1
                                if pat_str[pos[0]] == "\\":
                                    pos[0] += 1
                                    if pos[0] >= plen: raise ValueError("bad esc")
                                    e2 = pat_str[pos[0]]; pos[0] += 1
                                    if spred(e2) is not None: raise ValueError("bad rng")
                                    c2 = esc_ch(e2)
                                else:
                                    c2 = pat_str[pos[0]]; pos[0] += 1
                                if ord(c1) > ord(c2): raise ValueError("bad rng")
                                if icase[0]:
                                    preds.append(lambda c, a=ord(c1), b=ord(c2), l1=ord(c1.lower()), l2=ord(c2.lower()), u1=ord(c1.upper()), u2=ord(c2.upper()): (a <= ord(c) <= b) or (l1 <= ord(c.lower()) <= l2) or (u1 <= ord(c.upper()) <= u2))
                                else:
                                    preds.append(lambda c, a=ord(c1), b=ord(c2): a <= ord(c) <= b)
                            else:
                                preds.append(cpred(c1, icase[0]))
                        raise ValueError("unclosed cls")
                    def parse_atom():
                        ch = pat_str[pos[0]]
                        if ch in "*+?": raise ValueError("nothing to repeat")
                        if ch == "(":
                            pos[0] += 1
                            saved = None
                            if pos[0] < plen and pat_str[pos[0]] == "?":
                                pos[0] += 1
                                if pos[0] >= plen: raise ValueError("bad grp")
                                if pat_str[pos[0]] == ":":
                                    pos[0] += 1
                                elif pat_str[pos[0]] in "imsx":
                                    old_ic, old_da = icase[0], dotall[0]
                                    while pos[0] < plen and pat_str[pos[0]] in "imsx":
                                        fl = pat_str[pos[0]]
                                        if fl == "i": icase[0] = True
                                        elif fl == "s": dotall[0] = True
                                        pos[0] += 1
                                    if pos[0] < plen and pat_str[pos[0]] == ")":
                                        pos[0] += 1; return None
                                    if pos[0] < plen and pat_str[pos[0]] == ":":
                                        pos[0] += 1; saved = (old_ic, old_da)
                                    else:
                                        raise ValueError("bad grp")
                                else:
                                    raise ValueError("bad grp")
                            sub = parse_alt()
                            if saved is not None:
                                icase[0], dotall[0] = saved
                            if pos[0] >= plen or pat_str[pos[0]] != ")": raise ValueError("unclosed grp")
                            pos[0] += 1
                            return sub
                        if ch == "[": return parse_cls()
                        if ch == ".":
                            pos[0] += 1
                            return ("pred", (lambda c: True) if dotall[0] else (lambda c: c != "\n"))
                        if ch in "^$":
                            pos[0] += 1; return ("anc", ch)
                        if ch == "\\":
                            pos[0] += 1
                            if pos[0] >= plen: raise ValueError("bad esc")
                            e = pat_str[pos[0]]; pos[0] += 1
                            if e in ("A", "Z", "b", "B"): return ("anc", e)
                            sp = spred(e)
                            if sp is not None: return ("pred", sp)
                            return ("pred", cpred(esc_ch(e), icase[0]))
                        pos[0] += 1
                        return ("pred", cpred(ch, icase[0]))
                    def build(node):
                        k = node[0]
                        if k == "seq":
                            s = new_st(); cur = s
                            for it in node[1]:
                                a, b = build(it); states[cur].append(("eps", a)); cur = b
                            return s, cur
                        if k == "alt":
                            s = new_st(); e = new_st()
                            for br in node[1]:
                                a, b = build(br); states[s].append(("eps", a)); states[b].append(("eps", e))
                            return s, e
                        if k in ("pred", "anc"):
                            s = new_st(); e = new_st(); states[s].append((k, node[1], e)); return s, e
                        if k == "rep":
                            _, sub, mn, mx = node
                            s = new_st(); cur = s
                            for _ in range(mn):
                                a, b = build(sub); states[cur].append(("eps", a)); cur = b
                            if mx is None:
                                a, b = build(sub); e = new_st()
                                states[cur].append(("eps", a)); states[cur].append(("eps", e))
                                states[b].append(("eps", a)); states[b].append(("eps", e))
                                return s, e
                            for _ in range(mx - mn):
                                a, b = build(sub); e = new_st()
                                states[cur].append(("eps", a)); states[cur].append(("eps", e))
                                states[b].append(("eps", e)); cur = e
                            return s, cur
                        raise ValueError("bad node")
                    try:
                        root = parse_alt()
                        if pos[0] != plen: return None
                        st0, acc = build(root)
                        return (states, st0, acc)
                    except Exception:
                        return None
                def _nfa_search(nfa, txt):
                    states, st0, acc = nfa
                    tlen = len(txt)
                    def is_w(c):
                        return c == "_" or ("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9")
                    def anc_ok(kind, idx):
                        if kind in ("^", "A"): return idx == 0
                        if kind == "Z": return idx == tlen
                        if kind == "$": return idx == tlen or (idx == tlen - 1 and txt[idx] == "\n")
                        if kind == "b": return (idx > 0 and is_w(txt[idx - 1])) != (idx < tlen and is_w(txt[idx]))
                        if kind == "B": return (idx > 0 and is_w(txt[idx - 1])) == (idx < tlen and is_w(txt[idx]))
                        return False
                    def clos(seed, idx):
                        out_s = set(seed); stk = list(seed)
                        while stk:
                            st = stk.pop()
                            for tr in states[st]:
                                if tr[0] == "eps":
                                    if tr[1] not in out_s: out_s.add(tr[1]); stk.append(tr[1])
                                elif tr[0] == "anc" and anc_ok(tr[1], idx):
                                    if tr[2] not in out_s: out_s.add(tr[2]); stk.append(tr[2])
                        return out_s
                    cur = set()
                    for idx in range(tlen + 1):
                        cur.add(st0)
                        cur = clos(cur, idx)
                        if acc in cur: return True
                        if idx == tlen: break
                        ch = txt[idx]
                        nxt = set()
                        for st in cur:
                            for tr in states[st]:
                                if tr[0] == "pred" and tr[1](ch): nxt.add(tr[2])
                        cur = nxt
                    return False
                nfa = _compile_linear_regex(rx)
                if nfa is None:
                    return None
                for c, item in codes.items():
                    val = item.get(prop)
                    if isinstance(val, str) and _nfa_search(nfa, val):
                        out.add(c)
            return out
        a = ev(inc)
        if a is None:
            return u.inv(tid, "INVALID")
        b = set() if exc is None else ev(exc)
        if b is None:
            return u.inv(tid, "INVALID")
        exp = sorted(a - b)
        return {"task_id": tid, "status": "valid", "expansion": exp, "count": len(exp)}

    def fn_fhirpath(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        miss = [k for k in ("resource", "expr") if d.get(k) is None or (isinstance(d.get(k), str) and d.get(k) == "")]
        if miss:
            return u.need(tid, miss)
        res, expr = d["resource"], d["expr"]
        if not isinstance(res, dict) or not isinstance(expr, str) or expr.strip() == "":
            return u.inv(tid, "INVALID")
        try:
            pat = re.compile(r"\s*(?:(\d+)|'([^']*)'|\"([^\"]*)\"|(\$this|[A-Za-z_][A-Za-z0-9_]*)|(<=|>=|!=|=|<|>|\(|\)|\.))")
            toks, pos = [], 0
            while pos < len(expr):
                m = pat.match(expr, pos)
                if not m:
                    if expr[pos:].strip() == "":
                        break
                    raise ValueError
                if m.group(1) is not None:
                    toks.append(("n", int(m.group(1))))
                elif m.group(2) is not None:
                    toks.append(("s", m.group(2)))
                elif m.group(3) is not None:
                    toks.append(("s", m.group(3)))
                elif m.group(4) is not None:
                    toks.append(("i", m.group(4)))
                else:
                    toks.append(("o", m.group(5)))
                pos = m.end()
            if not toks:
                raise ValueError
            idx = [0]
            def pk():
                return toks[idx[0]] if idx[0] < len(toks) else None
            def tk():
                t = pk()
                if t is None:
                    raise ValueError
                idx[0] += 1
                return t
            def atom():
                k, v = tk()
                if k in ("n", "s"):
                    return ("lit", v)
                if k == "o" and v == "(":
                    node = p_expr()
                    if tk() != ("o", ")"):
                        raise ValueError
                    return node
                if k == "i":
                    if v == "true":
                        return ("lit", True)
                    if v == "false":
                        return ("lit", False)
                    if v == "$this":
                        return ("this",)
                    if v in ("XOR", "implies", "or"):
                        raise ValueError
                    return ("path", v)
                raise ValueError
            def chain():
                node = atom()
                while pk() == ("o", "."):
                    tk()
                    mt = tk()
                    if mt[0] != "i" or mt[1] not in ("exists", "empty", "count", "where", "all"):
                        raise ValueError
                    mname = mt[1]
                    if tk() != ("o", "("):
                        raise ValueError
                    arg = p_expr() if mname in ("where", "all") else None
                    if tk() != ("o", ")"):
                        raise ValueError
                    node = ("call", node, mname, arg)
                return node
            def cmp_():
                node = chain()
                t = pk()
                if t is not None and t[0] == "o" and t[1] in ("=", "!=", "<", ">", "<=", ">="):
                    op = tk()[1]
                    node = ("bin", op, node, chain())
                return node
            def xor_():
                node = cmp_()
                while pk() == ("i", "XOR"):
                    tk()
                    node = ("bin", "XOR", node, cmp_())
                return node
            def imp():
                node = xor_()
                while pk() == ("i", "implies"):
                    tk()
                    node = ("bin", "implies", node, xor_())
                return node
            def p_expr():
                return imp()
            root = p_expr()
            if idx[0] != len(toks):
                raise ValueError
            def arr(v):
                return [] if v is None else (v if isinstance(v, list) else [v])
            def norm(v):
                if isinstance(v, list):
                    return None if len(v) == 0 else (v[0] if len(v) == 1 else v)
                return v
            def bval(v):
                if isinstance(v, bool):
                    return v
                if isinstance(v, list):
                    if len(v) == 0:
                        return False
                    return v[0] if len(v) == 1 and isinstance(v[0], bool) else True
                if isinstance(v, int):
                    return v != 0
                return False if v is None else bool(v)
            def ev(n, ctx):
                typ = n[0]
                if typ == "lit":
                    return n[1]
                if typ == "this":
                    return [ctx] if ctx is not None else []
                if typ == "path":
                    if isinstance(ctx, dict):
                        v = ctx.get(n[1], None)
                        if v is None:
                            return []
                        return list(v) if isinstance(v, list) else [v]
                    return []
                if typ == "call":
                    base = arr(ev(n[1], ctx))
                    m = n[2]
                    if m == "exists":
                        return len(base) > 0
                    if m == "empty":
                        return len(base) == 0
                    if m == "count":
                        return len(base)
                    if m == "where":
                        return [el for el in base if bval(ev(n[3], el))]
                    if m == "all":
                        for el in base:
                            if not bval(ev(n[3], el)):
                                return False
                        return True
                    raise ValueError
                if typ == "bin":
                    op = n[1]
                    if op == "implies":
                        return True if not bval(ev(n[2], ctx)) else bval(ev(n[3], ctx))
                    if op == "XOR":
                        return bval(ev(n[2], ctx)) != bval(ev(n[3], ctx))
                    a, b = norm(ev(n[2], ctx)), norm(ev(n[3], ctx))
                    if op == "=":
                        return a == b
                    if op == "!=":
                        return a != b
                    if a is None or b is None:
                        return False
                    try:
                        if op == "<":
                            return a < b
                        if op == ">":
                            return a > b
                        if op == "<=":
                            return a <= b
                        if op == ">=":
                            return a >= b
                    except Exception:
                        return False
                raise ValueError
            return {"task_id": tid, "status": "valid", "result": bval(ev(root, res))}
        except Exception:
            return u.inv(tid, "INVALID")

    RENDER_FNS = {
        "med-fhir-task-servicerequest-loop": fn_fhir_task,
        "med-fhir-terminology-tx-batch-check": fn_fhir_tx,
        "med-fhir-uscore-patient-profile": fn_uscore,
        "med-fhir-valueset-expand-membership": fn_valueset,
        "med-fhirpath-deterministic-eval": fn_fhirpath,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_btg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if d.get("events") is None:
            return u.need(tid, ["events"])
        ev = d.get("events")
        if type(ev) is not list:
            return u.inv(tid, "bad_shape")
        if len(ev) == 0:
            return u.inv(tid, "empty")
        if len(ev) > 50:
            return u.inv(tid, "too_many")
        miss = unrev = br = 0
        counts = {}
        for e in ev:
            if type(e) is not dict:
                return u.inv(tid, "bad_event")
            uid = u.str_id(e.get("user_id"), 40)
            if uid is None:
                return u.inv(tid, "bad_event")
            rc = e.get("reason_code")
            if type(rc) is not str or len(rc) > 80:
                return u.inv(tid, "bad_event")
            if rc.strip() == "":
                miss += 1
            a = u.parse_date(e.get("access_date"))
            if a is None:
                return u.inv(tid, "bad_date")
            rr = e.get("review_date")
            if rr is None or rr == "":
                unrev += 1
            else:
                r = u.parse_date(rr)
                if r is None:
                    return u.inv(tid, "bad_date")
                dd = (r - a).days
                if dd < 0 or dd > 3:
                    br += 1
            counts[uid] = counts.get(uid, 0) + 1
        reps = sorted(k for k, v in counts.items() if v > 1)
        return {"task_id": tid, "status": "valid", "total": len(ev), "missing_reason": miss,
                "unreviewed": unrev, "sla_breaches": br,
                "all_reviewed_within_sla": (unrev == 0 and br == 0),
                "repeat_users": reps, "repeat_user_count": len(reps)}

    def fn_render_snoop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = []
        if d.get("roster") is None:
            miss.append("roster")
        if d.get("events") is None:
            miss.append("events")
        if miss:
            return u.need(tid, miss)
        roster = d.get("roster")
        events = d.get("events")
        if type(roster) is not list or type(events) is not list:
            return u.inv(tid, "bad_shape")
        if len(roster) == 0 or len(events) == 0:
            return u.inv(tid, "empty")
        if len(roster) > 50 or len(events) > 50:
            return u.inv(tid, "too_many")
        emp = {}
        for r in roster:
            if type(r) is not dict:
                return u.inv(tid, "bad_roster")
            eid = u.str_id(r.get("id"), 40)
            mrn = u.str_id(r.get("mrn"), 40)
            street = u.str_id(r.get("street"), 80)
            zp = u.str_id(r.get("zip"), 12)
            last = u.str_id(r.get("last"), 80)
            unit = u.str_id(r.get("unit"), 40)
            if eid is None or mrn is None or street is None or zp is None or last is None or unit is None:
                return u.inv(tid, "bad_roster")
            if eid in emp:
                return u.inv(tid, "bad_roster")
            emp[eid] = (mrn, street.lower(), zp, last.lower(), unit)
        counts = {"self": 0, "address": 0, "minor": 0, "vip": 0}
        flagged = []
        for e in events:
            if type(e) is not dict:
                return u.inv(tid, "bad_event")
            eid = u.str_id(e.get("id"), 40)
            if eid is None or eid not in emp:
                return u.inv(tid, "bad_event")
            pmrn = u.str_id(e.get("mrn"), 40)
            plast = u.str_id(e.get("last"), 80)
            pstreet = u.str_id(e.get("street"), 80)
            pzip = u.str_id(e.get("zip"), 12)
            age = u.int_in(e.get("age"), 0, 120)
            vip = e.get("vip")
            unit = u.str_id(e.get("unit"), 40)
            if pmrn is None or plast is None or pstreet is None or pzip is None or age is None or unit is None or type(vip) is not bool:
                return u.inv(tid, "bad_event")
            own_mrn, own_street, own_zip, own_last, own_unit = emp[eid]
            fl = []
            if pmrn == own_mrn:
                fl.append("self")
            if pzip == own_zip or pstreet.lower() == own_street:
                fl.append("address")
            if plast.lower() == own_last and age < 18:
                fl.append("minor")
            if vip and unit != own_unit:
                fl.append("vip")
            if fl:
                for f in fl:
                    counts[f] += 1
                flagged.append({"employee_id": eid, "patient_mrn": pmrn, "flags": sorted(fl)})
        return {"task_id": tid, "status": "valid", "event_count": len(events),
                "flagged_count": len(flagged), "self_count": counts["self"],
                "address_count": counts["address"], "minor_count": counts["minor"],
                "vip_count": counts["vip"], "flags": flagged}

    def fn_render_shift(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if d.get("patients") is None:
            return u.need(tid, ["patients"])
        ps = d.get("patients")
        if type(ps) is not list:
            return u.inv(tid, "bad_shape")
        if len(ps) == 0:
            return u.inv(tid, "empty")
        if len(ps) > 50:
            return u.inv(tid, "too_many")
        bad = []
        for p in ps:
            if type(p) is not dict:
                return u.inv(tid, "bad_row")
            pid = u.str_id(p.get("id"), 40)
            shift = u.int_in(p.get("shift_days"), -3650, 3650)
            od = p.get("orig")
            sd = p.get("shifted")
            if pid is None or shift is None or type(od) is not list or type(sd) is not list:
                return u.inv(tid, "bad_row")
            if len(od) != len(sd) or len(od) == 0 or len(od) > 20:
                return u.inv(tid, "bad_len")
            orig = []
            shif = []
            for x in od:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_date")
                orig.append(dt)
            for x in sd:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_date")
                shif.append(dt)
            off = (shif[0] - orig[0]).days
            ok = (off == shift and off != 0)
            if ok:
                for i in range(1, len(orig)):
                    if (shif[i] - shif[i - 1]).days != (orig[i] - orig[i - 1]).days:
                        ok = False
                        break
            if not ok:
                bad.append(pid)
        return {"task_id": tid, "status": "valid", "patient_count": len(ps),
                "all_consistent": len(bad) == 0, "violations": sorted(bad)}

    def fn_render_kanon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if d.get("records") is None:
            return u.need(tid, ["records"])
        rs = d.get("records")
        if type(rs) is not list:
            return u.inv(tid, "bad_shape")
        if len(rs) == 0:
            return u.inv(tid, "empty")
        if len(rs) > 100:
            return u.inv(tid, "too_many")
        groups = {}
        for r in rs:
            if type(r) is not dict:
                return u.inv(tid, "bad_row")
            z = r.get("zip3")
            if type(z) is not str or len(z) != 3 or not all("0" <= c <= "9" for c in z):
                return u.inv(tid, "bad_row")
            by = u.int_in(r.get("birth_year"), 1900, 2100)
            sex = r.get("sex")
            sens = u.str_id(r.get("sensitive"), 80)
            if by is None or type(sex) is not str or sex not in ("F", "M", "X") or sens is None:
                return u.inv(tid, "bad_row")
            key = (z, by, sex)
            if key not in groups:
                groups[key] = [0, set()]
            groups[key][0] += 1
            groups[key][1].add(sens)
        mk = min(v[0] for v in groups.values())
        ml = min(len(v[1]) for v in groups.values())
        return {"task_id": tid, "status": "valid", "record_count": len(rs),
                "class_count": len(groups), "min_k": mk, "min_l": ml}

    def fn_render_lds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "rows" in d and "rows_csv" in d:
            return u.inv(tid, "bad_shape")
        if d.get("rows") is None and d.get("rows_csv") is None:
            return u.need(tid, ["rows"])
        norm = []
        if d.get("rows_csv") is not None:
            hdr = ("record_id", "full_date", "city", "state", "zip", "age_years", "is_lds", "direct_id")
            rr = u.parse_csv(d.get("rows_csv"), hdr, 50)
            if rr is None:
                return u.inv(tid, "bad_csv")
            for r in rr:
                rid = u.str_id(r[0], 40)
                if rid is None:
                    return u.inv(tid, "bad_row")
                if u.parse_date(r[1]) is None:
                    return u.inv(tid, "bad_date")
                city = u.str_id(r[2], 80)
                st = u.str_id(r[3], 8)
                if city is None or st is None or len(st) != 2 or not all("A" <= c <= "Z" for c in st):
                    return u.inv(tid, "bad_row")
                if u.csv_int(r[4], 0, 99999) is None:
                    return u.inv(tid, "bad_int")
                if u.csv_int(r[5], 0, 120) is None:
                    return u.inv(tid, "bad_int")
                lf = u.csv_bool(r[6])
                if lf is None:
                    return u.inv(tid, "bad_bool")
                di = r[7]
                if len(di) > 80:
                    return u.inv(tid, "bad_row")
                norm.append((rid, di, lf))
        else:
            rows = d.get("rows")
            if type(rows) is not list:
                return u.inv(tid, "bad_shape")
            if len(rows) > 50:
                return u.inv(tid, "too_many")
            for r in rows:
                if type(r) is not dict:
                    return u.inv(tid, "bad_row")
                rid = u.str_id(r.get("record_id"), 40)
                if rid is None:
                    return u.inv(tid, "bad_row")
                if u.parse_date(r.get("full_date")) is None:
                    return u.inv(tid, "bad_date")
                city = u.str_id(r.get("city"), 80)
                st = u.str_id(r.get("state"), 8)
                if city is None or st is None or len(st) != 2 or not all("A" <= c <= "Z" for c in st):
                    return u.inv(tid, "bad_row")
                if u.int_in(r.get("zip"), 0, 99999) is None:
                    return u.inv(tid, "bad_int")
                if u.int_in(r.get("age_years"), 0, 120) is None:
                    return u.inv(tid, "bad_int")
                lf = r.get("is_lds")
                if type(lf) is not bool:
                    return u.inv(tid, "bad_bool")
                di = r.get("direct_id", "")
                if type(di) is not str or len(di) > 80:
                    return u.inv(tid, "bad_row")
                norm.append((rid, di, lf))
        leaks = sorted(x[0] for x in norm if x[1] != "")
        all_lds = all(x[2] for x in norm) if norm else True
        return {"task_id": tid, "status": "valid", "row_count": len(norm),
                "direct_id_leaks": len(leaks), "leak_ids": leaks,
                "all_lds_flagged": all_lds, "clean": (len(leaks) == 0 and all_lds)}

    RENDER_FNS = {
        "med-hipaa-atna-btg-review-sla": fn_render_btg,
        "med-hipaa-audit-log-snoop-anomaly": fn_render_snoop,
        "med-hipaa-date-shift-delta-proof": fn_render_shift,
        "med-hipaa-k-anonymity-l-diversity": fn_render_kanon,
        "med-hipaa-limited-dataset-lds-audit": fn_render_lds,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    def fn_mask(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "log" not in d or d.get("log") is None:
            missing.append("log")
        if missing:
            return u.need(tid, missing)
        log = d.get("log")
        if not isinstance(log, str) or not log.strip() or len(log) > 20000:
            return u.inv(tid, "bad_log")
        preserved = []
        out_lines = []
        for raw_line in log.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if raw_line == "":
                continue
            parts = raw_line.split("|")
            seg = parts[0].strip().upper() if parts else ""
            if seg == "PID":
                for i in (5, 7, 11, 13, 19):
                    if i < len(parts) and parts[i] != "":
                        parts[i] = "***"
            elif seg == "NM1":
                for i in (3, 4, 5, 6, 7, 8, 9):
                    if i < len(parts) and parts[i] != "":
                        parts[i] = "***"
            elif seg == "N3":
                for i in (1, 2):
                    if i < len(parts) and parts[i] != "":
                        parts[i] = "***"
            elif seg == "N4":
                for i in (1, 2, 3, 4):
                    if i < len(parts) and parts[i] != "":
                        parts[i] = "***"
            elif seg == "DMG":
                for i in (1, 2):
                    if i < len(parts) and parts[i] != "":
                        parts[i] = "***"
            elif seg == "MSH":
                if len(parts) > 9 and parts[9] != "":
                    preserved.append("MSH-10=" + parts[9])
            elif seg == "ISA":
                if len(parts) > 9 and parts[9] != "":
                    preserved.append("ISA-09=" + parts[9])
            elif seg == "ERR":
                if len(parts) > 2 and parts[2] != "":
                    preserved.append("ERR-2=" + parts[2])
            out_lines.append("|".join(parts))
        if not out_lines:
            return u.inv(tid, "bad_log")
        return {
            "task_id": tid,
            "status": "valid",
            "masked_log": "\n".join(out_lines),
            "preserved": preserved,
        }

    def fn_table(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("table", "value"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        table = d.get("table")
        value = d.get("value")
        if not isinstance(table, str) or not isinstance(value, str):
            return u.inv(tid, "bad_code")
        if "ref" in d and d.get("ref") is not None and not isinstance(d.get("ref"), str):
            return u.inv(tid, "bad_code")
        table = table.strip()
        value = value.strip()
        if not table or not value or len(table) > 10 or len(value) > 40:
            return u.inv(tid, "bad_code")
        allowed = {
            "0001": ("F", "M", "O", "U", "A", "N"),
            "0002": ("S", "M", "D", "W", "C", "P", "G", "A", "B"),
            "0003": ("A01", "A02", "A03", "A04", "A08", "A11", "A13", "A40"),
            "0078": ("N", "A", "AA", "H", "L", "HH", "LL", "<", ">", "S", "R", "I"),
            "0396": ("LN", "SNM", "SCT", "L", "C4", "C5", "C7", "CAS", "MCD", "MCR", "UC", "UML", "W4"),
        }
        choices = allowed.get(table)
        if choices is None:
            return u.inv(tid, "bad_table")
        if value not in choices:
            return u.inv(tid, "bad_code")
        return {"task_id": tid, "status": "valid", "table": table, "value": value, "ok": True}

    def fn_ack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("msh10", "ack"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        msh10 = d.get("msh10")
        ack = d.get("ack")
        if not isinstance(msh10, str) or not isinstance(ack, str):
            return u.inv(tid, "bad_ack")
        msh10 = msh10.strip()
        if not msh10 or len(msh10) > 40 or len(ack) > 20000:
            return u.inv(tid, "bad_ack")
        code = None
        ctrl = None
        err = None
        norm = ack.replace("\r\n", "\r").replace("\n", "\r")
        for segraw in norm.split("\r"):
            segraw = segraw.strip()
            if not segraw:
                continue
            parts = segraw.split("|")
            if not parts:
                continue
            name = parts[0].strip().upper()
            if name == "MSA":
                if len(parts) > 1:
                    code = parts[1].strip()
                if len(parts) > 2:
                    ctrl = parts[2].strip()
            elif name == "ERR":
                if len(parts) > 2:
                    err = parts[2].strip()
        if code not in ("AA", "AE", "AR"):
            return u.inv(tid, "bad_msa")
        if not ctrl:
            return u.inv(tid, "bad_msa")
        if not err:
            return u.inv(tid, "bad_err")
        ep = err.split("^")
        if len(ep) < 4:
            return u.inv(tid, "bad_err")
        seg = ep[0].strip()
        seq = ep[1].strip()
        fld = ep[2].strip()
        comp = ep[3].strip()
        if not seg or not seq or not fld:
            return u.inv(tid, "bad_err")
        return {
            "task_id": tid,
            "status": "valid",
            "ack_code": code,
            "control_id": ctrl,
            "matched": ctrl == msh10,
            "seg": seg,
            "seq": seq,
            "field": fld,
            "comp": comp,
        }

    def fn_merge(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("event", "pairs"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        ev = d.get("event")
        pairs = d.get("pairs")
        if not isinstance(ev, str) or not isinstance(pairs, str):
            return u.inv(tid, "bad_merge")
        ev = ev.strip().upper()
        if ev not in ("A40", "A34", "A47"):
            return u.inv(tid, "bad_event")
        if len(pairs) > 4000:
            return u.inv(tid, "bad_pairs")
        raw = {}
        for item in pairs.replace("\n", ";").split(";"):
            item = item.strip()
            if not item:
                continue
            if item.count("=") != 1:
                return u.inv(tid, "bad_pairs")
            a, b = item.split("=", 1)
            a = a.strip()
            b = b.strip()
            if not a or not b or len(a) > 40 or len(b) > 40:
                return u.inv(tid, "bad_pairs")
            if a in raw and raw[a] != b:
                return u.inv(tid, "bad_pairs")
            raw[a] = b
        if not raw:
            return u.inv(tid, "bad_pairs")
        mapping = {}
        for a in raw:
            seen = []
            cur = a
            steps = 0
            while cur in raw:
                if cur in seen:
                    return u.inv(tid, "cycle")
                seen.append(cur)
                cur = raw[cur]
                steps += 1
                if steps > 200:
                    return u.inv(tid, "cycle")
            mapping[a] = cur
        return {
            "task_id": tid,
            "status": "valid",
            "event": ev,
            "map": {k: mapping[k] for k in sorted(mapping)},
        }

    def fn_timeline(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "events" not in d or d.get("events") is None:
            return u.need(tid, ["events"])
        raw = d.get("events")
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 8000:
            return u.inv(tid, "bad_events")
        items = []
        for chunk in raw.replace("\r", ";").replace("\n", ";").split(";"):
            chunk = chunk.strip()
            if not chunk:
                continue
            if chunk.count("|") != 1:
                return u.inv(tid, "bad_event")
            ds, ev = chunk.split("|", 1)
            ds = ds.strip()
            ev = ev.strip().upper()
            dt = u.parse_date(ds)
            if dt is None:
                return u.inv(tid, "bad_date")
            if ev not in ("A01", "A02", "A03", "A04", "A08", "A11", "A13"):
                return u.inv(tid, "bad_event")
            items.append((dt, ev, len(items)))
        if not items:
            return u.inv(tid, "bad_events")
        items.sort(key=lambda x: (x[0], x[2]))
        state = "PRE"
        flags = []
        timeline = []
        for dt, ev, idx in items:
            if ev == "A01":
                if state != "PRE":
                    return u.inv(tid, "bad_transition")
                state = "ADMITTED"
            elif ev == "A04":
                if state != "PRE":
                    return u.inv(tid, "bad_transition")
                state = "PRE"
            elif ev == "A08":
                if state not in ("PRE", "ADMITTED"):
                    return u.inv(tid, "bad_transition")
            elif ev == "A02":
                if state != "ADMITTED":
                    return u.inv(tid, "bad_transition")
            elif ev == "A03":
                if state != "ADMITTED":
                    return u.inv(tid, "bad_transition")
                state = "DISCHARGED"
            elif ev == "A11":
                if state != "ADMITTED":
                    return u.inv(tid, "orphan_a11")
                state = "PRE"
                if "cancel" not in flags:
                    flags.append("cancel")
            elif ev == "A13":
                if state != "DISCHARGED":
                    return u.inv(tid, "bad_transition")
                state = "ADMITTED"
            timeline.append({"date": dt.isoformat(), "event": ev})
        return {
            "task_id": tid,
            "status": "valid",
            "timeline": timeline,
            "final_state": state,
            "flags": sorted(flags),
        }

    RENDER_FNS = {
        "med-hl7-phi-mask-log-sanitizer": fn_mask,
        "med-hl7-table-0396-0078-dict-lint": fn_table,
        "med-hl7v2-ack-msa-err-correlator": fn_ack,
        "med-hl7v2-adt-mrg-patient-merge": fn_merge,
        "med-hl7v2-adt-state-timeline-check": fn_timeline,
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
