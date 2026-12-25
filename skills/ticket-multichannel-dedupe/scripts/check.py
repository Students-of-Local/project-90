#!/usr/bin/env python3
"""Clean-room independent verifier for ticket-multichannel-dedupe."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "std-systemd-journal-unit-extract": "std-systemd-journal-unit-extract",
  "std-tei-xml-manuscript-extract": "std-tei-xml-manuscript-extract",
  "std-terraform-plan-delta-extract": "std-terraform-plan-delta-extract",
  "std-unicode-nfd-nfc-path-collide": "std-unicode-nfd-nfc-path-collide",
  "std-usps-imb-zip9-check": "std-usps-imb-zip9-check",
  "std-vcard-v3-to-v4-rfc6350-upgrade": "std-vcard-v3-to-v4-rfc6350-upgrade",
  "std-vcf-variant-record-extract": "std-vcf-variant-record-extract",
  "std-vendor-1099-w9-tin-extract": "std-vendor-1099-w9-tin-extract",
  "std-w2-wage-tax-extract": "std-w2-wage-tax-extract",
  "std-x12-835-837-health-extract": "std-x12-835-837-health-extract",
  "std-x12-850-810-edi-extract": "std-x12-850-810-edi-extract",
  "std-yaml-k8s-manifest-split-sort": "std-yaml-k8s-manifest-split-sort",
  "std-zip-central-dir-path-audit": "std-zip-central-dir-path-audit",
  "syslog-rfc5424-parse": "syslog-rfc5424-parse",
  "ticket-multichannel-dedupe": "ticket-multichannel-dedupe",
  "tier2-escalation-brief": "tier2-escalation-brief",
  "vault-note-organize": "vault-note-organize",
  "vcard-contact-dedupe": "vcard-contact-dedupe",
  "vin-check-digit": "vin-check-digit",
  "xml-to-typed-json": "xml-to-typed-json"
}
REQ_FIELDS = {
  "std-systemd-journal-unit-extract": [
    "journal"
  ],
  "std-tei-xml-manuscript-extract": [
    "tei_xml"
  ],
  "std-terraform-plan-delta-extract": [
    "plan_raw"
  ],
  "std-unicode-nfd-nfc-path-collide": [
    "paths_tot",
    "non_ascii",
    "collisions"
  ],
  "std-usps-imb-zip9-check": [
    "zip5",
    "plus4",
    "bar_cnt"
  ],
  "std-vcard-v3-to-v4-rfc6350-upgrade": [
    "vcard_raw"
  ],
  "std-vcf-variant-record-extract": [
    "vcf_line"
  ],
  "std-vendor-1099-w9-tin-extract": [
    "w9_text"
  ],
  "std-w2-wage-tax-extract": [
    "w2_boxes"
  ],
  "std-x12-835-837-health-extract": [
    "edi_835"
  ],
  "std-x12-850-810-edi-extract": [
    "edi_doc"
  ],
  "std-yaml-k8s-manifest-split-sort": [
    "k8s_stream"
  ],
  "std-zip-central-dir-path-audit": [
    "entries_n",
    "slip_paths",
    "symlinks_n"
  ],
  "syslog-rfc5424-parse": [
    "syslog_lines"
  ],
  "ticket-multichannel-dedupe": [
    "tickets_in",
    "dupes_found",
    "channels_n"
  ],
  "tier2-escalation-brief": [
    "turns_n",
    "repro_steps",
    "sev_lvl"
  ],
  "vault-note-organize": [
    "notes_raw",
    "move_map"
  ],
  "vcard-contact-dedupe": [
    "contacts_raw"
  ],
  "vin-check-digit": [
    "wsum",
    "check_digit"
  ],
  "xml-to-typed-json": [
    "xml_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-systemd-journal-unit-extract": [
    "journal"
  ],
  "std-tei-xml-manuscript-extract": [
    "tei_xml"
  ],
  "std-terraform-plan-delta-extract": [
    "plan_raw"
  ],
  "std-unicode-nfd-nfc-path-collide": [
    "collisions",
    "non_ascii",
    "paths_tot"
  ],
  "std-usps-imb-zip9-check": [
    "bar_cnt",
    "plus4",
    "zip5"
  ],
  "std-vcard-v3-to-v4-rfc6350-upgrade": [
    "vcard_raw"
  ],
  "std-vcf-variant-record-extract": [
    "vcf_line"
  ],
  "std-vendor-1099-w9-tin-extract": [
    "w9_text"
  ],
  "std-w2-wage-tax-extract": [
    "w2_boxes"
  ],
  "std-x12-835-837-health-extract": [
    "edi_835"
  ],
  "std-x12-850-810-edi-extract": [
    "edi_doc"
  ],
  "std-yaml-k8s-manifest-split-sort": [
    "k8s_stream"
  ],
  "std-zip-central-dir-path-audit": [
    "entries_n",
    "slip_paths",
    "symlinks_n"
  ],
  "syslog-rfc5424-parse": [
    "syslog_lines"
  ],
  "ticket-multichannel-dedupe": [
    "channels_n",
    "dupes_found",
    "tickets_in"
  ],
  "tier2-escalation-brief": [
    "repro_steps",
    "sev_lvl",
    "turns_n"
  ],
  "vault-note-organize": [
    "move_map",
    "notes_raw"
  ],
  "vcard-contact-dedupe": [
    "contacts_raw"
  ],
  "vin-check-digit": [
    "check_digit",
    "wsum"
  ],
  "xml-to-typed-json": [
    "xml_raw"
  ]
}.items()}
CSV_MODES = {}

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
    ROUTES = {
        "tk_dd": "ticket-multichannel-dedupe",
        "t2_br": "tier2-escalation-brief",
        "jr_un": "std-systemd-journal-unit-extract",
        "tei_m": "std-tei-xml-manuscript-extract",
        "tf_dl": "std-terraform-plan-delta-extract",
    }

    def fn_check_tk(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tickets_in"], 1, 100000)
        dp = u.int_in(d["dupes_found"], 0, 100000)
        c = u.int_in(d["channels_n"], 1, 10)
        if any(x is None for x in (t, dp, c)) or dp >= t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unique_tickets": t - dp,
            "dup_bps": rhe(dp * 10000, t),
            "multichannel": c > 1,
        }

    def fn_check_t2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["turns_n"], 1, 500)
        r = u.int_in(d["repro_steps"], 0, 50)
        s = u.int_in(d["sev_lvl"], 1, 4)
        if any(x is None for x in (t, r, s)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "handoff_ready": r > 0,
            "urgent_page": s <= 2,
        }

    def fn_check_jr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        blob = u.str_id(d["journal"], 512)
        if blob is None:
            return u.inv(tid, "bad_input")
        items = blob.split("|")
        if len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_input")
        all_keys = ("_SYSTEMD_UNIT", "PRIORITY", "MESSAGE", "EXIT_STATUS", "RESULT")
        ok_res = ("success", "oom-kill", "exit-code", "timeout", "signal")
        seen_u = set()
        sick_u = set()
        r_cnt = 0
        o_cnt = 0
        e_cnt = 0
        for item in items:
            try:
                rec = u.loads(item.strip())
            except Exception:
                return u.inv(tid, "bad_input")
            if type(rec) is not dict or any(k not in all_keys for k in rec):
                return u.inv(tid, "bad_input")
            u_name = u.str_id(rec.get("_SYSTEMD_UNIT"), 80)
            p_str = rec.get("PRIORITY")
            m_str = u.str_id(rec.get("MESSAGE"), 120)
            if u_name is None or m_str is None or type(p_str) is not str or len(p_str) != 1 or p_str < "0" or p_str > "7":
                return u.inv(tid, "bad_input")
            if not any(u_name.endswith(sf) for sf in (".service", ".socket", ".timer", ".target")):
                return u.inv(tid, "bad_input")
            if any(not (c.isascii() and (c.isalnum() or c in "_.@-")) for c in u_name):
                return u.inv(tid, "bad_input")
            exit_n = None
            if "EXIT_STATUS" in rec:
                raw_es = rec["EXIT_STATUS"]
                if type(raw_es) is not str:
                    return u.inv(tid, "bad_input")
                exit_n = u.csv_int(raw_es, 0, 255)
                if exit_n is None:
                    return u.inv(tid, "bad_input")
            res_v = ""
            if "RESULT" in rec:
                raw_r = rec["RESULT"]
                if type(raw_r) is not str or raw_r not in ok_res:
                    return u.inv(tid, "bad_input")
                res_v = raw_r
            seen_u.add(u_name)
            low_m = m_str.lower()
            hit_r = ("scheduled restart" in low_m) or ("restarting" in low_m)
            hit_o = (res_v == "oom-kill") or ("oom-kill" in low_m) or ("out of memory" in low_m)
            hit_e = (exit_n is not None and exit_n != 0) or (res_v in ("exit-code", "timeout", "signal"))
            if hit_r:
                r_cnt += 1
            if hit_o:
                o_cnt += 1
            if hit_e:
                e_cnt += 1
            if hit_r or hit_o or hit_e or int(p_str) <= 3:
                sick_u.add(u_name)
        sick_list = sorted(sick_u)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(items),
            "unit_count": len(seen_u),
            "restart_count": r_cnt,
            "oom_count": o_cnt,
            "exit_err_count": e_cnt,
            "unhealthy_units": sick_list,
            "unit_healthy": not sick_list,
        }

    def fn_check_ti(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["tei_xml"], 220)
        if xml is None or "<TEI>" not in xml or "</TEI>" not in xml:
            return u.inv(tid, "bad_xml")
        ttl = ""
        fls = []
        prs = set()
        plc = set()
        gp = 0
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg or seg[0] == "/":
                continue
            closed = seg[-1] == "/"
            toks = (seg[:-1] if closed else seg).split()
            t = toks[0]
            if t == "title" and not closed:
                e = xml.find("</title>", pos)
                if e < 0:
                    return u.inv(tid, "bad_xml")
                ttl = xml[pos:e].strip()
                pos = e + len("</title>")
            elif t == "pb":
                for kv in toks[1:]:
                    if kv.startswith("n="):
                        v = kv.split("=", 1)[1].strip("'\"")
                        if v:
                            fls.append(v)
            elif t == "persName" and not closed:
                e = xml.find("</persName>", pos)
                if e < 0:
                    return u.inv(tid, "bad_xml")
                v = xml[pos:e].strip()
                if v:
                    prs.add(v)
                pos = e + len("</persName>")
            elif t == "placeName" and not closed:
                e = xml.find("</placeName>", pos)
                if e < 0:
                    return u.inv(tid, "bad_xml")
                v = xml[pos:e].strip()
                if v:
                    plc.add(v)
                pos = e + len("</placeName>")
            elif t == "gap":
                gp += 1
        if not ttl or not fls:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "title": ttl,
            "folios": fls,
            "persons": sorted(prs),
            "places": sorted(plc),
            "gap_tags": gp,
            "has_lacunae": gp != 0,
        }

    def fn_check_tf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["plan_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_plan")
        a = c = ds = np = df = 0
        addrs = set()
        acts = frozenset(["create", "update", "delete", "replace", "no-op"])
        for row in rows:
            p = [x.strip() for x in row.split(";")]
            if len(p) != 3 or not p[0] or p[0] in addrs or p[1] not in acts:
                return u.inv(tid, "bad_plan")
            addrs.add(p[0])
            if p[1] == "create":
                a += 1
            elif p[1] == "update":
                c += 1
            elif p[1] == "delete":
                ds += 1
            elif p[1] == "replace":
                a += 1
                ds += 1
            else:
                np += 1
            if p[2] and p[2] != "-":
                for ch in p[2].split(","):
                    if "=" not in ch or "->" not in ch:
                        return u.inv(tid, "bad_plan")
                    df += 1
        return {
            "task_id": tid,
            "status": "valid",
            "adds_n": a,
            "changes_n": c,
            "destroys_n": ds,
            "noop_n": np,
            "diff_count": df,
            "net_resources": a - ds,
            "destructive": ds != 0,
        }

    CHECK_FNS = {
        "ticket-multichannel-dedupe": fn_check_tk,
        "tier2-escalation-brief": fn_check_t2,
        "std-systemd-journal-unit-extract": fn_check_jr,
        "std-tei-xml-manuscript-extract": fn_check_ti,
        "std-terraform-plan-delta-extract": fn_check_tf,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "imb_z": "std-usps-imb-zip9-check",
        "vcf_v": "std-vcf-variant-record-extract",
        "w9_tn": "std-vendor-1099-w9-tin-extract",
        "w2_tx": "std-w2-wage-tax-extract",
        "x12_h": "std-x12-835-837-health-extract",
    }

    def fn_check_im(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        z = u.int_in(d["zip5"], 501, 99950)
        p = u.int_in(d["plus4"], 0, 9999)
        b = u.int_in(d["bar_cnt"], 1, 100)
        if any(x is None for x in (z, p, b)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "imb_65_ok": b == 65,
            "has_plus4": p != 0,
        }

    def fn_check_vc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        ln = u.str_id(d["vcf_line"], 260)
        if ln is None:
            return u.inv(tid, "bad_input")
        fs = ln.split(" ")
        if len(fs) != 8:
            return u.inv(tid, "bad_input")
        ch, po_s, id_s, rf, al_s, qu_s, fl_s, inf_s = fs
        if len(ch) < 1 or len(ch) > 20 or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in ch):
            return u.inv(tid, "bad_input")
        po = u.csv_int(po_s, 1, 300000000)
        if po is None:
            return u.inv(tid, "bad_input")
        if id_s != "." and (len(id_s) < 1 or len(id_s) > 40 or any(not (c.isascii() and (c.isalnum() or c in "_.:-")) for c in id_s)):
            return u.inv(tid, "bad_input")
        if len(rf) < 1 or len(rf) > 50 or any(c not in "ACGTN" for c in rf):
            return u.inv(tid, "bad_input")
        al_list = al_s.split(",")
        if len(al_list) < 1 or len(al_list) > 5 or len(set(al_list)) != len(al_list):
            return u.inv(tid, "bad_input")
        for a in al_list:
            if len(a) < 1 or len(a) > 50 or a == rf or any(c not in "ACGTN" for c in a):
                return u.inv(tid, "bad_input")
        if qu_s == ".":
            q10 = -1
        else:
            dot = qu_s.find(".")
            if dot != -1:
                if qu_s.find(".", dot + 1) != -1:
                    return u.inv(tid, "bad_input")
                wh_s, fr_s = qu_s[:dot], qu_s[dot + 1:]
                if not u.digits(wh_s) or len(fr_s) != 1 or not u.digits(fr_s):
                    return u.inv(tid, "bad_input")
                wh = u.csv_int(wh_s, 0, 10000)
                if wh is None:
                    return u.inv(tid, "bad_input")
                q10 = wh * 10 + int(fr_s)
                if q10 > 100000:
                    return u.inv(tid, "bad_input")
            else:
                wh = u.csv_int(qu_s, 0, 10000)
                if wh is None:
                    return u.inv(tid, "bad_input")
                q10 = wh * 10
        if fl_s != "PASS":
            for ft in fl_s.split(";"):
                if len(ft) < 1 or len(ft) > 40 or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in ft):
                    return u.inv(tid, "bad_input")
        kv = {}
        for part in inf_s.split(";"):
            if not part:
                return u.inv(tid, "bad_input")
            eq = part.find("=")
            if eq != -1:
                ik, iv = part[:eq], part[eq + 1:]
                if not ik or not iv or ik in kv or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in ik):
                    return u.inv(tid, "bad_input")
                kv[ik] = iv
            else:
                if part in kv or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in part):
                    return u.inv(tid, "bad_input")
                kv[part] = None
        dp_s = kv.get("DP")
        ad_s = kv.get("AD")
        if type(dp_s) is not str or type(ad_s) is not str:
            return u.inv(tid, "bad_input")
        dp_v = u.csv_int(dp_s, 1, 100000)
        ad_cols = ad_s.split(",")
        if dp_v is None or len(ad_cols) != 2:
            return u.inv(tid, "bad_input")
        r_d = u.csv_int(ad_cols[0], 0, 100000)
        a_d = u.csv_int(ad_cols[1], 0, 100000)
        if r_d is None or a_d is None or r_d + a_d > dp_v:
            return u.inv(tid, "bad_input")
        if any(len(a) != len(rf) for a in al_list):
            vt = "INDEL"
        elif len(rf) == 1:
            vt = "SNV"
        else:
            vt = "MNV"
        return {
            "task_id": tid,
            "status": "valid",
            "chrom": ch,
            "pos": po,
            "variant_type": vt,
            "alt_count": len(al_list),
            "qual_x10": q10,
            "dp": dp_v,
            "vaf_bps": u.div_he(10000 * a_d, dp_v),
            "pass_qc": (fl_s == "PASS") and (q10 >= 300) and (dp_v >= 20),
        }

    def fn_check_w9(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        txt = u.str_id(d["w9_text"], 300)
        if txt is None:
            return u.inv(tid, "bad_input")
        parts = txt.split("|")
        if len(parts) < 1 or len(parts) > 10:
            return u.inv(tid, "bad_input")
        ok_k = ("name", "tax_class", "tin_type", "tin", "backup_wh", "signed", "exempt_code")
        rec = {}
        for item in parts:
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().lower()
            v = s[eq + 1:].strip()
            if k not in ok_k or k in rec or not v:
                return u.inv(tid, "bad_input")
            rec[k] = v
        for rk in ("name", "tax_class", "tin_type", "tin", "backup_wh", "signed"):
            if rk not in rec:
                return u.inv(tid, "bad_input")
        vname = rec["name"]
        if len(vname) < 1 or len(vname) > 80 or any(ord(c) < 32 or ord(c) > 126 for c in vname):
            return u.inv(tid, "bad_input")
        tcls = rec["tax_class"].lower()
        if tcls not in ("individual", "sole_prop", "c_corp", "s_corp", "partnership", "trust_estate", "llc_c", "llc_s", "llc_p", "llc_d"):
            return u.inv(tid, "bad_input")
        tkind = rec["tin_type"].lower()
        tval = rec["tin"]
        if tkind == "ein":
            if len(tval) != 10 or tval[2] != "-" or not (u.digits(tval[:2]) and u.digits(tval[3:])) or tval[:2] == "00":
                return u.inv(tid, "bad_input")
            tmask = "XX-XXX" + tval[6:]
        elif tkind == "ssn":
            if len(tval) != 11 or tval[3] != "-" or tval[6] != "-" or not (u.digits(tval[:3]) and u.digits(tval[4:6]) and u.digits(tval[7:])):
                return u.inv(tid, "bad_input")
            area, grp, ser = tval[:3], tval[4:6], tval[7:]
            if area in ("000", "666") or area[0] == "9" or grp == "00" or ser == "0000":
                return u.inv(tid, "bad_input")
            tmask = "XXX-XX-" + ser
        else:
            return u.inv(tid, "bad_input")
        if rec["backup_wh"] not in ("0", "1") or rec["signed"] not in ("0", "1"):
            return u.inv(tid, "bad_input")
        ex = rec.get("exempt_code", "")
        if ex and (len(ex) > 4 or any(not (("A" <= c <= "Z") or ("0" <= c <= "9")) for c in ex)):
            return u.inv(tid, "bad_input")
        is_corp = tcls in ("c_corp", "s_corp", "llc_c", "llc_s")
        return {
            "task_id": tid,
            "status": "valid",
            "tax_class": tcls,
            "tin_type": tkind,
            "tin_masked": tmask,
            "form_1099_req": (not is_corp) and (ex == ""),
            "wh_rate_bps": 2400 if (rec["backup_wh"] == "1" or rec["signed"] == "0") else 0,
            "w9_valid": rec["signed"] == "1",
        }

    def fn_check_w2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        txt = u.str_id(d["w2_boxes"], 300)
        if txt is None:
            return u.inv(tid, "bad_input")
        parts = txt.split("|")
        if len(parts) != 8:
            return u.inv(tid, "bad_input")
        need_k = ("year", "ein", "b1", "b2", "b3", "b4", "b5", "b6")
        boxes = {}
        for item in parts:
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = s[:eq].strip().lower()
            v = s[eq + 1:].strip()
            if k not in need_k or k in boxes or not v:
                return u.inv(tid, "bad_input")
            boxes[k] = v
        if len(boxes) != 8:
            return u.inv(tid, "bad_input")
        year = u.csv_int(boxes["year"], 2020, 2030)
        ein_s = boxes["ein"]
        if year is None or len(ein_s) != 10 or ein_s[2] != "-" or not (u.digits(ein_s[:2]) and u.digits(ein_s[3:])) or ein_s[:2] == "00":
            return u.inv(tid, "bad_input")
        w1 = u.csv_int(boxes["b1"], 1, 10000000)
        w2 = u.csv_int(boxes["b2"], 0, 10000000)
        w3 = u.csv_int(boxes["b3"], 0, 10000000)
        w4 = u.csv_int(boxes["b4"], 0, 1000000)
        w5 = u.csv_int(boxes["b5"], 0, 10000000)
        w6 = u.csv_int(boxes["b6"], 0, 1000000)
        if any(x is None for x in (w1, w2, w3, w4, w5, w6)) or w2 > w1:
            return u.inv(tid, "bad_input")
        ss_exp = u.div_he(62 * w3, 1000)
        ss_d = abs(w4 - ss_exp)
        med_base = u.div_he(145 * w5, 10000)
        med_add = u.div_he(9 * (w5 - 200000), 1000) if w5 > 200000 else 0
        med_exp = med_base + med_add
        med_d = abs(w6 - med_exp)
        return {
            "task_id": tid,
            "status": "valid",
            "year": year,
            "ein_masked": "XX-XXX" + ein_s[6:],
            "expected_ss_tax": ss_exp,
            "ss_diff_usd": ss_d,
            "expected_med_tax": med_exp,
            "med_diff_usd": med_d,
            "fica_ok": (ss_d <= 2) and (med_d <= 2),
        }

    def fn_check_x8(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        edi = u.str_id(d["edi_835"], 220)
        if edi is None or "~" not in edi:
            return u.inv(tid, "bad_x12")
        cid = ""
        b = p = pr = None
        adj = sv = plb = 0
        for chunk in edi.split("~"):
            c = chunk.strip()
            if not c:
                continue
            f = c.split("*")
            hd = f[0]
            if hd == "CLP":
                if len(f) != 6 or cid != "":
                    return u.inv(tid, "bad_x12")
                cid = f[1].strip()
                b = u.csv_int(f[3], 1, 100000000)
                p = u.csv_int(f[4], 0, 100000000)
                pr = u.csv_int(f[5], 0, 100000000)
                if not cid or any(x is None for x in (b, p, pr)):
                    return u.inv(tid, "bad_x12")
            elif hd == "CAS":
                if len(f) != 4 or f[1] not in ("CO", "PR", "OA", "PI"):
                    return u.inv(tid, "bad_x12")
                v = u.csv_int(f[3], -10000000, 100000000)
                if v is None:
                    return u.inv(tid, "bad_x12")
                adj += v
            elif hd == "SVC":
                if len(f) != 4:
                    return u.inv(tid, "bad_x12")
                sv += 1
            elif hd == "PLB":
                if len(f) != 3:
                    return u.inv(tid, "bad_x12")
                v = u.csv_int(f[2], -10000000, 10000000)
                if v is None:
                    return u.inv(tid, "bad_x12")
                plb += v
            else:
                return u.inv(tid, "bad_x12")
        if not cid:
            return u.inv(tid, "bad_x12")
        return {
            "task_id": tid,
            "status": "valid",
            "claim_id": cid,
            "billed_c": b,
            "paid_c": p,
            "adj_c": adj,
            "patient_resp_c": pr,
            "svc_lines": sv,
            "plb_adj_c": plb,
            "balanced": (b - p - adj - pr) == 0,
        }

    CHECK_FNS = {
        "std-usps-imb-zip9-check": fn_check_im,
        "std-vcf-variant-record-extract": fn_check_vc,
        "std-vendor-1099-w9-tin-extract": fn_check_w9,
        "std-w2-wage-tax-extract": fn_check_w2,
        "std-x12-835-837-health-extract": fn_check_x8,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "x12_e": "std-x12-850-810-edi-extract",
        "sys_p": "syslog-rfc5424-parse",
        "vin_c": "vin-check-digit",
        "xml_j": "xml-to-typed-json",
        "uni_p": "std-unicode-nfd-nfc-path-collide",
    }

    def fn_check_xe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        edi = u.str_id(d["edi_doc"], 220)
        if edi is None or "~" not in edi:
            return u.inv(tid, "bad_x12")
        rows = [x.strip() for x in edi.split("~") if x.strip()]
        tx = ctl = sctl = ""
        pl = qs = lt = 0
        tds = sec = None
        for row in rows:
            f = row.split("*")
            hd = f[0]
            if hd == "ST":
                if len(f) != 3 or tx or f[1] not in ("850", "810"):
                    return u.inv(tid, "bad_x12")
                tx, ctl = f[1], f[2].strip()
            elif hd == "PO1":
                if len(f) != 5:
                    return u.inv(tid, "bad_x12")
                qv = u.csv_int(f[2], 1, 100000)
                pv = u.csv_int(f[4], 1, 10000000)
                if qv is None or pv is None:
                    return u.inv(tid, "bad_x12")
                pl += 1
                qs += qv
                lt += qv * pv
            elif hd == "TDS":
                if len(f) != 2:
                    return u.inv(tid, "bad_x12")
                tds = u.csv_int(f[1], 1, 1000000000)
                if tds is None:
                    return u.inv(tid, "bad_x12")
            elif hd == "SE":
                if len(f) != 3:
                    return u.inv(tid, "bad_x12")
                sec = u.csv_int(f[1], 1, 10000)
                sctl = f[2].strip()
                if sec is None:
                    return u.inv(tid, "bad_x12")
            else:
                return u.inv(tid, "bad_x12")
        if not tx or pl == 0 or tds is None or sec is None:
            return u.inv(tid, "bad_x12")
        return {
            "task_id": tid,
            "status": "valid",
            "tx_set": tx,
            "po_lines": pl,
            "qty_sum": qs,
            "line_total_cents": lt,
            "tds_cents": tds,
            "se_ok": (sec == len(rows)) and (sctl == ctl),
            "amt_balanced": lt == tds,
        }

    def fn_check_sl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["syslog_lines"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_syslog")
        fs = []
        ss = []
        ap = []
        hi = 0
        for r in rows:
            if r[0] != "<":
                return u.inv(tid, "bad_syslog")
            b = r.find(">")
            if b <= 1:
                return u.inv(tid, "bad_syslog")
            pv = u.csv_int(r[1:b], 0, 191)
            if pv is None:
                return u.inv(tid, "bad_syslog")
            parts = r[b + 1:].split(" ", 5)
            if len(parts) != 6 or parts[0] != "1" or u.parse_date(parts[1]) is None:
                return u.inv(tid, "bad_syslog")
            if not parts[2] or not parts[3] or (parts[4] != "-" and not u.digits(parts[4])) or not parts[5].strip():
                return u.inv(tid, "bad_syslog")
            f, s = divmod(pv, 8)
            fs.append(f)
            ss.append(s)
            ap.append(parts[3])
            if s <= 3:
                hi += 1
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": len(rows),
            "facilities": fs,
            "severities": ss,
            "apps": ap,
            "high_sev_cnt": hi,
            "rfc_ok": True,
        }

    def fn_check_vn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wsum"], 0, 10000)
        c = u.int_in(d["check_digit"], 0, 10)
        if w is None or c is None:
            return u.inv(tid, "bad_input")
        rem = w % 11
        return {
            "task_id": tid,
            "status": "valid",
            "expected_mod11": rem,
            "is_x_digit": rem == 10,
            "vin_valid": rem == c,
        }

    def fn_check_xm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["xml_raw"], 220)
        if xml is None or not xml.startswith("<") or not xml.endswith(">"):
            return u.inv(tid, "bad_xml")
        stk = []
        root = ""
        ec = ac = md = ic = bc = sc_n = 0
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            lead = xml[pos:a].strip()
            if lead:
                if not stk:
                    return u.inv(tid, "bad_xml")
                if lead in ("true", "false"):
                    bc += 1
                elif u.csv_int(lead, -10**9, 10**9) is not None:
                    ic += 1
                else:
                    sc_n += 1
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg:
                return u.inv(tid, "bad_xml")
            if seg[0] == "/":
                cn = seg[1:].strip()
                if not stk or stk[-1] != cn:
                    return u.inv(tid, "bad_xml")
                stk.pop()
                continue
            selfc = seg[-1] == "/"
            parts = (seg[:-1] if selfc else seg).split()
            nm = parts[0]
            if root == "":
                root = nm
            ec += 1
            if len(stk) + 1 > md:
                md = len(stk) + 1
            for kv in parts[1:]:
                eq = kv.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_xml")
                av = kv[eq + 1:].strip("'\"")
                ac += 1
                if av in ("true", "false"):
                    bc += 1
                elif u.csv_int(av, -10**9, 10**9) is not None:
                    ic += 1
                else:
                    sc_n += 1
            if not selfc:
                stk.append(nm)
        if stk or ec == 0:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "root_tag": root,
            "elem_cnt": ec,
            "attr_cnt": ac,
            "max_depth": md,
            "int_vals": ic,
            "bool_vals": bc,
            "str_vals": sc_n,
        }

    def fn_check_un(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["paths_tot"], 1, 1000000)
        n = u.int_in(d["non_ascii"], 0, 1000000)
        c = u.int_in(d["collisions"], 0, 1000000)
        if any(x is None for x in (p, n, c)) or n > p or c > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "non_ascii_bps": rhe(n * 10000, p),
            "xplat_safe": c == 0,
        }

    CHECK_FNS = {
        "std-x12-850-810-edi-extract": fn_check_xe,
        "syslog-rfc5424-parse": fn_check_sl,
        "vin-check-digit": fn_check_vn,
        "xml-to-typed-json": fn_check_xm,
        "std-unicode-nfd-nfc-path-collide": fn_check_un,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "vcd_u": "std-vcard-v3-to-v4-rfc6350-upgrade",
        "k8s_y": "std-yaml-k8s-manifest-split-sort",
        "zip_a": "std-zip-central-dir-path-audit",
        "vlt_n": "vault-note-organize",
        "vcd_d": "vcard-contact-dedupe",
    }

    def fn_check_vu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        vc = u.str_id(d["vcard_raw"], 220)
        if vc is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in vc.split("|") if r.strip()]
        if len(rows) < 4 or rows[0] != "BEGIN=VCARD" or rows[-1] != "END=VCARD":
            return u.inv(tid, "bad_vcard")
        drop_set = frozenset(["LABEL", "MAILER", "AGENT", "CLASS", "SORT-STRING"])
        v = fn_v = ""
        kp = tu = 0
        dr = set()
        for row in rows[1:-1]:
            eq = row.rfind("=")
            if eq <= 0:
                return u.inv(tid, "bad_vcard")
            h = row[:eq].strip()
            val = row[eq + 1:].strip()
            key = h.split(";", 1)[0].upper()
            if key == "VERSION":
                if val not in ("2.1", "3.0", "4.0"):
                    return u.inv(tid, "bad_vcard")
                v = val
            elif key == "FN":
                fn_v = val
                kp += 1
            elif key in drop_set:
                dr.add(key)
            else:
                if key == "TEL" and "TYPE=" in h.upper():
                    tu += 1
                kp += 1
        if not v or not fn_v:
            return u.inv(tid, "bad_vcard")
        dl = sorted(dr)
        return {
            "task_id": tid,
            "status": "valid",
            "orig_version": v,
            "new_version": "4.0",
            "kept_props": kp,
            "tel_upgraded": tu,
            "dropped_props": dl,
            "lossless": not dl,
        }

    def fn_check_ky(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        st = u.str_id(d["k8s_stream"], 220)
        if st is None:
            return u.inv(tid, "bad_input")
        ord_m = {"Namespace": 0, "ConfigMap": 1, "Secret": 2, "Service": 3, "Deployment": 4, "StatefulSet": 5, "Ingress": 6}
        chunks = [c.strip() for c in st.split("---") if c.strip()]
        if not chunks:
            return u.inv(tid, "bad_yaml")
        items = []
        uniq = set()
        for ch in chunks:
            f = {}
            for kv in ch.split(";"):
                eq = kv.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_yaml")
                f[kv[:eq].strip()] = kv[eq + 1:].strip()
            k, ns, nm = f.get("kind", ""), f.get("ns", ""), f.get("name", "")
            _dns = re.compile(r"\A[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?\Z")
            if k not in ord_m or not ns or not nm or (k, ns, nm) in uniq:
                return u.inv(tid, "bad_yaml")
            if ".." in ns or ".." in nm or not _dns.fullmatch(ns) or not _dns.fullmatch(nm):
                return u.inv(tid, "bad_yaml")
            uniq.add((k, ns, nm))
            items.append((ord_m[k], ns, k, nm))
        items.sort()
        plan = [f"{idx:02d}-" + ns + "-" + k.lower() + "-" + nm + ".yml" for idx, (_, ns, k, nm) in enumerate(items, 1)]
        n_ns = len({x[1] for x in items})
        n_kd = len({x[2] for x in items})
        return {
            "task_id": tid,
            "status": "valid",
            "doc_count": len(items),
            "kind_count": n_kd,
            "ns_count": n_ns,
            "file_plan": plan,
            "multi_ns": n_ns >= 2,
        }

    def fn_check_zp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["entries_n"], 1, 1000000)
        s = u.int_in(d["slip_paths"], 0, 1000000)
        l = u.int_in(d["symlinks_n"], 0, 1000000)
        if any(x is None for x in (e, s, l)) or s > e or l > e:
            return u.inv(tid, "bad_input")
        fl = s + l
        return {
            "task_id": tid,
            "status": "valid",
            "flagged_entries": fl,
            "extract_safe": fl == 0,
        }

    def fn_check_vl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        nr = u.str_id(d["notes_raw"], 220)
        mr = u.str_id(d["move_map"], 140)
        if nr is None or mr is None:
            return u.inv(tid, "bad_input")
        mv = {}
        if mr != "none":
            for item in mr.split(","):
                ar = item.find("->")
                if ar <= 0:
                    return u.inv(tid, "bad_move")
                a, b = item[:ar].strip(), item[ar + 2:].strip()
                if not a.endswith(".md") or not b.endswith(".md") or ".." in b:
                    return u.inv(tid, "bad_move")
                mv[a] = b
        vmap = {}
        for row in nr.split(";"):
            r = row.strip()
            if not r:
                continue
            eq = r.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_vault")
            p = r[:eq].strip()
            if not p.endswith(".md") or p in vmap:
                return u.inv(tid, "bad_vault")
            tgs = []
            lks = []
            for tok in r[eq + 1:].split(","):
                s = tok.strip()
                if not s:
                    continue
                if s[0] == "#" and len(s) > 1:
                    tgs.append(s)
                elif s[:2] == "[[" and s[-2:] == "]]" and len(s) > 4:
                    lks.append(s[2:-2].strip())
                else:
                    return u.inv(tid, "bad_vault")
            vmap[p] = (tgs, lks)
        if not vmap:
            return u.inv(tid, "bad_vault")
        final_p = {mv[p] if p in mv else p for p in vmap}
        mv_cnt = sum(1 for p in vmap if p in mv)
        tg_cnt = sum(1 for t, _ in vmap.values() if t)
        upd = 0
        brk = set()
        for _, lks in vmap.values():
            for lk in lks:
                if lk in mv:
                    upd += 1
                    dest = mv[lk]
                else:
                    dest = lk
                if dest not in final_p:
                    brk.add(dest)
        n = len(vmap)
        q, r = divmod(tg_cnt * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "notes_n": n,
            "moved_n": mv_cnt,
            "updated_links": upd,
            "broken_links": sorted(brk),
            "tagged_bps": rate,
            "link_safe": not brk,
        }

    def fn_check_vd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["contacts_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_contacts")
        items = []
        ids = set()
        for row in rows:
            p = [c.strip() for c in row.split(";")]
            if len(p) != 4 or not p[0] or not p[1] or p[0] in ids:
                return u.inv(tid, "bad_contacts")
            ids.add(p[0])
            em = p[2].lower()
            dg = "".join(c for c in p[3] if "0" <= c <= "9")
            if not em and not dg:
                return u.inv(tid, "bad_contacts")
            items.append((em, dg))
        # Build connected components via BFS
        n = len(items)
        vis = [False] * n
        groups = []
        for i in range(n):
            if vis[i]:
                continue
            q = [i]
            vis[i] = True
            grp = []
            while q:
                cur = q.pop()
                grp.append(items[cur])
                ce, cp = items[cur]
                for j in range(n):
                    if not vis[j]:
                        je, jp = items[j]
                        if (ce and ce == je) or (cp and cp == jp):
                            vis[j] = True
                            q.append(j)
            groups.append(grp)
        m = len(groups)
        dp = n - m
        pm = 0
        for g in groups:
            if len(g) > 1:
                phs = {p for _, p in g if p}
                if len(phs) > 1:
                    pm += len(phs) - 1
        q, r = divmod(dp * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "contacts_in": n,
            "merged_contacts": m,
            "dupe_count": dp,
            "phone_merges": pm,
            "dedupe_bps": rate,
        }

    CHECK_FNS = {
        "std-vcard-v3-to-v4-rfc6350-upgrade": fn_check_vu,
        "std-yaml-k8s-manifest-split-sort": fn_check_ky,
        "std-zip-central-dir-path-audit": fn_check_zp,
        "vault-note-organize": fn_check_vl,
        "vcard-contact-dedupe": fn_check_vd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "journalctl JSON logs to per-unit restart, OOM & exit-code summary": "std-systemd-journal-unit-extract",
  "TEI P5 XML manuscript encoding to header, folios & entity index JSON": "std-tei-xml-manuscript-extract",
  "terraform show -json plan to resource action & attribute-diff table": "std-terraform-plan-delta-extract",
  "macOS APFS (NFD) vs Linux ext4 (NFC) paths audited for collisions": "std-unicode-nfd-nfc-path-collide",
  "USPS ZIP+4 & 65-bar Intelligent Mail Barcode (IMB) F/A/D/T decoder": "std-usps-imb-zip9-check",
  "Legacy vCard 2.1/3.0 contact exports upgraded to RFC 6350 vCard 4.0": "std-vcard-v3-to-v4-rfc6350-upgrade",
  "VCF 4.3 Variant Call Format lines to typed allele & INFO JSONL": "std-vcf-variant-record-extract",
  "IRS Form W-9 text to entity tax-class & masked EIN/SSN JSON": "std-vendor-1099-w9-tin-extract",
  "IRS Form W-2 box text (Boxes 1-20) to FICA-checked payroll JSON": "std-w2-wage-tax-extract",
  "ANSI X12 835 ERA remittance (CLP/CAS/SVC/PLB) to balanced claim JSON": "std-x12-835-837-health-extract",
  "ANSI X12 850 PO & 810 Invoice segments (ISA/ST/PO1/TDS/SE) to JSON": "std-x12-850-810-edi-extract",
  "Multi-doc YAML stream split into deterministic kind/namespace files": "std-yaml-k8s-manifest-split-sort",
  "ZIP central-directory dump audited for zip-slip, symlinks & collisions": "std-zip-central-dir-path-audit",
  "Raw RFC 3164/5424 syslog lines to structured JSONL": "syslog-rfc5424-parse",
  "Email/chat/web ticket queue to duplicate-ticket merge plan": "ticket-multichannel-dedupe",
  "Long support transcript to structured Tier-2 engineering handoff": "tier2-escalation-brief",
  "Markdown/Obsidian vault tagger & link-safe mover": "vault-note-organize",
  "Apple/Google vCard export to non-destructive contact merge plan": "vcard-contact-dedupe",
  "ISO 3779 17-char Vehicle Identification Number Mod-11 decoder": "vin-check-digit",
  "Legacy XML feed to clean typed JSON with attribute mapping": "xml-to-typed-json"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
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
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
