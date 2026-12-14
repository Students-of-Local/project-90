#!/usr/bin/env python3
"""Deterministic renderer for twenty sales, commerce and product-ops briefs.

Reads one two-key copier card, dispatches on task_id to a dedicated Decimal solver, and prints
one canonical compact JSON result with a deterministic proof digest. Pure standard library,
read-only, no network.
"""
import hashlib
import json
import math
import re
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

getcontext().prec = 40

# === SHARED-CORE-START ===
TASK_IDS = (
    "cx-sdr-activity-cap-audit",
    "cx-sdr-ae-handoff-gate-check",
    "cx-sdr-sql-bounty-reconcile",
    "cx-se-poc-criteria-scorecard",
    "cx-search-ndcg-mrr-eval",
    "cx-seat-reduce-commit-check",
    "cx-semver-commit-bump-check",
    "cx-serp-title-pixel-width-qa",
    "cx-services-vs-arr-comm-math",
    "cx-session-30m-split-calc",
    "cx-shelf-tag-print-batch-lint",
    "cx-shipped-feature-notify-list",
    "cx-shipped-flag-doc-gap-qa",
    "cx-shipping-address-carrier-gate",
    "cx-shoe-size-us-eu-cm-map",
    "cx-shopify-metafield-csv-lint",
    "cx-shopify-payout-reconcile",
    "cx-shownotes-link-sponsor-qa",
    "cx-site-migration-redirect-qa",
    "cx-site-search-zero-result-map",
)

CUE = {
    "cx-sdr-activity-cap-audit": "SDR activity cap audit",
    "cx-sdr-ae-handoff-gate-check": "AE handoff gate check",
    "cx-sdr-sql-bounty-reconcile": "SQL bounty reconciliation",
    "cx-se-poc-criteria-scorecard": "POC pass scorecard",
    "cx-search-ndcg-mrr-eval": "Search NDCG MRR eval",
    "cx-seat-reduce-commit-check": "Seat reduction commit check",
    "cx-semver-commit-bump-check": "SemVer commit bump check",
    "cx-serp-title-pixel-width-qa": "SERP title pixel QA",
    "cx-services-vs-arr-comm-math": "Services ARR commission math",
    "cx-session-30m-split-calc": "Session 30m split calc",
    "cx-shelf-tag-print-batch-lint": "Shelf tag print lint",
    "cx-shipped-feature-notify-list": "Shipped feature notify list",
    "cx-shipped-flag-doc-gap-qa": "GA flag doc gap",
    "cx-shipping-address-carrier-gate": "Carrier address gate",
    "cx-shoe-size-us-eu-cm-map": "Shoe size grid map",
    "cx-shopify-metafield-csv-lint": "Shopify metafield CSV lint",
    "cx-shopify-payout-reconcile": "Payout bank reconcile",
    "cx-shownotes-link-sponsor-qa": "Show notes sponsor QA",
    "cx-site-migration-redirect-qa": "Site migration redirect QA",
    "cx-site-search-zero-result-map": "Site search zero-result map",
}

PARAM_LABEL = {
    "cx-sdr-activity-cap-audit": "sdr_caps",
    "cx-sdr-ae-handoff-gate-check": "sql_gate",
    "cx-sdr-sql-bounty-reconcile": "bounty_rule",
    "cx-se-poc-criteria-scorecard": "poc_weights",
    "cx-search-ndcg-mrr-eval": "rank_cut",
    "cx-seat-reduce-commit-check": "seat_terms",
    "cx-semver-commit-bump-check": "release_tag",
    "cx-serp-title-pixel-width-qa": "serp_px",
    "cx-services-vs-arr-comm-math": "comp_rates",
    "cx-session-30m-split-calc": "session_gap",
    "cx-shelf-tag-print-batch-lint": "shelf_pos",
    "cx-shipped-feature-notify-list": "notify_plan",
    "cx-shipped-flag-doc-gap-qa": "flag_launch",
    "cx-shipping-address-carrier-gate": "carrier_rules",
    "cx-shoe-size-us-eu-cm-map": "size_grid",
    "cx-shopify-metafield-csv-lint": "shopify_limits",
    "cx-shopify-payout-reconcile": "payout",
    "cx-shownotes-link-sponsor-qa": "episode_brief",
    "cx-site-migration-redirect-qa": "migration_rule",
    "cx-site-search-zero-result-map": "catalog_map",
}

DATA_LABEL = {
    "cx-sdr-activity-cap-audit": "rep_logs",
    "cx-sdr-ae-handoff-gate-check": "sql_rows",
    "cx-sdr-sql-bounty-reconcile": "opp_rows",
    "cx-se-poc-criteria-scorecard": "poc_rows",
    "cx-search-ndcg-mrr-eval": "query_rows",
    "cx-seat-reduce-commit-check": "seat_reqs",
    "cx-semver-commit-bump-check": "commit_rows",
    "cx-serp-title-pixel-width-qa": "page_rows",
    "cx-services-vs-arr-comm-math": "deal_rows",
    "cx-session-30m-split-calc": "event_rows",
    "cx-shelf-tag-print-batch-lint": "tag_rows",
    "cx-shipped-feature-notify-list": "vote_rows",
    "cx-shipped-flag-doc-gap-qa": "flag_rows",
    "cx-shipping-address-carrier-gate": "ship_rows",
    "cx-shoe-size-us-eu-cm-map": "size_rows",
    "cx-shopify-metafield-csv-lint": "import_rows",
    "cx-shopify-payout-reconcile": "payout_txs",
    "cx-shownotes-link-sponsor-qa": "chapter_rows",
    "cx-site-migration-redirect-qa": "legacy_rows",
    "cx-site-search-zero-result-map": "zero_rows",
}

PARAM_NAMES = {
    "cx-sdr-activity-cap-audit": ("min_calls", "min_emails", "week_cap"),
    "cx-sdr-ae-handoff-gate-check": ("min_fit",),
    "cx-sdr-sql-bounty-reconcile": ("window_days", "bounty_cents"),
    "cx-se-poc-criteria-scorecard": ("a", "b", "c", "pass"),
    "cx-search-ndcg-mrr-eval": ("k",),
    "cx-seat-reduce-commit-check": ("floor", "seats", "renewal"),
    "cx-semver-commit-bump-check": ("prior", "proposed"),
    "cx-serp-title-pixel-width-qa": ("title_px", "desc_px"),
    "cx-services-vs-arr-comm-math": ("arr_pct", "ps_pct"),
    "cx-session-30m-split-calc": ("gap_s",),
    "cx-shelf-tag-print-batch-lint": ("active_cents", "unit_qty"),
    "cx-shipped-feature-notify-list": ("epics", "csm"),
    "cx-shipped-flag-doc-gap-qa": ("stage",),
    "cx-shipping-address-carrier-gate": ("max_len",),
    "cx-shoe-size-us-eu-cm-map": ("tol_cm",),
    "cx-shopify-metafield-csv-lint": ("max_opts", "max_variants"),
    "cx-shopify-payout-reconcile": ("bank_cents", "fee_pct", "fee_fixed"),
    "cx-shownotes-link-sponsor-qa": ("duration_s", "code"),
    "cx-site-migration-redirect-qa": ("require",),
    "cx-site-search-zero-result-map": ("min_hits", "active"),
}

