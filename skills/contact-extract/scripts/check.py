#!/usr/bin/env python3
"""Deterministic two-layer checker for the contact-extract Project 90 skill.

Layer 1 (`runtime`): checks ONLY case["input"] and candidate output (JSON schema,
normalized email/E.164 phone/URL formats, input-groundedness, non-Fax phone check,
and vCard 3.0 consistency).
Layer 2 (`grade`):   runs Layer 1 + exact ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

REQUIRED_TOP_KEYS = {"contact", "vcard"}
REQUIRED_CONTACT_KEYS = {"name", "role", "company", "email", "phone", "url"}

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
PHONE_RE = re.compile(r"^\+[1-9][0-9]{7,14}(?:;ext=[0-9]{1,6})?$")
URL_RE = re.compile(r"^https?://[a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?$")
PHONE_SPAN_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")
FAX_BEFORE_RE = re.compile(r"\b(?:fax|facsimile)\b|(?:^|[\s/|,;])f\s*[:.]\s*$", re.IGNORECASE)
VOICE_BEFORE_RE = re.compile(
    r"\b(?:tel(?:ephone)?|phone|ph|mobile|mob|cell|direct|dir|office|work|main|voice|call)\b|(?:^|[\s/|,;])[mtpdw]\s*[:.]\s*$",
    re.IGNORECASE,
)
TRAP_URL_TOKENS = (
    "unsubscribe",
    "optout",
    "opt-out",
    "privacy-policy",
    "/privacy",
    "zoom.us/j/",
    "teams.microsoft.com/l/meetup",
    "meet.google.com/",
    "webex.com/",
)
DOMAIN_ONLY_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,10}$", re.IGNORECASE)
SIG_URL_CANDIDATE_RE = re.compile(
    r"(?<![@a-z0-9.-])(?:https?://|www\.|linkedin\.com/in/|github\.com/)[a-z0-9.-]+\.[a-z]{2,}(?:/[^\s<>()\"',;]*)?",
    re.IGNORECASE,
)
FORWARD_DIVIDER_RE = re.compile(
    r"^(?:-{3,}\s*(?:Forwarded|Original)\s+(?:Email|Message).*|"
    r"Begin forwarded message:|"
    r">?\s*On\s+.+?\s+wrote:\s*)$",
    re.IGNORECASE | re.MULTILINE,
)
PRIMARY_EMAIL_SPAN_RE = re.compile(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)
HIGH_PHONE_LABEL_RE = re.compile(
    r"(?:\b(?:direct|dir|mobile|mob|cell)\b|(?:^|[\s/|,;])m\s*[:.])\s*[:.]?\s*$",
    re.IGNORECASE,
)
LOW_PHONE_LABEL_RE = re.compile(
    r"(?:\b(?:tel(?:ephone)?|office|work|main|switchboard)\b|(?:^|[\s/|,;])[tow]\s*[:.])\s*[:.]?\s*$",
    re.IGNORECASE,
)


def _split_primary_and_quoted(input_text: str) -> tuple[str, str]:
    m = FORWARD_DIVIDER_RE.search(input_text)
    if not m:
        return input_text, ""
    return input_text[: m.start()], input_text[m.start() :]


def _labeled_phone_priority_violation(primary_text: str, phone: str) -> bool:
    base_digits = phone.partition(";ext=")[0][1:]
    high_digits: set[str] = set()
    low_digits: set[str] = set()

    for line in primary_text.splitlines():
        prev_end = 0
        for m in PHONE_SPAN_RE.finditer(line):
            span_raw = m.group(0)
            span_adj = re.sub(r"^(\+\d{1,3})\s*\(0\)", r"\1", span_raw)
            d = re.sub(r"\D", "", span_adj)
            if len(d) == 10:
                norm_d = f"1{d}"
            else:
                norm_d = d
            seg_start = prev_end
            for sep in ("|", "\u2022", "\u00b7", ";", ","):
                pos = line.rfind(sep, prev_end, m.start())
                if pos != -1 and pos + 1 > seg_start:
                    seg_start = pos + 1
            seg = line[seg_start : m.start()]
            seg_clean = seg.rstrip("([ ")
            prev_end = m.end()
            if FAX_BEFORE_RE.search(seg_clean):
                continue
            if HIGH_PHONE_LABEL_RE.search(seg_clean):
                high_digits.add(norm_d)
            elif LOW_PHONE_LABEL_RE.search(seg_clean):
                low_digits.add(norm_d)

    if not high_digits or not low_digits:
        return False
    cand_norm = f"1{base_digits}" if len(base_digits) == 10 else base_digits
    return cand_norm in low_digits and cand_norm not in high_digits


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with keys `contact` and `vcard`."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```json / ```). Output ONLY the raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def _phone_digits_match(candidate_digits: str, base_digits: str) -> bool:
    if candidate_digits == base_digits:
        return True
    if base_digits.startswith("1") and len(base_digits) == 11 and candidate_digits == base_digits[1:]:
        return True
    return False


def _phone_present_in_input(input_text: str, phone: str) -> bool:
    base_phone, _, ext = phone.partition(";ext=")
    base_digits = base_phone[1:]
    found_base = False
    for line in input_text.splitlines():
        line_digits = re.sub(r"\D", "", line)
        line_digits_no_trunk = re.sub(r"\D", "", re.sub(r"(\+\d{1,3})\s*\(0\)", r"\1", line))
        for blob in (line_digits, line_digits_no_trunk):
            if base_digits in blob:
                found_base = True
                break
            if base_digits.startswith("1") and len(base_digits) == 11 and base_digits[1:] in blob:
                found_base = True
                break
        if found_base:
            break

    if not found_base:
        return False
    if ext:
        all_digits = re.sub(r"\D", "", input_text)
        if ext not in all_digits:
            return False
    return True


def _is_fax_only(input_text: str, phone: str) -> bool:
    base_phone = phone.partition(";ext=")[0]
    base_digits = base_phone[1:]
    occurrences: list[tuple[bool, bool]] = []

    for line in input_text.splitlines():
        prev_end = 0
        for m in PHONE_SPAN_RE.finditer(line):
            span_raw = m.group(0)
            span_adj = re.sub(r"^(\+\d{1,3})\s*\(0\)", r"\1", span_raw)
            d1 = re.sub(r"\D", "", span_raw)
            d2 = re.sub(r"\D", "", span_adj)
            if not (_phone_digits_match(d1, base_digits) or _phone_digits_match(d2, base_digits)):
                prev_end = m.end()
                continue

            seg_start = prev_end
            for sep in ("|", "\u2022", "\u00b7", ";", ","):
                pos = line.rfind(sep, prev_end, m.start())
                if pos != -1 and pos + 1 > seg_start:
                    seg_start = pos + 1
            seg = line[seg_start : m.start()]
            after_raw = line[m.end() : m.end() + 16]
            after = re.split(r"[|\u2022\u00b7;,]", after_raw, maxsplit=1)[0]

            has_fax = bool(FAX_BEFORE_RE.search(seg)) or bool(
                re.search(r"^\s*(?:\(|\[)?\s*(?:fax|facsimile)\b", after, re.IGNORECASE)
            )
            has_voice = bool(VOICE_BEFORE_RE.search(seg))
            occurrences.append((has_fax, has_voice))
            prev_end = m.end()

    return bool(occurrences) and all(has_fax and not has_voice for has_fax, has_voice in occurrences)


def _parse_vcard(vcard: str) -> tuple[dict[str, list[str]], list[str]]:
    fixes: list[str] = []
    lines = [ln.strip() for ln in vcard.strip().splitlines() if ln.strip()]
    if len(lines) < 4:
        return {}, ["FIX: `vcard` must be a multi-line vCard 3.0 string."]
    if lines[0] != "BEGIN:VCARD":
        fixes.append("FIX: `vcard` must start with `BEGIN:VCARD`.")
    if lines[-1] != "END:VCARD":
        fixes.append("FIX: `vcard` must end with `END:VCARD`.")
    if "VERSION:3.0" not in lines:
        fixes.append("FIX: `vcard` must contain `VERSION:3.0`.")

    props: dict[str, list[str]] = {}
    for ln in lines:
        if ln in {"BEGIN:VCARD", "END:VCARD"} or ":" not in ln:
            continue
        key_part, _, val = ln.partition(":")
        prop_name = key_part.split(";", 1)[0].strip().upper()
        props.setdefault(prop_name, []).append(val.strip())
    return props, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing_top = sorted(REQUIRED_TOP_KEYS - set(data.keys()))
    extra_top = sorted(set(data.keys()) - REQUIRED_TOP_KEYS)
    if missing_top:
        fixes.append(f"FIX: Missing required top-level JSON keys: {', '.join(missing_top)}.")
    if extra_top:
        fixes.append(f"FIX: Remove unexpected top-level JSON keys: {', '.join(extra_top)}.")
    if missing_top or extra_top:
        return fixes

    contact = data["contact"]
    if not isinstance(contact, dict):
        return ["FIX: `contact` must be a JSON object with keys: name, role, company, email, phone, url."]

    missing_c = sorted(REQUIRED_CONTACT_KEYS - set(contact.keys()))
    extra_c = sorted(set(contact.keys()) - REQUIRED_CONTACT_KEYS)
    if missing_c:
        fixes.append(f"FIX: Missing required `contact` keys: {', '.join(missing_c)}.")
    if extra_c:
        fixes.append(f"FIX: Remove unexpected `contact` keys: {', '.join(extra_c)}.")
    if missing_c or extra_c:
        return fixes

    folded_input = _fold(input_text).lower()
    primary_text, quoted_text = _split_primary_and_quoted(input_text)
    folded_primary = _fold(primary_text).lower()
    folded_quoted = _fold(quoted_text).lower()
    primary_has_sender = bool(
        re.search(r"^\s*From\s*:", primary_text, re.I | re.M) or PRIMARY_EMAIL_SPAN_RE.search(primary_text)
    )

    name = contact["name"]
    if not isinstance(name, str) or not name.strip():
        fixes.append("FIX: `contact.name` must be a non-empty string.")
    else:
        name_tokens = re.findall(r"[a-z]{2,}", _fold(name).lower())
        if not name_tokens:
            fixes.append(f"FIX: `contact.name` ({name!r}) must contain valid name letters.")
        else:
            missing_tokens = [tok for tok in name_tokens if tok not in folded_input]
            if missing_tokens:
                fixes.append(
                    f"FIX: `contact.name` ({name!r}) contains tokens not found in input ({', '.join(missing_tokens)}). Do not invent names."
                )
            elif quoted_text and primary_has_sender:
                in_primary = all(tok in folded_primary for tok in name_tokens)
                in_quoted = all(tok in folded_quoted for tok in name_tokens)
                if in_quoted and not in_primary:
                    fixes.append(
                        f"FIX: You extracted `contact.name` ({name!r}) from a forwarded/quoted message below the divider. "
                        "Extract ONLY the primary sender above the forwarded/Original/On-wrote divider."
                    )

    for opt_field in ("role", "company"):
        val = contact[opt_field]
        if val is not None:
            if not isinstance(val, str) or not val.strip():
                fixes.append(f"FIX: `contact.{opt_field}` must be a non-empty string or `null`.")
            else:
                if opt_field == "company":
                    v_low = val.strip().lower()
                    if "@" in v_low:
                        fixes.append(
                            f"FIX: Do not put an email address ({val!r}) in `contact.company`. Set `company` to `null` if no organization name is printed."
                        )
                    elif DOMAIN_ONLY_RE.match(v_low):
                        standalone_re = re.compile(rf"(?<![@a-z0-9.-]){re.escape(v_low)}(?=$|[^a-z0-9-])")
                        if not standalone_re.search(primary_text.lower()):
                            fixes.append(
                                f"FIX: Do not turn the email domain ({val!r}) into `contact.company`. Copy a printed organization name or set `company` to `null`."
                            )
                words = re.findall(r"[a-z0-9]{2,}", _fold(val).lower())
                if not words:
                    fixes.append(f"FIX: `contact.{opt_field}` ({val!r}) has no valid words; set to `null` if absent.")
                else:
                    missing_words = [w for w in words if w not in folded_input]
                    if missing_words:
                        fixes.append(
                            f"FIX: `contact.{opt_field}` ({val!r}) does not appear in the input text "
                            f"(missing: {', '.join(missing_words)}). Copy verbatim or use `null`."
                        )

    email = contact["email"]
    if email is not None:
        if not isinstance(email, str) or not EMAIL_RE.match(email) or ".." in email.split("@", 1)[1]:
            fixes.append(f"FIX: `contact.email` must be a valid lowercase email or `null`, got {email!r}.")
        elif email not in input_text.lower():
            fixes.append(
                f"FIX: `contact.email` ({email!r}) does not appear in the input text. Copy the sender email or use `null`."
            )
        elif quoted_text and primary_has_sender and email in quoted_text.lower() and email not in primary_text.lower():
            fixes.append(
                f"FIX: You extracted `contact.email` ({email!r}) from a forwarded/quoted message below the divider. "
                "Use the primary sender email above the divider."
            )

    phone = contact["phone"]
    if phone is not None:
        if not isinstance(phone, str) or not PHONE_RE.match(phone):
            fixes.append(
                f"FIX: `contact.phone` must be E.164 (`+<digits>`, optional `;ext=<digits>`) or `null`, got {phone!r}."
            )
        elif not _phone_present_in_input(input_text, phone):
            fixes.append(
                f"FIX: `contact.phone` ({phone!r}) digits do not appear in the input text. Do not invent a phone number."
            )
        elif _is_fax_only(input_text, phone):
            fixes.append(
                f"FIX: `contact.phone` ({phone!r}) is labeled ONLY as Fax in the input text. "
                "Pick a Direct/Mobile/Office number or set `phone` to `null`."
            )
        elif _labeled_phone_priority_violation(primary_text, phone):
            fixes.append(
                f"FIX: Phone priority is Direct/Cell/Mobile (M:) > Office/Work/Tel (T:). "
                f"{phone!r} is an Office/Tel number — pick the Direct/Mobile/Cell (M:) number instead."
            )

    url = contact["url"]
    if url is not None:
        if not isinstance(url, str) or not URL_RE.match(url):
            fixes.append(f"FIX: `contact.url` must be a valid http(s) URL or `null`, got {url!r}.")
        else:
            after_scheme = url.split("://", 1)[1]
            host = after_scheme.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].lower()
            rest = after_scheme[len(host) :]
            if ".." in host:
                fixes.append(f"FIX: `contact.url` has an invalid host ({url!r}).")
            else:
                host_re = re.compile(rf"(?<![@a-z0-9.-]){re.escape(host)}(?=$|[^a-z0-9-])")
                if not host_re.search(input_text.lower()):
                    fixes.append(
                        f"FIX: `contact.url` host ({host!r}) does not appear as a URL in the input text. Do not infer a URL from an email domain."
                    )
                elif rest not in ("", "/") and f"{host}{rest}".lower() not in input_text.lower():
                    fixes.append(
                        f"FIX: `contact.url` path ({url!r}) does not appear in the input text. Copy the printed URL or set `null`."
                    )
                elif any(tok in url.lower() for tok in TRAP_URL_TOKENS):
                    fixes.append(
                        f"FIX: `contact.url` ({url!r}) looks like an unsubscribe, privacy, or meeting-join link. Pick the sender/company URL or `null`."
                    )
    else:
        for m_u in SIG_URL_CANDIDATE_RE.finditer(primary_text):
            cand_u = m_u.group(0).rstrip(".,;:)>\"'")
            if not any(tok in cand_u.lower() for tok in TRAP_URL_TOKENS):
                fixes.append(
                    f"FIX: Signature contains a valid sender/profile URL ({cand_u!r}). Extract that URL instead of `null`."
                )
                break

    vcard = data["vcard"]
    if not isinstance(vcard, str) or not vcard.strip():
        fixes.append("FIX: `vcard` must be a non-empty vCard 3.0 string.")
        return fixes

    vc_props, vc_fixes = _parse_vcard(vcard)
    fixes.extend(vc_fixes)

    if isinstance(name, str) and name.strip():
        fn_vals = vc_props.get("FN", [])
        if name not in fn_vals:
            fixes.append(f"FIX: `vcard` must contain `FN:{name}` matching `contact.name`.")

    prop_map = (
        ("company", "ORG"),
        ("role", "TITLE"),
        ("phone", "TEL"),
        ("email", "EMAIL"),
        ("url", "URL"),
    )
    for field, prop in prop_map:
        cval = contact[field]
        pvals = [v for v in vc_props.get(prop, []) if v]
        if cval is not None:
            if cval not in pvals:
                fixes.append(f"FIX: `vcard` must include `{prop}` matching `contact.{field}` ({cval!r}).")
        elif pvals:
            fixes.append(f"FIX: `vcard` includes `{prop}` ({pvals[0]!r}), but `contact.{field}` is `null`.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    contact = data["contact"]
    vc_props, _ = _parse_vcard(data["vcard"])
    exp = case["expected"]

    for field in ("name", "role", "company", "email", "phone", "url"):
        if contact.get(field) != exp.get(field):
            errors.append(f"FAIL: contact.{field}={contact.get(field)!r} expected {exp.get(field)!r}")

    vc_expected_map = (
        ("name", "FN"),
        ("company", "ORG"),
        ("role", "TITLE"),
        ("phone", "TEL"),
        ("email", "EMAIL"),
        ("url", "URL"),
    )
    for field, prop in vc_expected_map:
        exp_val = exp.get(field)
        got_vals = [v for v in vc_props.get(prop, []) if v]
        if exp_val is not None:
            if exp_val not in got_vals:
                errors.append(f"FAIL: vcard {prop}={got_vals!r} expected {exp_val!r}")
        elif got_vals:
            errors.append(f"FAIL: vcard unexpectedly includes {prop}={got_vals!r} when expected {field} is null")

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
