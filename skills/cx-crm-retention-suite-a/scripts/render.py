#!/usr/bin/env python3
"""Deterministic renderer for cx-crm-retention-suite-a."""
from __future__ import annotations

import json
from typing import Any

WORKFLOWS = [
    "cx-verified-buyer-review-match",
    "cx-voice-ivr-wrapup-code",
    "cx-aht-talk-hold-acw-audit",
    "cx-queue-arrival-forecast-diff",
    "cx-nps-segment-weighted-calc",
    "cx-ces-friction-point-rollup",
    "cx-qa-stratified-sample-pick",
    "cx-qa-rater-kappa-variance",
    "cx-onboard-milestone-lag-qa",
    "cx-onboard-csv-import-precheck",
    "cx-qbr-adoption-deck-json",
    "cx-usage-drop-40pct-csm-flag",
    "cx-incident-credit-batch-tie",
    "cx-crm-company-root-canon",
    "cx-phone-e164-tz-dnc-check",
    "cx-split-comm-sum-100-check",
    "cx-quote-expiry-close-audit",
    "cx-forecast-category-rollup",
    "cx-stage-conversion-days-calc",
    "cx-quarter-end-skew-audit",
]

REQUIRED = {
    "cx-verified-buyer-review-match": ["order_ids", "product_id", "purchase_day", "review_day", "review_id", "reviewer"],
    "cx-voice-ivr-wrapup-code": ["call_id", "callback_req", "dtmf_path", "intent", "resolved"],
    "cx-aht-talk-hold-acw-audit": ["acw_secs", "agent_id", "hold_secs", "outlier_threshold", "talk_secs"],
    "cx-queue-arrival-forecast-diff": ["actual", "forecast", "queue"],
    "cx-nps-segment-weighted-calc": ["arr_k", "scores", "segment"],
    "cx-ces-friction-point-rollup": ["scores", "touchpoint"],
    "cx-qa-stratified-sample-pick": ["month", "sample_size", "seed", "tickets"],
    "cx-qa-rater-kappa-variance": ["rater_a", "rater_b", "scale_max", "ticket_ids"],
    "cx-onboard-milestone-lag-qa": ["customer_id", "golive_actual_day", "golive_due_day", "kickoff_actual_day", "kickoff_due_day", "lag_threshold_days"],
    "cx-onboard-csv-import-precheck": ["bad_fk_count", "bad_type_count", "encoding_ok", "file_name", "missing_required", "row_count"],
    "cx-qbr-adoption-deck-json": ["account_id", "feature_events", "quarter", "seats_active", "seats_licensed", "tickets_opened", "tickets_resolved"],
    "cx-usage-drop-40pct-csm-flag": ["account_id", "api_curr", "api_prev", "drop_threshold_pct", "wau_curr", "wau_prev"],
    "cx-incident-credit-batch-tie": ["credit_rate_bps", "incident_id", "period_minutes", "sla_uptime_pct", "tenants"],
    "cx-crm-company-root-canon": ["legal_suffixes", "raw_name", "raw_url"],
    "cx-phone-e164-tz-dnc-check": ["country_code", "dnc_digits", "raw_phone", "tz_map"],
    "cx-split-comm-sum-100-check": ["opp_id", "splits"],
    "cx-quote-expiry-close-audit": ["approved", "close_day", "expiry_day", "quarter_end_day", "quote_id"],
    "cx-forecast-category-rollup": ["deals", "quarter"],
    "cx-stage-conversion-days-calc": ["opp_id", "stage_days", "won"],
    "cx-quarter-end-skew-audit": ["daily_bookings", "final_week_days", "quarter"],
}