DATA_WIDTH = {
    "cx-sdr-activity-cap-audit": 4,
    "cx-sdr-ae-handoff-gate-check": 5,
    "cx-sdr-sql-bounty-reconcile": 4,
    "cx-se-poc-criteria-scorecard": 5,
    "cx-search-ndcg-mrr-eval": 3,
    "cx-seat-reduce-commit-check": 3,
    "cx-semver-commit-bump-check": 3,
    "cx-serp-title-pixel-width-qa": 3,
    "cx-services-vs-arr-comm-math": 3,
    "cx-session-30m-split-calc": 2,
    "cx-shelf-tag-print-batch-lint": 4,
    "cx-shipped-feature-notify-list": 4,
    "cx-shipped-flag-doc-gap-qa": 4,
    "cx-shipping-address-carrier-gate": 4,
    "cx-shoe-size-us-eu-cm-map": 5,
    "cx-shopify-metafield-csv-lint": 5,
    "cx-shopify-payout-reconcile": 4,
    "cx-shownotes-link-sponsor-qa": 3,
    "cx-site-migration-redirect-qa": 4,
    "cx-site-search-zero-result-map": 3,
}

def _label_key(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


TASK_SIGNATURES = {
    task: frozenset({"entity", "date", _label_key(PARAM_LABEL[task]), _label_key(DATA_LABEL[task])})
    for task in TASK_IDS
}
SIGNATURE = TASK_SIGNATURES

_LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]{0,31})\s*[:=]\s*(.*)$")
_ENTITY_RE = re.compile(r"^Entity\s*[:=]\s*(.+?)\s*\|\s*Date\s*[:=]\s*(\d{4}-\d{2}-\d{2})$", re.I)
_BARE_ENTITY_RE = re.compile(r"^([^|]+?)\s*\|\s*(?:Date\s*[:=]\s*)?(\d{4}-\d{2}-\d{2})$", re.I)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_RE = re.compile(r"^-?\d+$")
_SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_HHMM_RE = re.compile(r"^(\d{2}):(\d{2})$")
_HHMMSS_RE = re.compile(r"^(\d{1,2}):([0-5]\d)$")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""


def _fail(message):
    raise SkillError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().lower()).strip()


def _clean(raw):
    line = str(raw).strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    if line.startswith("\u2022 "):
        line = line[2:].strip()
    return line


_CUE_INDEX = {_norm(CUE[task]): task for task in TASK_IDS}
_TASK_INDEX = {_norm(task): task for task in TASK_IDS}
_PARAM_LABELS = frozenset(_label_key(PARAM_LABEL[task]) for task in TASK_IDS)
_DATA_LABELS = frozenset(_label_key(DATA_LABEL[task]) for task in TASK_IDS)
_VALUE_LABELS = _PARAM_LABELS | _DATA_LABELS
_BRIEF_LABELS = frozenset({"task", "entity", "date"}) | _VALUE_LABELS


def _set_entity_date(found, entity, day):
    if "entity" in found or "date" in found:
        _fail("remove the duplicate Entity or Date label")
    found["entity"] = entity
    found["date"] = day


def _join_value(value, addition):
    value = value.rstrip()
    if not value.endswith((";", "|")):
        value += "; "
    return value + addition


def _dec(raw, label):
    try:
        return Decimal(str(raw).strip())
    except Exception:
        _fail("bad " + label)


def _int(raw, label):
    text = str(raw).strip()
    if not _INT_RE.fullmatch(text):
        _fail("bad " + label)
    return int(text)


def _q(value, places=4):
    quant = Decimal(1).scaleb(-places)
    out = Decimal(value).quantize(quant, rounding=ROUND_HALF_UP)
    if out == 0:
        out = abs(out)
    return out


def _fmt(value, places=4):
    return format(_q(value, places), "f")


def _pct(numerator, denominator, places=2):
    if denominator == 0:
        _fail("a percentage needs a nonzero count")
    return _fmt(Decimal(numerator) * Decimal(100) / Decimal(denominator), places)


