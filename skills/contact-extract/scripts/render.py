#!/usr/bin/env python3
"""Deterministic renderer: converts flat 6-key contact JSON from a <=3B student into normalized JSON + vCard 3.0."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"name", "role", "company", "email", "phone", "url"}
NULL_STRINGS = {"null", "none", "n/a", "na", "nil", "-", "--"}

HONORIFIC_RE = re.compile(r"^(?:mr|mrs|ms|miss|mx|dr|prof|professor)\.?\s+", re.IGNORECASE)
CRED_COMMA_RE = re.compile(
    r"\s*,\s*(?:ph\.?d\.?|m\.?d\.?|cpa|pmp|p\.?e\.?|pe|esq\.?|mba|cfa|j\.?d\.?|jd|rn|cissp|dds|dvm|d\.?o\.?|mph|p\.?eng\.?|ll\.?m\.?|m\.?s\.?|b\.?s\.?)\.?\s*$",
    re.IGNORECASE,
)
CRED_BARE_RE = re.compile(
    r"(?<!,)\s+(?:Ph\.?D\.?|M\.?D\.?|CPA|PMP|Esq\.?|MBA|CFA|CISSP|DDS|DVM|P\.?Eng\.?)\s*$"
)

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
E164_BASE_RE = re.compile(r"^\+[1-9][0-9]{7,14}$")
PHONE_LABEL_RE = re.compile(
    r"^(?:tel(?:ephone)?|phone|ph|mobile|mob|cell|direct|dir|office|work|main|voice|call)\s*[:.]?\s*|^[mtpdw]\s*[:.]\s*",
    re.IGNORECASE,
)
PHONE_EXT_RE = re.compile(
    r"(?:\s*(?:,|;)?\s*(?:ext\.?|extension|x|#)\s*[:.=]?\s*([0-9]{1,6}))\s*$",
    re.IGNORECASE,
)
URL_LABEL_RE = re.compile(r"^(?:web(?:site)?|url|site|homepage|linkedin)\s*:\s*", re.IGNORECASE)
URL_VALID_RE = re.compile(r"^https?://[a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?$")
HOST_VALID_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")


def _clean_optional_str(val: Any, field: str, fixes: list[str]) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str):
        fixes.append(f"FIX: `{field}` must be a string or null, got {type(val).__name__}.")
        return None
    s = " ".join(val.split()).strip(" |•·").strip()
    if not s or s.lower() in NULL_STRINGS:
        return None
    return s


def _normalize_name(val: Any, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "name", fixes)
    if s is None:
        if not any(f.startswith("FIX: `name`") for f in fixes):
            fixes.append("FIX: `name` is required and must be a non-empty person name.")
        return None

    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        s = s[1:-1].strip()
    if "|" in s:
        s = s.split("|", 1)[0].strip()

    while True:
        prev = s
        s = HONORIFIC_RE.sub("", s).strip()
        s = CRED_COMMA_RE.sub("", s).strip()
        s = CRED_BARE_RE.sub("", s).strip()
        if s == prev:
            break

    if "," in s:
        parts = [p.strip() for p in s.split(",")]
        if len(parts) == 2 and parts[0] and parts[1]:
            right_low = parts[1].lower().rstrip(".")
            if right_low not in {"jr", "sr", "ii", "iii", "iv"}:
                if len(parts[0].split()) <= 2 and len(parts[1].split()) <= 2:
                    s = f"{parts[1]} {parts[0]}"

    s = " ".join(s.split())
    if len(re.findall(r"[A-Za-z]", s)) < 2:
        fixes.append(f"FIX: `name` must be a valid person name, got {val!r}.")
        return None
    return s


ORG_ONLY_SUFFIX_RE = re.compile(
    r"\b(?:studio|studios|llc|llp|inc\.?|corp\.?|corporation|ltd\.?|labs|agency|depot|foods|"
    r"logistics|robotics|systems|technologies|group|foundation|institute)\.?$",
    re.IGNORECASE,
)
ROLE_TITLE_WORD_RE = re.compile(
    r"\b(?:director|manager|engineer|lead|partner|analyst|specialist|designer|architect|"
    r"consultant|counsel|officer|president|vp|head|chair|founder|chief|coordinator|"
    r"developer|administrator|technician|attorney|advisor|scientist)\b",
    re.IGNORECASE,
)


def _normalize_role(val: Any, company: str | None, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "role", fixes)
    if s is None:
        return None
    if company:
        comp_esc = re.escape(company)
        s = re.sub(
            rf"(?:\s*(?:,|at|\||-|—|/)\s*){comp_esc}\s*$",
            "",
            s,
            flags=re.IGNORECASE,
        )
    s = s.strip(" ,;|-")
    return s or None


def _normalize_company(val: Any, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "company", fixes)
    if s is None:
        return None
    s = s.strip(" |•·")
    return s or None


def _normalize_email(val: Any, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "email", fixes)
    if s is None:
        return None
    s = s.strip("<>()[]\"'").strip()
    s = re.sub(r"^mailto:", "", s, flags=re.IGNORECASE).strip()
    s = s.rstrip(".,;:)>\"'").lower()
    if not EMAIL_RE.match(s) or ".." in s.split("@", 1)[1]:
        fixes.append(f"FIX: Invalid `email` format {val!r}. Output a valid lowercase email or null.")
        return None
    return s


def _normalize_phone(val: Any, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "phone", fixes)
    if s is None:
        return None

    if re.search(r"\b(?:fax|facsimile)\b", s, re.IGNORECASE):
        fixes.append("FIX: Do not put a Fax number in `phone`. Pick a Direct/Mobile/Office number or null.")
        return None

    s = PHONE_LABEL_RE.sub("", s).strip()
    ext: str | None = None
    m_ext = PHONE_EXT_RE.search(s)
    if m_ext:
        ext = m_ext.group(1)
        s = s[: m_ext.start()].strip()

    if re.search(r"[A-Za-z]", s):
        fixes.append(f"FIX: `phone` contains unexpected text ({val!r}). Copy only the phone number and optional extension, or null.")
        return None

    s = re.sub(r"^(\+\d{1,3})\s*\(0\)\s*", r"\1", s)
    digits = re.sub(r"\D", "", s)
    if s.startswith("+"):
        base = f"+{digits}"
    elif len(digits) == 10:
        base = f"+1{digits}"
    elif len(digits) == 11 and digits.startswith("1"):
        base = f"+{digits}"
    else:
        fixes.append(
            f"FIX: Cannot normalize phone {val!r} to E.164. Provide a 10-digit US/Canada number, +1..., or +<country code>."
        )
        return None

    if not E164_BASE_RE.match(base):
        fixes.append(f"FIX: Normalized phone {base!r} is not valid E.164 (+ followed by 8 to 15 digits).")
        return None

    return f"{base};ext={ext}" if ext else base


def _normalize_url(val: Any, fixes: list[str]) -> str | None:
    s = _clean_optional_str(val, "url", fixes)
    if s is None:
        return None

    s = s.strip("<>()[]\"'").strip()
    s = URL_LABEL_RE.sub("", s).strip()
    s = s.strip("<>()[]\"'").rstrip(".,;:)>\"'")
    if not s or s.lower() in NULL_STRINGS:
        return None
    if re.search(r"\s", s):
        fixes.append(f"FIX: `url` must not contain spaces ({val!r}).")
        return None

    if "://" in s:
        scheme_raw, rest_full = s.split("://", 1)
        scheme = scheme_raw.lower()
        if scheme not in {"http", "https"}:
            fixes.append(f"FIX: `url` scheme must be http or https, got {val!r}.")
            return None
    else:
        if "@" in s.split("/", 1)[0]:
            fixes.append(f"FIX: `url` must be a web URL, not an email address ({val!r}).")
            return None
        scheme = "https"
        rest_full = s

    if "/" in rest_full:
        host_part, path_part = rest_full.split("/", 1)
        path_suffix = f"/{path_part}"
    elif "?" in rest_full:
        host_part, query_part = rest_full.split("?", 1)
        path_suffix = f"?{query_part}"
    else:
        host_part = rest_full
        path_suffix = ""

    host = host_part.lower().rstrip(".,;:")
    if not HOST_VALID_RE.match(host) or ".." in host or host.startswith((".", "-")) or host.endswith((".", "-")):
        fixes.append(f"FIX: Invalid host in `url` ({val!r}). Output a valid URL or null.")
        return None

    normalized = f"{scheme}://{host}{path_suffix}"
    if not URL_VALID_RE.match(normalized):
        fixes.append(f"FIX: Invalid normalized `url` ({normalized!r}).")
        return None
    return normalized


def _build_vcard(contact: dict[str, str | None]) -> str:
    name = contact["name"] or ""
    parts = name.split()
    if len(parts) >= 2:
        n_line = f"N:{parts[-1]};{' '.join(parts[:-1])};;;"
    else:
        n_line = f"N:{parts[0]};;;;"

    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{name}",
        n_line,
    ]
    if contact["company"] is not None:
        lines.append(f"ORG:{contact['company']}")
    if contact["role"] is not None:
        lines.append(f"TITLE:{contact['role']}")
    if contact["phone"] is not None:
        lines.append(f"TEL;TYPE=WORK,VOICE:{contact['phone']}")
    if contact["email"] is not None:
        lines.append(f"EMAIL;TYPE=INTERNET:{contact['email']}")
    if contact["url"] is not None:
        lines.append(f"URL:{contact['url']}")
    lines.append("END:VCARD")
    return "\n".join(lines)


def render_contact_json(raw_text: str, input_text: str = "") -> tuple[str | None, list[str]]:
    del input_text  # Intentionally unused here; check.py enforces input-groundedness.
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: name, role, company, email, phone, url."
        ]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    if "contact" in data and set(data.keys()) <= {"contact", "vcard"}:
        contact_raw = data["contact"]
        if not isinstance(contact_raw, dict):
            return None, ["FIX: `contact` must be a JSON object with keys: name, role, company, email, phone, url."]
    else:
        contact_raw = data

    missing = sorted(REQUIRED_KEYS - set(contact_raw.keys()))
    extra = sorted(set(contact_raw.keys()) - REQUIRED_KEYS)
    if missing or extra:
        msgs: list[str] = []
        if missing:
            msgs.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
        if extra:
            msgs.append(f"FIX: Remove unexpected JSON keys: {', '.join(extra)}.")
        return None, msgs

    fixes: list[str] = []
    name = _normalize_name(contact_raw["name"], fixes)
    company = _normalize_company(contact_raw["company"], fixes)
    role = _normalize_role(contact_raw["role"], company, fixes)
    if company is None and role is not None:
        if ORG_ONLY_SUFFIX_RE.search(role) and not ROLE_TITLE_WORD_RE.search(role):
            company = role
            role = None
    email = _normalize_email(contact_raw["email"], fixes)
    phone = _normalize_phone(contact_raw["phone"], fixes)
    url = _normalize_url(contact_raw["url"], fixes)

    if fixes or name is None:
        return None, fixes

    contact: dict[str, str | None] = {
        "name": name,
        "role": role,
        "company": company,
        "email": email,
        "phone": phone,
        "url": url,
    }
    out = {
        "contact": contact,
        "vcard": _build_vcard(contact),
    }
    return json.dumps(out, ensure_ascii=False, indent=2), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    input_text = ""
    if args.case:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        input_text = str(case.get("input", ""))

    rendered, fixes = render_contact_json(raw, input_text=input_text)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
