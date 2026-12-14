#!/usr/bin/env python3
"""Deterministic two-layer checker for the support-ticket-route Project 90 skill.

Layer 1 (`runtime`): accepts only the canonical routing envelope, then checks the
queue and macro maps, the SLA table, the due-time arithmetic, the escalation rule,
the draft citations, and the ticket id, tier and timestamp copied from the input.
Rejections are rule-only `FIX:` lines that never print an expected value.
Layer 2 (`grade`): runs Layer 1, then compares the envelope with case["expected"]
exactly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ENVELOPE_KEYS = (
    "ticket_id",
    "customer_tier",
    "received_utc",
    "category",
    "queue",
    "priority",
    "sla_first_response_minutes",
    "sla_due_utc",
    "escalate_immediately",
    "macro_id",
    "draft_reply",
)
ENVELOPE_KEY_SET = set(ENVELOPE_KEYS)
TIERS = ("enterprise", "pro", "free")
CATEGORIES = (
    "security_incident",
    "outage_p0",
    "billing_refund",
    "account_access",
    "bug_report",
    "feature_request",
    "general_inquiry",
)
QUEUES = {
    "security_incident": "secops",
    "outage_p0": "incident-response",
    "billing_refund": "billing-ops",
    "account_access": "identity-support",
    "bug_report": "tier2-engineering",
    "feature_request": "product-feedback",
    "general_inquiry": "tier1-support",
}
MACROS = {
    "security_incident": "MACRO-SEC-01",
    "outage_p0": "MACRO-OUTAGE-01",
    "billing_refund": "MACRO-BILL-01",
    "account_access": "MACRO-ACCESS-01",
    "bug_report": "MACRO-BUG-01",
    "feature_request": "MACRO-FEAT-01",
    "general_inquiry": "MACRO-GEN-01",
}
SLA_MINUTES = {
    "P0": {"enterprise": 15, "pro": 15, "free": 15},
    "P1": {"enterprise": 30, "pro": 60, "free": 120},
    "P2": {"enterprise": 120, "pro": 240, "free": 480},
    "P3": {"enterprise": 480, "pro": 1440, "free": 2880},
}

TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
HEADER_RE = re.compile(r"^([A-Z][A-Z-]*):(.*)$")
HEADER_LABELS = ("TICKET-ID", "TIER", "RECEIVED-UTC", "SUBJECT", "ATTACHMENTS")


class TicketError(ValueError):
    """The raw ticket text is missing a required header line."""


class _StrictJSONError(ValueError):
    pass


def _no_constant(name: str) -> Any:
    raise _StrictJSONError(f"{name} is not valid JSON")


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict:
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise _StrictJSONError(f"duplicate key {key!r}")
        obj[key] = value
    return obj


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_no_constant)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_output(output: str) -> tuple[Any, list[str]]:
    raw = (output or "").strip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output the one JSON envelope, with no fences."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output only the JSON envelope."]
    try:
        return _loads(raw), []
    except ValueError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Output one JSON object only."]


def parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not TIMESTAMP_RE.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_ticket(raw: str) -> dict[str, Any]:
    if not isinstance(raw, str) or not raw.strip():
        raise TicketError("FIX: The input is empty. Paste the support ticket text.")
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    fields: dict[str, str] = {}
    body: list[str] | None = None
    for line in lines:
        if body is not None:
            body.append(line)
            continue
        if line == "BODY:":
            body = []
            continue
        match = HEADER_RE.match(line)
        if match is None:
            raise TicketError(
                "FIX: Every line before BODY: must be one header line such as TICKET-ID: value."
            )
        label, value = match.group(1), match.group(2)
        if label not in HEADER_LABELS:
            raise TicketError("FIX: Rename or remove the unknown header line before BODY:.")
        if label in fields:
            raise TicketError("FIX: Keep one header line for each label before BODY:.")
        fields[label] = value[1:] if value.startswith(" ") else value
    if body is None:
        raise TicketError("FIX: Add the BODY: line and copy every ticket line after it.")

    missing = [label for label in HEADER_LABELS if label not in fields]
    if missing:
        raise TicketError("FIX: Add the missing header line(s): " + ", ".join(missing) + ".")

    ticket_id = fields["TICKET-ID"].strip()
    tier = fields["TIER"].strip()
    received = fields["RECEIVED-UTC"].strip()
    subject = fields["SUBJECT"]
    attachments_raw = fields["ATTACHMENTS"].strip()

    if not ticket_id:
        raise TicketError("FIX: TICKET-ID must carry one non-empty identifier.")
    if tier not in TIERS:
        raise TicketError("FIX: TIER must carry one allowed tier word.")
    if parse_timestamp(received) is None:
        raise TicketError("FIX: RECEIVED-UTC must carry one ISO UTC timestamp.")
    if not subject:
        raise TicketError("FIX: SUBJECT must carry one non-empty subject line.")

    if attachments_raw.casefold() == "none" or not attachments_raw:
        attachments: list[str] = []
    else:
        attachments = [part.strip() for part in attachments_raw.split(",") if part.strip()]

    return {
        "ticket_id": ticket_id,
        "customer_tier": tier,
        "subject": subject,
        "body_lines": body,
        "attachments": attachments,
        "received_utc": received,
    }


def check_runtime(input_text: str, output: str) -> list[str]:
    value, fixes = parse_output(output)
    if value is None:
        return fixes
    if not isinstance(value, dict):
        return fixes + ["FIX: Output must be one JSON object starting with { and ending with }."]

    extra = sorted(set(value) - ENVELOPE_KEY_SET)
    missing = [key for key in ENVELOPE_KEYS if key not in value]
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level field(s): {extra}.")
    if missing:
        fixes.append(f"FIX: Add missing top-level field(s): {missing}.")
    if extra or missing:
        return fixes

    for key in ("ticket_id", "customer_tier", "received_utc", "category", "queue", "priority", "sla_due_utc", "macro_id", "draft_reply"):
        if not isinstance(value[key], str):
            fixes.append(f"FIX: {key} must be one string.")
    if not _is_int(value["sla_first_response_minutes"]) or value["sla_first_response_minutes"] <= 0:
        fixes.append("FIX: sla_first_response_minutes must be a whole number of minutes above zero.")
    if not isinstance(value["escalate_immediately"], bool):
        fixes.append("FIX: escalate_immediately must be true or false.")
    if fixes:
        return fixes

    ticket_id = value["ticket_id"]
    tier = value["customer_tier"]
    received = value["received_utc"]
    category = value["category"]
    queue = value["queue"]
    priority = value["priority"]
    minutes = value["sla_first_response_minutes"]
    due = value["sla_due_utc"]
    escalate = value["escalate_immediately"]
    macro_id = value["macro_id"]
    draft = value["draft_reply"]

    if not ticket_id or any(ch.isspace() for ch in ticket_id):
        fixes.append("FIX: ticket_id must be one non-empty token with no spaces.")
    if tier not in TIERS:
        fixes.append("FIX: customer_tier must be one of the three allowed tier words.")
    if category not in CATEGORIES:
        fixes.append("FIX: category must be one of the seven supported category words.")
    if priority not in SLA_MINUTES:
        fixes.append("FIX: priority must be one of the four supported priority words.")
    received_at = parse_timestamp(received)
    if received_at is None:
        fixes.append("FIX: received_utc must be one ISO UTC timestamp in the form YYYY-MM-DDTHH:MM:SSZ.")
    due_at = parse_timestamp(due)
    if due_at is None:
        fixes.append("FIX: sla_due_utc must be one ISO UTC timestamp in the form YYYY-MM-DDTHH:MM:SSZ.")
    if not draft:
        fixes.append("FIX: draft_reply must be one non-empty string.")
    if fixes:
        return fixes

    if queue != QUEUES[category]:
        fixes.append("FIX: queue must match the category.")
    if macro_id != MACROS[category]:
        fixes.append("FIX: macro_id must match the category.")
    minutes_ok = minutes == SLA_MINUTES[priority][tier]
    if not minutes_ok:
        fixes.append("FIX: sla_first_response_minutes must match the SLA table for the priority and customer tier.")
    expected_escalate = priority in {"P0", "P1"} and (
        category in {"security_incident", "outage_p0"} or tier == "enterprise"
    )
    if escalate != expected_escalate:
        fixes.append("FIX: escalate_immediately must follow the escalation rule for the priority, category and customer tier.")
    if due_at <= received_at:
        fixes.append("FIX: sla_due_utc must be later than received_utc.")
    if minutes_ok and due_at != received_at + timedelta(minutes=minutes):
        fixes.append("FIX: sla_due_utc must equal received_utc plus sla_first_response_minutes.")
    if ticket_id not in draft:
        fixes.append("FIX: draft_reply must cite the ticket id.")
    if queue not in draft:
        fixes.append("FIX: draft_reply must cite the queue.")
    if f"within {minutes} minutes" not in draft:
        fixes.append("FIX: draft_reply must cite the first-response minutes.")
    if "draft only" not in draft.casefold():
        fixes.append("FIX: draft_reply must say it is an unsent draft.")

    try:
        ticket = parse_ticket(input_text)
    except TicketError as exc:
        fixes.append(str(exc))
    else:
        if ticket_id != ticket["ticket_id"]:
            fixes.append("FIX: ticket_id must match the TICKET-ID line in the input.")
        if tier != ticket["customer_tier"]:
            fixes.append("FIX: customer_tier must match the TIER line in the input.")
        if received != ticket["received_utc"]:
            fixes.append("FIX: received_utc must match the RECEIVED-UTC line in the input.")
    return fixes


def _diff(expected: Any, actual: Any, path: str) -> list[str]:
    label = path or "output"
    if isinstance(expected, bool) or isinstance(actual, bool):
        if not (isinstance(expected, bool) and isinstance(actual, bool) and expected == actual):
            return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
        return []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"FAIL: {label} = {actual!r}, expected an object."]
        problems: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            child = f"{path}.{key}" if path else str(key)
            if key not in actual:
                problems.append(f"FAIL: Missing key {child!r}.")
            elif key not in expected:
                problems.append(f"FAIL: Unexpected key {child!r}.")
            else:
                problems.extend(_diff(expected[key], actual[key], child))
        return problems
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"FAIL: {label} = {actual!r}, expected an array."]
        if len(expected) != len(actual):
            return [f"FAIL: {label} has {len(actual)} items, expected {len(expected)}."]
        problems = []
        for index, (want, got) in enumerate(zip(expected, actual)):
            problems.extend(_diff(want, got, f"{path}[{index}]"))
        return problems
    if _is_int(expected):
        if not _is_int(actual) or actual != expected:
            return [f"FAIL: {label} = {actual!r}, expected whole number {expected!r}."]
        return []
    if expected is None:
        if actual is not None:
            return [f"FAIL: {label} = {actual!r}, expected null."]
        return []
    if not isinstance(expected, str) or not isinstance(actual, str) or expected != actual:
        return [f"FAIL: {label} = {actual!r}, expected {expected!r}."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    if errors:
        return errors
    try:
        actual = _loads((output or "").strip())
    except ValueError as exc:
        return [f"FAIL: Output is not valid JSON ({exc})."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = _loads(expected)
        except ValueError:
            return ["FAIL: Expected value is not JSON."]
    if not isinstance(expected, dict):
        return ["FAIL: Expected value is not an object."]
    return _diff(expected, actual, "")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError, UnicodeDecodeError):
        print("FIX: The case or output file could not be read as UTF-8 JSON.")
        return 1
    issues = (
        check_runtime(str(case.get("input", "")), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
