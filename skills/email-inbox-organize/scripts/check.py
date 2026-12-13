#!/usr/bin/env python3
"""Deterministic two-layer checker for the email-inbox-organize Project 90 skill.

Layer 1 (`runtime`): reads ONLY the raw email (case["input"]) and the candidate card. It
enforces the output contract (one raw JSON object, the exact key set, the declared types and
allowed enums) and the grounded rules the message itself determines. A FIX line names the rule
that failed, never the expected value.
Layer 2 (`grade`):   runs Layer 1, then compares the card against the hidden expected card
field by field, exactly, and fails on a wrong value, a missing key, or an extra key.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FIELDS = (
    "sender",
    "subject",
    "folder",
    "priority",
    "is_spam",
    "is_newsletter",
    "is_actionable",
    "needs_reply",
    "has_deadline",
    "deadline",
    "action_item",
)
ENUM_FIELDS = {
    "folder": ("billing", "customers", "newsletters", "vendors", "spam", "inbox"),
    "priority": ("urgent", "normal", "low"),
}
BOOL_FIELDS = (
    "is_spam",
    "is_newsletter",
    "is_actionable",
    "needs_reply",
    "has_deadline",
)
STRING_FIELDS = ("sender", "subject", "deadline", "action_item")

HEADER_RE = re.compile(r"^([A-Za-z][A-Za-z0-9-]*):\s?(.*)$")
ANGLE_ADDRESS_RE = re.compile(r"<([^<>\s]+@[^<>\s]+)>")
SPAM_AUTH_RE = re.compile(r"\b(?:dmarc|spf)=fail\b", re.I)
SPAM_BODY_MARKERS = (
    "verify your account",
    "confirm your password",
    "you have won",
    "claim your prize",
    "gift card code",
)
ASK_RE = re.compile(
    r"\b(?:please|could you|can you|would you|kindly|need you to|we need you to)\b",
    re.I,
)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
LEADING_ASK_WORD_RE = re.compile(r"^(?:please|kindly)\s+", re.I)
REPLY_RE = re.compile(
    r"\b(?:confirm\w*|reply|respond\w*|let us know|let me know|advise|approv\w*|sign|"
    r"rsvp|call me|call us|send us|send the|send back|share|schedule)\b",
    re.I,
)
URGENT_RE = re.compile(
    r"\b(?:urgent|asap|past due|final notice|escalat\w*|outage|sev1|overdue|immediately|p1)\b",
    re.I,
)
LOW_RE = re.compile(
    r"\b(?:fyi|for your information|no action needed|low priority)\b", re.I
)
CUSTOMER_RE = re.compile(
    r"\b(?:customer|escalat\w*|complaint|ticket|refund|double charged|our order)\b",
    re.I,
)
BILLING_RE = re.compile(
    r"\b(?:invoice|statement|amount due|balance due|payment|receipt|renewal|subscription|"
    r"autopay|remittance)\b",
    re.I,
)
VENDOR_RE = re.compile(
    r"\b(?:vendor|supplier|quote|purchase order|lead time|delivery window|backorder|freight|"
    r"dispatch|restock|sow)\b",
    re.I,
)
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
LONG_DATE_RE = re.compile(
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2}),\s+(\d{4})",
    re.I,
)
DATE_TOKEN = (
    r"(?:\d{4}-\d{2}-\d{2}|(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+\d{1,2},\s+\d{4})"
)
DEADLINE_RE = re.compile(
    r"(?i)\b(?:by|due|before|no later than|deadline(?:\s+is|\s+on)?)\s+"
    r"(?:(?:the|on)\s+)?(" + DATE_TOKEN + r")"
)


def parse_message(input_text: str) -> tuple[dict[str, str], str]:
    """Split the raw message into lowercased header values and the body text after them."""
    headers: dict[str, str] = {}
    lines = input_text.splitlines()
    body_at = len(lines)
    for index, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped:
            body_at = index + 1
            break
        match = HEADER_RE.match(stripped)
        if not match:
            body_at = index
            break
        headers[match.group(1).lower()] = match.group(2).strip()
    return headers, "\n".join(lines[body_at:]).strip()


def sender_address(from_value: str) -> str:
    """The bare lowercased address inside a From header, without a display name."""
    match = ANGLE_ADDRESS_RE.search(from_value)
    address = match.group(1) if match else from_value
    return address.strip().strip("<>").lower()


def sentence_units(body: str) -> list[str]:
    """The body cut into line-sized sentence units, in reading order."""
    units: list[str] = []
    for line in body.splitlines():
        for part in SENTENCE_SPLIT_RE.split(line.strip()):
            part = part.strip()
            if part:
                units.append(part)
    return units


def first_ask_sentence(body: str) -> str:
    """The first sentence unit that asks the reader to do something, or an empty string."""
    for unit in sentence_units(body):
        if ASK_RE.search(unit):
            return unit
    return ""


def normalize_action(sentence: str) -> str:
    """The ask sentence as an action: no leading Please or Kindly, no trailing period."""
    text = LEADING_ASK_WORD_RE.sub("", sentence.strip())
    text = text.rstrip()
    if text.endswith("."):
        text = text[:-1].rstrip()
    return text


def iso_date(token: str) -> str | None:
    """The ISO form of one date token, or None when it is not a real date spelling."""
    if ISO_DATE_RE.fullmatch(token):
        return token
    match = LONG_DATE_RE.fullmatch(token)
    if not match:
        return None
    month = MONTHS[match.group(1).lower()]
    return f"{int(match.group(3)):04d}-{month:02d}-{int(match.group(2)):02d}"


def deadline_date(body: str) -> str:
    """The first due date the body states after a deadline word, as ISO, or an empty string."""
    match = DEADLINE_RE.search(body)
    if not match:
        return ""
    return iso_date(match.group(1)) or ""


def is_spam_message(headers: dict[str, str], body: str) -> bool:
    """True when the auth headers fail or the body carries a phishing line."""
    if SPAM_AUTH_RE.search(headers.get("authentication-results", "")):
        return True
    lowered = body.casefold()
    return any(marker in lowered for marker in SPAM_BODY_MARKERS)


def is_newsletter_message(headers: dict[str, str], body: str) -> bool:
    """True when the message offers an unsubscribe path."""
    return bool(headers.get("list-unsubscribe")) or "unsubscribe" in body.casefold()


def derive(input_text: str) -> dict[str, Any]:
    """The full inbox card the raw message determines, field by field."""
    headers, body = parse_message(input_text)
    subject = headers.get("subject", "")
    search_text = f"{subject}\n{body}"
    spam = is_spam_message(headers, body)
    newsletter = (not spam) and is_newsletter_message(headers, body)
    muted = spam or newsletter

    ask = "" if muted else first_ask_sentence(body)
    action_item = normalize_action(ask) if ask else ""
    actionable = bool(action_item)
    needs_reply = actionable and REPLY_RE.search(action_item) is not None
    deadline = "" if muted else deadline_date(body)

    if muted:
        priority = "low"
    elif URGENT_RE.search(search_text):
        priority = "urgent"
    elif LOW_RE.search(search_text):
        priority = "low"
    else:
        priority = "normal"

    if spam:
        folder = "spam"
    elif newsletter:
        folder = "newsletters"
    elif CUSTOMER_RE.search(search_text):
        folder = "customers"
    elif BILLING_RE.search(search_text):
        folder = "billing"
    elif VENDOR_RE.search(search_text):
        folder = "vendors"
    else:
        folder = "inbox"

    return {
        "sender": sender_address(headers.get("from", "")),
        "subject": subject,
        "folder": folder,
        "priority": priority,
        "is_spam": spam,
        "is_newsletter": newsletter,
        "is_actionable": actionable,
        "needs_reply": needs_reply,
        "has_deadline": bool(deadline),
        "deadline": deadline,
        "action_item": action_item,
    }


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    """The card as a dict, or (None, FIX lines) when the reply breaks the output contract."""
    fixes: list[str] = []
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the 11 required keys."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown fences. Output ONLY the raw JSON object."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with { and end with } with no prose before or after."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, [
            "FIX: Output is not valid JSON. Output one raw JSON object with 11 keys."
        ]
    if not isinstance(data, dict):
        return None, ["FIX: Top level must be a JSON object."]

    missing = [name for name in FIELDS if name not in data]
    extra = [name for name in data if name not in FIELDS]
    if missing:
        fixes.append("FIX: Missing required keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unexpected keys: " + ", ".join(sorted(extra)) + ".")
    if missing or extra:
        return None, fixes

    for name, allowed in ENUM_FIELDS.items():
        value = data[name]
        if not isinstance(value, str) or value not in allowed:
            fixes.append(
                f"FIX: {name} must be one of the allowed {name} values. Got {value!r}."
            )
    for name in BOOL_FIELDS:
        if type(data[name]) is not bool:
            fixes.append(f"FIX: {name} must be true or false. Got {data[name]!r}.")
    for name in STRING_FIELDS:
        if not isinstance(data[name], str):
            fixes.append(f"FIX: {name} must be a string. Got {data[name]!r}.")
    if fixes:
        return None, fixes
    return data, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    """Layer 1: shape, schema, types, enums and grounded rules. No FIX line names an answer."""
    data, fixes = _parse_output(output)
    if data is None:
        return fixes

    expected = derive(input_text)
    if data["sender"] != expected["sender"]:
        fixes.append(
            "FIX: sender must be the bare address from the From header, lowercased and without "
            "the display name."
        )
    if data["subject"] != expected["subject"]:
        fixes.append(
            "FIX: subject must be copied character for character from the Subject header."
        )
    if data["folder"] != expected["folder"]:
        fixes.append(
            "FIX: folder must follow the first matching routing rule for this message."
        )
    if data["priority"] != expected["priority"]:
        fixes.append("FIX: priority must follow the urgency rules for this message.")
    if data["is_spam"] != expected["is_spam"]:
        fixes.append(
            "FIX: is_spam must match the phishing signals in the headers and body."
        )
    if data["is_newsletter"] != expected["is_newsletter"]:
        fixes.append(
            "FIX: is_newsletter must match the unsubscribe signals in the message."
        )
    if data["is_actionable"] != expected["is_actionable"]:
        fixes.append(
            "FIX: is_actionable must match whether the body carries an ask sentence and the "
            "message is not muted."
        )
    if data["needs_reply"] != expected["needs_reply"]:
        fixes.append(
            "FIX: needs_reply must match whether the ask requests a reply, confirmation, "
            "approval, signature, RSVP, call, or files sent back."
        )
    if data["has_deadline"] != expected["has_deadline"]:
        fixes.append(
            "FIX: has_deadline must match whether the body states a due date after a deadline "
            "word."
        )
    if data["deadline"] != expected["deadline"]:
        fixes.append(
            "FIX: deadline must be the due date in YYYY-MM-DD form, or an empty string when "
            "has_deadline is false."
        )
    if data["action_item"] != expected["action_item"]:
        fixes.append(
            "FIX: action_item must be the first ask sentence with a leading Please or Kindly "
            "removed and no final period, or an empty string when is_actionable is false."
        )
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    expected = case["expected"]
    for name in FIELDS:
        if name not in expected:
            errors.append(f"FAIL: expected card has no {name} field")
        elif data[name] != expected[name]:
            errors.append(f"FAIL: {name}={data[name]!r} expected {expected[name]!r}")
    for name in expected:
        if name not in FIELDS:
            errors.append(f"FAIL: unexpected field {name} in expected card")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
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
