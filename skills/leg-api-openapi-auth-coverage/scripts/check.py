#!/usr/bin/env python3
"""Deterministic two-layer checker for leg-api-openapi-auth-coverage.

Layer 1 (`runtime`) sees the audit brief and the rendered report. It proves the
report shape, score and status arithmetic, each task's metric and result tie-outs,
and input grounding: entity, date, record count and every copied input must match
the brief verbatim. It never reads the expected answer or the case task id.
Layer 2 (`grade`) runs Layer 1, then one task-specific grader compares the whole
report with case["expected"].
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

BASE_KEYS = frozenset({"task_id", "entity", "as_of", "records", "status", "score",
                       "findings", "metrics", "inputs", "result"})
PENALTY = {"CRITICAL": 40, "HIGH": 20, "MEDIUM": 10, "LOW": 5}
SEVERITIES = frozenset(PENALTY)
CENT = Decimal("0.01")
ONE = Decimal("1")
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEX_RE = re.compile(r"[0-9a-fA-F]+")

RESULT_KEYS = {
    "leg-api-openapi-auth-coverage": (),
    "leg-api-patent-doc-access-log": (),
    "leg-app-privacy-xcprivacy-sync": (),
    "leg-appellate-record-index-qa": (),
    "leg-archive-wiping-audit-cert": (),
    "leg-assignment-coc-matrix": ("assignment", "affiliate", "merger", "competitor"),
    "leg-audio-depo-watermark-hash": (),
    "leg-audio-transcript-pii-align": (),
    "leg-audit-comm-anon-vault-qa": (),
    "leg-audit-rights-clause-check": (),
    "leg-autorenewal-notice-calc": ("notice_date", "weekday"),
    "leg-aws-cross-account-trust": (),
    "leg-backup-immutability-clause": (),
    "leg-backup-ttl-redel-queue": ("queue", "expired_snapshots", "expiry_dates"),
    "leg-ballot-petition-sig-audit": (),
    "leg-ballot-summary-readability": ("fk_grade",),
    "leg-bankruptcy-bar-pref-calc": ("window_90_start", "window_365_start", "window_20_start"),
    "leg-bankruptcy-means-test-122a": (),
    "leg-bates-multivol-gap-audit": (),
    "leg-bayhdole-iedison-clock-qa": ("agency_due", "election_due", "filing_due", "ics"),
}

METRIC_KEYS = {
    "leg-api-openapi-auth-coverage": ("paths", "public", "protected", "secured", "unsecured",
                                      "pii_get", "response_401", "response_403", "coverage_x10"),
    "leg-api-patent-doc-access-log": ("users", "bulk", "off_hours", "flagged", "exported_files"),
    "leg-app-privacy-xcprivacy-sync": ("apple_types", "android_types", "matched", "missing",
                                       "extra", "parity_x10"),
    "leg-appellate-record-index-qa": ("docket", "index", "missing", "pages_total", "pages_indexed",
                                      "page_gap", "orders_required", "orders_indexed", "order_gap",
                                      "exhibits_omitted"),
    "leg-archive-wiping-audit-cert": ("buckets", "bucket_residual", "snapshots", "snapshot_residual",
                                      "indices", "index_residual", "kms_keys", "kms_residual",
                                      "residual", "cert_hours", "cert_limit"),
    "leg-assignment-coc-matrix": ("consent_required", "notice_only", "affiliate_carveout",
                                  "ma_deemed", "competitor_restricted", "notice_days"),
    "leg-audio-depo-watermark-hash": ("recipients", "valid_hashes", "valid_watermarks",
                                      "unique_watermarks", "duplicates", "recipient_duplicates"),
    "leg-audio-transcript-pii-align": ("spans", "aligned", "misaligned", "max_delta_ms"),
    "leg-audit-comm-anon-vault-qa": ("submissions", "ip_present", "ua_present", "acl_members",
                                     "export_cols", "pii_exports"),
    "leg-audit-rights-clause-check": ("audits_per_year", "notice_days", "business_hours",
                                      "nda_required", "overcharge_pct", "cost_shift"),
    "leg-autorenewal-notice-calc": ("notice_days", "business_days", "days_until"),
    "leg-aws-cross-account-trust": ("roles", "allowlisted", "unknown", "missing_external_id",
                                    "unapproved"),
    "leg-backup-immutability-clause": ("frequency_hours", "worm_days", "replica_km", "rto_hours",
                                       "airgap"),
    "leg-backup-ttl-redel-queue": ("snapshots", "expired", "restored", "restore_purge", "queued_users"),
    "leg-ballot-petition-sig-audit": ("signers", "valid", "invalid", "duplicates"),
    "leg-ballot-summary-readability": ("words", "sentences", "syllables", "fk_x100", "word_cap",
                                       "grade_cap_x10", "advocacy"),
    "leg-bankruptcy-bar-pref-calc": ("transfers", "preference_count", "insider_count", "goods_503b9",
                                     "preference_cents"),
    "leg-bankruptcy-means-test-122a": ("household", "gross_6mo_cents", "expenses_6mo_cents",
                                       "monthly_cmi_cents", "annual_cmi_cents",
                                       "monthly_disposable_cents", "median_annual_cents",
                                       "above_median"),
    "leg-bates-multivol-gap-audit": ("volumes", "docs", "gaps", "overlaps", "reversed", "prefix_errors"),
    "leg-bayhdole-iedison-clock-qa": ("days_to_agency", "days_to_election", "days_to_filing"),
}

INPUT_KEYS = {
    "leg-api-openapi-auth-coverage": ("paths", "public", "secured", "pii_get", "r401", "r403"),
    "leg-api-patent-doc-access-log": ("bulk_threshold", "off_start", "off_end"),
    "leg-app-privacy-xcprivacy-sync": ("apple", "android", "apple_tracking", "android_tracking"),
    "leg-appellate-record-index-qa": ("docket_entries", "index_entries", "pages_total", "pages_indexed",
                                      "orders_required", "orders_indexed", "exhibits_omitted"),
    "leg-archive-wiping-audit-cert": ("buckets", "buckets_done", "snapshots", "snapshots_done",
                                      "indices", "indices_done", "kms_keys", "kms_done",
                                      "cert_hours", "cert_limit"),
    "leg-assignment-coc-matrix": ("assignment", "affiliate", "merger", "competitor", "notice_days"),
    "leg-audio-depo-watermark-hash": ("prefix", "hash_len"),
    "leg-audio-transcript-pii-align": ("tolerance_ms",),
    "leg-audit-comm-anon-vault-qa": ("submissions", "ip_present", "ua_present", "acl", "export_cols",
                                     "pii_cols"),
    "leg-audit-rights-clause-check": ("audits_per_year", "notice_days", "business_hours", "nda_required",
                                      "overcharge_pct", "cost_shift"),
    "leg-autorenewal-notice-calc": ("term_end", "notice_days", "business_days", "roll"),
    "leg-aws-cross-account-trust": ("allowlist",),
    "leg-backup-immutability-clause": ("frequency_hours", "worm_days", "replica_km",
                                       "ransomware_rto_hours", "airgap"),
    "leg-backup-ttl-redel-queue": ("ttl_days",),
    "leg-ballot-petition-sig-audit": ("target_district", "affidavit_date"),
    "leg-ballot-summary-readability": ("word_cap", "grade_cap", "text"),
    "leg-bankruptcy-bar-pref-calc": ("petition", "lookback_days", "insider_days", "goods_days"),
    "leg-bankruptcy-means-test-122a": ("gross_6mo", "expenses_6mo", "household", "median_annual"),
    "leg-bates-multivol-gap-audit": ("prefix", "pad"),
    "leg-bayhdole-iedison-clock-qa": ("disclosure", "election", "agency_reported", "election_made",
                                      "patent_filed"),
}

CODES = {
    "leg-api-openapi-auth-coverage": frozenset({"api_unauthenticated_path", "api_pii_query_get",
                                                "api_missing_401", "api_missing_403"}),
    "leg-api-patent-doc-access-log": frozenset({"ipms_bulk_export", "ipms_off_hours_export"}),
    "leg-app-privacy-xcprivacy-sync": frozenset({"privacy_missing_android", "privacy_extra_android",
                                                 "privacy_tracking_mismatch"}),
    "leg-appellate-record-index-qa": frozenset({"record_missing_entry", "record_page_gap",
                                                "record_order_omitted", "record_exhibit_omitted"}),
    "leg-archive-wiping-audit-cert": frozenset({"archive_bucket_residual", "archive_snapshot_residual",
                                                "archive_index_residual", "archive_kms_residual",
                                                "archive_cert_late"}),
    "leg-assignment-coc-matrix": frozenset({"coc_assignment_free", "coc_affiliate_gap",
                                            "coc_merger_gap", "coc_competitor_gap"}),
    "leg-audio-depo-watermark-hash": frozenset({"depo_hash_invalid", "depo_watermark_invalid",
                                                "depo_watermark_dup", "depo_recipient_dup"}),
    "leg-audio-transcript-pii-align": frozenset({"pii_span_invalid", "pii_span_misaligned"}),
    "leg-audit-comm-anon-vault-qa": frozenset({"wb_ip_retained", "wb_ua_retained",
                                               "wb_acl_overbroad", "wb_pii_export"}),
    "leg-audit-rights-clause-check": frozenset({"audit_frequency_high", "audit_notice_short",
                                                "audit_hours_missing", "audit_nda_missing",
                                                "audit_overcharge_gap"}),
    "leg-autorenewal-notice-calc": frozenset({"renewal_term_invalid", "renewal_notice_risk"}),
    "leg-aws-cross-account-trust": frozenset({"aws_unknown_principal", "aws_missing_external_id",
                                              "aws_unapproved_trust"}),
    "leg-backup-immutability-clause": frozenset({"backup_frequency_slow", "backup_worm_short",
                                                 "backup_replica_near", "backup_rto_slow",
                                                 "backup_airgap_missing"}),
    "leg-backup-ttl-redel-queue": frozenset({"backup_expired_restored", "backup_restore_no_users"}),
    "leg-ballot-petition-sig-audit": frozenset({"petition_duplicate_signer", "petition_inactive_voter",
                                                "petition_district_mismatch", "petition_late_signature"}),
    "leg-ballot-summary-readability": frozenset({"ballot_word_cap", "ballot_grade_high",
                                                 "ballot_advocacy"}),
    "leg-bankruptcy-bar-pref-calc": frozenset({"bank_insider_preference", "bank_preference_transfer",
                                               "bank_503b9_claim"}),
    "leg-bankruptcy-means-test-122a": frozenset({"means_above_median",
                                                 "means_expense_exceeds_income"}),
    "leg-bates-multivol-gap-audit": frozenset({"bates_prefix_mismatch", "bates_padding_invalid",
                                               "bates_range_reversed", "bates_gap", "bates_overlap"}),
    "leg-bayhdole-iedison-clock-qa": frozenset({"bayh_election_invalid", "bayh_agency_late",
                                                "bayh_election_late", "bayh_filing_late"}),
}

ALIASES = {"as_of": "as_of_date", "date": "as_of_date", "as_of_date": "as_of_date",
           "entity": "entity", "facts": "facts", "text": "text"}
RECORD_KEYS = {"items", "rows", "log", "records"}
IGNORED_KEYS = {"task", "task_id", "title", "request", "brief"}


class Reject(Exception):
    """One rule-only rejection; the text never carries a brief or expected value."""


def _reject(rule):
    raise Reject("FIX: rule=" + rule + " detail=correct the named rule and resend the full report")


def _require(condition, rule):
    if not condition:
        _reject(rule)


def _int(text):
    if not re.fullmatch(r"[+-]?\d+", str(text).strip()):
        return None
    return int(str(text).strip())


def _dec(text):
    try:
        value = Decimal(str(text).strip().replace(",", ""))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _flag(text):
    return str(text).strip().casefold() == "true"


def _date(text):
    text = str(text).strip()
    if not ISO_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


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


def _money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _cents(value):
    return int((value * 100).quantize(ONE, rounding=ROUND_HALF_UP))


def _pct_x10(numerator, denominator):
    if denominator <= 0:
        return 1000
    return int((Decimal(numerator) * 1000 / Decimal(denominator)).quantize(ONE, rounding=ROUND_HALF_UP))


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


def _parse_input(text):
    head = {}
    recs = {}
    lines = []
    for raw in str(text).splitlines():
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        elif line.startswith("* "):
            line = line[2:].strip()
        elif line.startswith("-") or line.startswith("*"):
            line = line[1:].strip()
        if not line:
            continue
        lines.append(line)
        key, value = _split_line(line)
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
    if not lines:
        _reject("brief_missing")
    return lines, head, recs


def _facts(head):
    raw = head.get("facts", "")
    _require(bool(raw), "facts_missing")
    out = {}
    for part in raw.split("|"):
        key, sep, value = part.partition("=")
        key = key.strip().casefold()
        if not sep or not key or key in out:
            _reject("facts_shape")
        out[key] = value.strip()
    return out


def _rows(recs):
    return [part for row in recs.get("items", []) for part in row.split(";") if part.strip()]


def _fields(row, count):
    parts = [part.strip() for part in row.split("|")]
    _require(len(parts) == count, "record_shape")
    return parts


def _plus(text):
    return [part for part in str(text).split("+") if part]


def _eq(actual, expected, rule):
    _require(actual == expected, rule)


def _count(obj, code):
    return sum(1 for item in obj["findings"] if item["code"] == code)


def _loads(text):
    try:
        value = json.loads(str(text).strip())
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _check_shape(obj):
    task_id = obj.get("task_id") if isinstance(obj, dict) else None
    _require(isinstance(task_id, str) and task_id in TASK_IDS, "task_id")
    _require(set(obj) == BASE_KEYS, "output_shape")
    _require(isinstance(obj["entity"], str) and obj["entity"].isascii() and obj["entity"], "entity_shape")
    _require(isinstance(obj["as_of"], str) and bool(ISO_RE.fullmatch(obj["as_of"])), "date_shape")
    _require(isinstance(obj["records"], int) and not isinstance(obj["records"], bool) and obj["records"] >= 0,
             "records_shape")
    _require(obj["status"] in {"PASS", "WARN", "FAIL"}, "status_shape")
    _require(isinstance(obj["score"], int) and not isinstance(obj["score"], bool)
             and 0 <= obj["score"] <= 100, "score_shape")
    _require(isinstance(obj["findings"], list), "finding_shape")
    for item in obj["findings"]:
        _require(isinstance(item, dict) and set(item) == {"code", "severity", "subject"}, "finding_shape")
        _require(item["severity"] in SEVERITIES, "finding_severity")
        _require(item["code"] in CODES[task_id], "finding_code")
        _require(isinstance(item["subject"], str) and item["subject"].isascii() and item["subject"],
                 "finding_subject")
    _require(isinstance(obj["metrics"], dict) and set(obj["metrics"]) == set(METRIC_KEYS[task_id]),
             "metric_shape")
    for value in obj["metrics"].values():
        _require(isinstance(value, int) and not isinstance(value, bool), "metric_shape")
    _require(isinstance(obj["inputs"], dict) and set(obj["inputs"]) == set(INPUT_KEYS[task_id]),
             "input_shape")
    for value in obj["inputs"].values():
        _require(isinstance(value, str) and value.isascii() and value, "input_shape")
    _require(isinstance(obj["result"], dict) and set(obj["result"]) == set(RESULT_KEYS[task_id]),
             "result_shape")
    for value in obj["result"].values():
        if isinstance(value, list):
            _require(all(isinstance(item, str) and item.isascii() for item in value), "result_shape")
        elif isinstance(value, bool):
            _reject("result_shape")
        else:
            _require(isinstance(value, (str, int)) and (not isinstance(value, str) or value.isascii()),
                     "result_shape")
    return task_id


def _check_grounding(obj, text, head, recs, task_id):
    _require(head.get("entity", "") == obj["entity"], "entity_grounding")
    _require(head.get("as_of_date", "") == obj["as_of"], "date_grounding")
    _eq(obj["records"], len(_rows(recs)), "record_count")
    for item in obj["findings"]:
        _require(item["subject"] in text, "finding_subject")
    for key, value in obj["inputs"].items():
        _require(key in METRIC_KEYS[task_id] or key in INPUT_KEYS[task_id], "input_shape")
        _require(value in text, "input_grounding")


def _check_arithmetic(obj):
    penalty = sum(PENALTY[item["severity"]] for item in obj["findings"])
    _eq(obj["score"], max(0, 100 - penalty), "score_formula")
    if any(item["severity"] in {"CRITICAL", "HIGH"} for item in obj["findings"]):
        want = "FAIL"
    elif obj["findings"]:
        want = "WARN"
    else:
        want = "PASS"
    _eq(obj["status"], want, "status_formula")


def _inv_api(head, recs, obj):
    f = _facts(head)
    paths = _int(f.get("paths", ""))
    public = _int(f.get("public", ""))
    secured = _int(f.get("secured", ""))
    pii = _int(f.get("pii_get", ""))
    r401 = _int(f.get("r401", ""))
    r403 = _int(f.get("r403", ""))
    _require(None not in (paths, public, secured, pii, r401, r403), "fact_shape")
    protected = paths - public
    m = obj["metrics"]
    _eq(m["paths"], paths, "metric_paths")
    _eq(m["public"], public, "metric_public")
    _eq(m["protected"], protected, "metric_protected")
    _eq(m["secured"], secured, "metric_secured")
    _eq(m["unsecured"], protected - secured, "metric_unsecured")
    _eq(m["pii_get"], pii, "metric_pii")
    _eq(m["response_401"], r401, "metric_401")
    _eq(m["response_403"], r403, "metric_403")
    _eq(m["coverage_x10"], _pct_x10(secured, protected), "metric_coverage")


def _inv_patent(head, recs, obj):
    f = _facts(head)
    threshold = _int(f.get("bulk_threshold", ""))
    off_start = _int(f.get("off_start", ""))
    off_end = _int(f.get("off_end", ""))
    _require(None not in (threshold, off_start, off_end), "fact_shape")
    bulk = off_hours = flagged = exported = 0
    rows = _rows(recs)
    for row in rows:
        _user, role, hour, files = _fields(row, 4)
        hour = _int(hour)
        files = _int(files)
        _require(hour is not None and files is not None, "record_shape")
        exported += files
        if role == "ip_counsel":
            continue
        hit = 0
        if files > threshold:
            bulk += 1
            hit = 1
        if hour < off_start or hour >= off_end:
            off_hours += 1
            hit = 1
        flagged += hit
    m = obj["metrics"]
    _eq(m["users"], len(rows), "metric_users")
    _eq(m["bulk"], bulk, "metric_bulk")
    _eq(m["off_hours"], off_hours, "metric_off_hours")
    _eq(m["flagged"], flagged, "metric_flagged")
    _eq(m["exported_files"], exported, "metric_exported")


def _inv_privacy(head, recs, obj):
    f = _facts(head)
    apple = set(_plus(f.get("apple", "")))
    android = set(_plus(f.get("android", "")))
    m = obj["metrics"]
    _eq(m["apple_types"], len(apple), "metric_apple")
    _eq(m["android_types"], len(android), "metric_android")
    _eq(m["matched"], len(apple & android), "metric_matched")
    _eq(m["missing"], len(apple - android), "metric_missing")
    _eq(m["extra"], len(android - apple), "metric_extra")
    _eq(m["parity_x10"], _pct_x10(len(apple & android), len(apple | android)), "metric_parity")


def _inv_appellate(head, recs, obj):
    f = _facts(head)
    docket = _int(f.get("docket_entries", ""))
    index = _int(f.get("index_entries", ""))
    pages_total = _int(f.get("pages_total", ""))
    pages_indexed = _int(f.get("pages_indexed", ""))
    orders_required = _int(f.get("orders_required", ""))
    orders_indexed = _int(f.get("orders_indexed", ""))
    omitted = _int(f.get("exhibits_omitted", ""))
    _require(None not in (docket, index, pages_total, pages_indexed, orders_required, orders_indexed, omitted),
             "fact_shape")
    m = obj["metrics"]
    _eq(m["docket"], docket, "metric_docket")
    _eq(m["index"], index, "metric_index")
    _eq(m["missing"], docket - index, "metric_missing")
    _eq(m["pages_total"], pages_total, "metric_pages_total")
    _eq(m["pages_indexed"], pages_indexed, "metric_pages_indexed")
    _eq(m["page_gap"], pages_total - pages_indexed, "metric_page_gap")
    _eq(m["orders_required"], orders_required, "metric_orders")
    _eq(m["orders_indexed"], orders_indexed, "metric_orders_indexed")
    _eq(m["order_gap"], orders_required - orders_indexed, "metric_order_gap")
    _eq(m["exhibits_omitted"], omitted, "metric_omitted")


def _inv_archive(head, recs, obj):
    f = _facts(head)
    values = {}
    for key in ("buckets", "buckets_done", "snapshots", "snapshots_done", "indices", "indices_done",
                "kms_keys", "kms_done", "cert_hours", "cert_limit"):
        values[key] = _int(f.get(key, ""))
        _require(values[key] is not None, "fact_shape")
    m = obj["metrics"]
    residuals = (values["buckets"] - values["buckets_done"], values["snapshots"] - values["snapshots_done"],
                 values["indices"] - values["indices_done"], values["kms_keys"] - values["kms_done"])
    _eq(m["bucket_residual"], residuals[0], "metric_bucket")
    _eq(m["snapshot_residual"], residuals[1], "metric_snapshot")
    _eq(m["index_residual"], residuals[2], "metric_index")
    _eq(m["kms_residual"], residuals[3], "metric_kms")
    _eq(m["residual"], sum(residuals), "metric_residual")
    _eq(m["cert_hours"], values["cert_hours"], "metric_cert_hours")
    _eq(m["cert_limit"], values["cert_limit"], "metric_cert_limit")


def _inv_assignment(head, recs, obj):
    f = _facts(head)
    m = obj["metrics"]
    _eq(m["consent_required"], 1 if f.get("assignment") == "consent" else 0, "metric_consent")
    _eq(m["notice_only"], 1 if f.get("assignment") == "notice" else 0, "metric_notice")
    _eq(m["affiliate_carveout"], 1 if f.get("affiliate") == "carveout" else 0, "metric_affiliate")
    _eq(m["ma_deemed"], 1 if f.get("merger") == "deemed" else 0, "metric_merger")
    _eq(m["competitor_restricted"], 1 if f.get("competitor") in {"consent", "excluded"} else 0,
        "metric_competitor")
    _eq(m["notice_days"], _int(f.get("notice_days", "")), "metric_notice_days")
    _eq(obj["result"]["assignment"], f.get("assignment"), "result_assignment")
    _eq(obj["result"]["affiliate"], f.get("affiliate"), "result_affiliate")
    _eq(obj["result"]["merger"], f.get("merger"), "result_merger")
    _eq(obj["result"]["competitor"], f.get("competitor"), "result_competitor")


def _inv_depo(head, recs, obj):
    f = _facts(head)
    prefix = f.get("prefix", "")
    hash_len = _int(f.get("hash_len", ""))
    _require(hash_len is not None, "fact_shape")
    valid_hashes = valid_marks = duplicates = recipient_duplicates = 0
    seen = set()
    seen_recipients = set()
    rows = _rows(recs)
    for row in rows:
        recipient, watermark, digest = _fields(row, 3)
        if recipient in seen_recipients:
            recipient_duplicates += 1
        seen_recipients.add(recipient)
        if len(digest) == hash_len and HEX_RE.fullmatch(digest):
            valid_hashes += 1
        if watermark.startswith(prefix):
            valid_marks += 1
        if watermark in seen:
            duplicates += 1
        seen.add(watermark)
    m = obj["metrics"]
    _eq(m["recipients"], len(rows), "metric_recipients")
    _eq(m["valid_hashes"], valid_hashes, "metric_hashes")
    _eq(m["valid_watermarks"], valid_marks, "metric_marks")
    _eq(m["unique_watermarks"], len(seen), "metric_unique")
    _eq(m["duplicates"], duplicates, "metric_duplicates")
    _eq(m["recipient_duplicates"], recipient_duplicates, "metric_recipient_duplicates")


def _inv_pii(head, recs, obj):
    f = _facts(head)
    tolerance = _int(f.get("tolerance_ms", ""))
    _require(tolerance is not None, "fact_shape")
    aligned = 0
    max_delta = 0
    rows = _rows(recs)
    for row in rows:
        parts = _fields(row, 4)
        values = [_int(value) for value in parts]
        _require(all(value is not None for value in values), "record_shape")
        if values[0] >= values[1] or values[2] >= values[3]:
            continue
        delta = max(abs(values[0] - values[2]), abs(values[1] - values[3]))
        max_delta = max(max_delta, delta)
        if delta <= tolerance:
            aligned += 1
    m = obj["metrics"]
    _eq(m["spans"], len(rows), "metric_spans")
    _eq(m["aligned"], aligned, "metric_aligned")
    _eq(m["misaligned"], len(rows) - aligned, "metric_misaligned")
    _eq(m["max_delta_ms"], max_delta, "metric_max_delta")


def _inv_anon(head, recs, obj):
    f = _facts(head)
    acl = set(_plus(f.get("acl", "")))
    export_cols = set(_plus(f.get("export_cols", "")))
    pii_cols = set(_plus(f.get("pii_cols", "")))
    m = obj["metrics"]
    _eq(m["submissions"], _int(f.get("submissions", "")), "metric_submissions")
    _eq(m["ip_present"], _int(f.get("ip_present", "")), "metric_ip")
    _eq(m["ua_present"], _int(f.get("ua_present", "")), "metric_ua")
    _eq(m["acl_members"], len(acl), "metric_acl")
    _eq(m["export_cols"], len(export_cols), "metric_export")
    _eq(m["pii_exports"], len(export_cols & pii_cols), "metric_pii")


def _inv_rights(head, recs, obj):
    f = _facts(head)
    m = obj["metrics"]
    _eq(m["audits_per_year"], _int(f.get("audits_per_year", "")), "metric_audits")
    _eq(m["notice_days"], _int(f.get("notice_days", "")), "metric_notice")
    _eq(m["business_hours"], 1 if _flag(f.get("business_hours", "")) else 0, "metric_hours")
    _eq(m["nda_required"], 1 if _flag(f.get("nda_required", "")) else 0, "metric_nda")
    _eq(m["overcharge_pct"], _int(f.get("overcharge_pct", "")), "metric_overcharge")
    _eq(m["cost_shift"], 1 if _flag(f.get("cost_shift", "")) else 0, "metric_shift")


def _inv_autorenewal(head, recs, obj):
    f = _facts(head)
    term_end = _date(f.get("term_end", ""))
    notice_days = _int(f.get("notice_days", ""))
    as_of = _date(obj["as_of"])
    _require(term_end is not None and notice_days is not None and as_of is not None, "fact_shape")
    business = _flag(f.get("business_days", ""))
    roll = f.get("roll", "").casefold()
    notice = _sub_business_days(term_end, notice_days) if business else term_end - timedelta(days=notice_days)
    if roll == "back":
        while notice.weekday() >= 5:
            notice -= timedelta(days=1)
    m = obj["metrics"]
    _eq(m["notice_days"], notice_days, "metric_notice_days")
    _eq(m["business_days"], 1 if business else 0, "metric_business")
    _eq(m["days_until"], (notice - as_of).days, "metric_days_until")
    _eq(obj["result"]["notice_date"], notice.isoformat(), "result_notice_date")


def _inv_aws(head, recs, obj):
    f = _facts(head)
    allowlist = set(_plus(f.get("allowlist", "")))
    unknown = missing = unapproved = 0
    rows = _rows(recs)
    for row in rows:
        _role, account, external_id, approved = _fields(row, 4)
        if account not in allowlist:
            unknown += 1
        if external_id in {"", "none"}:
            missing += 1
        if not _flag(approved):
            unapproved += 1
    m = obj["metrics"]
    _eq(m["roles"], len(rows), "metric_roles")
    _eq(m["allowlisted"], len(rows) - unknown, "metric_allowlisted")
    _eq(m["unknown"], unknown, "metric_unknown")
    _eq(m["missing_external_id"], missing, "metric_missing_ext")
    _eq(m["unapproved"], unapproved, "metric_unapproved")


def _inv_backup_clause(head, recs, obj):
    f = _facts(head)
    m = obj["metrics"]
    _eq(m["frequency_hours"], _int(f.get("frequency_hours", "")), "metric_frequency")
    _eq(m["worm_days"], _int(f.get("worm_days", "")), "metric_worm")
    _eq(m["replica_km"], _int(f.get("replica_km", "")), "metric_replica")
    _eq(m["rto_hours"], _int(f.get("ransomware_rto_hours", "")), "metric_rto")
    _eq(m["airgap"], 1 if _flag(f.get("airgap", "")) else 0, "metric_airgap")


def _inv_backup_ttl(head, recs, obj):
    f = _facts(head)
    ttl = _int(f.get("ttl_days", ""))
    as_of = _date(obj["as_of"])
    _require(ttl is not None and as_of is not None, "fact_shape")
    expired = restored = restore_purge = 0
    queue = set()
    rows = _rows(recs)
    for row in rows:
        snapshot, taken, restored_text, users = _fields(row, 4)
        taken_day = _date(taken)
        _require(taken_day is not None, "record_shape")
        is_expired = taken_day + timedelta(days=ttl) < as_of
        is_restored = _flag(restored_text)
        expired += 1 if is_expired else 0
        restored += 1 if is_restored else 0
        if is_expired and is_restored:
            restore_purge += 1
            if users not in {"", "none"}:
                queue.update(_plus(users))
    m = obj["metrics"]
    _eq(m["snapshots"], len(rows), "metric_snapshots")
    _eq(m["expired"], expired, "metric_expired")
    _eq(m["restored"], restored, "metric_restored")
    _eq(m["restore_purge"], restore_purge, "metric_purge")
    _eq(m["queued_users"], len(queue), "metric_queue")
    _eq(obj["result"]["queue"], sorted(queue), "result_queue")


def _inv_petition(head, recs, obj):
    f = _facts(head)
    target = f.get("target_district", "")
    affidavit = _date(f.get("affidavit_date", ""))
    _require(affidavit is not None, "fact_shape")
    valid = duplicates = 0
    seen = set()
    rows = _rows(recs)
    for row in rows:
        voter, status, district, signed = _fields(row, 4)
        signed_day = _date(signed)
        _require(signed_day is not None, "record_shape")
        bad = False
        if voter in seen:
            duplicates += 1
            bad = True
        seen.add(voter)
        if status != "active" or district != target or signed_day > affidavit:
            bad = True
        if not bad:
            valid += 1
    m = obj["metrics"]
    _eq(m["signers"], len(rows), "metric_signers")
    _eq(m["valid"], valid, "metric_valid")
    _eq(m["invalid"], len(rows) - valid, "metric_invalid")
    _eq(m["duplicates"], duplicates, "metric_duplicates")


def _syllables(word):
    low = word.casefold()
    count = len(re.findall(r"[aeiouy]+", low))
    if count > 1 and low.endswith("e") and not low.endswith(("le", "ee")):
        count -= 1
    return max(1, count)


def _inv_readability(head, recs, obj):
    f = _facts(head)
    word_cap = _int(f.get("word_cap", ""))
    grade_cap = _dec(f.get("grade_cap", ""))
    text = head.get("text", "")
    _require(word_cap is not None and grade_cap is not None and bool(text), "fact_shape")
    words = re.findall(r"[A-Za-z0-9']+", text)
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()] or [text]
    syllables = sum(_syllables(word) for word in words)
    fk = (Decimal("0.39") * Decimal(len(words)) / Decimal(len(sentences))
          + Decimal("11.8") * Decimal(syllables) / Decimal(len(words)) - Decimal("15.59"))
    fk = fk.quantize(CENT, rounding=ROUND_HALF_UP)
    advocacy = len(re.findall(r"\b(?:vote yes|vote no|must pass|shameful|disastrous|endorse|reject)\b",
                              text.casefold()))
    m = obj["metrics"]
    _eq(m["words"], len(words), "metric_words")
    _eq(m["sentences"], len(sentences), "metric_sentences")
    _eq(m["syllables"], syllables, "metric_syllables")
    _eq(m["fk_x100"], _cents(fk), "metric_fk")
    _eq(m["word_cap"], word_cap, "metric_word_cap")
    _eq(m["grade_cap_x10"], int((grade_cap * 10).quantize(ONE, rounding=ROUND_HALF_UP)), "metric_grade_cap")
    _eq(m["advocacy"], advocacy, "metric_advocacy")
    _eq(obj["result"]["fk_grade"], f"{fk:.2f}", "result_fk")


def _inv_preference(head, recs, obj):
    f = _facts(head)
    petition = _date(f.get("petition", ""))
    lookback = _int(f.get("lookback_days", ""))
    insider_days = _int(f.get("insider_days", ""))
    goods_days = _int(f.get("goods_days", ""))
    _require(None not in (petition, lookback, insider_days, goods_days), "fact_shape")
    normal_start = petition - timedelta(days=lookback)
    insider_start = petition - timedelta(days=insider_days)
    goods_start = petition - timedelta(days=goods_days)
    preference_count = insider_count = goods_count = 0
    preference_cents = 0
    rows = _rows(recs)
    for row in rows:
        _label, when, amount, insider_text = _fields(row, 4)
        when_day = _date(when)
        amount_dec = _dec(amount)
        _require(when_day is not None and amount_dec is not None, "record_shape")
        preferred = False
        if _flag(insider_text) and insider_start <= when_day <= petition:
            insider_count += 1
            preferred = True
        elif not _flag(insider_text) and normal_start <= when_day <= petition:
            preferred = True
        if goods_start <= when_day <= petition:
            goods_count += 1
        if preferred:
            preference_count += 1
            preference_cents += _cents(amount_dec)
    m = obj["metrics"]
    _eq(m["transfers"], len(rows), "metric_transfers")
    _eq(m["preference_count"], preference_count, "metric_preference_count")
    _eq(m["insider_count"], insider_count, "metric_insider")
    _eq(m["goods_503b9"], goods_count, "metric_goods")
    _eq(m["preference_cents"], preference_cents, "metric_cents")
    _eq(obj["result"]["window_90_start"], normal_start.isoformat(), "result_window_90")
    _eq(obj["result"]["window_365_start"], insider_start.isoformat(), "result_window_365")
    _eq(obj["result"]["window_20_start"], goods_start.isoformat(), "result_window_20")


def _inv_means(head, recs, obj):
    f = _facts(head)
    gross = _dec(f.get("gross_6mo", ""))
    expenses = _dec(f.get("expenses_6mo", ""))
    household = _int(f.get("household", ""))
    median = _dec(f.get("median_annual", ""))
    _require(None not in (gross, expenses, household, median), "fact_shape")
    monthly = (gross / 6).quantize(CENT, rounding=ROUND_HALF_UP)
    annual = (monthly * 12).quantize(CENT, rounding=ROUND_HALF_UP)
    expense = (expenses / 6).quantize(CENT, rounding=ROUND_HALF_UP)
    disposable = (monthly - expense).quantize(CENT, rounding=ROUND_HALF_UP)
    m = obj["metrics"]
    _eq(m["household"], household, "metric_household")
    _eq(m["gross_6mo_cents"], _cents(gross), "metric_gross")
    _eq(m["expenses_6mo_cents"], _cents(expenses), "metric_expenses")
    _eq(m["monthly_cmi_cents"], _cents(monthly), "metric_monthly")
    _eq(m["annual_cmi_cents"], _cents(annual), "metric_annual")
    _eq(m["monthly_disposable_cents"], _cents(disposable), "metric_disposable")
    _eq(m["median_annual_cents"], _cents(median), "metric_median")
    _eq(m["above_median"], 1 if annual > median else 0, "metric_above")


def _inv_bates(head, recs, obj):
    f = _facts(head)
    prefix = f.get("prefix", "")
    pad = _int(f.get("pad", ""))
    _require(pad is not None, "fact_shape")
    ranges = []
    prefix_errors = reversed_count = docs = 0
    rows = _rows(recs)
    for row in rows:
        start_raw, end_raw = _fields(row, 2)
        if not start_raw.startswith(prefix) or not end_raw.startswith(prefix):
            prefix_errors += 1
            continue
        start_digits = start_raw[len(prefix):]
        end_digits = end_raw[len(prefix):]
        if len(start_digits) != pad or len(end_digits) != pad or not start_digits.isdigit() or not end_digits.isdigit():
            prefix_errors += 1
            continue
        start_num = int(start_digits)
        end_num = int(end_digits)
        if start_num > end_num:
            reversed_count += 1
            continue
        docs += end_num - start_num + 1
        ranges.append((start_num, end_num))
    ranges.sort()
    gaps = overlaps = 0
    for index in range(1, len(ranges)):
        prev_end = ranges[index - 1][1]
        cur_start = ranges[index][0]
        if cur_start > prev_end + 1:
            gaps += 1
        elif cur_start <= prev_end:
            overlaps += 1
    m = obj["metrics"]
    _eq(m["volumes"], len(rows), "metric_volumes")
    _eq(m["docs"], docs, "metric_docs")
    _eq(m["gaps"], gaps, "metric_gaps")
    _eq(m["overlaps"], overlaps, "metric_overlaps")
    _eq(m["reversed"], reversed_count, "metric_reversed")
    _eq(m["prefix_errors"], prefix_errors, "metric_prefix")


def _inv_bayh(head, recs, obj):
    f = _facts(head)
    disclosure = _date(f.get("disclosure", ""))
    election = _date(f.get("election", ""))
    as_of = _date(obj["as_of"])
    _require(None not in (disclosure, election, as_of), "fact_shape")
    agency_due = _add_months(disclosure, 2)
    election_due = _add_years(disclosure, 2)
    filing_due = _add_years(election, 1)
    m = obj["metrics"]
    _eq(m["days_to_agency"], (agency_due - as_of).days, "metric_agency_days")
    _eq(m["days_to_election"], (election_due - as_of).days, "metric_election_days")
    _eq(m["days_to_filing"], (filing_due - as_of).days, "metric_filing_days")
    _eq(obj["result"]["agency_due"], agency_due.isoformat(), "result_agency")
    _eq(obj["result"]["election_due"], election_due.isoformat(), "result_election")
    _eq(obj["result"]["filing_due"], filing_due.isoformat(), "result_filing")


INVARIANTS = {
    "leg-api-openapi-auth-coverage": _inv_api,
    "leg-api-patent-doc-access-log": _inv_patent,
    "leg-app-privacy-xcprivacy-sync": _inv_privacy,
    "leg-appellate-record-index-qa": _inv_appellate,
    "leg-archive-wiping-audit-cert": _inv_archive,
    "leg-assignment-coc-matrix": _inv_assignment,
    "leg-audio-depo-watermark-hash": _inv_depo,
    "leg-audio-transcript-pii-align": _inv_pii,
    "leg-audit-comm-anon-vault-qa": _inv_anon,
    "leg-audit-rights-clause-check": _inv_rights,
    "leg-autorenewal-notice-calc": _inv_autorenewal,
    "leg-aws-cross-account-trust": _inv_aws,
    "leg-backup-immutability-clause": _inv_backup_clause,
    "leg-backup-ttl-redel-queue": _inv_backup_ttl,
    "leg-ballot-petition-sig-audit": _inv_petition,
    "leg-ballot-summary-readability": _inv_readability,
    "leg-bankruptcy-bar-pref-calc": _inv_preference,
    "leg-bankruptcy-means-test-122a": _inv_means,
    "leg-bates-multivol-gap-audit": _inv_bates,
    "leg-bayhdole-iedison-clock-qa": _inv_bayh,
}


def validate_runtime(case, candidate):
    """Layer 1: shape, arithmetic, task tie-outs and input grounding. No expected answer."""
    text = case.get("input") if isinstance(case, dict) else None
    _require(isinstance(text, str) and bool(text.strip()), "brief_missing")
    obj = _loads(candidate)
    if obj is None:
        _reject("output_json")
    try:
        task_id = _check_shape(obj)
        _lines, head, recs = _parse_input(text)
        _check_grounding(obj, text, head, recs, task_id)
        _check_arithmetic(obj)
        INVARIANTS[task_id](head, recs, obj)
    except Reject:
        raise
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError):
        _reject("invariant")
    return []


def check_runtime(case, candidate):
    try:
        return validate_runtime(case, candidate)
    except Reject as exc:
        return [str(exc)]


def _expected_object(case):
    raw = case.get("expected")
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _grade_common(obj, exp, task_id):
    errors = []
    if set(obj) != set(exp):
        errors.append("FIX: rule=grade_shape detail=report keys differ from the graded report")
        return errors
    for key in BASE_KEYS:
        if obj.get(key) != exp.get(key):
            if key == "task_id":
                errors.append("FIX: rule=grade_task detail=task id differs from the graded report")
            elif key in {"metrics", "inputs", "result", "findings"}:
                errors.append("FIX: rule=grade_section detail=a report section differs from the graded report")
            else:
                errors.append("FIX: rule=grade_field detail=a report field differs from the graded report")
    return errors


def _grade_api(exp, obj):
    errors = _grade_common(obj, exp, "leg-api-openapi-auth-coverage")
    m = exp.get("metrics", {})
    if m.get("protected") != m.get("paths", 0) - m.get("public", 0):
        errors.append("FIX: rule=grade_protected detail=protected paths differ from total minus public")
    if m.get("coverage_x10") != _pct_x10(m.get("secured", 0), m.get("protected", 0)):
        errors.append("FIX: rule=grade_coverage detail=coverage basis points differ from the secured share")
    return errors


def _grade_patent(exp, obj):
    errors = _grade_common(obj, exp, "leg-api-patent-doc-access-log")
    m = exp.get("metrics", {})
    if m.get("bulk", 0) + m.get("off_hours", 0) > m.get("users", 0) * 2:
        errors.append("FIX: rule=grade_export_counts detail=export flags exceed the user count")
    return errors


def _grade_privacy(exp, obj):
    errors = _grade_common(obj, exp, "leg-app-privacy-xcprivacy-sync")
    m = exp.get("metrics", {})
    if m.get("matched", 0) + m.get("missing", 0) != m.get("apple_types", 0):
        errors.append("FIX: rule=grade_privacy_apple detail=apple type counts do not tie")
    return errors


def _grade_appellate(exp, obj):
    errors = _grade_common(obj, exp, "leg-appellate-record-index-qa")
    m = exp.get("metrics", {})
    if m.get("index", 0) + m.get("missing", 0) != m.get("docket", 0):
        errors.append("FIX: rule=grade_record_index detail=index plus missing entries do not tie to the docket")
    return errors


def _grade_archive(exp, obj):
    errors = _grade_common(obj, exp, "leg-archive-wiping-audit-cert")
    m = exp.get("metrics", {})
    parts = sum(m.get(key, 0) for key in ("bucket_residual", "snapshot_residual", "index_residual", "kms_residual"))
    if m.get("residual") != parts:
        errors.append("FIX: rule=grade_residual detail=residual parts do not sum to the residual total")
    return errors


def _grade_assignment(exp, obj):
    errors = _grade_common(obj, exp, "leg-assignment-coc-matrix")
    r = exp.get("result", {})
    if r.get("assignment") not in {"consent", "notice", "free"}:
        errors.append("FIX: rule=grade_assignment detail=assignment term is outside the allowed set")
    return errors


def _grade_depo(exp, obj):
    errors = _grade_common(obj, exp, "leg-audio-depo-watermark-hash")
    m = exp.get("metrics", {})
    if m.get("valid_hashes", 0) + m.get("duplicates", 0) > m.get("recipients", 0) * 2:
        errors.append("FIX: rule=grade_depo_counts detail=watermark counts exceed the recipient count")
    return errors


def _grade_pii(exp, obj):
    errors = _grade_common(obj, exp, "leg-audio-transcript-pii-align")
    m = exp.get("metrics", {})
    if m.get("aligned", 0) + m.get("misaligned", 0) != m.get("spans", 0):
        errors.append("FIX: rule=grade_span_counts detail=aligned and misaligned spans do not tie")
    return errors


def _grade_anon(exp, obj):
    errors = _grade_common(obj, exp, "leg-audit-comm-anon-vault-qa")
    m = exp.get("metrics", {})
    if m.get("pii_exports", 0) > m.get("export_cols", 0):
        errors.append("FIX: rule=grade_pii_exports detail=pii exports exceed the exported column count")
    return errors


def _grade_rights(exp, obj):
    errors = _grade_common(obj, exp, "leg-audit-rights-clause-check")
    m = exp.get("metrics", {})
    if m.get("cost_shift") not in {0, 1} or m.get("nda_required") not in {0, 1}:
        errors.append("FIX: rule=grade_rights_flags detail=clause flags are not boolean")
    return errors


def _grade_autorenewal(exp, obj):
    errors = _grade_common(obj, exp, "leg-autorenewal-notice-calc")
    r = exp.get("result", {})
    if not ISO_RE.fullmatch(str(r.get("notice_date", ""))):
        errors.append("FIX: rule=grade_notice_date detail=notice date is not an ISO date")
    return errors


def _grade_aws(exp, obj):
    errors = _grade_common(obj, exp, "leg-aws-cross-account-trust")
    m = exp.get("metrics", {})
    if m.get("allowlisted", 0) + m.get("unknown", 0) != m.get("roles", 0):
        errors.append("FIX: rule=grade_trust_counts detail=allowlisted and unknown roles do not tie")
    return errors


def _grade_backup_clause(exp, obj):
    errors = _grade_common(obj, exp, "leg-backup-immutability-clause")
    m = exp.get("metrics", {})
    if m.get("airgap") not in {0, 1}:
        errors.append("FIX: rule=grade_airgap detail=airgap flag is not boolean")
    return errors


def _grade_backup_ttl(exp, obj):
    errors = _grade_common(obj, exp, "leg-backup-ttl-redel-queue")
    m = exp.get("metrics", {})
    if m.get("restore_purge", 0) > m.get("expired", 0):
        errors.append("FIX: rule=grade_restore_purge detail=restore purges exceed expired snapshots")
    queue = exp.get("result", {}).get("queue", [])
    if len(queue) != len(set(queue)):
        errors.append("FIX: rule=grade_queue detail=the restore purge queue repeats a user id")
    return errors


def _grade_petition(exp, obj):
    errors = _grade_common(obj, exp, "leg-ballot-petition-sig-audit")
    m = exp.get("metrics", {})
    if m.get("valid", 0) + m.get("invalid", 0) != m.get("signers", 0):
        errors.append("FIX: rule=grade_signature_counts detail=valid and invalid signers do not tie")
    return errors


def _grade_readability(exp, obj):
    errors = _grade_common(obj, exp, "leg-ballot-summary-readability")
    r = exp.get("result", {})
    if not re.fullmatch(r"-?\d+\.\d{2}", str(r.get("fk_grade", ""))):
        errors.append("FIX: rule=grade_fk detail=the readability grade is not a two-decimal string")
    return errors


def _grade_preference(exp, obj):
    errors = _grade_common(obj, exp, "leg-bankruptcy-bar-pref-calc")
    r = exp.get("result", {})
    for key in ("window_90_start", "window_365_start", "window_20_start"):
        if not ISO_RE.fullmatch(str(r.get(key, ""))):
            errors.append("FIX: rule=grade_window detail=a preference window is not an ISO date")
    return errors


def _grade_means(exp, obj):
    errors = _grade_common(obj, exp, "leg-bankruptcy-means-test-122a")
    m = exp.get("metrics", {})
    if m.get("monthly_cmi_cents", 0) * 12 != m.get("annual_cmi_cents", 0):
        errors.append("FIX: rule=grade_cmi detail=monthly income times twelve does not tie to annual income")
    return errors


def _grade_bates(exp, obj):
    errors = _grade_common(obj, exp, "leg-bates-multivol-gap-audit")
    m = exp.get("metrics", {})
    if m.get("volumes", 0) != m.get("docs", 0) and m.get("docs", 0) <= 0:
        errors.append("FIX: rule=grade_bates_docs detail=the document count is not positive")
    return errors


def _grade_bayh(exp, obj):
    errors = _grade_common(obj, exp, "leg-bayhdole-iedison-clock-qa")
    r = exp.get("result", {})
    for key in ("agency_due", "election_due", "filing_due"):
        if not ISO_RE.fullmatch(str(r.get(key, ""))):
            errors.append("FIX: rule=grade_bayh_date detail=a statutory deadline is not an ISO date")
    return errors


GRADERS = {
    "leg-api-openapi-auth-coverage": _grade_api,
    "leg-api-patent-doc-access-log": _grade_patent,
    "leg-app-privacy-xcprivacy-sync": _grade_privacy,
    "leg-appellate-record-index-qa": _grade_appellate,
    "leg-archive-wiping-audit-cert": _grade_archive,
    "leg-assignment-coc-matrix": _grade_assignment,
    "leg-audio-depo-watermark-hash": _grade_depo,
    "leg-audio-transcript-pii-align": _grade_pii,
    "leg-audit-comm-anon-vault-qa": _grade_anon,
    "leg-audit-rights-clause-check": _grade_rights,
    "leg-autorenewal-notice-calc": _grade_autorenewal,
    "leg-aws-cross-account-trust": _grade_aws,
    "leg-backup-immutability-clause": _grade_backup_clause,
    "leg-backup-ttl-redel-queue": _grade_backup_ttl,
    "leg-ballot-petition-sig-audit": _grade_petition,
    "leg-ballot-summary-readability": _grade_readability,
    "leg-bankruptcy-bar-pref-calc": _grade_preference,
    "leg-bankruptcy-means-test-122a": _grade_means,
    "leg-bates-multivol-gap-audit": _grade_bates,
    "leg-bayhdole-iedison-clock-qa": _grade_bayh,
}


def validate_grade(case, candidate):
    errors = check_runtime(case, candidate)
    if errors:
        return errors
    task_id = case.get("task_id")
    expected = _expected_object(case)
    if task_id not in TASK_IDS:
        task_id = expected.get("task_id") if isinstance(expected, dict) else None
    if task_id not in TASK_IDS:
        return ["FIX: rule=grade_task detail=the case has no supported task id"]
    if expected is None:
        return ["FIX: rule=grade_expected detail=the case has no parseable graded report"]
    obj = _loads(candidate)
    if obj is None:
        return ["FIX: rule=grade_shape detail=the report is not one JSON object"]
    return GRADERS[task_id](expected, obj)


def check_grade(case, candidate):
    return not validate_grade(case, candidate)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check one legal or privacy audit report.")
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: rule=phase detail=choose runtime or grade")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        candidate = Path(args.output).read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        print("FIX: rule=case_file detail=the case or report file cannot be read")
        return 1
    if not isinstance(case, dict):
        print("FIX: rule=case_shape detail=the case is not one JSON object")
        return 1
    errors = check_runtime(case, candidate) if phase == "runtime" else validate_grade(case, candidate)
    if errors:
        print("\n".join(errors))
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
