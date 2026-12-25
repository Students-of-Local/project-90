#!/usr/bin/env python3
"""Deterministic renderer for ticket-multichannel-dedupe."""
from __future__ import annotations
from datetime import date
import json
import re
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
import sys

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

    def fn_render_tk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ti = u.int_in(d["tickets_in"], 1, 100000)
        dp = u.int_in(d["dupes_found"], 0, 100000)
        ch = u.int_in(d["channels_n"], 1, 10)
        if None in (ti, dp, ch) or dp >= ti:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unique_tickets": ti - dp,
            "dup_bps": u.div_he(dp * 10000, ti),
            "multichannel": ch >= 2,
        }

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["turns_n"], 1, 500)
        rs = u.int_in(d["repro_steps"], 0, 50)
        sv = u.int_in(d["sev_lvl"], 1, 4)
        if None in (tn, rs, sv):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "handoff_ready": rs >= 1,
            "urgent_page": sv <= 2,
        }

    def fn_render_jr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["journal"], 512)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = raw.split("|")
        if not (1 <= len(segs) <= 12):
            return u.inv(tid, "bad_input")
        allowed_k = {"_SYSTEMD_UNIT", "PRIORITY", "MESSAGE", "EXIT_STATUS", "RESULT"}
        valid_res = {"success", "oom-kill", "exit-code", "timeout", "signal"}
        unit_sfx = (".service", ".socket", ".timer", ".target")
        units = set()
        bad_units = set()
        rst_n = 0
        oom_n = 0
        ex_n = 0
        for seg in segs:
            try:
                obj = u.loads(seg.strip())
            except Exception:
                return u.inv(tid, "bad_input")
            if type(obj) is not dict or not set(obj).issubset(allowed_k):
                return u.inv(tid, "bad_input")
            unit = u.str_id(obj.get("_SYSTEMD_UNIT"), 80)
            prio = obj.get("PRIORITY")
            msg = u.str_id(obj.get("MESSAGE"), 120)
            if unit is None or msg is None or type(prio) is not str or len(prio) != 1 or not ("0" <= prio <= "7"):
                return u.inv(tid, "bad_input")
            if not unit.endswith(unit_sfx) or not all(c.isascii() and (c.isalnum() or c in "_.@-") for c in unit):
                return u.inv(tid, "bad_input")
            ex_val = None
            if "EXIT_STATUS" in obj:
                es = obj["EXIT_STATUS"]
                if type(es) is not str:
                    return u.inv(tid, "bad_input")
                ex_val = u.csv_int(es, 0, 255)
                if ex_val is None:
                    return u.inv(tid, "bad_input")
            res_s = ""
            if "RESULT" in obj:
                rv = obj["RESULT"]
                if type(rv) is not str or rv not in valid_res:
                    return u.inv(tid, "bad_input")
                res_s = rv
            units.add(unit)
            ml = msg.lower()
            is_rst = ("scheduled restart" in ml) or ("restarting" in ml)
            is_oom = (res_s == "oom-kill") or ("oom-kill" in ml) or ("out of memory" in ml)
            is_ex = (ex_val is not None and ex_val != 0) or (res_s in ("exit-code", "timeout", "signal"))
            if is_rst:
                rst_n += 1
            if is_oom:
                oom_n += 1
            if is_ex:
                ex_n += 1
            if is_rst or is_oom or is_ex or int(prio) <= 3:
                bad_units.add(unit)
        unh = sorted(bad_units)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(segs),
            "unit_count": len(units),
            "restart_count": rst_n,
            "oom_count": oom_n,
            "exit_err_count": ex_n,
            "unhealthy_units": unh,
            "unit_healthy": len(unh) == 0,
        }

    def fn_render_ti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["tei_xml"], 220)
        if raw is None or "<TEI>" not in raw or "</TEI>" not in raw:
            return u.inv(tid, "bad_xml")
        title = ""
        folios = []
        persons = set()
        places = set()
        gaps = 0
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            tag = raw[lt + 1:gt].strip()
            i = gt + 1
            if not tag or tag.startswith("/"):
                continue
            sc = tag.endswith("/")
            body = tag[:-1].strip() if sc else tag
            parts = body.split()
            nm = parts[0]
            if nm == "title" and not sc:
                end = raw.find("</title>", i)
                if end == -1:
                    return u.inv(tid, "bad_xml")
                title = raw[i:end].strip()
                i = end + 8
            elif nm == "pb":
                for a in parts[1:]:
                    if a.startswith("n="):
                        val = a[2:].strip("'\"")
                        if val:
                            folios.append(val)
            elif nm == "persName" and not sc:
                end = raw.find("</persName>", i)
                if end == -1:
                    return u.inv(tid, "bad_xml")
                val = raw[i:end].strip()
                if val:
                    persons.add(val)
                i = end + 11
            elif nm == "placeName" and not sc:
                end = raw.find("</placeName>", i)
                if end == -1:
                    return u.inv(tid, "bad_xml")
                val = raw[i:end].strip()
                if val:
                    places.add(val)
                i = end + 12
            elif nm == "gap":
                gaps += 1
        if not title or not folios:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "title": title,
            "folios": folios,
            "persons": sorted(persons),
            "places": sorted(places),
            "gap_tags": gaps,
            "has_lacunae": gaps > 0,
        }

    def fn_render_tf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["plan_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_plan")
        adds = chgs = dels = noops = diffs = 0
        seen = set()
        for r in recs:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 3 or not cols[0] or cols[0] in seen:
                return u.inv(tid, "bad_plan")
            addr, act, dspec = cols
            if act not in ("create", "update", "delete", "replace", "no-op"):
                return u.inv(tid, "bad_plan")
            seen.add(addr)
            if act == "create":
                adds += 1
            elif act == "update":
                chgs += 1
            elif act == "delete":
                dels += 1
            elif act == "replace":
                adds += 1
                dels += 1
            else:
                noops += 1
            if dspec and dspec != "-":
                for item in dspec.split(","):
                    if "=" not in item or "->" not in item:
                        return u.inv(tid, "bad_plan")
                    diffs += 1
        return {
            "task_id": tid,
            "status": "valid",
            "adds_n": adds,
            "changes_n": chgs,
            "destroys_n": dels,
            "noop_n": noops,
            "diff_count": diffs,
            "net_resources": adds - dels,
            "destructive": dels > 0,
        }

    RENDER_FNS = {
        "ticket-multichannel-dedupe": fn_render_tk,
        "tier2-escalation-brief": fn_render_t2,
        "std-systemd-journal-unit-extract": fn_render_jr,
        "std-tei-xml-manuscript-extract": fn_render_ti,
        "std-terraform-plan-delta-extract": fn_render_tf,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "imb_z": "std-usps-imb-zip9-check",
        "vcf_v": "std-vcf-variant-record-extract",
        "w9_tn": "std-vendor-1099-w9-tin-extract",
        "w2_tx": "std-w2-wage-tax-extract",
        "x12_h": "std-x12-835-837-health-extract",
    }

    def fn_render_im(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        z5 = u.int_in(d["zip5"], 501, 99950)
        p4 = u.int_in(d["plus4"], 0, 9999)
        bc = u.int_in(d["bar_cnt"], 1, 100)
        if None in (z5, p4, bc):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "imb_65_ok": bc == 65,
            "has_plus4": p4 > 0,
        }

    def fn_render_vc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["vcf_line"], 260)
        if raw is None:
            return u.inv(tid, "bad_input")
        cols = raw.split(" ")
        if len(cols) != 8:
            return u.inv(tid, "bad_input")
        chrom, pos_s, vid, ref, alt_s, qual_s, flt, info_s = cols
        if not (1 <= len(chrom) <= 20) or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in chrom):
            return u.inv(tid, "bad_input")
        pos = u.csv_int(pos_s, 1, 300000000)
        if pos is None:
            return u.inv(tid, "bad_input")
        if vid != "." and (not (1 <= len(vid) <= 40) or not all(c.isascii() and (c.isalnum() or c in "_.:-") for c in vid)):
            return u.inv(tid, "bad_input")
        bases = "ACGTN"
        if not (1 <= len(ref) <= 50) or not all(c in bases for c in ref):
            return u.inv(tid, "bad_input")
        alts = alt_s.split(",")
        if not (1 <= len(alts) <= 5) or len(set(alts)) != len(alts):
            return u.inv(tid, "bad_input")
        for a in alts:
            if not (1 <= len(a) <= 50) or not all(c in bases for c in a) or a == ref:
                return u.inv(tid, "bad_input")
        if qual_s == ".":
            qx10 = -1
        elif "." in qual_s:
            qp = qual_s.split(".")
            if len(qp) != 2 or not u.digits(qp[0]) or len(qp[1]) != 1 or not u.digits(qp[1]):
                return u.inv(tid, "bad_input")
            w_q = u.csv_int(qp[0], 0, 10000)
            if w_q is None:
                return u.inv(tid, "bad_input")
            qx10 = w_q * 10 + int(qp[1])
            if qx10 > 100000:
                return u.inv(tid, "bad_input")
        else:
            w_q = u.csv_int(qual_s, 0, 10000)
            if w_q is None:
                return u.inv(tid, "bad_input")
            qx10 = w_q * 10
        if flt != "PASS":
            ftoks = flt.split(";")
            if not ftoks or any(not (1 <= len(t) <= 40) or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in t) for t in ftoks):
                return u.inv(tid, "bad_input")
        info = {}
        for tok in info_s.split(";"):
            if not tok:
                return u.inv(tid, "bad_input")
            if "=" in tok:
                ik, iv = tok.split("=", 1)
                if not ik or not iv or ik in info or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in ik):
                    return u.inv(tid, "bad_input")
                info[ik] = iv
            else:
                if tok in info or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in tok):
                    return u.inv(tid, "bad_input")
                info[tok] = True
        if "DP" not in info or "AD" not in info or type(info["DP"]) is not str or type(info["AD"]) is not str:
            return u.inv(tid, "bad_input")
        dp = u.csv_int(info["DP"], 1, 100000)
        ad_p = info["AD"].split(",")
        if dp is None or len(ad_p) != 2:
            return u.inv(tid, "bad_input")
        ref_d = u.csv_int(ad_p[0], 0, 100000)
        alt_d = u.csv_int(ad_p[1], 0, 100000)
        if ref_d is None or alt_d is None or ref_d + alt_d > dp:
            return u.inv(tid, "bad_input")
        if len(ref) == 1 and all(len(a) == 1 for a in alts):
            vtype = "SNV"
        elif any(len(a) != len(ref) for a in alts):
            vtype = "INDEL"
        else:
            vtype = "MNV"
        return {
            "task_id": tid,
            "status": "valid",
            "chrom": chrom,
            "pos": pos,
            "variant_type": vtype,
            "alt_count": len(alts),
            "qual_x10": qx10,
            "dp": dp,
            "vaf_bps": u.div_he(alt_d * 10000, dp),
            "pass_qc": flt == "PASS" and qx10 >= 300 and dp >= 20,
        }

    def fn_render_w9(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["w9_text"], 300)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = raw.split("|")
        if not (1 <= len(segs) <= 10):
            return u.inv(tid, "bad_input")
        allowed_k = {"name", "tax_class", "tin_type", "tin", "backup_wh", "signed", "exempt_code"}
        req_k = {"name", "tax_class", "tin_type", "tin", "backup_wh", "signed"}
        kv = {}
        for seg in segs:
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k not in allowed_k or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not req_k.issubset(kv):
            return u.inv(tid, "bad_input")
        nm = kv["name"]
        if not (1 <= len(nm) <= 80) or not all(32 <= ord(c) <= 126 for c in nm):
            return u.inv(tid, "bad_input")
        tc = kv["tax_class"].lower()
        valid_tc = {"individual", "sole_prop", "c_corp", "s_corp", "partnership", "trust_estate", "llc_c", "llc_s", "llc_p", "llc_d"}
        if tc not in valid_tc:
            return u.inv(tid, "bad_input")
        tt = kv["tin_type"].lower()
        tin = kv["tin"]
        if tt == "ein":
            if len(tin) != 10 or tin[2] != "-" or not u.digits(tin[:2]) or not u.digits(tin[3:]) or tin[:2] == "00":
                return u.inv(tid, "bad_input")
            masked = "XX-XXX" + tin[-4:]
        elif tt == "ssn":
            if len(tin) != 11 or tin[3] != "-" or tin[6] != "-" or not u.digits(tin[:3]) or not u.digits(tin[4:6]) or not u.digits(tin[7:]):
                return u.inv(tid, "bad_input")
            if tin[:3] in ("000", "666") or tin[0] == "9" or tin[4:6] == "00" or tin[7:] == "0000":
                return u.inv(tid, "bad_input")
            masked = "XXX-XX-" + tin[-4:]
        else:
            return u.inv(tid, "bad_input")
        bwh = kv["backup_wh"]
        sgn = kv["signed"]
        if bwh not in ("0", "1") or sgn not in ("0", "1"):
            return u.inv(tid, "bad_input")
        ex_code = kv.get("exempt_code", "")
        if ex_code:
            if not (1 <= len(ex_code) <= 4) or not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in ex_code):
                return u.inv(tid, "bad_input")
        corp_ex = tc in ("c_corp", "s_corp", "llc_c", "llc_s")
        return {
            "task_id": tid,
            "status": "valid",
            "tax_class": tc,
            "tin_type": tt,
            "tin_masked": masked,
            "form_1099_req": (not corp_ex) and (ex_code == ""),
            "wh_rate_bps": 2400 if (bwh == "1" or sgn == "0") else 0,
            "w9_valid": sgn == "1",
        }

    def fn_render_w2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["w2_boxes"], 300)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = raw.split("|")
        if len(segs) != 8:
            return u.inv(tid, "bad_input")
        req_k = {"year", "ein", "b1", "b2", "b3", "b4", "b5", "b6"}
        kv = {}
        for seg in segs:
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k not in req_k or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != req_k:
            return u.inv(tid, "bad_input")
        yr = u.csv_int(kv["year"], 2020, 2030)
        ein = kv["ein"]
        if yr is None or len(ein) != 10 or ein[2] != "-" or not u.digits(ein[:2]) or not u.digits(ein[3:]) or ein[:2] == "00":
            return u.inv(tid, "bad_input")
        b1 = u.csv_int(kv["b1"], 1, 10000000)
        b2 = u.csv_int(kv["b2"], 0, 10000000)
        b3 = u.csv_int(kv["b3"], 0, 10000000)
        b4 = u.csv_int(kv["b4"], 0, 1000000)
        b5 = u.csv_int(kv["b5"], 0, 10000000)
        b6 = u.csv_int(kv["b6"], 0, 1000000)
        if None in (b1, b2, b3, b4, b5, b6) or b2 > b1:
            return u.inv(tid, "bad_input")
        exp_ss = u.div_he(b3 * 62, 1000)
        ss_diff = abs(b4 - exp_ss)
        exp_med = u.div_he(b5 * 145, 10000) + (u.div_he((b5 - 200000) * 9, 1000) if b5 > 200000 else 0)
        med_diff = abs(b6 - exp_med)
        return {
            "task_id": tid,
            "status": "valid",
            "year": yr,
            "ein_masked": "XX-XXX" + ein[-4:],
            "expected_ss_tax": exp_ss,
            "ss_diff_usd": ss_diff,
            "expected_med_tax": exp_med,
            "med_diff_usd": med_diff,
            "fica_ok": ss_diff <= 2 and med_diff <= 2,
        }

    def fn_render_x8(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["edi_835"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_x12")
        segs = [s.strip() for s in raw.split("~") if s.strip()]
        claim_id = ""
        billed = paid = pat = None
        adj_sum = 0
        svc_n = 0
        plb_sum = 0
        for seg in segs:
            el = seg.split("*")
            tag = el[0]
            if tag == "CLP":
                if len(el) != 6 or claim_id:
                    return u.inv(tid, "bad_x12")
                claim_id = el[1].strip()
                billed = u.csv_int(el[3].strip(), 1, 100000000)
                paid = u.csv_int(el[4].strip(), 0, 100000000)
                pat = u.csv_int(el[5].strip(), 0, 100000000)
                if not claim_id or None in (billed, paid, pat):
                    return u.inv(tid, "bad_x12")
            elif tag == "CAS":
                if len(el) != 4 or el[1] not in ("CO", "PR", "OA", "PI"):
                    return u.inv(tid, "bad_x12")
                av = u.csv_int(el[3].strip(), -10000000, 100000000)
                if av is None:
                    return u.inv(tid, "bad_x12")
                adj_sum += av
            elif tag == "SVC":
                if len(el) != 4:
                    return u.inv(tid, "bad_x12")
                svc_n += 1
            elif tag == "PLB":
                if len(el) != 3:
                    return u.inv(tid, "bad_x12")
                pv = u.csv_int(el[2].strip(), -10000000, 10000000)
                if pv is None:
                    return u.inv(tid, "bad_x12")
                plb_sum += pv
            else:
                return u.inv(tid, "bad_x12")
        if not claim_id:
            return u.inv(tid, "bad_x12")
        bal = billed == (paid + adj_sum + pat)
        return {
            "task_id": tid,
            "status": "valid",
            "claim_id": claim_id,
            "billed_c": billed,
            "paid_c": paid,
            "adj_c": adj_sum,
            "patient_resp_c": pat,
            "svc_lines": svc_n,
            "plb_adj_c": plb_sum,
            "balanced": bal,
        }

    RENDER_FNS = {
        "std-usps-imb-zip9-check": fn_render_im,
        "std-vcf-variant-record-extract": fn_render_vc,
        "std-vendor-1099-w9-tin-extract": fn_render_w9,
        "std-w2-wage-tax-extract": fn_render_w2,
        "std-x12-835-837-health-extract": fn_render_x8,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "x12_e": "std-x12-850-810-edi-extract",
        "sys_p": "syslog-rfc5424-parse",
        "vin_c": "vin-check-digit",
        "xml_j": "xml-to-typed-json",
        "uni_p": "std-unicode-nfd-nfc-path-collide",
    }

    def fn_render_xe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["edi_doc"], 220)
        if raw is None or "~" not in raw:
            return u.inv(tid, "bad_x12")
        segs = [s.strip() for s in raw.split("~") if s.strip()]
        tx_set = ctrl = ""
        po_lines = qty_sum = line_tot = 0
        tds_c = None
        se_cnt = None
        se_ctrl = ""
        for seg in segs:
            el = seg.split("*")
            tag = el[0]
            if tag == "ST":
                if len(el) != 3 or tx_set or el[1] not in ("850", "810"):
                    return u.inv(tid, "bad_x12")
                tx_set, ctrl = el[1], el[2].strip()
            elif tag == "PO1":
                if len(el) != 5:
                    return u.inv(tid, "bad_x12")
                q = u.csv_int(el[2], 1, 100000)
                p = u.csv_int(el[4], 1, 10000000)
                if q is None or p is None:
                    return u.inv(tid, "bad_x12")
                po_lines += 1
                qty_sum += q
                line_tot += q * p
            elif tag == "TDS":
                if len(el) != 2:
                    return u.inv(tid, "bad_x12")
                tds_c = u.csv_int(el[1], 1, 1000000000)
                if tds_c is None:
                    return u.inv(tid, "bad_x12")
            elif tag == "SE":
                if len(el) != 3:
                    return u.inv(tid, "bad_x12")
                se_cnt = u.csv_int(el[1], 1, 10000)
                se_ctrl = el[2].strip()
                if se_cnt is None:
                    return u.inv(tid, "bad_x12")
            else:
                return u.inv(tid, "bad_x12")
        if not tx_set or po_lines == 0 or tds_c is None or se_cnt is None:
            return u.inv(tid, "bad_x12")
        return {
            "task_id": tid,
            "status": "valid",
            "tx_set": tx_set,
            "po_lines": po_lines,
            "qty_sum": qty_sum,
            "line_total_cents": line_tot,
            "tds_cents": tds_c,
            "se_ok": se_cnt == len(segs) and se_ctrl == ctrl,
            "amt_balanced": line_tot == tds_c,
        }

    def fn_render_sl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["syslog_lines"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_syslog")
        facs = []
        sevs = []
        apps = []
        high_sev = 0
        for ln in lines:
            if not ln.startswith("<") or ">" not in ln:
                return u.inv(tid, "bad_syslog")
            gt = ln.find(">")
            pri = u.csv_int(ln[1:gt], 0, 191)
            if pri is None:
                return u.inv(tid, "bad_syslog")
            rest = ln[gt + 1:].split(" ", 5)
            if len(rest) < 6 or rest[0] != "1" or u.parse_date(rest[1]) is None:
                return u.inv(tid, "bad_syslog")
            host, app, pid, msg = rest[2], rest[3], rest[4], rest[5].strip()
            if not host or not app or not (pid == "-" or u.digits(pid)) or not msg:
                return u.inv(tid, "bad_syslog")
            fac = pri // 8
            sev = pri % 8
            facs.append(fac)
            sevs.append(sev)
            apps.append(app)
            if sev <= 3:
                high_sev += 1
        return {
            "task_id": tid,
            "status": "valid",
            "record_count": len(lines),
            "facilities": facs,
            "severities": sevs,
            "apps": apps,
            "high_sev_cnt": high_sev,
            "rfc_ok": True,
        }

    def fn_render_vn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ws = u.int_in(d["wsum"], 0, 10000)
        cd = u.int_in(d["check_digit"], 0, 10)
        if None in (ws, cd):
            return u.inv(tid, "bad_input")
        exp = ws % 11
        return {
            "task_id": tid,
            "status": "valid",
            "expected_mod11": exp,
            "is_x_digit": exp == 10,
            "vin_valid": exp == cd,
        }

    def fn_render_xm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["xml_raw"], 220)
        if raw is None or not raw.startswith("<") or not raw.endswith(">"):
            return u.inv(tid, "bad_xml")
        def _coerce(s):
            if s == "true":
                return True
            if s == "false":
                return False
            iv = u.csv_int(s, -10**9, 10**9)
            return iv if iv is not None else s
        stack = []
        root_tag = ""
        elem_cnt = attr_cnt = max_depth = 0
        int_cnt = bool_cnt = str_cnt = 0
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            txt = raw[i:lt].strip()
            if txt:
                if not stack:
                    return u.inv(tid, "bad_xml")
                val = _coerce(txt)
                if type(val) is bool:
                    bool_cnt += 1
                elif type(val) is int:
                    int_cnt += 1
                else:
                    str_cnt += 1
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body:
                return u.inv(tid, "bad_xml")
            if body.startswith("/"):
                cname = body[1:].strip()
                if not stack or stack[-1] != cname:
                    return u.inv(tid, "bad_xml")
                stack.pop()
                continue
            sc = body.endswith("/")
            clean = body[:-1].strip() if sc else body
            toks = clean.split()
            tname = toks[0]
            if not root_tag:
                root_tag = tname
            elem_cnt += 1
            depth = len(stack) + 1
            if depth > max_depth:
                max_depth = depth
            for a in toks[1:]:
                if "=" not in a:
                    return u.inv(tid, "bad_xml")
                av = a.split("=", 1)[1].strip("'\"")
                attr_cnt += 1
                val = _coerce(av)
                if type(val) is bool:
                    bool_cnt += 1
                elif type(val) is int:
                    int_cnt += 1
                else:
                    str_cnt += 1
            if not sc:
                stack.append(tname)
        if stack or elem_cnt == 0:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "root_tag": root_tag,
            "elem_cnt": elem_cnt,
            "attr_cnt": attr_cnt,
            "max_depth": max_depth,
            "int_vals": int_cnt,
            "bool_vals": bool_cnt,
            "str_vals": str_cnt,
        }

    def fn_render_un(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["paths_tot"], 1, 1000000)
        na = u.int_in(d["non_ascii"], 0, 1000000)
        cl = u.int_in(d["collisions"], 0, 1000000)
        if None in (pt, na, cl) or na > pt or cl > na:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "non_ascii_bps": u.div_he(na * 10000, pt),
            "xplat_safe": cl == 0,
        }

    RENDER_FNS = {
        "std-x12-850-810-edi-extract": fn_render_xe,
        "syslog-rfc5424-parse": fn_render_sl,
        "vin-check-digit": fn_render_vn,
        "xml-to-typed-json": fn_render_xm,
        "std-unicode-nfd-nfc-path-collide": fn_render_un,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "vcd_u": "std-vcard-v3-to-v4-rfc6350-upgrade",
        "k8s_y": "std-yaml-k8s-manifest-split-sort",
        "zip_a": "std-zip-central-dir-path-audit",
        "vlt_n": "vault-note-organize",
        "vcd_d": "vcard-contact-dedupe",
    }

    def fn_render_vu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["vcard_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if len(lines) < 4 or lines[0] != "BEGIN=VCARD" or lines[-1] != "END=VCARD":
            return u.inv(tid, "bad_vcard")
        obsolete = {"LABEL", "MAILER", "AGENT", "CLASS", "SORT-STRING"}
        ver = ""
        fn = ""
        dropped = []
        kept = 0
        tel_upgraded = 0
        for ln in lines[1:-1]:
            if "=" not in ln:
                return u.inv(tid, "bad_vcard")
            head, val = ln.rsplit("=", 1)
            head, val = head.strip(), val.strip()
            pname = head.split(";", 1)[0].upper()
            if pname == "VERSION":
                if val not in ("2.1", "3.0", "4.0"):
                    return u.inv(tid, "bad_vcard")
                ver = val
            elif pname == "FN":
                fn = val
                kept += 1
            elif pname in obsolete:
                dropped.append(pname)
            else:
                if pname == "TEL" and "TYPE=" in head.upper():
                    tel_upgraded += 1
                kept += 1
        if not ver or not fn:
            return u.inv(tid, "bad_vcard")
        dr_sorted = sorted(set(dropped))
        return {
            "task_id": tid,
            "status": "valid",
            "orig_version": ver,
            "new_version": "4.0",
            "kept_props": kept,
            "tel_upgraded": tel_upgraded,
            "dropped_props": dr_sorted,
            "lossless": len(dr_sorted) == 0,
        }

    def fn_render_ky(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["k8s_stream"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        rank = {"Namespace": 0, "ConfigMap": 1, "Secret": 2, "Service": 3, "Deployment": 4, "StatefulSet": 5, "Ingress": 6}
        docs = [x.strip() for x in raw.split("---") if x.strip()]
        if not docs:
            return u.inv(tid, "bad_yaml")
        parsed = []
        seen = set()
        for doc in docs:
            kv = {}
            for pair in doc.split(";"):
                if "=" not in pair:
                    return u.inv(tid, "bad_yaml")
                k, v = pair.split("=", 1)
                kv[k.strip()] = v.strip()
            kd, ns, nm = kv.get("kind", ""), kv.get("ns", ""), kv.get("name", "")
            _dns = re.compile(r"\A[a-z0-9](?:[-a-z0-9.]*[a-z0-9])?\Z")
            if kd not in rank or not ns or not nm or (kd, ns, nm) in seen:
                return u.inv(tid, "bad_yaml")
            if ".." in ns or ".." in nm or not _dns.fullmatch(ns) or not _dns.fullmatch(nm):
                return u.inv(tid, "bad_yaml")
            seen.add((kd, ns, nm))
            parsed.append((rank[kd], ns, kd, nm))
        parsed.sort()
        files = [f"{i:02d}-{ns}-{kd.lower()}-{nm}.yml" for i, (_, ns, kd, nm) in enumerate(parsed, 1)]
        nss = {ns for _, ns, _, _ in parsed}
        kds = {kd for _, _, kd, _ in parsed}
        return {
            "task_id": tid,
            "status": "valid",
            "doc_count": len(parsed),
            "kind_count": len(kds),
            "ns_count": len(nss),
            "file_plan": files,
            "multi_ns": len(nss) > 1,
        }

    def fn_render_zp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries_n"], 1, 1000000)
        sp = u.int_in(d["slip_paths"], 0, 1000000)
        sy = u.int_in(d["symlinks_n"], 0, 1000000)
        if None in (en, sp, sy) or sp > en or sy > en:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "flagged_entries": sp + sy,
            "extract_safe": sp == 0 and sy == 0,
        }

    def fn_render_vl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        nraw = u.str_id(d["notes_raw"], 220)
        mraw = u.str_id(d["move_map"], 140)
        if nraw is None or mraw is None:
            return u.inv(tid, "bad_input")
        moves = {}
        if mraw != "none":
            for seg in mraw.split(","):
                s = seg.strip()
                if "->" not in s:
                    return u.inv(tid, "bad_move")
                src, dst = s.split("->", 1)
                src, dst = src.strip(), dst.strip()
                if not src.endswith(".md") or not dst.endswith(".md") or ".." in dst:
                    return u.inv(tid, "bad_move")
                moves[src] = dst
        notes = {}
        for rec in nraw.split(";"):
            r = rec.strip()
            if not r:
                continue
            if "=" not in r:
                return u.inv(tid, "bad_vault")
            pth, meta = r.split("=", 1)
            pth = pth.strip()
            if not pth.endswith(".md") or pth in notes:
                return u.inv(tid, "bad_vault")
            tags = []
            links = []
            for tok in meta.split(","):
                t = tok.strip()
                if not t:
                    continue
                if t.startswith("#") and len(t) > 1:
                    tags.append(t)
                elif t.startswith("[[") and t.endswith("]]") and len(t) > 4:
                    links.append(t[2:-2].strip())
                else:
                    return u.inv(tid, "bad_vault")
            notes[pth] = (tags, links)
        if not notes:
            return u.inv(tid, "bad_vault")
        new_paths = {moves.get(p, p) for p in notes}
        moved_n = sum(1 for p in notes if p in moves)
        tagged_n = sum(1 for _, (tgs, _) in notes.items() if tgs)
        updated_links = 0
        broken = set()
        for _, (_, lks) in notes.items():
            for lk in lks:
                tgt = moves.get(lk, lk)
                if lk in moves:
                    updated_links += 1
                if tgt not in new_paths:
                    broken.add(tgt)
        bps = u.div_he(tagged_n * 10000, len(notes))
        return {
            "task_id": tid,
            "status": "valid",
            "notes_n": len(notes),
            "moved_n": moved_n,
            "updated_links": updated_links,
            "broken_links": sorted(broken),
            "tagged_bps": bps,
            "link_safe": len(broken) == 0,
        }

    def fn_render_vd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["contacts_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_contacts")
        contacts = []
        seen_ids = set()
        for r in recs:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 4 or not cols[0] or not cols[1] or cols[0] in seen_ids:
                return u.inv(tid, "bad_contacts")
            seen_ids.add(cols[0])
            em = cols[2].lower()
            ph = "".join(ch for ch in cols[3] if ch.isascii() and ch.isdigit())
            if not em and not ph:
                return u.inv(tid, "bad_contacts")
            contacts.append((cols[0], em, ph))
        n = len(contacts)
        parent = list(range(n))
        def _find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        em_idx = {}
        ph_idx = {}
        for idx, (_, em, ph) in enumerate(contacts):
            if em:
                if em in em_idx:
                    parent[_find(idx)] = _find(em_idx[em])
                else:
                    em_idx[em] = idx
            if ph:
                if ph in ph_idx:
                    parent[_find(idx)] = _find(ph_idx[ph])
                else:
                    ph_idx[ph] = idx
        clusters = {}
        for idx, (_, _, ph) in enumerate(contacts):
            r = _find(idx)
            clusters.setdefault(r, []).append(ph)
        merged = len(clusters)
        dupes = n - merged
        phone_merges = sum(max(0, len({p for p in phs if p}) - 1) for phs in clusters.values() if len(phs) > 1)
        return {
            "task_id": tid,
            "status": "valid",
            "contacts_in": n,
            "merged_contacts": merged,
            "dupe_count": dupes,
            "phone_merges": phone_merges,
            "dedupe_bps": u.div_he(dupes * 10000, n),
        }

    RENDER_FNS = {
        "std-vcard-v3-to-v4-rfc6350-upgrade": fn_render_vu,
        "std-yaml-k8s-manifest-split-sort": fn_render_ky,
        "std-zip-central-dir-path-audit": fn_render_zp,
        "vault-note-organize": fn_render_vl,
        "vcard-contact-dedupe": fn_render_vd,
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
