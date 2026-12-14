#!/usr/bin/env python3
"""Deterministic renderer for leg-api-openapi-auth-coverage.

Pure function of --input ONLY. A <=3B student model copies one legal, privacy or
compliance audit brief into one flat two-key JSON card. This script owns every rule:
it parses the tolerated key/value lines, runs one of twenty dedicated solvers, and
prints one compact canonical JSON report with status, score, findings, metrics,
copied inputs and task-specific results.
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TASK_IDS = (
    "leg-api-openapi-auth-coverage",
    "leg-api-patent-doc-access-log",
    "leg-app-privacy-xcprivacy-sync",
    "leg-appellate-record-index-qa",
    "leg-archive-wiping-audit-cert",
    "leg-assignment-coc-matrix",
    "leg-audio-depo-watermark-hash",
    "leg-audio-transcript-pii-align",
    "leg-audit-comm-anon-vault-qa",
    "leg-audit-rights-clause-check",
    "leg-autorenewal-notice-calc",
    "leg-aws-cross-account-trust",
    "leg-backup-immutability-clause",
    "leg-backup-ttl-redel-queue",
    "leg-ballot-petition-sig-audit",
    "leg-ballot-summary-readability",
    "leg-bankruptcy-bar-pref-calc",
    "leg-bankruptcy-means-test-122a",
    "leg-bates-multivol-gap-audit",
    "leg-bayhdole-iedison-clock-qa",
)

PENALTY = {"CRITICAL": 40, "HIGH": 20, "MEDIUM": 10, "LOW": 5}
CENT = Decimal("0.01")
ONE = Decimal("1")
HEX_RE = re.compile(r"[0-9a-fA-F]+")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class SolveError(Exception):
    """A card or brief that cannot be rendered; the message is a rule-only FIX line."""


def _require(condition, message):
    if not condition:
        raise SolveError("FIX: " + message)


def _need(head, key):
    value = head.get(key, "")
    if not value:
        raise SolveError("FIX: the card is missing a required brief field.")
    return value


def _int(text):
    text = str(text).strip()
    if not re.fullmatch(r"[+-]?\d+", text):
        return None
    return int(text)


def _dec(text):
    text = str(text).strip().replace(",", "")
    if not text:
        raise SolveError("FIX: every amount must contain a number.")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise SolveError("FIX: every amount must contain a number.") from exc
    if not value.is_finite():
        raise SolveError("FIX: every amount must be finite.")
    return value


def _int_fact(f, key, minimum=0):
    raw = f.get(key)
    if raw is None:
        raise SolveError("FIX: the facts line is missing a required key.")
    value = _int(raw)
    if value is None or value < minimum:
        raise SolveError("FIX: a fact must be a whole number at or above its minimum.")
    return value


def _fact(f, key):
    raw = f.get(key)
    if raw is None:
        raise SolveError("FIX: the facts line is missing a required key.")
    return raw


def _flag(text):
    return str(text).strip().casefold() == "true"


def _money(value):
    quantized = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if quantized == 0:
        return "0.00"
    return f"{quantized:.2f}"


def _cents(value):
    return int((value * 100).quantize(ONE, rounding=ROUND_HALF_UP))


def _pct_x10(numerator, denominator):
    if denominator <= 0:
        return 1000
    return int((Decimal(numerator) * 1000 / Decimal(denominator)).quantize(ONE, rounding=ROUND_HALF_UP))


def _kv(text):
    out = {}
    for part in str(text).split("|"):
        key, sep, value = part.partition("=")
        key = key.strip().casefold()
        if not sep or not key:
            raise SolveError("FIX: facts must be pipe separated key=value pairs.")
        out[key] = value.strip()
    return out


def _rows(recs, key="items"):
    return [part for row in recs.get(key, []) for part in row.split(";") if part.strip()]


def _fields(row, count):
    parts = [part.strip() for part in row.split("|")]
    if len(parts) != count:
        raise SolveError("FIX: every record line must carry the declared number of fields.")
    return parts


def _plus(text):
    return [part for part in str(text).split("+") if part]


def _date(text):
    text = str(text).strip()
    if not ISO_RE.fullmatch(text):
        raise SolveError("FIX: every date must be written as YYYY-MM-DD.")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise SolveError("FIX: every date must be a real calendar date.") from exc


def _add_months(day, months):
    index = day.month - 1 + months
    year = day.year + index // 12
    month = index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _add_years(day, years):
    return _add_months(day, years * 12)


def _sub_business_days(day, count):
    cur = day
    left = count
    while left > 0:
        cur -= timedelta(days=1)
        if cur.weekday() < 5:
            left -= 1
    return cur


def _finding(code, severity, subject):
    return {"code": code, "severity": severity, "subject": subject}


def _finish(task_id, entity, as_of, records, findings, metrics, inputs, result=None):
    penalty = sum(PENALTY[item["severity"]] for item in findings)
    score = 100 - penalty
    if score < 0:
        score = 0
    if any(item["severity"] in {"CRITICAL", "HIGH"} for item in findings):
        status = "FAIL"
    elif findings:
        status = "WARN"
    else:
        status = "PASS"
    return {
        "task_id": task_id,
        "entity": entity,
        "as_of": as_of,
        "records": records,
        "status": status,
        "score": score,
        "findings": findings,
        "metrics": metrics,
        "inputs": inputs,
        "result": result or {},
    }


def _solve_api(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    paths = _int_fact(f, "paths")
    public = _int_fact(f, "public")
    secured = _int_fact(f, "secured")
    pii_get = _int_fact(f, "pii_get")
    r401 = _int_fact(f, "r401")
    r403 = _int_fact(f, "r403")
    _require(public <= paths and secured <= paths - public, "public plus secured paths must not exceed total paths.")
    protected = paths - public
    unsecured = protected - secured
    findings = []
    if unsecured:
        findings.append(_finding("api_unauthenticated_path", "HIGH", entity))
    if pii_get:
        findings.append(_finding("api_pii_query_get", "HIGH", entity))
    if r401 < protected:
        findings.append(_finding("api_missing_401", "MEDIUM", entity))
    if r403 < protected:
        findings.append(_finding("api_missing_403", "MEDIUM", entity))
    metrics = {
        "paths": paths,
        "public": public,
        "protected": protected,
        "secured": secured,
        "unsecured": unsecured,
        "pii_get": pii_get,
        "response_401": r401,
        "response_403": r403,
        "coverage_x10": _pct_x10(secured, protected),
    }
    inputs = {"paths": f["paths"], "public": f["public"], "secured": f["secured"],
              "pii_get": f["pii_get"], "r401": f["r401"], "r403": f["r403"]}
    return _finish("leg-api-openapi-auth-coverage", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_patent_log(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    threshold = _int_fact(f, "bulk_threshold")
    off_start = _int_fact(f, "off_start")
    off_end = _int_fact(f, "off_end")
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one access record.")
    findings = []
    bulk = 0
    off_hours = 0
    flagged = 0
    exported = 0
    for row in rows:
        user, role, hour_text, files_text = _fields(row, 4)
        hour = _int(hour_text)
        files = _int(files_text)
        _require(hour is not None and 0 <= hour <= 23, "every access hour must be a whole number from 0 to 23.")
        _require(files is not None and files >= 0, "every exported file count must be a nonnegative whole number.")
        exported += files
        if role == "ip_counsel":
            continue
        hit = 0
        if files > threshold:
            bulk += 1
            hit = 1
            findings.append(_finding("ipms_bulk_export", "HIGH", user))
        if hour < off_start or hour >= off_end:
            off_hours += 1
            hit = 1
            findings.append(_finding("ipms_off_hours_export", "MEDIUM", user))
        if hit:
            flagged += 1
    metrics = {"users": len(rows), "bulk": bulk, "off_hours": off_hours,
               "flagged": flagged, "exported_files": exported}
    inputs = {"bulk_threshold": f["bulk_threshold"], "off_start": f["off_start"], "off_end": f["off_end"]}
    return _finish("leg-api-patent-doc-access-log", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _solve_privacy(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    apple = set(_plus(_fact(f, "apple")))
    android = set(_plus(_fact(f, "android")))
    apple_tracking = _flag(_fact(f, "apple_tracking"))
    android_tracking = _flag(_fact(f, "android_tracking"))
    missing = sorted(apple - android)
    extra = sorted(android - apple)
    matched = len(apple & android)
    union = len(apple | android)
    findings = []
    for kind in missing:
        findings.append(_finding("privacy_missing_android", "HIGH", kind))
    for kind in extra:
        findings.append(_finding("privacy_extra_android", "MEDIUM", kind))
    if apple_tracking != android_tracking:
        findings.append(_finding("privacy_tracking_mismatch", "HIGH", entity))
    metrics = {"apple_types": len(apple), "android_types": len(android), "matched": matched,
               "missing": len(missing), "extra": len(extra), "parity_x10": _pct_x10(matched, union)}
    inputs = {"apple": f["apple"], "android": f["android"],
              "apple_tracking": f["apple_tracking"], "android_tracking": f["android_tracking"]}
    return _finish("leg-app-privacy-xcprivacy-sync", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_appellate(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    docket = _int_fact(f, "docket_entries")
    index = _int_fact(f, "index_entries")
    pages_total = _int_fact(f, "pages_total")
    pages_indexed = _int_fact(f, "pages_indexed")
    orders_required = _int_fact(f, "orders_required")
    orders_indexed = _int_fact(f, "orders_indexed")
    omitted = _int_fact(f, "exhibits_omitted")
    _require(index <= docket and pages_indexed <= pages_total, "the index cannot exceed the docket or its page count.")
    missing = docket - index
    page_gap = pages_total - pages_indexed
    order_gap = orders_required - orders_indexed
    findings = []
    if missing:
        findings.append(_finding("record_missing_entry", "HIGH", entity))
    if page_gap:
        findings.append(_finding("record_page_gap", "HIGH", entity))
    if order_gap:
        findings.append(_finding("record_order_omitted", "HIGH", entity))
    if omitted:
        findings.append(_finding("record_exhibit_omitted", "HIGH", entity))
    metrics = {"docket": docket, "index": index, "missing": missing,
               "pages_total": pages_total, "pages_indexed": pages_indexed, "page_gap": page_gap,
               "orders_required": orders_required, "orders_indexed": orders_indexed,
               "order_gap": order_gap, "exhibits_omitted": omitted}
    inputs = {"docket_entries": f["docket_entries"], "index_entries": f["index_entries"],
              "pages_total": f["pages_total"], "pages_indexed": f["pages_indexed"],
              "orders_required": f["orders_required"], "orders_indexed": f["orders_indexed"],
              "exhibits_omitted": f["exhibits_omitted"]}
    return _finish("leg-appellate-record-index-qa", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_archive(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    buckets = _int_fact(f, "buckets")
    buckets_done = _int_fact(f, "buckets_done")
    snapshots = _int_fact(f, "snapshots")
    snapshots_done = _int_fact(f, "snapshots_done")
    indices = _int_fact(f, "indices")
    indices_done = _int_fact(f, "indices_done")
    kms_keys = _int_fact(f, "kms_keys")
    kms_done = _int_fact(f, "kms_done")
    cert_hours = _int_fact(f, "cert_hours")
    cert_limit = _int_fact(f, "cert_limit")
    _require(buckets_done <= buckets and snapshots_done <= snapshots
             and indices_done <= indices and kms_done <= kms_keys,
             "purged counts must not exceed their totals.")
    residuals = (buckets - buckets_done, snapshots - snapshots_done,
                 indices - indices_done, kms_keys - kms_done)
    findings = []
    for residual, code in zip(residuals, ("archive_bucket_residual", "archive_snapshot_residual",
                                          "archive_index_residual", "archive_kms_residual")):
        if residual:
            findings.append(_finding(code, "HIGH", entity))
    if cert_hours > cert_limit:
        findings.append(_finding("archive_cert_late", "MEDIUM", entity))
    metrics = {"buckets": buckets, "bucket_residual": residuals[0],
               "snapshots": snapshots, "snapshot_residual": residuals[1],
               "indices": indices, "index_residual": residuals[2],
               "kms_keys": kms_keys, "kms_residual": residuals[3],
               "residual": sum(residuals), "cert_hours": cert_hours, "cert_limit": cert_limit}
    inputs = {"buckets": f["buckets"], "buckets_done": f["buckets_done"],
              "snapshots": f["snapshots"], "snapshots_done": f["snapshots_done"],
              "indices": f["indices"], "indices_done": f["indices_done"],
              "kms_keys": f["kms_keys"], "kms_done": f["kms_done"],
              "cert_hours": f["cert_hours"], "cert_limit": f["cert_limit"]}
    return _finish("leg-archive-wiping-audit-cert", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_assignment(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    assignment = _fact(f, "assignment")
    affiliate = _fact(f, "affiliate")
    merger = _fact(f, "merger")
    competitor = _fact(f, "competitor")
    notice_days = _int_fact(f, "notice_days")
    _require(assignment in {"consent", "notice", "free"}, "assignment must be consent, notice or free.")
    _require(affiliate in {"carveout", "none"}, "affiliate must be carveout or none.")
    _require(merger in {"deemed", "not_deemed"}, "merger must be deemed or not_deemed.")
    _require(competitor in {"consent", "excluded", "none"}, "competitor must be consent, excluded or none.")
    findings = []
    if assignment == "free":
        findings.append(_finding("coc_assignment_free", "HIGH", entity))
    if affiliate == "none":
        findings.append(_finding("coc_affiliate_gap", "MEDIUM", entity))
    if merger == "not_deemed":
        findings.append(_finding("coc_merger_gap", "MEDIUM", entity))
    if competitor == "none":
        findings.append(_finding("coc_competitor_gap", "HIGH", entity))
    metrics = {"consent_required": 1 if assignment == "consent" else 0,
               "notice_only": 1 if assignment == "notice" else 0,
               "affiliate_carveout": 1 if affiliate == "carveout" else 0,
               "ma_deemed": 1 if merger == "deemed" else 0,
               "competitor_restricted": 1 if competitor in {"consent", "excluded"} else 0,
               "notice_days": notice_days}
    inputs = {"assignment": assignment, "affiliate": affiliate, "merger": merger,
              "competitor": competitor, "notice_days": f["notice_days"]}
    result = {"assignment": assignment, "affiliate": affiliate, "merger": merger, "competitor": competitor}
    return _finish("leg-assignment-coc-matrix", entity, as_of.isoformat(), 0, findings, metrics, inputs, result)


def _solve_depo(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    prefix = _fact(f, "prefix")
    hash_len = _int_fact(f, "hash_len", 8)
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one recipient record.")
    findings = []
    valid_hashes = 0
    valid_marks = 0
    seen_marks = set()
    seen_recipients = set()
    duplicates = 0
    recipient_duplicates = 0
    for row in rows:
        recipient, watermark, digest = _fields(row, 3)
        if recipient in seen_recipients:
            recipient_duplicates += 1
            findings.append(_finding("depo_recipient_dup", "MEDIUM", recipient))
        seen_recipients.add(recipient)
        if len(digest) != hash_len or not HEX_RE.fullmatch(digest):
            findings.append(_finding("depo_hash_invalid", "HIGH", recipient))
        else:
            valid_hashes += 1
        if not watermark.startswith(prefix):
            findings.append(_finding("depo_watermark_invalid", "HIGH", recipient))
        else:
            valid_marks += 1
        if watermark in seen_marks:
            duplicates += 1
            findings.append(_finding("depo_watermark_dup", "MEDIUM", recipient))
        seen_marks.add(watermark)
    metrics = {"recipients": len(rows), "valid_hashes": valid_hashes,
               "valid_watermarks": valid_marks, "unique_watermarks": len(seen_marks),
               "duplicates": duplicates, "recipient_duplicates": recipient_duplicates}
    inputs = {"prefix": prefix, "hash_len": f["hash_len"]}
    return _finish("leg-audio-depo-watermark-hash", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _solve_pii_align(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    tolerance = _int_fact(f, "tolerance_ms")
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one redaction span.")
    findings = []
    aligned = 0
    max_delta = 0
    for row in rows:
        span_start, span_end, mute_start, mute_end = _fields(row, 4)
        values = [_int(value) for value in (span_start, span_end, mute_start, mute_end)]
        _require(all(value is not None for value in values), "every span and mute bound must be a whole millisecond number.")
        if values[0] >= values[1] or values[2] >= values[3]:
            findings.append(_finding("pii_span_invalid", "HIGH", span_start))
            continue
        delta = max(abs(values[0] - values[2]), abs(values[1] - values[3]))
        if delta > max_delta:
            max_delta = delta
        if delta <= tolerance:
            aligned += 1
        else:
            findings.append(_finding("pii_span_misaligned", "HIGH", span_start))
    metrics = {"spans": len(rows), "aligned": aligned, "misaligned": len(rows) - aligned,
               "max_delta_ms": max_delta}
    inputs = {"tolerance_ms": f["tolerance_ms"]}
    return _finish("leg-audio-transcript-pii-align", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _solve_anon_vault(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    submissions = _int_fact(f, "submissions")
    ip_present = _int_fact(f, "ip_present")
    ua_present = _int_fact(f, "ua_present")
    acl = set(_plus(_fact(f, "acl")))
    export_cols = set(_plus(_fact(f, "export_cols")))
    pii_cols = set(_plus(_fact(f, "pii_cols")))
    allowed = {"audit_committee", "gc"}
    findings = []
    if ip_present:
        findings.append(_finding("wb_ip_retained", "HIGH", entity))
    if ua_present:
        findings.append(_finding("wb_ua_retained", "HIGH", entity))
    if not acl <= allowed or "audit_committee" not in acl:
        findings.append(_finding("wb_acl_overbroad", "HIGH", entity))
    leaked = sorted(export_cols & pii_cols)
    for column in leaked:
        findings.append(_finding("wb_pii_export", "HIGH", column))
    metrics = {"submissions": submissions, "ip_present": ip_present, "ua_present": ua_present,
               "acl_members": len(acl), "export_cols": len(export_cols), "pii_exports": len(leaked)}
    inputs = {"submissions": f["submissions"], "ip_present": f["ip_present"],
              "ua_present": f["ua_present"], "acl": f["acl"],
              "export_cols": f["export_cols"], "pii_cols": f["pii_cols"]}
    return _finish("leg-audit-comm-anon-vault-qa", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_audit_rights(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    audits = _int_fact(f, "audits_per_year")
    notice_days = _int_fact(f, "notice_days")
    business_hours = _flag(_fact(f, "business_hours"))
    nda_required = _flag(_fact(f, "nda_required"))
    overcharge = _int_fact(f, "overcharge_pct")
    cost_shift = _flag(_fact(f, "cost_shift"))
    findings = []
    if audits > 2:
        findings.append(_finding("audit_frequency_high", "MEDIUM", entity))
    if notice_days < 10:
        findings.append(_finding("audit_notice_short", "MEDIUM", entity))
    if not business_hours:
        findings.append(_finding("audit_hours_missing", "MEDIUM", entity))
    if not nda_required:
        findings.append(_finding("audit_nda_missing", "MEDIUM", entity))
    if not cost_shift:
        findings.append(_finding("audit_overcharge_gap", "HIGH", entity))
    metrics = {"audits_per_year": audits, "notice_days": notice_days,
               "business_hours": 1 if business_hours else 0, "nda_required": 1 if nda_required else 0,
               "overcharge_pct": overcharge, "cost_shift": 1 if cost_shift else 0}
    inputs = {"audits_per_year": f["audits_per_year"], "notice_days": f["notice_days"],
              "business_hours": f["business_hours"], "nda_required": f["nda_required"],
              "overcharge_pct": f["overcharge_pct"], "cost_shift": f["cost_shift"]}
    return _finish("leg-audit-rights-clause-check", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_autorenewal(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    term_end = _date(_fact(f, "term_end"))
    notice_days = _int_fact(f, "notice_days")
    business_days = _flag(_fact(f, "business_days"))
    roll = _fact(f, "roll").casefold()
    _require(roll in {"back", "none"}, "roll must be back or none.")
    notice = _sub_business_days(term_end, notice_days) if business_days else term_end - timedelta(days=notice_days)
    if roll == "back":
        while notice.weekday() >= 5:
            notice -= timedelta(days=1)
    days_until = (notice - as_of).days
    findings = []
    if term_end < as_of:
        findings.append(_finding("renewal_term_invalid", "HIGH", entity))
    if notice < as_of:
        findings.append(_finding("renewal_notice_risk", "HIGH", entity))
    elif days_until <= 30:
        findings.append(_finding("renewal_notice_risk", "MEDIUM", entity))
    weekdays = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    metrics = {"notice_days": notice_days, "business_days": 1 if business_days else 0,
               "days_until": days_until}
    inputs = {"term_end": f["term_end"], "notice_days": f["notice_days"],
              "business_days": f["business_days"], "roll": f["roll"]}
    result = {"notice_date": notice.isoformat(), "weekday": weekdays[notice.weekday()]}
    return _finish("leg-autorenewal-notice-calc", entity, as_of.isoformat(), 0, findings, metrics, inputs, result)


def _solve_aws_trust(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    allowlist = set(_plus(_fact(f, "allowlist")))
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one role record.")
    findings = []
    unknown = 0
    missing_ext = 0
    unapproved = 0
    for row in rows:
        role, account, external_id, approved = _fields(row, 4)
        if account not in allowlist:
            unknown += 1
            findings.append(_finding("aws_unknown_principal", "HIGH", role))
        if external_id in {"", "none"}:
            missing_ext += 1
            findings.append(_finding("aws_missing_external_id", "HIGH", role))
        if not _flag(approved):
            unapproved += 1
            findings.append(_finding("aws_unapproved_trust", "MEDIUM", role))
    metrics = {"roles": len(rows), "allowlisted": len(rows) - unknown,
               "unknown": unknown, "missing_external_id": missing_ext, "unapproved": unapproved}
    inputs = {"allowlist": f["allowlist"]}
    return _finish("leg-aws-cross-account-trust", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _solve_backup_clause(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    frequency = _int_fact(f, "frequency_hours")
    worm_days = _int_fact(f, "worm_days")
    replica_km = _int_fact(f, "replica_km")
    rto_hours = _int_fact(f, "ransomware_rto_hours")
    airgap = _flag(_fact(f, "airgap"))
    findings = []
    if frequency > 24:
        findings.append(_finding("backup_frequency_slow", "MEDIUM", entity))
    if worm_days < 30:
        findings.append(_finding("backup_worm_short", "HIGH", entity))
    if replica_km < 100:
        findings.append(_finding("backup_replica_near", "MEDIUM", entity))
    if rto_hours > 24:
        findings.append(_finding("backup_rto_slow", "HIGH", entity))
    if not airgap:
        findings.append(_finding("backup_airgap_missing", "HIGH", entity))
    metrics = {"frequency_hours": frequency, "worm_days": worm_days, "replica_km": replica_km,
               "rto_hours": rto_hours, "airgap": 1 if airgap else 0}
    inputs = {"frequency_hours": f["frequency_hours"], "worm_days": f["worm_days"],
              "replica_km": f["replica_km"], "ransomware_rto_hours": f["ransomware_rto_hours"],
              "airgap": f["airgap"]}
    return _finish("leg-backup-immutability-clause", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_backup_ttl(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    ttl_days = _int_fact(f, "ttl_days", 1)
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one snapshot record.")
    findings = []
    expired = 0
    restored = 0
    restore_purge = 0
    queue = set()
    expired_snaps = []
    expiry_dates = []
    for row in rows:
        snapshot, taken_text, restored_text, users_text = _fields(row, 4)
        taken = _date(taken_text)
        expires = taken + timedelta(days=ttl_days)
        expiry_dates.append(snapshot + "=" + expires.isoformat())
        is_expired = expires < as_of
        is_restored = _flag(restored_text)
        if is_expired:
            expired += 1
        if is_restored:
            restored += 1
        if is_expired and is_restored:
            restore_purge += 1
            expired_snaps.append(snapshot)
            findings.append(_finding("backup_expired_restored", "HIGH", snapshot))
            users = [] if users_text in {"", "none"} else _plus(users_text)
            if not users:
                findings.append(_finding("backup_restore_no_users", "MEDIUM", snapshot))
            for user in users:
                queue.add(user)
    metrics = {"snapshots": len(rows), "expired": expired, "restored": restored,
               "restore_purge": restore_purge, "queued_users": len(queue)}
    inputs = {"ttl_days": f["ttl_days"]}
    result = {"queue": sorted(queue), "expired_snapshots": expired_snaps, "expiry_dates": expiry_dates}
    return _finish("leg-backup-ttl-redel-queue", entity, as_of.isoformat(), len(rows), findings, metrics, inputs, result)


def _solve_petition(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    target = _fact(f, "target_district")
    affidavit = _date(_fact(f, "affidavit_date"))
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one signer record.")
    findings = []
    valid = 0
    duplicates = 0
    seen = set()
    for row in rows:
        voter, status, district, signed_text = _fields(row, 4)
        signed = _date(signed_text)
        bad = False
        if voter in seen:
            duplicates += 1
            findings.append(_finding("petition_duplicate_signer", "HIGH", voter))
            bad = True
        seen.add(voter)
        if status != "active":
            findings.append(_finding("petition_inactive_voter", "MEDIUM", voter))
            bad = True
        if district != target:
            findings.append(_finding("petition_district_mismatch", "HIGH", voter))
            bad = True
        if signed > affidavit:
            findings.append(_finding("petition_late_signature", "HIGH", voter))
            bad = True
        if not bad:
            valid += 1
    metrics = {"signers": len(rows), "valid": valid, "invalid": len(rows) - valid, "duplicates": duplicates}
    inputs = {"target_district": target, "affidavit_date": f["affidavit_date"]}
    return _finish("leg-ballot-petition-sig-audit", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _syllables(word):
    low = word.casefold()
    groups = re.findall(r"[aeiouy]+", low)
    count = len(groups)
    if count > 1 and low.endswith("e") and not low.endswith(("le", "ee")):
        count -= 1
    return max(1, count)


def _solve_readability(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    word_cap = _int_fact(f, "word_cap")
    grade_cap = _dec(_fact(f, "grade_cap"))
    text = _need(head, "text")
    words = re.findall(r"[A-Za-z0-9']+", text)
    _require(bool(words), "the text line must carry at least one word.")
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    if not sentences:
        sentences = [text]
    syllables = sum(_syllables(word) for word in words)
    fk = (Decimal("0.39") * Decimal(len(words)) / Decimal(len(sentences))
          + Decimal("11.8") * Decimal(syllables) / Decimal(len(words)) - Decimal("15.59"))
    fk = fk.quantize(CENT, rounding=ROUND_HALF_UP)
    fk_x100 = _cents(fk)
    grade_cap_x10 = int((grade_cap * 10).quantize(ONE, rounding=ROUND_HALF_UP))
    low = text.casefold()
    advocacy = len(re.findall(r"\b(?:vote yes|vote no|must pass|shameful|disastrous|endorse|reject)\b", low))
    findings = []
    if len(words) > word_cap:
        findings.append(_finding("ballot_word_cap", "HIGH", entity))
    if fk_x100 > grade_cap_x10 * 10:
        findings.append(_finding("ballot_grade_high", "HIGH", entity))
    if advocacy:
        findings.append(_finding("ballot_advocacy", "HIGH", entity))
    metrics = {"words": len(words), "sentences": len(sentences), "syllables": syllables,
               "fk_x100": fk_x100, "word_cap": word_cap, "grade_cap_x10": grade_cap_x10,
               "advocacy": advocacy}
    inputs = {"word_cap": f["word_cap"], "grade_cap": f["grade_cap"], "text": text}
    result = {"fk_grade": f"{fk:.2f}"}
    return _finish("leg-ballot-summary-readability", entity, as_of.isoformat(), 0, findings, metrics, inputs, result)


def _solve_preference(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    petition = _date(_fact(f, "petition"))
    lookback = _int_fact(f, "lookback_days", 1)
    insider_days = _int_fact(f, "insider_days", 1)
    goods_days = _int_fact(f, "goods_days", 1)
    normal_start = petition - timedelta(days=lookback)
    insider_start = petition - timedelta(days=insider_days)
    goods_start = petition - timedelta(days=goods_days)
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one transfer record.")
    findings = []
    preference_count = 0
    insider_count = 0
    goods_count = 0
    preference_cents = 0
    for row in rows:
        label, when_text, amount_text, insider_text = _fields(row, 4)
        when = _date(when_text)
        amount = _dec(amount_text)
        _require(amount >= 0, "every transfer amount must not be negative.")
        insider = _flag(insider_text)
        preferred = False
        if insider and insider_start <= when <= petition:
            insider_count += 1
            preferred = True
            findings.append(_finding("bank_insider_preference", "HIGH", label))
        elif not insider and normal_start <= when <= petition:
            preferred = True
            findings.append(_finding("bank_preference_transfer", "HIGH", label))
        if goods_start <= when <= petition:
            goods_count += 1
            findings.append(_finding("bank_503b9_claim", "MEDIUM", label))
        if preferred:
            preference_count += 1
            preference_cents += _cents(amount)
    metrics = {"transfers": len(rows), "preference_count": preference_count,
               "insider_count": insider_count, "goods_503b9": goods_count,
               "preference_cents": preference_cents}
    inputs = {"petition": f["petition"], "lookback_days": f["lookback_days"],
              "insider_days": f["insider_days"], "goods_days": f["goods_days"]}
    result = {"window_90_start": normal_start.isoformat(),
              "window_365_start": insider_start.isoformat(),
              "window_20_start": goods_start.isoformat()}
    return _finish("leg-bankruptcy-bar-pref-calc", entity, as_of.isoformat(), len(rows), findings, metrics, inputs, result)


def _solve_means_test(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    gross = _dec(_fact(f, "gross_6mo"))
    expenses = _dec(_fact(f, "expenses_6mo"))
    household = _int_fact(f, "household", 1)
    median = _dec(_fact(f, "median_annual"))
    _require(gross >= 0 and expenses >= 0 and median >= 0, "income, expense and median amounts must not be negative.")
    monthly_cmi = (gross / 6).quantize(CENT, rounding=ROUND_HALF_UP)
    annual_cmi = (monthly_cmi * 12).quantize(CENT, rounding=ROUND_HALF_UP)
    monthly_expense = (expenses / 6).quantize(CENT, rounding=ROUND_HALF_UP)
    monthly_disposable = (monthly_cmi - monthly_expense).quantize(CENT, rounding=ROUND_HALF_UP)
    above = annual_cmi > median
    findings = []
    if above:
        findings.append(_finding("means_above_median", "HIGH", entity))
    if monthly_disposable < 0:
        findings.append(_finding("means_expense_exceeds_income", "MEDIUM", entity))
    metrics = {"household": household, "gross_6mo_cents": _cents(gross),
               "expenses_6mo_cents": _cents(expenses), "monthly_cmi_cents": _cents(monthly_cmi),
               "annual_cmi_cents": _cents(annual_cmi), "monthly_disposable_cents": _cents(monthly_disposable),
               "median_annual_cents": _cents(median), "above_median": 1 if above else 0}
    inputs = {"gross_6mo": f["gross_6mo"], "expenses_6mo": f["expenses_6mo"],
              "household": f["household"], "median_annual": f["median_annual"]}
    return _finish("leg-bankruptcy-means-test-122a", entity, as_of.isoformat(), 0, findings, metrics, inputs)


def _solve_bates(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    prefix = _fact(f, "prefix")
    pad = _int_fact(f, "pad", 1)
    rows = _rows(recs)
    _require(bool(rows), "the items line must carry at least one Bates range.")
    findings = []
    ranges = []
    prefix_errors = 0
    reversed_count = 0
    docs = 0
    for row in rows:
        start_raw, end_raw = _fields(row, 2)
        if not start_raw.startswith(prefix) or not end_raw.startswith(prefix):
            prefix_errors += 1
            findings.append(_finding("bates_prefix_mismatch", "HIGH", start_raw))
            continue
        start_digits = start_raw[len(prefix):]
        end_digits = end_raw[len(prefix):]
        if len(start_digits) != pad or len(end_digits) != pad or not start_digits.isdigit() or not end_digits.isdigit():
            prefix_errors += 1
            findings.append(_finding("bates_padding_invalid", "HIGH", start_raw))
            continue
        start_num = int(start_digits)
        end_num = int(end_digits)
        if start_num > end_num:
            reversed_count += 1
            findings.append(_finding("bates_range_reversed", "HIGH", start_raw))
            continue
        docs += end_num - start_num + 1
        ranges.append((start_num, end_num, start_raw))
    ranges.sort()
    gaps = 0
    overlaps = 0
    for index in range(1, len(ranges)):
        prev_start, prev_end, _ = ranges[index - 1]
        cur_start, cur_end, cur_raw = ranges[index]
        if cur_start > prev_end + 1:
            gaps += 1
            findings.append(_finding("bates_gap", "HIGH", cur_raw))
        elif cur_start <= prev_end:
            overlaps += 1
            findings.append(_finding("bates_overlap", "HIGH", cur_raw))
    metrics = {"volumes": len(rows), "docs": docs, "gaps": gaps, "overlaps": overlaps,
               "reversed": reversed_count, "prefix_errors": prefix_errors}
    inputs = {"prefix": prefix, "pad": f["pad"]}
    return _finish("leg-bates-multivol-gap-audit", entity, as_of.isoformat(), len(rows), findings, metrics, inputs)


def _solve_bayh(head, recs):
    entity = _need(head, "entity")
    as_of = _date(_need(head, "as_of_date"))
    f = _kv(_need(head, "facts"))
    disclosure = _date(_fact(f, "disclosure"))
    election = _date(_fact(f, "election"))
    agency_reported = _flag(_fact(f, "agency_reported"))
    election_made = _flag(_fact(f, "election_made"))
    patent_filed = _flag(_fact(f, "patent_filed"))
    agency_due = _add_months(disclosure, 2)
    election_due = _add_years(disclosure, 2)
    filing_due = _add_years(election, 1)
    findings = []
    if election < disclosure:
        findings.append(_finding("bayh_election_invalid", "HIGH", entity))
    if not agency_reported and as_of > agency_due:
        findings.append(_finding("bayh_agency_late", "HIGH", entity))
    if not election_made and as_of > election_due:
        findings.append(_finding("bayh_election_late", "HIGH", entity))
    if not patent_filed and as_of > filing_due:
        findings.append(_finding("bayh_filing_late", "HIGH", entity))
    metrics = {"days_to_agency": (agency_due - as_of).days,
               "days_to_election": (election_due - as_of).days,
               "days_to_filing": (filing_due - as_of).days}
    inputs = {"disclosure": f["disclosure"], "election": f["election"],
              "agency_reported": f["agency_reported"], "election_made": f["election_made"],
              "patent_filed": f["patent_filed"]}
    result = {"agency_due": agency_due.isoformat(), "election_due": election_due.isoformat(),
              "filing_due": filing_due.isoformat(),
              "ics": ["DTSTART;VALUE=DATE:" + agency_due.strftime("%Y%m%d"),
                      "DTSTART;VALUE=DATE:" + election_due.strftime("%Y%m%d"),
                      "DTSTART;VALUE=DATE:" + filing_due.strftime("%Y%m%d")]}
    return _finish("leg-bayhdole-iedison-clock-qa", entity, as_of.isoformat(), 0, findings, metrics, inputs, result)


SOLVERS = {
    "leg-api-openapi-auth-coverage": _solve_api,
    "leg-api-patent-doc-access-log": _solve_patent_log,
    "leg-app-privacy-xcprivacy-sync": _solve_privacy,
    "leg-appellate-record-index-qa": _solve_appellate,
    "leg-archive-wiping-audit-cert": _solve_archive,
    "leg-assignment-coc-matrix": _solve_assignment,
    "leg-audio-depo-watermark-hash": _solve_depo,
    "leg-audio-transcript-pii-align": _solve_pii_align,
    "leg-audit-comm-anon-vault-qa": _solve_anon_vault,
    "leg-audit-rights-clause-check": _solve_audit_rights,
    "leg-autorenewal-notice-calc": _solve_autorenewal,
    "leg-aws-cross-account-trust": _solve_aws_trust,
    "leg-backup-immutability-clause": _solve_backup_clause,
    "leg-backup-ttl-redel-queue": _solve_backup_ttl,
    "leg-ballot-petition-sig-audit": _solve_petition,
    "leg-ballot-summary-readability": _solve_readability,
    "leg-bankruptcy-bar-pref-calc": _solve_preference,
    "leg-bankruptcy-means-test-122a": _solve_means_test,
    "leg-bates-multivol-gap-audit": _solve_bates,
    "leg-bayhdole-iedison-clock-qa": _solve_bayh,
}

ALIASES = {"as_of": "as_of_date", "date": "as_of_date", "as_of_date": "as_of_date",
           "entity": "entity", "facts": "facts", "text": "text"}
RECORD_KEYS = {"items", "rows", "log", "records"}
IGNORED_KEYS = {"task", "task_id", "title", "request", "brief"}


def _fold_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).casefold()).strip("_")


def _split_line(line):
    colon = line.find(":")
    equals = line.find("=")
    places = [place for place in (colon, equals) if place >= 0]
    if not places:
        return None, None
    place = min(places)
    return line[:place], line[place + 1:]


def _parse_lines(lines):
    head = {}
    recs = {}
    for raw in lines:
        text = str(raw).strip()
        if text.startswith("- "):
            text = text[2:].strip()
        elif text.startswith("* "):
            text = text[2:].strip()
        elif text.startswith("-") or text.startswith("*"):
            text = text[1:].strip()
        if not text:
            continue
        key, value = _split_line(text)
        if key is None:
            continue
        folded = _fold_key(key)
        if not folded or folded in IGNORED_KEYS:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if folded in RECORD_KEYS:
            recs.setdefault("items", []).append(value)
        else:
            head[ALIASES.get(folded, folded)] = value
    return head, recs


def _parse_card(raw):
    text = str(raw).strip()
    if not text:
        raise SolveError("FIX: card is empty.")
    if not (text.startswith("{") and text.endswith("}")):
        raise SolveError("FIX: card must be one JSON object.")
    try:
        card = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SolveError("FIX: card must be valid JSON.") from exc
    if not isinstance(card, dict):
        raise SolveError("FIX: card must be one JSON object.")
    if set(card) != {"task_id", "lines"}:
        raise SolveError("FIX: card must have exactly task_id and lines.")
    if card["task_id"] not in TASK_IDS:
        raise SolveError("FIX: task_id is not in the supported task list.")
    lines = card["lines"]
    if not isinstance(lines, list) or not lines:
        raise SolveError("FIX: lines must be a non-empty array of strings.")
    for line in lines:
        if not isinstance(line, str):
            raise SolveError("FIX: lines must be a non-empty array of strings.")
    return card


def render(raw):
    """Validate one card and return the canonical compact report JSON string."""
    card = _parse_card(raw)
    head, recs = _parse_lines(card["lines"])
    report = SOLVERS[card["task_id"]](head, recs)
    return json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def render_card_json(raw):
    return render(raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render one legal or privacy audit card.")
    parser.add_argument("--input", required=True, help="Path to one JSON card")
    args = parser.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
    except OSError:
        print("FIX: input file cannot be read.")
        return 1
    try:
        print(render(raw))
    except SolveError as exc:
        print(str(exc))
        return 1
    except (ValueError, KeyError, IndexError, TypeError, ArithmeticError, AttributeError, RecursionError):
        print("FIX: the card could not be parsed as one complete audit card.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