def _load_no_dupe(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate key")
        obj[k] = v
    return obj


def _parse_json(text: str) -> Any:
    def _const(tok: str) -> Any:
        raise ValueError("bad_const:" + tok)
    return json.loads(text, object_pairs_hook=_load_no_dupe, parse_constant=_const)


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_str(v: Any) -> bool:
    return type(v) is str


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _nonempty_str(v: Any) -> str | None:
    if not _is_str(v):
        return None
    s = v.strip()
    if not s:
        return None
    return s


def _as_int(v: Any, lo: int, hi: int) -> int | None:
    if not _is_int(v):
        return None
    if v < lo or v > hi:
        return None
    return v


def _pipe_parts(s: str) -> list[str]:
    if s == "":
        return []
    return s.split("|")


def _div_half_even(num: int, den: int) -> int:
    # exact half-even rounding for integers
    if den == 0:
        raise ZeroDivisionError("den zero")
    neg = (num < 0) != (den < 0)
    n = abs(num)
    d = abs(den)
    q = n // d
    r = n % d
    # compare remainder to half
    doubled = r * 2
    if doubled > d:
        q += 1
    elif doubled == d:
        if q % 2 == 1:
            q += 1
    return -q if neg else q


def _median_int(values: list[int]) -> int:
    n = len(values)
    if n == 0:
        raise ValueError("empty")
    ordered = sorted(values)
    mid = (n - 1) // 2
    return ordered[mid]


def _need_data(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _check_unknown(fields: dict[str, Any], allowed: list[str]) -> bool:
    return set(fields.keys()).issubset(set(allowed))


def _parse_int_list_pipe(raw: str, lo: int, hi: int, min_len: int = 1) -> list[int] | None:
    parts = _pipe_parts(raw)
    if len(parts) < min_len:
        return None
    out: list[int] = []
    for p in parts:
        p = p.strip()
        if p == "":
            return None
        if p.startswith("-"):
            sign = -1
            digits = p[1:]
        else:
            sign = 1
            digits = p
        if digits == "" or not all("0" <= c <= "9" for c in digits):
            return None
        val = sign * int(digits)
        if val < lo or val > hi:
            return None
        out.append(val)
    return out


def _render_verified_buyer(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-verified-buyer-review-match"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    review_id = _nonempty_str(fields["review_id"])
    product_id = _nonempty_str(fields["product_id"])
    reviewer = _nonempty_str(fields["reviewer"])
    order_ids_raw = _nonempty_str(fields["order_ids"])
    purchase_day = _as_int(fields["purchase_day"], 0, 100000)
    review_day = _as_int(fields["review_day"], 0, 100000)
    if None in (review_id, product_id, reviewer, order_ids_raw, purchase_day, review_day):
        return _bad(wf)
    parts = [p.strip() for p in str(order_ids_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    if any(not all(ch.isalnum() or ch in "-_" for ch in p) for p in parts):
        return _bad(wf)
    if review_day < purchase_day:
        return _bad(wf)
    verified = review_id in parts
    match_order_id = review_id if verified else ""
    days = review_day - purchase_day
    badge = "verified_buyer" if verified else "unverified"
    return {
        "task_id": wf,
        "status": "valid",
        "verified": verified,
        "match_order_id": match_order_id,
        "days_since_purchase": days,
        "badge": badge,
    }


def _render_voice_ivr(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-voice-ivr-wrapup-code"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    call_id = _nonempty_str(fields["call_id"])
    dtmf_path = _nonempty_str(fields["dtmf_path"])
    intent = _nonempty_str(fields["intent"])
    resolved = fields["resolved"]
    callback_req = fields["callback_req"]
    if call_id is None or dtmf_path is None or intent is None:
        return _bad(wf)
    if not _is_bool(resolved) or not _is_bool(callback_req):
        return _bad(wf)
    intent_l = intent.lower()
    if intent_l not in ("billing", "tech", "cancel", "general"):
        return _bad(wf)
    # dtmf_path basic validation
    if not all(ch in "0123456789*#-" for ch in dtmf_path):
        return _bad(wf)
    intent_up = intent_l.upper()
    if resolved:
        disposition = "RESOLVED_" + intent_up
        priority = "low"
        queue = "closed"
    elif callback_req:
        disposition = "CALLBACK_" + intent_up
        priority = "high"
        queue = "callback"
    else:
        disposition = "PENDING_" + intent_up
        priority = "normal"
        queue = intent_l + "_queue"
    return {"task_id": wf, "status": "valid", "disposition_code": disposition, "priority": priority, "queue": queue}


def _render_aht(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-aht-talk-hold-acw-audit"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    agent_id = _nonempty_str(fields["agent_id"])
    talk = _nonempty_str(fields["talk_secs"])
    hold = _nonempty_str(fields["hold_secs"])
    acw = _nonempty_str(fields["acw_secs"])
    threshold = _as_int(fields["outlier_threshold"], 0, 100000)
    if None in (agent_id, talk, hold, acw, threshold):
        return _bad(wf)
    talk_l = _parse_int_list_pipe(str(talk), 0, 100000, 1)
    hold_l = _parse_int_list_pipe(str(hold), 0, 100000, 1)
    acw_l = _parse_int_list_pipe(str(acw), 0, 100000, 1)
    if talk_l is None or hold_l is None or acw_l is None:
        return _bad(wf)
    if not (len(talk_l) == len(hold_l) == len(acw_l)):
        return _bad(wf)
    ahts = [talk_l[i] + hold_l[i] + acw_l[i] for i in range(len(talk_l))]
    ordered = sorted(ahts)
    n = len(ordered)

    def nrank(pct: int) -> int:
        # nearest-rank method
        position = pct * n
        rank = position // 100
        if position % 100 != 0:
            rank = rank + 1
        if rank < 1:
            rank = 1
        if rank > n:
            rank = n
        return ordered[rank - 1]

    p50 = nrank(50)
    p90 = nrank(90)
    outliers = sum(1 for v in ahts if v > threshold)
    return {"task_id": wf, "status": "valid", "aht_p50": p50, "aht_p90": p90, "outlier_count": outliers, "total_calls": n}


def _render_queue_diff(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-queue-arrival-forecast-diff"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    queue = _nonempty_str(fields["queue"])
    forecast = _nonempty_str(fields["forecast"])
    actual = _nonempty_str(fields["actual"])
    if None in (queue, forecast, actual):
        return _bad(wf)
    f = _parse_int_list_pipe(str(forecast), 0, 1000000, 1)
    a = _parse_int_list_pipe(str(actual), 0, 1000000, 1)
    if f is None or a is None or len(f) != len(a):
        return _bad(wf)
    total_a = sum(a)
    total_f = sum(f)
    if total_a == 0:
        return _bad(wf)
    abs_err = sum(abs(a[i] - f[i]) for i in range(len(a)))
    wape_ppm = _div_half_even(1000000 * abs_err, total_a)
    bias_pct = _div_half_even(100 * (total_f - total_a), total_a)
    return {"task_id": wf, "status": "valid", "wape_ppm": wape_ppm, "bias_pct": bias_pct, "total_forecast": total_f, "total_actual": total_a}


def _render_nps(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-nps-segment-weighted-calc"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    segment = _nonempty_str(fields["segment"])
    scores_raw = _nonempty_str(fields["scores"])
    arr_raw = _nonempty_str(fields["arr_k"])
    if None in (segment, scores_raw, arr_raw):
        return _bad(wf)
    scores = _parse_int_list_pipe(str(scores_raw), 0, 10, 1)
    arr = _parse_int_list_pipe(str(arr_raw), 0, 100000000, 1)
    if scores is None or arr is None or len(scores) != len(arr):
        return _bad(wf)
    promoters = 0
    detractors = 0
    prom_arr = 0
    detr_arr = 0
    total_arr = 0
    for i, sc in enumerate(scores):
        total_arr += arr[i]
        if sc >= 9:
            promoters += 1
            prom_arr += arr[i]
        elif sc <= 6:
            detractors += 1
            detr_arr += arr[i]
    respondents = len(scores)
    logo_nps = _div_half_even(100 * (promoters - detractors), respondents)
    if total_arr == 0:
        return _bad(wf)
    arr_weighted_nps = _div_half_even(100 * (prom_arr - detr_arr), total_arr)
    return {
        "task_id": wf,
        "status": "valid",
        "logo_nps": logo_nps,
        "arr_weighted_nps": arr_weighted_nps,
        "promoters": promoters,
        "detractors": detractors,
        "respondents": respondents,
    }


def _render_ces(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-ces-friction-point-rollup"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    touchpoint = _nonempty_str(fields["touchpoint"])
    scores_raw = _nonempty_str(fields["scores"])
    if touchpoint is None or scores_raw is None:
        return _bad(wf)
    scores = _parse_int_list_pipe(str(scores_raw), 1, 7, 1)
    if scores is None:
        return _bad(wf)
    n = len(scores)
    avg_x100 = _div_half_even(100 * sum(scores), n)
    high = sum(1 for s in scores if s >= 5)
    high_pct = _div_half_even(100 * high, n)
    flag = "high_friction" if high_pct >= 30 else "ok"
    return {"task_id": wf, "status": "valid", "avg_ces_x100": avg_x100, "high_effort_count": high, "high_effort_pct": high_pct, "flag": flag}


def _render_qa_sample(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-qa-stratified-sample-pick"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    month = _nonempty_str(fields["month"])
    tickets_raw = _nonempty_str(fields["tickets"])
    sample_size = _as_int(fields["sample_size"], 1, 1000)
    seed = _as_int(fields["seed"], 0, 1000000)
    if None in (month, tickets_raw, sample_size, seed):
        return _bad(wf)
    parts = [p.strip() for p in str(tickets_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    parsed: list[tuple[str, str]] = []
    seen_ids: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _bad(wf)
        tid, tier = p.rsplit(":", 1)
        tid = tid.strip()
        tier = tier.strip()
        if not tid or tier not in ("A", "B", "C"):
            return _bad(wf)
        if not all(ch.isalnum() or ch in "-_" for ch in tid):
            return _bad(wf)
        if tid in seen_ids:
            return _bad(wf)
        seen_ids.add(tid)
        parsed.append((tid, tier))
    ordered = sorted(parsed, key=lambda x: (x[1], x[0]))
    n = len(ordered)
    if sample_size > n:
        sample_size = n
    picked: list[str] = []
    used: set[int] = set()
    # deterministic walk
    i = 0
    steps = 0
    max_steps = n * n + n
    while len(picked) < sample_size and steps < max_steps:
        idx = (seed + i * 7) % n
        if idx not in used:
            used.add(idx)
            picked.append(ordered[idx][0])
        i += 1
        steps += 1
    # fallback fill if somehow not enough (shouldn't happen)
    if len(picked) < sample_size:
        for idx in range(n):
            if idx not in used:
                used.add(idx)
                picked.append(ordered[idx][0])
                if len(picked) >= sample_size:
                    break
    sample_tiers = set()
    tier_lookup = {tid: tier for tid, tier in ordered}
    for tid in picked:
        sample_tiers.add(tier_lookup[tid])
    return {
        "task_id": wf,
        "status": "valid",
        "sample": "|".join(picked),
        "sample_count": len(picked),
        "tiers_covered": len(sample_tiers),
    }


def _render_kappa(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-qa-rater-kappa-variance"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    ticket_ids = _nonempty_str(fields["ticket_ids"])
    ra_raw = _nonempty_str(fields["rater_a"])
    rb_raw = _nonempty_str(fields["rater_b"])
    scale_max = _as_int(fields["scale_max"], 1, 20)
    if None in (ticket_ids, ra_raw, rb_raw, scale_max):
        return _bad(wf)
    ids = [p.strip() for p in str(ticket_ids).split("|") if p.strip() != ""]
    ra = _parse_int_list_pipe(str(ra_raw), 0, scale_max, 2)
    rb = _parse_int_list_pipe(str(rb_raw), 0, scale_max, 2)
    if ra is None or rb is None:
        return _bad(wf)
    if not (len(ids) == len(ra) == len(rb)):
        return _bad(wf)
    if len(ids) < 2:
        return _bad(wf)
    if len(set(ids)) != len(ids):
        return _bad(wf)
    n = len(ids)
    agree = sum(1 for i in range(n) if ra[i] == rb[i])
    po_num = agree
    # pe
    pe_num = 0
    # pe = sum_k (count_a_k/n * count_b_k/n)
    # use integer numerator over n*n: sum count_a_k*count_b_k / (n*n)
    for k in range(scale_max + 1):
        ca = sum(1 for v in ra if v == k)
        cb = sum(1 for v in rb if v == k)
        pe_num += ca * cb
    # kappa = (po - pe) / (1 - pe) = ((agree/n) - (pe_num/n^2)) / (1 - pe_num/n^2)
    # = (agree*n - pe_num) / (n*n - pe_num)
    denom = n * n - pe_num
    numer = agree * n - pe_num
    if denom == 0:
        # degenerate: everyone same category on both raters
        kappa_ppm = 1000000 if numer == 0 else 0
    else:
        kappa_ppm = _div_half_even(1000000 * numer, denom)
    agreement_pct = _div_half_even(100 * agree, n)
    drift = n - agree
    return {"task_id": wf, "status": "valid", "kappa_ppm": kappa_ppm, "agreement_pct": agreement_pct, "drift_count": drift, "items": n}


def _render_milestone_lag(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-onboard-milestone-lag-qa"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    customer_id = _nonempty_str(fields["customer_id"])
    k_due = _as_int(fields["kickoff_due_day"], 0, 100000)
    k_act = _as_int(fields["kickoff_actual_day"], 0, 100000)
    g_due = _as_int(fields["golive_due_day"], 0, 100000)
    g_act = _as_int(fields["golive_actual_day"], 0, 100000)
    threshold = _as_int(fields["lag_threshold_days"], 0, 10000)
    if None in (customer_id, k_due, k_act, g_due, g_act, threshold):
        return _bad(wf)
    kickoff_lag = k_act - k_due
    golive_lag = g_act - g_due
    overdue = (kickoff_lag > threshold) or (golive_lag > threshold)
    status_label = "overdue" if overdue else "on_track"
    return {
        "task_id": wf,
        "status": "valid",
        "kickoff_lag_days": kickoff_lag,
        "golive_lag_days": golive_lag,
        "overdue": overdue,
        "status_label": status_label,
    }


def _render_import_precheck(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-onboard-csv-import-precheck"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    file_name = _nonempty_str(fields["file_name"])
    row_count = _as_int(fields["row_count"], 0, 10000000)
    missing_required = _as_int(fields["missing_required"], 0, 10000000)
    bad_type_count = _as_int(fields["bad_type_count"], 0, 10000000)
    bad_fk_count = _as_int(fields["bad_fk_count"], 0, 10000000)
    encoding_ok = fields["encoding_ok"]
    if file_name is None or row_count is None or missing_required is None or bad_type_count is None or bad_fk_count is None:
        return _bad(wf)
    if not _is_bool(encoding_ok):
        return _bad(wf)
    error_count = missing_required + bad_type_count + bad_fk_count + (0 if encoding_ok else 1)
    ready = (error_count == 0 and row_count > 0)
    action = "import" if ready else "fix_errors"
    return {"task_id": wf, "status": "valid", "ready": ready, "error_count": error_count, "action": action}


def _render_qbr(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-qbr-adoption-deck-json"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    account_id = _nonempty_str(fields["account_id"])
    quarter = _nonempty_str(fields["quarter"])
    seats_licensed = _as_int(fields["seats_licensed"], 0, 10000000)
    seats_active = _as_int(fields["seats_active"], 0, 10000000)
    tickets_opened = _as_int(fields["tickets_opened"], 0, 10000000)
    tickets_resolved = _as_int(fields["tickets_resolved"], 0, 10000000)
    feature_events = _as_int(fields["feature_events"], 0, 100000000)
    if None in (account_id, quarter, seats_licensed, seats_active, tickets_opened, tickets_resolved, feature_events):
        return _bad(wf)
    if seats_licensed == 0:
        return _bad(wf)
    if seats_active > seats_licensed:
        return _bad(wf)
    if tickets_resolved > tickets_opened:
        # allow but cap? better invalid
        return _bad(wf)
    seat_util_pct = _div_half_even(100 * seats_active, seats_licensed)
    if tickets_opened == 0:
        resolution_pct = 100
    else:
        resolution_pct = _div_half_even(100 * tickets_resolved, tickets_opened)
    health = _div_half_even(seat_util_pct + resolution_pct, 2)
    if health < 0:
        health = 0
    if health > 100:
        health = 100
    if health >= 80:
        tier = "green"
    elif health >= 50:
        tier = "yellow"
    else:
        tier = "red"
    return {
        "task_id": wf,
        "status": "valid",
        "seat_util_pct": seat_util_pct,
        "resolution_pct": resolution_pct,
        "health_score": health,
        "tier": tier,
    }


def _render_usage_drop(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-usage-drop-40pct-csm-flag"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    account_id = _nonempty_str(fields["account_id"])
    wau_prev = _as_int(fields["wau_prev"], 0, 100000000)
    wau_curr = _as_int(fields["wau_curr"], 0, 100000000)
    api_prev = _as_int(fields["api_prev"], 0, 1000000000)
    api_curr = _as_int(fields["api_curr"], 0, 1000000000)
    threshold = _as_int(fields["drop_threshold_pct"], 0, 100)
    if None in (account_id, wau_prev, wau_curr, api_prev, api_curr, threshold):
        return _bad(wf)
    wau_drop = 0 if wau_prev == 0 else _div_half_even(100 * (wau_prev - wau_curr), wau_prev)
    api_drop = 0 if api_prev == 0 else _div_half_even(100 * (api_prev - api_curr), api_prev)
    flagged = (wau_drop >= threshold) or (api_drop >= threshold)
    if flagged and (wau_drop >= 70 or api_drop >= 70):
        priority = "p1"
    elif flagged:
        priority = "p2"
    else:
        priority = "none"
    return {"task_id": wf, "status": "valid", "wau_drop_pct": wau_drop, "api_drop_pct": api_drop, "flagged": flagged, "priority": priority}


def _render_incident_credit(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-incident-credit-batch-tie"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    incident_id = _nonempty_str(fields["incident_id"])
    tenants_raw = _nonempty_str(fields["tenants"])
    sla_uptime_pct = _as_int(fields["sla_uptime_pct"], 0, 100)
    period_minutes = _as_int(fields["period_minutes"], 1, 10000000)
    credit_rate_bps = _as_int(fields["credit_rate_bps"], 0, 1000000)
    if None in (incident_id, tenants_raw, sla_uptime_pct, period_minutes, credit_rate_bps):
        return _bad(wf)
    parts = [p.strip() for p in str(tenants_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    total = 0
    max_credit = 0
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(wf)
        tid = bits[0].strip()
        if not tid or tid in seen:
            return _bad(wf)
        if not all(ch.isalnum() or ch in "-_" for ch in tid):
            return _bad(wf)
        seen.add(tid)
        monthly = _parse_int_list_pipe(bits[1], 0, 1000000000, 1)
        downtime = _parse_int_list_pipe(bits[2], 0, 10000000, 1)
        # _parse_int_list_pipe expects pipe-separated; single value works
        if monthly is None or downtime is None or len(monthly) != 1 or len(downtime) != 1:
            return _bad(wf)
        m_cents = monthly[0]
        d_min = downtime[0]
        # credit = monthly_cents * downtime_min * credit_rate_bps / (period_minutes * 10000)
        credit = _div_half_even(m_cents * d_min * credit_rate_bps, period_minutes * 10000)
        if credit > m_cents:
            credit = m_cents
        if credit < 0:
            credit = 0
        total += credit
        if credit > max_credit:
            max_credit = credit
    return {"task_id": wf, "status": "valid", "total_credit_cents": total, "tenant_count": len(parts), "max_credit_cents": max_credit}


def _render_company_canon(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-crm-company-root-canon"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    raw_name = _nonempty_str(fields["raw_name"])
    raw_url = _nonempty_str(fields["raw_url"])
    suffixes_raw = fields["legal_suffixes"]
    if raw_name is None or raw_url is None or not _is_str(suffixes_raw):
        return _bad(wf)
    suffix_parts = [p.strip().lower() for p in suffixes_raw.split("|") if p.strip() != ""]
    suffix_set = set(suffix_parts)
    # normalize name
    name = raw_name.lower()
    cleaned_chars: list[str] = []
    for ch in name:
        if ch in ",.":
            cleaned_chars.append(" ")
        elif ch.isalnum() or ch.isspace() or ch in "-_&":
            cleaned_chars.append(ch)
        else:
            cleaned_chars.append(" ")
    tokens = "".join(cleaned_chars).split()
    kept = [t for t in tokens if t not in suffix_set]
    root_name = " ".join(kept).strip()
    if not root_name:
        root_name = " ".join(tokens).strip()
    if not root_name:
        return _bad(wf)
    # domain
    url = raw_url.strip().lower()
    # strip scheme
    if "://" in url:
        url = url.split("://", 1)[1]
    # strip path/query
    for sep in ["/", "?", "#"]:
        if sep in url:
            url = url.split(sep, 1)[0]
    if url.startswith("www."):
        url = url[4:]
    url = url.strip(".")
    if not url or " " in url:
        return _bad(wf)
    canonical_key = root_name.replace(" ", "-")
    # clean canonical key
    ck_chars = []
    for ch in canonical_key:
        if ch.isalnum() or ch in "-_":
            ck_chars.append(ch)
    canonical_key = "".join(ck_chars).strip("-")
    if not canonical_key:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "root_name": root_name, "domain": url, "canonical_key": canonical_key}


def _render_phone(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-phone-e164-tz-dnc-check"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    country_code = _nonempty_str(fields["country_code"])
    raw_phone = _nonempty_str(fields["raw_phone"])
    dnc_raw = fields["dnc_digits"]
    tz_raw = fields["tz_map"]
    if country_code is None or raw_phone is None or not _is_str(dnc_raw) or not _is_str(tz_raw):
        return _bad(wf)
    cc_digits = "".join(ch for ch in country_code if "0" <= ch <= "9")
    if not cc_digits or len(cc_digits) > 4:
        return _bad(wf)
    digits = "".join(ch for ch in raw_phone if "0" <= ch <= "9")
    if not digits:
        return _bad(wf)
    # normalize national number
    if digits.startswith(cc_digits):
        national = digits[len(cc_digits):]
    else:
        national = digits
    if len(national) < 7 or len(national) > 15:
        return _bad(wf)
    e164 = "+" + cc_digits + national
    area_code = national[:3] if len(national) >= 3 else national
    dnc_parts = [p.strip() for p in dnc_raw.split("|") if p.strip() != ""]
    dnc_set = set()
    for p in dnc_parts:
        pd = "".join(ch for ch in p if "0" <= ch <= "9")
        if pd:
            dnc_set.add(pd)
    on_dnc = national in dnc_set or (cc_digits + national) in dnc_set
    tz = "unknown"
    tz_parts = [p.strip() for p in tz_raw.split("|") if p.strip() != ""]
    for p in tz_parts:
        if ":" not in p:
            return _bad(wf)
        prefix, zone = p.split(":", 1)
        prefix = prefix.strip()
        zone = zone.strip()
        if not prefix or not zone:
            return _bad(wf)
        if not all("0" <= ch <= "9" for ch in prefix):
            return _bad(wf)
        if national.startswith(prefix):
            tz = zone
            break
    return {"task_id": wf, "status": "valid", "e164": e164, "area_code": area_code, "timezone": tz, "on_dnc": on_dnc}


def _render_split_comm(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-split-comm-sum-100-check"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    opp_id = _nonempty_str(fields["opp_id"])
    splits_raw = _nonempty_str(fields["splits"])
    if opp_id is None or splits_raw is None:
        return _bad(wf)
    parts = [p.strip() for p in str(splits_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    total = 0
    seen: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _bad(wf)
        rep, pct_s = p.rsplit(":", 1)
        rep = rep.strip()
        pct_s = pct_s.strip()
        if not rep or rep in seen:
            return _bad(wf)
        seen.add(rep)
        pct_vals = _parse_int_list_pipe(pct_s, 0, 10000, 1)
        if pct_vals is None or len(pct_vals) != 1:
            return _bad(wf)
        total += pct_vals[0]
    return {"task_id": wf, "status": "valid", "total_pct_x100": total, "balanced": total == 10000, "rep_count": len(parts)}


def _render_quote_expiry(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-quote-expiry-close-audit"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    quote_id = _nonempty_str(fields["quote_id"])
    expiry_day = _as_int(fields["expiry_day"], 0, 1000000)
    close_day = _as_int(fields["close_day"], 0, 1000000)
    quarter_end_day = _as_int(fields["quarter_end_day"], 0, 1000000)
    approved = fields["approved"]
    if quote_id is None or expiry_day is None or close_day is None or quarter_end_day is None:
        return _bad(wf)
    if not _is_bool(approved):
        return _bad(wf)
    expired = close_day > expiry_day
    past_quarter = close_day > quarter_end_day
    unapproved = not approved
    audit_status = "block" if (expired or past_quarter or unapproved) else "clear"
    return {
        "task_id": wf,
        "status": "valid",
        "expired": expired,
        "past_quarter_cutoff": past_quarter,
        "unapproved_draft": unapproved,
        "audit_status": audit_status,
    }


def _render_forecast_rollup(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-forecast-category-rollup"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    quarter = _nonempty_str(fields["quarter"])
    deals_raw = _nonempty_str(fields["deals"])
    if quarter is None or deals_raw is None:
        return _bad(wf)
    parts = [p.strip() for p in str(deals_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    closed = 0
    commit = 0
    best = 0
    pipeline = 0
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(wf)
        did = bits[0].strip()
        cat = bits[1].strip()
        amt_s = bits[2].strip()
        if not did or did in seen:
            return _bad(wf)
        seen.add(did)
        if cat not in ("Closed", "Commit", "BestCase", "Pipeline"):
            return _bad(wf)
        amt_vals = _parse_int_list_pipe(amt_s, 0, 100000000000, 1)
        if amt_vals is None or len(amt_vals) != 1:
            return _bad(wf)
        amt = amt_vals[0]
        if cat == "Closed":
            closed += amt
        elif cat == "Commit":
            commit += amt
        elif cat == "BestCase":
            best += amt
        else:
            pipeline += amt
    total = closed + commit + best + pipeline
    return {
        "task_id": wf,
        "status": "valid",
        "closed_cents": closed,
        "commit_cents": commit,
        "best_case_cents": best,
        "pipeline_cents": pipeline,
        "total_cents": total,
    }


def _render_stage_conversion(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-stage-conversion-days-calc"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    opp_id = _nonempty_str(fields["opp_id"])
    stage_days_raw = _nonempty_str(fields["stage_days"])
    won = fields["won"]
    if opp_id is None or stage_days_raw is None:
        return _bad(wf)
    if not _is_bool(won):
        return _bad(wf)
    parts = [p.strip() for p in str(stage_days_raw).split("|") if p.strip() != ""]
    if not parts:
        return _bad(wf)
    days_list: list[int] = []
    seen: set[str] = set()
    for p in parts:
        if ":" not in p:
            return _bad(wf)
        stage, d_s = p.rsplit(":", 1)
        stage = stage.strip()
        d_s = d_s.strip()
        if not stage or stage in seen:
            return _bad(wf)
        seen.add(stage)
        d_vals = _parse_int_list_pipe(d_s, 0, 100000, 1)
        if d_vals is None or len(d_vals) != 1:
            return _bad(wf)
        days_list.append(d_vals[0])
    total = sum(days_list)
    med = _median_int(days_list)
    return {"task_id": wf, "status": "valid", "total_days": total, "median_days": med, "stage_count": len(days_list), "conversion_pct": 100 if won else 0}


def _render_quarter_skew(fields: dict[str, Any]) -> dict[str, Any]:
    wf = "cx-quarter-end-skew-audit"
    req = REQUIRED[wf]
    if not _check_unknown(fields, req):
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in fields]
    if missing:
        return _need_data(wf, missing)
    quarter = _nonempty_str(fields["quarter"])
    daily_raw = _nonempty_str(fields["daily_bookings"])
    final_week_days = _as_int(fields["final_week_days"], 1, 31)
    if quarter is None or daily_raw is None or final_week_days is None:
        return _bad(wf)
    vals = _parse_int_list_pipe(str(daily_raw), 0, 1000000000, 1)
    if vals is None:
        return _bad(wf)
    if final_week_days > len(vals):
        return _bad(wf)
    total = sum(vals)
    final_week = sum(vals[-final_week_days:])
    final_pct = 0 if total == 0 else _div_half_even(100 * final_week, total)
    skew_flag = "hockey_stick" if final_pct >= 40 else "normal"
    return {"task_id": wf, "status": "valid", "total_bookings": total, "final_week_bookings": final_week, "final_week_pct": final_pct, "skew_flag": skew_flag}


DISPATCH = {
    "cx-verified-buyer-review-match": _render_verified_buyer,
    "cx-voice-ivr-wrapup-code": _render_voice_ivr,
    "cx-aht-talk-hold-acw-audit": _render_aht,
    "cx-queue-arrival-forecast-diff": _render_queue_diff,
    "cx-nps-segment-weighted-calc": _render_nps,
    "cx-ces-friction-point-rollup": _render_ces,
    "cx-qa-stratified-sample-pick": _render_qa_sample,
    "cx-qa-rater-kappa-variance": _render_kappa,
    "cx-onboard-milestone-lag-qa": _render_milestone_lag,
    "cx-onboard-csv-import-precheck": _render_import_precheck,
    "cx-qbr-adoption-deck-json": _render_qbr,
    "cx-usage-drop-40pct-csm-flag": _render_usage_drop,
    "cx-incident-credit-batch-tie": _render_incident_credit,
    "cx-crm-company-root-canon": _render_company_canon,
    "cx-phone-e164-tz-dnc-check": _render_phone,
    "cx-split-comm-sum-100-check": _render_split_comm,
    "cx-quote-expiry-close-audit": _render_quote_expiry,
    "cx-forecast-category-rollup": _render_forecast_rollup,
    "cx-stage-conversion-days-calc": _render_stage_conversion,
    "cx-quarter-end-skew-audit": _render_quarter_skew,
}


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        # try to see workflow
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    if not _is_str(wf) or wf not in DISPATCH:
        # if workflow present but unknown
        if _is_str(wf):
            return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    fields = payload.get("fields")
    if fields is None:
        return _need_data(wf, REQUIRED[wf])
    if type(fields) is not dict:
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    return DISPATCH[wf](fields)


def main() -> None:
    import argparse
    import sys

    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="path to input JSON file (default stdin)")
    args = ap.parse_args()
    if args.input:
        with open(args.input, "r", encoding="utf-8") as fh:
            raw = fh.read()
    else:
        raw = sys.stdin.read()
    try:
        payload = _parse_json(raw)
    except Exception as exc:
        sys.stderr.write("ERROR: " + str(exc) + "\n")
        raise SystemExit(1)
    out = render(payload)
    sys.stdout.write(json.dumps(out, sort_keys=True, separators=(",", ":")) + "\n")
    # exit 1 for malformed renderer input (unknown workflow / bad top-level shape)
    if type(payload) is not dict:
        raise SystemExit(1)
    wf = payload.get("workflow")
    if not _is_str(wf) or wf not in DISPATCH:
        raise SystemExit(1)
    if set(payload.keys()) != {"workflow", "fields"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
