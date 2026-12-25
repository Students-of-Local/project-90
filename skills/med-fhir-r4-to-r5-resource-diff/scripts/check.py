#!/usr/bin/env python3
"""Clean-room independent verifier for med-fhir-r4-to-r5-resource-diff."""
from __future__ import annotations
import re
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
    def fn_check_fhir_diff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        mp = {
            "MedicationRequest": {"medicationCodeableConcept": "medication", "medicationReference": "medication"},
            "Encounter": {"period": "actualPeriod"},
        }
        res = d.get("res")
        if type(res) is not str or res not in mp:
            return u.inv(tid, "bad_res")
        old = d.get("old")
        new = d.get("new")
        if type(old) is not str or type(new) is not str:
            return u.inv(tid, "bad_map")
        if mp[res].get(old) != new:
            return u.inv(tid, "bad_map")
        v4 = u.str_id(d.get("v4"), 80)
        v5 = u.str_id(d.get("v5"), 80)
        if v4 is None or v5 is None or v4 != v5:
            return u.inv(tid, "bad_val")
        return {"task_id": tid, "status": "valid", "res": res, "rename_ok": True, "preserved": True}

    def fn_check_slot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        sched = u.str_id(d.get("sched"), 40)
        if sched is None:
            return u.inv(tid, "bad_sched")
        hs = u.parse_date(d.get("hs"))
        he = u.parse_date(d.get("he"))
        if hs is None or he is None or not (hs < he):
            return u.inv(tid, "bad_hor")
        slots = d.get("slots")
        if type(slots) is not list or len(slots) < 1 or len(slots) > 20:
            return u.inv(tid, "bad_slot")
        seen = []
        rows = []
        for s in slots:
            if type(s) is not dict:
                return u.inv(tid, "bad_slot")
            sid = u.str_id(s.get("id"), 40)
            if sid is None:
                return u.inv(tid, "bad_slot")
            if sid in seen:
                return u.inv(tid, "bad_slot")
            busy = s.get("busy")
            if type(busy) is not bool:
                return u.inv(tid, "bad_slot")
            st = u.parse_date(s.get("start"))
            en = u.parse_date(s.get("end"))
            if st is None or en is None:
                return u.inv(tid, "bad_time")
            if not (st < en):
                return u.inv(tid, "bad_time")
            if st < hs or en > he:
                return u.inv(tid, "bad_time")
            seen.append(sid)
            rows.append((st, en, busy))
        for i in range(len(rows)):
            for j in range(len(rows)):
                if j <= i:
                    continue
                x = rows[i]
                y = rows[j]
                if x[2] is True and y[2] is True and x[0] < y[1] and y[0] < x[1]:
                    return u.inv(tid, "bad_over")
        appts = d.get("appts")
        if type(appts) is not list or len(appts) < 1 or len(appts) > 20:
            return u.inv(tid, "bad_ref")
        for x in appts:
            if type(x) is not str:
                return u.inv(tid, "bad_ref")
            if x not in seen:
                return u.inv(tid, "bad_ref")
        nb = 0
        for it in rows:
            if it[2]:
                nb += 1
        return {"task_id": tid, "status": "valid", "sched": sched, "slots": len(rows), "busy": nb, "refs": len(appts)}

    def fn_check_search(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        res = u.str_id(d.get("res"), 40)
        if res is None:
            return u.inv(tid, "bad_res")
        q = d.get("q")
        if type(q) is not str or len(q) < 1 or len(q) > 300:
            return u.inv(tid, "bad_q")
        for ch in q:
            if ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_q")
        parts = q.split("&")
        if len(parts) > 20:
            return u.inv(tid, "bad_q")

        def ident(x):
            if not x:
                return False
            h = x[0]
            if not ("A" <= h <= "Z" or "a" <= h <= "z" or h == "_"):
                return False
            for c in x[1:]:
                if not ("A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9" or c == "_"):
                    return False
            return True

        prefixes = ("eq", "ne", "gt", "lt", "ge", "le", "sa", "eb")
        out = []
        for part in parts:
            if part.count("=") != 1:
                return u.inv(tid, "bad_q")
            name, val = part.split("=", 1)
            if not name or not val:
                return u.inv(tid, "bad_q")
            if name.startswith("_"):
                if name != "_include" and name != "_revinclude":
                    return u.inv(tid, "bad_name")
                kv = val.split(":")
                if len(kv) != 2:
                    return u.inv(tid, "bad_val")
                if not ident(kv[0]) or not ident(kv[1]):
                    return u.inv(tid, "bad_val")
                out.append({"k": "inc", "n": name, "m": "", "p": "", "v": val})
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
                        if not ident(b) or not t:
                            return u.inv(tid, "bad_name")
                        if not ("A" <= t[0] <= "Z"):
                            return u.inv(tid, "bad_name")
                        for c in t[1:]:
                            if not ("A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9"):
                                return u.inv(tid, "bad_name")
                    else:
                        if not ident(seg):
                            return u.inv(tid, "bad_name")
                out.append({"k": "chain", "n": name, "m": "", "p": "", "v": val})
            else:
                if ":" in name:
                    nc = name.split(":")
                    if len(nc) != 2:
                        return u.inv(tid, "bad_name")
                    base, mod = nc
                    if mod != "exact" and mod != "contains" and mod != "not":
                        return u.inv(tid, "bad_mod")
                else:
                    base = name
                    mod = ""
                if not ident(base):
                    return u.inv(tid, "bad_name")
                if base.lower().endswith("date"):
                    if mod != "":
                        return u.inv(tid, "bad_mod")
                    if len(val) >= 2 and ("A" <= val[0] <= "Z" or "a" <= val[0] <= "z"):
                        pre = val[:2]
                        if pre not in prefixes:
                            return u.inv(tid, "bad_pre")
                        rest = val[2:]
                    else:
                        pre = "eq"
                        rest = val
                    if u.parse_date(rest) is None:
                        return u.inv(tid, "bad_date")
                    out.append({"k": "date", "n": base, "m": mod, "p": pre, "v": rest})
                else:
                    if val.count("|") > 1:
                        return u.inv(tid, "bad_val")
                    if "|" in val:
                        sysv, code = val.split("|", 1)
                        if not sysv or not code:
                            return u.inv(tid, "bad_val")
                    out.append({"k": "token", "n": base, "m": mod, "p": "", "v": val})
        return {"task_id": tid, "status": "valid", "res": res, "n": len(out), "ast": out}

    def fn_check_sd(tid, d, u):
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
            if len(bm) < 1 or len(bm) > 2:
                return u.inv(tid, "bad_card")
            for c in bm:
                if not ("0" <= c <= "9"):
                    return u.inv(tid, "bad_card")
            bmax = int(bm)
        if dm == "*":
            dmax = None
        else:
            if len(dm) < 1 or len(dm) > 2:
                return u.inv(tid, "bad_card")
            for c in dm:
                if not ("0" <= c <= "9"):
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
        if type(bind) is not str or (bind != "required" and bind != "preferred" and bind != "example"):
            return u.inv(tid, "bad_bind")
        url = d.get("url")
        if type(url) is not str or len(url) > 150 or url != url.strip():
            return u.inv(tid, "bad_url")
        for ch in url:
            if ord(ch) < 33 or ord(ch) == 127:
                return u.inv(tid, "bad_url")
        if bind == "required" and not (url.startswith("http://") or url.startswith("https://")):
            return u.inv(tid, "bad_url")
        return {"task_id": tid, "status": "valid", "el": el, "narrow": True, "ms": ms, "bind": bind}

    def fn_check_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        nt = d.get("nt")
        if type(nt) is not str or (nt != "handshake" and nt != "heartbeat" and nt != "event"):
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
                    expect = expect + 1
                elif y < expect:
                    return u.inv(tid, "bad_seq")
                else:
                    return u.inv(tid, "bad_gap")
            if expect - 1 > ev:
                return u.inv(tid, "bad_seq")
            if expect - 1 < ev:
                return u.inv(tid, "bad_gap")
        return {"task_id": tid, "status": "valid", "nt": nt, "ev": ev, "gaps": 0, "mono": True}

    CHECK_FNS = {
        "med-fhir-r4-to-r5-resource-diff": fn_check_fhir_diff,
        "med-fhir-schedule-slot-appointment": fn_check_slot,
        "med-fhir-search-query-string-parse": fn_check_search,
        "med-fhir-structuredefinition-lint": fn_check_sd,
        "med-fhir-subscription-topic-event": fn_check_sub,
    }
    return CHECK_FNS


def _init_b1():
    def chk_fhir_task(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        req = ("status", "prev_status", "business_status", "focus_ref")
        missing = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        status = d.get("status")
        prev = d.get("prev_status")
        business = d.get("business_status")
        focus = d.get("focus_ref")
        if not (isinstance(status, str) and isinstance(prev, str) and isinstance(business, str) and isinstance(focus, str)):
            return u.inv(tid, "INVALID")
        allowed = {"requested": ("accepted", "rejected"), "accepted": ("in-progress", "rejected"), "in-progress": ("completed", "rejected")}
        if prev not in allowed or status not in allowed[prev]:
            return u.inv(tid, "INVALID")
        if business not in ("active", "completed", "entered-in-error", "in-progress", "abandoned", "on-hold", "failed", "planned", "unknown", "cancelled"):
            return u.inv(tid, "INVALID")
        if not focus.startswith("ServiceRequest/") or len(focus) <= 15:
            return u.inv(tid, "INVALID")
        p1, p2 = d.get("period_start"), d.get("period_end")
        if p1 is not None or p2 is not None:
            if not isinstance(p1, str) or not isinstance(p2, str):
                return u.inv(tid, "INVALID")
            d1, d2 = u.parse_date(p1), u.parse_date(p2)
            if d1 is None or d2 is None or d1 > d2:
                return u.inv(tid, "INVALID")
        return {"task_id": tid, "status": "valid", "task_status": status, "transition": prev + ">" + status, "focus_ref": focus}

    def chk_fhir_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        missing = []
        for k in ("entries", "known"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        entries = d.get("entries")
        known = d.get("known")
        if not isinstance(entries, list) or not isinstance(known, list) or len(entries) == 0:
            return u.inv(tid, "INVALID")
        known_set = set()
        for item in known:
            if not isinstance(item, str) or item == "":
                return u.inv(tid, "INVALID")
            known_set.add(item)
        out = []
        for pair in entries:
            if not isinstance(pair, list) or len(pair) != 2:
                return u.inv(tid, "INVALID")
            system, code = pair[0], pair[1]
            if not isinstance(system, str) or not isinstance(code, str) or not system or not code:
                return u.inv(tid, "INVALID")
            found = (system + "|" + code) in known_set
            out.append({"system": system, "code": code, "valid": found, "message": "" if found else "unknown code"})
        return {"task_id": tid, "status": "valid", "results": out}

    def chk_uscore(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        req = ("identifier", "name", "gender", "birthDate", "race", "ethnicity", "birthsex")
        missing = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == "") or (isinstance(v, (dict, list)) and len(v) == 0):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        identifier = d.get("identifier")
        name = d.get("name")
        if not isinstance(identifier, dict) or not isinstance(name, dict):
            return u.inv(tid, "INVALID")
        system = identifier.get("system")
        value = identifier.get("value")
        if not isinstance(system, str) or not isinstance(value, str) or not system or not value:
            return u.inv(tid, "INVALID")
        family = name.get("family")
        given = name.get("given")
        if not isinstance(family, str) or family == "":
            return u.inv(tid, "INVALID")
        if isinstance(given, str):
            if given == "":
                return u.inv(tid, "INVALID")
        elif isinstance(given, list) and len(given) > 0:
            for g in given:
                if not isinstance(g, str) or g == "":
                    return u.inv(tid, "INVALID")
        else:
            return u.inv(tid, "INVALID")
        gender = d.get("gender")
        birth = d.get("birthDate")
        if not isinstance(gender, str) or gender not in ("male", "female", "other", "unknown"):
            return u.inv(tid, "INVALID")
        if not isinstance(birth, str) or u.parse_date(birth) is None:
            return u.inv(tid, "INVALID")
        race, eth, bs = d.get("race"), d.get("ethnicity"), d.get("birthsex")
        if not isinstance(race, str) or not isinstance(eth, str) or not isinstance(bs, str):
            return u.inv(tid, "INVALID")
        if race not in ("2106-3", "2054-5", "2028-9", "2076-8", "1002-5", "2131-1"):
            return u.inv(tid, "INVALID")
        if eth not in ("2186-5", "2135-2") or bs not in ("F", "M", "UNK"):
            return u.inv(tid, "INVALID")
        return {"task_id": tid, "status": "valid", "profile": "us-core-patient-6.1", "gender": gender, "birthDate": birth}

    def chk_valueset(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        missing = []
        for k in ("cs", "inc"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cs = d.get("cs")
        inc = d.get("inc")
        exc = d.get("exc")
        if not isinstance(cs, list) or len(cs) == 0 or not isinstance(inc, dict):
            return u.inv(tid, "INVALID")
        if exc is not None and not isinstance(exc, dict):
            return u.inv(tid, "INVALID")
        table = {}
        for row in cs:
            if not isinstance(row, dict):
                return u.inv(tid, "INVALID")
            code = row.get("code")
            if not isinstance(code, str) or not code or code in table:
                return u.inv(tid, "INVALID")
            par = row.get("parent", "")
            if par is None:
                par = ""
            if not isinstance(par, str):
                return u.inv(tid, "INVALID")
            table[code] = row
        def apply_filter(flt):
            if not isinstance(flt, dict):
                return None
            matched = set()
            lst = flt.get("codes")
            if lst is not None:
                if not isinstance(lst, list):
                    return None
                for c in lst:
                    if not isinstance(c, str):
                        return None
                    matched.add(c)
            root = flt.get("isa")
            if root is not None:
                if not isinstance(root, str):
                    return None
                for c in table:
                    walk = c
                    visited = set()
                    while isinstance(walk, str) and walk:
                        if walk == root:
                            matched.add(c)
                            break
                        if walk in visited:
                            break
                        visited.add(walk)
                        nxt = table.get(walk, {}).get("parent", "")
                        walk = nxt if isinstance(nxt, str) else ""
            key, pattern = flt.get("prop"), flt.get("regex")
            if key is not None or pattern is not None:
                if not isinstance(key, str) or not isinstance(pattern, str) or not key or not pattern:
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
                nfa = _compile_linear_regex(pattern)
                if nfa is None:
                    return None
                for c, row in table.items():
                    v = row.get(key)
                    if isinstance(v, str) and _nfa_search(nfa, v):
                        matched.add(c)
            return matched
        left = apply_filter(inc)
        if left is None:
            return u.inv(tid, "INVALID")
        right = set() if exc is None else apply_filter(exc)
        if right is None:
            return u.inv(tid, "INVALID")
        expansion = sorted(left - right)
        return {"task_id": tid, "status": "valid", "expansion": expansion, "count": len(expansion)}

    def chk_fhirpath(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID")
        missing = []
        for k in ("resource", "expr"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        resource = d.get("resource")
        expression = d.get("expr")
        if not isinstance(resource, dict) or not isinstance(expression, str) or expression.strip() == "":
            return u.inv(tid, "INVALID")
        try:
            rx = re.compile(r"\s*(?:(\d+)|'([^']*)'|\"([^\"]*)\"|(\$this|[A-Za-z_][A-Za-z0-9_]*)|(<=|>=|!=|=|<|>|\(|\)|\.))")
            tokens, cursor = [], 0
            while cursor < len(expression):
                hit = rx.match(expression, cursor)
                if not hit:
                    if expression[cursor:].strip() == "":
                        break
                    raise ValueError
                if hit.group(1) is not None:
                    tokens.append(("num", int(hit.group(1))))
                elif hit.group(2) is not None:
                    tokens.append(("str", hit.group(2)))
                elif hit.group(3) is not None:
                    tokens.append(("str", hit.group(3)))
                elif hit.group(4) is not None:
                    tokens.append(("id", hit.group(4)))
                else:
                    tokens.append(("op", hit.group(5)))
                cursor = hit.end()
            if not tokens:
                raise ValueError
            at = [0]
            def peek():
                return tokens[at[0]] if at[0] < len(tokens) else None
            def take():
                tok = peek()
                if tok is None:
                    raise ValueError
                at[0] += 1
                return tok
            def parse_atom():
                kind, val = take()
                if kind in ("num", "str"):
                    return ("lit", val)
                if kind == "op" and val == "(":
                    node = parse_expr()
                    if take() != ("op", ")"):
                        raise ValueError
                    return node
                if kind == "id":
                    if val == "true":
                        return ("lit", True)
                    if val == "false":
                        return ("lit", False)
                    if val == "$this":
                        return ("this",)
                    if val in ("XOR", "implies", "or"):
                        raise ValueError
                    return ("path", val)
                raise ValueError
            def parse_chain():
                node = parse_atom()
                while peek() == ("op", "."):
                    take()
                    meth = take()
                    if meth[0] != "id" or meth[1] not in ("exists", "empty", "count", "where", "all"):
                        raise ValueError
                    name = meth[1]
                    if take() != ("op", "("):
                        raise ValueError
                    arg = parse_expr() if name in ("where", "all") else None
                    if take() != ("op", ")"):
                        raise ValueError
                    node = ("call", node, name, arg)
                return node
            def parse_cmp():
                node = parse_chain()
                tok = peek()
                if tok is not None and tok[0] == "op" and tok[1] in ("=", "!=", "<", ">", "<=", ">="):
                    op = take()[1]
                    node = ("bin", op, node, parse_chain())
                return node
            def parse_xor():
                node = parse_cmp()
                while peek() == ("id", "XOR"):
                    take()
                    node = ("bin", "XOR", node, parse_cmp())
                return node
            def parse_imp():
                node = parse_xor()
                while peek() == ("id", "implies"):
                    take()
                    node = ("bin", "implies", node, parse_xor())
                return node
            def parse_expr():
                return parse_imp()
            tree = parse_expr()
            if at[0] != len(tokens):
                raise ValueError
            def listify(v):
                if v is None:
                    return []
                return v if isinstance(v, list) else [v]
            def scalar(v):
                if isinstance(v, list):
                    if len(v) == 0:
                        return None
                    if len(v) == 1:
                        return v[0]
                return v
            def truthy(v):
                if isinstance(v, bool):
                    return v
                if isinstance(v, list):
                    if len(v) == 0:
                        return False
                    if len(v) == 1 and isinstance(v[0], bool):
                        return v[0]
                    return True
                if isinstance(v, int):
                    return v != 0
                if v is None:
                    return False
                return bool(v)
            def calc(node, ctx):
                tag = node[0]
                if tag == "lit":
                    return node[1]
                if tag == "this":
                    return [ctx] if ctx is not None else []
                if tag == "path":
                    if not isinstance(ctx, dict):
                        return []
                    val = ctx.get(node[1], None)
                    if val is None:
                        return []
                    return list(val) if isinstance(val, list) else [val]
                if tag == "call":
                    items = listify(calc(node[1], ctx))
                    meth = node[2]
                    if meth == "exists":
                        return len(items) > 0
                    if meth == "empty":
                        return len(items) == 0
                    if meth == "count":
                        return len(items)
                    if meth == "where":
                        kept = []
                        for item in items:
                            if truthy(calc(node[3], item)):
                                kept.append(item)
                        return kept
                    if meth == "all":
                        for item in items:
                            if not truthy(calc(node[3], item)):
                                return False
                        return True
                    raise ValueError
                if tag == "bin":
                    op = node[1]
                    if op == "implies":
                        if not truthy(calc(node[2], ctx)):
                            return True
                        return truthy(calc(node[3], ctx))
                    if op == "XOR":
                        return truthy(calc(node[2], ctx)) != truthy(calc(node[3], ctx))
                    left = scalar(calc(node[2], ctx))
                    right = scalar(calc(node[3], ctx))
                    if op == "=":
                        return left == right
                    if op == "!=":
                        return left != right
                    if left is None or right is None:
                        return False
                    try:
                        if op == "<":
                            return left < right
                        if op == ">":
                            return left > right
                        if op == "<=":
                            return left <= right
                        if op == ">=":
                            return left >= right
                    except Exception:
                        return False
                raise ValueError
            return {"task_id": tid, "status": "valid", "result": truthy(calc(tree, resource))}
        except Exception:
            return u.inv(tid, "INVALID")

    CHECK_FNS = {
        "med-fhir-task-servicerequest-loop": chk_fhir_task,
        "med-fhir-terminology-tx-batch-check": chk_fhir_tx,
        "med-fhir-uscore-patient-profile": chk_uscore,
        "med-fhir-valueset-expand-membership": chk_valueset,
        "med-fhirpath-deterministic-eval": chk_fhirpath,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_btg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        raw = d.get("events")
        if raw is None:
            return u.need(tid, ["events"])
        if type(raw) is not list:
            return u.inv(tid, "bad_shape")
        n = len(raw)
        if n == 0:
            return u.inv(tid, "empty")
        if n > 50:
            return u.inv(tid, "too_many")
        missing_reason = unreviewed = sla_breaches = 0
        per_user = {}
        for item in raw:
            if type(item) is not dict:
                return u.inv(tid, "bad_event")
            user_id = u.str_id(item.get("user_id"), 40)
            reason = item.get("reason_code")
            if user_id is None or type(reason) is not str or len(reason) > 80:
                return u.inv(tid, "bad_event")
            if reason.strip() == "":
                missing_reason += 1
            access = u.parse_date(item.get("access_date"))
            if access is None:
                return u.inv(tid, "bad_date")
            review_raw = item.get("review_date")
            if review_raw is None or review_raw == "":
                unreviewed += 1
            else:
                review = u.parse_date(review_raw)
                if review is None:
                    return u.inv(tid, "bad_date")
                delta = (review - access).days
                if delta < 0 or delta > 3:
                    sla_breaches += 1
            per_user[user_id] = per_user.get(user_id, 0) + 1
        repeat = []
        for uid in sorted(per_user):
            if per_user[uid] >= 2:
                repeat.append(uid)
        return {"task_id": tid, "status": "valid", "total": n, "missing_reason": missing_reason,
                "unreviewed": unreviewed, "sla_breaches": sla_breaches,
                "all_reviewed_within_sla": (unreviewed == 0 and sla_breaches == 0),
                "repeat_users": repeat, "repeat_user_count": len(repeat)}

    def fn_check_snoop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        missing = []
        if d.get("roster") is None:
            missing.append("roster")
        if d.get("events") is None:
            missing.append("events")
        if missing:
            return u.need(tid, missing)
        roster = d.get("roster")
        events = d.get("events")
        if type(roster) is not list or type(events) is not list:
            return u.inv(tid, "bad_shape")
        if not roster or not events:
            return u.inv(tid, "empty")
        if len(roster) > 50 or len(events) > 50:
            return u.inv(tid, "too_many")
        staff = {}
        for row in roster:
            if type(row) is not dict:
                return u.inv(tid, "bad_roster")
            eid = u.str_id(row.get("id"), 40)
            mrn = u.str_id(row.get("mrn"), 40)
            street = u.str_id(row.get("street"), 80)
            zp = u.str_id(row.get("zip"), 12)
            last = u.str_id(row.get("last"), 80)
            unit = u.str_id(row.get("unit"), 40)
            if eid is None or mrn is None or street is None or zp is None or last is None or unit is None or eid in staff:
                return u.inv(tid, "bad_roster")
            staff[eid] = (mrn, street.lower(), zp, last.lower(), unit)
        totals = {"self": 0, "address": 0, "minor": 0, "vip": 0}
        out_flags = []
        for ev in events:
            if type(ev) is not dict:
                return u.inv(tid, "bad_event")
            eid = u.str_id(ev.get("id"), 40)
            if eid is None or eid not in staff:
                return u.inv(tid, "bad_event")
            pmrn = u.str_id(ev.get("mrn"), 40)
            plast = u.str_id(ev.get("last"), 80)
            pstreet = u.str_id(ev.get("street"), 80)
            pzip = u.str_id(ev.get("zip"), 12)
            age = u.int_in(ev.get("age"), 0, 120)
            vip = ev.get("vip")
            unit = u.str_id(ev.get("unit"), 40)
            if pmrn is None or plast is None or pstreet is None or pzip is None or age is None or unit is None or type(vip) is not bool:
                return u.inv(tid, "bad_event")
            own_mrn, own_street, own_zip, own_last, own_unit = staff[eid]
            hits = []
            if pmrn == own_mrn:
                hits.append("self")
            if pzip == own_zip or pstreet.lower() == own_street:
                hits.append("address")
            if plast.lower() == own_last and age < 18:
                hits.append("minor")
            if vip and unit != own_unit:
                hits.append("vip")
            if hits:
                for h in hits:
                    totals[h] += 1
                out_flags.append({"employee_id": eid, "patient_mrn": pmrn, "flags": sorted(hits)})
        return {"task_id": tid, "status": "valid", "event_count": len(events),
                "flagged_count": len(out_flags), "self_count": totals["self"],
                "address_count": totals["address"], "minor_count": totals["minor"],
                "vip_count": totals["vip"], "flags": out_flags}

    def fn_check_shift(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        raw = d.get("patients")
        if raw is None:
            return u.need(tid, ["patients"])
        if type(raw) is not list:
            return u.inv(tid, "bad_shape")
        if len(raw) == 0:
            return u.inv(tid, "empty")
        if len(raw) > 50:
            return u.inv(tid, "too_many")
        violations = []
        for row in raw:
            if type(row) is not dict:
                return u.inv(tid, "bad_row")
            pid = u.str_id(row.get("id"), 40)
            shift = u.int_in(row.get("shift_days"), -3650, 3650)
            a = row.get("orig")
            b = row.get("shifted")
            if pid is None or shift is None or type(a) is not list or type(b) is not list:
                return u.inv(tid, "bad_row")
            if len(a) != len(b) or len(a) < 1 or len(a) > 20:
                return u.inv(tid, "bad_len")
            da = []
            db = []
            for x in a:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_date")
                da.append(dt)
            for x in b:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_date")
                db.append(dt)
            offset = (db[0] - da[0]).days
            consistent = offset == shift and offset != 0
            if consistent:
                for i in range(1, len(da)):
                    if (db[i] - db[i - 1]).days != (da[i] - da[i - 1]).days:
                        consistent = False
                        break
            if not consistent:
                violations.append(pid)
        return {"task_id": tid, "status": "valid", "patient_count": len(raw),
                "all_consistent": len(violations) == 0, "violations": sorted(violations)}

    def fn_check_kanon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        raw = d.get("records")
        if raw is None:
            return u.need(tid, ["records"])
        if type(raw) is not list:
            return u.inv(tid, "bad_shape")
        if len(raw) == 0:
            return u.inv(tid, "empty")
        if len(raw) > 100:
            return u.inv(tid, "too_many")
        classes = {}
        for rec in raw:
            if type(rec) is not dict:
                return u.inv(tid, "bad_row")
            z = rec.get("zip3")
            if type(z) is not str or len(z) != 3 or not all("0" <= c <= "9" for c in z):
                return u.inv(tid, "bad_row")
            by = u.int_in(rec.get("birth_year"), 1900, 2100)
            sex = rec.get("sex")
            sens = u.str_id(rec.get("sensitive"), 80)
            if by is None or type(sex) is not str or sex not in ("F", "M", "X") or sens is None:
                return u.inv(tid, "bad_row")
            key = (z, by, sex)
            if key not in classes:
                classes[key] = [0, set()]
            classes[key][0] += 1
            classes[key][1].add(sens)
        min_k = min(v[0] for v in classes.values())
        min_l = min(len(v[1]) for v in classes.values())
        return {"task_id": tid, "status": "valid", "record_count": len(raw),
                "class_count": len(classes), "min_k": min_k, "min_l": min_l}

    def fn_check_lds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "rows" in d and "rows_csv" in d:
            return u.inv(tid, "bad_shape")
        if d.get("rows") is None and d.get("rows_csv") is None:
            return u.need(tid, ["rows"])
        parsed = []
        if d.get("rows_csv") is not None:
            header = ("record_id", "full_date", "city", "state", "zip", "age_years", "is_lds", "direct_id")
            rows = u.parse_csv(d.get("rows_csv"), header, 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                rid = u.str_id(row[0], 40)
                if rid is None:
                    return u.inv(tid, "bad_row")
                if u.parse_date(row[1]) is None:
                    return u.inv(tid, "bad_date")
                city = u.str_id(row[2], 80)
                state = u.str_id(row[3], 8)
                if city is None or state is None or len(state) != 2 or not all("A" <= c <= "Z" for c in state):
                    return u.inv(tid, "bad_row")
                if u.csv_int(row[4], 0, 99999) is None or u.csv_int(row[5], 0, 120) is None:
                    return u.inv(tid, "bad_int")
                flag = u.csv_bool(row[6])
                if flag is None:
                    return u.inv(tid, "bad_bool")
                direct = row[7]
                if len(direct) > 80:
                    return u.inv(tid, "bad_row")
                parsed.append((rid, direct, flag))
        else:
            rows = d.get("rows")
            if type(rows) is not list:
                return u.inv(tid, "bad_shape")
            if len(rows) > 50:
                return u.inv(tid, "too_many")
            for row in rows:
                if type(row) is not dict:
                    return u.inv(tid, "bad_row")
                rid = u.str_id(row.get("record_id"), 40)
                if rid is None:
                    return u.inv(tid, "bad_row")
                if u.parse_date(row.get("full_date")) is None:
                    return u.inv(tid, "bad_date")
                city = u.str_id(row.get("city"), 80)
                state = u.str_id(row.get("state"), 8)
                if city is None or state is None or len(state) != 2 or not all("A" <= c <= "Z" for c in state):
                    return u.inv(tid, "bad_row")
                if u.int_in(row.get("zip"), 0, 99999) is None or u.int_in(row.get("age_years"), 0, 120) is None:
                    return u.inv(tid, "bad_int")
                flag = row.get("is_lds")
                if type(flag) is not bool:
                    return u.inv(tid, "bad_bool")
                direct = row.get("direct_id", "")
                if type(direct) is not str or len(direct) > 80:
                    return u.inv(tid, "bad_row")
                parsed.append((rid, direct, flag))
        leak_ids = sorted(x[0] for x in parsed if x[1] != "")
        all_lds = all(x[2] for x in parsed) if parsed else True
        return {"task_id": tid, "status": "valid", "row_count": len(parsed),
                "direct_id_leaks": len(leak_ids), "leak_ids": leak_ids,
                "all_lds_flagged": all_lds, "clean": (len(leak_ids) == 0 and all_lds)}

    CHECK_FNS = {
        "med-hipaa-atna-btg-review-sla": fn_check_btg,
        "med-hipaa-audit-log-snoop-anomaly": fn_check_snoop,
        "med-hipaa-date-shift-delta-proof": fn_check_shift,
        "med-hipaa-k-anonymity-l-diversity": fn_check_kanon,
        "med-hipaa-limited-dataset-lds-audit": fn_check_lds,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    def chk_mask(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "log" not in d or d.get("log") is None:
            return u.need(tid, ["log"])
        text = d.get("log")
        if not isinstance(text, str) or len(text.strip()) == 0 or len(text) > 20000:
            return u.inv(tid, "bad_log")
        kept = []
        lines = []
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if line == "":
                continue
            cells = line.split("|")
            tag = cells[0].strip().upper() if cells else ""
            masks = {
                "PID": (5, 7, 11, 13, 19),
                "NM1": (3, 4, 5, 6, 7, 8, 9),
                "N3": (1, 2),
                "N4": (1, 2, 3, 4),
                "DMG": (1, 2),
            }
            if tag in masks:
                for idx in masks[tag]:
                    if idx < len(cells) and cells[idx] != "":
                        cells[idx] = "***"
            elif tag == "MSH" and len(cells) > 9 and cells[9] != "":
                kept.append("MSH-10=" + cells[9])
            elif tag == "ISA" and len(cells) > 9 and cells[9] != "":
                kept.append("ISA-09=" + cells[9])
            elif tag == "ERR" and len(cells) > 2 and cells[2] != "":
                kept.append("ERR-2=" + cells[2])
            lines.append("|".join(cells))
        if len(lines) == 0:
            return u.inv(tid, "bad_log")
        return {
            "task_id": tid,
            "status": "valid",
            "masked_log": "\n".join(lines),
            "preserved": kept,
        }

    def chk_table(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("table", "value"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        t = d.get("table")
        v = d.get("value")
        if not isinstance(t, str) or not isinstance(v, str):
            return u.inv(tid, "bad_code")
        if "ref" in d and d.get("ref") is not None and not isinstance(d.get("ref"), str):
            return u.inv(tid, "bad_code")
        t = t.strip()
        v = v.strip()
        if len(t) == 0 or len(v) == 0 or len(t) > 10 or len(v) > 40:
            return u.inv(tid, "bad_code")
        tables = {
            "0001": ("F", "M", "O", "U", "A", "N"),
            "0002": ("S", "M", "D", "W", "C", "P", "G", "A", "B"),
            "0003": ("A01", "A02", "A03", "A04", "A08", "A11", "A13", "A40"),
            "0078": ("N", "A", "AA", "H", "L", "HH", "LL", "<", ">", "S", "R", "I"),
            "0396": ("LN", "SNM", "SCT", "L", "C4", "C5", "C7", "CAS", "MCD", "MCR", "UC", "UML", "W4"),
        }
        if t not in tables:
            return u.inv(tid, "bad_table")
        if v not in tables[t]:
            return u.inv(tid, "bad_code")
        return {"task_id": tid, "status": "valid", "table": t, "value": v, "ok": True}

    def chk_ack(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for key in ("msh10", "ack"):
            if key not in d or d.get(key) is None:
                missing.append(key)
        if missing:
            return u.need(tid, missing)
        out_id = d.get("msh10")
        body = d.get("ack")
        if not isinstance(out_id, str) or not isinstance(body, str):
            return u.inv(tid, "bad_ack")
        out_id = out_id.strip()
        if len(out_id) == 0 or len(out_id) > 40 or len(body) > 20000:
            return u.inv(tid, "bad_ack")
        ack_code = None
        echoed = None
        location = None
        for record in body.replace("\r\n", "\r").replace("\n", "\r").split("\r"):
            record = record.strip()
            if not record:
                continue
            fields = record.split("|")
            if not fields:
                continue
            sid = fields[0].strip().upper()
            if sid == "MSA":
                if len(fields) > 1:
                    ack_code = fields[1].strip()
                if len(fields) > 2:
                    echoed = fields[2].strip()
            elif sid == "ERR" and len(fields) > 2:
                location = fields[2].strip()
        if ack_code not in ("AA", "AE", "AR"):
            return u.inv(tid, "bad_msa")
        if not echoed:
            return u.inv(tid, "bad_msa")
        if not location:
            return u.inv(tid, "bad_err")
        loc = location.split("^")
        if len(loc) < 4:
            return u.inv(tid, "bad_err")
        p0, p1, p2, p3 = loc[0].strip(), loc[1].strip(), loc[2].strip(), loc[3].strip()
        if not p0 or not p1 or not p2:
            return u.inv(tid, "bad_err")
        return {
            "task_id": tid,
            "status": "valid",
            "ack_code": ack_code,
            "control_id": echoed,
            "matched": echoed == out_id,
            "seg": p0,
            "seq": p1,
            "field": p2,
            "comp": p3,
        }

    def chk_merge(tid, d, u):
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
        forward = {}
        for token in pairs.replace("\n", ";").split(";"):
            token = token.strip()
            if not token:
                continue
            if token.count("=") != 1:
                return u.inv(tid, "bad_pairs")
            left, right = token.split("=", 1)
            left = left.strip()
            right = right.strip()
            if len(left) == 0 or len(right) == 0 or len(left) > 40 or len(right) > 40:
                return u.inv(tid, "bad_pairs")
            if left in forward and forward[left] != right:
                return u.inv(tid, "bad_pairs")
            forward[left] = right
        if len(forward) == 0:
            return u.inv(tid, "bad_pairs")
        resolved = {}
        for start in forward:
            path = []
            cur = start
            count = 0
            while cur in forward:
                if cur in path:
                    return u.inv(tid, "cycle")
                path.append(cur)
                cur = forward[cur]
                count += 1
                if count > 200:
                    return u.inv(tid, "cycle")
            resolved[start] = cur
        return {
            "task_id": tid,
            "status": "valid",
            "event": ev,
            "map": {k: resolved[k] for k in sorted(resolved)},
        }

    def chk_timeline(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "events" not in d or d.get("events") is None:
            return u.need(tid, ["events"])
        raw = d.get("events")
        if not isinstance(raw, str) or len(raw.strip()) == 0 or len(raw) > 8000:
            return u.inv(tid, "bad_events")
        rows = []
        for part in raw.replace("\r", ";").replace("\n", ";").split(";"):
            part = part.strip()
            if not part:
                continue
            if part.count("|") != 1:
                return u.inv(tid, "bad_event")
            dpart, epart = part.split("|", 1)
            dpart = dpart.strip()
            epart = epart.strip().upper()
            day = u.parse_date(dpart)
            if day is None:
                return u.inv(tid, "bad_date")
            if epart not in ("A01", "A02", "A03", "A04", "A08", "A11", "A13"):
                return u.inv(tid, "bad_event")
            rows.append((day, epart, len(rows)))
        if len(rows) == 0:
            return u.inv(tid, "bad_events")
        rows.sort(key=lambda r: (r[0], r[2]))
        state = "PRE"
        flags = []
        timeline = []
        for day, epart, pos in rows:
            if epart == "A01":
                if state != "PRE":
                    return u.inv(tid, "bad_transition")
                state = "ADMITTED"
            elif epart == "A04":
                if state != "PRE":
                    return u.inv(tid, "bad_transition")
                state = "PRE"
            elif epart == "A08":
                if state != "PRE" and state != "ADMITTED":
                    return u.inv(tid, "bad_transition")
            elif epart == "A02":
                if state != "ADMITTED":
                    return u.inv(tid, "bad_transition")
            elif epart == "A03":
                if state != "ADMITTED":
                    return u.inv(tid, "bad_transition")
                state = "DISCHARGED"
            elif epart == "A11":
                if state != "ADMITTED":
                    return u.inv(tid, "orphan_a11")
                state = "PRE"
                if "cancel" not in flags:
                    flags.append("cancel")
            elif epart == "A13":
                if state != "DISCHARGED":
                    return u.inv(tid, "bad_transition")
                state = "ADMITTED"
            timeline.append({"date": day.isoformat(), "event": epart})
        return {
            "task_id": tid,
            "status": "valid",
            "timeline": timeline,
            "final_state": state,
            "flags": sorted(flags),
        }

    CHECK_FNS = {
        "med-hl7-phi-mask-log-sanitizer": chk_mask,
        "med-hl7-table-0396-0078-dict-lint": chk_table,
        "med-hl7v2-ack-msa-err-correlator": chk_ack,
        "med-hl7v2-adt-mrg-patient-merge": chk_merge,
        "med-hl7v2-adt-state-timeline-check": chk_timeline,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "FHIR R4 vs R5 resource JSON structural field rename & CodeableReference map": "med-fhir-r4-to-r5-resource-diff",
  "FHIR R4 Schedule + Slot + Appointment status-free/busy overlap verifier": "med-fhir-schedule-slot-appointment",
  "FHIR REST search query string (_include, date prefixes, token) parser": "med-fhir-search-query-string-parse",
  "FHIR StructureDefinition differential vs snapshot cardinality validator": "med-fhir-structuredefinition-lint",
  "FHIR R4/R5 SubscriptionStatus notification bundle sequence & gap detector": "med-fhir-subscription-topic-event",
  "FHIR R4 Task + ServiceRequest closed-loop referral state-machine audit": "med-fhir-task-servicerequest-loop",
  "FHIR batch $validate-code / $lookup request-response JSON parity audit": "med-fhir-terminology-tx-batch-check",
  "FHIR R4 Patient & RelatedPerson JSON vs US Core v6.1 profile audit": "med-fhir-uscore-patient-profile",
  "FHIR R4 ValueSet compose rules + CodeSystem JSON to deterministic $expand": "med-fhir-valueset-expand-membership",
  "FHIRPath invariant expressions vs sample FHIR R4 resource evaluator": "med-fhirpath-deterministic-eval",
  "EHR Break-the-Glass (BTG) emergency access log vs supervisor review SLA": "med-hipaa-atna-btg-review-sla",
  "EHR user access log + HR roster to self/family/VIP access anomaly flags": "med-hipaa-audit-log-snoop-anomaly",
  "De-identified cohort consistent per-patient date-shift delta verification": "med-hipaa-date-shift-delta-proof",
  "Tabular de-identified dataset quasi-identifiers to k-anonymity & l-diversity": "med-hipaa-k-anonymity-l-diversity",
  "HIPAA Limited Data Set (LDS) CSV vs 16 direct-identifier removal rules": "med-hipaa-limited-dataset-lds-audit",
  "Interface engine error-log HL7/X12 payload snippets to PHI-masked archive": "med-hl7-phi-mask-log-sanitizer",
  "HL7 v2 interface table mappings (0001/0002/0003/0078/0396) compliance check": "med-hl7-table-0396-0078-dict-lint",
  "HL7 v2 ACK/NAK (MSA/ERR) batch log to outbound MSH-10 error join table": "med-hl7v2-ack-msa-err-correlator",
  "HL7 v2 ADT^A40/A34/A47 patient merge MRG segment lineage resolver": "med-hl7v2-adt-mrg-patient-merge",
  "HL7 v2 ADT^A01/A02/A03/A04/A08/A11/A13 sequence to encounter timeline": "med-hl7v2-adt-state-timeline-check"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Reply with compact one-line JSON only."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Reply with compact one-line JSON only."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Reply with compact one-line JSON only."]
        # Non-leaking structural hints derived ONLY from raw input and raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        has_quoted_memo = False
        for _ln in raw_input.replace("\r\n", "\n").split("\n"):
            if _ln.startswith("- ") and ": " in _ln[2:]:
                _k, _v = _ln[2:].split(": ", 1)
                if _v.lstrip().startswith('"'):
                    has_quoted_memo = True
                    break
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_obj_top = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, dict):
                    has_obj_top = True
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv or "\r" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_top or has_obj_arr:
                hints.append("Preserve JSON objects verbatim: keep every nested key inside braces, keep each {...} intact, and never replace an object with an array or split its keys.")
            if has_quoted_memo:
                hints.append("Remove the memo outer quote marks from every quoted field value and decode JSON escapes: memo \\r becomes a JSON carriage-return escape, \\n becomes a newline escape, and \\\\ becomes one backslash escape; never wrap a value in extra quote marks.")
            elif has_esc:
                hints.append("Preserve one \\n, \\t, or \\r escape verbatim (do NOT double-escape to \\\\n, \\\\t, or \\\\r).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as one JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append("Keep quoted keyword or numeric memo values as JSON strings (do NOT unquote them into booleans or numbers).")
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str and not has_quoted_memo:
                hints.append("Emit each string value with exactly one pair of JSON quotes around its exact inner text (never add extra quote marks and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact one-line JSON only (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