def _iso(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail("bad " + label)


def _flex_day(text, base, label):
    raw = str(text).strip()
    if _DATE_RE.fullmatch(raw):
        return _iso(raw, label)
    match = re.fullmatch(r"(\d{2})-(\d{2})", raw)
    if match is None:
        _fail("bad " + label)
    try:
        return date(base.year, int(match.group(1)), int(match.group(2)))
    except ValueError:
        _fail("bad " + label)


def _true_flag(raw):
    text = str(raw).strip().lower()
    if text in ("1", "yes", "y", "true"):
        return True
    if text in ("0", "no", "n", "false"):
        return False
    _fail("bad flag")


def _sections(lines):
    found = {}
    last = None
    for raw in lines:
        for piece in str(raw).splitlines():
            text = _clean(piece)
            if not text:
                continue
            match = _ENTITY_RE.match(text)
            if match is not None:
                _set_entity_date(found, match.group(1).strip(), match.group(2).strip())
                last = "entity"
                continue
            match = _LABEL_RE.match(text)
            if match is not None:
                label = _norm(match.group(1))
                value = match.group(2).strip()
                if not value:
                    continue
                if label in ("task id", "taskid"):
                    if "task id" in found:
                        _fail("remove the duplicate task id label")
                    found["task id"] = value
                    continue
                if label == "entity":
                    pair = _BARE_ENTITY_RE.match(value)
                    if pair is not None:
                        _set_entity_date(found, pair.group(1).strip(), pair.group(2).strip())
                        last = "entity"
                        continue
                if label not in _BRIEF_LABELS and last in _VALUE_LABELS:
                    addition = label + "=" + value if last in _PARAM_LABELS else text
                    found[last] = _join_value(found[last], addition)
                    continue
                if label in found:
                    _fail("remove the duplicate " + label + " label")
                found[label] = value
                last = label
                continue
            pair = _BARE_ENTITY_RE.match(text)
            if pair is not None and "entity" not in found and "date" not in found and last not in _VALUE_LABELS:
                _set_entity_date(found, pair.group(1).strip(), pair.group(2).strip())
                last = "entity"
                continue
            key = _norm(text)
            if key in _CUE_INDEX or key in _TASK_INDEX:
                if "task" in found:
                    _fail("remove the duplicate task label")
                found["task"] = CUE[_CUE_INDEX[key]] if key in _CUE_INDEX else _TASK_INDEX[key]
                last = "task"
                continue
            if last in _VALUE_LABELS:
                found[last] = _join_value(found[last], text)
    return found


def parse_brief(task, lines):
    sections = _sections(lines)
    cue = sections.pop("task", None)
    if cue is None:
        cue = sections.pop("task id", None)
    else:
        sections.pop("task id", None)
    if cue is not None:
        if cue == task or _norm(cue) in (_norm(task), _norm(CUE[task])):
            cue = CUE[task]
        else:
            others = [
                other
                for other in TASK_IDS
                if other != task and (cue == other or _norm(cue) in (_norm(other), _norm(CUE[other])))
            ]
            if len(others) == 1:
                _fail("copied lines match " + others[0] + " keys, set task_id to " + others[0])
            cue = CUE[task]
    else:
        cue = CUE[task]
    signature = frozenset(sections)
    if signature != TASK_SIGNATURES[task]:
        others = [other for other in TASK_IDS if other != task and TASK_SIGNATURES[other] == signature]
        if len(others) == 1:
            _fail("copied lines match " + others[0] + " keys, set task_id to " + others[0])
        _fail("the copied lines do not match this task's key signature")
    entity = sections["entity"]
    if not 1 <= len(entity) <= 64 or "|" in entity:
        _fail("every entity must be one short name")
    if not all(32 <= ord(ch) < 127 for ch in entity):
        _fail("every copied value must be plain ASCII")
    stamp = _iso(sections["date"], "date")
    params = _parse_params(sections[_label_key(PARAM_LABEL[task])], task)
    records = _parse_records(sections[_label_key(DATA_LABEL[task])], DATA_WIDTH[task])
    return {
        "task": task,
        "entity": entity,
        "date": stamp.isoformat(),
        "params": params,
        "records": records,
        "cue": cue,
    }


def _parse_params(text, task):
    params = {}
    for token in re.split(r"[;|]+", str(text)):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            _fail("every parameter must be name=value")
        name, value = token.split("=", 1)
        name = name.strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in params:
            _fail("remove the duplicate parameter name")
        params[name] = int(value) if _INT_RE.fullmatch(value.strip()) else value.strip()
    if set(params) != set(PARAM_NAMES[task]):
        _fail("use exactly the parameter names this task declares")
    return params


def _parse_records(text, width):
    records = []
    for part in str(text).split(";"):
        piece = part.strip()
        if not piece:
            continue
        fields = [field.strip() for field in piece.split("|")]
        if len(fields) != width or any(not field for field in fields):
            _fail("every data record must hold exactly " + str(width) + " fields")
        records.append(tuple(fields))
    if not 1 <= len(records) <= 12:
        _fail("the brief data line must hold between one and twelve records")
    return records


def _rows_of(result):
    return result.get("rows") if isinstance(result.get("rows"), list) else []


# ---------------------------------------------------------------- 1. sdr activity


def _solve_sdr(doc):
    p = doc["params"]
    min_calls = int(p["min_calls"])
    min_emails = int(p["min_emails"])
    week_cap = int(p["week_cap"])
    if min_calls <= 0 or min_emails <= 0 or week_cap <= 0:
        _fail("the sdr targets and caps must be positive")
    rows = []
    counts = {"reps": 0, "ok": 0, "under": 0, "over_cap": 0}
    totals = {"calls": 0, "emails": 0}
    for rep, calls_raw, emails_raw, touches_raw in doc["records"]:
        calls = _int(calls_raw, "rep calls")
        emails = _int(emails_raw, "rep emails")
        touches = _int(touches_raw, "domain touches")
        if min(calls, emails, touches) < 0:
            _fail("activity counts must not be negative")
        calls_ok = calls >= min_calls
        emails_ok = emails >= min_emails
        cap_ok = touches <= week_cap
        status = "over_cap" if not cap_ok else ("under" if not (calls_ok and emails_ok) else "ok")
        counts["reps"] += 1
        counts[status] += 1
        totals["calls"] += calls
        totals["emails"] += emails
        rows.append({
            "rep": rep,
            "calls": calls,
            "emails": emails,
            "domain_touches": touches,
            "calls_ok": calls_ok,
            "emails_ok": emails_ok,
            "cap_ok": cap_ok,
            "status": status,
        })
    result = {"rows": rows, "counts": counts, "totals": totals}
    tie = {
        "status_partition": counts["ok"] + counts["under"] + counts["over_cap"] == counts["reps"],
        "call_sum": sum(row["calls"] for row in rows) == totals["calls"],
        "cap_rule": all(row["cap_ok"] == (row["domain_touches"] <= week_cap) for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 2. ae handoff


def _solve_handoff(doc):
    min_fit = int(doc["params"]["min_fit"])
    if not 0 <= min_fit <= 100:
        _fail("min_fit must be between 0 and 100")
    rows = []
    counts = {"sqls": 0, "accepted": 0, "blocked": 0}
    reasons = {"pain": 0, "title": 0, "meeting": 0, "fit": 0}
    for sql, pain_raw, title_raw, meeting_raw, fit_raw in doc["records"]:
        pain = _true_flag(pain_raw)
        title = _true_flag(title_raw)
        meeting = _true_flag(meeting_raw)
        fit = _int(fit_raw, "icp fit")
        if not 0 <= fit <= 100:
            _fail("icp fit must be between 0 and 100")
        missing = []
        if not pain:
            missing.append("pain")
        if not title:
            missing.append("title")
        if not meeting:
            missing.append("meeting")
        if fit < min_fit:
            missing.append("fit")
        status = "blocked" if missing else "accepted"
        counts["sqls"] += 1
        counts[status] += 1
        for code in missing:
            reasons[code] += 1
        rows.append({"id": sql, "missing": missing, "fit": fit, "status": status})
    result = {"rows": rows, "counts": counts, "reasons": reasons}
    tie = {
        "status_partition": counts["accepted"] + counts["blocked"] == counts["sqls"],
        "missing_rule": all((row["status"] == "blocked") == bool(row["missing"]) for row in rows),
        "fit_rule": all(row["status"] == "blocked" or row["fit"] >= min_fit for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 3. sql bounty


def _solve_bounty(doc):
    p = doc["params"]
    window = int(p["window_days"])
    bounty = int(p["bounty_cents"])
    if window < 0 or bounty <= 0:
        _fail("the bounty window or cents are out of range")
    base = _iso(doc["date"], "date")
    rows = []
    counts = {"opps": 0, "paid": 0, "duplicate": 0, "late": 0}
    paid_accounts = []
    total = 0
    for opp, account, created_raw, accepted_raw in doc["records"]:
        created = _flex_day(created_raw, base, "created date")
        accepted = _flex_day(accepted_raw, base, "accepted date")
        days = (accepted - created).days
        if days < 0:
            _fail("an acceptance date must not precede its creation date")
        within = days <= window
        if not within:
            status = "late"
        elif account in paid_accounts:
            status = "duplicate"
        else:
            status = "paid"
            paid_accounts.append(account)
            total += bounty
        counts["opps"] += 1
        counts[status] += 1
        rows.append({"id": opp, "account": account, "days": days, "within": within, "status": status})
    result = {
        "rows": rows,
        "counts": counts,
        "accounts": sorted(paid_accounts),
        "bounty_cents": total,
    }
    tie = {
        "status_partition": counts["paid"] + counts["duplicate"] + counts["late"] == counts["opps"],
        "bounty_rule": total == counts["paid"] * bounty,
        "account_rule": len(paid_accounts) == counts["paid"],
    }
    return result, tie


# ---------------------------------------------------------------- 4. poc scorecard


def _solve_poc(doc):
    p = doc["params"]
    weights = [int(p["a"]), int(p["b"]), int(p["c"])]
    threshold = int(p["pass"])
    if sum(weights) != 100 or any(weight < 0 for weight in weights) or not 0 <= threshold <= 100:
        _fail("the poc weights must sum to 100 and the pass mark must be 0 to 100")
    base = _iso(doc["date"], "date")
    rows = []
    counts = {"pocs": 0, "pass": 0, "fail": 0, "signed": 0, "win": 0, "loss": 0, "open": 0}
    for poc, score_raw, start_raw, signoff_raw, outcome in doc["records"]:
        parts = score_raw.split(",")
        if len(parts) != 3:
            _fail("every poc must carry three criteria scores")
        scores = [_int(part, "criterion score") for part in parts]
        if any(score < 0 or score > 100 for score in scores):
            _fail("every criterion score must be between 0 and 100")
        weighted = sum(score * weight for score, weight in zip(scores, weights))
        score = _fmt(Decimal(weighted) / Decimal(100), 2)
        passed = Decimal(score) >= Decimal(threshold)
        start = _flex_day(start_raw, base, "poc start date")
        if signoff_raw.lower() == "none":
            signed = False
            days = None
            signed_day = "none"
        else:
            signoff = _flex_day(signoff_raw, base, "signoff date")
            days = (signoff - start).days
            if days < 0:
                _fail("a signoff date must not precede its poc start")
            signed = True
            signed_day = signoff.isoformat()
        if outcome not in ("win", "loss", "open"):
            _fail("every poc outcome must be win, loss or open")
        counts["pocs"] += 1
        counts["pass" if passed else "fail"] += 1
        counts["signed"] += 1 if signed else 0
        counts[outcome] += 1
        rows.append({
            "id": poc,
            "scores": scores,
            "score": score,
            "pass": passed,
            "signed": signed,
            "signoff": signed_day,
            "days": days,
            "outcome": outcome,
        })
    decided = counts["win"] + counts["loss"]
    result = {
        "rows": rows,
        "counts": counts,
        "win_rate": _pct(counts["win"], decided, 2) if decided else "0.00",
    }
    tie = {
        "weight_sum": sum(weights) == 100,
        "score_rule": all(
            Decimal(row["score"]) == Decimal(sum(s * w for s, w in zip(row["scores"], weights))) / Decimal(100)
            for row in rows
        ),
        "status_partition": counts["pass"] + counts["fail"] == counts["pocs"],
        "signed_rule": counts["signed"] == sum(1 for row in rows if row["signed"]),
    }
    return result, tie


# ---------------------------------------------------------------- 5. ndcg and mrr


def _solve_ndcg(doc):
    k = int(doc["params"]["k"])
    if k <= 0:
        _fail("the rank cut must be positive")
    rows = []
    ndcg_values = []
    mrr_values = []
    counts = {"queries": 0, "relevant": 0}
    for query, results_raw, gains_raw in doc["records"]:
        results = [part.strip() for part in results_raw.split(",") if part.strip()]
        gains = [_int(part, "relevance gain") for part in gains_raw.split(",")]
        if len(results) != len(gains) or not results:
            _fail("every query needs one gain per ranked result")
        if any(gain < 0 for gain in gains):
            _fail("relevance gains must not be negative")
        cut = min(k, len(gains))
        dcg = sum(
            (Decimal(2) ** gain - Decimal(1)) / Decimal(str(math.log2(index + 2)))
            for index, gain in enumerate(gains[:cut])
        )
        ideal = sum(
            (Decimal(2) ** gain - Decimal(1)) / Decimal(str(math.log2(index + 2)))
            for index, gain in enumerate(sorted(gains, reverse=True)[:cut])
        )
        ndcg = dcg / ideal if ideal > 0 else Decimal(0)
        first = next((index + 1 for index, gain in enumerate(gains[:k]) if gain > 0), 0)
        mrr = Decimal(1) / Decimal(first) if first else Decimal(0)
        ndcg_values.append(ndcg)
        mrr_values.append(mrr)
        counts["queries"] += 1
        counts["relevant"] += 1 if first else 0
        rows.append({
            "query": query,
            "ndcg": _fmt(ndcg, 4),
            "mrr": _fmt(mrr, 4),
            "first_rel": first,
            "dcg": _fmt(dcg, 4),
            "idcg": _fmt(ideal, 4),
        })
    count = len(rows)
    result = {
        "rows": rows,
        "counts": counts,
        "macro_ndcg": _fmt(sum(ndcg_values) / Decimal(count), 4) if count else "0.0000",
        "macro_mrr": _fmt(sum(mrr_values) / Decimal(count), 4) if count else "0.0000",
    }
    tie = {
        "ndcg_bound": all(Decimal(row["ndcg"]) <= Decimal(1) for row in rows),
        "idcg_bound": all(Decimal(row["dcg"]) <= Decimal(row["idcg"]) for row in rows),
        "macro_tie": count == counts["queries"],
    }
    return result, tie


# ---------------------------------------------------------------- 6. seat reduction


def _solve_seat(doc):
    p = doc["params"]
    floor = int(p["floor"])
    seats = int(p["seats"])
    renewal = _iso(p["renewal"], "renewal date")
    if floor <= 0 or seats < floor:
        _fail("the contracted seats must be at least the seat floor")
    base = _iso(doc["date"], "date")
    rows = []
    counts = {"requests": 0, "allowed": 0, "below_floor": 0, "before_renewal": 0, "increase": 0}
    for req, requested_raw, effective_raw in doc["records"]:
        requested = _int(requested_raw, "requested seats")
        effective = _flex_day(effective_raw, base, "effective date")
        reduction = seats - requested
        if requested < floor:
            status = "below_floor"
        elif requested > seats:
            status = "increase"
        elif effective < renewal:
            status = "before_renewal"
        else:
            status = "allowed"
        counts["requests"] += 1
        counts[status] += 1
        rows.append({
            "id": req,
            "requested": requested,
            "reduction": reduction,
            "effective": effective.isoformat(),
            "status": status,
        })
    result = {"rows": rows, "counts": counts, "max_allowed": seats - floor}
    tie = {
        "status_partition": (
            counts["allowed"] + counts["below_floor"] + counts["before_renewal"] + counts["increase"]
            == counts["requests"]
        ),
        "reduction_rule": all(row["reduction"] == seats - row["requested"] for row in rows),
        "floor_rule": all(row["status"] != "below_floor" or row["requested"] < floor for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 7. semver bump


def _solve_semver(doc):
    p = doc["params"]
    prior = _SEMVER_RE.fullmatch(str(p["prior"]).strip())
    proposed = str(p["proposed"]).strip()
    if prior is None or _SEMVER_RE.fullmatch(proposed) is None:
        _fail("prior and proposed must be three-part semver values")
    major, minor, patch = (int(part) for part in prior.groups())
    counts = {"commits": 0, "feat": 0, "fix": 0, "breaking": 0, "other": 0}
    for sha, kind, breaking_raw in doc["records"]:
        breaking = _true_flag(breaking_raw)
        counts["commits"] += 1
        counts["breaking"] += 1 if breaking else 0
        if kind in ("feat", "fix"):
            counts[kind] += 1
        elif not breaking:
            counts["other"] += 1
    if counts["breaking"]:
        bump = "major"
        expected = "%d.0.0" % (major + 1)
    elif counts["feat"]:
        bump = "minor"
        expected = "%d.%d.0" % (major, minor + 1)
    else:
        bump = "patch"
        expected = "%d.%d.%d" % (major, minor, patch + 1)
    result = {
        "bump": bump,
        "prior": p["prior"],
        "expected": expected,
        "proposed": proposed,
        "matches": expected == proposed,
        "counts": counts,
    }
    tie = {
        "bump_rule": (bump == "major") == (counts["breaking"] > 0),
        "count_sum": counts["commits"] == len(doc["records"]),
        "match_rule": result["matches"] == (expected == proposed),
    }
    return result, tie


# ---------------------------------------------------------------- 8. serp pixel width

_GLYPH = {}
_UPPER = {
    "A": .667, "B": .667, "C": .722, "D": .722, "E": .667, "F": .611, "G": .778,
    "H": .722, "I": .278, "J": .500, "K": .667, "L": .556, "M": .833, "N": .722,
    "O": .778, "P": .667, "Q": .778, "R": .722, "S": .667, "T": .611, "U": .722,
    "V": .667, "W": .944, "X": .667, "Y": .667, "Z": .611,
}
_LOWER = {
    "a": .556, "b": .556, "c": .500, "d": .556, "e": .556, "f": .278, "g": .556,
    "h": .556, "i": .222, "j": .222, "k": .500, "l": .222, "m": .833, "n": .556,
    "o": .556, "p": .556, "q": .556, "r": .333, "s": .500, "t": .278, "u": .556,
    "v": .500, "w": .722, "x": .500, "y": .500, "z": .500,
}
for _char, _width in {**_UPPER, **_LOWER}.items():
    _GLYPH[_char] = Decimal(str(_width))
for _char in "0123456789":
    _GLYPH[_char] = Decimal("0.556")
for _char, _width in {
    " ": .278, ".": .278, ",": .278, "-": .333, "?": .556, "!": .278, ":": .278,
    ";": .278, "/": .278, "(": .333, ")": .333, "&": .667, "'": .191,
}.items():
    _GLYPH[_char] = Decimal(str(_width))


def _text_px(text, size):
    total = sum((_GLYPH.get(char, Decimal("0.556")) for char in text), Decimal(0))
    return int((total * Decimal(size)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _solve_serp(doc):
    p = doc["params"]
    title_cap = int(p["title_px"])
    desc_cap = int(p["desc_px"])
    if title_cap <= 0 or desc_cap <= 0:
        _fail("the serp pixel caps must be positive")
    rows = []
    counts = {"pages": 0, "ok": 0, "long_title": 0, "long_desc": 0, "missing_title": 0, "missing_desc": 0}
    for page, title, desc in doc["records"]:
        title_px = 0 if title.lower() == "none" else _text_px(title, 20)
        desc_px = 0 if desc.lower() == "none" else _text_px(desc, 14)
        title_ok = title.lower() != "none" and title_px <= title_cap
        desc_ok = desc.lower() != "none" and desc_px <= desc_cap
        if title.lower() == "none":
            status = "missing_title"
        elif title_px > title_cap:
            status = "long_title"
        elif desc.lower() == "none":
            status = "missing_desc"
        elif desc_px > desc_cap:
            status = "long_desc"
        else:
            status = "ok"
        counts["pages"] += 1
        counts[status] += 1
        rows.append({
            "page": page,
            "title_px": title_px,
            "desc_px": desc_px,
            "title_ok": title_ok,
            "desc_ok": desc_ok,
            "status": status,
        })
    result = {"rows": rows, "counts": counts}
    tie = {
        "title_rule": all(row["title_ok"] == (row["title_px"] <= title_cap and row["title_px"] > 0) for row in rows),
        "status_partition": (
            counts["ok"] + counts["long_title"] + counts["long_desc"] + counts["missing_title"] + counts["missing_desc"]
            == counts["pages"]
        ),
        "px_nonneg": all(row["title_px"] >= 0 and row["desc_px"] >= 0 for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 9. commission


def _solve_comm(doc):
    p = doc["params"]
    arr_rate = _dec(p["arr_pct"], "arr rate")
    ps_rate = _dec(p["ps_pct"], "ps rate")
    if not 0 <= arr_rate <= 100 or not 0 <= ps_rate <= 100:
        _fail("the commission rates must be 0 to 100")
    rows = []
    totals = {"arr_cents": 0, "ps_cents": 0, "arr_comm_cents": 0, "ps_comm_cents": 0, "comm_cents": 0}
    for deal, arr_raw, ps_raw in doc["records"]:
        arr = _int(arr_raw, "arr cents")
        ps = _int(ps_raw, "ps cents")
        if arr < 0 or ps < 0:
            _fail("deal amounts must not be negative")
        arr_comm = int(_q(Decimal(arr) * arr_rate / Decimal(100), 0))
        ps_comm = int(_q(Decimal(ps) * ps_rate / Decimal(100), 0))
        rows.append({
            "id": deal,
            "arr_cents": arr,
            "ps_cents": ps,
            "arr_comm_cents": arr_comm,
            "ps_comm_cents": ps_comm,
            "comm_cents": arr_comm + ps_comm,
        })
        totals["arr_cents"] += arr
        totals["ps_cents"] += ps
        totals["arr_comm_cents"] += arr_comm
        totals["ps_comm_cents"] += ps_comm
        totals["comm_cents"] += arr_comm + ps_comm
    result = {"rows": rows, "totals": totals}
    tie = {
        "comm_rule": all(row["comm_cents"] == row["arr_comm_cents"] + row["ps_comm_cents"] for row in rows),
        "arr_sum": sum(row["arr_cents"] for row in rows) == totals["arr_cents"],
        "total_rule": totals["comm_cents"] == totals["arr_comm_cents"] + totals["ps_comm_cents"],
    }
    return result, tie


# ---------------------------------------------------------------- 10. sessions


def _clock(raw):
    text = str(raw).strip()
    match = _HHMM_RE.fullmatch(text) or re.fullmatch(r"(\d{2})(\d{2})", text)
    if match is None:
        _fail("every event time must be HH:MM")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        _fail("every event time must be a real clock time")
    return hour * 3600 + minute * 60


def _clock_text(seconds):
    return "%02d:%02d" % (seconds // 3600, (seconds % 3600) // 60)


def _solve_session(doc):
    gap = int(doc["params"]["gap_s"])
    if gap <= 0:
        _fail("the session gap must be positive")
    events = []
    for user, raw in doc["records"]:
        events.append((user, _clock(raw)))
    by_user = {}
    for user, seconds in events:
        by_user.setdefault(user, []).append(seconds)
    sessions = []
    for user in sorted(by_user):
        times = sorted(by_user[user])
        current = None
        for seconds in times:
            if current is None or seconds - current["end"] > gap:
                current = {
                    "user": user,
                    "index": len(sessions) + 1,
                    "events": 0,
                    "start": seconds,
                    "end": seconds,
                    "duration_s": 0,
                }
                sessions.append(current)
            current["events"] += 1
            current["end"] = seconds
            current["duration_s"] = current["end"] - current["start"]
    rows = [
        {
            "user": row["user"],
            "index": row["index"],
            "events": row["events"],
            "start": _clock_text(row["start"]),
            "end": _clock_text(row["end"]),
            "duration_s": row["duration_s"],
        }
        for row in sessions
    ]
    counts = {"events": len(events), "users": len(by_user), "sessions": len(rows)}
    result = {"sessions": rows, "counts": counts, "longest_s": max((row["duration_s"] for row in rows), default=0)}
    tie = {
        "event_sum": sum(row["events"] for row in rows) == counts["events"],
        "session_min": counts["sessions"] >= counts["users"],
        "duration_rule": all(
            _clock(row["end"]) - _clock(row["start"]) == row["duration_s"] for row in rows
        ),
    }
    return result, tie


# ---------------------------------------------------------------- 11. shelf tags


def _ean8_ok(code):
    text = str(code).strip()
    if not re.fullmatch(r"\d{8}", text):
        return False
    total = sum(int(digit) * (3 if index % 2 == 0 else 1) for index, digit in enumerate(text[:7]))
    return (10 - total % 10) % 10 == int(text[7])


def _solve_shelf(doc):
    p = doc["params"]
    active = int(p["active_cents"])
    unit_qty = int(p["unit_qty"])
    if active < 0 or unit_qty <= 0:
        _fail("the active price or unit quantity is out of range")
    stamp = _iso(doc["date"], "date")
    rows = []
    counts = {"tags": 0, "ok": 0, "bad": 0, "price_bad": 0, "barcode_bad": 0, "expired": 0}
    for sku, price_raw, gtin, promo in doc["records"]:
        price = _int(price_raw, "tag price")
        price_ok = price == active
        barcode_ok = _ean8_ok(gtin)
        if promo.lower() == "none":
            promo_ok = True
            promo_day = "none"
        else:
            day = _flex_day(promo, stamp, "promo end")
            promo_day = day.isoformat()
            promo_ok = (day.month, day.day) >= (stamp.month, stamp.day)
        issues = []
        if not price_ok:
            issues.append("price")
        if not barcode_ok:
            issues.append("barcode")
        if not promo_ok:
            issues.append("expired")
        counts["tags"] += 1
        counts["bad" if issues else "ok"] += 1
        counts["price_bad"] += 0 if price_ok else 1
        counts["barcode_bad"] += 0 if barcode_ok else 1
        counts["expired"] += 0 if promo_ok else 1
        rows.append({
            "sku": sku,
            "price_cents": price,
            "unit_cents": _fmt(Decimal(price) / Decimal(unit_qty), 2),
            "price_ok": price_ok,
            "barcode_ok": barcode_ok,
            "promo_ok": promo_ok,
            "promo_end": promo_day,
            "issues": issues,
            "status": "ok" if not issues else "bad",
        })
    result = {"rows": rows, "counts": counts}
    tie = {
        "price_rule": all(row["price_ok"] == (row["price_cents"] == active) for row in rows),
        "status_partition": counts["ok"] + counts["bad"] == counts["tags"],
        "barcode_rule": sum(1 for row in rows if not row["barcode_ok"]) == counts["barcode_bad"],
        "promo_rule": sum(1 for row in rows if not row["promo_ok"]) == counts["expired"],
    }
    return result, tie


# ---------------------------------------------------------------- 12. notify list


def _solve_notify(doc):
    p = doc["params"]
    epics = [part.strip() for part in str(p["epics"]).split(",") if part.strip()]
    owners = [part.strip() for part in str(p["csm"]).split(",") if part.strip()]
    if not epics:
        _fail("the notify plan needs at least one shipped epic")
    owner_of = {epic: (owners[index] if index < len(owners) else "none") for index, epic in enumerate(epics)}
    rows = []
    excluded = []
    counts = {"votes": 0, "eligible": 0, "excluded": 0, "churned": 0, "not_shipped": 0}
    for epic, contact, email, status_raw in doc["records"]:
        status = status_raw.strip().lower()
        if status not in ("active", "churned"):
            _fail("every voter status must be active or churned")
        counts["votes"] += 1
        if epic not in owner_of:
            counts["excluded"] += 1
            counts["not_shipped"] += 1
            excluded.append({"epic": epic, "contact": contact, "reason": "not_shipped"})
            continue
        if status != "active":
            counts["excluded"] += 1
            counts[status] += 1
            excluded.append({"epic": epic, "contact": contact, "reason": status})
            continue
        counts["eligible"] += 1
        rows.append({"epic": epic, "contact": contact, "email": email, "csm": owner_of[epic]})
    result = {"recipients": rows, "excluded": excluded, "counts": counts}
    tie = {
        "status_partition": counts["eligible"] + counts["excluded"] == counts["votes"],
        "csm_rule": all(row["csm"] == owner_of[row["epic"]] for row in rows),
        "epic_rule": all(row["epic"] in epics for row in rows),
    }
    return result, tie


# ---------------------------------------------------------------- 13. ga docs


def _solve_docgap(doc):
    if str(doc["params"]["stage"]).lower() != "ga":
        _fail("the flag launch stage must be ga")
    rows = []
    gaps = []
    counts = {"features": 0, "gaps": 0, "doc_gaps": 0, "api_gaps": 0}
    for flag, ga_raw, doc_url, api_raw in doc["records"]:
        ga_day = _iso(ga_raw, "ga date")
        live = doc_url.strip() != "none" and doc_url.strip().startswith("https://help.")
        api_ok = _true_flag(api_raw)
        gap = not live or not api_ok
        counts["features"] += 1
        counts["gaps"] += 1 if gap else 0
        counts["doc_gaps"] += 0 if live else 1
        counts["api_gaps"] += 0 if api_ok else 1
        if gap:
            gaps.append(flag)
        rows.append({
            "flag": flag,
            "ga_date": ga_day.isoformat(),
            "doc_live": live,
            "api_ok": api_ok,
            "gap": gap,
        })
    result = {"rows": rows, "gaps": gaps, "counts": counts}
    tie = {
        "gap_rule": all(row["gap"] == (not row["doc_live"] or not row["api_ok"]) for row in rows),
        "status_partition": counts["gaps"] == len(gaps),
        "feature_rule": counts["features"] == len(rows),
    }
    return result, tie


# ---------------------------------------------------------------- 14. carrier gate


def _solve_ship(doc):
    limit = int(doc["params"]["max_len"])
    if limit <= 0:
        _fail("the address length limit must be positive")
    rows = []
    counts = {"orders": 0, "allowed": 0, "blocked": 0, "po": 0, "apo": 0, "remote": 0, "long": 0}
    for order, address, state, service in doc["records"]:
        service_key = service.strip().lower()
        if service_key not in ("express", "ground"):
            _fail("every order service must be express or ground")
        po = re.search(r"\bP\.?\s*O\.?\s*Box\b", address, re.I) is not None
        apo = re.search(r"\b(?:APO|FPO)\b", address, re.I) is not None
        remote = state.strip().upper() in ("HI", "AK", "PR")
        long_address = len(address) > limit
        if service_key == "express":
            blocked = po or apo or remote or long_address
        else:
            blocked = po or apo or long_address
        reasons = []
        if po:
            reasons.append("po")
        if apo:
            reasons.append("apo")
        if remote:
            reasons.append("remote")
        if long_address:
            reasons.append("long")
        counts["orders"] += 1
        counts["blocked" if blocked else "allowed"] += 1
        for code in reasons:
            counts[code] += 1
        rows.append({
            "id": order,
            "service": service_key,
            "state": state.strip().upper(),
            "po": po,
            "apo": apo,
            "remote": remote,
            "long": long_address,
            "reasons": reasons,
            "status": "blocked" if blocked else "allowed",
        })
    result = {"rows": rows, "counts": counts}
    tie = {
        "status_partition": counts["allowed"] + counts["blocked"] == counts["orders"],
        "block_rule": all(
            (row["status"] == "blocked") == (
                row["po"] or row["apo"] or row["long"] or (row["service"] == "express" and row["remote"])
            )
            for row in rows
        ),
        "reason_rule": all(
            row["reasons"] == [code for code in ("po", "apo", "remote", "long") if row[code]]
            for row in rows
        ),
    }
    return result, tie


# ---------------------------------------------------------------- 15. size grid


def _mono(values):
    return all(right > left for left, right in zip(values, values[1:]))


def _solve_sizes(doc):
    tolerance = _dec(doc["params"]["tol_cm"], "cm tolerance")
    if tolerance < 0:
        _fail("the cm tolerance must not be negative")
    rows = []
    for label, us_raw, uk_raw, eu_raw, cm_raw in doc["records"]:
        rows.append({
            "label": label,
            "us": _dec(us_raw, "us size"),
            "uk": _dec(uk_raw, "uk size"),
            "eu": _dec(eu_raw, "eu size"),
            "cm": _dec(cm_raw, "cm length"),
        })
    checks = {
        "us_mono": _mono([row["us"] for row in rows]),
        "uk_mono": _mono([row["uk"] for row in rows]),
        "eu_mono": _mono([row["eu"] for row in rows]),
        "cm_mono": _mono([row["cm"] for row in rows]),
    }
    tol_ok = True
    for left, right in zip(rows, rows[1:]):
        expected = (right["eu"] - left["eu"]) * Decimal("0.667")
        actual = right["cm"] - left["cm"]
        if abs(expected - actual) > tolerance:
            tol_ok = False
    checks["tol_ok"] = tol_ok
    violations = [name for name, ok in checks.items() if not ok]
    result = {
        "rows": [
            {
                "label": row["label"],
                "us": _fmt(row["us"], 1),
                "uk": _fmt(row["uk"], 1),
                "eu": _fmt(row["eu"], 1),
                "cm": _fmt(row["cm"], 1),
            }
            for row in rows
        ],
        "checks": checks,
        "violations": violations,
    }
    tie = {
        "mono_rule": all(
            checks[name] == _mono([row[key] for row in rows])
            for name, key in (("us_mono", "us"), ("uk_mono", "uk"), ("eu_mono", "eu"), ("cm_mono", "cm"))
        ),
        "row_rule": len(rows) == len(doc["records"]),
        "violation_rule": violations == [name for name, ok in checks.items() if not ok],
    }
    return result, tie


# ---------------------------------------------------------------- 16. shopify lint


def _solve_shopify(doc):
    p = doc["params"]
    max_opts = int(p["max_opts"])
    max_variants = int(p["max_variants"])
    if max_opts <= 0 or max_variants <= 0:
        _fail("the shopify caps must be positive")
    rows = []
    counts = {"products": 0, "ok": 0, "bad": 0, "handle_bad": 0, "options_bad": 0,
              "variants_bad": 0, "metafield_bad": 0}
    seen = set()
    for handle, options_raw, variants_raw, mf_type, mf_value in doc["records"]:
        options = _int(options_raw, "option count")
        variants = _int(variants_raw, "variant count")
        issues = []
        format_ok = re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", handle) is not None
        duplicate = handle in seen
        if not format_ok or duplicate:
            issues.append("handle")
        seen.add(handle)
        if options > max_opts:
            issues.append("options")
        if variants > max_variants:
            issues.append("variants")
        kind = mf_type.strip().lower()
        value = mf_value.strip()
        if kind == "number":
            try:
                Decimal(value)
            except Exception:
                issues.append("metafield")
        elif kind == "boolean":
            if value not in ("true", "false"):
                issues.append("metafield")
        elif kind == "text":
            if not value:
                issues.append("metafield")
        else:
            issues.append("metafield")
        counts["products"] += 1
        counts["bad" if issues else "ok"] += 1
        counts["handle_bad"] += 1 if "handle" in issues else 0
        counts["options_bad"] += 1 if "options" in issues else 0
        counts["variants_bad"] += 1 if "variants" in issues else 0
        counts["metafield_bad"] += 1 if "metafield" in issues else 0
        rows.append({"handle": handle, "options": options, "variants": variants,
                     "format_ok": format_ok, "duplicate": duplicate,
                     "handle_ok": format_ok and not duplicate, "issues": issues,
                     "status": "ok" if not issues else "bad"})
    result = {"rows": rows, "counts": counts}
    tie = {
        "status_partition": counts["ok"] + counts["bad"] == counts["products"],
        "handle_rule": all(row["handle_ok"] == (row["format_ok"] and not row["duplicate"]) for row in rows),
        "cap_rule": all(row["options"] <= max_opts and row["variants"] <= max_variants for row in rows if row["status"] == "ok"),
    }
    return result, tie


# ---------------------------------------------------------------- 17. payout


def _solve_payout(doc):
    p = doc["params"]
    bank = int(p["bank_cents"])
    fee_rate = _dec(p["fee_pct"], "fee pct")
    fee_fixed = int(p["fee_fixed"])
    if fee_rate < 0 or fee_fixed < 0:
        _fail("the payout fee rules must not be negative")
    rows = []
    totals = {"sales_cents": 0, "refunds_cents": 0, "fees_cents": 0, "chargebacks_cents": 0, "net_cents": 0}
    expected_fee = 0
    orders = []
    for tx, order, kind, amount_raw in doc["records"]:
        amount = _int(amount_raw, "transaction amount")
        if amount < 0:
            _fail("transaction amounts must not be negative")
        kind = kind.strip().lower()
        if kind == "sale":
            totals["sales_cents"] += amount
            expected_fee += int(_q(Decimal(amount) * fee_rate / Decimal(100), 0)) + fee_fixed
        elif kind == "refund":
            totals["refunds_cents"] += amount
        elif kind == "fee":
            totals["fees_cents"] += amount
        elif kind == "chargeback":
            totals["chargebacks_cents"] += amount
        else:
            _fail("every payout transaction must be sale, refund, fee or chargeback")
        if order not in orders:
            orders.append(order)
        rows.append({"tx": tx, "order": order, "type": kind, "amount_cents": amount})
    net = (
        totals["sales_cents"] - totals["refunds_cents"] - totals["fees_cents"] - totals["chargebacks_cents"]
    )
    totals["net_cents"] = net
    result = {
        "rows": rows,
        "totals": totals,
        "bank_cents": bank,
        "expected_fee_cents": expected_fee,
        "fee_ok": totals["fees_cents"] == expected_fee,
        "bank_match": net == bank,
        "orders": orders,
    }
    tie = {
        "net_rule": net == totals["sales_cents"] - totals["refunds_cents"] - totals["fees_cents"] - totals["chargebacks_cents"],
        "fee_rule": result["fee_ok"] == (totals["fees_cents"] == expected_fee),
        "order_rule": len(orders) == len(set(orders)),
    }
    return result, tie


# ---------------------------------------------------------------- 18. show notes


def _solve_notes(doc):
    p = doc["params"]
    duration = int(p["duration_s"])
    code = str(p["code"]).strip()
    if duration <= 0 or not code:
        _fail("the episode duration and sponsor code must be present")
    rows = []
    counts = {"chapters": 0, "sponsors": 0, "ok": 0, "code_bad": 0, "utm_bad": 0, "bad": 0}
    previous = -1
    for stamp, url, promo in doc["records"]:
        match = _HHMMSS_RE.fullmatch(stamp.strip())
        if match is None:
            _fail("every chapter timestamp must be MM:SS")
        seconds = int(match.group(1)) * 60 + int(match.group(2))
        monotonic = seconds > previous
        previous = seconds
        within = seconds <= duration
        sponsor = url.strip().lower() != "none"
        code_ok = (promo.strip() == code) if sponsor else promo.strip().lower() == "none"
        utm_ok = (not sponsor) or "utm=" in url
        if not monotonic or not within:
            status = "bad"
        elif not sponsor:
            status = "ok"
        elif not code_ok and not utm_ok:
            status = "bad"
        elif not code_ok:
            status = "code_bad"
        elif not utm_ok:
            status = "utm_bad"
        else:
            status = "ok"
        counts["chapters"] += 1
        counts["sponsors"] += 1 if sponsor else 0
        counts[status] += 1
        rows.append({
            "ts": stamp,
            "seconds": seconds,
            "sponsor": sponsor,
            "monotonic": monotonic,
            "within": within,
            "code_ok": code_ok,
            "utm_ok": utm_ok,
            "status": status,
        })
    result = {"rows": rows, "counts": counts}
    tie = {
        "monotonic_rule": all(row["monotonic"] == (row["seconds"] > prev["seconds"])
                              for prev, row in zip([{"seconds": -1}] + rows, rows)),
        "duration_rule": all(row["within"] == (row["seconds"] <= duration) for row in rows),
        "status_partition": (
            counts["ok"] + counts["code_bad"] + counts["utm_bad"] + counts["bad"] == counts["chapters"]
        ),
    }
    return result, tie


# ---------------------------------------------------------------- 19. migration


def _solve_migration(doc):
    required = int(doc["params"]["require"])
    if required < 100 or required > 599:
        _fail("the required redirect status must be an HTTP status")
    rows = []
    counts = {"urls": 0, "ok": 0, "failing": 0, "hits": 0, "pass_hits": 0}
    for path, hits_raw, status_raw, target_raw in doc["records"]:
        hits = _int(hits_raw, "traffic hits")
        status = _int(status_raw, "response status")
        target = _int(target_raw, "target status")
        if hits < 0:
            _fail("traffic hits must not be negative")
        status_ok = status == required
        target_ok = target == 200
        ok = status_ok and target_ok
        if status_ok and target_ok:
            reason = "none"
        elif status_ok:
            reason = "target_bad"
        elif target_ok:
            reason = "status_bad"
        else:
            reason = "both_bad"
        counts["urls"] += 1
        counts["failing" if not ok else "ok"] += 1
        counts["hits"] += hits
        counts["pass_hits"] += hits if ok else 0
        rows.append({"path": path, "hits": hits, "status": status, "target": target, "ok": ok, "reason": reason})
    result = {
        "rows": rows,
        "counts": counts,
        "weighted_pct": _pct(counts["pass_hits"], counts["hits"], 2) if counts["hits"] else "0.00",
    }
    tie = {
        "status_partition": counts["ok"] + counts["failing"] == counts["urls"],
        "hits_rule": sum(row["hits"] for row in rows) == counts["hits"],
        "pass_rule": counts["pass_hits"] == sum(row["hits"] for row in rows if row["ok"]),
    }
    return result, tie


# ---------------------------------------------------------------- 20. zero results


def _solve_zerosearch(doc):
    p = doc["params"]
    min_hits = int(p["min_hits"])
    active = [part.strip() for part in str(p["active"]).split(",") if part.strip()]
    if min_hits < 0 or not active:
        _fail("the zero-result brief needs a volume floor and active catalog terms")
    rows = []
    counts = {"queries": 0, "high_vol": 0, "mapped": 0, "unmapped": 0, "invalid": 0, "skipped": 0}
    volume = 0
    for query, hits_raw, map_to in doc["records"]:
        hits = _int(hits_raw, "query volume")
        if hits < 0:
            _fail("query volumes must not be negative")
        target = map_to.strip()
        high = hits >= min_hits
        if not high:
            status = "skipped"
        elif target == "none":
            status = "unmapped"
        elif target in active:
            status = "mapped"
        else:
            status = "invalid"
        counts["queries"] += 1
        counts["high_vol"] += 1 if high else 0
        counts[status] += 1
        volume += hits if high else 0
        rows.append({"query": query, "hits": hits, "map_to": target, "high": high, "status": status})
    result = {"rows": rows, "counts": counts, "volume": volume, "active": active}
    tie = {
        "status_partition": (
            counts["mapped"] + counts["unmapped"] + counts["invalid"] + counts["skipped"] == counts["queries"]
        ),
        "volume_rule": volume == sum(row["hits"] for row in rows if row["high"]),
        "allowlist_rule": all(row["status"] != "mapped" or row["map_to"] in active for row in rows),
    }
    return result, tie


SOLVERS = {
    "cx-sdr-activity-cap-audit": _solve_sdr,
    "cx-sdr-ae-handoff-gate-check": _solve_handoff,
    "cx-sdr-sql-bounty-reconcile": _solve_bounty,
    "cx-se-poc-criteria-scorecard": _solve_poc,
    "cx-search-ndcg-mrr-eval": _solve_ndcg,
    "cx-seat-reduce-commit-check": _solve_seat,
    "cx-semver-commit-bump-check": _solve_semver,
    "cx-serp-title-pixel-width-qa": _solve_serp,
    "cx-services-vs-arr-comm-math": _solve_comm,
    "cx-session-30m-split-calc": _solve_session,
    "cx-shelf-tag-print-batch-lint": _solve_shelf,
    "cx-shipped-feature-notify-list": _solve_notify,
    "cx-shipped-flag-doc-gap-qa": _solve_docgap,
    "cx-shipping-address-carrier-gate": _solve_ship,
    "cx-shoe-size-us-eu-cm-map": _solve_sizes,
    "cx-shopify-metafield-csv-lint": _solve_shopify,
    "cx-shopify-payout-reconcile": _solve_payout,
    "cx-shownotes-link-sponsor-qa": _solve_notes,
    "cx-site-migration-redirect-qa": _solve_migration,
    "cx-site-search-zero-result-map": _solve_zerosearch,
}
# === SHARED-CORE-END ===


def _parse_card(raw):
    text = str(raw).strip()
    if not text:
        _fail("output is empty; copy the brief into one JSON card")
    if "```" in text:
        _fail("remove markdown fences and output one JSON object")
    if not (text.startswith("{") and text.endswith("}")):
        _fail("output must be one JSON object starting with { and ending with }")
    try:
        card = json.loads(text)
    except (TypeError, ValueError):
        _fail("the reply is not valid JSON")
    if not isinstance(card, dict):
        _fail("the reply must be one JSON object")
    if set(card) != {"task_id", "lines"}:
        _fail("the card must have exactly the keys task_id and lines")
    task = card.get("task_id")
    if not isinstance(task, str) or task not in TASK_IDS:
        _fail("task_id must be one of the twenty table values")
    body = card.get("lines")
    if not isinstance(body, list) or not 2 <= len(body) <= 16:
        _fail("lines must hold between two and sixteen brief lines")
    lines = []
    for line in body:
        if not isinstance(line, str):
            _fail("every line must be text")
        if "<" in line or ">" in line:
            _fail("copy real data lines from the brief, never angle-bracket placeholders")
        if not all(32 <= ord(ch) < 127 or ch in "\n\r\t" for ch in line):
            _fail("every copied line must be plain ASCII")
        if line.strip():
            lines.append(line.strip())
    if not lines:
        _fail("lines must copy every non-empty brief line")
    return task, lines


def envelope(task, doc, result, tie):
    payload = {
        "task_id": task,
        "entity": doc["entity"],
        "date": doc["date"],
        "params": doc["params"],
        "record_count": len(doc["records"]),
        "rows": [record[0] for record in doc["records"]],
        "records": [list(record) for record in doc["records"]],
        "result": result,
        "tie_out": tie,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload["proof"] = hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
    return payload


def render(raw):
    task, lines = _parse_card(raw)
    doc = parse_brief(task, lines)
    solver = SOLVERS.get(task)
    if solver is None:
        _fail("no solver for task_id")
    result, tie = solver(doc)
    return json.dumps(envelope(task, doc, result, tie), sort_keys=True, separators=(",", ":"))


def main():
    argv = sys.argv[1:]
    if "--input" not in argv:
        print("FIX: an --input path is required")
        return 1
    position = argv.index("--input")
    path = argv[position + 1] if position + 1 < len(argv) else ""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        print("FIX: the input card could not be read")
        return 1
    try:
        print(render(raw))
    except SkillError as exc:
        print("FIX: " + str(exc))
        return 1
    except (ArithmeticError, ValueError, KeyError, IndexError):
        print("FIX: the brief values cannot be computed exactly")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
