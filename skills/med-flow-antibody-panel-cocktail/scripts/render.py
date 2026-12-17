#!/usr/bin/env python3
"""Deterministic renderer for med-flow-antibody-panel-cocktail."""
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
  "med-flow-antibody-panel-cocktail": "med-flow-antibody-panel-cocktail",
  "med-flow-cell-sequencing-run-metrics": "med-flow-cell-sequencing-run-metrics",
  "med-flow-fcs31-header-comp-lint": "med-flow-fcs31-header-comp-lint",
  "med-genbank-embl-locus-bp-checksum": "med-genbank-embl-locus-bp-checksum",
  "med-genome-assembly-n50-l50-calc": "med-genome-assembly-n50-l50-calc",
  "med-gff3-gtf2-attribute-dag-lint": "med-gff3-gtf2-attribute-dag-lint",
  "med-gudid-device-xml-csv-normalize": "med-gudid-device-xml-csv-normalize",
  "med-hedis-my-valueset-code-coverage": "med-hedis-my-valueset-code-coverage",
  "med-hgnc-gene-symbol-alias-norm": "med-hgnc-gene-symbol-alias-norm",
  "med-hgvs-variant-nomenclature-lint": "med-hgvs-variant-nomenclature-lint",
  "med-hhs-oid-urn-registry-validator": "med-hhs-oid-urn-registry-validator",
  "med-hie-break-glass-patient-notify": "med-hie-break-glass-patient-notify",
  "med-hie-consent-opt-in-out-sync": "med-hie-consent-opt-in-out-sync",
  "med-hipaa-3digit-zip-20k-suppress": "med-hipaa-3digit-zip-20k-suppress",
  "med-hipaa-age-over-89-topcode-audit": "med-hipaa-age-over-89-topcode-audit",
  "med-hl7v2-bar-p01-p05-billing-acct": "med-hl7v2-bar-p01-p05-billing-acct",
  "med-hl7v2-dft-p03-ft1-charge-tie": "med-hl7v2-dft-p03-ft1-charge-tie",
  "med-hl7v2-elr-oru-r01-aphl-lint": "med-hl7v2-elr-oru-r01-aphl-lint",
  "med-hl7v2-fhs-bhs-batch-envelope": "med-hl7v2-fhs-bhs-batch-envelope",
  "med-hl7v2-interface-routing-filter": "med-hl7v2-interface-routing-filter"
}
REQ_FIELDS = {
  "med-flow-antibody-panel-cocktail": [
    "n_samples",
    "n_fmo",
    "overage_pct",
    "antibodies",
    "buffer_ul_per_test"
  ],
  "med-flow-cell-sequencing-run-metrics": [
    "lanes"
  ],
  "med-flow-fcs31-header-comp-lint": [
    "header",
    "tot",
    "par",
    "pnn",
    "spillover"
  ],
  "med-genbank-embl-locus-bp-checksum": [
    "locus_bp",
    "features",
    "origin"
  ],
  "med-genome-assembly-n50-l50-calc": [
    "contigs",
    "gc_bases",
    "busco_complete",
    "busco_total",
    "busco_pct"
  ],
  "med-gff3-gtf2-attribute-dag-lint": [
    "features"
  ],
  "med-gudid-device-xml-csv-normalize": [
    "devices"
  ],
  "med-hedis-my-valueset-code-coverage": [
    "mappings"
  ],
  "med-hgnc-gene-symbol-alias-norm": [
    "genes"
  ],
  "med-hgvs-variant-nomenclature-lint": [
    "variants"
  ],
  "med-hhs-oid-urn-registry-validator": [
    "oids",
    "uuids"
  ],
  "med-hie-break-glass-patient-notify": [
    "mrn",
    "start_date",
    "end_date",
    "audit_events"
  ],
  "med-hie-consent-opt-in-out-sync": [
    "consent_log",
    "feed_batch"
  ],
  "med-hipaa-3digit-zip-20k-suppress": [
    "zip5_codes"
  ],
  "med-hipaa-age-over-89-topcode-audit": [
    "patients_csv"
  ],
  "med-hl7v2-bar-p01-p05-billing-acct": [
    "mt",
    "gt1",
    "in1",
    "in1p",
    "dg1",
    "pr1"
  ],
  "med-hl7v2-dft-p03-ft1-charge-tie": [
    "mt",
    "txd",
    "txt",
    "code",
    "qty",
    "unit",
    "ext",
    "n20",
    "n21"
  ],
  "med-hl7v2-elr-oru-r01-aphl-lint": [
    "mt",
    "ver",
    "oid",
    "spm_sys",
    "spm_cd",
    "obx3",
    "obx5k",
    "obx5v",
    "clia"
  ],
  "med-hl7v2-fhs-bhs-batch-envelope": [
    "segs"
  ],
  "med-hl7v2-interface-routing-filter": [
    "expr",
    "msgs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-flow-antibody-panel-cocktail": [
    "antibodies",
    "buffer_ul_per_test",
    "n_fmo",
    "n_samples",
    "overage_pct"
  ],
  "med-flow-cell-sequencing-run-metrics": [
    "lanes",
    "lanes_csv"
  ],
  "med-flow-fcs31-header-comp-lint": [
    "header",
    "par",
    "pnn",
    "spillover",
    "spillover_csv",
    "tot"
  ],
  "med-genbank-embl-locus-bp-checksum": [
    "features",
    "locus_bp",
    "origin"
  ],
  "med-genome-assembly-n50-l50-calc": [
    "busco_complete",
    "busco_pct",
    "busco_total",
    "contigs",
    "gc_bases"
  ],
  "med-gff3-gtf2-attribute-dag-lint": [
    "features"
  ],
  "med-gudid-device-xml-csv-normalize": [
    "devices",
    "devices_csv"
  ],
  "med-hedis-my-valueset-code-coverage": [
    "mappings"
  ],
  "med-hgnc-gene-symbol-alias-norm": [
    "genes"
  ],
  "med-hgvs-variant-nomenclature-lint": [
    "variants"
  ],
  "med-hhs-oid-urn-registry-validator": [
    "oids",
    "uuids"
  ],
  "med-hie-break-glass-patient-notify": [
    "audit_events",
    "end_date",
    "mrn",
    "start_date"
  ],
  "med-hie-consent-opt-in-out-sync": [
    "consent_log",
    "feed_batch"
  ],
  "med-hipaa-3digit-zip-20k-suppress": [
    "zip5_codes"
  ],
  "med-hipaa-age-over-89-topcode-audit": [
    "patients",
    "patients_csv"
  ],
  "med-hl7v2-bar-p01-p05-billing-acct": [
    "dg1",
    "gt1",
    "in1",
    "in1p",
    "mt",
    "pr1"
  ],
  "med-hl7v2-dft-p03-ft1-charge-tie": [
    "code",
    "ext",
    "mt",
    "n20",
    "n21",
    "qty",
    "txd",
    "txt",
    "unit"
  ],
  "med-hl7v2-elr-oru-r01-aphl-lint": [
    "clia",
    "mt",
    "obx3",
    "obx5k",
    "obx5v",
    "oid",
    "spm_cd",
    "spm_sys",
    "ver"
  ],
  "med-hl7v2-fhs-bhs-batch-envelope": [
    "segs"
  ],
  "med-hl7v2-interface-routing-filter": [
    "expr",
    "msgs"
  ]
}.items()}
CSV_MODES = {
  "med-flow-cell-sequencing-run-metrics": [
    "lanes",
    "lanes_csv"
  ],
  "med-flow-fcs31-header-comp-lint": [
    "spillover",
    "spillover_csv"
  ],
  "med-gudid-device-xml-csv-normalize": [
    "devices",
    "devices_csv"
  ],
  "med-hipaa-age-over-89-topcode-audit": [
    "patients",
    "patients_csv"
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
    def fn_render_flow_panel_mix(tid, d, u):
        req = ("n_samples", "n_fmo", "overage_pct", "antibodies", "buffer_ul_per_test")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        n_samples = u.int_in(d.get("n_samples"), 1, 10000)
        n_fmo = u.int_in(d.get("n_fmo"), 0, 1000)
        overage = u.int_in(d.get("overage_pct"), 0, 100)
        buffer_ul = u.int_in(d.get("buffer_ul_per_test"), 1, 10000)
        if n_samples is None or n_fmo is None or overage is None or buffer_ul is None:
            return u.inv(tid, "invalid_input")
        ab = d.get("antibodies")
        if not isinstance(ab, list) or not (1 <= len(ab) <= 50):
            return u.inv(tid, "invalid_input")
        pairs = []
        seen = set()
        total_per_test = 0
        for item in ab:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                return u.inv(tid, "invalid_input")
            name = u.str_id(item[0], cap=80)
            ul = u.int_in(item[1], 1, 1000)
            if name is None or ul is None or name in seen:
                return u.inv(tid, "invalid_input")
            seen.add(name)
            pairs.append((name, ul))
            total_per_test += ul
        base = n_samples + n_fmo
        total_tubes = (base * (100 + overage) + 99) // 100
        totals = {}
        for name, ul in sorted(pairs):
            totals[name] = ul * total_tubes
        return {
            "task_id": tid,
            "status": "valid",
            "total_tubes": total_tubes,
            "antibody_totals": totals,
            "buffer_total_ul": buffer_ul * total_tubes,
            "final_volume_per_tube_ul": total_per_test + buffer_ul,
        }

    def fn_render_seq_run_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lanes" not in d and "lanes_csv" not in d:
            return u.need(tid, ["lanes"])
        header = ("lane", "density_k", "pf_pct", "q30_pct", "error_pct", "phix_pct")
        rows = None
        if "lanes" in d:
            raw_rows = d.get("lanes")
            if not isinstance(raw_rows, list):
                return u.inv(tid, "invalid_input")
            rows = raw_rows
        else:
            raw = d.get("lanes_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            raw_s = raw.strip()
            lines = raw_s.splitlines()
            first = lines[0].strip() if lines else ""
            header_line = ",".join(header)
            cands = [raw_s]
            if first == header_line:
                cands.append("\n".join(lines[1:]))
            else:
                cands.append(header_line + "\n" + raw_s)
            for cand in cands:
                if not cand.strip():
                    continue
                rr = u.parse_csv(cand, header, max_rows=50)
                if rr is not None:
                    if rr and isinstance(rr[0], (list, tuple)) and tuple(rr[0]) == header:
                        rr = rr[1:]
                    rows = rr
                    break
        if not isinstance(rows, list) or not (1 <= len(rows) <= 50):
            return u.inv(tid, "invalid_input")
        def cv(v, lo, hi):
            return u.csv_int(v, lo, hi) if isinstance(v, str) else u.int_in(v, lo, hi)
        seen = set()
        all_pass = True
        min_q30 = None
        max_err = None
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 6:
                return u.inv(tid, "invalid_input")
            lane = cv(row[0], 1, 100)
            dens = cv(row[1], 100, 3000)
            pf = cv(row[2], 0, 100)
            q30 = cv(row[3], 0, 100)
            err = cv(row[4], 0, 100)
            phix = cv(row[5], 0, 100)
            if lane is None or dens is None or pf is None or q30 is None or err is None or phix is None:
                return u.inv(tid, "invalid_input")
            if lane in seen:
                return u.inv(tid, "invalid_input")
            seen.add(lane)
            if not (800 <= dens <= 1600 and pf >= 80 and q30 >= 75 and err <= 2 and 1 <= phix <= 20):
                all_pass = False
            min_q30 = q30 if min_q30 is None or q30 < min_q30 else min_q30
            max_err = err if max_err is None or err > max_err else max_err
        return {
            "task_id": tid,
            "status": "valid",
            "lane_count": len(rows),
            "all_pass": all_pass,
            "min_q30_pct": min_q30,
            "max_error_pct": max_err,
        }

    def fn_render_fcs_header_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("header", "tot", "par", "pnn") if k not in d]
        if "spillover" not in d and "spillover_csv" not in d:
            missing.append("spillover")
        if missing:
            return u.need(tid, missing)
        header = d.get("header")
        if not isinstance(header, str) or len(header) != 58 or header[:6] != "FCS3.1" or header[6:10] != "    ":
            return u.inv(tid, "invalid_input")
        offs = []
        for i in range(6):
            seg = header[10 + 8 * i:18 + 8 * i].strip()
            if seg == "":
                offs.append(0)
            elif all("0" <= ch <= "9" for ch in seg):
                offs.append(int(seg))
            else:
                return u.inv(tid, "invalid_input")
        ts, te, ds, de, a_s, a_e = offs
        if ts < 58 or te <= ts or ds <= te or de < ds or de > 1000000000:
            return u.inv(tid, "invalid_input")
        if (a_s == 0) != (a_e == 0):
            return u.inv(tid, "invalid_input")
        if a_s != 0 and (a_s <= de or a_e <= a_s):
            return u.inv(tid, "invalid_input")
        tot = u.int_in(d.get("tot"), 1, 100000000)
        par = u.int_in(d.get("par"), 1, 50)
        if tot is None or par is None:
            return u.inv(tid, "invalid_input")
        pnn = d.get("pnn")
        if not isinstance(pnn, list) or len(pnn) != par:
            return u.inv(tid, "invalid_input")
        names = []
        seen = set()
        for x in pnn:
            name = u.str_id(x, cap=40)
            if name is None or name in seen:
                return u.inv(tid, "invalid_input")
            seen.add(name)
            names.append(name)
        if "spillover" in d:
            mat = d.get("spillover")
            if not isinstance(mat, list) or len(mat) != par:
                return u.inv(tid, "invalid_input")
            rows = mat
        else:
            raw = d.get("spillover_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            header_line = ",".join(names)
            raw_s = raw.strip()
            lines = raw_s.splitlines()
            first = lines[0].strip() if lines else ""
            cands = [raw_s]
            if first == header_line:
                cands.append("\n".join(lines[1:]))
            else:
                cands.append(header_line + "\n" + raw_s)
            rows = None
            for cand in cands:
                if not cand.strip():
                    continue
                rr = u.parse_csv(cand, tuple(names), max_rows=50)
                if rr is not None:
                    if rr and isinstance(rr[0], (list, tuple)) and tuple(rr[0]) == tuple(names):
                        rr = rr[1:]
                    rows = rr
                    break
            if not isinstance(rows, list):
                return u.inv(tid, "invalid_input")
        if len(rows) != par:
            return u.inv(tid, "invalid_input")
        total = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != par:
                return u.inv(tid, "invalid_input")
            for cell in row:
                val = u.csv_int(cell, 0, 1000000) if isinstance(cell, str) else u.int_in(cell, 0, 1000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                total += val
        return {
            "task_id": tid,
            "status": "valid",
            "par": par,
            "header_valid": True,
            "matrix_cells": par * par,
            "matrix_sum": total,
            "text_start": ts,
            "data_end": de,
        }

    def fn_render_gbk_locus_len(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("locus_bp", "features", "origin")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        locus_bp = u.int_in(d.get("locus_bp"), 1, 1000000000)
        if locus_bp is None:
            return u.inv(tid, "invalid_input")
        features = d.get("features")
        if not isinstance(features, list) or len(features) > 1000:
            return u.inv(tid, "invalid_input")
        def digits(s):
            return len(s) > 0 and len(s) <= 10 and all("0" <= ch <= "9" for ch in s)
        def parse_expr(expr):
            s = expr.strip()
            if not s:
                return None
            low = s.lower()
            if low.startswith("complement(") and s.endswith(")"):
                return parse_expr(s[11:-1])
            if low.startswith("join(") and s.endswith(")"):
                inner = s[5:-1]
                parts = []
                depth = 0
                start = 0
                for i, ch in enumerate(inner):
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth < 0:
                            return None
                    elif ch == "," and depth == 0:
                        parts.append(inner[start:i])
                        start = i + 1
                if depth != 0:
                    return None
                parts.append(inner[start:])
                out = []
                for part in parts:
                    sub = parse_expr(part)
                    if sub is None:
                        return None
                    out.extend(sub)
                return out
            if s.count("..") == 1:
                left, right = s.split("..")
                left = left.strip()
                right = right.strip()
                if not digits(left) or not digits(right):
                    return None
                a = int(left)
                b = int(right)
                if b < a:
                    return None
            else:
                if ".." in s or not digits(s):
                    return None
                a = int(s)
                b = a
            if a < 1:
                return None
            return [(a, b)]
        intervals = []
        max_end = 0
        for f in features:
            if not isinstance(f, str) or len(f) > 200:
                return u.inv(tid, "invalid_input")
            got = parse_expr(f)
            if got is None:
                return u.inv(tid, "invalid_input")
            for a, b in got:
                if a < 1 or b > locus_bp:
                    return u.inv(tid, "invalid_input")
                intervals.append((a, b))
                if b > max_end:
                    max_end = b
        origin = d.get("origin")
        if not isinstance(origin, str) or len(origin) > 1000000:
            return u.inv(tid, "invalid_input")
        allowed = "ACGTUNRYSWKMBDHVacgtunryswkmbdhv"
        seq_len = 0
        for ch in origin:
            if ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
                if ch not in allowed:
                    return u.inv(tid, "invalid_input")
                seq_len += 1
            elif "0" <= ch <= "9" or ch in " \t\r\n":
                pass
            else:
                return u.inv(tid, "invalid_input")
        if seq_len != locus_bp:
            return u.inv(tid, "invalid_input")
        return {
            "task_id": tid,
            "status": "valid",
            "locus_bp": locus_bp,
            "origin_len": seq_len,
            "feature_intervals": len(intervals),
            "max_feature_end": max_end,
            "bp_match": True,
        }

    def fn_render_assembly_n50(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("contigs", "gc_bases", "busco_complete", "busco_total", "busco_pct")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        contigs = d.get("contigs")
        if not isinstance(contigs, list) or not (1 <= len(contigs) <= 1000):
            return u.inv(tid, "invalid_input")
        lengths = []
        for x in contigs:
            v = u.int_in(x, 1, 1000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            lengths.append(v)
        total_bp = sum(lengths)
        gc_bases = u.int_in(d.get("gc_bases"), 0, total_bp)
        bc = u.int_in(d.get("busco_complete"), 0, 1000000)
        bt = u.int_in(d.get("busco_total"), 1, 1000000)
        bpct = u.int_in(d.get("busco_pct"), 0, 100)
        if gc_bases is None or bc is None or bt is None or bpct is None or bc > bt:
            return u.inv(tid, "invalid_input")
        computed_busco = u.div_he(bc * 100, bt)
        if computed_busco != bpct:
            return u.inv(tid, "invalid_input")
        gc_pct = u.div_he(gc_bases * 100, total_bp)
        ordered = sorted(lengths, reverse=True)
        n50 = 0
        l50 = 0
        n90 = 0
        l90 = 0
        cum = 0
        for i, length in enumerate(ordered):
            cum += length
            if l50 == 0 and cum * 2 >= total_bp:
                n50 = length
                l50 = i + 1
            if l90 == 0 and cum * 10 >= total_bp * 9:
                n90 = length
                l90 = i + 1
            if l50 and l90:
                break
        return {
            "task_id": tid,
            "status": "valid",
            "total_bp": total_bp,
            "gc_pct": gc_pct,
            "n50": n50,
            "n90": n90,
            "l50": l50,
            "l90": l90,
            "busco_pct": computed_busco,
        }

    RENDER_FNS = {
        "med-flow-antibody-panel-cocktail": fn_render_flow_panel_mix,
        "med-flow-cell-sequencing-run-metrics": fn_render_seq_run_gate,
        "med-flow-fcs31-header-comp-lint": fn_render_fcs_header_lint,
        "med-genbank-embl-locus-bp-checksum": fn_render_gbk_locus_len,
        "med-genome-assembly-n50-l50-calc": fn_render_assembly_n50,
    }
    return RENDER_FNS


def _init_b1():
    import re

    def render_gff3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "features" not in d or d["features"] is None:
            return u.need(tid, ["features"])
        feats = d["features"]
        if not isinstance(feats, list) or len(feats) == 0 or len(feats) > 50:
            return u.inv(tid, "bad_features")
        ids = {}
        rows = []
        for f in feats:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_row")
            fid = f.get("id")
            if type(fid) is not str or not fid or len(fid) > 32:
                return u.inv(tid, "bad_id")
            if fid in ids:
                return u.inv(tid, "dup_id")
            typ = f.get("type")
            if type(typ) is not str or typ not in ("gene", "transcript", "exon", "CDS"):
                return u.inv(tid, "bad_type")
            st = u.int_in(f.get("start"), 1, 1000000000)
            en = u.int_in(f.get("end"), 1, 1000000000)
            if st is None or en is None or st > en:
                return u.inv(tid, "bad_span")
            strand = f.get("strand")
            if type(strand) is not str or strand not in ("+", "-", "."):
                return u.inv(tid, "bad_strand")
            phase = f.get("phase")
            if typ == "CDS":
                if phase is None or u.int_in(phase, 0, 2) is None:
                    return u.inv(tid, "bad_phase")
            elif phase is not None:
                if u.int_in(phase, 0, 2) is None:
                    return u.inv(tid, "bad_phase")
            parent = f.get("parent", "")
            if parent is None:
                parent = ""
            if type(parent) is not str:
                return u.inv(tid, "bad_parent")
            ids[fid] = (typ, st, en)
            rows.append((fid, st, en, parent))
        edges = 0
        for fid, st, en, parent in rows:
            if parent != "":
                if parent not in ids:
                    return u.inv(tid, "missing_parent")
                ptyp, pst, pen = ids[parent]
                if st < pst or en > pen:
                    return u.inv(tid, "parent_bounds")
                edges += 1
        pmap = {r[0]: r[3] for r in rows}
        for sid in pmap:
            seen = set()
            cur = sid
            while cur != "":
                if cur in seen:
                    return u.inv(tid, "cycle")
                seen.add(cur)
                cur = pmap.get(cur, "")
        roots = sum(1 for r in rows if r[3] == "")
        return {"task_id": tid, "status": "valid", "features": len(rows), "edges": edges, "roots": roots}

    def render_gudid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_json = "devices" in d and d["devices"] is not None
        has_csv = "devices_csv" in d and d["devices_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["devices"])
        header = ("di", "brand", "version", "gmdn", "single_use", "latex_free", "mri_safety", "sterilization")
        mris = ("MR_Safe", "MR_Conditional", "MR_Unsafe")
        sters = ("EO", "Gamma", "Steam", "None")
        devices = []
        if has_csv and not has_json:
            raw = d["devices_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 8:
                    return u.inv(tid, "bad_row")
                di = u.str_id(row[0], cap=80)
                brand = row[1]
                ver = u.csv_int(row[2], 0, 1000000)
                gmdn = row[3]
                su = u.csv_bool(row[4])
                lf = u.csv_bool(row[5])
                mri = row[6]
                ster = row[7]
                if di is None or not isinstance(brand, str) or not brand or len(brand) > 120 or ver is None:
                    return u.inv(tid, "bad_row")
                if not isinstance(gmdn, str) or not gmdn or len(gmdn) > 120 or su is None or lf is None:
                    return u.inv(tid, "bad_row")
                if mri not in mris or ster not in sters:
                    return u.inv(tid, "bad_enum")
                devices.append({"di": di, "brand": brand, "version": ver, "gmdn": gmdn, "single_use": su, "latex_free": lf, "mri_safety": mri, "sterilization": ster})
        else:
            devs = d.get("devices")
            if not isinstance(devs, list) or len(devs) == 0 or len(devs) > 50:
                return u.inv(tid, "bad_devices")
            for x in devs:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                di = u.str_id(x.get("di"), cap=80)
                brand = x.get("brand")
                ver = u.int_in(x.get("version"), 0, 1000000)
                gmdn = x.get("gmdn")
                su = x.get("single_use")
                lf = x.get("latex_free")
                mri = x.get("mri_safety")
                ster = x.get("sterilization")
                if di is None or not isinstance(brand, str) or not brand or len(brand) > 120 or ver is None:
                    return u.inv(tid, "bad_row")
                if not isinstance(gmdn, str) or not gmdn or len(gmdn) > 120:
                    return u.inv(tid, "bad_row")
                if type(su) is not bool or type(lf) is not bool:
                    return u.inv(tid, "bad_bool")
                if not isinstance(mri, str) or mri not in mris or not isinstance(ster, str) or ster not in sters:
                    return u.inv(tid, "bad_enum")
                devices.append({"di": di, "brand": brand, "version": ver, "gmdn": gmdn, "single_use": su, "latex_free": lf, "mri_safety": mri, "sterilization": ster})
        if not devices:
            return u.inv(tid, "bad_row")
        seen = set()
        for rec in devices:
            if rec["di"] in seen:
                return u.inv(tid, "dup_di")
            seen.add(rec["di"])
        return {"task_id": tid, "status": "valid", "count": len(devices), "records": devices}

    def render_hedis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "mappings" not in d or d["mappings"] is None:
            return u.need(tid, ["mappings"])
        ms = d["mappings"]
        if not isinstance(ms, list) or len(ms) == 0 or len(ms) > 100:
            return u.inv(tid, "bad_mappings")
        allowed = ("ICD10CM", "CPT", "HCPCS", "LOINC", "CVX", "SNOMED", "NDC")
        legacy = ("ICD9CM", "ICD9", "ICD-9-CM", "ICD-9")
        systems = set()
        valuesets = set()
        for m in ms:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_row")
            vs = m.get("valueset")
            sy = m.get("system")
            code = m.get("code")
            if not isinstance(vs, str) or not vs or len(vs) > 80:
                return u.inv(tid, "bad_row")
            if not isinstance(code, str) or not code or len(code) > 80:
                return u.inv(tid, "bad_row")
            if not isinstance(sy, str) or not sy:
                return u.inv(tid, "bad_system")
            if sy in legacy:
                return u.inv(tid, "icd9_leak")
            if sy not in allowed:
                return u.inv(tid, "bad_system")
            systems.add(sy)
            valuesets.add(vs)
        return {"task_id": tid, "status": "valid", "count": len(ms), "systems": sorted(systems), "valuesets": sorted(valuesets)}

    def render_hgnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "genes" not in d or d["genes"] is None:
            return u.need(tid, ["genes"])
        genes = d["genes"]
        if not isinstance(genes, list) or len(genes) == 0 or len(genes) > 100:
            return u.inv(tid, "bad_genes")
        approved = {
            "TP53": "HGNC:11998", "BRCA1": "HGNC:1100", "EGFR": "HGNC:3236",
            "KRAS": "HGNC:6407", "MYC": "HGNC:7553", "APC": "HGNC:583",
            "PTEN": "HGNC:9588", "RB1": "HGNC:10235", "BRAF": "HGNC:1097",
            "PIK3CA": "HGNC:8975", "SEPTIN1": "HGNC:15851",
            "SEPTIN2": "HGNC:10768", "MARCHF1": "HGNC:26054",
            "MARCHF2": "HGNC:28011", "SEPTIN9": "HGNC:7323",
        }
        aliases = {
            "SEPT1": "SEPTIN1", "SEPT2": "SEPTIN2", "SEPT9": "SEPTIN9",
            "MARCH1": "MARCHF1", "MARCH2": "MARCHF2",
        }
        excel = {
            "1-MAR": "MARCHF1", "2-MAR": "MARCHF2",
            "1-SEP": "SEPTIN1", "2-SEP": "SEPTIN2", "9-SEP": "SEPTIN9",
        }
        records = []
        artifacts = 0
        for g in genes:
            if type(g) is not str or not g or len(g) > 40:
                return u.inv(tid, "bad_symbol")
            key = g.strip().upper()
            if key in approved:
                sym = key
                src = "approved"
            elif key in aliases:
                sym = aliases[key]
                src = "alias"
            elif key in excel:
                sym = excel[key]
                src = "excel_date"
                artifacts += 1
            else:
                return u.inv(tid, "unknown_symbol")
            records.append({"input": g, "symbol": sym, "hgnc_id": approved[sym], "source": src})
        return {"task_id": tid, "status": "valid", "count": len(records), "excel_artifacts": artifacts, "records": records}

    def render_hgvs(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "variants" not in d or d["variants"] is None:
            return u.need(tid, ["variants"])
        vs = d["variants"]
        if not isinstance(vs, list) or len(vs) == 0 or len(vs) > 50:
            return u.inv(tid, "bad_variants")
        acc_re = re.compile(r"^(NM|NR|NC|NG|NT|NW|XM|XR|NP|YP)_([0-9]{6,9})\.([0-9]+)$")
        bare_acc_re = re.compile(r"^(NM|NR|NC|NG|NT|NW|XM|XR|NP|YP)_[0-9]+$")
        coord_re = re.compile(r"^(c|g|n|m)\.([0-9]+)(?:_([0-9]+))?([ACGTN]>[ACGTN]|del|dup|ins[ACGTN]+|delins[ACGTN]+|=)$")
        prot_re = re.compile(r"^p\.\(?([A-Z][a-z]{2})([0-9]+)([A-Z][a-z]{2}|\*|=|del|dup|fs(?:Ter[0-9]+)?)\)?$")
        recs = []
        for item in vs:
            if type(item) is not str or not item or len(item) > 120:
                return u.inv(tid, "bad_syntax")
            acc = ""
            body = item
            if ":" in item:
                parts = item.split(":")
                if len(parts) != 2:
                    return u.inv(tid, "bad_syntax")
                ap, body = parts
                if "." not in ap:
                    if bare_acc_re.match(ap):
                        return u.inv(tid, "missing_version")
                    return u.inv(tid, "bad_accession")
                if not acc_re.match(ap):
                    return u.inv(tid, "bad_accession")
                acc = ap
            if body.startswith("p."):
                m = prot_re.match(body)
                if not m:
                    return u.inv(tid, "bad_syntax")
                start = int(m.group(2))
                recs.append({"accession": acc, "kind": "p", "start": start, "end": start, "op": "protein"})
            else:
                m = coord_re.match(body)
                if not m:
                    if re.match(r"^(c|g|n|m)\.", body):
                        return u.inv(tid, "bad_op")
                    return u.inv(tid, "bad_syntax")
                kind = m.group(1)
                start = int(m.group(2))
                end = int(m.group(3)) if m.group(3) is not None else start
                raw = m.group(4)
                if start < 1 or end < 1 or start > end:
                    return u.inv(tid, "order")
                if ">" in raw:
                    op = "sub"
                elif raw == "del":
                    op = "del"
                elif raw == "dup":
                    op = "dup"
                elif raw.startswith("ins"):
                    op = "ins"
                elif raw.startswith("delins"):
                    op = "delins"
                else:
                    op = "eq"
                recs.append({"accession": acc, "kind": kind, "start": start, "end": end, "op": op})
        return {"task_id": tid, "status": "valid", "count": len(recs), "variants": recs}

    RENDER_FNS = {
        "med-gff3-gtf2-attribute-dag-lint": render_gff3,
        "med-gudid-device-xml-csv-normalize": render_gudid,
        "med-hedis-my-valueset-code-coverage": render_hedis,
        "med-hgnc-gene-symbol-alias-norm": render_hgnc,
        "med-hgvs-variant-nomenclature-lint": render_hgvs,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_oid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("oids", "uuids") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        oids = d.get("oids")
        uuids = d.get("uuids")
        if not isinstance(oids, list) or not isinstance(uuids, list):
            return u.inv(tid, "invalid_input")
        if not oids and not uuids:
            return u.need(tid, ["oids", "uuids"])
        for v in oids:
            if not isinstance(v, str):
                return u.inv(tid, "invalid_input")
            s = v.strip()
            if not s or len(s) > 128:
                return u.inv(tid, "invalid_input")
            parts = s.split(".")
            if len(parts) < 2:
                return u.inv(tid, "invalid_input")
            for p in parts:
                if not p or len(p) > 9 or (len(p) > 1 and p[0] == "0"):
                    return u.inv(tid, "invalid_input")
                for ch in p:
                    if ch < "0" or ch > "9":
                        return u.inv(tid, "invalid_input")
            a = int(parts[0])
            b = int(parts[1])
            if a < 0 or a > 2:
                return u.inv(tid, "invalid_input")
            if (a == 0 or a == 1) and (b < 0 or b > 39):
                return u.inv(tid, "invalid_input")
        hexd = "0123456789abcdefABCDEF"
        for v in uuids:
            if not isinstance(v, str):
                return u.inv(tid, "invalid_input")
            s = v.strip()
            if len(s) != 45 or not s.startswith("urn:uuid:"):
                return u.inv(tid, "invalid_input")
            h = s[9:]
            if len(h) != 36:
                return u.inv(tid, "invalid_input")
            for i in (8, 13, 18, 23):
                if h[i] != "-":
                    return u.inv(tid, "invalid_input")
            for i in range(36):
                if i in (8, 13, 18, 23):
                    continue
                if h[i] not in hexd:
                    return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "oid_count": len(oids), "uuid_count": len(uuids)}

    def fn_render_access(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("mrn", "start_date", "end_date", "audit_events")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mrn = u.str_id(d.get("mrn"), 80)
        if mrn is None:
            return u.inv(tid, "invalid_input")
        ds = u.parse_date(d.get("start_date"))
        de = u.parse_date(d.get("end_date"))
        if ds is None or de is None or de < ds:
            return u.inv(tid, "invalid_input")
        evs = d.get("audit_events")
        if not isinstance(evs, list):
            return u.inv(tid, "invalid_input")
        rows = []
        for ev in evs:
            if not isinstance(ev, dict):
                return u.inv(tid, "invalid_input")
            for k in ("date", "mrn", "user", "org", "role"):
                if k not in ev or ev.get(k) is None:
                    return u.inv(tid, "invalid_input")
            dt = u.parse_date(ev.get("date"))
            em = u.str_id(ev.get("mrn"), 80)
            us = u.str_id(ev.get("user"), 80)
            og = u.str_id(ev.get("org"), 80)
            rl = u.str_id(ev.get("role"), 80)
            if dt is None or em is None or us is None or og is None or rl is None:
                return u.inv(tid, "invalid_input")
            if em == mrn and ds <= dt <= de:
                rows.append((dt, us, og, rl))
        rows.sort(reverse=True)
        out = [{"date": r[0].isoformat(), "user": r[1], "org": r[2], "role": r[3]} for r in rows]
        return {"task_id": tid, "status": "valid", "mrn": mrn, "entries": out, "count": len(out)}

    def fn_render_consent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("consent_log", "feed_batch") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        clog = d.get("consent_log")
        feed = d.get("feed_batch")
        if not isinstance(clog, list) or not isinstance(feed, list):
            return u.inv(tid, "invalid_input")
        latest = {}
        for c in clog:
            if not isinstance(c, dict):
                return u.inv(tid, "invalid_input")
            for k in ("mrn", "date", "opt_out"):
                if k not in c or c.get(k) is None:
                    return u.inv(tid, "invalid_input")
            m = u.str_id(c.get("mrn"), 80)
            dt = u.parse_date(c.get("date"))
            oo = c.get("opt_out")
            if m is None or dt is None or not isinstance(oo, bool):
                return u.inv(tid, "invalid_input")
            if m not in latest or dt > latest[m][0] or (dt == latest[m][0] and oo and not latest[m][1]):
                latest[m] = (dt, oo)
        opted = set()
        for m in latest:
            if latest[m][1]:
                opted.add(m)
        allowed = []
        blocked = set()
        for f in feed:
            if not isinstance(f, dict):
                return u.inv(tid, "invalid_input")
            for k in ("mrn", "feed"):
                if k not in f or f.get(k) is None:
                    return u.inv(tid, "invalid_input")
            m = u.str_id(f.get("mrn"), 80)
            fd = u.str_id(f.get("feed"), 80)
            if m is None or fd is None:
                return u.inv(tid, "invalid_input")
            if m in opted:
                blocked.add(m)
            else:
                allowed.append((m, fd))
        allowed.sort()
        out = [{"mrn": a[0], "feed": a[1]} for a in allowed]
        bl = sorted(blocked)
        return {"task_id": tid, "status": "valid", "allowed": out, "blocked_mrns": bl, "allowed_count": len(out), "blocked_count": len(bl)}

    def fn_render_zip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "zip5_codes" not in d or d.get("zip5_codes") is None:
            return u.need(tid, ["zip5_codes"])
        zs = d.get("zip5_codes")
        if not isinstance(zs, list):
            return u.inv(tid, "invalid_input")
        bad = {"036", "059", "063", "102", "203", "556", "692", "790", "821", "823", "830", "831", "878", "879", "884", "890", "893"}
        out = []
        for v in zs:
            if not isinstance(v, str) or len(v) != 5:
                return u.inv(tid, "invalid_input")
            for ch in v:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            p = v[:3]
            out.append({"zip5": v, "zip3": ("000" if p in bad else p)})
        return {"task_id": tid, "status": "valid", "mapped": out, "count": len(out)}

    def fn_render_age(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        csv_raw = d.get("patients_csv")
        pats = d.get("patients")
        if csv_raw is None and pats is None:
            return u.need(tid, ["patients_csv"])
        rows_out = []
        top = 0
        sup = 0
        if csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(csv_raw, ("mrn", "age", "birth_year"), max_rows=50)
            if rows is None or not isinstance(rows, list):
                return u.inv(tid, "invalid_input")
            if rows and isinstance(rows[0], (list, tuple)) and len(rows[0]) >= 3:
                h0 = rows[0]
                if isinstance(h0[0], str) and isinstance(h0[1], str) and isinstance(h0[2], str):
                    if h0[0].strip() == "mrn" and h0[1].strip() == "age" and h0[2].strip() == "birth_year":
                        rows = rows[1:]
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) < 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "invalid_input")
                m = u.str_id(row[0], 80)
                if m is None:
                    return u.inv(tid, "invalid_input")
                ac = row[1].strip()
                if ac == "90+":
                    age_out = "90+"
                    ge = True
                else:
                    n = u.csv_int(ac, 0, 130)
                    if n is None:
                        return u.inv(tid, "invalid_input")
                    ge = n >= 90
                    age_out = "90+" if ge else n
                bc = row[2].strip()
                if bc == "":
                    by = None
                else:
                    by = u.csv_int(bc, 1850, 2026)
                    if by is None:
                        return u.inv(tid, "invalid_input")
                if ge:
                    top += 1
                    if by is not None:
                        sup += 1
                    by_out = None
                else:
                    by_out = by
                rows_out.append({"mrn": m, "age": age_out, "birth_year": by_out})
        else:
            if not isinstance(pats, list):
                return u.inv(tid, "invalid_input")
            for p in pats:
                if not isinstance(p, dict):
                    return u.inv(tid, "invalid_input")
                for k in ("mrn", "age", "birth_year"):
                    if k not in p:
                        return u.inv(tid, "invalid_input")
                m = u.str_id(p.get("mrn"), 80)
                if m is None:
                    return u.inv(tid, "invalid_input")
                av = p.get("age")
                if isinstance(av, str) and av.strip() == "90+":
                    age_out = "90+"
                    ge = True
                elif isinstance(av, int) and not isinstance(av, bool):
                    n = u.int_in(av, 0, 130)
                    if n is None:
                        return u.inv(tid, "invalid_input")
                    ge = n >= 90
                    age_out = "90+" if ge else n
                else:
                    return u.inv(tid, "invalid_input")
                bv = p.get("birth_year")
                if bv is None:
                    by = None
                elif isinstance(bv, int) and not isinstance(bv, bool):
                    by = u.int_in(bv, 1850, 2026)
                    if by is None:
                        return u.inv(tid, "invalid_input")
                elif isinstance(bv, str):
                    s = bv.strip()
                    if s == "":
                        by = None
                    else:
                        by = u.csv_int(s, 1850, 2026)
                        if by is None:
                            return u.inv(tid, "invalid_input")
                else:
                    return u.inv(tid, "invalid_input")
                if ge:
                    top += 1
                    if by is not None:
                        sup += 1
                    by_out = None
                else:
                    by_out = by
                rows_out.append({"mrn": m, "age": age_out, "birth_year": by_out})
        return {"task_id": tid, "status": "valid", "rows": rows_out, "topcoded_count": top, "birth_year_suppressed_count": sup}

    RENDER_FNS = {
        "med-hhs-oid-urn-registry-validator": fn_render_oid,
        "med-hie-break-glass-patient-notify": fn_render_access,
        "med-hie-consent-opt-in-out-sync": fn_render_consent,
        "med-hipaa-3digit-zip-20k-suppress": fn_render_zip,
        "med-hipaa-age-over-89-topcode-audit": fn_render_age,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_bar(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or mt not in ("BAR^P01", "BAR^P05"):
            return u.inv(tid, "bad_msh")
        if u.str_id(d.get("gt1"), 80) is None:
            return u.inv(tid, "bad_gt1")
        tiers = d.get("in1")
        pols = d.get("in1p")
        if type(tiers) is not list or type(pols) is not list:
            return u.inv(tid, "bad_in1")
        n = len(tiers)
        if not (1 <= n <= 50) or len(pols) != n:
            return u.inv(tid, "bad_in1")
        seen = set()
        for i in range(n):
            if type(tiers[i]) is not int or tiers[i] != i + 1:
                return u.inv(tid, "bad_in1")
            p = u.str_id(pols[i], 60)
            if p is None or p in seen:
                return u.inv(tid, "bad_in1")
            seen.add(p)
        dg = d.get("dg1")
        if type(dg) is not list or not (1 <= len(dg) <= 100):
            return u.inv(tid, "bad_dg1")
        for i in range(len(dg)):
            if type(dg[i]) is not int or dg[i] != i + 1:
                return u.inv(tid, "bad_dg1")
        pr = d.get("pr1")
        if type(pr) is not list or not (1 <= len(pr) <= 100):
            return u.inv(tid, "bad_pr1")
        for s in pr:
            if type(s) is not str or len(s) != 19 or s[10] != "T":
                return u.inv(tid, "bad_pr1")
            if u.parse_date(s[:10]) is None or s[13] != ":" or s[16] != ":":
                return u.inv(tid, "bad_pr1")
            for seg in (s[11:13], s[14:16], s[17:19]):
                if len(seg) != 2 or not all("0" <= c <= "9" for c in seg):
                    return u.inv(tid, "bad_pr1")
            if int(s[11:13]) > 23 or int(s[14:16]) > 59 or int(s[17:19]) > 59:
                return u.inv(tid, "bad_pr1")
        return {"task_id": tid, "status": "valid", "ins": n, "dg1": len(dg), "pr1": len(pr)}

    def fn_render_dft(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or mt != "DFT^P03":
            return u.inv(tid, "bad_msh")
        if u.parse_date(d.get("txd")) is None:
            return u.inv(tid, "bad_date")
        ty = d.get("txt")
        if type(ty) is not str or ty not in ("CG", "CD"):
            return u.inv(tid, "bad_type")
        code = u.str_id(d.get("code"), 20)
        if code is None or not all(c.isascii() and c.isalnum() for c in code):
            return u.inv(tid, "bad_code")
        qty = u.int_in(d.get("qty"), 1, 1000000)
        if qty is None:
            return u.inv(tid, "bad_qty")
        unit = u.int_in(d.get("unit"), 0, 1000000000)
        if unit is None:
            return u.inv(tid, "bad_unit")
        ext = u.int_in(d.get("ext"), 0, 1000000000000)
        if ext is None:
            return u.inv(tid, "bad_ext")
        if qty * unit != ext:
            return u.inv(tid, "tie_fail")
        for key in ("n20", "n21"):
            npi = d.get(key)
            if type(npi) is not str or len(npi) != 10 or not all("0" <= c <= "9" for c in npi):
                return u.inv(tid, "bad_npi")
        return {"task_id": tid, "status": "valid", "qty": qty, "ext": ext, "npis": 2}

    def fn_render_elr(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or mt != "ORU^R01":
            return u.inv(tid, "bad_msh")
        ver = d.get("ver")
        if type(ver) is not str or ver != "2.5.1":
            return u.inv(tid, "bad_ver")
        oid = d.get("oid")
        if type(oid) is not str or oid != "2.16.840.1.113883.9.11":
            return u.inv(tid, "bad_oid")
        sys_ = d.get("spm_sys")
        if type(sys_) is not str or sys_ not in ("LN", "SCT"):
            return u.inv(tid, "bad_spm")
        scd = u.str_id(d.get("spm_cd"), 40)
        if scd is None:
            return u.inv(tid, "bad_spm")
        if sys_ == "SCT":
            if not (1 <= len(scd) <= 18) or not all("0" <= c <= "9" for c in scd):
                return u.inv(tid, "bad_spm")
        else:
            parts = scd.split("-")
            if len(parts) != 2 or not (1 <= len(parts[0]) <= 10) or len(parts[1]) != 1:
                return u.inv(tid, "bad_spm")
            if not all("0" <= c <= "9" for c in parts[0]) or not ("0" <= parts[1] <= "9"):
                return u.inv(tid, "bad_spm")
        o3 = u.str_id(d.get("obx3"), 20)
        if o3 is None:
            return u.inv(tid, "bad_obx3")
        parts = o3.split("-")
        if len(parts) != 2 or not (1 <= len(parts[0]) <= 10) or len(parts[1]) != 1:
            return u.inv(tid, "bad_obx3")
        if not all("0" <= c <= "9" for c in parts[0]) or not ("0" <= parts[1] <= "9"):
            return u.inv(tid, "bad_obx3")
        k5 = d.get("obx5k")
        if type(k5) is not str or k5 not in ("NM", "CE"):
            return u.inv(tid, "bad_obx5k")
        v5 = u.str_id(d.get("obx5v"), 120)
        if v5 is None:
            return u.inv(tid, "bad_obx5v")
        if k5 == "NM":
            if not (1 <= len(v5) <= 18) or not all("0" <= c <= "9" for c in v5):
                return u.inv(tid, "bad_obx5v")
        else:
            bits = v5.split("^")
            if len(bits) < 2 or bits[0] == "":
                return u.inv(tid, "bad_obx5v")
        clia = u.str_id(d.get("clia"), 10)
        if clia is None or len(clia) != 10 or not all(c.isascii() and c.isalnum() for c in clia):
            return u.inv(tid, "bad_clia")
        if sum(1 for c in clia if "0" <= c <= "9") < 6:
            return u.inv(tid, "bad_clia")
        return {"task_id": tid, "status": "valid", "spm_ok": True, "obx_ok": True, "clia_ok": True}

    def fn_render_batch(tid, d, u):
        segs = d.get("segs")
        if type(segs) is not list or not (2 <= len(segs) <= 500):
            return u.inv(tid, "bad_segs")
        if type(segs[0]) is not str or segs[0] != "FHS":
            return u.inv(tid, "bad_env")
        i = 1
        batches = 0
        msgs = 0
        limit = len(segs) - 1
        while i < limit:
            s = segs[i]
            if type(s) is not str or len(s) > 64:
                return u.inv(tid, "bad_seg")
            if s != "BHS":
                return u.inv(tid, "bad_env")
            i += 1
            bmsgs = 0
            while i < limit and segs[i] == "MSH":
                bmsgs += 1
                i += 1
            if bmsgs < 1:
                return u.inv(tid, "bad_batch")
            if i >= limit:
                return u.inv(tid, "bad_env")
            bts = segs[i]
            if type(bts) is not str or len(bts) > 16 or not bts.startswith("BTS:"):
                return u.inv(tid, "bad_bts")
            suf = bts[4:]
            if not suf or len(suf) > 6 or not all("0" <= c <= "9" for c in suf):
                return u.inv(tid, "bad_bts")
            if int(suf) != bmsgs:
                return u.inv(tid, "bad_bts")
            batches += 1
            msgs += bmsgs
            i += 1
        if batches < 1:
            return u.inv(tid, "bad_batch")
        last = segs[-1]
        if type(last) is not str or len(last) > 16 or not last.startswith("FTS:"):
            return u.inv(tid, "bad_fts")
        suf = last[4:]
        if not suf or len(suf) > 6 or not all("0" <= c <= "9" for c in suf):
            return u.inv(tid, "bad_fts")
        if int(suf) != batches:
            return u.inv(tid, "bad_fts")
        return {"task_id": tid, "status": "valid", "batches": batches, "msgs": msgs}

    def fn_render_route(tid, d, u):
        expr = u.str_id(d.get("expr"), 300)
        if expr is None:
            return u.inv(tid, "bad_expr")
        msgs = d.get("msgs")
        if type(msgs) is not list or not (1 <= len(msgs) <= 100):
            return u.inv(tid, "bad_msg")
        clean = []
        for m in msgs:
            if type(m) is not list or len(m) != 3:
                return u.inv(tid, "bad_msg")
            vals = []
            for x in m:
                sx = u.str_id(x, 80)
                if sx is None:
                    return u.inv(tid, "bad_msg")
                vals.append(sx)
            clean.append(tuple(vals))
        toks = []
        i = 0
        n = len(expr)
        while i < n:
            c = expr[i]
            if c == " " or c == "\t":
                i += 1
                continue
            if c == "(" or c == ")":
                toks.append(c)
                i += 1
                continue
            if c == "=" or c == "!":
                if i + 1 < n and expr[i + 1] == "=":
                    toks.append(expr[i:i + 2])
                    i += 2
                    continue
                return u.inv(tid, "bad_expr")
            if c == "'":
                j = expr.find("'", i + 1)
                if j < 0:
                    return u.inv(tid, "bad_expr")
                lit = expr[i + 1:j]
                if len(lit) > 80 or any(ord(ch) < 32 or ord(ch) == 127 for ch in lit):
                    return u.inv(tid, "bad_expr")
                toks.append(("lit", lit))
                i = j + 1
                continue
            if c.isalpha() or c == "_":
                j = i + 1
                while j < n and (expr[j].isalnum() or expr[j] in "_-"):
                    j += 1
                w = expr[i:j]
                if w == "AND" or w == "OR":
                    toks.append(w)
                elif w == "MSH-9" or w == "PV1-2" or w == "OBR-4":
                    toks.append(("fld", w))
                else:
                    return u.inv(tid, "bad_expr")
                i = j
                continue
            return u.inv(tid, "bad_expr")
        if not toks or len(toks) > 120:
            return u.inv(tid, "bad_expr")

        def p_or(p):
            r = p_and(p)
            if r is None:
                return None
            node, p = r
            while p < len(toks) and toks[p] == "OR":
                r2 = p_and(p + 1)
                if r2 is None:
                    return None
                node = ("OR", node, r2[0])
                p = r2[1]
            return node, p

        def p_and(p):
            r = p_atom(p)
            if r is None:
                return None
            node, p = r
            while p < len(toks) and toks[p] == "AND":
                r2 = p_atom(p + 1)
                if r2 is None:
                    return None
                node = ("AND", node, r2[0])
                p = r2[1]
            return node, p

        def p_atom(p):
            if p >= len(toks):
                return None
            t = toks[p]
            if t == "(":
                r = p_or(p + 1)
                if r is None:
                    return None
                node, p = r
                if p >= len(toks) or toks[p] != ")":
                    return None
                return node, p + 1
            if type(t) is tuple and len(t) == 2 and t[0] == "fld":
                if p + 2 >= len(toks):
                    return None
                op = toks[p + 1]
                lit = toks[p + 2]
                if type(op) is not str or not (op == "==" or op == "!="):
                    return None
                if type(lit) is not tuple or len(lit) != 2 or lit[0] != "lit":
                    return None
                return ("cmp", t[1], op, lit[1]), p + 3
            return None

        res = p_or(0)
        if res is None or res[1] != len(toks):
            return u.inv(tid, "bad_expr")
        ast = res[0]

        def ev(node, vals):
            if node[0] == "OR":
                return ev(node[1], vals) or ev(node[2], vals)
            if node[0] == "AND":
                return ev(node[1], vals) and ev(node[2], vals)
            fld, op, lit = node[1], node[2], node[3]
            if fld == "MSH-9":
                v = vals[0]
            elif fld == "PV1-2":
                v = vals[1]
            else:
                v = vals[2]
            return (v == lit) if op == "==" else (v != lit)

        matched = 0
        for vals in clean:
            if ev(ast, vals):
                matched += 1
        return {"task_id": tid, "status": "valid", "matched": matched, "total": len(clean)}

    RENDER_FNS = {
        "med-hl7v2-bar-p01-p05-billing-acct": fn_render_bar,
        "med-hl7v2-dft-p03-ft1-charge-tie": fn_render_dft,
        "med-hl7v2-elr-oru-r01-aphl-lint": fn_render_elr,
        "med-hl7v2-fhs-bhs-batch-envelope": fn_render_batch,
        "med-hl7v2-interface-routing-filter": fn_render_route,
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
