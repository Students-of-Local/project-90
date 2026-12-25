#!/usr/bin/env python3
"""Clean-room independent verifier for std-arxiv-oai-pmh-xml-extract."""
from __future__ import annotations
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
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

_CVSS_W = {
    "AV": {"N": "0.85", "A": "0.62", "L": "0.55", "P": "0.20"},
    "AC": {"L": "0.77", "H": "0.44"},
    "UI": {"N": "0.85", "R": "0.62"},
    "PR_U": {"N": "0.85", "L": "0.62", "H": "0.27"},
    "PR_C": {"N": "0.85", "L": "0.68", "H": "0.50"},
    "CIA": {"N": "0.0", "L": "0.22", "H": "0.56"},
    "E": {"X": "1.0", "U": "0.91", "P": "0.94", "F": "0.96", "H": "1.0"},
    "RL": {"X": "1.0", "O": "0.95", "T": "0.96", "W": "0.97", "U": "1.0"},
    "RC": {"X": "1.0", "U": "0.92", "R": "0.96", "C": "1.0"},
}

def _cvss_roundup(value: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 120
        ctx.rounding = ROUND_HALF_UP
        scaled = (value * Decimal("100000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        int_input = int(scaled)
        if int_input % 10000 == 0:
            return Decimal(int_input) / Decimal("100000")
        return Decimal(int_input // 10000 + 1) / Decimal("10")

def _cvss_x10(value: Decimal) -> int:
    with localcontext() as ctx:
        ctx.prec = 120
        ctx.rounding = ROUND_HALF_EVEN
        return int((value * Decimal("10")).to_integral_value(rounding=ROUND_HALF_EVEN))

def _cvss_v31_score(av: str, ac: str, pr: str, ui: str, scope: str, c: str, i: str, a: str, e: str, rl: str, rc: str) -> tuple[int, int, int, int, str]:
    with localcontext() as ctx:
        ctx.prec = 120
        ctx.rounding = ROUND_HALF_EVEN
        d = Decimal
        av_v = d(_CVSS_W["AV"][av])
        ac_v = d(_CVSS_W["AC"][ac])
        pr_v = d(_CVSS_W["PR_U"][pr] if scope == "U" else _CVSS_W["PR_C"][pr])
        ui_v = d(_CVSS_W["UI"][ui])
        c_v = d(_CVSS_W["CIA"][c])
        i_v = d(_CVSS_W["CIA"][i])
        a_v = d(_CVSS_W["CIA"][a])
        iss = d(1) - (d(1) - c_v) * (d(1) - i_v) * (d(1) - a_v)
        if iss == 0:
            impact = d(0)
        elif scope == "U":
            impact = d("6.42") * iss
        else:
            impact = d("7.52") * (iss - d("0.029")) - d("3.25") * (iss - d("0.02")) ** 15
        exploitability = d("8.22") * av_v * ac_v * pr_v * ui_v
        if impact <= 0:
            base = d(0)
        else:
            raw = impact + exploitability
            if scope == "C":
                raw = d("1.08") * raw
            if raw > d(10):
                raw = d(10)
            base = _cvss_roundup(raw)
        e_v = d(_CVSS_W["E"][e])
        rl_v = d(_CVSS_W["RL"][rl])
        rc_v = d(_CVSS_W["RC"][rc])
        temp = _cvss_roundup(base * e_v * rl_v * rc_v)
        base_x10 = int((base * d(10)).to_integral_value(rounding=ROUND_HALF_UP))
        temp_x10 = int((temp * d(10)).to_integral_value(rounding=ROUND_HALF_UP))
        imp_x10 = _cvss_x10(impact if impact > 0 else d(0))
        exp_x10 = _cvss_x10(exploitability)
        if base_x10 == 0:
            severity = "NONE"
        elif base_x10 <= 39:
            severity = "LOW"
        elif base_x10 <= 69:
            severity = "MEDIUM"
        elif base_x10 <= 89:
            severity = "HIGH"
        else:
            severity = "CRITICAL"
        return imp_x10, exp_x10, base_x10, temp_x10, severity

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
  "std-arxiv-oai-pmh-xml-extract": "std-arxiv-oai-pmh-xml-extract",
  "std-aws-iam-policy-action-extract": "std-aws-iam-policy-action-extract",
  "std-building-permit-code-extract": "std-building-permit-code-extract",
  "std-cda-ccda-xml-meds-extract": "std-cda-ccda-xml-meds-extract",
  "std-closing-disclosure-alta-extract": "std-closing-disclosure-alta-extract",
  "std-coa-lab-certificate-extract": "std-coa-lab-certificate-extract",
  "std-commercial-invoice-pack-extract": "std-commercial-invoice-pack-extract",
  "std-court-caption-docket-extract": "std-court-caption-docket-extract",
  "std-cpt-hcpcs-syntax-lint": "std-cpt-hcpcs-syntax-lint",
  "std-credit-card-stmt-apr-extract": "std-credit-card-stmt-apr-extract",
  "std-crossref-orcid-grant-extract": "std-crossref-orcid-grant-extract",
  "std-customs-entry-7501-extract": "std-customs-entry-7501-extract",
  "std-cvss-v31-vector-score-calc": "std-cvss-v31-vector-score-calc",
  "std-dicom-tag-header-extract": "std-dicom-tag-header-extract",
  "std-docker-compose-port-vol-extract": "std-docker-compose-port-vol-extract",
  "std-edifact-orders-invoic-extract": "std-edifact-orders-invoic-extract",
  "std-epub-opf-ncx-toc-extract": "std-epub-opf-ncx-toc-extract",
  "std-esg-utility-meter-bill-extract": "std-esg-utility-meter-bill-extract",
  "std-fasta-fastq-stats-extract": "std-fasta-fastq-stats-extract"
}
REQ_FIELDS = {
  "std-arxiv-oai-pmh-xml-extract": [
    "arxiv_xml"
  ],
  "std-aws-iam-policy-action-extract": [
    "iam_raw"
  ],
  "std-building-permit-code-extract": [
    "permit_raw"
  ],
  "std-cda-ccda-xml-meds-extract": [
    "ccda_xml"
  ],
  "std-closing-disclosure-alta-extract": [
    "cd_raw"
  ],
  "std-coa-lab-certificate-extract": [
    "coa_raw"
  ],
  "std-commercial-invoice-pack-extract": [
    "pack_raw",
    "max_kg"
  ],
  "std-court-caption-docket-extract": [
    "docket_raw"
  ],
  "std-cpt-hcpcs-syntax-lint": [
    "claims_raw"
  ],
  "std-credit-card-stmt-apr-extract": [
    "stmt_raw"
  ],
  "std-crossref-orcid-grant-extract": [
    "grant_raw"
  ],
  "std-customs-entry-7501-extract": [
    "cbp_raw"
  ],
  "std-cvss-v31-vector-score-calc": [
    "vec_str"
  ],
  "std-dicom-tag-header-extract": [
    "dcm_raw"
  ],
  "std-docker-compose-port-vol-extract": [
    "compose_spec"
  ],
  "std-edifact-orders-invoic-extract": [
    "edi_raw"
  ],
  "std-epub-opf-ncx-toc-extract": [
    "opf_xml",
    "nav_xml"
  ],
  "std-esg-utility-meter-bill-extract": [
    "bill_raw",
    "budget_c"
  ],
  "std-fasta-fastq-stats-extract": [
    "seq_raw",
    "min_q30_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-arxiv-oai-pmh-xml-extract": [
    "arxiv_xml"
  ],
  "std-aws-iam-policy-action-extract": [
    "iam_raw"
  ],
  "std-building-permit-code-extract": [
    "permit_raw"
  ],
  "std-cda-ccda-xml-meds-extract": [
    "ccda_xml"
  ],
  "std-closing-disclosure-alta-extract": [
    "cd_raw"
  ],
  "std-coa-lab-certificate-extract": [
    "coa_raw"
  ],
  "std-commercial-invoice-pack-extract": [
    "max_kg",
    "pack_raw"
  ],
  "std-court-caption-docket-extract": [
    "docket_raw"
  ],
  "std-cpt-hcpcs-syntax-lint": [
    "claims_raw"
  ],
  "std-credit-card-stmt-apr-extract": [
    "stmt_raw"
  ],
  "std-crossref-orcid-grant-extract": [
    "grant_raw"
  ],
  "std-customs-entry-7501-extract": [
    "cbp_raw"
  ],
  "std-cvss-v31-vector-score-calc": [
    "vec_str"
  ],
  "std-dicom-tag-header-extract": [
    "dcm_raw"
  ],
  "std-docker-compose-port-vol-extract": [
    "compose_spec"
  ],
  "std-edifact-orders-invoic-extract": [
    "edi_raw"
  ],
  "std-epub-opf-ncx-toc-extract": [
    "nav_xml",
    "opf_xml"
  ],
  "std-esg-utility-meter-bill-extract": [
    "bill_raw",
    "budget_c"
  ],
  "std-fasta-fastq-stats-extract": [
    "min_q30_bps",
    "seq_raw"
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
        'std-arxiv-oai-pmh-xml-extract': 'std-arxiv-oai-pmh-xml-extract',
        'std-aws-iam-policy-action-extract': 'std-aws-iam-policy-action-extract',
        'std-building-permit-code-extract': 'std-building-permit-code-extract',
        'std-cda-ccda-xml-meds-extract': 'std-cda-ccda-xml-meds-extract',
        'std-closing-disclosure-alta-extract': 'std-closing-disclosure-alta-extract',
    }

    def fn_check_arx_oai(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            xml = u.str_id(d["arxiv_xml"], 220)
            if xml is None:
                return u.inv(tid, "bad_input")
            is_atom = xml.startswith("<entry>") and xml.endswith("</entry>")
            is_oai = xml.startswith("<arXiv>") and xml.endswith("</arXiv>")
            if not (is_atom or is_oai):
                return u.inv(tid, "bad_xml")
            def get_el(s, tag):
                a = s.find("<" + tag + ">")
                if a < 0:
                    return None
                b = s.find("</" + tag + ">", a + len(tag) + 2)
                if b < 0:
                    return None
                return s[a + len(tag) + 2:b].strip()
            id_s = get_el(xml, "id")
            ttl = get_el(xml, "title")
            if not id_s or not ttl:
                return u.inv(tid, "bad_xml")
            for pfx in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "oai:arXiv.org:", "arXiv:"):
                if id_s.startswith(pfx):
                    id_s = id_s[len(pfx):]
                    break
            vno = 1
            vp = id_s.rfind("v")
            if vp >= 0:
                vn = u.csv_int(id_s[vp + 1:], 1, 99)
                if vn is None:
                    return u.inv(tid, "bad_arxiv_id")
                vno = vn
                id_s = id_s[:vp]
            dot = id_s.find(".")
            if dot != 4 or id_s.count(".") != 1:
                return u.inv(tid, "bad_arxiv_id")
            yymm, seq = id_s[:4], id_s[5:]
            if not u.digits(yymm) or not u.digits(seq) or len(seq) not in (4, 5):
                return u.inv(tid, "bad_arxiv_id")
            if not (1 <= int(yymm[2:]) <= 12):
                return u.inv(tid, "bad_arxiv_id")
            cl = []
            idx = 0
            while True:
                k0 = xml.find("<category ", idx)
                if k0 < 0:
                    break
                k1 = xml.find("/>", k0)
                if k1 < 0:
                    return u.inv(tid, "bad_xml")
                chunk = xml[k0:k1]
                t0 = chunk.find("term='")
                if t0 < 0:
                    return u.inv(tid, "bad_xml")
                t1 = chunk.find("'", t0 + 6)
                if t1 < 0:
                    return u.inv(tid, "bad_xml")
                val = chunk[t0 + 6:t1].strip()
                if val:
                    cl.append(val)
                idx = k1 + 2
            cs_el = get_el(xml, "categories")
            if cs_el:
                for tok in cs_el.split():
                    cl.append(tok.strip())
            if len(cl) == 0:
                return u.inv(tid, "bad_xml")
            return {
                "task_id": tid,
                "status": "valid",
                "arxiv_id": id_s,
                "version": vno,
                "primary_category": cl[0],
                "categories": sorted(set(cl)),
                "title": ttl,
            }

    def fn_check_iam_act(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["iam_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 8:
            return u.inv(tid, "bad_input")
        sc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ac = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:*_-")
        rc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:/*_.-")
        sids = set()
        na = wa = wr = dn = 0
        is_adm = False
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"sid", "eff", "act", "res"}:
                return u.inv(tid, "bad_input")
            si, ef = mp["sid"], mp["eff"]
            if len(si) < 2 or len(si) > 20 or si in sids or not set(si).issubset(sc) or ef not in ("Allow", "Deny"):
                return u.inv(tid, "bad_input")
            al = [z.strip() for z in mp["act"].split(",")]
            rl = [z.strip() for z in mp["res"].split(",")]
            if not (1 <= len(al) <= 6) or not (1 <= len(rl) <= 4):
                return u.inv(tid, "bad_input")
            if any(not a or len(a) > 32 or not set(a).issubset(ac) or (a != "*" and ":" not in a) for a in al):
                return u.inv(tid, "bad_input")
            if any(not r or len(r) > 48 or not set(r).issubset(rc) or (r != "*" and not r.startswith("arn:aws:")) for r in rl):
                return u.inv(tid, "bad_input")
            sids.add(si)
            na += len(al)
            if ef == "Deny":
                dn += 1
            else:
                fa = any(a == "*" or a.endswith(":*") for a in al)
                fr = "*" in rl
                wa += 1 if fa else 0
                wr += 1 if fr else 0
                if fr and ("*" in al or "iam:*" in al):
                    is_adm = True
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(sids),
            "action_count": na,
            "deny_count": dn,
            "wildcard_actions": wa,
            "wildcard_resources": wr,
            "admin_risk": is_adm,
            "least_priv_ok": (wa == 0) and (wr == 0) and (not is_adm),
        }

    def fn_check_bld_prm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["permit_raw"], 180)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"occ", "val_c", "plan_bps", "insp_bps", "paid_c"}:
            return u.inv(tid, "bad_input")
        oc = mp["occ"]
        if oc not in ("R1", "R2", "B", "M", "S1", "I2"):
            return u.inv(tid, "bad_input")
        vl = u.csv_int(mp["val_c"], 10000, 10000000000)
        pl = u.csv_int(mp["plan_bps"], 0, 2000)
        ip = u.csv_int(mp["insp_bps"], 0, 2000)
        pd = u.csv_int(mp["paid_c"], 0, 10000000000)
        if any(x is None for x in (vl, pl, ip, pd)):
            return u.inv(tid, "bad_input")
        p_fee = rhe(vl * pl, 10000)
        i_fee = rhe(vl * ip, 10000)
        t_fee = p_fee + i_fee
        due = t_fee - pd
        return {
            "task_id": tid,
            "status": "valid",
            "occupancy": oc,
            "is_residential": oc in ("R1", "R2"),
            "plan_fee_c": p_fee,
            "insp_fee_c": i_fee,
            "total_fee_c": t_fee,
            "balance_due_c": due,
            "fee_paid_ok": due <= 0,
        }

    def fn_check_cda_med(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            absent = [k for k in req if d.get(k) is None]
            if absent:
                return u.need(tid, absent)
            xml = u.str_id(d["ccda_xml"], 220)
            if xml is None:
                return u.inv(tid, "bad_input")
            if not xml.startswith("<ccda>") or not xml.endswith("</ccda>"):
                return u.inv(tid, "bad_xml")
            body = xml[len("<ccda>"):-len("</ccda>")].strip()
            def read_attrs(txt):
                mp = {}
                j = 0
                while j < len(txt):
                    while j < len(txt) and txt[j] == " ":
                        j += 1
                    if j >= len(txt):
                        break
                    e = txt.find("='", j)
                    if e <= j:
                        return None
                    k = txt[j:e].strip()
                    q = txt.find("'", e + 2)
                    if q < 0 or not k:
                        return None
                    mp[k] = txt[e + 2:q].strip()
                    j = q + 1
                return mp
            m_list = []
            a_list = []
            p = 0
            while p < len(body):
                if body[p] == " ":
                    p += 1
                    continue
                if body[p] != "<":
                    return u.inv(tid, "bad_xml")
                cl = body.find("/>", p)
                if cl < 0:
                    return u.inv(tid, "bad_xml")
                seg = body[p + 1:cl].strip()
                parts = seg.split(" ", 1)
                if len(parts) != 2:
                    return u.inv(tid, "bad_xml")
                kind, rest = parts
                kv = read_attrs(rest)
                if kv is None:
                    return u.inv(tid, "bad_xml")
                if kind == "med":
                    c, nm, ds, st = kv.get("code", ""), kv.get("name", ""), kv.get("dose", ""), kv.get("status", "")
                    if not u.digits(c) or not nm or not ds or st not in {"active", "completed", "stopped"}:
                        return u.inv(tid, "bad_cda")
                    m_list.append({"code": c, "dose": ds, "name": nm, "status": st})
                elif kind == "allergy":
                    c, nm, sv = kv.get("code", ""), kv.get("name", ""), kv.get("sev", "")
                    if not u.digits(c) or not nm or sv not in {"low", "moderate", "high"}:
                        return u.inv(tid, "bad_cda")
                    a_list.append({"code": c, "name": nm, "severity": sv})
                else:
                    return u.inv(tid, "bad_xml")
                p = cl + 2
            if len(m_list) + len(a_list) == 0:
                return u.inv(tid, "bad_xml")
            act_n = len([x for x in m_list if x["status"] == "active"])
            hi_n = len([x for x in a_list if x["severity"] == "high"])
            return {
                "task_id": tid,
                "status": "valid",
                "medications": m_list,
                "allergies": a_list,
                "active_med_count": act_n,
                "high_severity_allergies": hi_n,
                "rxnorm_valid": True,
            }

    def fn_check_alt_cls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cd_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"cash_c", "items"}:
            return u.inv(tid, "bad_input")
        csh = u.csv_int(mp["cash_c"], 0, 10000000000)
        if csh is None:
            return u.inv(tid, "bad_input")
        its = [z.strip() for z in mp["items"].split(",")]
        if len(its) < 1 or len(its) > 12:
            return u.inv(tid, "bad_input")
        lc = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        lbls = set()
        s_d = s_f = s_c = 0
        for it in its:
            cs = [c.strip() for c in it.split(":")]
            if len(cs) != 3:
                return u.inv(tid, "bad_input")
            sc, lb, av = cs
            if sc not in ("due", "fee", "cred") or len(lb) < 2 or len(lb) > 16 or lb in lbls or not set(lb).issubset(lc):
                return u.inv(tid, "bad_input")
            amt = u.csv_int(av, 1, 10000000000)
            if amt is None:
                return u.inv(tid, "bad_input")
            lbls.add(lb)
            if sc == "due":
                s_d += amt
            elif sc == "fee":
                s_f += amt
            else:
                s_c += amt
        net = s_d + s_f - s_c
        dif = csh - net
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lbls),
            "due_c": s_d,
            "fees_c": s_f,
            "cred_c": s_c,
            "calc_cash_c": net,
            "delta_c": dif,
            "balanced": (dif == 0) and (net >= 0),
        }

    CHECK_FNS = {
        'std-arxiv-oai-pmh-xml-extract': fn_check_arx_oai,
        'std-aws-iam-policy-action-extract': fn_check_iam_act,
        'std-building-permit-code-extract': fn_check_bld_prm,
        'std-cda-ccda-xml-meds-extract': fn_check_cda_med,
        'std-closing-disclosure-alta-extract': fn_check_alt_cls,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        'std-coa-lab-certificate-extract': 'std-coa-lab-certificate-extract',
        'std-commercial-invoice-pack-extract': 'std-commercial-invoice-pack-extract',
        'std-court-caption-docket-extract': 'std-court-caption-docket-extract',
        'std-cpt-hcpcs-syntax-lint': 'std-cpt-hcpcs-syntax-lint',
        'std-credit-card-stmt-apr-extract': 'std-credit-card-stmt-apr-extract',
    }

    def fn_check_coa_lab(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["coa_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        nc = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        names = set()
        fail = []
        for rec in recs:
            mp = {}
            for tok in rec.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"name", "val", "lo", "hi"}:
                return u.inv(tid, "bad_input")
            nm = mp["name"]
            if len(nm) < 2 or len(nm) > 20 or nm in names or not set(nm).issubset(nc):
                return u.inv(tid, "bad_input")
            v = u.csv_int(mp["val"], -100000, 100000)
            lo = u.csv_int(mp["lo"], -100000, 100000)
            hi = u.csv_int(mp["hi"], -100000, 100000)
            if any(x is None for x in (v, lo, hi)) or lo > hi:
                return u.inv(tid, "bad_input")
            names.add(nm)
            if v < lo or v > hi:
                fail.append(nm)
        n_t = len(names)
        n_p = n_t - len(fail)
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": n_t,
            "pass_count": n_p,
            "oos_tests": sorted(fail),
            "pass_bps": rhe(n_p * 10000, n_t),
            "coa_pass": not fail,
        }

    def fn_check_cin_pck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["pack_raw"], 210)
        lim = u.int_in(d["max_kg"], 1, 50000)
        if txt is None or lim is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        codes = set()
        ng = tg = 0
        for rec in recs:
            mp = {}
            for tok in rec.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"hs", "qty", "unit_g", "tare_g"}:
                return u.inv(tid, "bad_input")
            hs = mp["hs"]
            if len(hs) < 6 or len(hs) > 10 or not u.digits(hs):
                return u.inv(tid, "bad_input")
            q = u.csv_int(mp["qty"], 1, 10000)
            ug = u.csv_int(mp["unit_g"], 1, 100000)
            tr = u.csv_int(mp["tare_g"], 0, 50000)
            if any(x is None for x in (q, ug, tr)):
                return u.inv(tid, "bad_input")
            codes.add(hs)
            ng += q * ug
            tg += tr
        gg = ng + tg
        kg = (gg + 999) // 1000
        return {
            "task_id": tid,
            "status": "valid",
            "carton_count": len(recs),
            "unique_hs": len(codes),
            "net_g": ng,
            "gross_g": gg,
            "gross_kg_ceil": kg,
            "weight_ok": kg <= lim,
        }

    def fn_check_crt_dkt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["docket_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"case", "plt", "def", "filings"}:
            return u.inv(tid, "bad_input")
        cn, p1, p2 = mp["case"], mp["plt"], mp["def"]
        parts = cn.split("-")
        if len(parts) != 3 or len(parts[0]) != 4 or len(parts[1]) != 2 or len(parts[2]) != 5:
            return u.inv(tid, "bad_input")
        if not u.digits(parts[0]) or not u.digits(parts[2]) or not all("A" <= c <= "Z" for c in parts[1]):
            return u.inv(tid, "bad_input")
        yr = int(parts[0])
        if yr < 1990 or yr > 2099:
            return u.inv(tid, "bad_input")
        pc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ._-")
        cc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
        if len(p1) < 2 or len(p1) > 32 or len(p2) < 2 or len(p2) > 32 or not set(p1).issubset(pc) or not set(p2).issubset(pc):
            return u.inv(tid, "bad_input")
        fs = [z.strip() for z in mp["filings"].split(",")]
        if len(fs) < 1 or len(fs) > 10:
            return u.inv(tid, "bad_input")
        last_s = 0
        dts = []
        for f in fs:
            cols = [c.strip() for c in f.split(":")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            sq = u.csv_int(cols[0], 1, 999)
            dt = u.parse_date(cols[1])
            kd = cols[2]
            if sq is None or dt is None or sq <= last_s or len(kd) < 2 or len(kd) > 16 or not set(kd).issubset(cc):
                return u.inv(tid, "bad_input")
            last_s = sq
            dts.append((dt, cols[1]))
        ok_ord = all(a[0] <= b[0] for a, b in zip(dts, dts[1:]))
        return {
            "task_id": tid,
            "status": "valid",
            "case_year": yr,
            "case_type": parts[1],
            "filing_count": len(dts),
            "first_date": dts[0][1],
            "last_date": dts[-1][1],
            "chron_ok": ok_ord,
            "docket_ok": ok_ord and (p1.lower() != p2.lower()),
        }

    def fn_check_cpt_hcp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["claims_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        al = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        up = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        nc = nh = bc = bm = dm = 0
        for rec in recs:
            mp = {}
            for seg in rec.split(";"):
                s = seg.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"code", "mod"}:
                return u.inv(tid, "bad_input")
            c, m = mp["code"], mp["mod"]
            if len(c) < 1 or len(c) > 12 or not set(c).issubset(al):
                return u.inv(tid, "bad_input")
            if len(c) == 5 and u.digits(c):
                nc += 1
            elif len(c) == 5 and "A" <= c[0] <= "V" and u.digits(c[1:]):
                nh += 1
            else:
                bc += 1
            if m != "none":
                ml = [z.strip() for z in m.split(",")]
                if len(ml) < 1 or len(ml) > 3 or any(len(x) < 1 or len(x) > 4 or not set(x).issubset(al) for x in ml):
                    return u.inv(tid, "bad_input")
                if len(set(ml)) < len(ml):
                    dm += 1
                bm += sum(1 for x in ml if len(x) != 2 or not set(x).issubset(up))
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(recs),
            "cpt_count": nc,
            "hcpcs_count": nh,
            "bad_code_cnt": bc,
            "bad_mod_cnt": bm,
            "dup_mod_cnt": dm,
            "lint_ok": (bc == 0) and (bm == 0) and (dm == 0),
        }

    def fn_check_cc_apr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["stmt_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"prev_c", "apr_bps", "end_c", "txns"}:
            return u.inv(tid, "bad_input")
        pr = u.csv_int(mp["prev_c"], 0, 1000000000)
        ap = u.csv_int(mp["apr_bps"], 0, 5000)
        en = u.csv_int(mp["end_c"], 0, 1000000000)
        if any(x is None for x in (pr, ap, en)):
            return u.inv(tid, "bad_input")
        ts = [z.strip() for z in mp["txns"].split(",")]
        if len(ts) < 1 or len(ts) > 12:
            return u.inv(tid, "bad_input")
        sums = {"chg": 0, "pay": 0, "fee": 0, "int": 0}
        for t in ts:
            co = t.find(":")
            if co <= 0:
                return u.inv(tid, "bad_input")
            k, vs = t[:co].strip(), t[co + 1:].strip()
            am = u.csv_int(vs, 1, 1000000000)
            if k not in sums or am is None:
                return u.inv(tid, "bad_input")
            sums[k] += am
        ce = pr + sums["chg"] + sums["fee"] + sums["int"] - sums["pay"]
        df = en - ce
        return {
            "task_id": tid,
            "status": "valid",
            "txn_count": len(ts),
            "chg_c": sums["chg"],
            "pay_c": sums["pay"],
            "fee_c": sums["fee"],
            "int_c": sums["int"],
            "monthly_rate_bps": rhe(ap, 12),
            "calc_end_c": ce,
            "delta_c": df,
            "reconciled": df == 0,
        }

    CHECK_FNS = {
        'std-coa-lab-certificate-extract': fn_check_coa_lab,
        'std-commercial-invoice-pack-extract': fn_check_cin_pck,
        'std-court-caption-docket-extract': fn_check_crt_dkt,
        'std-cpt-hcpcs-syntax-lint': fn_check_cpt_hcp,
        'std-credit-card-stmt-apr-extract': fn_check_cc_apr,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        'std-crossref-orcid-grant-extract': 'std-crossref-orcid-grant-extract',
        'std-customs-entry-7501-extract': 'std-customs-entry-7501-extract',
        'std-cvss-v31-vector-score-calc': 'std-cvss-v31-vector-score-calc',
        'std-dicom-tag-header-extract': 'std-dicom-tag-header-extract',
        'std-docker-compose-port-vol-extract': 'std-docker-compose-port-vol-extract',
    }

    def fn_check_crf_orc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["grant_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        fc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789./_-")
        oc_s = set("0123456789X-")
        ac = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ok_f = ok_o = 0
        aws = set()
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"funder", "orcid", "award"}:
                return u.inv(tid, "bad_input")
            fn, oi, aw = mp["funder"], mp["orcid"], mp["award"]
            if len(fn) < 5 or len(fn) > 40 or not set(fn).issubset(fc):
                return u.inv(tid, "bad_input")
            if len(oi) < 5 or len(oi) > 30 or not set(oi).issubset(oc_s):
                return u.inv(tid, "bad_input")
            if len(aw) < 2 or len(aw) > 24 or not set(aw).issubset(ac):
                return u.inv(tid, "bad_input")
            aws.add(aw)
            if fn[:9] == "10.13039/" and 5 <= len(fn[9:]) <= 12 and u.digits(fn[9:]):
                ok_f += 1
            gp = oi.split("-")
            if len(gp) == 4 and all(len(g) == 4 for g in gp):
                raw15 = gp[0] + gp[1] + gp[2] + gp[3][:3]
                c_dig = gp[3][3]
                if u.digits(raw15) and (c_dig == "X" or u.digits(c_dig)):
                    acc = 0
                    for c in raw15:
                        acc = (acc + int(c)) * 2
                    rem = acc % 11
                    res = (12 - rem) % 11
                    want = "X" if res == 10 else str(res)
                    if c_dig == want:
                        ok_o += 1
        tot = len(recs)
        return {
            "task_id": tid,
            "status": "valid",
            "grant_count": tot,
            "valid_funder_cnt": ok_f,
            "valid_orcid_cnt": ok_o,
            "unique_awards": len(aws),
            "all_valid": (ok_f == tot) and (ok_o == tot),
        }

    def fn_check_cbp_7501(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cbp_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"hmf_bps", "paid_c", "lines"}:
            return u.inv(tid, "bad_input")
        hb = u.csv_int(mp["hmf_bps"], 0, 500)
        pd = u.csv_int(mp["paid_c"], 0, 10000000000)
        if hb is None or pd is None:
            return u.inv(tid, "bad_input")
        ls = [z.strip() for z in mp["lines"].split(",")]
        if len(ls) < 1 or len(ls) > 10:
            return u.inv(tid, "bad_input")
        tv = dc = 0
        for ln in ls:
            cs = [c.strip() for c in ln.split(":")]
            if len(cs) != 3:
                return u.inv(tid, "bad_input")
            hp = cs[0].split(".")
            if len(hp) != 3 or len(hp[0]) != 4 or len(hp[1]) != 2 or len(hp[2]) != 4 or not all(u.digits(p) for p in hp):
                return u.inv(tid, "bad_input")
            v = u.csv_int(cs[1], 100, 1000000000)
            b = u.csv_int(cs[2], 0, 5000)
            if v is None or b is None:
                return u.inv(tid, "bad_input")
            tv += v
            dc += rhe(v * b, 10000)
        hc = rhe(tv * hb, 10000)
        td = dc + hc
        df = pd - td
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(ls),
            "total_val_c": tv,
            "duty_c": dc,
            "hmf_c": hc,
            "total_due_c": td,
            "delta_c": df,
            "reconciled": df == 0,
        }

    def fn_check_cvs_v31(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["vec_str"], 120)
        if txt is None or not txt.isascii() or txt[:9] != "CVSS:3.1/":
            return u.inv(tid, "bad_input")
        ps = txt[9:].split("/")
        if len(ps) < 8 or len(ps) > 11:
            return u.inv(tid, "bad_input")
        mp = {}
        for p in ps:
            co = p.find(":")
            if co <= 0:
                return u.inv(tid, "bad_input")
            k, v = p[:co], p[co + 1:]
            if not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        base_k = {"AV", "AC", "PR", "UI", "S", "C", "I", "A"}
        tmp_k = {"E", "RL", "RC"}
        if not base_k.issubset(mp) or not set(mp).issubset(base_k | tmp_k):
            return u.inv(tid, "bad_input")
        sc = mp["S"]
        if sc not in ("U", "C"):
            return u.inv(tid, "bad_input")
        w_pr = _CVSS_W["PR_U"] if sc == "U" else _CVSS_W["PR_C"]
        if mp["AV"] not in _CVSS_W["AV"] or mp["AC"] not in _CVSS_W["AC"] or mp["PR"] not in w_pr or mp["UI"] not in _CVSS_W["UI"]:
            return u.inv(tid, "bad_input")
        if mp["C"] not in _CVSS_W["CIA"] or mp["I"] not in _CVSS_W["CIA"] or mp["A"] not in _CVSS_W["CIA"]:
            return u.inv(tid, "bad_input")
        e, rl, rc = mp.get("E", "X"), mp.get("RL", "X"), mp.get("RC", "X")
        if e not in _CVSS_W["E"] or rl not in _CVSS_W["RL"] or rc not in _CVSS_W["RC"]:
            return u.inv(tid, "bad_input")
        im, ex, bs, tm, sv = _cvss_v31_score(
            mp["AV"], mp["AC"], mp["PR"], mp["UI"], sc,
            mp["C"], mp["I"], mp["A"], e, rl, rc,
        )
        return {
            "task_id": tid,
            "status": "valid",
            "scope_changed": sc == "C",
            "has_temporal": any(k in mp for k in ("E", "RL", "RC")),
            "imp_x10": im,
            "exp_x10": ex,
            "base_x10": bs,
            "temp_x10": tm,
            "severity": sv,
        }

    def fn_check_dcm_tag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["dcm_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 5 or len(recs) > 12:
            return u.inv(tid, "bad_input")
        hd = set("0123456789ABCDEF")
        mp = {}
        for rec in recs:
            eq = rec.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = rec[:eq].strip(), rec[eq + 1:].strip()
            if len(k) != 9 or k[4] != "," or not set(k[:4]).issubset(hd) or not set(k[5:]).issubset(hd) or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if not {"0008,0060", "0028,0010", "0028,0011", "0028,0100", "0028,0101"}.issubset(mp):
            return u.inv(tid, "bad_input")
        md = mp["0008,0060"]
        if md not in ("CT", "MR", "CR", "DX", "US", "PT"):
            return u.inv(tid, "bad_input")
        rw = u.csv_int(mp["0028,0010"], 16, 8192)
        cl = u.csv_int(mp["0028,0011"], 16, 8192)
        ba = u.csv_int(mp["0028,0100"], 8, 32)
        bs = u.csv_int(mp["0028,0101"], 1, 32)
        fr = u.csv_int(mp.get("0028,0008", "1"), 1, 2000)
        if any(x is None for x in (rw, cl, ba, bs, fr)) or ba not in (8, 16, 32):
            return u.inv(tid, "bad_input")
        px = rw * cl * fr
        rb = px * (ba >> 3)
        has_p = "0010,0010" in mp and mp["0010,0010"] != "ANON"
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": len(mp),
            "modality": md,
            "rows_px": rw,
            "cols_px": cl,
            "frames": fr,
            "pixel_count": px,
            "raw_bytes": rb,
            "has_phi": has_p,
            "geom_ok": (bs <= ba) and (not has_p),
        }

    def fn_check_dck_cmp(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            txt = u.str_id(d["compose_spec"], 220)
            if txt is None:
                return u.inv(tid, "bad_input")
            n_svc = 0
            n_prt = 0
            n_vol = 0
            net_set = set()
            errs = set()
            names = set()
            bad_env = {"PASSWORD", "SECRET", "API_KEY", "TOKEN"}
            cmp_keys = {"svc", "image", "ports", "vols", "nets", "env"}
            for seg in txt.split("|"):
                obj = {}
                for item in seg.split(";"):
                    s = item.strip()
                    if not s:
                        continue
                    eq = s.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_compose")
                    k = s[:eq].strip()
                    if not k or k in obj or k not in cmp_keys:
                        return u.inv(tid, "bad_compose")
                    obj[k] = s[eq + 1:].strip()
                nm = obj.get("svc", "")
                im = obj.get("image", "")
                if not nm or not im or nm in names:
                    return u.inv(tid, "bad_compose")
                names.add(nm)
                n_svc += 1
                pinned = (("@sha256:" in im) or (":" in im and not im.endswith(":latest")))
                if not pinned:
                    errs.add("unpinned_image")
                for pr in [x.strip() for x in obj.get("ports", "").split(",") if x.strip()]:
                    if ":" not in pr:
                        return u.inv(tid, "bad_compose")
                    n_prt += 1
                    if not pr.startswith(("127.0.0.1:", "localhost:")):
                        errs.add("public_port")
                for vl in [x.strip() for x in obj.get("vols", "").split(",") if x.strip()]:
                    if ":" not in vl:
                        return u.inv(tid, "bad_compose")
                    n_vol += 1
                    if "/var/run/docker.sock" in vl:
                        errs.add("docker_sock_mount")
                for nt in [x.strip() for x in obj.get("nets", "").split(",") if x.strip()]:
                    net_set.add(nt)
                for ev in [x.strip() for x in obj.get("env", "").split(",") if x.strip()]:
                    eq = ev.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_compose")
                    k_up = ev[:eq].strip().upper()
                    v_str = ev[eq + 1:].strip()
                    if any(w in k_up for w in bad_env) and v_str and not v_str.startswith("$"):
                        errs.add("hardcoded_secret")
            if n_svc == 0:
                return u.inv(tid, "bad_compose")
            return {
                "task_id": tid,
                "status": "valid",
                "service_count": n_svc,
                "port_count": n_prt,
                "volume_count": n_vol,
                "networks": sorted(net_set),
                "findings": sorted(errs),
                "compose_safe": len(errs) == 0,
            }

    CHECK_FNS = {
        'std-crossref-orcid-grant-extract': fn_check_crf_orc,
        'std-customs-entry-7501-extract': fn_check_cbp_7501,
        'std-cvss-v31-vector-score-calc': fn_check_cvs_v31,
        'std-dicom-tag-header-extract': fn_check_dcm_tag,
        'std-docker-compose-port-vol-extract': fn_check_dck_cmp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        'std-edifact-orders-invoic-extract': 'std-edifact-orders-invoic-extract',
        'std-epub-opf-ncx-toc-extract': 'std-epub-opf-ncx-toc-extract',
        'std-esg-utility-meter-bill-extract': 'std-esg-utility-meter-bill-extract',
        'std-fasta-fastq-stats-extract': 'std-fasta-fastq-stats-extract',
    }

    def fn_check_edi_ord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["edi_raw"], 210)
        if txt is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        ss = [x.strip() for x in txt.split("|")]
        if len(ss) < 4 or len(ss) > 15:
            return u.inv(tid, "bad_input")
        rc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        sc = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
        h = ss[0].split("+")
        t = ss[-1].split("+")
        if len(h) != 3 or h[0] != "UNH" or len(h[1]) < 1 or len(h[1]) > 12 or not set(h[1]).issubset(rc) or h[2] not in ("ORDERS", "INVOIC"):
            return u.inv(tid, "bad_input")
        if len(t) != 3 or t[0] != "UNT":
            return u.inv(tid, "bad_input")
        tc = u.csv_int(t[1], 1, 100)
        if tc is None or len(t[2]) < 1 or len(t[2]) > 12 or not set(t[2]).issubset(rc):
            return u.inv(tid, "bad_input")
        n_lin = 0
        moa = None
        tot = 0
        for seg in ss[1:-1]:
            f = seg.split("+")
            if f[0] == "LIN" and len(f) == 5:
                if None in (u.csv_int(f[1], 1, 999), u.csv_int(f[3], 1, 10000), u.csv_int(f[4], 1, 10000000)):
                    return u.inv(tid, "bad_input")
                if len(f[2]) < 2 or len(f[2]) > 16 or not set(f[2]).issubset(sc):
                    return u.inv(tid, "bad_input")
                n_lin += 1
                tot += int(f[3]) * int(f[4])
            elif f[0] == "MOA" and len(f) == 2 and f[1][:3] == "79:" and moa is None:
                moa = u.csv_int(f[1][3:], 0, 10000000000)
                if moa is None:
                    return u.inv(tid, "bad_input")
            else:
                return u.inv(tid, "bad_input")
        if n_lin < 1 or moa is None:
            return u.inv(tid, "bad_input")
        u_ok = (tc == len(ss)) and (t[2] == h[1])
        dif = moa - tot
        return {
            "task_id": tid,
            "status": "valid",
            "msg_type": h[2],
            "seg_count": len(ss),
            "line_count": n_lin,
            "calc_total_c": tot,
            "delta_c": dif,
            "unt_count_ok": u_ok,
            "edi_ok": u_ok and (dif == 0),
        }

    def fn_check_epb_toc(tid, d, u):
            if type(d) is not dict:
                return u.inv(tid, "bad_shape")
            req = REQ_FIELDS[tid]
            if set(d) - set(req):
                return u.inv(tid, "bad_shape")
            gone = [k for k in req if d.get(k) is None]
            if gone:
                return u.need(tid, gone)
            o_txt = u.str_id(d["opf_xml"], 220)
            n_txt = u.str_id(d["nav_xml"], 220)
            if o_txt is None or n_txt is None:
                return u.inv(tid, "bad_input")
            if not o_txt.startswith("<package ") or not o_txt.endswith("</package>") or not n_txt.startswith("<nav>") or not n_txt.endswith("</nav>"):
                return u.inv(tid, "bad_xml")
            v0 = o_txt.find("version='")
            v1 = o_txt.find("'", v0 + 9) if v0 >= 0 else -1
            if v0 < 0 or v1 < 0:
                return u.inv(tid, "bad_xml")
            ev = o_txt[v0 + 9:v1].strip()
            if ev not in {"2.0", "3.0"}:
                return u.inv(tid, "bad_epub")
            a0 = o_txt.find("<identifier>")
            a1 = o_txt.find("</identifier>", a0 + 12) if a0 >= 0 else -1
            if a0 < 0 or a1 < 0:
                return u.inv(tid, "bad_xml")
            isbn = o_txt[a0 + 12:a1].strip().replace("-", "")
            i_ok = False
            if len(isbn) == 13 and u.digits(isbn):
                acc = 0
                for idx in range(13):
                    w = 1 if (idx & 1) == 0 else 3
                    acc += int(isbn[idx]) * w
                i_ok = (acc % 10) == 0
            manifest = {}
            p = 0
            while True:
                s0 = o_txt.find("<item ", p)
                if s0 < 0:
                    break
                s1 = o_txt.find("/>", s0)
                if s1 < 0:
                    return u.inv(tid, "bad_xml")
                tag = o_txt[s0:s1]
                k0 = tag.find("id='")
                h0 = tag.find("href='")
                if k0 < 0 or h0 < 0:
                    return u.inv(tid, "bad_xml")
                k1 = tag.find("'", k0 + 4)
                h1 = tag.find("'", h0 + 6)
                if k1 < 0 or h1 < 0:
                    return u.inv(tid, "bad_xml")
                manifest[tag[k0 + 4:k1]] = tag[h0 + 6:h1]
                p = s1 + 2
            sp_out = []
            miss_r = set()
            p = 0
            while True:
                s0 = o_txt.find("<itemref ", p)
                if s0 < 0:
                    break
                s1 = o_txt.find("/>", s0)
                if s1 < 0:
                    return u.inv(tid, "bad_xml")
                tag = o_txt[s0:s1]
                r0 = tag.find("idref='")
                r1 = tag.find("'", r0 + 7) if r0 >= 0 else -1
                if r0 < 0 or r1 < 0:
                    return u.inv(tid, "bad_xml")
                ref = tag[r0 + 7:r1]
                if ref in manifest:
                    sp_out.append(manifest[ref])
                else:
                    miss_r.add(ref)
                p = s1 + 2
            all_hrefs = set(manifest.values())
            t_out = []
            p = 0
            while True:
                s0 = n_txt.find("<a ", p)
                if s0 < 0:
                    break
                g0 = n_txt.find(">", s0)
                c0 = n_txt.find("</a>", g0) if g0 >= 0 else -1
                if g0 < 0 or c0 < 0:
                    return u.inv(tid, "bad_xml")
                h0 = n_txt.find("href='", s0, g0)
                h1 = n_txt.find("'", h0 + 6, g0) if h0 >= 0 else -1
                if h0 < 0 or h1 < 0:
                    return u.inv(tid, "bad_xml")
                hf = n_txt[h0 + 6:h1]
                if hf not in all_hrefs:
                    miss_r.add(hf)
                t_out.append({"href": hf, "label": n_txt[g0 + 1:c0].strip()})
                p = c0 + 4
            if len(manifest) == 0 or len(sp_out) == 0:
                return u.inv(tid, "bad_epub")
            return {
                "task_id": tid,
                "status": "valid",
                "epub_version": ev,
                "isbn13": isbn,
                "isbn_valid": i_ok,
                "spine_hrefs": sp_out,
                "toc": t_out,
                "broken_refs": sorted(miss_r),
                "epub_valid": i_ok and (len(miss_r) == 0) and (len(t_out) >= 1),
            }

    def fn_check_esg_utl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["bill_raw"], 210)
        cap = u.int_in(d["budget_c"], 100, 1000000000)
        if txt is None or cap is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        ic = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")
        ids = set()
        tu = ek = uc = fc_s = 0
        for rec in recs:
            mp = {}
            for tok in rec.split(","):
                s = tok.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"id", "util", "prev", "curr", "rate_c", "fixed_c"}:
                return u.inv(tid, "bad_input")
            mi, ut = mp["id"], mp["util"]
            if len(mi) < 2 or len(mi) > 16 or mi in ids or not set(mi).issubset(ic) or ut not in ("elec", "gas", "water"):
                return u.inv(tid, "bad_input")
            pv = u.csv_int(mp["prev"], 0, 10000000)
            cv = u.csv_int(mp["curr"], 0, 10000000)
            rt = u.csv_int(mp["rate_c"], 1, 5000)
            fx = u.csv_int(mp["fixed_c"], 0, 500000)
            if any(x is None for x in (pv, cv, rt, fx)) or cv < pv:
                return u.inv(tid, "bad_input")
            ids.add(mi)
            du = cv - pv
            tu += du
            if ut == "elec":
                ek += du
            uc += du * rt
            fc_s += fx
        tot = uc + fc_s
        return {
            "task_id": tid,
            "status": "valid",
            "meter_count": len(ids),
            "total_units": tu,
            "elec_kwh": ek,
            "usage_c": uc,
            "fixed_total_c": fc_s,
            "total_bill_c": tot,
            "within_budget": tot <= cap,
        }

    def fn_check_fst_seq(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["seq_raw"], 210)
        mq = u.int_in(d["min_q30_bps"], 0, 10000)
        if txt is None or mq is None or not txt.isascii():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.split("|")]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        ic = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        bc = set("ACGTN")
        ids = set()
        ls = []
        gc = q30 = 0
        mode = None
        for rec in recs:
            mp = {}
            for part in rec.split(";"):
                s = part.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) != {"id", "seq", "qual"}:
                return u.inv(tid, "bad_input")
            ri, sq, ql = mp["id"], mp["seq"], mp["qual"]
            if len(ri) < 2 or len(ri) > 16 or ri in ids or not set(ri).issubset(ic):
                return u.inv(tid, "bad_input")
            if len(sq) < 4 or len(sq) > 60 or not set(sq).issubset(bc):
                return u.inv(tid, "bad_input")
            fq = ql != "none"
            if mode is None:
                mode = fq
            elif mode != fq:
                return u.inv(tid, "bad_input")
            if fq:
                if len(ql) != len(sq) or any(ord(c) < 33 or ord(c) > 75 for c in ql):
                    return u.inv(tid, "bad_input")
                q30 += sum(1 for c in ql if ord(c) >= 63)
            ids.add(ri)
            ls.append(len(sq))
            gc += sq.count("G") + sq.count("C")
        tb = sum(ls)
        s_l = sorted(ls, reverse=True)
        run = 0
        n50 = s_l[-1]
        for v in s_l:
            run += v
            if 2 * run >= tb:
                n50 = v
                break
        qb = rhe(q30 * 10000, tb) if mode else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fmt": "fastq" if mode else "fasta",
            "read_count": len(ids),
            "total_bases": tb,
            "n50": n50,
            "gc_bps": rhe(gc * 10000, tb),
            "q30_bps": qb,
            "qc_ok": (qb >= mq) if mode else (mq == 0),
        }

    CHECK_FNS = {
        'std-edifact-orders-invoic-extract': fn_check_edi_ord,
        'std-epub-opf-ncx-toc-extract': fn_check_epb_toc,
        'std-esg-utility-meter-bill-extract': fn_check_esg_utl,
        'std-fasta-fastq-stats-extract': fn_check_fst_seq,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "arXiv Atom / OAI-PMH XML to canonical YYMM.NNNNN ID & category JSON": "std-arxiv-oai-pmh-xml-extract",
  "AWS IAM policy JSON to Statement actions, ARNs & privilege-risk audit": "std-aws-iam-policy-action-extract",
  "Municipal building permit text to occupancy, valuation & fee JSON": "std-building-permit-code-extract",
  "HL7 C-CDA Continuity of Care XML to RxNorm meds & allergies JSON": "std-cda-ccda-xml-meds-extract",
  "Real estate ALTA / Closing Disclosure text to balanced cash-to-close": "std-closing-disclosure-alta-extract",
  "Certificate of Analysis (CoA) text to numeric spec vs pass/fail JSON": "std-coa-lab-certificate-extract",
  "Export commercial invoice & packing list to HS/weight-summed JSON": "std-commercial-invoice-pack-extract",
  "Court caption & docket text to case number, parties & filing JSON": "std-court-caption-docket-extract",
  "AMA CPT & CMS HCPCS Level II billing code & 2-char modifier audit": "std-cpt-hcpcs-syntax-lint",
  "Credit card statement text to balanced APR, fee & roll-forward JSON": "std-credit-card-stmt-apr-extract",
  "Grant & funder acknowledgment prose to Funder DOI & award ID JSON": "std-crossref-orcid-grant-extract",
  "US CBP Form 7501 Entry Summary text to HTS-10 & duty-reconciled JSON": "std-customs-entry-7501-extract",
  "CVSS v3.1 vector string parser & exact Base/Temporal score calc": "std-cvss-v31-vector-score-calc",
  "DICOM tag dump (0010,0010..0028,0010) to study/series/geometry JSON": "std-dicom-tag-header-extract",
  "Docker Compose YAML to port map, volumes, networks & secret audit": "std-docker-compose-port-vol-extract",
  "UN/EDIFACT ORDERS/INVOIC segments (UNH/LIN/MOA/UNT) to balanced JSON": "std-edifact-orders-invoic-extract",
  "EPUB 2/3 content.opf & nav.xhtml XML to ISBN, spine & TOC map JSON": "std-epub-opf-ncx-toc-extract",
  "Commercial electric/gas/water utility invoice to meter & kWh JSON": "std-esg-utility-meter-bill-extract",
  "FASTA / FASTQ sequencing header & quality text to N50, GC% & Q30": "std-fasta-fastq-stats-extract"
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        # Diagnose exact differing bullet key(s) from the model's rendered envelope vs raw memo!
        return ["FIX: payload disagrees with memo bullets. Copy EVERY bullet value verbatim: keep [...] arrays of objects as single objects (do NOT split object keys into separate dicts), preserve exact \n escapes inside quoted CSV strings, and emit compact single-line JSON with no spaces or newlines."]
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
