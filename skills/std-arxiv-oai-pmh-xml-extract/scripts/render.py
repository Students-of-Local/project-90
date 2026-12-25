#!/usr/bin/env python3
"""Deterministic renderer for std-arxiv-oai-pmh-xml-extract."""
from __future__ import annotations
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
import sys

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

    def fn_render_arx_oai(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            if miss:
                return u.need(tid, miss)
            raw = u.str_id(d["arxiv_xml"], 220)
            if raw is None:
                return u.inv(tid, "bad_input")
            def _tag_val(xml, name):
                o = "<" + name + ">"
                c = "</" + name + ">"
                p1 = xml.find(o)
                if p1 == -1:
                    return None
                p2 = xml.find(c, p1 + len(o))
                if p2 == -1:
                    return None
                return xml[p1 + len(o):p2].strip()
            if not ((raw.startswith("<entry>") and raw.endswith("</entry>")) or (raw.startswith("<arXiv>") and raw.endswith("</arXiv>"))):
                return u.inv(tid, "bad_xml")
            raw_id = _tag_val(raw, "id")
            title = _tag_val(raw, "title")
            if not raw_id or not title:
                return u.inv(tid, "bad_xml")
            s_id = raw_id
            for pref in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "oai:arXiv.org:", "arXiv:"):
                if s_id.startswith(pref):
                    s_id = s_id[len(pref):]
                    break
            ver = 1
            if "v" in s_id:
                base, vs = s_id.rsplit("v", 1)
                vi = u.csv_int(vs, 1, 99)
                if vi is None:
                    return u.inv(tid, "bad_arxiv_id")
                ver = vi
                s_id = base
            ps = s_id.split(".")
            if len(ps) != 2 or len(ps[0]) != 4 or not u.digits(ps[0]) or len(ps[1]) not in (4, 5) or not u.digits(ps[1]):
                return u.inv(tid, "bad_arxiv_id")
            mm = int(ps[0][2:4])
            if mm < 1 or mm > 12:
                return u.inv(tid, "bad_arxiv_id")
            cats = []
            pos = 0
            while True:
                st = raw.find("<category ", pos)
                if st == -1:
                    break
                en = raw.find("/>", st)
                if en == -1:
                    return u.inv(tid, "bad_xml")
                seg = raw[st:en]
                tp = seg.find("term='")
                if tp == -1:
                    return u.inv(tid, "bad_xml")
                q2 = seg.find("'", tp + 6)
                if q2 == -1:
                    return u.inv(tid, "bad_xml")
                cat = seg[tp + 6:q2].strip()
                if cat:
                    cats.append(cat)
                pos = en + 2
            cat_txt = _tag_val(raw, "categories")
            if cat_txt:
                for c in cat_txt.split():
                    if c.strip():
                        cats.append(c.strip())
            if not cats:
                return u.inv(tid, "bad_xml")
            prim = cats[0]
            return {
                "task_id": tid,
                "status": "valid",
                "arxiv_id": s_id,
                "version": ver,
                "primary_category": prim,
                "categories": sorted(set(cats)),
                "title": title,
            }

    def fn_render_iam_act(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["iam_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 8):
            return u.inv(tid, "bad_input")
        sch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ach = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:*_-")
        rch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:/*_.-")
        seen = set()
        act_tot = 0
        w_act = 0
        w_res = 0
        adm = False
        deny_n = 0
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"sid", "eff", "act", "res"}:
                return u.inv(tid, "bad_input")
            sid_v, eff = kv["sid"], kv["eff"]
            if not (2 <= len(sid_v) <= 20) or sid_v in seen or not set(sid_v).issubset(sch) or eff not in ("Allow", "Deny"):
                return u.inv(tid, "bad_input")
            acts = [x.strip() for x in kv["act"].split(",")]
            ress = [x.strip() for x in kv["res"].split(",")]
            if not (1 <= len(acts) <= 6) or not (1 <= len(ress) <= 4):
                return u.inv(tid, "bad_input")
            for a in acts:
                if not a or len(a) > 32 or not set(a).issubset(ach):
                    return u.inv(tid, "bad_input")
                if a != "*" and ":" not in a:
                    return u.inv(tid, "bad_input")
            for r in ress:
                if not r or len(r) > 48 or not set(r).issubset(rch):
                    return u.inv(tid, "bad_input")
                if r != "*" and not r.startswith("arn:aws:"):
                    return u.inv(tid, "bad_input")
            seen.add(sid_v)
            act_tot += len(acts)
            if eff == "Deny":
                deny_n += 1
            else:
                has_wa = any(a == "*" or a.endswith(":*") for a in acts)
                has_wr = any(r == "*" for r in ress)
                if has_wa:
                    w_act += 1
                if has_wr:
                    w_res += 1
                if has_wr and any(a in ("*", "iam:*") for a in acts):
                    adm = True
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(seen),
            "action_count": act_tot,
            "deny_count": deny_n,
            "wildcard_actions": w_act,
            "wildcard_resources": w_res,
            "admin_risk": adm,
            "least_priv_ok": w_act == 0 and w_res == 0 and (not adm),
        }

    def fn_render_bld_prm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["permit_raw"], 180)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"occ", "val_c", "plan_bps", "insp_bps", "paid_c"}:
            return u.inv(tid, "bad_input")
        occ = kv["occ"]
        if occ not in ("R1", "R2", "B", "M", "S1", "I2"):
            return u.inv(tid, "bad_input")
        vc = u.csv_int(kv["val_c"], 10000, 10000000000)
        pb = u.csv_int(kv["plan_bps"], 0, 2000)
        ib = u.csv_int(kv["insp_bps"], 0, 2000)
        pc = u.csv_int(kv["paid_c"], 0, 10000000000)
        if None in (vc, pb, ib, pc):
            return u.inv(tid, "bad_input")
        pf = u.div_he(vc * pb, 10000)
        inf = u.div_he(vc * ib, 10000)
        tot = pf + inf
        bal = tot - pc
        return {
            "task_id": tid,
            "status": "valid",
            "occupancy": occ,
            "is_residential": occ in ("R1", "R2"),
            "plan_fee_c": pf,
            "insp_fee_c": inf,
            "total_fee_c": tot,
            "balance_due_c": bal,
            "fee_paid_ok": bal <= 0,
        }

    def fn_render_cda_med(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            if miss:
                return u.need(tid, miss)
            raw = u.str_id(d["ccda_xml"], 220)
            if raw is None:
                return u.inv(tid, "bad_input")
            if not (raw.startswith("<ccda>") and raw.endswith("</ccda>")):
                return u.inv(tid, "bad_xml")
            inner = raw[6:-7].strip()
            def _parse_attrs(s):
                attrs = {}
                i, n = 0, len(s)
                while i < n:
                    while i < n and s[i] == " ":
                        i += 1
                    if i >= n:
                        break
                    eq = s.find("='", i)
                    if eq == -1:
                        return None
                    k = s[i:eq].strip()
                    q2 = s.find("'", eq + 2)
                    if q2 == -1 or not k:
                        return None
                    attrs[k] = s[eq + 2:q2].strip()
                    i = q2 + 1
                return attrs
            meds = []
            algs = []
            pos = 0
            while pos < len(inner):
                if inner[pos] == " ":
                    pos += 1
                    continue
                if inner[pos] != "<":
                    return u.inv(tid, "bad_xml")
                end = inner.find("/>", pos)
                if end == -1:
                    return u.inv(tid, "bad_xml")
                chunk = inner[pos + 1:end].strip()
                sp = chunk.find(" ")
                if sp == -1:
                    return u.inv(tid, "bad_xml")
                tname = chunk[:sp]
                attrs = _parse_attrs(chunk[sp + 1:])
                if attrs is None:
                    return u.inv(tid, "bad_xml")
                if tname == "med":
                    code, name, dose, st = attrs.get("code", ""), attrs.get("name", ""), attrs.get("dose", ""), attrs.get("status", "")
                    if not u.digits(code) or not name or not dose or st not in ("active", "completed", "stopped"):
                        return u.inv(tid, "bad_cda")
                    meds.append({"code": code, "dose": dose, "name": name, "status": st})
                elif tname == "allergy":
                    code, name, sev = attrs.get("code", ""), attrs.get("name", ""), attrs.get("sev", "")
                    if not u.digits(code) or not name or sev not in ("low", "moderate", "high"):
                        return u.inv(tid, "bad_cda")
                    algs.append({"code": code, "name": name, "severity": sev})
                else:
                    return u.inv(tid, "bad_xml")
                pos = end + 2
            if not meds and not algs:
                return u.inv(tid, "bad_xml")
            return {
                "task_id": tid,
                "status": "valid",
                "medications": meds,
                "allergies": algs,
                "active_med_count": sum(1 for m in meds if m["status"] == "active"),
                "high_severity_allergies": sum(1 for a in algs if a["severity"] == "high"),
                "rxnorm_valid": True,
            }

    def fn_render_alt_cls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cd_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"cash_c", "items"}:
            return u.inv(tid, "bad_input")
        cash = u.csv_int(kv["cash_c"], 0, 10000000000)
        if cash is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in kv["items"].split(",")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        lch = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        seen = set()
        due = fees = cred = 0
        for r in rows:
            ps = [c.strip() for c in r.split(":")]
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            sec, lbl, am_s = ps
            if sec not in ("due", "fee", "cred") or not (2 <= len(lbl) <= 16) or lbl in seen or not set(lbl).issubset(lch):
                return u.inv(tid, "bad_input")
            am = u.csv_int(am_s, 1, 10000000000)
            if am is None:
                return u.inv(tid, "bad_input")
            seen.add(lbl)
            if sec == "due":
                due += am
            elif sec == "fee":
                fees += am
            else:
                cred += am
        calc = due + fees - cred
        delta = cash - calc
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(seen),
            "due_c": due,
            "fees_c": fees,
            "cred_c": cred,
            "calc_cash_c": calc,
            "delta_c": delta,
            "balanced": delta == 0 and calc >= 0,
        }

    RENDER_FNS = {
        'std-arxiv-oai-pmh-xml-extract': fn_render_arx_oai,
        'std-aws-iam-policy-action-extract': fn_render_iam_act,
        'std-building-permit-code-extract': fn_render_bld_prm,
        'std-cda-ccda-xml-meds-extract': fn_render_cda_med,
        'std-closing-disclosure-alta-extract': fn_render_alt_cls,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        'std-coa-lab-certificate-extract': 'std-coa-lab-certificate-extract',
        'std-commercial-invoice-pack-extract': 'std-commercial-invoice-pack-extract',
        'std-court-caption-docket-extract': 'std-court-caption-docket-extract',
        'std-cpt-hcpcs-syntax-lint': 'std-cpt-hcpcs-syntax-lint',
        'std-credit-card-stmt-apr-extract': 'std-credit-card-stmt-apr-extract',
    }

    def fn_render_coa_lab(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["coa_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        nch = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        seen = set()
        oos = []
        for row in rows:
            kv = {}
            for part in row.split(","):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"name", "val", "lo", "hi"}:
                return u.inv(tid, "bad_input")
            nm = kv["name"]
            if not (2 <= len(nm) <= 20) or nm in seen or not set(nm).issubset(nch):
                return u.inv(tid, "bad_input")
            vl = u.csv_int(kv["val"], -100000, 100000)
            lo = u.csv_int(kv["lo"], -100000, 100000)
            hi = u.csv_int(kv["hi"], -100000, 100000)
            if None in (vl, lo, hi) or lo > hi:
                return u.inv(tid, "bad_input")
            seen.add(nm)
            if vl < lo or vl > hi:
                oos.append(nm)
        oos.sort()
        tot = len(seen)
        pas = tot - len(oos)
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": tot,
            "pass_count": pas,
            "oos_tests": oos,
            "pass_bps": u.div_he(pas * 10000, tot),
            "coa_pass": len(oos) == 0,
        }

    def fn_render_cin_pck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["pack_raw"], 210)
        mkg = u.int_in(d["max_kg"], 1, 50000)
        if raw is None or mkg is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        hss = set()
        net_g = 0
        tare_g = 0
        for row in rows:
            kv = {}
            for part in row.split(","):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"hs", "qty", "unit_g", "tare_g"}:
                return u.inv(tid, "bad_input")
            hs = kv["hs"]
            if not (6 <= len(hs) <= 10) or not u.digits(hs):
                return u.inv(tid, "bad_input")
            qt = u.csv_int(kv["qty"], 1, 10000)
            ug = u.csv_int(kv["unit_g"], 1, 100000)
            tg = u.csv_int(kv["tare_g"], 0, 50000)
            if None in (qt, ug, tg):
                return u.inv(tid, "bad_input")
            hss.add(hs)
            net_g += qt * ug
            tare_g += tg
        gross_g = net_g + tare_g
        g_kg = (gross_g + 999) // 1000
        return {
            "task_id": tid,
            "status": "valid",
            "carton_count": len(rows),
            "unique_hs": len(hss),
            "net_g": net_g,
            "gross_g": gross_g,
            "gross_kg_ceil": g_kg,
            "weight_ok": g_kg <= mkg,
        }

    def fn_render_crt_dkt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["docket_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"case", "plt", "def", "filings"}:
            return u.inv(tid, "bad_input")
        cs, pl, df = kv["case"], kv["plt"], kv["def"]
        if len(cs) != 13 or cs[4] != "-" or cs[7] != "-" or not u.digits(cs[:4]) or not u.digits(cs[8:]):
            return u.inv(tid, "bad_input")
        cyr = int(cs[:4])
        ctp = cs[5:7]
        if not (1990 <= cyr <= 2099) or not all("A" <= c <= "Z" for c in ctp):
            return u.inv(tid, "bad_input")
        pch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ._-")
        cch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
        if not (2 <= len(pl) <= 32) or not (2 <= len(df) <= 32) or not set(pl).issubset(pch) or not set(df).issubset(pch):
            return u.inv(tid, "bad_input")
        frows = [x.strip() for x in kv["filings"].split(",")]
        if not (1 <= len(frows) <= 10):
            return u.inv(tid, "bad_input")
        prev_seq = 0
        dates = []
        for fr in frows:
            ps = [c.strip() for c in fr.split(":")]
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            sq = u.csv_int(ps[0], 1, 999)
            dt = u.parse_date(ps[1])
            cd = ps[2]
            if sq is None or dt is None or sq <= prev_seq or not (2 <= len(cd) <= 16) or not set(cd).issubset(cch):
                return u.inv(tid, "bad_input")
            prev_seq = sq
            dates.append((dt, ps[1]))
        chron = all(dates[i][0] <= dates[i + 1][0] for i in range(len(dates) - 1))
        return {
            "task_id": tid,
            "status": "valid",
            "case_year": cyr,
            "case_type": ctp,
            "filing_count": len(dates),
            "first_date": dates[0][1],
            "last_date": dates[-1][1],
            "chron_ok": chron,
            "docket_ok": chron and pl.lower() != df.lower(),
        }

    def fn_render_cpt_hcp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["claims_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        ach = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
        mch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        cpt_n = hcp_n = bad_c = bad_m = dup_m = 0
        for row in rows:
            kv = {}
            for part in row.split(";"):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"code", "mod"}:
                return u.inv(tid, "bad_input")
            cd, md = kv["code"], kv["mod"]
            if not (1 <= len(cd) <= 12) or not set(cd).issubset(ach):
                return u.inv(tid, "bad_input")
            if len(cd) == 5 and u.digits(cd):
                cpt_n += 1
            elif len(cd) == 5 and ("A" <= cd[0] <= "V") and u.digits(cd[1:]):
                hcp_n += 1
            else:
                bad_c += 1
            if md != "none":
                ms = [x.strip() for x in md.split(",")]
                if not (1 <= len(ms) <= 3) or any(not (1 <= len(m) <= 4) or not set(m).issubset(ach) for m in ms):
                    return u.inv(tid, "bad_input")
                if len(set(ms)) != len(ms):
                    dup_m += 1
                for m in ms:
                    if len(m) != 2 or not set(m).issubset(mch):
                        bad_m += 1
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(rows),
            "cpt_count": cpt_n,
            "hcpcs_count": hcp_n,
            "bad_code_cnt": bad_c,
            "bad_mod_cnt": bad_m,
            "dup_mod_cnt": dup_m,
            "lint_ok": bad_c == 0 and bad_m == 0 and dup_m == 0,
        }

    def fn_render_cc_apr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["stmt_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"prev_c", "apr_bps", "end_c", "txns"}:
            return u.inv(tid, "bad_input")
        prev = u.csv_int(kv["prev_c"], 0, 1000000000)
        apr = u.csv_int(kv["apr_bps"], 0, 5000)
        end = u.csv_int(kv["end_c"], 0, 1000000000)
        if None in (prev, apr, end):
            return u.inv(tid, "bad_input")
        trows = [x.strip() for x in kv["txns"].split(",")]
        if not (1 <= len(trows) <= 12):
            return u.inv(tid, "bad_input")
        chg = pay = fee = intr = 0
        for tr in trows:
            if ":" not in tr:
                return u.inv(tid, "bad_input")
            kd, am_s = tr.split(":", 1)
            kd, am_s = kd.strip(), am_s.strip()
            am = u.csv_int(am_s, 1, 1000000000)
            if kd not in ("chg", "pay", "fee", "int") or am is None:
                return u.inv(tid, "bad_input")
            if kd == "chg":
                chg += am
            elif kd == "pay":
                pay += am
            elif kd == "fee":
                fee += am
            else:
                intr += am
        calc = prev + chg + fee + intr - pay
        delta = end - calc
        return {
            "task_id": tid,
            "status": "valid",
            "txn_count": len(trows),
            "chg_c": chg,
            "pay_c": pay,
            "fee_c": fee,
            "int_c": intr,
            "monthly_rate_bps": u.div_he(apr, 12),
            "calc_end_c": calc,
            "delta_c": delta,
            "reconciled": delta == 0,
        }

    RENDER_FNS = {
        'std-coa-lab-certificate-extract': fn_render_coa_lab,
        'std-commercial-invoice-pack-extract': fn_render_cin_pck,
        'std-court-caption-docket-extract': fn_render_crt_dkt,
        'std-cpt-hcpcs-syntax-lint': fn_render_cpt_hcp,
        'std-credit-card-stmt-apr-extract': fn_render_cc_apr,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        'std-crossref-orcid-grant-extract': 'std-crossref-orcid-grant-extract',
        'std-customs-entry-7501-extract': 'std-customs-entry-7501-extract',
        'std-cvss-v31-vector-score-calc': 'std-cvss-v31-vector-score-calc',
        'std-dicom-tag-header-extract': 'std-dicom-tag-header-extract',
        'std-docker-compose-port-vol-extract': 'std-docker-compose-port-vol-extract',
    }

    def fn_render_crf_orc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["grant_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        fch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789./_-")
        och = set("0123456789X-")
        ach = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        vf = vo = 0
        awards = set()
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"funder", "orcid", "award"}:
                return u.inv(tid, "bad_input")
            fn, oc, aw = kv["funder"], kv["orcid"], kv["award"]
            if not (5 <= len(fn) <= 40) or not set(fn).issubset(fch):
                return u.inv(tid, "bad_input")
            if not (5 <= len(oc) <= 30) or not set(oc).issubset(och):
                return u.inv(tid, "bad_input")
            if not (2 <= len(aw) <= 24) or not set(aw).issubset(ach):
                return u.inv(tid, "bad_input")
            awards.add(aw)
            if fn.startswith("10.13039/"):
                suf = fn[9:]
                if 5 <= len(suf) <= 12 and u.digits(suf):
                    vf += 1
            if len(oc) == 19 and oc[4] == "-" and oc[9] == "-" and oc[14] == "-":
                digs = oc[0:4] + oc[5:9] + oc[10:14] + oc[15:18]
                last = oc[18]
                if u.digits(digs) and (last == "X" or ("0" <= last <= "9")):
                    tot = 0
                    for ch in digs:
                        tot = (tot + int(ch)) * 2
                    chk = (12 - (tot % 11)) % 11
                    exp = "X" if chk == 10 else str(chk)
                    if last == exp:
                        vo += 1
        n = len(rows)
        return {
            "task_id": tid,
            "status": "valid",
            "grant_count": n,
            "valid_funder_cnt": vf,
            "valid_orcid_cnt": vo,
            "unique_awards": len(awards),
            "all_valid": vf == n and vo == n,
        }

    def fn_render_cbp_7501(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cbp_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"hmf_bps", "paid_c", "lines"}:
            return u.inv(tid, "bad_input")
        hmf_b = u.csv_int(kv["hmf_bps"], 0, 500)
        paid = u.csv_int(kv["paid_c"], 0, 10000000000)
        if hmf_b is None or paid is None:
            return u.inv(tid, "bad_input")
        lns = [x.strip() for x in kv["lines"].split(",")]
        if not (1 <= len(lns) <= 10):
            return u.inv(tid, "bad_input")
        tot_v = 0
        duty_c = 0
        for ln in lns:
            ps = [c.strip() for c in ln.split(":")]
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            hts = ps[0]
            if len(hts) != 12 or hts[4] != "." or hts[7] != "." or not (u.digits(hts[:4]) and u.digits(hts[5:7]) and u.digits(hts[8:])):
                return u.inv(tid, "bad_input")
            vl = u.csv_int(ps[1], 100, 1000000000)
            db = u.csv_int(ps[2], 0, 5000)
            if vl is None or db is None:
                return u.inv(tid, "bad_input")
            tot_v += vl
            duty_c += u.div_he(vl * db, 10000)
        hmf_c = u.div_he(tot_v * hmf_b, 10000)
        due = duty_c + hmf_c
        delta = paid - due
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lns),
            "total_val_c": tot_v,
            "duty_c": duty_c,
            "hmf_c": hmf_c,
            "total_due_c": due,
            "delta_c": delta,
            "reconciled": delta == 0,
        }

    def fn_render_cvs_v31(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["vec_str"], 120)
        if raw is None or not raw.isascii() or not raw.startswith("CVSS:3.1/"):
            return u.inv(tid, "bad_input")
        toks = raw[9:].split("/")
        if not (8 <= len(toks) <= 11):
            return u.inv(tid, "bad_input")
        kv = {}
        for tk in toks:
            if ":" not in tk:
                return u.inv(tid, "bad_input")
            k, v = tk.split(":", 1)
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        req_m = {"AV", "AC", "PR", "UI", "S", "C", "I", "A"}
        opt_m = {"E", "RL", "RC"}
        if not req_m.issubset(kv) or not set(kv).issubset(req_m | opt_m):
            return u.inv(tid, "bad_input")
        if kv["AV"] not in _CVSS_W["AV"] or kv["AC"] not in _CVSS_W["AC"] or kv["UI"] not in _CVSS_W["UI"] or kv["S"] not in ("U", "C"):
            return u.inv(tid, "bad_input")
        pr_t = _CVSS_W["PR_U"] if kv["S"] == "U" else _CVSS_W["PR_C"]
        if kv["PR"] not in pr_t or kv["C"] not in _CVSS_W["CIA"] or kv["I"] not in _CVSS_W["CIA"] or kv["A"] not in _CVSS_W["CIA"]:
            return u.inv(tid, "bad_input")
        ev = kv.get("E", "X")
        rlv = kv.get("RL", "X")
        rcv = kv.get("RC", "X")
        if ev not in _CVSS_W["E"] or rlv not in _CVSS_W["RL"] or rcv not in _CVSS_W["RC"]:
            return u.inv(tid, "bad_input")
        imp, exp, base, temp, sev = _cvss_v31_score(
            kv["AV"], kv["AC"], kv["PR"], kv["UI"], kv["S"],
            kv["C"], kv["I"], kv["A"], ev, rlv, rcv,
        )
        return {
            "task_id": tid,
            "status": "valid",
            "scope_changed": kv["S"] == "C",
            "has_temporal": bool(set(kv) & opt_m),
            "imp_x10": imp,
            "exp_x10": exp,
            "base_x10": base,
            "temp_x10": temp,
            "severity": sev,
        }

    def fn_render_dcm_tag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["dcm_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (5 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        hx = set("0123456789ABCDEF")
        tags = {}
        for row in rows:
            if "=" not in row:
                return u.inv(tid, "bad_input")
            k, v = row.split("=", 1)
            k, v = k.strip(), v.strip()
            if len(k) != 9 or k[4] != "," or not set(k[:4]).issubset(hx) or not set(k[5:]).issubset(hx) or not v or k in tags:
                return u.inv(tid, "bad_input")
            tags[k] = v
        req_t = {"0008,0060", "0028,0010", "0028,0011", "0028,0100", "0028,0101"}
        if not req_t.issubset(tags):
            return u.inv(tid, "bad_input")
        mod = tags["0008,0060"]
        if mod not in ("CT", "MR", "CR", "DX", "US", "PT"):
            return u.inv(tid, "bad_input")
        r_px = u.csv_int(tags["0028,0010"], 16, 8192)
        c_px = u.csv_int(tags["0028,0011"], 16, 8192)
        ba = u.csv_int(tags["0028,0100"], 8, 32)
        bs = u.csv_int(tags["0028,0101"], 1, 32)
        fr = u.csv_int(tags.get("0028,0008", "1"), 1, 2000)
        if None in (r_px, c_px, ba, bs, fr) or ba not in (8, 16, 32):
            return u.inv(tid, "bad_input")
        px = r_px * c_px * fr
        raw_b = px * (ba // 8)
        phi = ("0010,0010" in tags) and (tags["0010,0010"] != "ANON")
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": len(tags),
            "modality": mod,
            "rows_px": r_px,
            "cols_px": c_px,
            "frames": fr,
            "pixel_count": px,
            "raw_bytes": raw_b,
            "has_phi": phi,
            "geom_ok": bs <= ba and (not phi),
        }

    def fn_render_dck_cmp(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            if miss:
                return u.need(tid, miss)
            raw = u.str_id(d["compose_spec"], 220)
            if raw is None:
                return u.inv(tid, "bad_input")
            svcs = 0
            ports_n = 0
            vols_n = 0
            nets = set()
            finds = set()
            seen_s = set()
            sec_keys = ("PASSWORD", "SECRET", "API_KEY", "TOKEN")
            cmp_keys = {"svc", "image", "ports", "vols", "nets", "env"}
            for rec in raw.split("|"):
                kv = {}
                for tok in rec.split(";"):
                    t = tok.strip()
                    if not t:
                        continue
                    if "=" not in t:
                        return u.inv(tid, "bad_compose")
                    k, v = t.split("=", 1)
                    k = k.strip()
                    if not k or k in kv or k not in cmp_keys:
                        return u.inv(tid, "bad_compose")
                    kv[k] = v.strip()
                sname = kv.get("svc", "")
                img = kv.get("image", "")
                if not sname or not img or sname in seen_s:
                    return u.inv(tid, "bad_compose")
                seen_s.add(sname)
                svcs += 1
                if (":" not in img and "@sha256:" not in img) or img.endswith(":latest"):
                    finds.add("unpinned_image")
                if kv.get("ports"):
                    for p in [x.strip() for x in kv["ports"].split(",") if x.strip()]:
                        if ":" not in p:
                            return u.inv(tid, "bad_compose")
                        ports_n += 1
                        if not (p.startswith("127.0.0.1:") or p.startswith("localhost:")):
                            finds.add("public_port")
                if kv.get("vols"):
                    for v in [x.strip() for x in kv["vols"].split(",") if x.strip()]:
                        if ":" not in v:
                            return u.inv(tid, "bad_compose")
                        vols_n += 1
                        if "/var/run/docker.sock" in v:
                            finds.add("docker_sock_mount")
                if kv.get("nets"):
                    for n in [x.strip() for x in kv["nets"].split(",") if x.strip()]:
                        nets.add(n)
                if kv.get("env"):
                    for e in [x.strip() for x in kv["env"].split(",") if x.strip()]:
                        if "=" not in e:
                            return u.inv(tid, "bad_compose")
                        ek, ev = e.split("=", 1)
                        eku = ek.strip().upper()
                        if any(sk in eku for sk in sec_keys) and ev.strip() and not ev.strip().startswith("$"):
                            finds.add("hardcoded_secret")
            if svcs == 0:
                return u.inv(tid, "bad_compose")
            return {
                "task_id": tid,
                "status": "valid",
                "service_count": svcs,
                "port_count": ports_n,
                "volume_count": vols_n,
                "networks": sorted(nets),
                "findings": sorted(finds),
                "compose_safe": len(finds) == 0,
            }

    RENDER_FNS = {
        'std-crossref-orcid-grant-extract': fn_render_crf_orc,
        'std-customs-entry-7501-extract': fn_render_cbp_7501,
        'std-cvss-v31-vector-score-calc': fn_render_cvs_v31,
        'std-dicom-tag-header-extract': fn_render_dcm_tag,
        'std-docker-compose-port-vol-extract': fn_render_dck_cmp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        'std-edifact-orders-invoic-extract': 'std-edifact-orders-invoic-extract',
        'std-epub-opf-ncx-toc-extract': 'std-epub-opf-ncx-toc-extract',
        'std-esg-utility-meter-bill-extract': 'std-esg-utility-meter-bill-extract',
        'std-fasta-fastq-stats-extract': 'std-fasta-fastq-stats-extract',
    }

    def fn_render_edi_ord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["edi_raw"], 210)
        if raw is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("|")]
        if not (4 <= len(segs) <= 15):
            return u.inv(tid, "bad_input")
        rch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
        sch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
        unh = segs[0].split("+")
        unt = segs[-1].split("+")
        if len(unh) != 3 or unh[0] != "UNH" or not (1 <= len(unh[1]) <= 12) or not set(unh[1]).issubset(rch) or unh[2] not in ("ORDERS", "INVOIC"):
            return u.inv(tid, "bad_input")
        if len(unt) != 3 or unt[0] != "UNT":
            return u.inv(tid, "bad_input")
        unt_cnt = u.csv_int(unt[1], 1, 100)
        if unt_cnt is None or not (1 <= len(unt[2]) <= 12) or not set(unt[2]).issubset(rch):
            return u.inv(tid, "bad_input")
        lin_n = 0
        moa_val = None
        calc = 0
        for seg in segs[1:-1]:
            ps = seg.split("+")
            if ps[0] == "LIN" and len(ps) == 5:
                sq = u.csv_int(ps[1], 1, 999)
                qt = u.csv_int(ps[3], 1, 10000)
                uc = u.csv_int(ps[4], 1, 10000000)
                if None in (sq, qt, uc) or not (2 <= len(ps[2]) <= 16) or not set(ps[2]).issubset(sch):
                    return u.inv(tid, "bad_input")
                lin_n += 1
                calc += qt * uc
            elif ps[0] == "MOA" and len(ps) == 2 and ps[1].startswith("79:") and moa_val is None:
                moa_val = u.csv_int(ps[1][3:], 0, 10000000000)
                if moa_val is None:
                    return u.inv(tid, "bad_input")
            else:
                return u.inv(tid, "bad_input")
        if lin_n == 0 or moa_val is None:
            return u.inv(tid, "bad_input")
        unt_ok = (unt_cnt == len(segs)) and (unt[2] == unh[1])
        delta = moa_val - calc
        return {
            "task_id": tid,
            "status": "valid",
            "msg_type": unh[2],
            "seg_count": len(segs),
            "line_count": lin_n,
            "calc_total_c": calc,
            "delta_c": delta,
            "unt_count_ok": unt_ok,
            "edi_ok": unt_ok and delta == 0,
        }

    def fn_render_epb_toc(tid, d, u):
            if not isinstance(d, dict):
                return u.inv(tid, "bad_shape")
            miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
            if any(k not in ALLOWED_FIELDS[tid] for k in d):
                return u.inv(tid, "bad_shape")
            if miss:
                return u.need(tid, miss)
            opf = u.str_id(d["opf_xml"], 220)
            nav = u.str_id(d["nav_xml"], 220)
            if None in (opf, nav):
                return u.inv(tid, "bad_input")
            if not (opf.startswith("<package ") and opf.endswith("</package>") and nav.startswith("<nav>") and nav.endswith("</nav>")):
                return u.inv(tid, "bad_xml")
            vp = opf.find("version='")
            if vp == -1:
                return u.inv(tid, "bad_xml")
            ve = opf.find("'", vp + 9)
            if ve == -1:
                return u.inv(tid, "bad_xml")
            ver = opf[vp + 9:ve].strip()
            if ver not in ("2.0", "3.0"):
                return u.inv(tid, "bad_epub")
            i1 = opf.find("<identifier>")
            i2 = opf.find("</identifier>", i1 + 12) if i1 != -1 else -1
            if i1 == -1 or i2 == -1:
                return u.inv(tid, "bad_xml")
            isbn_raw = opf[i1 + 12:i2].strip().replace("-", "")
            isbn_ok = len(isbn_raw) == 13 and u.digits(isbn_raw) and sum(int(ch) * (1 if idx % 2 == 0 else 3) for idx, ch in enumerate(isbn_raw)) % 10 == 0
            items = {}
            pos = 0
            while True:
                st = opf.find("<item ", pos)
                if st == -1:
                    break
                en = opf.find("/>", st)
                if en == -1:
                    return u.inv(tid, "bad_xml")
                seg = opf[st:en]
                idp = seg.find("id='")
                hfp = seg.find("href='")
                if idp == -1 or hfp == -1:
                    return u.inv(tid, "bad_xml")
                ide = seg.find("'", idp + 4)
                hfe = seg.find("'", hfp + 6)
                if ide == -1 or hfe == -1:
                    return u.inv(tid, "bad_xml")
                items[seg[idp + 4:ide]] = seg[hfp + 6:hfe]
                pos = en + 2
            spine = []
            broken = set()
            pos = 0
            while True:
                st = opf.find("<itemref ", pos)
                if st == -1:
                    break
                en = opf.find("/>", st)
                if en == -1:
                    return u.inv(tid, "bad_xml")
                seg = opf[st:en]
                rp = seg.find("idref='")
                if rp == -1:
                    return u.inv(tid, "bad_xml")
                re_ = seg.find("'", rp + 7)
                if re_ == -1:
                    return u.inv(tid, "bad_xml")
                rid = seg[rp + 7:re_]
                if rid in items:
                    spine.append(items[rid])
                else:
                    broken.add(rid)
                pos = en + 2
            href_set = set(items.values())
            toc = []
            pos = 0
            while True:
                st = nav.find("<a ", pos)
                if st == -1:
                    break
                gt = nav.find(">", st)
                cl = nav.find("</a>", gt) if gt != -1 else -1
                if gt == -1 or cl == -1:
                    return u.inv(tid, "bad_xml")
                seg = nav[st:gt]
                hp = seg.find("href='")
                if hp == -1:
                    return u.inv(tid, "bad_xml")
                he = seg.find("'", hp + 6)
                if he == -1:
                    return u.inv(tid, "bad_xml")
                hf = seg[hp + 6:he]
                lbl = nav[gt + 1:cl].strip()
                if hf not in href_set:
                    broken.add(hf)
                toc.append({"href": hf, "label": lbl})
                pos = cl + 4
            if not items or not spine:
                return u.inv(tid, "bad_epub")
            return {
                "task_id": tid,
                "status": "valid",
                "epub_version": ver,
                "isbn13": isbn_raw,
                "isbn_valid": isbn_ok,
                "spine_hrefs": spine,
                "toc": toc,
                "broken_refs": sorted(broken),
                "epub_valid": isbn_ok and len(broken) == 0 and len(toc) > 0,
            }

    def fn_render_esg_utl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["bill_raw"], 210)
        bud = u.int_in(d["budget_c"], 100, 1000000000)
        if raw is None or bud is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        ich = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-")
        seen = set()
        tot_u = el_kwh = use_c = fix_c = 0
        for row in rows:
            kv = {}
            for part in row.split(","):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"id", "util", "prev", "curr", "rate_c", "fixed_c"}:
                return u.inv(tid, "bad_input")
            mid, ut = kv["id"], kv["util"]
            if not (2 <= len(mid) <= 16) or mid in seen or not set(mid).issubset(ich) or ut not in ("elec", "gas", "water"):
                return u.inv(tid, "bad_input")
            pr = u.csv_int(kv["prev"], 0, 10000000)
            cr = u.csv_int(kv["curr"], 0, 10000000)
            rc = u.csv_int(kv["rate_c"], 1, 5000)
            fc = u.csv_int(kv["fixed_c"], 0, 500000)
            if None in (pr, cr, rc, fc) or cr < pr:
                return u.inv(tid, "bad_input")
            seen.add(mid)
            used = cr - pr
            tot_u += used
            if ut == "elec":
                el_kwh += used
            use_c += used * rc
            fix_c += fc
        bill_c = use_c + fix_c
        return {
            "task_id": tid,
            "status": "valid",
            "meter_count": len(seen),
            "total_units": tot_u,
            "elec_kwh": el_kwh,
            "usage_c": use_c,
            "fixed_total_c": fix_c,
            "total_bill_c": bill_c,
            "within_budget": bill_c <= bud,
        }

    def fn_render_fst_seq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["seq_raw"], 210)
        mq = u.int_in(d["min_q30_bps"], 0, 10000)
        if raw is None or mq is None or not raw.isascii():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split("|")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        ich = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        bch = set("ACGTN")
        seen = set()
        lens = []
        gc_n = 0
        q30_n = 0
        has_q = None
        for row in rows:
            kv = {}
            for seg in row.split(";"):
                p = seg.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"id", "seq", "qual"}:
                return u.inv(tid, "bad_input")
            rid, sq, ql = kv["id"], kv["seq"], kv["qual"]
            if not (2 <= len(rid) <= 16) or rid in seen or not set(rid).issubset(ich):
                return u.inv(tid, "bad_input")
            if not (4 <= len(sq) <= 60) or not set(sq).issubset(bch):
                return u.inv(tid, "bad_input")
            is_fq = ql != "none"
            if has_q is None:
                has_q = is_fq
            elif has_q != is_fq:
                return u.inv(tid, "bad_input")
            if is_fq:
                if len(ql) != len(sq) or any(not (33 <= ord(c) <= 75) for c in ql):
                    return u.inv(tid, "bad_input")
                q30_n += sum(1 for c in ql if ord(c) - 33 >= 30)
            seen.add(rid)
            lens.append(len(sq))
            gc_n += sum(1 for c in sq if c in ("G", "C"))
        tot = sum(lens)
        lens.sort(reverse=True)
        acc = 0
        n50 = lens[-1]
        for ln in lens:
            acc += ln
            if acc * 2 >= tot:
                n50 = ln
                break
        q30_bps = u.div_he(q30_n * 10000, tot) if has_q else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fmt": "fastq" if has_q else "fasta",
            "read_count": len(seen),
            "total_bases": tot,
            "n50": n50,
            "gc_bps": u.div_he(gc_n * 10000, tot),
            "q30_bps": q30_bps,
            "qc_ok": (q30_bps >= mq) if has_q else (mq == 0),
        }

    RENDER_FNS = {
        'std-edifact-orders-invoic-extract': fn_render_edi_ord,
        'std-epub-opf-ncx-toc-extract': fn_render_epb_toc,
        'std-esg-utility-meter-bill-extract': fn_render_esg_utl,
        'std-fasta-fastq-stats-extract': fn_render_fst_seq,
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
