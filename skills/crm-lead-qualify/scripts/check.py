#!/usr/bin/env python3
"""Deterministic two-layer checker for the crm-lead-qualify Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate CRM JSON output.
Layer 2 (`grade`):   runs Layer 1 + exact verification against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {
    "contact_name",
    "email",
    "phone",
    "company",
    "company_size_tier",
    "intent_category",
    "routing_owner",
}

ALLOWED_TIERS = ("startup", "smb", "mid_market", "enterprise", "unknown")
ALLOWED_INTENTS = (
    "demo_request",
    "pricing_quote",
    "support_existing",
    "partnership",
    "general_inquiry",
)
ALLOWED_OWNERS = (
    "enterprise-ae",
    "mid-market-ae",
    "smb-ae",
    "inbound-sdr",
    "partner-team",
    "support-team",
)

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")
PHONE_SPAN_RE = re.compile(r"(?:\+|00)?[\d\s().-]{7,24}")

# "Hon" needs its dot: bare "Hon" is a common given name (Hon Wai Chan).
PREFIX_RE = re.compile(r"^(?:(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof|Professor|Rev|Sir)\.?|Hon\.|Honorable)\s+", re.I)
# II, V, MD, DO, PE and RN are also surnames (Minh Do, Naoko Ii, Lisa Pe). Strip them only after a
# comma, in dotted form, or (_strip_ambiguous_suffix) as an uppercase token after at least two name tokens.
SUFFIX_RE = re.compile(
    r"(?:(?:\s*,\s*|\s+)(?i:Jr\.?|Sr\.?|III|IV|Ph\.?D\.?|MBA|CPA|CFA|P\.?Eng\.?|Esq\.?|DDS|DVM|PMP|CISSP|"
    r"J\.?D\.?|MPH|LL\.?M\.?)"
    r"|\s*,\s*(?i:II|V|M\.?D\.?|D\.?O\.?|P\.?E\.?|R\.?N\.?)"
    r"|\s+(?i:M\.D\.?|D\.O\.?|P\.E\.?|R\.N\.?))\s*$"
)
AMBIGUOUS_SUFFIX_RE = re.compile(r"^(?P<keep>\S+(?:\s+\S+)+)\s+(?:II|V|MD|DO|PE|RN)\s*$")
CAPS_SUFFIX_RE = re.compile(r"^(?P<keep>\S+(?:\s+\S+)+)\s+(?:II|MD|PE|RN)\s*$")
SECRET_RE = re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")
PLACEHOLDER_TOKENS = {"n/a", "na", "tbd", "todo", "unknown", "none", "null", "john doe", "jane doe"}

TRANSLIT_MAP = {
    "ł": "l",
    "Ł": "L",
    "ø": "o",
    "Ø": "O",
    "đ": "d",
    "Đ": "D",
    "ð": "d",
    "Ð": "D",
    "þ": "th",
    "Þ": "Th",
    "ß": "ss",
    "æ": "ae",
    "Æ": "AE",
    "œ": "oe",
    "Œ": "OE",
}


def _strip_ambiguous_suffix(name: str) -> str:
    """Drop a trailing II/V/MD/DO/PE/RN credential token, keeping real short surnames.

    In a mixed-case name an uppercase trailing token reads as a credential (Jane Smith MD).
    An all-caps name gives no case signal, so only tokens that are rarely surnames
    (II, MD, PE, RN) are stripped there; DO and V stay (MINH VAN DO is Minh Van Do).
    """
    m = AMBIGUOUS_SUFFIX_RE.match(name)
    if not m:
        return name
    keep = m.group("keep")
    if any(ch.islower() for ch in keep) or CAPS_SUFFIX_RE.match(name):
        return keep
    return name


def _fold_text(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text)
    out: list[str] = []
    for ch in nfc:
        if ch in TRANSLIT_MAP:
            out.append(TRANSLIT_MAP[ch])
        else:
            dec = unicodedata.normalize("NFD", ch)
            out.extend(c for c in dec if unicodedata.category(c) != "Mn")
    return "".join(out).lower()


def _expected_owner(intent: str, tier: str) -> str:
    if intent == "support_existing":
        return "support-team"
    if intent == "partnership":
        return "partner-team"
    if intent == "general_inquiry":
        return "inbound-sdr"
    if tier == "enterprise":
        return "enterprise-ae"
    if tier == "mid_market":
        return "mid-market-ae"
    if tier == "smb":
        return "smb-ae"
    return "inbound-sdr"


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output a single raw JSON object."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY the raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    if SECRET_RE.search(output):
        fixes.append("FIX: Output contains a secret/credential token pattern; remove secrets.")

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    folded_input = " ".join(_fold_text(input_text).split())

    name = data["contact_name"]
    if not isinstance(name, str) or not name.strip():
        fixes.append("FIX: `contact_name` must be a non-empty string.")
    else:
        if name != " ".join(name.split()):
            fixes.append("FIX: `contact_name` must have single spaces and no leading/trailing whitespace.")
        if name.startswith(('"', "'", "`", "*")) or name.endswith(('"', "'", "`", "*")):
            fixes.append("FIX: Remove quotes or markdown wrappers from `contact_name`.")
        if PREFIX_RE.match(name):
            fixes.append(f"FIX: Remove honorific prefix (Mr./Ms./Dr./Prof.) from `contact_name`: {name!r}.")
        if SUFFIX_RE.search(name) or _strip_ambiguous_suffix(name) != name:
            fixes.append(f"FIX: Remove post-nominal suffix (Jr./PhD/MBA/etc.) from `contact_name`: {name!r}.")
        if name.strip().lower() in PLACEHOLDER_TOKENS and name.strip().lower() not in input_text.lower():
            fixes.append(f"FIX: `contact_name` ({name!r}) looks like a placeholder.")
        tokens = [t for t in re.split(r"[\s-]+", _fold_text(name)) if len(t) >= 2]
        if not tokens or not all(t in folded_input for t in tokens):
            fixes.append(f"FIX: `contact_name` ({name!r}) is not grounded in the lead form text.")

    email = data["email"]
    if not isinstance(email, str) or not email.strip():
        fixes.append("FIX: `email` must be a non-empty lowercase email string.")
    else:
        if email != email.strip() or email != email.lower():
            fixes.append("FIX: `email` must be lowercase and trimmed with no surrounding whitespace.")
        if not EMAIL_RE.match(email):
            fixes.append(f"FIX: `email` ({email!r}) is not a valid email format.")
        elif email not in input_text.lower():
            fixes.append(f"FIX: `email` ({email!r}) does not appear in the lead form text.")

    phone = data["phone"]
    if phone is not None:
        if not isinstance(phone, str) or not E164_RE.match(phone):
            fixes.append(f"FIX: `phone` must be E.164 format (+14155550123) or `null`, got {phone!r}.")
        else:
            raw_spans = [m.group(0) for m in PHONE_SPAN_RE.finditer(input_text)]
            spans: list[str] = []
            for raw_sp in raw_spans:
                d = re.sub(r"\D", "", raw_sp)
                if d:
                    spans.append(d)
                no_trunk = re.sub(r"^(\+\d{1,3})\s*\(0\)", r"\1", raw_sp.strip())
                d_nt = re.sub(r"\D", "", no_trunk)
                if d_nt and d_nt != d:
                    spans.append(d_nt)
            local_digits = phone[2:] if phone.startswith("+1") and len(phone) == 12 else phone[1:]
            if not any(phone[1:] in sp or local_digits in sp for sp in spans if sp):
                fixes.append(f"FIX: `phone` ({phone!r}) digits do not appear in the lead form text.")

    company = data["company"]
    if not isinstance(company, str) or not company.strip():
        fixes.append("FIX: `company` must be a non-empty string.")
    else:
        if company != " ".join(company.split()):
            fixes.append("FIX: `company` must have single spaces and no leading/trailing whitespace.")
        if company.startswith(('"', "'", "`", "*")) or company.endswith(('"', "'", "`", "*")):
            fixes.append("FIX: Remove quotes or markdown wrappers from `company`.")
        if company.strip().lower() in PLACEHOLDER_TOKENS and company.strip().lower() not in input_text.lower():
            fixes.append(f"FIX: `company` ({company!r}) looks like a placeholder.")
        comp_words = [w for w in re.split(r"[\s,.-]+", _fold_text(company)) if len(w) >= 2]
        if not comp_words or not all(w in folded_input for w in comp_words):
            fixes.append(f"FIX: `company` ({company!r}) is not grounded in the lead form text.")

    tier = data["company_size_tier"]
    if not isinstance(tier, str) or tier not in ALLOWED_TIERS:
        fixes.append(f"FIX: `company_size_tier` must be one of {', '.join(ALLOWED_TIERS)}, got {tier!r}.")

    intent = data["intent_category"]
    if not isinstance(intent, str) or intent not in ALLOWED_INTENTS:
        fixes.append(f"FIX: `intent_category` must be one of {', '.join(ALLOWED_INTENTS)}, got {intent!r}.")

    owner = data["routing_owner"]
    if not isinstance(owner, str) or owner not in ALLOWED_OWNERS:
        fixes.append(f"FIX: `routing_owner` must be one of {', '.join(ALLOWED_OWNERS)}, got {owner!r}.")
    elif isinstance(tier, str) and tier in ALLOWED_TIERS and isinstance(intent, str) and intent in ALLOWED_INTENTS:
        exp_owner = _expected_owner(intent, tier)
        if owner != exp_owner:
            fixes.append(
                f"FIX: `routing_owner` ({owner!r}) does not match the routing table for "
                f"`intent_category`={intent!r} and `company_size_tier`={tier!r}."
            )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    for field in (
        "contact_name",
        "email",
        "phone",
        "company",
        "company_size_tier",
        "intent_category",
        "routing_owner",
    ):
        if data[field] != exp[field]:
            errors.append(f"FAIL: {field}={data[field]!r} expected {exp[field]!r}")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
