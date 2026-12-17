#!/usr/bin/env python3
"""Clean-room independent verifier for med-flow-antibody-panel-cocktail."""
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
    def fn_check_flow_panel_mix(tid, d, u):
        fields = ("n_samples", "n_fmo", "overage_pct", "antibodies", "buffer_ul_per_test")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        ns = u.int_in(d.get("n_samples"), 1, 10000)
        nf = u.int_in(d.get("n_fmo"), 0, 1000)
        ov = u.int_in(d.get("overage_pct"), 0, 100)
        buf = u.int_in(d.get("buffer_ul_per_test"), 1, 10000)
        if ns is None or nf is None or ov is None or buf is None:
            return u.inv(tid, "invalid_input")
        antibodies = d.get("antibodies")
        if not isinstance(antibodies, list) or len(antibodies) < 1 or len(antibodies) > 50:
            return u.inv(tid, "invalid_input")
        pairs = []
        names = set()
        per_test_sum = 0
        for pair in antibodies:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                return u.inv(tid, "invalid_input")
            label = u.str_id(pair[0], cap=80)
            amount = u.int_in(pair[1], 1, 1000)
            if label is None or amount is None or label in names:
                return u.inv(tid, "invalid_input")
            names.add(label)
            pairs.append((label, amount))
            per_test_sum += amount
        tubes = ((ns + nf) * (100 + ov) + 99) // 100
        scaled = {}
        for label, amount in sorted(pairs):
            scaled[label] = amount * tubes
        return {
            "task_id": tid,
            "status": "valid",
            "total_tubes": tubes,
            "antibody_totals": scaled,
            "buffer_total_ul": buf * tubes,
            "final_volume_per_tube_ul": per_test_sum + buf,
        }

    def fn_check_seq_run_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lanes" not in d and "lanes_csv" not in d:
            return u.need(tid, ["lanes"])
        hdr = ("lane", "density_k", "pf_pct", "q30_pct", "error_pct", "phix_pct")
        data = None
        if "lanes" in d:
            if not isinstance(d.get("lanes"), list):
                return u.inv(tid, "invalid_input")
            data = d.get("lanes")
        else:
            text = d.get("lanes_csv")
            if not isinstance(text, str):
                return u.inv(tid, "invalid_input")
            text = text.strip()
            parts = text.splitlines()
            first_line = parts[0].strip() if parts else ""
            joined = ",".join(hdr)
            attempts = [text]
            if first_line == joined:
                attempts.append("\n".join(parts[1:]))
            else:
                attempts.append(joined + "\n" + text)
            for attempt in attempts:
                if not attempt.strip():
                    continue
                parsed = u.parse_csv(attempt, hdr, max_rows=50)
                if parsed is not None:
                    if parsed and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == hdr:
                        parsed = parsed[1:]
                    data = parsed
                    break
        if not isinstance(data, list) or len(data) < 1 or len(data) > 50:
            return u.inv(tid, "invalid_input")
        lanes_seen = set()
        pass_all = True
        min_q30 = None
        max_err = None
        for row in data:
            if not isinstance(row, (list, tuple)) or len(row) != 6:
                return u.inv(tid, "invalid_input")
            vals = []
            bounds = ((1, 100), (100, 3000), (0, 100), (0, 100), (0, 100), (0, 100))
            for i in range(6):
                cell = row[i]
                val = u.csv_int(cell, bounds[i][0], bounds[i][1]) if isinstance(cell, str) else u.int_in(cell, bounds[i][0], bounds[i][1])
                vals.append(val)
            if any(v is None for v in vals):
                return u.inv(tid, "invalid_input")
            lane, dens, pf, q30, err, phix = vals
            if lane in lanes_seen:
                return u.inv(tid, "invalid_input")
            lanes_seen.add(lane)
            if not (800 <= dens <= 1600 and pf >= 80 and q30 >= 75 and err <= 2 and 1 <= phix <= 20):
                pass_all = False
            min_q30 = q30 if min_q30 is None or q30 < min_q30 else min_q30
            max_err = err if max_err is None or err > max_err else max_err
        return {
            "task_id": tid,
            "status": "valid",
            "lane_count": len(data),
            "all_pass": pass_all,
            "min_q30_pct": min_q30,
            "max_error_pct": max_err,
        }

    def fn_check_fcs_header_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in ("header", "tot", "par", "pnn"):
            if k not in d:
                missing.append(k)
        if "spillover" not in d and "spillover_csv" not in d:
            missing.append("spillover")
        if missing:
            return u.need(tid, missing)
        h = d.get("header")
        if not isinstance(h, str) or len(h) != 58 or h[:6] != "FCS3.1" or h[6:10] != "    ":
            return u.inv(tid, "invalid_input")
        vals = []
        for j in range(6):
            piece = h[10 + 8 * j:18 + 8 * j].strip()
            if piece == "":
                vals.append(0)
            elif all("0" <= c <= "9" for c in piece):
                vals.append(int(piece))
            else:
                return u.inv(tid, "invalid_input")
        ts, te, ds, de, a_s, a_e = vals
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
        labels = []
        used = set()
        for item in pnn:
            lab = u.str_id(item, cap=40)
            if lab is None or lab in used:
                return u.inv(tid, "invalid_input")
            used.add(lab)
            labels.append(lab)
        if "spillover" in d:
            matrix = d.get("spillover")
            if not isinstance(matrix, list) or len(matrix) != par:
                return u.inv(tid, "invalid_input")
            matrix_rows = matrix
        else:
            csv_text = d.get("spillover_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "invalid_input")
            hline = ",".join(labels)
            trimmed = csv_text.strip()
            row_lines = trimmed.splitlines()
            first_row = row_lines[0].strip() if row_lines else ""
            options = [trimmed]
            if first_row == hline:
                options.append("\n".join(row_lines[1:]))
            else:
                options.append(hline + "\n" + trimmed)
            matrix_rows = None
            for opt in options:
                if not opt.strip():
                    continue
                got = u.parse_csv(opt, tuple(labels), max_rows=50)
                if got is not None:
                    if got and isinstance(got[0], (list, tuple)) and tuple(got[0]) == tuple(labels):
                        got = got[1:]
                    matrix_rows = got
                    break
            if not isinstance(matrix_rows, list):
                return u.inv(tid, "invalid_input")
        if len(matrix_rows) != par:
            return u.inv(tid, "invalid_input")
        acc = 0
        for row in matrix_rows:
            if not isinstance(row, (list, tuple)) or len(row) != par:
                return u.inv(tid, "invalid_input")
            for cell in row:
                value = u.csv_int(cell, 0, 1000000) if isinstance(cell, str) else u.int_in(cell, 0, 1000000)
                if value is None:
                    return u.inv(tid, "invalid_input")
                acc += value
        return {
            "task_id": tid,
            "status": "valid",
            "par": par,
            "header_valid": True,
            "matrix_cells": par * par,
            "matrix_sum": acc,
            "text_start": ts,
            "data_end": de,
        }

    def fn_check_gbk_locus_len(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("locus_bp", "features", "origin") if k not in d]
        if miss:
            return u.need(tid, miss)
        bp = u.int_in(d.get("locus_bp"), 1, 1000000000)
        if bp is None:
            return u.inv(tid, "invalid_input")
        feats = d.get("features")
        if not isinstance(feats, list) or len(feats) > 1000:
            return u.inv(tid, "invalid_input")
        def is_num(s):
            return len(s) > 0 and len(s) <= 10 and all("0" <= ch <= "9" for ch in s)
        def parse_coord(text):
            s = text.strip()
            if not s:
                return None
            low = s.lower()
            if low.startswith("complement(") and s.endswith(")"):
                return parse_coord(s[11:-1])
            if low.startswith("join(") and s.endswith(")"):
                body = s[5:-1]
                pieces = []
                level = 0
                begin = 0
                for i, ch in enumerate(body):
                    if ch == "(":
                        level += 1
                    elif ch == ")":
                        level -= 1
                        if level < 0:
                            return None
                    elif ch == "," and level == 0:
                        pieces.append(body[begin:i])
                        begin = i + 1
                if level != 0:
                    return None
                pieces.append(body[begin:])
                result = []
                for piece in pieces:
                    sub = parse_coord(piece)
                    if sub is None:
                        return None
                    result.extend(sub)
                return result
            if s.count("..") == 1:
                l, r = s.split("..")
                l = l.strip()
                r = r.strip()
                if not is_num(l) or not is_num(r):
                    return None
                a = int(l)
                b = int(r)
                if b < a:
                    return None
            else:
                if ".." in s or not is_num(s):
                    return None
                a = int(s)
                b = a
            if a < 1:
                return None
            return [(a, b)]
        ivs = []
        top = 0
        for feat in feats:
            if not isinstance(feat, str) or len(feat) > 200:
                return u.inv(tid, "invalid_input")
            parsed = parse_coord(feat)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for a, b in parsed:
                if a < 1 or b > bp:
                    return u.inv(tid, "invalid_input")
                ivs.append((a, b))
                if b > top:
                    top = b
        sequence = d.get("origin")
        if not isinstance(sequence, str) or len(sequence) > 1000000:
            return u.inv(tid, "invalid_input")
        letters = "ACGTUNRYSWKMBDHVacgtunryswkmbdhv"
        n = 0
        for ch in sequence:
            if ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
                if ch not in letters:
                    return u.inv(tid, "invalid_input")
                n += 1
            elif "0" <= ch <= "9" or ch in " \t\r\n":
                pass
            else:
                return u.inv(tid, "invalid_input")
        if n != bp:
            return u.inv(tid, "invalid_input")
        return {
            "task_id": tid,
            "status": "valid",
            "locus_bp": bp,
            "origin_len": n,
            "feature_intervals": len(ivs),
            "max_feature_end": top,
            "bp_match": True,
        }

    def fn_check_assembly_n50(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("contigs", "gc_bases", "busco_complete", "busco_total", "busco_pct") if k not in d]
        if miss:
            return u.need(tid, miss)
        contigs = d.get("contigs")
        if not isinstance(contigs, list) or len(contigs) < 1 or len(contigs) > 1000:
            return u.inv(tid, "invalid_input")
        values = []
        for item in contigs:
            length = u.int_in(item, 1, 1000000000)
            if length is None:
                return u.inv(tid, "invalid_input")
            values.append(length)
        total = sum(values)
        gc = u.int_in(d.get("gc_bases"), 0, total)
        bcomp = u.int_in(d.get("busco_complete"), 0, 1000000)
        btotal = u.int_in(d.get("busco_total"), 1, 1000000)
        bpct = u.int_in(d.get("busco_pct"), 0, 100)
        if gc is None or bcomp is None or btotal is None or bpct is None or bcomp > btotal:
            return u.inv(tid, "invalid_input")
        calc_busco = u.div_he(bcomp * 100, btotal)
        if calc_busco != bpct:
            return u.inv(tid, "invalid_input")
        gc_percent = u.div_he(gc * 100, total)
        desc = sorted(values, reverse=True)
        n50 = 0
        l50 = 0
        n90 = 0
        l90 = 0
        running = 0
        for idx, length in enumerate(desc):
            running += length
            if l50 == 0 and running * 2 >= total:
                n50 = length
                l50 = idx + 1
            if l90 == 0 and running * 10 >= total * 9:
                n90 = length
                l90 = idx + 1
            if l50 and l90:
                break
        return {
            "task_id": tid,
            "status": "valid",
            "total_bp": total,
            "gc_pct": gc_percent,
            "n50": n50,
            "n90": n90,
            "l50": l50,
            "l90": l90,
            "busco_pct": calc_busco,
        }

    CHECK_FNS = {
        "med-flow-antibody-panel-cocktail": fn_check_flow_panel_mix,
        "med-flow-cell-sequencing-run-metrics": fn_check_seq_run_gate,
        "med-flow-fcs31-header-comp-lint": fn_check_fcs_header_lint,
        "med-genbank-embl-locus-bp-checksum": fn_check_gbk_locus_len,
        "med-genome-assembly-n50-l50-calc": fn_check_assembly_n50,
    }
    return CHECK_FNS


def _init_b1():
    import re

    def check_gff3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "features" not in d or d["features"] is None:
            return u.need(tid, ["features"])
        items = d["features"]
        if type(items) is not list or not items or len(items) > 50:
            return u.inv(tid, "bad_features")
        idmap = {}
        parsed = []
        for item in items:
            if type(item) is not dict:
                return u.inv(tid, "bad_row")
            ident = item.get("id")
            if not isinstance(ident, str) or len(ident) == 0 or len(ident) > 32:
                return u.inv(tid, "bad_id")
            if ident in idmap:
                return u.inv(tid, "dup_id")
            kind = item.get("type")
            if not isinstance(kind, str) or kind not in ("gene", "transcript", "exon", "CDS"):
                return u.inv(tid, "bad_type")
            a = u.int_in(item.get("start"), 1, 1000000000)
            b = u.int_in(item.get("end"), 1, 1000000000)
            if a is None or b is None or a > b:
                return u.inv(tid, "bad_span")
            strand = item.get("strand")
            if not isinstance(strand, str) or strand not in ("+", "-", "."):
                return u.inv(tid, "bad_strand")
            phase = item.get("phase")
            if kind == "CDS":
                if phase is None or u.int_in(phase, 0, 2) is None:
                    return u.inv(tid, "bad_phase")
            elif phase is not None and u.int_in(phase, 0, 2) is None:
                return u.inv(tid, "bad_phase")
            parent = item.get("parent", "")
            if parent is None:
                parent = ""
            if not isinstance(parent, str):
                return u.inv(tid, "bad_parent")
            idmap[ident] = (a, b)
            parsed.append((ident, a, b, parent))
        edges = 0
        for ident, a, b, parent in parsed:
            if parent != "":
                if parent not in idmap:
                    return u.inv(tid, "missing_parent")
                pa, pb = idmap[parent]
                if a < pa or b > pb:
                    return u.inv(tid, "parent_bounds")
                edges += 1
        parent_of = {p[0]: p[3] for p in parsed}
        for root in parent_of:
            visited = set()
            node = root
            while node != "":
                if node in visited:
                    return u.inv(tid, "cycle")
                visited.add(node)
                node = parent_of.get(node, "")
        roots = sum(1 for p in parsed if p[3] == "")
        return {"task_id": tid, "status": "valid", "features": len(parsed), "edges": edges, "roots": roots}

    def check_gudid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        jval = d.get("devices")
        cval = d.get("devices_csv")
        if jval is None and cval is None:
            return u.need(tid, ["devices"])
        cols = ("di", "brand", "version", "gmdn", "single_use", "latex_free", "mri_safety", "sterilization")
        mri_opts = ("MR_Safe", "MR_Conditional", "MR_Unsafe")
        ster_opts = ("EO", "Gamma", "Steam", "None")
        out = []
        if cval is not None and jval is None:
            if type(cval) is not str:
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(cval, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for cells in table:
                if not isinstance(cells, list) or len(cells) != 8:
                    return u.inv(tid, "bad_row")
                di = u.str_id(cells[0], cap=80)
                brand = cells[1]
                ver = u.csv_int(cells[2], 0, 1000000)
                gmdn = cells[3]
                su = u.csv_bool(cells[4])
                lf = u.csv_bool(cells[5])
                mri = cells[6]
                ster = cells[7]
                if di is None or not isinstance(brand, str) or len(brand) == 0 or len(brand) > 120 or ver is None:
                    return u.inv(tid, "bad_row")
                if not isinstance(gmdn, str) or len(gmdn) == 0 or len(gmdn) > 120 or su is None or lf is None:
                    return u.inv(tid, "bad_row")
                if mri not in mri_opts or ster not in ster_opts:
                    return u.inv(tid, "bad_enum")
                out.append({"di": di, "brand": brand, "version": ver, "gmdn": gmdn, "single_use": su, "latex_free": lf, "mri_safety": mri, "sterilization": ster})
        else:
            if not isinstance(jval, list) or len(jval) == 0 or len(jval) > 50:
                return u.inv(tid, "bad_devices")
            for row in jval:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                di = u.str_id(row.get("di"), cap=80)
                brand = row.get("brand")
                ver = u.int_in(row.get("version"), 0, 1000000)
                gmdn = row.get("gmdn")
                su = row.get("single_use")
                lf = row.get("latex_free")
                mri = row.get("mri_safety")
                ster = row.get("sterilization")
                if di is None or not isinstance(brand, str) or len(brand) == 0 or len(brand) > 120 or ver is None:
                    return u.inv(tid, "bad_row")
                if not isinstance(gmdn, str) or len(gmdn) == 0 or len(gmdn) > 120:
                    return u.inv(tid, "bad_row")
                if type(su) is not bool or type(lf) is not bool:
                    return u.inv(tid, "bad_bool")
                if not isinstance(mri, str) or mri not in mri_opts or not isinstance(ster, str) or ster not in ster_opts:
                    return u.inv(tid, "bad_enum")
                out.append({"di": di, "brand": brand, "version": ver, "gmdn": gmdn, "single_use": su, "latex_free": lf, "mri_safety": mri, "sterilization": ster})
        if not out:
            return u.inv(tid, "bad_row")
        ids = set()
        for rec in out:
            if rec["di"] in ids:
                return u.inv(tid, "dup_di")
            ids.add(rec["di"])
        return {"task_id": tid, "status": "valid", "count": len(out), "records": out}

    def check_hedis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("mappings") is None:
            return u.need(tid, ["mappings"])
        rows = d.get("mappings")
        if type(rows) is not list or len(rows) == 0 or len(rows) > 100:
            return u.inv(tid, "bad_mappings")
        allowed = ("ICD10CM", "CPT", "HCPCS", "LOINC", "CVX", "SNOMED", "NDC")
        legacy = ("ICD9CM", "ICD9", "ICD-9-CM", "ICD-9")
        sysset = set()
        vsset = set()
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            vs = row.get("valueset")
            sy = row.get("system")
            code = row.get("code")
            if not isinstance(vs, str) or len(vs) == 0 or len(vs) > 80:
                return u.inv(tid, "bad_row")
            if not isinstance(code, str) or len(code) == 0 or len(code) > 80:
                return u.inv(tid, "bad_row")
            if not isinstance(sy, str) or len(sy) == 0:
                return u.inv(tid, "bad_system")
            if sy in legacy:
                return u.inv(tid, "icd9_leak")
            if sy not in allowed:
                return u.inv(tid, "bad_system")
            sysset.add(sy)
            vsset.add(vs)
        return {"task_id": tid, "status": "valid", "count": len(rows), "systems": sorted(sysset), "valuesets": sorted(vsset)}

    def check_hgnc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("genes") is None:
            return u.need(tid, ["genes"])
        genes = d.get("genes")
        if type(genes) is not list or len(genes) == 0 or len(genes) > 100:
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
        recs = []
        artifacts = 0
        for item in genes:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 40:
                return u.inv(tid, "bad_symbol")
            token = item.strip().upper()
            if token in approved:
                symbol = token
                origin = "approved"
            elif token in aliases:
                symbol = aliases[token]
                origin = "alias"
            elif token in excel:
                symbol = excel[token]
                origin = "excel_date"
                artifacts += 1
            else:
                return u.inv(tid, "unknown_symbol")
            recs.append({"input": item, "symbol": symbol, "hgnc_id": approved[symbol], "source": origin})
        return {"task_id": tid, "status": "valid", "count": len(recs), "excel_artifacts": artifacts, "records": recs}

    def check_hgvs(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("variants") is None:
            return u.need(tid, ["variants"])
        vs = d.get("variants")
        if type(vs) is not list or len(vs) == 0 or len(vs) > 50:
            return u.inv(tid, "bad_variants")
        acc_re = re.compile(r"^(NM|NR|NC|NG|NT|NW|XM|XR|NP|YP)_([0-9]{6,9})\.([0-9]+)$")
        bare_acc_re = re.compile(r"^(NM|NR|NC|NG|NT|NW|XM|XR|NP|YP)_[0-9]+$")
        coord_re = re.compile(r"^(c|g|n|m)\.([0-9]+)(?:_([0-9]+))?([ACGTN]>[ACGTN]|del|dup|ins[ACGTN]+|delins[ACGTN]+|=)$")
        prot_re = re.compile(r"^p\.\(?([A-Z][a-z]{2})([0-9]+)([A-Z][a-z]{2}|\*|=|del|dup|fs(?:Ter[0-9]+)?)\)?$")
        out = []
        for entry in vs:
            if not isinstance(entry, str) or len(entry) == 0 or len(entry) > 120:
                return u.inv(tid, "bad_syntax")
            accession = ""
            core = entry
            if ":" in entry:
                pieces = entry.split(":")
                if len(pieces) != 2:
                    return u.inv(tid, "bad_syntax")
                ap, core = pieces
                if "." not in ap:
                    if bare_acc_re.match(ap):
                        return u.inv(tid, "missing_version")
                    return u.inv(tid, "bad_accession")
                if not acc_re.match(ap):
                    return u.inv(tid, "bad_accession")
                accession = ap
            if core.startswith("p."):
                mm = prot_re.match(core)
                if not mm:
                    return u.inv(tid, "bad_syntax")
                pos = int(mm.group(2))
                out.append({"accession": accession, "kind": "p", "start": pos, "end": pos, "op": "protein"})
            else:
                mm = coord_re.match(core)
                if not mm:
                    if re.match(r"^(c|g|n|m)\.", core):
                        return u.inv(tid, "bad_op")
                    return u.inv(tid, "bad_syntax")
                k = mm.group(1)
                lo = int(mm.group(2))
                hi = int(mm.group(3)) if mm.group(3) is not None else lo
                tok = mm.group(4)
                if lo < 1 or hi < 1 or lo > hi:
                    return u.inv(tid, "order")
                if ">" in tok:
                    oper = "sub"
                elif tok == "del":
                    oper = "del"
                elif tok == "dup":
                    oper = "dup"
                elif tok.startswith("ins"):
                    oper = "ins"
                elif tok.startswith("delins"):
                    oper = "delins"
                else:
                    oper = "eq"
                out.append({"accession": accession, "kind": k, "start": lo, "end": hi, "op": oper})
        return {"task_id": tid, "status": "valid", "count": len(out), "variants": out}

    CHECK_FNS = {
        "med-gff3-gtf2-attribute-dag-lint": check_gff3,
        "med-gudid-device-xml-csv-normalize": check_gudid,
        "med-hedis-my-valueset-code-coverage": check_hedis,
        "med-hgnc-gene-symbol-alias-norm": check_hgnc,
        "med-hgvs-variant-nomenclature-lint": check_hgvs,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_oid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in ["oids", "uuids"]:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        o = d.get("oids")
        q = d.get("uuids")
        if not isinstance(o, list) or not isinstance(q, list):
            return u.inv(tid, "invalid_input")
        if len(o) == 0 and len(q) == 0:
            return u.need(tid, ["oids", "uuids"])
        for item in o:
            if not isinstance(item, str):
                return u.inv(tid, "invalid_input")
            txt = item.strip()
            if len(txt) == 0 or len(txt) > 128:
                return u.inv(tid, "invalid_input")
            arcs = txt.split(".")
            if len(arcs) < 2:
                return u.inv(tid, "invalid_input")
            for arc in arcs:
                if len(arc) == 0 or len(arc) > 9:
                    return u.inv(tid, "invalid_input")
                if len(arc) > 1 and arc[0] == "0":
                    return u.inv(tid, "invalid_input")
                for c in arc:
                    if c < "0" or c > "9":
                        return u.inv(tid, "invalid_input")
            first = int(arcs[0])
            second = int(arcs[1])
            if first not in (0, 1, 2):
                return u.inv(tid, "invalid_input")
            if first in (0, 1) and second > 39:
                return u.inv(tid, "invalid_input")
        allowed = "0123456789abcdefABCDEF"
        for item in q:
            if not isinstance(item, str):
                return u.inv(tid, "invalid_input")
            txt = item.strip()
            if len(txt) != 45 or not txt.startswith("urn:uuid:"):
                return u.inv(tid, "invalid_input")
            body = txt[9:]
            if len(body) != 36:
                return u.inv(tid, "invalid_input")
            if body[8] != "-" or body[13] != "-" or body[18] != "-" or body[23] != "-":
                return u.inv(tid, "invalid_input")
            for idx in range(36):
                if idx in (8, 13, 18, 23):
                    continue
                if body[idx] not in allowed:
                    return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "oid_count": len(o), "uuid_count": len(q)}

    def fn_check_access(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        required = ("mrn", "start_date", "end_date", "audit_events")
        missing = [k for k in required if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        patient = u.str_id(d.get("mrn"), 80)
        if patient is None:
            return u.inv(tid, "invalid_input")
        lo = u.parse_date(d.get("start_date"))
        hi = u.parse_date(d.get("end_date"))
        if lo is None or hi is None or hi < lo:
            return u.inv(tid, "invalid_input")
        events = d.get("audit_events")
        if not isinstance(events, list):
            return u.inv(tid, "invalid_input")
        collected = []
        for ev in events:
            if not isinstance(ev, dict):
                return u.inv(tid, "invalid_input")
            keys = ("date", "mrn", "user", "org", "role")
            bad = False
            for k in keys:
                if k not in ev or ev.get(k) is None:
                    bad = True
                    break
            if bad:
                return u.inv(tid, "invalid_input")
            when = u.parse_date(ev.get("date"))
            who_mrn = u.str_id(ev.get("mrn"), 80)
            who_user = u.str_id(ev.get("user"), 80)
            who_org = u.str_id(ev.get("org"), 80)
            who_role = u.str_id(ev.get("role"), 80)
            if when is None or who_mrn is None or who_user is None or who_org is None or who_role is None:
                return u.inv(tid, "invalid_input")
            if who_mrn == patient and lo <= when <= hi:
                collected.append((when, who_user, who_org, who_role))
        collected.sort(reverse=True)
        formatted = []
        for when, who_user, who_org, who_role in collected:
            formatted.append({"date": when.isoformat(), "user": who_user, "org": who_org, "role": who_role})
        return {"task_id": tid, "status": "valid", "mrn": patient, "entries": formatted, "count": len(formatted)}

    def fn_check_consent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [k for k in ("consent_log", "feed_batch") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        log = d.get("consent_log")
        batch = d.get("feed_batch")
        if not isinstance(log, list) or not isinstance(batch, list):
            return u.inv(tid, "invalid_input")
        state = {}
        for row in log:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            for k in ("mrn", "date", "opt_out"):
                if k not in row or row.get(k) is None:
                    return u.inv(tid, "invalid_input")
            who = u.str_id(row.get("mrn"), 80)
            day = u.parse_date(row.get("date"))
            flag = row.get("opt_out")
            if who is None or day is None or not isinstance(flag, bool):
                return u.inv(tid, "invalid_input")
            if who not in state:
                state[who] = (day, flag)
            else:
                prev_day, prev_flag = state[who]
                if day > prev_day or (day == prev_day and flag and not prev_flag):
                    state[who] = (day, flag)
        out = set()
        for who in state:
            if state[who][1]:
                out.add(who)
        kept = []
        blocked_set = set()
        for row in batch:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            for k in ("mrn", "feed"):
                if k not in row or row.get(k) is None:
                    return u.inv(tid, "invalid_input")
            who = u.str_id(row.get("mrn"), 80)
            chan = u.str_id(row.get("feed"), 80)
            if who is None or chan is None:
                return u.inv(tid, "invalid_input")
            if who in out:
                blocked_set.add(who)
            else:
                kept.append((who, chan))
        kept.sort()
        allowed = [{"mrn": x[0], "feed": x[1]} for x in kept]
        blocked_mrns = sorted(blocked_set)
        return {"task_id": tid, "status": "valid", "allowed": allowed, "blocked_mrns": blocked_mrns, "allowed_count": len(allowed), "blocked_count": len(blocked_mrns)}

    def fn_check_zip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "zip5_codes" not in d or d.get("zip5_codes") is None:
            return u.need(tid, ["zip5_codes"])
        codes = d.get("zip5_codes")
        if not isinstance(codes, list):
            return u.inv(tid, "invalid_input")
        low = {"036", "059", "063", "102", "203", "556", "692", "790", "821", "823", "830", "831", "878", "879", "884", "890", "893"}
        mapped = []
        for code in codes:
            if not isinstance(code, str) or len(code) != 5:
                return u.inv(tid, "invalid_input")
            for ch in code:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            prefix = code[0:3]
            mapped.append({"zip5": code, "zip3": "000" if prefix in low else prefix})
        return {"task_id": tid, "status": "valid", "mapped": mapped, "count": len(mapped)}

    def fn_check_age(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        raw = d.get("patients_csv")
        pts = d.get("patients")
        if raw is None and pts is None:
            return u.need(tid, ["patients_csv"])
        result = []
        top_count = 0
        null_count = 0
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(raw, ("mrn", "age", "birth_year"), max_rows=50)
            if table is None or not isinstance(table, list):
                return u.inv(tid, "invalid_input")
            if table and isinstance(table[0], (list, tuple)) and len(table[0]) >= 3:
                hdr = table[0]
                if isinstance(hdr[0], str) and isinstance(hdr[1], str) and isinstance(hdr[2], str):
                    if hdr[0].strip() == "mrn" and hdr[1].strip() == "age" and hdr[2].strip() == "birth_year":
                        table = table[1:]
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) < 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(line[0], str) or not isinstance(line[1], str) or not isinstance(line[2], str):
                    return u.inv(tid, "invalid_input")
                ident = u.str_id(line[0], 80)
                if ident is None:
                    return u.inv(tid, "invalid_input")
                age_txt = line[1].strip()
                if age_txt == "90+":
                    age_value = "90+"
                    old = True
                else:
                    age_num = u.csv_int(age_txt, 0, 130)
                    if age_num is None:
                        return u.inv(tid, "invalid_input")
                    old = age_num >= 90
                    age_value = "90+" if old else age_num
                year_txt = line[2].strip()
                if year_txt == "":
                    year_value = None
                else:
                    year_value = u.csv_int(year_txt, 1850, 2026)
                    if year_value is None:
                        return u.inv(tid, "invalid_input")
                if old:
                    top_count += 1
                    if year_value is not None:
                        null_count += 1
                    out_year = None
                else:
                    out_year = year_value
                result.append({"mrn": ident, "age": age_value, "birth_year": out_year})
        else:
            if not isinstance(pts, list):
                return u.inv(tid, "invalid_input")
            for item in pts:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                for k in ("mrn", "age", "birth_year"):
                    if k not in item:
                        return u.inv(tid, "invalid_input")
                ident = u.str_id(item.get("mrn"), 80)
                if ident is None:
                    return u.inv(tid, "invalid_input")
                age_in = item.get("age")
                if isinstance(age_in, str) and age_in.strip() == "90+":
                    age_value = "90+"
                    old = True
                elif isinstance(age_in, int) and not isinstance(age_in, bool):
                    age_num = u.int_in(age_in, 0, 130)
                    if age_num is None:
                        return u.inv(tid, "invalid_input")
                    old = age_num >= 90
                    age_value = "90+" if old else age_num
                else:
                    return u.inv(tid, "invalid_input")
                year_in = item.get("birth_year")
                if year_in is None:
                    year_value = None
                elif isinstance(year_in, int) and not isinstance(year_in, bool):
                    year_value = u.int_in(year_in, 1850, 2026)
                    if year_value is None:
                        return u.inv(tid, "invalid_input")
                elif isinstance(year_in, str):
                    txt = year_in.strip()
                    if txt == "":
                        year_value = None
                    else:
                        year_value = u.csv_int(txt, 1850, 2026)
                        if year_value is None:
                            return u.inv(tid, "invalid_input")
                else:
                    return u.inv(tid, "invalid_input")
                if old:
                    top_count += 1
                    if year_value is not None:
                        null_count += 1
                    out_year = None
                else:
                    out_year = year_value
                result.append({"mrn": ident, "age": age_value, "birth_year": out_year})
        return {"task_id": tid, "status": "valid", "rows": result, "topcoded_count": top_count, "birth_year_suppressed_count": null_count}

    CHECK_FNS = {
        "med-hhs-oid-urn-registry-validator": fn_check_oid,
        "med-hie-break-glass-patient-notify": fn_check_access,
        "med-hie-consent-opt-in-out-sync": fn_check_consent,
        "med-hipaa-3digit-zip-20k-suppress": fn_check_zip,
        "med-hipaa-age-over-89-topcode-audit": fn_check_age,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_bar(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or mt != "BAR^P01" and mt != "BAR^P05":
            return u.inv(tid, "bad_msh")
        if not u.str_id(d.get("gt1"), 80):
            return u.inv(tid, "bad_gt1")
        a = d.get("in1")
        b = d.get("in1p")
        if not isinstance(a, list) or not isinstance(b, list) or type(a) is not list or type(b) is not list:
            return u.inv(tid, "bad_in1")
        if len(a) < 1 or len(a) > 50 or len(a) != len(b):
            return u.inv(tid, "bad_in1")
        used = set()
        for j in range(len(a)):
            if type(a[j]) is not int or a[j] - 1 != j:
                return u.inv(tid, "bad_in1")
            q = u.str_id(b[j], 60)
            if q is None or q in used:
                return u.inv(tid, "bad_in1")
            used.add(q)
        dg = d.get("dg1")
        if type(dg) is not list or len(dg) < 1 or len(dg) > 100:
            return u.inv(tid, "bad_dg1")
        for j in range(len(dg)):
            if type(dg[j]) is not int or dg[j] - 1 != j:
                return u.inv(tid, "bad_dg1")
        pr = d.get("pr1")
        if type(pr) is not list or len(pr) < 1 or len(pr) > 100:
            return u.inv(tid, "bad_pr1")
        for s in pr:
            if type(s) is not str or len(s) != 19 or s[10] != "T":
                return u.inv(tid, "bad_pr1")
            if s[13] != ":" or s[16] != ":" or u.parse_date(s[:10]) is None:
                return u.inv(tid, "bad_pr1")
            for k in (11, 14, 17):
                ch = s[k:k + 2]
                if len(ch) != 2 or not all("0" <= c <= "9" for c in ch):
                    return u.inv(tid, "bad_pr1")
            if int(s[11:13]) > 23 or int(s[14:16]) > 59 or int(s[17:19]) > 59:
                return u.inv(tid, "bad_pr1")
        return {"task_id": tid, "status": "valid", "ins": len(a), "dg1": len(dg), "pr1": len(pr)}

    def fn_check_dft(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or not (mt == "DFT^P03"):
            return u.inv(tid, "bad_msh")
        if not u.parse_date(d.get("txd")):
            return u.inv(tid, "bad_date")
        ty = d.get("txt")
        if not (type(ty) is str and (ty == "CG" or ty == "CD")):
            return u.inv(tid, "bad_type")
        code = u.str_id(d.get("code"), 20)
        if code is None:
            return u.inv(tid, "bad_code")
        for ch in code:
            if not ch.isascii() or not ch.isalnum():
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
        if ext != qty * unit:
            return u.inv(tid, "tie_fail")
        npis = (d.get("n20"), d.get("n21"))
        for npi in npis:
            if not (type(npi) is str and len(npi) == 10):
                return u.inv(tid, "bad_npi")
            for ch in npi:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_npi")
        return {"task_id": tid, "status": "valid", "qty": qty, "ext": ext, "npis": 2}

    def fn_check_elr(tid, d, u):
        mt = d.get("mt")
        if type(mt) is not str or not (mt == "ORU^R01"):
            return u.inv(tid, "bad_msh")
        ver = d.get("ver")
        if type(ver) is not str or not (ver == "2.5.1"):
            return u.inv(tid, "bad_ver")
        oid = d.get("oid")
        if type(oid) is not str or not (oid == "2.16.840.1.113883.9.11"):
            return u.inv(tid, "bad_oid")
        sys_ = d.get("spm_sys")
        if not (type(sys_) is str and (sys_ == "LN" or sys_ == "SCT")):
            return u.inv(tid, "bad_spm")
        scd = u.str_id(d.get("spm_cd"), 40)
        if scd is None:
            return u.inv(tid, "bad_spm")
        digits = all("0" <= c <= "9" for c in scd)
        if sys_ == "SCT":
            if not digits or len(scd) > 18:
                return u.inv(tid, "bad_spm")
        else:
            bits = scd.split("-")
            if len(bits) != 2 or not (1 <= len(bits[0]) <= 10) or len(bits[1]) != 1:
                return u.inv(tid, "bad_spm")
            if not all("0" <= c <= "9" for c in bits[0]) or not ("0" <= bits[1] <= "9"):
                return u.inv(tid, "bad_spm")
        o3 = u.str_id(d.get("obx3"), 20)
        if o3 is None:
            return u.inv(tid, "bad_obx3")
        bits = o3.split("-")
        if len(bits) != 2 or not (1 <= len(bits[0]) <= 10) or len(bits[1]) != 1:
            return u.inv(tid, "bad_obx3")
        if not all("0" <= c <= "9" for c in bits[0]) or not ("0" <= bits[1] <= "9"):
            return u.inv(tid, "bad_obx3")
        k5 = d.get("obx5k")
        if not (type(k5) is str and (k5 == "NM" or k5 == "CE")):
            return u.inv(tid, "bad_obx5k")
        v5 = u.str_id(d.get("obx5v"), 120)
        if v5 is None:
            return u.inv(tid, "bad_obx5v")
        if k5 == "NM":
            if len(v5) > 18 or not all("0" <= c <= "9" for c in v5):
                return u.inv(tid, "bad_obx5v")
        else:
            bits = v5.split("^")
            if len(bits) < 2 or not bits[0]:
                return u.inv(tid, "bad_obx5v")
        clia = u.str_id(d.get("clia"), 10)
        if clia is None or len(clia) != 10:
            return u.inv(tid, "bad_clia")
        dcnt = 0
        for c in clia:
            if not c.isascii() or not c.isalnum():
                return u.inv(tid, "bad_clia")
            if "0" <= c <= "9":
                dcnt += 1
        if dcnt < 6:
            return u.inv(tid, "bad_clia")
        return {"task_id": tid, "status": "valid", "spm_ok": True, "obx_ok": True, "clia_ok": True}

    def fn_check_batch(tid, d, u):
        segs = d.get("segs")
        if type(segs) is not list or len(segs) < 2 or len(segs) > 500:
            return u.inv(tid, "bad_segs")
        if type(segs[0]) is not str or segs[0] != "FHS":
            return u.inv(tid, "bad_env")
        idx = 1
        bcnt = 0
        mcnt = 0
        stop = len(segs) - 1
        while idx < stop:
            cur = segs[idx]
            if type(cur) is not str or len(cur) > 64:
                return u.inv(tid, "bad_seg")
            if cur != "BHS":
                return u.inv(tid, "bad_env")
            idx += 1
            inner = 0
            while idx < stop and segs[idx] == "MSH":
                inner += 1
                idx += 1
            if inner == 0:
                return u.inv(tid, "bad_batch")
            if idx >= stop:
                return u.inv(tid, "bad_env")
            tok = segs[idx]
            if type(tok) is not str or len(tok) > 16 or not tok.startswith("BTS:"):
                return u.inv(tid, "bad_bts")
            num = tok[4:]
            if not num or len(num) > 6:
                return u.inv(tid, "bad_bts")
            if not all("0" <= c <= "9" for c in num):
                return u.inv(tid, "bad_bts")
            if int(num) != inner:
                return u.inv(tid, "bad_bts")
            bcnt += 1
            mcnt += inner
            idx += 1
        if bcnt == 0:
            return u.inv(tid, "bad_batch")
        tok = segs[-1]
        if type(tok) is not str or len(tok) > 16 or not tok.startswith("FTS:"):
            return u.inv(tid, "bad_fts")
        num = tok[4:]
        if not num or len(num) > 6 or not all("0" <= c <= "9" for c in num):
            return u.inv(tid, "bad_fts")
        if int(num) != bcnt:
            return u.inv(tid, "bad_fts")
        return {"task_id": tid, "status": "valid", "batches": bcnt, "msgs": mcnt}

    def fn_check_route(tid, d, u):
        expr = u.str_id(d.get("expr"), 300)
        if expr is None:
            return u.inv(tid, "bad_expr")
        msgs = d.get("msgs")
        if type(msgs) is not list or len(msgs) < 1 or len(msgs) > 100:
            return u.inv(tid, "bad_msg")
        rows = []
        for m in msgs:
            if type(m) is not list or len(m) != 3:
                return u.inv(tid, "bad_msg")
            row = [None, None, None]
            for j in range(3):
                row[j] = u.str_id(m[j], 80)
                if row[j] is None:
                    return u.inv(tid, "bad_msg")
            rows.append(row)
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
                if len(lit) > 80:
                    return u.inv(tid, "bad_expr")
                for ch in lit:
                    if ord(ch) < 32 or ord(ch) == 127:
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
        if len(toks) == 0 or len(toks) > 120:
            return u.inv(tid, "bad_expr")

        def parse_or(k):
            r = parse_and(k)
            if r is None:
                return None
            nd, k = r
            while k < len(toks) and toks[k] == "OR":
                r2 = parse_and(k + 1)
                if r2 is None:
                    return None
                nd = ("OR", nd, r2[0])
                k = r2[1]
            return nd, k

        def parse_and(k):
            r = parse_atom(k)
            if r is None:
                return None
            nd, k = r
            while k < len(toks) and toks[k] == "AND":
                r2 = parse_atom(k + 1)
                if r2 is None:
                    return None
                nd = ("AND", nd, r2[0])
                k = r2[1]
            return nd, k

        def parse_atom(k):
            if k >= len(toks):
                return None
            t = toks[k]
            if t == "(":
                r = parse_or(k + 1)
                if r is None:
                    return None
                nd, k = r
                if k >= len(toks) or toks[k] != ")":
                    return None
                return nd, k + 1
            if type(t) is tuple and len(t) == 2 and t[0] == "fld":
                if k + 2 >= len(toks):
                    return None
                op = toks[k + 1]
                lit = toks[k + 2]
                if not (type(op) is str and (op == "==" or op == "!=")):
                    return None
                if not (type(lit) is tuple and len(lit) == 2 and lit[0] == "lit"):
                    return None
                return ("cmp", t[1], op, lit[1]), k + 3
            return None

        parsed = parse_or(0)
        if parsed is None or parsed[1] != len(toks):
            return u.inv(tid, "bad_expr")
        tree = parsed[0]

        def run(node, row):
            tag = node[0]
            if tag == "OR":
                return run(node[1], row) or run(node[2], row)
            if tag == "AND":
                return run(node[1], row) and run(node[2], row)
            fld = node[1]
            op = node[2]
            lit = node[3]
            if fld == "MSH-9":
                v = row[0]
            elif fld == "PV1-2":
                v = row[1]
            else:
                v = row[2]
            if op == "==":
                return v == lit
            return v != lit

        matched = 0
        for row in rows:
            if run(tree, row):
                matched += 1
        return {"task_id": tid, "status": "valid", "matched": matched, "total": len(rows)}

    CHECK_FNS = {
        "med-hl7v2-bar-p01-p05-billing-acct": fn_check_bar,
        "med-hl7v2-dft-p03-ft1-charge-tie": fn_check_dft,
        "med-hl7v2-elr-oru-r01-aphl-lint": fn_check_elr,
        "med-hl7v2-fhs-bhs-batch-envelope": fn_check_batch,
        "med-hl7v2-interface-routing-filter": fn_check_route,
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
