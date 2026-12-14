#!/usr/bin/env python3
"""Two-layer checker for the cx-demo-tenant-expiry-audit card engine.

Layer 1, runtime: reads only the case brief, recomputes the whole answer with
the same Decimal rules, and compares every copied entity, date, id, count and
tie-out. It never reads the expected answer. Layer 2, grade: one dedicated
strict comparison per task against the case expected card. Pure standard
library, read-only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

## ==== shared core begin ====
TASK_IDS = (
    "cx-demo-tenant-expiry-audit",
    "cx-departed-rep-orphan-audit",
    "cx-depot-repair-quote-tieout",
    "cx-design-token-drift-audit",
    "cx-devportal-snippet-parity",
    "cx-digital-sku-checksum-audit",
    "cx-directmail-cass-suppression",
    "cx-disavow-syntax-dedupe-lint",
    "cx-discontinued-sku-301-map",
    "cx-discount-comm-haircut-calc",
    "cx-distributor-pos-inv-tie",
    "cx-dmca-notice-statute-lint",
    "cx-dogfood-blocker-triage",
    "cx-domain-dns-txt-verify-qa",
    "cx-dpia-field-retention-qa",
    "cx-driver-root-cause-table",
    "cx-dropship-vendor-route-calc",
    "cx-dsar-export-package-audit",
    "cx-dunning-grace-suspend-date",
    "cx-dunning-retry-recovery-tie",
)

REQUIRED = {
    "cx-demo-tenant-expiry-audit": ("Entity", "Date", "Rule", "Tenants"),
    "cx-departed-rep-orphan-audit": ("Entity", "Date", "Roster", "Joinpairs"),
    "cx-depot-repair-quote-tieout": ("Entity", "Date", "Rates", "Repairjobs"),
    "cx-design-token-drift-audit": ("Entity", "Date", "Tokens", "Stylerows"),
    "cx-devportal-snippet-parity": ("Entity", "Date", "Spec", "Snippets"),
    "cx-digital-sku-checksum-audit": ("Entity", "Date", "Limits", "Skumanifest"),
    "cx-directmail-cass-suppression": ("Entity", "Date", "Rule", "Mailrows"),
    "cx-disavow-syntax-dedupe-lint": ("Entity", "Date", "Rule", "Disavowlines"),
    "cx-discontinued-sku-301-map": ("Entity", "Date", "Tree", "Redirectrows"),
    "cx-discount-comm-haircut-calc": ("Entity", "Date", "Policy", "Dealrows"),
    "cx-distributor-pos-inv-tie": ("Entity", "Date", "Rule", "Tieoutrows"),
    "cx-dmca-notice-statute-lint": ("Entity", "Date", "Order", "Noticerows"),
    "cx-dogfood-blocker-triage": ("Entity", "Date", "Gate", "Reportrows"),
    "cx-domain-dns-txt-verify-qa": ("Entity", "Date", "Claim", "Txtrows"),
    "cx-dpia-field-retention-qa": ("Entity", "Date", "Rule", "Fieldrows"),
    "cx-driver-root-cause-table": ("Entity", "Date", "Prior", "Ticketrows"),
    "cx-dropship-vendor-route-calc": ("Entity", "Date", "Order", "Vendorrows"),
    "cx-dsar-export-package-audit": ("Entity", "Date", "Requested", "Archiverows"),
    "cx-dunning-grace-suspend-date": ("Entity", "Date", "Policy", "Failurerows"),
    "cx-dunning-retry-recovery-tie": ("Entity", "Date", "Schedule", "Attemptrows"),
}

ECHO = {
    "cx-demo-tenant-expiry-audit": ("entity", "date", "purge"),
    "cx-departed-rep-orphan-audit": ("entity", "date", "orphan_ids"),
    "cx-depot-repair-quote-tieout": ("entity", "date"),
    "cx-design-token-drift-audit": ("entity", "date"),
    "cx-devportal-snippet-parity": ("entity", "date"),
    "cx-digital-sku-checksum-audit": ("entity", "date"),
    "cx-directmail-cass-suppression": ("entity", "date"),
    "cx-disavow-syntax-dedupe-lint": ("entity", "date"),
    "cx-discontinued-sku-301-map": ("entity", "date"),
    "cx-discount-comm-haircut-calc": ("entity", "date"),
    "cx-distributor-pos-inv-tie": ("entity", "date"),
    "cx-dmca-notice-statute-lint": ("entity", "date"),
    "cx-dogfood-blocker-triage": ("entity", "date"),
    "cx-domain-dns-txt-verify-qa": ("entity", "date"),
    "cx-dpia-field-retention-qa": ("entity", "date"),
    "cx-driver-root-cause-table": ("entity", "date"),
    "cx-dropship-vendor-route-calc": ("entity", "date", "chosen"),
    "cx-dsar-export-package-audit": ("entity", "date"),
    "cx-dunning-grace-suspend-date": ("entity", "date"),
    "cx-dunning-retry-recovery-tie": ("entity", "date"),
}

LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*):[ ]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _-]*)=[ ]*(.+)$")
BULLET_RE = re.compile(r"^[-*+][ ]+")
SKIP_LABELS = {"task", "task id", "task_id"}
DEPT_MAP = {"ship": "Carrier", "refund": "Billing", "bug": "Product", "policy": "Policy"}


class CardError(Exception):
    """A task card that cannot be solved as printed."""


def _dec(text: str, label: str) -> Decimal:
    try:
        value = Decimal(str(text).replace(",", ""))
    except InvalidOperation as exc:
        raise CardError(f"{label} must be a number") from exc
    if not value.is_finite():
        raise CardError(f"{label} must be a finite number")
    return value


def _int(text: str, label: str) -> int:
    try:
        return int(str(text).replace(",", ""))
    except ValueError as exc:
        raise CardError(f"{label} must be an integer") from exc


def _date(text: str, label: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(str(text).strip())
    except ValueError as exc:
        raise CardError(f"{label} must be an ISO date") from exc


def _q(value: Decimal, places: int) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value: Decimal, places: int) -> str:
    return format(_q(value, places), "f")


def _cents(value: Decimal) -> str:
    return str(int(_q(value, 0)))


def _pct(part: Decimal, whole: Decimal) -> Decimal:
    if whole == 0:
        raise CardError("a percentage needs a positive total")
    return Decimal(100) * part / whole


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def _key_value(text: str):
    entry = BULLET_RE.sub("", text.strip())
    match = LINE_RE.match(entry) or EQ_RE.match(entry)
    if match is None:
        return None
    label = match.group(1).strip()
    if _norm(label) in SKIP_LABELS:
        return None
    return label, match.group(2).strip()


def _parse_lines(lines):
    if isinstance(lines, str):
        lines = lines.splitlines()
    if not isinstance(lines, list) or not 1 <= len(lines) <= 40:
        raise CardError("lines must be an array of strings")
    pairs = []
    for raw in lines:
        if not isinstance(raw, str) or not raw.isascii():
            raise CardError("every lines entry must be an ASCII string")
        if "<" in raw or ">" in raw:
            raise CardError("copy real data lines from the brief, never angle-bracket placeholders")
        parsed = _key_value(raw)
        if parsed is None or not parsed[1]:
            continue
        label, value = parsed
        if _norm(label) == "entity" and "|" in value:
            head, tail = value.split("|", 1)
            pairs.append(("Entity", head.strip()))
            extra = _key_value(tail.strip())
            if extra is not None:
                pairs.append(extra)
            continue
        pairs.append((label, value))
    if not pairs:
        raise CardError("the card has no KEY: value row")
    return pairs


def _one(pairs, label: str) -> str:
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        raise CardError(f"the brief needs exactly one {label} line")
    return found[0]


def _rows(pairs, label: str) -> list:
    want = _norm(label)
    return [value for name, value in pairs if _norm(name) == want]


def _records(pairs, label: str) -> list:
    out = []
    for value in _rows(pairs, label):
        for part in value.split(";"):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _fields(text: str) -> dict:
    tokens = text.split()
    if len(tokens) % 2:
        raise CardError("a row must hold key value pairs")
    out = {}
    for index in range(0, len(tokens), 2):
        key = tokens[index].lower()
        if key in out:
            raise CardError("a row repeats a field")
        out[key] = tokens[index + 1]
    return out


def _settings(text: str) -> dict:
    out = {}
    for token in str(text).split("|"):
        token = token.strip()
        if not token:
            continue
        if "=" in token:
            key, value = token.split("=", 1)
        elif ":" in token:
            key, value = token.split(":", 1)
        else:
            parts = token.split(None, 1)
            if len(parts) != 2:
                raise CardError("a settings row must hold key value pairs")
            key, value = parts
        key = key.strip().lower()
        if not key or key in out:
            raise CardError("a settings row repeats a key")
        out[key] = value.strip()
    return out


def _need(fields: dict, keys) -> None:
    for key in keys:
        if key not in fields:
            raise CardError(f"a row needs a {key} field")


def _split_pipe(text: str, width: int, label: str) -> list:
    parts = [part.strip() for part in text.split("|")]
    if len(parts) != width:
        raise CardError(f"{label} must hold {width} pipe fields")
    return parts


def _brief_digest(pairs) -> str:
    text = "|".join(_norm(name) + "=" + str(value) for name, value in pairs)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _full_answer(task_id: str, pairs) -> list:
    rows = SOLVERS[task_id](pairs)
    return rows[:2] + [("brief", _brief_digest(pairs))] + rows[2:]


def _signature_of(pairs) -> frozenset:
    return frozenset(_norm(name) for name, _ in pairs)


def _required_signature(task_id: str) -> frozenset:
    return frozenset(_norm(name) for name in REQUIRED[task_id])


def _check_signature(task_id: str, pairs) -> None:
    got = _signature_of(pairs)
    if got == _required_signature(task_id):
        return
    for other in TASK_IDS:
        if other != task_id and got == _required_signature(other):
            raise CardError(f"copied lines match {other} keys, set task_id to {other}")
    raise CardError("copied lines do not match the brief keys, copy every brief key")


def _joined(values) -> str:
    return " ".join(values) if values else "NONE"


def _entity_date(pairs):
    entity = _one(pairs, "Entity")
    stamp = _date(_one(pairs, "Date"), "Date")
    return entity, stamp


# 1 demo tenant expiry audit


def _solve_demo_tenant(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Rule"))
    _need(rule, ("pii_days",))
    pii_days = _int(rule["pii_days"], "pii_days")
    if pii_days < 0:
        raise CardError("pii_days must be zero or above")
    tenants = _records(pairs, "Tenants")
    if not tenants:
        raise CardError("Tenants must hold at least one record")
    expired = 0
    active = 0
    pii = 0
    purge = []
    for record in tenants:
        name, end_text, entitlement, pii_text = _split_pipe(record, 4, "Tenants")
        end = _date(end_text, "Tenants end")
        if entitlement not in ("active", "trial", "expired"):
            raise CardError("Tenants entitlement must be active, trial or expired")
        stamp = None
        if pii_text.casefold() not in ("none", "-", ""):
            stamp = _date(pii_text, "Tenants pii")
        if end >= asof:
            continue
        expired += 1
        if entitlement == "active":
            active += 1
        if stamp is not None and (asof - stamp).days >= pii_days:
            pii += 1
            purge.append(name)
    verdict = "FAIL" if active or pii else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tenants", str(len(tenants))),
        ("expired", str(expired)),
        ("expired_active", str(active)),
        ("pii_purge", str(pii)),
        ("purge", _joined(purge)),
        ("verdict", verdict),
    ]


# 2 departed rep orphan audit


def _solve_departed_rep(pairs):
    entity, asof = _entity_date(pairs)
    roster = {}
    for token in _records(pairs, "Roster"):
        parts = token.split()
        if len(parts) != 2 or parts[1] not in ("on", "off"):
            raise CardError("Roster must hold name and on or off")
        roster[parts[0]] = parts[1]
    if not roster:
        raise CardError("Roster must hold at least one rep")
    joined = _records(pairs, "Joinpairs")
    if not joined:
        raise CardError("Joinpairs must hold at least one record")
    orphans = []
    arr = 0
    for record in joined:
        rid, owner, kind, amount = _split_pipe(record, 4, "Joinpairs")
        if owner not in roster:
            raise CardError("Joinpairs owner must be named in Roster")
        if kind not in ("opp", "acct", "lead"):
            raise CardError("Joinpairs type must be opp, acct or lead")
        if roster[owner] != "off":
            continue
        orphans.append(rid)
        arr += _int(amount, "Joinpairs arr")
    inactive = sum(1 for status in roster.values() if status == "off")
    verdict = "FAIL" if orphans else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("inactive", str(inactive)),
        ("records", str(len(joined))),
        ("orphans", str(len(orphans))),
        ("orphan_ids", _joined(orphans)),
        ("arr_at_risk_cents", str(arr * 100)),
        ("verdict", verdict),
    ]


# 3 depot repair quote tie-out


def _solve_depot_repair(pairs):
    entity, asof = _entity_date(pairs)
    rates = _settings(_one(pairs, "Rates"))
    _need(rates, ("labor", "diag", "tax"))
    labor_rate = _dec(rates["labor"], "Rates labor")
    diag_rate = _dec(rates["diag"], "Rates diag")
    tax_rate = _dec(rates["tax"], "Rates tax")
    if labor_rate < 0 or diag_rate < 0 or tax_rate < 0:
        raise CardError("Rates must be zero or above")
    jobs = _records(pairs, "Repairjobs")
    if not jobs:
        raise CardError("Repairjobs must hold at least one record")
    parts_total = Decimal(0)
    labor_total = Decimal(0)
    diag_total = Decimal(0)
    tax_total = Decimal(0)
    for record in jobs:
        job_id, warranty, parts_text, labor_text = _split_pipe(record, 4, "Repairjobs")
        if warranty not in ("war yes", "war no"):
            raise CardError("Repairjobs warranty must be war yes or war no")
        parts = [Decimal(token) for token in parts_text.split()[1:]]
        if not parts:
            raise CardError("Repairjobs must hold part prices")
        hours = _dec(labor_text.split()[1], "Repairjobs labor")
        if hours < 0:
            raise CardError("Repairjobs labor must be zero or above")
        if warranty == "war yes":
            continue
        parts_total += sum(parts) * Decimal(100)
        labor_total += hours * labor_rate * Decimal(100)
        diag_total += diag_rate * Decimal(100)
    taxable = parts_total + labor_total
    tax_total = taxable * tax_rate / Decimal(100)
    total = taxable + diag_total + tax_total
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("jobs", str(len(jobs))),
        ("parts_cents", _cents(parts_total)),
        ("labor_cents", _cents(labor_total)),
        ("diag_cents", _cents(diag_total)),
        ("tax_cents", _cents(tax_total)),
        ("total_cents", _cents(total)),
        ("verdict", "QUOTE"),
    ]


# 4 design token drift audit


def _solve_design_token(pairs):
    entity, asof = _entity_date(pairs)
    approved = set()
    for token in _records(pairs, "Tokens"):
        if "=" not in token:
            raise CardError("Tokens must hold name=value pairs")
        _, value = token.split("=", 1)
        approved.add(value.strip().casefold())
    styles = _records(pairs, "Stylerows")
    if not styles:
        raise CardError("Stylerows must hold at least one record")
    raw_hex = 0
    raw_px = 0
    ok = 0
    for record in styles:
        selector, prop, value = _split_pipe(record, 3, "Stylerows")
        lowered = value.casefold()
        if lowered.startswith("#"):
            if lowered in approved:
                ok += 1
            else:
                raw_hex += 1
        elif re.fullmatch(r"\d+(?:\.\d+)?px", lowered):
            if lowered in approved:
                ok += 1
            else:
                raw_px += 1
        else:
            raise CardError("Stylerows value must be a hex color or a px size")
    verdict = "FAIL" if raw_hex or raw_px else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("styles", str(len(styles))),
        ("approved", str(ok)),
        ("raw_hex", str(raw_hex)),
        ("raw_px", str(raw_px)),
        ("verdict", verdict),
    ]


# 5 devportal snippet parity


def _solve_devportal_snippet(pairs):
    entity, asof = _entity_date(pairs)
    methods = {}
    headers = set()
    for token in _records(pairs, "Spec"):
        parts = token.split()
        if len(parts) == 2 and parts[0] in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            methods.setdefault(parts[1], set()).add(parts[0])
        elif len(parts) == 1 and re.fullmatch(r"[A-Za-z0-9-]+", parts[0]):
            headers.add(parts[0])
        else:
            raise CardError("Spec must hold METHOD path pairs or header names")
    if not methods:
        raise CardError("Spec must hold at least one endpoint")
    snippets = _records(pairs, "Snippets")
    if not snippets:
        raise CardError("Snippets must hold at least one record")
    spec_ok = 0
    path_missing = 0
    method_mismatch = 0
    header_missing = 0
    for record in snippets:
        lang, method, path, header = _split_pipe(record, 4, "Snippets")
        path_ok = path in methods
        method_ok = path_ok and method in methods[path]
        header_ok = header in headers
        if path_ok and method_ok and header_ok:
            spec_ok += 1
        else:
            if not path_ok:
                path_missing += 1
            elif not method_ok:
                method_mismatch += 1
            if not header_ok:
                header_missing += 1
    verdict = "PASS" if spec_ok == len(snippets) else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("snippets", str(len(snippets))),
        ("spec_ok", str(spec_ok)),
        ("path_missing", str(path_missing)),
        ("method_mismatch", str(method_mismatch)),
        ("header_missing", str(header_missing)),
        ("verdict", verdict),
    ]


# 6 digital SKU checksum audit


def _solve_digital_sku(pairs):
    entity, asof = _entity_date(pairs)
    limits = _settings(_one(pairs, "Limits"))
    _need(limits, ("bytes", "mime", "seats"))
    byte_min = _int(limits["bytes"], "Limits bytes")
    seats_max = _int(limits["seats"], "Limits seats")
    mime_allowed = {part.strip().casefold() for part in limits["mime"].split(",")}
    if byte_min < 0 or seats_max <= 0 or not mime_allowed:
        raise CardError("Limits must hold positive seats and a mime allowlist")
    skus = _records(pairs, "Skumanifest")
    if not skus:
        raise CardError("Skumanifest must hold at least one record")
    bad_sha = 0
    bad_size = 0
    bad_mime = 0
    bad_seat = 0
    for record in skus:
        _, digest, size_text, mime, seats_text = _split_pipe(record, 5, "Skumanifest")
        size = _int(size_text, "Skumanifest bytes")
        seats = _int(seats_text, "Skumanifest seats")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            bad_sha += 1
        if size < byte_min:
            bad_size += 1
        if mime not in mime_allowed:
            bad_mime += 1
        if seats < 1 or seats > seats_max:
            bad_seat += 1
    verdict = "FAIL" if bad_sha or bad_size or bad_mime or bad_seat else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("skus", str(len(skus))),
        ("bad_sha", str(bad_sha)),
        ("bad_size", str(bad_size)),
        ("bad_mime", str(bad_mime)),
        ("bad_seat", str(bad_seat)),
        ("verdict", verdict),
    ]


# 7 direct mail CASS suppression


def _street(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", text.casefold())).strip()


def _solve_directmail(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Rule"))
    _need(rule, ("drop",))
    drop = {part.strip() for part in rule["drop"].split(",")}
    rows = _records(pairs, "Mailrows")
    if not rows:
        raise CardError("Mailrows must hold at least one record")
    seen = set()
    printed = 0
    duplicate = 0
    suppressed = 0
    for record in rows:
        _, street, city, zip5, zip4, flags = _split_pipe(record, 6, "Mailrows")
        if not re.fullmatch(r"\d{5}", zip5) or not re.fullmatch(r"\d{4}", zip4):
            raise CardError("Mailrows zip must be 5 digits plus 4")
        if not city.strip():
            raise CardError("Mailrows city must be present")
        key = (_street(street), zip5, zip4)
        marks = set(flags.split())
        if marks & drop:
            suppressed += 1
            seen.add(key)
        elif key in seen:
            duplicate += 1
        else:
            printed += 1
            seen.add(key)
    verdict = "FAIL" if duplicate or suppressed else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("rows", str(len(rows))),
        ("print", str(printed)),
        ("duplicate", str(duplicate)),
        ("suppressed", str(suppressed)),
        ("verdict", verdict),
    ]


# 8 disavow syntax dedupe lint


def _solve_disavow(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Rule"))
    _need(rule, ("lower",))
    if rule["lower"] != "domain":
        raise CardError("Rule lower must name domain")
    lines = _records(pairs, "Disavowlines")
    if not lines:
        raise CardError("Disavowlines must hold at least one line")
    kept = []
    syntax = 0
    dups = 0
    comments = 0
    seen = set()
    for line in lines:
        if line.startswith("#"):
            comments += 1
            continue
        if line.startswith("domain:"):
            domain = line[len("domain:"):].strip()
            if domain != domain.casefold() or not re.fullmatch(r"[a-z0-9.-]+", domain):
                syntax += 1
                continue
        elif line.startswith("http://") or line.startswith("https://"):
            domain = line
            if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(/[^\s]*)?", line):
                syntax += 1
                continue
        else:
            raise CardError("Disavowlines entries must be comments, domain: entries or URLs")
        key = domain.casefold()
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        kept.append(domain)
    verdict = "FAIL" if syntax or dups else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("lines", str(len(lines))),
        ("kept", str(len(kept))),
        ("syntax", str(syntax)),
        ("dups", str(dups)),
        ("comments", str(comments)),
        ("verdict", verdict),
    ]


# 9 discontinued SKU 301 map


def _solve_redirect_map(pairs):
    entity, asof = _entity_date(pairs)
    live = set()
    for token in _records(pairs, "Tree"):
        if not token.startswith("/"):
            raise CardError("Tree paths must start with a slash")
        live.add(token)
    if not live:
        raise CardError("Tree must hold at least one live path")
    rows = _records(pairs, "Redirectrows")
    if not rows:
        raise CardError("Redirectrows must hold at least one record")
    successor = 0
    fallback = 0
    for record in rows:
        source, category, succ = _split_pipe(record, 3, "Redirectrows")
        if category not in live or category == source:
            raise CardError("Redirectrows category must be a live category path")
        if succ != "-" and ("/p/" + succ) in live and ("/p/" + succ) != source:
            target = "/p/" + succ
            successor += 1
        else:
            target = category
            fallback += 1
        if target not in live or target == source:
            raise CardError("Redirectrows target must be a live path and not the source")
    verdict = "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("retired", str(len(rows))),
        ("successor", str(successor)),
        ("fallback", str(fallback)),
        ("verdict", verdict),
    ]


# 10 discount commission haircut


def _solve_discount_comm(pairs):
    entity, asof = _entity_date(pairs)
    policy = _settings(_one(pairs, "Policy"))
    _need(policy, ("base", "cap", "step"))
    base = _dec(policy["base"], "Policy base")
    cap = _dec(policy["cap"], "Policy cap")
    step = _dec(policy["step"], "Policy step")
    if base <= 0 or cap < 0 or step <= 0:
        raise CardError("Policy base and step must be positive")
    deals = _records(pairs, "Dealrows")
    if not deals:
        raise CardError("Dealrows must hold at least one record")
    base_cents = Decimal(0)
    adjusted_cents = Decimal(0)
    haircuts = 0
    uplifts = 0
    for record in deals:
        _, discount_text, arr_text, years_text = _split_pipe(record, 4, "Dealrows")
        discount = _dec(discount_text, "Dealrows discount")
        arr = _dec(arr_text, "Dealrows arr")
        years = _int(years_text, "Dealrows years")
        if discount < 0 or arr < 0 or years < 1:
            raise CardError("Dealrows values must be nonnegative and years at least one")
        excess = max(Decimal(0), discount - cap)
        cut = int((excess / step).to_integral_value(rounding=ROUND_HALF_UP)) if excess > 0 else 0
        uplift = years - 1
        adjusted = base - Decimal(cut) + Decimal(uplift)
        if adjusted < 0:
            adjusted = Decimal(0)
        if adjusted > base:
            adjusted = base
        if cut:
            haircuts += 1
        if uplift:
            uplifts += 1
        base_cents += arr * base
        adjusted_cents += arr * adjusted
    verdict = "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("deals", str(len(deals))),
        ("base_cents", _cents(base_cents)),
        ("adjusted_cents", _cents(adjusted_cents)),
        ("haircuts", str(haircuts)),
        ("uplifts", str(uplifts)),
        ("verdict", verdict),
    ]


# 11 distributor POS invoice tie


def _solve_distributor_tie(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Rule"))
    _need(rule, ("per_activation",))
    if _int(rule["per_activation"], "Rule per_activation") != 1:
        raise CardError("Rule per_activation must be 1")
    rows = _records(pairs, "Tieoutrows")
    if not rows:
        raise CardError("Tieoutrows must hold at least one record")
    pos_total = 0
    key_total = 0
    unbilled = 0
    stuffing = 0
    for record in rows:
        _, pos_text, keys_text = _split_pipe(record, 3, "Tieoutrows")
        pos = _int(pos_text, "Tieoutrows pos")
        keys = _int(keys_text, "Tieoutrows keys")
        if pos < 0 or keys < 0:
            raise CardError("Tieoutrows counts must be zero or above")
        pos_total += pos
        key_total += keys
        unbilled += max(0, pos - keys)
        stuffing += max(0, keys - pos)
    verdict = "FAIL" if unbilled or stuffing else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("channels", str(len(rows))),
        ("pos_total", str(pos_total)),
        ("key_total", str(key_total)),
        ("unbilled", str(unbilled)),
        ("stuffing", str(stuffing)),
        ("verdict", verdict),
    ]


# 12 DMCA element lint


def _solve_dmca(pairs):
    entity, asof = _entity_date(pairs)
    order = [part.strip() for part in _one(pairs, "Order").split(",")]
    if len(order) != 6 or len(set(order)) != 6:
        raise CardError("Order must hold six distinct elements")
    rows = _records(pairs, "Noticerows")
    if not rows:
        raise CardError("Noticerows must hold at least one record")
    complete = 0
    for record in rows:
        _, bits = _split_pipe(record, 2, "Noticerows")
        if not re.fullmatch(r"[01]{%d}" % len(order), bits):
            raise CardError("Noticerows bits must match Order length")
        if "0" not in bits:
            complete += 1
    verdict = "PASS" if complete == len(rows) else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("notices", str(len(rows))),
        ("complete", str(complete)),
        ("missing", str(len(rows) - complete)),
        ("verdict", verdict),
    ]


# 13 dogfood blocker triage


def _solve_dogfood(pairs):
    entity, asof = _entity_date(pairs)
    gate = _one(pairs, "Gate")
    block = set()
    fast = set()
    for part in gate.split("|"):
        fields = _fields(part.strip())
        if "block" in fields:
            block.update(fields["block"].split(","))
        elif "fast" in fields:
            fast.update(fields["fast"].split(","))
        else:
            raise CardError("Gate must hold block or fast tag lists")
    if not block or not fast:
        raise CardError("Gate must hold block and fast tag lists")
    rows = _records(pairs, "Reportrows")
    if not rows:
        raise CardError("Reportrows must hold at least one record")
    seen = set()
    duplicates = 0
    unique = 0
    blockers = 0
    follows = 0
    for record in rows:
        fields = _split_pipe(record, 5, "Reportrows")
        key = tuple(part.casefold() for part in fields)
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        unique += 1
        tag = fields[1]
        severity = _int(fields[2], "Reportrows severity")
        if tag in block:
            if severity < 3:
                raise CardError("a block tag needs severity three or above")
            blockers += 1
        elif tag in fast:
            follows += 1
        else:
            raise CardError("Reportrows tag must be named in Gate")
    verdict = "FAIL" if blockers else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("reports", str(unique)),
        ("duplicates", str(duplicates)),
        ("blockers", str(blockers)),
        ("fast_follow", str(follows)),
        ("verdict", verdict),
    ]


# 14 domain DNS TXT verify


def _solve_domain_txt(pairs):
    entity, asof = _entity_date(pairs)
    claim_name, claim_token, ttl_text = _split_pipe(_one(pairs, "Claim"), 3, "Claim")
    ttl_min = _int(ttl_text, "Claim ttl")
    if ttl_min < 0:
        raise CardError("Claim ttl must be zero or above")
    rows = _records(pairs, "Txtrows")
    if not rows:
        raise CardError("Txtrows must hold at least one record")
    verified = 0
    mismatch = 0
    wildcard = 0
    low = 0
    for record in rows:
        name, value, ttl_text = _split_pipe(record, 3, "Txtrows")
        ttl = _int(ttl_text, "Txtrows ttl")
        if ttl < 0:
            raise CardError("Txtrows ttl must be zero or above")
        if name.startswith("*."):
            wildcard += 1
            if ttl < ttl_min:
                low += 1
            continue
        if name != claim_name:
            continue
        if value != claim_token:
            mismatch += 1
        if ttl < ttl_min:
            low += 1
        if value == claim_token and ttl >= ttl_min:
            verified += 1
    verdict = "PASS" if verified and not wildcard else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("records", str(len(rows))),
        ("verified", str(verified)),
        ("token_mismatch", str(mismatch)),
        ("wildcard", str(wildcard)),
        ("ttl_low", str(low)),
        ("verdict", verdict),
    ]


# 15 DPIA field retention lint


def _solve_dpia(pairs):
    entity, asof = _entity_date(pairs)
    rule = _settings(_one(pairs, "Rule"))
    _need(rule, ("ttl_max",))
    ttl_max = _int(rule["ttl_max"], "Rule ttl_max")
    if ttl_max <= 0:
        raise CardError("Rule ttl_max must be positive")
    fields = _records(pairs, "Fieldrows")
    if not fields:
        raise CardError("Fieldrows must hold at least one record")
    no_basis = 0
    no_encryption = 0
    bad_ttl = 0
    for record in fields:
        _, basis, encrypted, ttl_text = _split_pipe(record, 4, "Fieldrows")
        ttl = _int(ttl_text, "Fieldrows ttl")
        if basis.casefold() in ("none", "-", ""):
            no_basis += 1
        if encrypted.casefold() != "yes":
            no_encryption += 1
        if ttl <= 0 or ttl > ttl_max:
            bad_ttl += 1
    verdict = "FAIL" if no_basis or no_encryption or bad_ttl else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("fields", str(len(fields))),
        ("no_basis", str(no_basis)),
        ("no_encryption", str(no_encryption)),
        ("bad_ttl", str(bad_ttl)),
        ("verdict", verdict),
    ]


# 16 driver root cause rollup


def _solve_driver_root(pairs):
    entity, asof = _entity_date(pairs)
    prior = {}
    for token in _records(pairs, "Prior"):
        parts = token.split()
        if len(parts) != 2:
            raise CardError("Prior must hold tag and count")
        prior[parts[0]] = _int(parts[1], "Prior count")
    rows = _records(pairs, "Ticketrows")
    if not rows:
        raise CardError("Ticketrows must hold at least one record")
    current = {}
    unmapped = 0
    total = 0
    for record in rows:
        _, tag, count_text = _split_pipe(record, 3, "Ticketrows")
        count = _int(count_text, "Ticketrows count")
        if count < 0:
            raise CardError("Ticketrows count must be zero or above")
        total += count
        if tag in DEPT_MAP:
            department = DEPT_MAP[tag]
        else:
            department = "Unmapped"
            unmapped += 1
        current[department] = current.get(department, 0) + count
    departments = sorted(set(DEPT_MAP.values()) | set(current))
    shares = []
    remainders = []
    for department in departments:
        count = current.get(department, 0)
        exact = Decimal(count * 10000) / Decimal(total) if total else Decimal(0)
        base = int(exact)
        shares.append(base)
        remainders.append((exact - base, department))
    leftover = 10000 - sum(shares) if total else 0
    for _, department in sorted(remainders, reverse=True)[:leftover]:
        index = departments.index(department)
        shares[index] += 1
    best = max(departments, key=lambda name: (current.get(name, 0), name))
    verdict = "FAIL" if unmapped else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("tickets", str(total)),
        ("departments", str(len(departments))),
        ("unmapped", str(unmapped)),
        ("top_department", best),
        ("verdict", verdict),
    ]


# 17 drop-ship vendor route


def _solve_dropship(pairs):
    entity, asof = _entity_date(pairs)
    order = _settings(_one(pairs, "Order"))
    _need(order, ("qty", "sla", "zone"))
    qty = _int(order["qty"], "Order qty")
    sla = _int(order["sla"], "Order sla")
    if qty <= 0 or sla <= 0:
        raise CardError("Order qty and sla must be positive")
    vendors = _records(pairs, "Vendorrows")
    if not vendors:
        raise CardError("Vendorrows must hold at least one record")
    eligible = []
    for record in vendors:
        vendor, stock_text, lead_text, cost_text, ship_text = _split_pipe(record, 5, "Vendorrows")
        stock = _int(stock_text, "Vendorrows stock")
        lead = _int(lead_text, "Vendorrows lead")
        cost = _int(cost_text, "Vendorrows cost")
        ship = _int(ship_text, "Vendorrows ship")
        if min(stock, lead, cost, ship) < 0:
            raise CardError("Vendorrows values must be zero or above")
        if stock >= qty and lead <= sla:
            eligible.append((cost + ship, vendor))
    if eligible:
        landed, chosen = min(eligible)
        verdict = "PASS"
    else:
        landed, chosen = 0, "NONE"
        verdict = "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("vendors", str(len(vendors))),
        ("eligible", str(len(eligible))),
        ("chosen", chosen),
        ("landed_cents", str(landed)),
        ("verdict", verdict),
    ]


# 18 DSAR export audit


def _solve_dsar(pairs):
    entity, asof = _entity_date(pairs)
    requested = [part.strip() for part in _one(pairs, "Requested").split(",")]
    if not requested or any(not part for part in requested):
        raise CardError("Requested must hold table names")
    rows = _records(pairs, "Archiverows")
    if not rows:
        raise CardError("Archiverows must hold at least one record")
    present = set()
    other_pii = 0
    internal = 0
    for record in rows:
        table, present_text, other_text, note_text = _split_pipe(record, 4, "Archiverows")
        if present_text not in ("yes", "no"):
            raise CardError("Archiverows present must be yes or no")
        other = _int(other_text, "Archiverows other")
        notes = _int(note_text, "Archiverows notes")
        if min(other, notes) < 0:
            raise CardError("Archiverows counts must be zero or above")
        if present_text == "yes":
            present.add(table)
        other_pii += other
        internal += notes
    missing = [table for table in requested if table not in present]
    verdict = "FAIL" if missing or other_pii or internal else "PASS"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("requested", str(len(requested))),
        ("present", str(len(present))),
        ("missing", _joined(missing)),
        ("other_pii", str(other_pii)),
        ("internal_notes", str(internal)),
        ("verdict", verdict),
    ]


# 19 dunning grace suspend date


def _parse_stamp(text: str, label: str):
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})Z", text.strip())
    if match is None:
        raise CardError(f"{label} must be an ISO UTC timestamp")
    day = _date(match.group(1), label)
    hour = _int(match.group(2), label)
    minute = _int(match.group(3), label)
    if hour > 23 or minute > 59:
        raise CardError(f"{label} must be a valid UTC time")
    return datetime.datetime(day.year, day.month, day.day, hour, minute)


def _solve_dunning_grace(pairs):
    entity, asof = _entity_date(pairs)
    policy = _settings(_one(pairs, "Policy"))
    if not policy:
        raise CardError("Policy must hold at least one tier")
    graces = {}
    for tier, days_text in policy.items():
        days = _int(days_text, "Policy days")
        if days < 0:
            raise CardError("Policy days must be zero or above")
        graces[tier] = days
    rows = _records(pairs, "Failurerows")
    if not rows:
        raise CardError("Failurerows must hold at least one record")
    first_warn = None
    first_suspend = None
    for record in rows:
        _, tier, stamp_text = _split_pipe(record, 3, "Failurerows")
        if tier not in graces:
            raise CardError("Failurerows tier must be named in Policy")
        stamp = _parse_stamp(stamp_text, "Failurerows stamp")
        warn_day = stamp.date() + datetime.timedelta(days=graces[tier])
        warn = datetime.datetime(warn_day.year, warn_day.month, warn_day.day)
        suspend_day = warn_day + datetime.timedelta(days=3)
        suspend = datetime.datetime(suspend_day.year, suspend_day.month, suspend_day.day)
        if first_warn is None or warn < first_warn:
            first_warn = warn
        if first_suspend is None or suspend < first_suspend:
            first_suspend = suspend
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("invoices", str(len(rows))),
        ("warn_first", first_warn.strftime("%Y-%m-%dT%H:%MZ")),
        ("suspend_first", first_suspend.strftime("%Y-%m-%dT%H:%MZ")),
        ("verdict", "SCHEDULED"),
    ]


# 20 dunning retry recovery tie


def _solve_dunning_retry(pairs):
    entity, asof = _entity_date(pairs)
    schedule = _settings(_one(pairs, "Schedule"))
    _need(schedule, ("days",))
    days = [_int(token, "Schedule days") for token in schedule["days"].split(",")]
    if not days or any(day <= 0 for day in days) or days != sorted(set(days)):
        raise CardError("Schedule days must be positive and increase")
    rows = _records(pairs, "Attemptrows")
    if not rows:
        raise CardError("Attemptrows must hold at least one record")
    invoices = {}
    for record in rows:
        invoice, decline, day_text, recovered_text, mrr_text = _split_pipe(record, 5, "Attemptrows")
        if decline not in ("soft", "hard"):
            raise CardError("Attemptrows decline must be soft or hard")
        if recovered_text not in ("yes", "no"):
            raise CardError("Attemptrows recovered must be yes or no")
        day = _int(day_text, "Attemptrows day")
        mrr = _int(mrr_text, "Attemptrows mrr")
        if day <= 0 or mrr < 0:
            raise CardError("Attemptrows day must be positive and mrr zero or above")
        invoices.setdefault(invoice, []).append((decline, day, recovered_text == "yes", mrr))
    soft = 0
    hard = 0
    recovered = 0
    recovered_mrr = 0
    retry_gaps = 0
    for invoice in invoices:
        attempts = invoices[invoice]
        decline = attempts[0][0]
        if any(attempt[0] != decline for attempt in attempts):
            raise CardError("Attemptrows must not mix decline types per invoice")
        if decline == "hard":
            hard += 1
            continue
        soft += 1
        seq = [attempt[1] for attempt in attempts]
        if seq != sorted(set(seq)) or any(day not in days for day in seq):
            retry_gaps += 1
        hit = [attempt for attempt in attempts if attempt[2]]
        if hit:
            recovered += 1
            recovered_mrr += hit[-1][3]
    rate = _pct(Decimal(recovered), Decimal(soft)) if soft else Decimal(0)
    verdict = "PASS" if soft and recovered == soft and retry_gaps == 0 and hard == 0 else "FAIL"
    return [
        ("entity", entity),
        ("date", asof.isoformat()),
        ("invoices", str(len(invoices))),
        ("soft", str(soft)),
        ("hard", str(hard)),
        ("recovered", str(recovered)),
        ("recovery_pct", _s(rate, 2)),
        ("recovered_mrr_cents", str(recovered_mrr)),
        ("retry_gaps", str(retry_gaps)),
        ("verdict", verdict),
    ]


SOLVERS = {
    "cx-demo-tenant-expiry-audit": _solve_demo_tenant,
    "cx-departed-rep-orphan-audit": _solve_departed_rep,
    "cx-depot-repair-quote-tieout": _solve_depot_repair,
    "cx-design-token-drift-audit": _solve_design_token,
    "cx-devportal-snippet-parity": _solve_devportal_snippet,
    "cx-digital-sku-checksum-audit": _solve_digital_sku,
    "cx-directmail-cass-suppression": _solve_directmail,
    "cx-disavow-syntax-dedupe-lint": _solve_disavow,
    "cx-discontinued-sku-301-map": _solve_redirect_map,
    "cx-discount-comm-haircut-calc": _solve_discount_comm,
    "cx-distributor-pos-inv-tie": _solve_distributor_tie,
    "cx-dmca-notice-statute-lint": _solve_dmca,
    "cx-dogfood-blocker-triage": _solve_dogfood,
    "cx-domain-dns-txt-verify-qa": _solve_domain_txt,
    "cx-dpia-field-retention-qa": _solve_dpia,
    "cx-driver-root-cause-table": _solve_driver_root,
    "cx-dropship-vendor-route-calc": _solve_dropship,
    "cx-dsar-export-package-audit": _solve_dsar,
    "cx-dunning-grace-suspend-date": _solve_dunning_grace,
    "cx-dunning-retry-recovery-tie": _solve_dunning_retry,
}
# ==== shared core end ====

TOP_KEYS = frozenset({"task_id", "lines"})


class _Card:
    def __init__(self, task_id, pairs, text):
        self.task_id = task_id
        self.pairs = pairs
        self.text = text


def _parse_candidate(text):
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: output is empty. Output one card with task_id and lines."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: output is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: output must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: output must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError:
        return None, ["FIX: lines must hold the four brief rows as ASCII strings."]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _parse_source(input_text):
    if not isinstance(input_text, str) or not input_text.strip():
        return None, ["FIX: the case brief is empty."]
    try:
        data = json.loads(input_text)
    except ValueError:
        return None, ["FIX: the case brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: the case brief must be one JSON object."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: the case brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: the case brief task_id is not supported."]
    try:
        pairs = _parse_lines(data["lines"])
    except CardError:
        return None, ["FIX: the case brief lines are invalid."]
    return _Card(task_id, pairs, "\n".join(str(line) for line in data["lines"])), []


def _label_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).casefold()).strip("_")


def _same(want, got):
    try:
        return Decimal(str(want)) == Decimal(str(got))
    except InvalidOperation:
        return str(want).strip().casefold() == str(got).strip().casefold()


def _diff_rows(want, got):
    fixes = []
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. One answer row per solver field."]
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FIX: lines[{index}] must be the {label} row.")
        elif not _same(value, got_value):
            fixes.append(f"FIX: lines[{index}] has the wrong value for {label}.")
    return fixes


def _value(got, label):
    key = _label_key(label)
    for name, value in got.pairs:
        if _label_key(name) == key:
            return value
    return None


def _tokens(value):
    if value is None or str(value).strip().upper() == "NONE":
        return []
    return str(value).split()


def _ground(source, got, task_id):
    fixes = []
    for label in ECHO[task_id]:
        value = _value(got, label)
        if value is None or str(value).strip().upper() == "NONE":
            continue
        tokens = _tokens(value) if label in ("orphan_ids", "purge") else [str(value)]
        for token in tokens:
            if token not in source.text:
                fixes.append(f"FIX: {label} must copy the brief value verbatim.")
                break
    return fixes


def check_runtime(input_text, output):
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task_id."]
    if _signature_of(source.pairs) != _required_signature(source.task_id):
        return ["FIX: The brief keys do not match its task_id. Copy the brief rows exactly."]
    try:
        want = _full_answer(source.task_id, source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    fixes = _ground(source, card, source.task_id)
    if fixes:
        return fixes
    return [line.replace("FAIL:", "FIX:", 1) for line in GRADERS[source.task_id](card, dict(want))]


def _int_value(got, label):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _diff_fields(got, exp):
    fields = GRADE_FIELDS.get(got.task_id, ())
    fixes = []
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append(f"FAIL: lines[{index}] must be the {label} row.")
        elif label in exp and not _same(exp[label], got_value):
            fixes.append(f"FAIL: {label} does not match the expected card.")
    return fixes


def _grade_demo_tenant(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tenants, expired = _int_value(got, "tenants"), _int_value(got, "expired")
    active, pii = _int_value(got, "expired_active"), _int_value(got, "pii_purge")
    if None in (tenants, expired, active, pii) or not 0 <= active <= expired <= tenants or not 0 <= pii <= expired:
        return ["FAIL: expired and purge counts must fit inside the tenant count."]
    if len(_tokens(_value(got, "purge"))) != pii:
        return ["FAIL: the purge list must hold one tenant per purged count."]
    if (_value(got, "verdict") == "FAIL") != (active > 0 or pii > 0):
        return ["FAIL: the demo verdict must fail exactly when a paid tenant or stale PII is found."]
    return []


def _grade_departed_rep(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    inactive, records = _int_value(got, "inactive"), _int_value(got, "records")
    orphans, arr = _int_value(got, "orphans"), _int_value(got, "arr_at_risk_cents")
    if None in (inactive, records, orphans, arr) or not 0 <= inactive <= records or not 0 <= orphans <= records or arr < 0:
        return ["FAIL: inactive reps and orphans must fit inside the record count."]
    if len(_tokens(_value(got, "orphan_ids"))) != orphans:
        return ["FAIL: the orphan list must hold one id per orphaned record."]
    if (_value(got, "verdict") == "FAIL") != (orphans > 0):
        return ["FAIL: the orphan verdict must fail exactly when an orphan exists."]
    return []


def _grade_depot_repair(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    parts, labor = _int_value(got, "parts_cents"), _int_value(got, "labor_cents")
    diag, tax = _int_value(got, "diag_cents"), _int_value(got, "tax_cents")
    total = _int_value(got, "total_cents")
    if None in (parts, labor, diag, tax, total) or min(parts, labor, diag, tax) < 0:
        return ["FAIL: every quote component must be zero or above."]
    if parts + labor + diag + tax != total:
        return ["FAIL: the repair quote parts, labor, diagnostic and tax cents must sum to the total."]
    return []


def _grade_design_token(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    styles = _int_value(got, "styles")
    approved, raw_hex, raw_px = _int_value(got, "approved"), _int_value(got, "raw_hex"), _int_value(got, "raw_px")
    if None in (styles, approved, raw_hex, raw_px) or min(approved, raw_hex, raw_px) < 0:
        return ["FAIL: the token counts must be zero or above."]
    if approved + raw_hex + raw_px != styles:
        return ["FAIL: approved, raw hex and raw px styles must sum to the style count."]
    if (_value(got, "verdict") == "FAIL") != (raw_hex + raw_px > 0):
        return ["FAIL: the token verdict must fail exactly when a raw hex or px value appears."]
    return []


def _grade_devportal_snippet(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    snippets = _int_value(got, "snippets")
    ok = _int_value(got, "spec_ok")
    path, method = _int_value(got, "path_missing"), _int_value(got, "method_mismatch")
    header = _int_value(got, "header_missing")
    if None in (snippets, ok, path, method, header) or min(ok, path, method, header) < 0:
        return ["FAIL: the snippet counts must be zero or above."]
    if ok > snippets or max(path, method, header) > snippets:
        return ["FAIL: a snippet fault count cannot exceed the snippet count."]
    if (_value(got, "verdict") == "PASS") != (ok == snippets and path == 0 and method == 0 and header == 0):
        return ["FAIL: the snippet verdict must pass only when every snippet matches the spec."]
    return []


def _grade_digital_sku(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    skus = _int_value(got, "skus")
    counts = [_int_value(got, name) for name in ("bad_sha", "bad_size", "bad_mime", "bad_seat")]
    if skus is None or None in counts or any(value < 0 or value > skus for value in counts):
        return ["FAIL: each SKU fault count must fit inside the SKU count."]
    if (_value(got, "verdict") == "FAIL") != any(counts):
        return ["FAIL: the SKU verdict must fail exactly when a fault is found."]
    return []


def _grade_directmail(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    rows = _int_value(got, "rows")
    printed, duplicate, suppressed = (_int_value(got, name) for name in ("print", "duplicate", "suppressed"))
    if None in (rows, printed, duplicate, suppressed) or min(printed, duplicate, suppressed) < 0:
        return ["FAIL: the mailing counts must be zero or above."]
    if printed + duplicate + suppressed != rows:
        return ["FAIL: print, duplicate and suppressed households must sum to the audience rows."]
    if (_value(got, "verdict") == "FAIL") != (duplicate + suppressed > 0):
        return ["FAIL: the mail verdict must fail exactly when a duplicate or suppressed row exists."]
    return []


def _grade_disavow(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    lines = _int_value(got, "lines")
    kept, syntax, dups, comments = (_int_value(got, name) for name in ("kept", "syntax", "dups", "comments"))
    if None in (lines, kept, syntax, dups, comments) or min(kept, syntax, dups, comments) < 0:
        return ["FAIL: the disavow counts must be zero or above."]
    if kept + syntax + dups + comments != lines:
        return ["FAIL: kept, syntax, duplicate and comment lines must sum to the input line count."]
    if (_value(got, "verdict") == "FAIL") != (syntax + dups > 0):
        return ["FAIL: the disavow verdict must fail exactly on a syntax or duplicate fault."]
    return []


def _grade_redirect_map(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    retired, successor, fallback = (_int_value(got, name) for name in ("retired", "successor", "fallback"))
    if None in (retired, successor, fallback) or min(successor, fallback) < 0:
        return ["FAIL: the redirect counts must be zero or above."]
    if successor + fallback != retired:
        return ["FAIL: successor and fallback redirects must sum to the retired URL count."]
    return []


def _grade_discount_comm(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    deals = _int_value(got, "deals")
    base, adjusted = _int_value(got, "base_cents"), _int_value(got, "adjusted_cents")
    cuts, uplifts = _int_value(got, "haircuts"), _int_value(got, "uplifts")
    if None in (deals, base, adjusted, cuts, uplifts) or min(base, adjusted) < 0:
        return ["FAIL: the commission cents must be zero or above."]
    if adjusted > base or cuts > deals or uplifts > deals:
        return ["FAIL: an adjusted commission cannot exceed the base, and counts cannot exceed the deals."]
    return []


def _grade_distributor_tie(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    channels = _int_value(got, "channels")
    pos, keys = _int_value(got, "pos_total"), _int_value(got, "key_total")
    unbilled, stuffing = _int_value(got, "unbilled"), _int_value(got, "stuffing")
    if None in (channels, pos, keys, unbilled, stuffing) or min(pos, keys, unbilled, stuffing) < 0:
        return ["FAIL: the distributor counts must be zero or above."]
    if unbilled > pos or stuffing > keys:
        return ["FAIL: unbilled usage cannot exceed POS activations and stuffing cannot exceed issued keys."]
    if (_value(got, "verdict") == "FAIL") != (unbilled + stuffing > 0):
        return ["FAIL: the distributor verdict must fail exactly on unbilled usage or channel stuffing."]
    return []


def _grade_dmca(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    notices, complete, missing = (_int_value(got, name) for name in ("notices", "complete", "missing"))
    if None in (notices, complete, missing) or min(complete, missing) < 0:
        return ["FAIL: the DMCA counts must be zero or above."]
    if complete + missing != notices:
        return ["FAIL: complete and incomplete notices must sum to the notice count."]
    if (_value(got, "verdict") == "FAIL") != (missing > 0):
        return ["FAIL: the DMCA verdict must fail exactly when an element is missing."]
    return []


def _grade_dogfood(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    reports = _int_value(got, "reports")
    duplicates, blockers, follows = (_int_value(got, name) for name in ("duplicates", "blockers", "fast_follow"))
    if None in (reports, duplicates, blockers, follows) or min(reports, duplicates, blockers, follows) < 0:
        return ["FAIL: the dogfood counts must be zero or above."]
    if blockers + follows != reports:
        return ["FAIL: blocker and fast-follow reports must sum to the unique report count."]
    if (_value(got, "verdict") == "FAIL") != (blockers > 0):
        return ["FAIL: the dogfood verdict must fail exactly when a launch blocker exists."]
    return []


def _grade_domain_txt(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    records, verified = _int_value(got, "records"), _int_value(got, "verified")
    mismatch, wildcard, low = (_int_value(got, name) for name in ("token_mismatch", "wildcard", "ttl_low"))
    if None in (records, verified, mismatch, wildcard, low) or min(records, verified, mismatch, wildcard, low) < 0:
        return ["FAIL: the TXT counts must be zero or above."]
    if verified + mismatch > records or wildcard > records or low > records:
        return ["FAIL: a TXT fault count cannot exceed the record count."]
    if (_value(got, "verdict") == "PASS") != (verified > 0 and wildcard == 0):
        return ["FAIL: the TXT verdict must pass only with an exact verified token and no wildcard leak."]
    return []


def _grade_dpia(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    fields = _int_value(got, "fields")
    counts = [_int_value(got, name) for name in ("no_basis", "no_encryption", "bad_ttl")]
    if fields is None or None in counts or any(value < 0 or value > fields for value in counts):
        return ["FAIL: each DPIA fault count must fit inside the field count."]
    if (_value(got, "verdict") == "FAIL") != any(counts):
        return ["FAIL: the DPIA verdict must fail exactly when a field fault exists."]
    return []


def _grade_driver_root(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    tickets = _int_value(got, "tickets")
    departments = _int_value(got, "departments")
    unmapped = _int_value(got, "unmapped")
    top = _value(got, "top_department")
    if None in (tickets, departments, unmapped) or min(tickets, departments, unmapped) < 0:
        return ["FAIL: the driver counts must be zero or above."]
    if unmapped > tickets or departments < 1:
        return ["FAIL: unmapped tags cannot exceed tickets and at least one department must appear."]
    if top not in ("Carrier", "Billing", "Product", "Policy", "Unmapped"):
        return ["FAIL: top_department must be one of the four canonical departments or Unmapped."]
    if (_value(got, "verdict") == "FAIL") != (unmapped > 0):
        return ["FAIL: the driver verdict must fail exactly when a tag is unmapped."]
    return []


def _grade_dropship(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    vendors, eligible = _int_value(got, "vendors"), _int_value(got, "eligible")
    landed = _int_value(got, "landed_cents")
    chosen = _value(got, "chosen")
    if None in (vendors, eligible, landed) or not 0 <= eligible <= vendors or landed < 0:
        return ["FAIL: eligible vendors must fit inside the vendor count."]
    if eligible:
        if chosen in (None, "NONE") or landed <= 0 or (_value(got, "verdict") != "PASS"):
            return ["FAIL: an eligible vendor needs a chosen route, a positive landed cost and a passing verdict."]
    elif chosen != "NONE" or landed != 0 or _value(got, "verdict") != "FAIL":
        return ["FAIL: no eligible vendor needs NONE, zero landed cents and a failing verdict."]
    return []


def _grade_dsar(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    requested, present = _int_value(got, "requested"), _int_value(got, "present")
    other, internal = _int_value(got, "other_pii"), _int_value(got, "internal_notes")
    missing = len(_tokens(_value(got, "missing")))
    if None in (requested, present, other, internal) or min(present, other, internal) < 0:
        return ["FAIL: the DSAR counts must be zero or above."]
    if present + missing != requested:
        return ["FAIL: present and missing tables must sum to the requested table count."]
    if (_value(got, "verdict") == "FAIL") != (missing > 0 or other > 0 or internal > 0):
        return ["FAIL: the DSAR verdict must fail on a missing table, third-party PII or internal notes."]
    return []


def _grade_dunning_grace(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    invoices = _int_value(got, "invoices")
    warn, suspend = _value(got, "warn_first"), _value(got, "suspend_first")
    if invoices is None or invoices <= 0 or warn is None or suspend is None:
        return ["FAIL: the grace schedule needs at least one invoice and two timestamps."]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z", warn or ""):
        return ["FAIL: warn_first must be an ISO UTC timestamp."]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z", suspend or ""):
        return ["FAIL: suspend_first must be an ISO UTC timestamp."]
    if suspend <= warn:
        return ["FAIL: the suspend timestamp must fall after the warning timestamp."]
    if _value(got, "verdict") != "SCHEDULED":
        return ["FAIL: the dunning grace verdict must be SCHEDULED."]
    return []


def _grade_dunning_retry(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    invoices, soft, hard = (_int_value(got, name) for name in ("invoices", "soft", "hard"))
    recovered, gaps = _int_value(got, "recovered"), _int_value(got, "retry_gaps")
    mrr = _int_value(got, "recovered_mrr_cents")
    if None in (invoices, soft, hard, recovered, gaps, mrr) or min(soft, hard, recovered, gaps, mrr) < 0:
        return ["FAIL: the retry counts must be zero or above."]
    if soft + hard != invoices or recovered > soft or gaps > soft:
        return ["FAIL: soft and hard invoices must sum to the invoice count, and recovered and gaps fit soft."]
    if (_value(got, "verdict") == "PASS") != (soft > 0 and recovered == soft and gaps == 0 and hard == 0):
        return ["FAIL: the retry verdict must pass only with every soft invoice recovered and no gaps."]
    return []


GRADE_FIELDS = {
    "cx-demo-tenant-expiry-audit": ("entity", "date", "brief", "tenants", "expired", "expired_active", "pii_purge", "purge", "verdict"),
    "cx-departed-rep-orphan-audit": ("entity", "date", "brief", "inactive", "records", "orphans", "orphan_ids", "arr_at_risk_cents", "verdict"),
    "cx-depot-repair-quote-tieout": ("entity", "date", "brief", "jobs", "parts_cents", "labor_cents", "diag_cents", "tax_cents", "total_cents", "verdict"),
    "cx-design-token-drift-audit": ("entity", "date", "brief", "styles", "approved", "raw_hex", "raw_px", "verdict"),
    "cx-devportal-snippet-parity": ("entity", "date", "brief", "snippets", "spec_ok", "path_missing", "method_mismatch", "header_missing", "verdict"),
    "cx-digital-sku-checksum-audit": ("entity", "date", "brief", "skus", "bad_sha", "bad_size", "bad_mime", "bad_seat", "verdict"),
    "cx-directmail-cass-suppression": ("entity", "date", "brief", "rows", "print", "duplicate", "suppressed", "verdict"),
    "cx-disavow-syntax-dedupe-lint": ("entity", "date", "brief", "lines", "kept", "syntax", "dups", "comments", "verdict"),
    "cx-discontinued-sku-301-map": ("entity", "date", "brief", "retired", "successor", "fallback", "verdict"),
    "cx-discount-comm-haircut-calc": ("entity", "date", "brief", "deals", "base_cents", "adjusted_cents", "haircuts", "uplifts", "verdict"),
    "cx-distributor-pos-inv-tie": ("entity", "date", "brief", "channels", "pos_total", "key_total", "unbilled", "stuffing", "verdict"),
    "cx-dmca-notice-statute-lint": ("entity", "date", "brief", "notices", "complete", "missing", "verdict"),
    "cx-dogfood-blocker-triage": ("entity", "date", "brief", "reports", "duplicates", "blockers", "fast_follow", "verdict"),
    "cx-domain-dns-txt-verify-qa": ("entity", "date", "brief", "records", "verified", "token_mismatch", "wildcard", "ttl_low", "verdict"),
    "cx-dpia-field-retention-qa": ("entity", "date", "brief", "fields", "no_basis", "no_encryption", "bad_ttl", "verdict"),
    "cx-driver-root-cause-table": ("entity", "date", "brief", "tickets", "departments", "unmapped", "top_department", "verdict"),
    "cx-dropship-vendor-route-calc": ("entity", "date", "brief", "vendors", "eligible", "chosen", "landed_cents", "verdict"),
    "cx-dsar-export-package-audit": ("entity", "date", "brief", "requested", "present", "missing", "other_pii", "internal_notes", "verdict"),
    "cx-dunning-grace-suspend-date": ("entity", "date", "brief", "invoices", "warn_first", "suspend_first", "verdict"),
    "cx-dunning-retry-recovery-tie": ("entity", "date", "brief", "invoices", "soft", "hard", "recovered", "recovery_pct", "recovered_mrr_cents", "retry_gaps", "verdict"),
}


GRADERS = {
    "cx-demo-tenant-expiry-audit": _grade_demo_tenant,
    "cx-departed-rep-orphan-audit": _grade_departed_rep,
    "cx-depot-repair-quote-tieout": _grade_depot_repair,
    "cx-design-token-drift-audit": _grade_design_token,
    "cx-devportal-snippet-parity": _grade_devportal_snippet,
    "cx-digital-sku-checksum-audit": _grade_digital_sku,
    "cx-directmail-cass-suppression": _grade_directmail,
    "cx-disavow-syntax-dedupe-lint": _grade_disavow,
    "cx-discontinued-sku-301-map": _grade_redirect_map,
    "cx-discount-comm-haircut-calc": _grade_discount_comm,
    "cx-distributor-pos-inv-tie": _grade_distributor_tie,
    "cx-dmca-notice-statute-lint": _grade_dmca,
    "cx-dogfood-blocker-triage": _grade_dogfood,
    "cx-domain-dns-txt-verify-qa": _grade_domain_txt,
    "cx-dpia-field-retention-qa": _grade_dpia,
    "cx-driver-root-cause-table": _grade_driver_root,
    "cx-dropship-vendor-route-calc": _grade_dropship,
    "cx-dsar-export-package-audit": _grade_dsar,
    "cx-dunning-grace-suspend-date": _grade_dunning_grace,
    "cx-dunning-retry-recovery-tie": _grade_dunning_retry,
}


def _expected_rows(case):
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return None, {}, ["FAIL: the case has no expected card."]
    task_id = expected.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, {}, ["FAIL: the expected card task_id is not supported."]
    try:
        rows = _parse_lines(expected.get("lines"))
    except CardError:
        return None, {}, ["FAIL: the expected card lines are invalid."]
    return rows, dict(rows), []


def check_grade(case, output):
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    rows, exp, fixes = _expected_rows(case)
    if rows is None:
        return fixes
    if case["expected"].get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    return GRADERS[card.task_id](card, exp)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: The checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: The checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
