#!/usr/bin/env python3
"""Pure deterministic renderer for the crm-lead-qualify Project 90 skill.

Transforms extracted lead JSON from `--input` ONLY into a normalized,
tier-mapped, routing-assigned CRM JSON record. Normalizes wrappers, casing,
Unicode NFC, honorifics/suffixes, E.164 phone numbers, headcount tiers, and
deterministic routing owner assignment without reading `--case`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

REQUIRED_INPUT_KEYS = {
    "contact_name",
    "email",
    "phone",
    "company",
    "employee_count_text",
    "intent_category",
}

ALLOWED_INTENTS = (
    "demo_request",
    "pricing_quote",
    "support_existing",
    "partnership",
    "general_inquiry",
)

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
MARKDOWN_MAILTO_RE = re.compile(r"^\[([^\]]+)\]\((?:mailto:)?([^)]+)\)$", re.I)
ANGLE_EMAIL_RE = re.compile(r"<([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})>")
EMAIL_LABEL_RE = re.compile(r"^(?:work\s+)?e-?mail(?:\s+address)?\s*:\s*", re.I)
TRAILING_ANGLE_EMAIL_RE = re.compile(r"\s*<[^<>@\s]+@[^<>@\s]+>\s*$")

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
PHONE_PREFIX_RE = re.compile(r"^(?:tel(?:ephone)?|phone|mobile|mob|cell|ph|direct)\s*:\s*", re.I)
PHONE_EXT_RE = re.compile(r"\s*(?:,|;)?\s*(?:ext\.?|extension|x|#)\s*[:.=]?\s*\d+\s*$", re.I)
TRUNK_ZERO_RE = re.compile(r"^(\+\d{1,3})\s*\(0\)\s*")

TRAILING_HC_PAREN_RE = re.compile(
    r"\s*\(\s*~?\d[\d,]*(?:\.\d+)?\s*k?(?:\s*(?:-|to|–|—)\s*\d[\d,]*(?:\.\d+)?\s*k?)?\+?"
    r"\s*(?:employees?|staff|people|persons|ftes?|headcount|team(?:\s+members?)?)\s*\)\s*$",
    re.I,
)

NULL_TOKENS = {
    "",
    "none",
    "n/a",
    "na",
    "n.a.",
    "null",
    "nil",
    "-",
    "--",
    "---",
    "not provided",
    "none provided",
    "not available",
    "no phone",
    "not mentioned",
    "not stated",
    "not listed",
    "none listed",
    "not given",
    "unknown",
    "unspecified",
    "not specified",
    "omitted",
    "unavailable",
}

SOLO_TOKENS = {
    "solo",
    "solo founder",
    "just me",
    "sole proprietor",
    "freelancer",
    "self-employed",
    "me only",
}

HEADCOUNT_UNIT_RE = re.compile(
    r"\b(?:approx|approximately|around|about|roughly|nearly|over|more\s+than|at\s+least|under|less\s+than|"
    r"fewer\s+than|below|greater\s+than|above|up\s+to|"
    r"full[-\s]?time|part[-\s]?time|ca|est|estimated|global|total|of\s+us|of|"
    r"employees?|staff|people|persons|folks|ftes?|headcount|team\s+members?|team|members?|workers?|"
    r"company|org|organization|size)\b\.?",
    re.I,
)
EXCLUSIVE_UPPER_RE = re.compile(r"(?:\b(?:under|less\s+than|fewer\s+than|below)\b|<(?!=))", re.I)
EXCLUSIVE_LOWER_RE = re.compile(r"(?:\b(?:over|more\s+than|greater\s+than|above)\b|>(?!=))", re.I)
NUM_TOKEN_RE = r"(\d+(?:\.\d+)?)\s*(k)?"
HEADCOUNT_RANGE_RE = re.compile(rf"^{NUM_TOKEN_RE}\s*(?:-|to)\s*{NUM_TOKEN_RE}$", re.I)
HEADCOUNT_SINGLE_RE = re.compile(rf"^{NUM_TOKEN_RE}$", re.I)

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

COMPANY_CANON_WORDS = {
    "llc": "LLC",
    "llp": "LLP",
    "lp": "LP",
    "plc": "PLC",
    "inc": "Inc.",
    "inc.": "Inc.",
    "corp": "Corp.",
    "corp.": "Corp.",
    "ltd": "Ltd.",
    "ltd.": "Ltd.",
    "co.": "Co.",
    "gmbh": "GmbH",
    "sa": "SA",
    "bv": "BV",
    "ai": "AI",
    "it": "IT",
    "us": "US",
    "uk": "UK",
    "eu": "EU",
    "iot": "IoT",
    "saas": "SaaS",
    "b2b": "B2B",
    "hq": "HQ",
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


def _fold_char(ch: str) -> str:
    if ch in TRANSLIT_MAP:
        return TRANSLIT_MAP[ch]
    decomposed = unicodedata.normalize("NFD", ch)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def _fold_text(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text)
    return "".join(_fold_char(c) for c in nfc).lower()


def _strip_wrappers(text: str) -> str:
    s = unicodedata.normalize("NFC", text).strip()
    pairs = (("**", "**"), ("__", "__"), ("`", "`"), ('"', '"'), ("'", "'"), ("“", "”"), ("‘", "’"), ("<", ">"), ("[", "]"))
    changed = True
    while changed and s:
        changed = False
        for left, right in pairs:
            if len(s) > len(left) + len(right) and s.startswith(left) and s.endswith(right):
                s = s[len(left) : len(s) - len(right)].strip()
                changed = True
    return " ".join(s.split())


def _is_all_upper_or_lower(s: str) -> bool:
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    return all(c.isupper() for c in letters) or all(c.islower() for c in letters)


def _smart_title_word(word: str) -> str:
    if not word:
        return word
    parts = re.split(r"([-'\u2019&])", word)
    out: list[str] = []
    for part in parts:
        if part in {"-", "'", "\u2019", "&"} or not part:
            out.append(part)
        else:
            out.append(part[0].upper() + part[1:].lower())
    return "".join(out)


def _smart_title_person(name: str) -> str:
    return " ".join(_smart_title_word(w) for w in name.split())


def _smart_title_company(company: str) -> str:
    tokens = company.split()
    out: list[str] = []
    for idx, tok in enumerate(tokens):
        low = tok.lower()
        if low in COMPANY_CANON_WORDS:
            out.append(COMPANY_CANON_WORDS[low])
        elif idx > 0 and low in {"of", "and", "the", "for", "at", "in", "on", "de", "la"}:
            out.append(low)
        else:
            out.append(_smart_title_word(tok))
    return " ".join(out)


def _normalize_name(raw_name: str) -> tuple[str | None, list[str]]:
    s = _strip_wrappers(raw_name)
    s = TRAILING_ANGLE_EMAIL_RE.sub("", s).strip()
    if not s:
        return None, ["FIX: `contact_name` must be a non-empty string."]

    prev = None
    while prev != s:
        prev = s
        s = SUFFIX_RE.sub("", s).strip().rstrip(",").strip()
        s = _strip_ambiguous_suffix(s).strip()

    prev = None
    while prev != s:
        prev = s
        s = PREFIX_RE.sub("", s).strip()

    if "," in s:
        parts = [p.strip() for p in s.split(",") if p.strip()]
        if len(parts) == 2:
            s = f"{parts[1]} {parts[0]}"

    prev = None
    while prev != s:
        prev = s
        s = PREFIX_RE.sub("", s).strip()
        s = SUFFIX_RE.sub("", s).strip().rstrip(",").strip()
        s = _strip_ambiguous_suffix(s).strip()

    s = " ".join(s.replace(",", " ").split())
    if not s or _fold_text(s) in NULL_TOKENS:
        return None, ["FIX: `contact_name` must be a real contact name from the lead form."]

    if _is_all_upper_or_lower(s):
        s = _smart_title_person(s)
    return unicodedata.normalize("NFC", s), []


def _normalize_email(raw_email: str) -> tuple[str | None, list[str]]:
    s = raw_email.strip()
    m = MARKDOWN_MAILTO_RE.match(s)
    if m:
        s = m.group(2).strip()
    s = _strip_wrappers(s)
    s = EMAIL_LABEL_RE.sub("", s).strip()
    if s.lower().startswith("mailto:"):
        s = s[7:].strip()
    angle_matches = ANGLE_EMAIL_RE.findall(s)
    if len(angle_matches) == 1:
        s = angle_matches[0]
    s = _strip_wrappers(s)
    s = s.rstrip(".,;:)>\"'").strip().lower()
    if not EMAIL_RE.match(s) or ".." in s.split("@", 1)[1]:
        return None, [f"FIX: `email` ({raw_email!r}) is not a valid email address."]
    return s, []


def _normalize_phone(raw_phone: str | None) -> tuple[str | None, list[str]]:
    if raw_phone is None:
        return None, []
    s = _strip_wrappers(raw_phone)
    s = PHONE_PREFIX_RE.sub("", s).strip()
    low_clean = s.strip("[]() ").lower()
    if low_clean in NULL_TOKENS:
        return None, []

    s = PHONE_EXT_RE.sub("", s).strip()
    s = TRUNK_ZERO_RE.sub(r"\1", s).strip()
    if re.search(r"[A-Za-z]", s):
        return None, [
            f"FIX: `phone` ({raw_phone!r}) contains unexpected text; copy only the phone digits or \"\"."
        ]

    has_plus = s.startswith("+")
    digits = re.sub(r"\D", "", s)
    if not digits:
        return None, []

    if has_plus:
        if 8 <= len(digits) <= 15 and digits[0] != "0":
            e164 = f"+{digits}"
        else:
            return None, [f"FIX: `phone` ({raw_phone!r}) has invalid international E.164 length."]
    elif s.startswith("00") and 10 <= len(digits) <= 17 and digits[2] != "0":
        e164 = f"+{digits[2:]}"
    elif len(digits) == 10:
        e164 = f"+1{digits}"
    elif len(digits) == 11 and digits.startswith("1"):
        e164 = f"+{digits}"
    else:
        return None, [f"FIX: `phone` ({raw_phone!r}) must be a valid 10-digit US/CA or +country E.164 phone."]

    return e164, []


def _normalize_company(raw_company: str) -> tuple[str | None, list[str]]:
    s = _strip_wrappers(raw_company).rstrip(",;:").strip()
    s = TRAILING_HC_PAREN_RE.sub("", s).strip()
    s = " ".join(s.split())
    if not s or _fold_text(s) in NULL_TOKENS:
        return None, ["FIX: `company` must be a non-empty organization name."]

    if _is_all_upper_or_lower(s):
        s = _smart_title_company(s)
    return unicodedata.normalize("NFC", s), []


def _parse_headcount_tier(raw_count: str | None) -> tuple[str | None, list[str]]:
    if raw_count is None:
        return "unknown", []
    s = _strip_wrappers(raw_count).strip("() ").lower().replace(",", "")
    if s in NULL_TOKENS:
        return "unknown", []
    if s in SOLO_TOKENS:
        return "startup", []

    exclusive_upper = bool(EXCLUSIVE_UPPER_RE.search(s))
    exclusive_lower = bool(EXCLUSIVE_LOWER_RE.search(s))
    s = HEADCOUNT_UNIT_RE.sub("", s)
    for ch in ("~", "+", "≈", ">", "<", "="):
        s = s.replace(ch, "")
    s = s.replace("–", "-").replace("—", "-").strip("() ").strip()
    s = " ".join(s.split())
    if s in NULL_TOKENS:
        return "unknown", []

    m_range = HEADCOUNT_RANGE_RE.match(s)
    if m_range:
        val = float(m_range.group(3)) * (1000.0 if m_range.group(4) else 1.0)
        count = int(round(val))
    else:
        m_single = HEADCOUNT_SINGLE_RE.match(s)
        if not m_single:
            return None, [
                f"FIX: `employee_count_text` ({raw_count!r}) must be a number, range (e.g. '50-200'), '1.5k', or ''."
            ]
        val = float(m_single.group(1)) * (1000.0 if m_single.group(2) else 1.0)
        count = int(round(val))
        if exclusive_upper:
            count = max(0, count - 1)
        elif exclusive_lower:
            count += 1

    if count <= 49:
        return "startup", []
    if count <= 249:
        return "smb", []
    if count <= 999:
        return "mid_market", []
    return "enterprise", []


def _route_owner(intent: str, tier: str) -> str:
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


def render_lead_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "contact_name, email, phone, company, employee_count_text, intent_category."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = sorted(REQUIRED_INPUT_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_INPUT_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected JSON keys: {', '.join(extra)}."]

    for k in ("contact_name", "email", "company", "intent_category"):
        if not isinstance(data[k], str):
            return None, [f"FIX: `{k}` must be a JSON string, got {type(data[k]).__name__}."]
    for k in ("phone", "employee_count_text"):
        if data[k] is not None and not isinstance(data[k], str):
            return None, [f"FIX: `{k}` must be a JSON string (use \"\" if empty), got {type(data[k]).__name__}."]

    fixes: list[str] = []
    name_val, name_fixes = _normalize_name(data["contact_name"])
    email_val, email_fixes = _normalize_email(data["email"])
    phone_val, phone_fixes = _normalize_phone(data["phone"])
    comp_val, comp_fixes = _normalize_company(data["company"])
    tier_val, tier_fixes = _parse_headcount_tier(data["employee_count_text"])

    fixes.extend(name_fixes)
    fixes.extend(email_fixes)
    fixes.extend(phone_fixes)
    fixes.extend(comp_fixes)
    fixes.extend(tier_fixes)

    intent_raw = _strip_wrappers(data["intent_category"]).lower().replace("-", "_").replace(" ", "_")
    if intent_raw not in ALLOWED_INTENTS:
        fixes.append(
            f"FIX: `intent_category` must be one of {', '.join(ALLOWED_INTENTS)}, got {data['intent_category']!r}."
        )

    if fixes:
        return None, fixes

    assert name_val is not None and email_val is not None and comp_val is not None and tier_val is not None
    result = {
        "contact_name": name_val,
        "email": email_val,
        "phone": phone_val,
        "company": comp_val,
        "company_size_tier": tier_val,
        "intent_category": intent_raw,
        "routing_owner": _route_owner(intent_raw, tier_val),
    }
    return json.dumps(result, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_lead_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
