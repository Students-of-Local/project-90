#!/usr/bin/env python3
"""Validator for ops-office-comms-ext-c."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "Software BOM package list + OSV JSON advisories to affected version CSV": "ops-web-osv-cve-package-match",
    "Federal Register API/JSON rules feed to agency, FR cite & due-date CSV": "ops-web-federal-register-docket",
    "USPTO TSDR XML/JSON records to serial #, Nice classes & renewal CSV": "ops-web-uspto-trademark-status",
    "SEC Form 4 XML filings to insider P/S/A trade, price & share-post CSV": "ops-web-sec-form4-insider-csv",
    "FEC Schedule A/B contribution CSV to donor cap & subtotal tie-out": "ops-web-fec-campaign-filing-sum",
    "Procurement RFP notice texts to solicitation ID, NAICS & deadline CSV": "ops-web-public-bid-rfp-matrix",
    "Job listing JSON batch (hourly/monthly/annual) to annualized USD CSV": "ops-web-job-posting-salary-norm",
    "Cleaned property comp listings JSON to median $/sqft & distance CSV": "ops-web-real-estate-comp-table",
    "Flight search itinerary JSONL to total minutes, stops & $/hr rank CSV": "ops-web-flight-fare-calendar-csv",
    "Vendor API changelog texts to deprecation dates & sunset countdown CSV": "ops-web-changelog-vendor-diff",
    "Wikidata SPARQL query CSV to QID/PID syntax, dup-entity & null-label QA": "ops-web-wikidata-sparql-csv-qa",
    "Complex HTML <table> with colspan/rowspan to flat rectangular CSV": "ops-web-html-table-rowspan-norm",
    "Model eval JSON reports (MMLU/HumanEval/etc) to zero-drift score CSV": "ops-web-benchmark-leaderboard",
    "Cleaned CPU/GPU/NVMe spec sheets to normalized TDP W, GB & $/TB CSV": "ops-web-hardware-spec-sheet-csv",
    "Model provider pricing pages text to normalized $/1M token matrix CSV": "ops-web-llm-api-pricing-matrix",
    "Lighthouse JSON reports across URLs to LCP/INP/CLS budget scorecard CSV": "ops-web-lighthouse-cwv-budget",
    "Access-log crawler requests CSV + robots.txt to crawl-waste % report": "ops-web-robots-crawl-budget-map",
    "Weekly category chart snapshots JSON to rank delta & streak tracker CSV": "ops-web-feed-podcast-chart-diff",
    "Foundation grant JSON profiles + org profile to eligible deadline CSV": "ops-web-grant-database-eligibility",
    "NOAA/Open-Meteo daily CSV export to monthly Tmin/Tmax/precip & HDD/CDD": "ops-web-weather-climate-normals",
}
WF_SET = set(TITLE_TO_WF.values())


def _parse_json(text: str) -> Any:
    def _obj_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        d: dict[str, Any] = {}
        for k, v in pairs:
            if k in d:
                raise ValueError("duplicate key")
            d[k] = v
        return d
    def _const(x: str) -> Any:
        raise ValueError("bad const")
    return json.loads(text, object_pairs_hook=_obj_hook, parse_constant=_const)


def _is_plain_int(v: Any) -> bool:
    return type(v) is int


def _digits_only(s: str) -> bool:
    return s != "" and all("0" <= ch <= "9" for ch in s)


def _num_str_ok(s: str) -> bool:
    if type(s) is not str or s == "":
        return False
    t = s[1:] if s.startswith("-") else s
    if t == "" or t.count(".") > 1:
        return False
    parts = t.split(".")
    return all(p != "" and _digits_only(p) for p in parts)


def _to_dec(s: Any) -> Decimal | None:
    if type(s) is str and _num_str_ok(s):
        try:
            return Decimal(s)
        except InvalidOperation:
            return None
    return None


def _dec_norm(d: Decimal) -> str:
    q = d.normalize()
    s = format(q, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def _round2(d: Decimal) -> Decimal:
    import decimal as _decimal
    with _decimal.localcontext() as ctx:
        ctx.rounding = _decimal.ROUND_HALF_UP
        return d.quantize(Decimal("0.01"))


def _round4(d: Decimal) -> Decimal:
    import decimal as _decimal
    with _decimal.localcontext() as ctx:
        ctx.rounding = _decimal.ROUND_HALF_UP
        return d.quantize(Decimal("0.0001"))


def _split_pipe(s: str) -> list[str]:
    return [] if s == "" else s.split("|")


def _ymd_ok(s: str) -> bool:
    if type(s) is not str or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    y, m, d = s[0:4], s[5:7], s[8:10]
    if not (_digits_only(y) and _digits_only(m) and _digits_only(d)):
        return False
    yi, mi, di = int(y), int(m), int(d)
    if mi < 1 or mi > 12 or di < 1 or di > 31:
        return False
    md = {1:31,2:29,3:31,4:30,5:31,6:30,7:31,8:31,9:30,10:31,11:30,12:31}
    if di > md[mi]:
        return False
    if mi == 2 and di == 29:
        if not (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0)):
            return False
    return True


def _ymd_days(s: str) -> int:
    y, m, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
    if m < 3:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d - 719469


def _ver_parse(v: str) -> tuple[int, ...] | None:
    if type(v) is not str or v == "":
        return None
    parts = v.split(".")
    nums: list[int] = []
    for p in parts:
        if not _digits_only(p):
            return None
        nums.append(int(p))
    return tuple(nums)


def _ver_cmp(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    n = max(len(a), len(b))
    aa = a + (0,) * (n - len(a))
    bb = b + (0,) * (n - len(b))
    return (aa > bb) - (aa < bb)


def _extract_title(case_input: str) -> str | None:
    for line in case_input.splitlines():
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if line.startswith(prefix):
                return line[len(prefix):].strip()
    return None


def _extract_bullets(case_input: str) -> dict[str, Any] | None:
    out: dict[str, Any] = {}
    for line in case_input.splitlines():
        if not line.startswith("- "):
            continue
        if ": " not in line[2:]:
            return None
        key, raw = line[2:].split(": ", 1)
        if key == "":
            return None
        # parse value
        if raw == "(empty submission)":
            val: Any = {}
        elif raw == "(no details provided)":
            val = None
        else:
            # try JSON parse for numbers/bools/null/quoted strings/arrays/objects
            try:
                val = _parse_json(raw)
            except Exception:
                # raw string fallback (should not happen for our format)
                val = raw
        if key in out:
            return None
        out[key] = val
    return out


def _fix(msg: str) -> list[str]:
    return [f"FIX: {msg}"]


def _type_name(v: Any) -> str:
    if type(v) is bool:
        return "boolean"
    if type(v) is int:
        return "integer"
    if type(v) is str:
        return "string"
    if type(v) is list:
        return "array"
    if type(v) is dict:
        return "object"
    if v is None:
        return "null"
    return type(v).__name__

def _parse_case_input(case_input: str) -> tuple[str | None, dict[str, Any] | None, list[str]]:
    title = _extract_title(case_input)
    if title is None:
        return None, None, _fix("could not find a title row in the input")
    wf = TITLE_TO_WF.get(title)
    if wf is None:
        return None, None, _fix("title row does not match a known workflow title")
    bullets = _extract_bullets(case_input)
    if bullets is None:
        return wf, None, _fix("could not parse input bullet lines")
    return wf, bullets, []


def _deep_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        if isinstance(a, bool) or isinstance(b, bool):
            return type(a) is type(b) and a == b
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_deep_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(_deep_equal(x, y) for x, y in zip(a, b))
    return a == b


def check_runtime(case_input: str, output_text: str) -> list[str]:
    wf_expected, bullets, errs = _parse_case_input(case_input)
    if errs:
        return errs
    raw = output_text.strip()
    if not raw:
        return _fix("output is empty")
    try:
        obj = _parse_json(raw)
    except Exception:
        return _fix("output is not valid compact JSON")
    if type(obj) is not dict:
        return _fix("output must be a JSON object")
    # allow two shapes: extraction {"workflow","fields"} or rendered result
    if set(obj.keys()) == {"workflow", "fields"}:
        wf = obj.get("workflow")
        if type(wf) is not str:
            return _fix("workflow value must be a string")
        if wf != wf_expected:
            return _fix("workflow does not match the title row in SKILL.md")
        fields = obj.get("fields")
        if type(fields) is not dict:
            return _fix("fields must be a JSON object")
        if bullets is None:
            return _fix("could not parse input bullet lines")
        # key set and order check
        in_keys = list(bullets.keys())
        out_keys = list(fields.keys())
        if set(out_keys) != set(in_keys):
            if len(set(in_keys) - set(out_keys)) > 0:
                return _fix("one or more input bullets are missing from fields")
            return _fix("fields contains an unexpected key not present in the input")
        if out_keys != in_keys:
            return _fix("fields keys must preserve input bullet order")
        # type/value check verbatim
        for k in in_keys:
            ev = bullets[k]
            gv = fields[k]
            if not _deep_equal(ev, gv):
                return _fix("a field value does not match the corresponding input bullet")
        return []
    # rendered output shape - validate minimally
    if "task_id" not in obj or "status" not in obj:
        return _fix("output object is missing required keys")
    if type(obj.get("task_id")) is not str:
        return _fix("task_id must be a string")
    if obj.get("task_id") not in WF_SET:
        return _fix("task_id is not a recognized workflow")
    if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
        return _fix("status value is not recognized")
    if obj.get("task_id") != wf_expected:
        return _fix("task_id does not match the request title row in SKILL.md")
    if bullets is None:
        return _fix("could not parse input bullet lines")
    expected = VERIFIERS[wf_expected](wf_expected, bullets)
    if not _deep_equal(obj, expected):
        return _fix("output disagrees with input bullets. Never emit empty fields:{} when bullets exist. Copy every explicit '- key: value' bullet verbatim as one JSON text value wrapped in one pair of quotes ONLY (never double-quote and never split into an array or object). Compact one-line JSON only.")
    return []

# ---------------- independent clean-room verifiers ----------------

def _bad(wf: str, code: str) -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(keys)}


def _req(wf: str, fields: Any, keys: list[str]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if type(fields) is not dict:
        return _bad(wf, "bad_shape"), {}
    for k in fields:
        if type(k) is not str:
            return _bad(wf, "bad_shape"), {}
    missing = [k for k in keys if k not in fields]
    if missing:
        return _miss(wf, missing), {}
    return None, fields


def _s(v: Any) -> str | None:
    return v if type(v) is str else None


def _i(v: Any) -> int | None:
    return v if type(v) is int else None


def _d(v: Any) -> Decimal | None:
    if type(v) is str:
        return _to_dec(v)
    return None


def _d_from(v: Any) -> Decimal | None:
    if type(v) is int:
        return Decimal(v)
    if type(v) is str:
        return _to_dec(v)
    return None


def _v_osv(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["ecosystem", "packages", "advisories"])
    if pre:
        return pre
    ecosystem, packages_s, advisories_s = _s(f.get("ecosystem")), _s(f.get("packages")), _s(f.get("advisories"))
    if ecosystem is None or packages_s is None or advisories_s is None or ecosystem.strip() == "":
        return _bad(wf, "bad_input")
    pkg_versions: dict[str, tuple[int, ...]] = {}
    for item in _split_pipe(packages_s):
        if "=" not in item:
            return _bad(wf, "bad_input")
        name, ver = item.split("=", 1)
        vt = _ver_parse(ver)
        if name == "" or vt is None or name in pkg_versions:
            return _bad(wf, "bad_input")
        pkg_versions[name] = vt
    affected: list[str] = []
    hi = 0
    for item in _split_pipe(advisories_s):
        parts = item.split(",")
        if len(parts) != 5:
            return _bad(wf, "bad_input")
        cve, pkg, intro_s, fixed_s, sev = parts
        intro_t = _ver_parse(intro_s)
        fixed_t = _ver_parse(fixed_s) if fixed_s != "" else None
        if cve == "" or pkg == "" or sev == "" or intro_t is None:
            return _bad(wf, "bad_input")
        if fixed_s != "" and fixed_t is None:
            return _bad(wf, "bad_input")
        if pkg in pkg_versions:
            cur = pkg_versions[pkg]
            ge_intro = _ver_cmp(cur, intro_t) >= 0
            lt_fixed = True if fixed_t is None else _ver_cmp(cur, fixed_t) < 0
            if ge_intro and lt_fixed:
                affected.append(cve + ":" + pkg + ":" + ".".join(str(x) for x in cur) + ":" + sev)
                if sev.upper() in ("HIGH", "CRITICAL"):
                    hi += 1
    affected.sort()
    return {"task_id": wf, "status": "valid", "affected": "|".join(affected), "affected_count": len(affected), "high_or_critical_count": hi}


def _v_fr(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["agency", "rules"])
    if pre:
        return pre
    agency, rules_s = _s(f.get("agency")), _s(f.get("rules"))
    if agency is None or rules_s is None or agency.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    seen = set()
    for item in _split_pipe(rules_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        doc, cite, due, rtype = parts
        if doc == "" or cite == "" or rtype == "" or not _ymd_ok(due) or doc in seen:
            return _bad(wf, "bad_input")
        seen.add(doc)
        rows.append((due, doc, cite, rtype))
    rows.sort(key=lambda x: (x[0], x[1]))
    return {"task_id": wf, "status": "valid", "agency": agency, "docket_count": len(rows), "dockets": "|".join(f"{d}:{doc}:{fr}:{rt}" for d, doc, fr, rt in rows)}


def _v_uspto(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["owner", "records"])
    if pre:
        return pre
    owner, records_s = _s(f.get("owner")), _s(f.get("records"))
    if owner is None or records_s is None or owner.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    seen = set()
    for item in _split_pipe(records_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        serial, mark, classes_s, renewal = parts
        if serial == "" or mark == "" or renewal == "" or serial in seen or not _ymd_ok(renewal):
            return _bad(wf, "bad_input")
        seen.add(serial)
        nums = []
        for c in classes_s.split(";"):
            if not _digits_only(c):
                return _bad(wf, "bad_input")
            nums.append(int(c))
        nums = sorted(set(nums))
        rows.append((renewal, serial, mark, ";".join(str(n) for n in nums)))
    rows.sort(key=lambda x: (x[0], x[1]))
    return {"task_id": wf, "status": "valid", "owner": owner, "record_count": len(rows), "records": "|".join(f"{serial}:{mark}:{cls}:{renewal}" for renewal, serial, mark, cls in rows)}


def _v_form4(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["issuer", "filings"])
    if pre:
        return pre
    issuer, filings_s = _s(f.get("issuer")), _s(f.get("filings"))
    if issuer is None or filings_s is None or issuer.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(filings_s):
        parts = item.split(",")
        if len(parts) != 6:
            return _bad(wf, "bad_input")
        insider, tx_date, code, shares_s, price_s, post_s = parts
        shares, price, post = _d(shares_s), _d(price_s), _d(post_s)
        if insider == "" or code not in ("P", "S", "A") or not _ymd_ok(tx_date):
            return _bad(wf, "bad_input")
        if shares is None or price is None or post is None or shares < 0 or price < 0 or post < 0:
            return _bad(wf, "bad_input")
        rows.append((tx_date, insider, code, _dec_norm(shares), _dec_norm(price), _dec_norm(post)))
    rows.sort(key=lambda x: (x[0], x[1], x[2]))
    buy = sum(1 for r in rows if r[2] == "P")
    sell = sum(1 for r in rows if r[2] == "S")
    return {"task_id": wf, "status": "valid", "issuer": issuer, "trade_count": len(rows), "buy_count": buy, "sell_count": sell, "trades": "|".join(f"{d}:{ins}:{code}:{sh}:{pr}:{po}" for d, ins, code, sh, pr, po in rows)}


def _v_fec(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["committee", "cap", "contributions"])
    if pre:
        return pre
    committee = _s(f.get("committee"))
    cap = _d_from(f.get("cap"))
    contrib_s = _s(f.get("contributions"))
    if committee is None or contrib_s is None or committee.strip() == "" or cap is None or cap <= 0:
        return _bad(wf, "bad_input")
    totals: dict[str, Decimal] = {}
    for item in _split_pipe(contrib_s):
        parts = item.split(",")
        if len(parts) != 2:
            return _bad(wf, "bad_input")
        donor, amt_s = parts
        amt = _d(amt_s)
        if donor == "" or amt is None or amt < 0:
            return _bad(wf, "bad_input")
        totals[donor] = totals.get(donor, Decimal(0)) + amt
    items = sorted(totals.items(), key=lambda x: x[0])
    total = sum((a for _, a in items), Decimal(0))
    over = [f"{d}:{_dec_norm(a-cap)}" for d, a in items if a > cap]
    return {"task_id": wf, "status": "valid", "committee": committee, "donor_count": len(items), "total": _dec_norm(total), "over_cap": "|".join(over), "over_cap_count": len(over), "subtotals": "|".join(f"{d}:{_dec_norm(a)}" for d, a in items)}

def _v_rfp(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["agency", "notices"])
    if pre:
        return pre
    agency, notices_s = _s(f.get("agency")), _s(f.get("notices"))
    if agency is None or notices_s is None or agency.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    seen = set()
    for item in _split_pipe(notices_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        sol, naics, deadline, set_aside = parts
        if sol == "" or naics == "" or set_aside == "" or not _digits_only(naics) or not _ymd_ok(deadline) or sol in seen:
            return _bad(wf, "bad_input")
        seen.add(sol)
        rows.append((deadline, sol, naics, set_aside))
    rows.sort(key=lambda x: (x[0], x[1]))
    return {"task_id": wf, "status": "valid", "agency": agency, "notice_count": len(rows), "notices": "|".join(f"{sol}:{naics}:{dl}:{sa}" for dl, sol, naics, sa in rows)}


def _v_job(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["currency", "listings"])
    if pre:
        return pre
    currency, listings_s = _s(f.get("currency")), _s(f.get("listings"))
    if currency is None or listings_s is None or currency.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(listings_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        job_id, amount_s, period, hours_s = parts
        amount, hours = _d(amount_s), _d(hours_s)
        if job_id == "" or amount is None or hours is None or amount < 0 or hours <= 0:
            return _bad(wf, "bad_input")
        if period == "hourly":
            annual = amount * hours * Decimal(52)
        elif period == "monthly":
            annual = amount * Decimal(12)
        elif period == "annual":
            annual = amount
        else:
            return _bad(wf, "bad_input")
        rows.append((job_id, annual, period))
    rows.sort(key=lambda x: (-x[1], x[0]))
    return {"task_id": wf, "status": "valid", "currency": currency, "listing_count": len(rows), "annualized": "|".join(f"{jid}:{_dec_norm(ann)}:{per}" for jid, ann, per in rows)}


def _v_realestate(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["market", "subject_sqft", "comps"])
    if pre:
        return pre
    market = _s(f.get("market"))
    subject_sqft = _d_from(f.get("subject_sqft"))
    comps_s = _s(f.get("comps"))
    if market is None or comps_s is None or market.strip() == "" or subject_sqft is None or subject_sqft <= 0:
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(comps_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        comp_id, price_s, sqft_s, dist_s = parts
        price, sqft, dist = _d(price_s), _d(sqft_s), _d(dist_s)
        if comp_id == "" or price is None or sqft is None or dist is None or price < 0 or sqft <= 0 or dist < 0:
            return _bad(wf, "bad_input")
        rows.append((comp_id, price / sqft, dist))
    if not rows:
        return _bad(wf, "bad_input")
    pps_vals = sorted(r[1] for r in rows)
    n = len(pps_vals)
    mid = n // 2
    median = pps_vals[mid] if n % 2 == 1 else (pps_vals[mid - 1] + pps_vals[mid]) / Decimal(2)
    median_2 = _round2(median)
    suggested_2 = _round2(subject_sqft * median_2)
    rows_sorted = sorted(rows, key=lambda x: (x[2], x[0]))
    return {"task_id": wf, "status": "valid", "market": market, "comp_count": len(rows_sorted), "median_price_per_sqft": _dec_norm(median_2), "suggested_price": _dec_norm(suggested_2), "comps": "|".join(f"{cid}:{_dec_norm(pps)}:{_dec_norm(dist)}" for cid, pps, dist in rows_sorted)}


def _v_flight(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["origin", "destination", "itineraries"])
    if pre:
        return pre
    origin, destination, itin_s = _s(f.get("origin")), _s(f.get("destination")), _s(f.get("itineraries"))
    if origin is None or destination is None or itin_s is None or origin.strip() == "" or destination.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(itin_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        itin_id, minutes_s, stops_s, price_s = parts
        if itin_id == "" or not _digits_only(minutes_s) or not _digits_only(stops_s):
            return _bad(wf, "bad_input")
        minutes, stops = int(minutes_s), int(stops_s)
        price = _d(price_s)
        if minutes <= 0 or price is None or price < 0:
            return _bad(wf, "bad_input")
        uphr = _round2(price / (Decimal(minutes) / Decimal(60)))
        rows.append((itin_id, minutes, stops, price, uphr))
    rows.sort(key=lambda x: (x[4], x[1], x[0]))
    best = rows[0][0] if rows else ""
    return {"task_id": wf, "status": "valid", "origin": origin, "destination": destination, "itinerary_count": len(rows), "best_itinerary": best, "ranked": "|".join(f"{iid}:{mins}:{stops}:{_dec_norm(price)}:{_dec_norm(uphr)}" for iid, mins, stops, price, uphr in rows)}


def _v_changelog(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["vendor", "as_of", "entries"])
    if pre:
        return pre
    vendor, as_of, entries_s = _s(f.get("vendor")), _s(f.get("as_of")), _s(f.get("entries"))
    if vendor is None or as_of is None or entries_s is None or vendor.strip() == "" or not _ymd_ok(as_of):
        return _bad(wf, "bad_input")
    as_of_n = _ymd_days(as_of)
    rows = []
    for item in _split_pipe(entries_s):
        parts = item.split(",")
        if len(parts) != 3:
            return _bad(wf, "bad_input")
        api, dep_on, sun_on = parts
        if api == "" or not _ymd_ok(dep_on) or not _ymd_ok(sun_on):
            return _bad(wf, "bad_input")
        days = _ymd_days(sun_on) - as_of_n
        rows.append((sun_on, api, days, dep_on))
    rows.sort(key=lambda x: (x[0], x[1]))
    overdue = sum(1 for r in rows if r[2] < 0)
    return {"task_id": wf, "status": "valid", "vendor": vendor, "entry_count": len(rows), "overdue_count": overdue, "entries": "|".join(f"{api}:{dep}:{sun}:{days}" for sun, api, days, dep in rows)}

def _v_wikidata(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["dataset", "rows"])
    if pre:
        return pre
    dataset, rows_s = _s(f.get("dataset")), _s(f.get("rows"))
    if dataset is None or rows_s is None or dataset.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    seen = set()
    dups = set()
    invalid = 0
    null_labels = 0
    for item in _split_pipe(rows_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        qid, pid, label, value = parts
        if not (type(qid) is str and len(qid) >= 2 and qid[0] == "Q" and _digits_only(qid[1:])):
            invalid += 1
        if not (type(pid) is str and len(pid) >= 2 and pid[0] == "P" and _digits_only(pid[1:])):
            invalid += 1
        if label == "" or label.lower() == "null":
            null_labels += 1
        if qid in seen:
            dups.add(qid)
        seen.add(qid)
        rows.append((qid, pid, label, value))
    rows.sort(key=lambda x: (x[0], x[1], x[2]))
    dup_list = sorted(dups)
    return {"task_id": wf, "status": "valid", "dataset": dataset, "row_count": len(rows), "invalid_id_count": invalid, "null_label_count": null_labels, "duplicate_qids": "|".join(dup_list), "duplicate_qid_count": len(dup_list), "rows": "|".join(f"{q}:{p}:{lab}:{val}" for q, p, lab, val in rows)}


def _v_table(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["table_name", "cells"])
    if pre:
        return pre
    table_name, cells_s = _s(f.get("table_name")), _s(f.get("cells"))
    if table_name is None or cells_s is None or table_name.strip() == "":
        return _bad(wf, "bad_input")
    cells = []
    max_r = 0
    max_c = 0
    for item in _split_pipe(cells_s):
        parts = item.split(",")
        if len(parts) != 5:
            return _bad(wf, "bad_input")
        r_s, c_s, rs_s, cs_s, val = parts
        if not all(_digits_only(x) for x in (r_s, c_s, rs_s, cs_s)):
            return _bad(wf, "bad_input")
        r, c, rs, cs = int(r_s), int(c_s), int(rs_s), int(cs_s)
        if r < 0 or c < 0 or rs <= 0 or cs <= 0:
            return _bad(wf, "bad_input")
        cells.append((r, c, rs, cs, val))
        if r + rs > max_r:
            max_r = r + rs
        if c + cs > max_c:
            max_c = c + cs
    if max_r > 100 or max_c > 100 or max_r * max_c > 10000:
        return _bad(wf, "bad_input")
    grid = [["" for _ in range(max_c)] for _ in range(max_r)]
    for r, c, rs, cs, val in cells:
        for rr in range(r, r + rs):
            for cc in range(c, c + cs):
                if grid[rr][cc] != "":
                    return _bad(wf, "bad_input")
                grid[rr][cc] = val
    return {"task_id": wf, "status": "valid", "table_name": table_name, "row_count": max_r, "col_count": max_c, "rows": "|".join(";".join(row) for row in grid)}


def _v_benchmark(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["benchmark", "scale", "results"])
    if pre:
        return pre
    benchmark, scale_s, results_s = _s(f.get("benchmark")), _s(f.get("scale")), _s(f.get("results"))
    if benchmark is None or scale_s is None or results_s is None or benchmark.strip() == "" or scale_s not in ("1", "100"):
        return _bad(wf, "bad_input")
    scale = Decimal(scale_s)
    rows = []
    seen = set()
    for item in _split_pipe(results_s):
        parts = item.split(",")
        if len(parts) != 2:
            return _bad(wf, "bad_input")
        model, score_s = parts
        score = _d(score_s)
        if model == "" or model in seen or score is None or score < 0:
            return _bad(wf, "bad_input")
        seen.add(model)
        norm = score * Decimal(100) if scale == Decimal(1) else score
        if norm < 0 or norm > 100:
            return _bad(wf, "bad_input")
        rows.append((model, _round2(norm)))
    rows.sort(key=lambda x: (-x[1], x[0]))
    top = rows[0][0] if rows else ""
    return {"task_id": wf, "status": "valid", "benchmark": benchmark, "model_count": len(rows), "top_model": top, "scores": "|".join(f"{m}:{_dec_norm(s)}" for m, s in rows)}


def _v_hardware(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["category", "items"])
    if pre:
        return pre
    category, items_s = _s(f.get("category")), _s(f.get("items"))
    if category is None or items_s is None or category.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(items_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        name, tdp_s, cap_s, price_s = parts
        tdp, cap, price = _d(tdp_s), _d(cap_s), _d(price_s)
        if name == "" or tdp is None or cap is None or price is None or tdp < 0 or cap <= 0 or price < 0:
            return _bad(wf, "bad_input")
        per_tb = _round2(price / (cap / Decimal(1024)))
        rows.append((name, _round2(tdp), _round2(cap), per_tb))
    rows.sort(key=lambda x: (x[3], x[0]))
    return {"task_id": wf, "status": "valid", "category": category, "item_count": len(rows), "items": "|".join(f"{n}:{_dec_norm(tdp)}:{_dec_norm(cap)}:{_dec_norm(ptb)}" for n, tdp, cap, ptb in rows)}


def _v_llm_pricing(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["provider", "models"])
    if pre:
        return pre
    provider, models_s = _s(f.get("provider")), _s(f.get("models"))
    if provider is None or models_s is None or provider.strip() == "":
        return _bad(wf, "bad_input")
    rows = []
    seen = set()
    for item in _split_pipe(models_s):
        parts = item.split(",")
        if len(parts) != 3:
            return _bad(wf, "bad_input")
        model, in_s, out_s = parts
        inp, outp = _d(in_s), _d(out_s)
        if model == "" or model in seen or inp is None or outp is None or inp < 0 or outp < 0:
            return _bad(wf, "bad_input")
        seen.add(model)
        blend = _round4((inp + outp) / Decimal(2))
        rows.append((model, _round4(inp), _round4(outp), blend))
    rows.sort(key=lambda x: (x[3], x[0]))
    cheapest = rows[0][0] if rows else ""
    return {"task_id": wf, "status": "valid", "provider": provider, "model_count": len(rows), "cheapest_model": cheapest, "models": "|".join(f"{m}:{_dec_norm(i)}:{_dec_norm(o)}:{_dec_norm(b)}" for m, i, o, b in rows)}

def _v_lighthouse(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["site", "budgets", "pages"])
    if pre:
        return pre
    site, budgets_s, pages_s = _s(f.get("site")), _s(f.get("budgets")), _s(f.get("pages"))
    if site is None or budgets_s is None or pages_s is None or site.strip() == "":
        return _bad(wf, "bad_input")
    bparts = budgets_s.split(",")
    if len(bparts) != 3:
        return _bad(wf, "bad_input")
    lcp_b, inp_b, cls_b = _d(bparts[0]), _d(bparts[1]), _d(bparts[2])
    if lcp_b is None or inp_b is None or cls_b is None or lcp_b <= 0 or inp_b <= 0 or cls_b < 0:
        return _bad(wf, "bad_input")
    rows = []
    for item in _split_pipe(pages_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        url, lcp_s, inp_s, cls_s = parts
        lcp, inp, cls = _d(lcp_s), _d(inp_s), _d(cls_s)
        if url == "" or lcp is None or inp is None or cls is None or lcp < 0 or inp < 0 or cls < 0:
            return _bad(wf, "bad_input")
        fails = []
        if lcp > lcp_b:
            fails.append("LCP")
        if inp > inp_b:
            fails.append("INP")
        if cls > cls_b:
            fails.append("CLS")
        verdict = "PASS" if not fails else "FAIL:" + "+".join(fails)
        rows.append((url, _dec_norm(lcp), _dec_norm(inp), _dec_norm(cls), verdict))
    rows.sort(key=lambda x: x[0])
    pass_count = sum(1 for r in rows if r[4] == "PASS")
    return {"task_id": wf, "status": "valid", "site": site, "page_count": len(rows), "pass_count": pass_count, "fail_count": len(rows) - pass_count, "scorecard": "|".join(f"{u}:{l}:{i}:{c}:{v}" for u, l, i, c, v in rows)}


def _v_robots(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["host", "disallowed_prefixes", "requests"])
    if pre:
        return pre
    host, dis_s, req_s = _s(f.get("host")), _s(f.get("disallowed_prefixes")), _s(f.get("requests"))
    if host is None or dis_s is None or req_s is None or host.strip() == "":
        return _bad(wf, "bad_input")
    prefixes = [p for p in dis_s.split(";") if p != ""] if dis_s != "" else []
    for p in prefixes:
        if not p.startswith("/"):
            return _bad(wf, "bad_input")
    rows = []
    total = 0
    wasted = 0
    for item in _split_pipe(req_s):
        parts = item.split(",")
        if len(parts) != 2:
            return _bad(wf, "bad_input")
        path, count_s = parts
        if path == "" or not path.startswith("/") or not _digits_only(count_s):
            return _bad(wf, "bad_input")
        count = int(count_s)
        blocked = any(path.startswith(p) for p in prefixes)
        rows.append((path, count, blocked))
        total += count
        if blocked:
            wasted += count
    rows.sort(key=lambda x: (-x[1], x[0]))
    pct = (Decimal(wasted) * Decimal(100) / Decimal(total)) if total > 0 else Decimal(0)
    pct2 = _round2(pct)
    return {"task_id": wf, "status": "valid", "host": host, "total_requests": total, "wasted_requests": wasted, "waste_pct": _dec_norm(pct2), "paths": "|".join(f"{p}:{c}:{'blocked' if b else 'allowed'}" for p, c, b in rows)}


def _v_podcast(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["category", "current_week", "previous_week", "current", "previous"])
    if pre:
        return pre
    category = _s(f.get("category"))
    current_week = _s(f.get("current_week"))
    previous_week = _s(f.get("previous_week"))
    current_s = _s(f.get("current"))
    previous_s = _s(f.get("previous"))
    if None in (category, current_week, previous_week, current_s, previous_s) or category.strip() == "" or current_week.strip() == "" or previous_week.strip() == "":
        return _bad(wf, "bad_input")
    def parse_chart(s: str) -> dict[str, int] | None:
        out: dict[str, int] = {}
        for item in _split_pipe(s):
            parts = item.split(",")
            if len(parts) != 2:
                return None
            show, rank_s = parts
            if show == "" or not _digits_only(rank_s):
                return None
            rank = int(rank_s)
            if rank <= 0 or show in out:
                return None
            out[show] = rank
        return out
    cur = parse_chart(current_s)  # type: ignore[arg-type]
    prev = parse_chart(previous_s)  # type: ignore[arg-type]
    if cur is None or prev is None:
        return _bad(wf, "bad_input")
    rows = []
    new_c = up_c = down_c = 0
    for show, rank in cur.items():
        if show in prev:
            delta = prev[show] - rank
            if delta > 0:
                delta_s = "+" + str(delta)
                up_c += 1
            elif delta < 0:
                delta_s = str(delta)
                down_c += 1
            else:
                delta_s = "0"
            prev_rank_s = str(prev[show])
        else:
            delta_s = "new"
            prev_rank_s = "-"
            new_c += 1
        rows.append((rank, show, prev_rank_s, delta_s))
    rows.sort(key=lambda x: (x[0], x[1]))
    return {"task_id": wf, "status": "valid", "category": category, "current_week": current_week, "previous_week": previous_week, "entry_count": len(rows), "new_count": new_c, "up_count": up_c, "down_count": down_c, "chart": "|".join(f"{rank}:{show}:{pr}:{d}" for rank, show, pr, d in rows)}


def _v_grant(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["org_state", "org_focus", "min_amount", "grants"])
    if pre:
        return pre
    org_state = _s(f.get("org_state"))
    org_focus = _s(f.get("org_focus"))
    min_amount = _d_from(f.get("min_amount"))
    grants_s = _s(f.get("grants"))
    if org_state is None or org_focus is None or grants_s is None or org_state.strip() == "" or org_focus.strip() == "" or min_amount is None or min_amount < 0:
        return _bad(wf, "bad_input")
    org_focus_n = org_focus.strip().lower()
    eligible = []
    for item in _split_pipe(grants_s):
        parts = item.split(",")
        if len(parts) != 5:
            return _bad(wf, "bad_input")
        gid, states_s, focus_s, amount_s, deadline = parts
        amount = _d(amount_s)
        if gid == "" or states_s == "" or focus_s == "" or amount is None or amount < 0 or not _ymd_ok(deadline):
            return _bad(wf, "bad_input")
        states = [x.strip() for x in states_s.split(";") if x.strip() != ""]
        focuses = [x.strip().lower() for x in focus_s.split(";") if x.strip() != ""]
        state_ok = ("ANY" in states) or (org_state in states)
        focus_ok = ("any" in focuses) or (org_focus_n in focuses)
        if state_ok and focus_ok and amount >= min_amount:
            eligible.append((deadline, gid, amount))
    eligible.sort(key=lambda x: (x[0], x[1]))
    return {"task_id": wf, "status": "valid", "org_state": org_state, "org_focus": org_focus, "eligible_count": len(eligible), "eligible": "|".join(f"{gid}:{_dec_norm(amt)}:{dl}" for dl, gid, amt in eligible)}


def _v_weather(wf: str, fields: Any) -> dict[str, Any]:
    pre, f = _req(wf, fields, ["station", "base_c", "days"])
    if pre:
        return pre
    station = _s(f.get("station"))
    base_c = _d_from(f.get("base_c"))
    days_s = _s(f.get("days"))
    if station is None or days_s is None or station.strip() == "" or base_c is None:
        return _bad(wf, "bad_input")
    months: dict[str, dict[str, Any]] = {}
    for item in _split_pipe(days_s):
        parts = item.split(",")
        if len(parts) != 4:
            return _bad(wf, "bad_input")
        day, tmin_s, tmax_s, precip_s = parts
        if not _ymd_ok(day):
            return _bad(wf, "bad_input")
        tmin, tmax, precip = _d(tmin_s), _d(tmax_s), _d(precip_s)
        if tmin is None or tmax is None or precip is None or tmax < tmin or precip < 0:
            return _bad(wf, "bad_input")
        avg = (tmin + tmax) / Decimal(2)
        hdd = base_c - avg
        cdd = avg - base_c
        if hdd < 0:
            hdd = Decimal(0)
        if cdd < 0:
            cdd = Decimal(0)
        m = months.setdefault(day[0:7], {"tmin_sum": Decimal(0), "tmax_sum": Decimal(0), "precip_sum": Decimal(0), "hdd": Decimal(0), "cdd": Decimal(0), "n": 0})
        m["tmin_sum"] += tmin
        m["tmax_sum"] += tmax
        m["precip_sum"] += precip
        m["hdd"] += hdd
        m["cdd"] += cdd
        m["n"] += 1
    rows = []
    for month in sorted(months.keys()):
        m = months[month]
        n = Decimal(m["n"])
        rows.append(f"{month}:{_dec_norm(_round2(m['tmin_sum']/n))}:{_dec_norm(_round2(m['tmax_sum']/n))}:{_dec_norm(_round2(m['precip_sum']))}:{_dec_norm(_round2(m['hdd']))}:{_dec_norm(_round2(m['cdd']))}")
    return {"task_id": wf, "status": "valid", "station": station, "base_c": _dec_norm(base_c), "month_count": len(rows), "months": "|".join(rows)}


VERIFIERS = {
    "ops-web-osv-cve-package-match": _v_osv,
    "ops-web-federal-register-docket": _v_fr,
    "ops-web-uspto-trademark-status": _v_uspto,
    "ops-web-sec-form4-insider-csv": _v_form4,
    "ops-web-fec-campaign-filing-sum": _v_fec,
    "ops-web-public-bid-rfp-matrix": _v_rfp,
    "ops-web-job-posting-salary-norm": _v_job,
    "ops-web-real-estate-comp-table": _v_realestate,
    "ops-web-flight-fare-calendar-csv": _v_flight,
    "ops-web-changelog-vendor-diff": _v_changelog,
    "ops-web-wikidata-sparql-csv-qa": _v_wikidata,
    "ops-web-html-table-rowspan-norm": _v_table,
    "ops-web-benchmark-leaderboard": _v_benchmark,
    "ops-web-hardware-spec-sheet-csv": _v_hardware,
    "ops-web-llm-api-pricing-matrix": _v_llm_pricing,
    "ops-web-lighthouse-cwv-budget": _v_lighthouse,
    "ops-web-robots-crawl-budget-map": _v_robots,
    "ops-web-feed-podcast-chart-diff": _v_podcast,
    "ops-web-grant-database-eligibility": _v_grant,
    "ops-web-weather-climate-normals": _v_weather,
}


def _render_from_extraction(obj: dict[str, Any]) -> dict[str, Any] | None:
    wf = obj.get("workflow")
    fields = obj.get("fields")
    if type(wf) is not str or wf not in VERIFIERS:
        return None
    return VERIFIERS[wf](wf, fields)


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    try:
        out = _parse_json(output_text.strip())
    except Exception:
        return _fix("output is not valid compact JSON")
    expected = case_obj.get("expected")
    if type(expected) is not dict:
        return _fix("case expected value is malformed")
    # If output is extraction JSON, compute expected rendered result and compare to expected
    if type(out) is dict and set(out.keys()) == {"workflow", "fields"}:
        rendered = _render_from_extraction(out)
        if rendered is None:
            return _fix("could not verify extracted fields")
        if not _deep_equal(rendered, expected):
            return _fix("extracted fields do not produce the expected verified result")
        return []
    # If output is already rendered, compare directly
    if not _deep_equal(out, expected):
        return _fix("output does not match the expected verified result")
    # also sanity: if we can parse input, verify deterministically
    wf_expected, bullets, perr = _parse_case_input(case_obj.get("input", ""))
    if not perr and wf_expected is not None and bullets is not None:
        vr = VERIFIERS[wf_expected](wf_expected, bullets)
        if not _deep_equal(vr, expected):
            return _fix("case expected is not consistent with deterministic verification")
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
