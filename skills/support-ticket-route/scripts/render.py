#!/usr/bin/env python3
"""Turn one support-ticket transcription card into the canonical routing envelope.

The student copies six fields from the ticket. This script owns every decision:
category, queue, priority, SLA minutes, SLA due time, escalation, approved macro
and the draft reply. It uses only the standard library and never sends anything.

Input  (--input): the student's raw JSON card.
Output (stdout):  the canonical routing JSON, or `FIX: ...` lines with exit 1
                  when the card is not usable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

CARD_KEYS = ("ticket_id", "customer_tier", "subject", "body_lines", "attachments", "received_utc")
CARD_KEY_SET = set(CARD_KEYS)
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
MACRO_OPENERS = {
    "security_incident": "We received your security report and opened a security incident.",
    "outage_p0": "We received your outage report and opened a major incident.",
    "billing_refund": "We received your billing request and will review the charge and any refund eligibility.",
    "account_access": "We received your account access request and will help restore access.",
    "bug_report": "We received your bug report and will attempt to reproduce the issue.",
    "feature_request": "We received your feature request and routed it to product feedback.",
    "general_inquiry": "We received your question and routed it to the support team.",
}

TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _phrase(phrase: str) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])")


SIGNALS = {
    "security_incident": tuple(
        _phrase(p)
        for p in (
            "security incident",
            "data breach",
            "security breach",
            "authentication bypass",
            "hacked",
            "hack",
            "compromised",
            "unauthorized access",
            "phishing",
            "malware",
            "ransomware",
            "stolen",
            "account takeover",
            "suspicious login",
            "leaked",
            "leak",
            "security vulnerability",
            "security concern",
            "security issue",
            "exploit",
        )
    ),
    "outage_p0": tuple(
        _phrase(p)
        for p in (
            "outage",
            "service is down",
            "services are down",
            "site is down",
            "api is down",
            "production is down",
            "dashboard is down",
            "down for all users",
            "down for all customers",
            "everything is down",
            "complete outage",
            "major incident",
            "sev1",
            "sev 1",
            "p0",
            "widespread",
            "total failure",
            "unavailable for all",
        )
    ),
    "billing_refund": tuple(
        _phrase(p)
        for p in (
            "refund",
            "refunded",
            "reimbursement",
            "chargeback",
            "billing dispute",
            "duplicate charge",
            "charged twice",
            "double charged",
            "overcharged",
            "wrong charge",
            "unauthorized charge",
            "billing error",
            "billing issue",
            "billing question",
            "billing",
            "invoice error",
            "incorrect invoice",
            "wrong invoice",
            "payment failed",
            "failed payment",
            "declined payment",
            "money back",
            "credit my account",
            "credit amount",
        )
    ),
    "account_access": tuple(
        _phrase(p)
        for p in (
            "login",
            "log in",
            "sign in",
            "signin",
            "sso",
            "mfa",
            "2fa",
            "password",
            "locked out",
            "lockout",
            "account locked",
            "authentication",
            "verification code",
            "reset link",
            "reset message",
            "access my account",
            "access the console",
            "cannot sign in",
            "cannot log in",
            "unable to sign in",
            "unable to log in",
        )
    ),
    "bug_report": tuple(
        _phrase(p)
        for p in (
            "bug",
            "error",
            "crash",
            "crashes",
            "exception",
            "stack trace",
            "not working",
            "does not work",
            "doesn't work",
            "broken",
            "fails",
            "failed",
            "failing",
            "failure",
            "glitch",
            "regression",
            "freezes",
            "freezing",
            "timeout",
            "defect",
            "reproduce",
            "500 error",
            "404 error",
            "null pointer",
        )
    ),
    "feature_request": tuple(
        _phrase(p)
        for p in (
            "feature request",
            "feature idea",
            "please add",
            "can you add",
            "could you add",
            "would like to see",
            "suggestion",
            "enhancement",
            "new feature",
            "integration with",
            "roadmap",
            "improvement",
            "wish list",
            "request a feature",
        )
    ),
    "general_inquiry": (),
}

BILLING_DISPUTE_SIGNALS = tuple(
    _phrase(p)
    for p in (
        "billing dispute",
        "chargeback",
        "dispute the charge",
        "dispute this charge",
        "disputing the charge",
        "contested charge",
    )
)
LOCKED_OUT_SIGNALS = tuple(
    _phrase(p)
    for p in ("locked out", "lockout", "account locked", "locked account")
)


class CardError(ValueError):
    """The card cannot be rendered; the student must re-emit the whole card."""


def _fail(message: str) -> CardError:
    return CardError(f"FIX: {message}")


def _strict_loads(text: str) -> object:
    def no_constant(name: str) -> object:
        raise _fail("The card is not valid JSON. Output one JSON object only.")

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise _fail("The card repeats a key. Keep exactly one of each key.")
        return dict(pairs)

    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=no_constant)


def _normalize(text: str) -> str:
    text = text.casefold()
    for dash in ("-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        text = text.replace(dash, " ")
    return " ".join(text.split())


def _has_any(text: str, patterns: tuple[re.Pattern[str], ...]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def parse_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not TIMESTAMP_RE.fullmatch(value):
        raise _fail("received_utc must be one ISO UTC timestamp in the form YYYY-MM-DDTHH:MM:SSZ.")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise _fail("received_utc must be a real calendar date and time.") from None


def format_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_card(raw: str) -> dict[str, Any]:
    text = (raw or "").strip("\ufeff").strip()
    if not text:
        raise _fail(
            "Output is empty. Copy the six ticket fields into one JSON card and output it."
        )
    if "```" in text:
        raise _fail("Remove markdown code fences. Output only the JSON card.")
    try:
        data = _strict_loads(text)
    except CardError:
        raise
    except ValueError:
        raise _fail("The card is not valid JSON. Output one JSON object only.") from None
    if not isinstance(data, dict):
        raise _fail("Output must be one JSON object that carries the six card fields.")

    problems: list[str] = []
    extra = sorted(set(data) - CARD_KEY_SET)
    missing = [key for key in CARD_KEYS if key not in data]
    if extra:
        problems.append("Remove every key except ticket_id, customer_tier, subject, body_lines, attachments and received_utc.")
    if missing:
        problems.append("Add the missing card key(s): " + ", ".join(missing) + ".")
    if problems:
        raise CardError("\n".join("FIX: " + line for line in problems))

    ticket_id = data["ticket_id"]
    if not isinstance(ticket_id, str) or not ticket_id:
        problems.append("ticket_id must be one non-empty string copied from the TICKET-ID line.")
    elif any(ch.isspace() for ch in ticket_id):
        problems.append("ticket_id must be one token with no spaces around it or inside it.")

    tier = data["customer_tier"]
    if not isinstance(tier, str) or tier not in TIERS:
        problems.append("customer_tier must be the one tier word copied from the TIER line.")

    subject = data["subject"]
    if not isinstance(subject, str) or not subject.strip():
        problems.append("subject must be one non-empty string copied from the SUBJECT line.")
    elif "\n" in subject or "\r" in subject:
        problems.append("subject must stay on one line.")

    body = data["body_lines"]
    if not isinstance(body, list) or not all(isinstance(line, str) for line in body):
        problems.append("body_lines must be one list of strings, one string per body line.")
    elif any("\n" in line or "\r" in line for line in body):
        problems.append("Each body_lines entry must be one line, not several lines.")

    attachments = data["attachments"]
    if not isinstance(attachments, list) or not all(isinstance(name, str) for name in attachments):
        problems.append("attachments must be one list of filename strings, [] when there are none.")
    else:
        for name in attachments:
            if not name:
                problems.append("attachments must not hold an empty filename.")
                break
            if "," in name or name != name.strip():
                problems.append("attachments must hold one filename per item, without commas or surrounding spaces.")
                break

    received = data["received_utc"]
    if not isinstance(received, str):
        problems.append("received_utc must be one string copied from the RECEIVED-UTC line.")
    else:
        try:
            parse_timestamp(received)
        except CardError as exc:
            problems.append(str(exc).removeprefix("FIX: "))

    if problems:
        raise CardError("\n".join("FIX: " + line for line in problems))
    return dict(data)


def classify(subject: str, body_lines: list[str]) -> str:
    text = _normalize(" ".join([subject, *body_lines]))
    for category in CATEGORIES:
        if _has_any(text, SIGNALS[category]):
            return category
    return "general_inquiry"


def assign_priority(category: str, tier: str, text: str) -> str:
    if category in {"security_incident", "outage_p0"}:
        return "P0"
    if category in {"billing_refund", "account_access", "bug_report"}:
        if tier == "enterprise":
            return "P1"
        if tier == "pro":
            if category == "billing_refund" and _has_any(text, BILLING_DISPUTE_SIGNALS):
                return "P1"
            if category == "account_access" and _has_any(text, LOCKED_OUT_SIGNALS):
                return "P1"
        return "P2"
    return "P3"


def render_card(card: dict[str, Any]) -> dict[str, Any]:
    subject = card["subject"]
    body_lines = list(card["body_lines"])
    tier = card["customer_tier"]
    ticket_id = card["ticket_id"]
    received = card["received_utc"]
    text = _normalize(" ".join([subject, *body_lines]))

    category = classify(subject, body_lines)
    queue = QUEUES[category]
    macro_id = MACROS[category]
    priority = assign_priority(category, tier, text)
    minutes = SLA_MINUTES[priority][tier]
    received_at = parse_timestamp(received)
    due = received_at + timedelta(minutes=minutes)
    escalate = priority in {"P0", "P1"} and (
        category in {"security_incident", "outage_p0"} or tier == "enterprise"
    )
    draft = (
        f"Draft reply for ticket {ticket_id}: {MACRO_OPENERS[category]} "
        f"Approved macro {macro_id}. Queue: {queue}. "
        f"First response due within {minutes} minutes. Draft only; not sent."
    )
    return {
        "ticket_id": ticket_id,
        "customer_tier": tier,
        "received_utc": received,
        "category": category,
        "queue": queue,
        "priority": priority,
        "sla_first_response_minutes": minutes,
        "sla_due_utc": format_timestamp(due),
        "escalate_immediately": escalate,
        "macro_id": macro_id,
        "draft_reply": draft,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        raw = Path(args.input).read_text(encoding="utf-8")
        payload = render_card(load_card(raw))
    except CardError as exc:
        print(exc)
        return 1
    except (OSError, UnicodeDecodeError):
        print("FIX: The card file could not be read as UTF-8 text.")
        return 1
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
