#!/usr/bin/env python3
"""Deterministic two-layer checker for the contact-address-vcard Project 90 skill.

Layer 1 (`runtime`) reads only the case input and the candidate output: one raw JSON
object with exactly `contact`, `address`, and `vcard`. It enforces the key sets, the
nullable fields, the E.164 phone, the ISO country code, the regional postal format,
the vCard 3.0 line set, and grounds every copied value in the case input.
Layer 2 (`grade`) runs Layer 1, then compares every contact field, every address
field, and every vCard line against the hidden expected record, exactly.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

CONTACT_KEYS = ("full_name", "role", "company", "email", "phone_e164", "website")
ADDRESS_KEYS = (
    "street",
    "unit",
    "city",
    "state_region",
    "postal_code",
    "country_code",
)
REQUIRED_CONTACT = ("full_name", "company")
REQUIRED_ADDRESS = ("street", "city", "state_region", "postal_code", "country_code")

CALLING_CODES = {
    "US": "1",
    "CA": "1",
    "GB": "44",
    "DE": "49",
    "FR": "33",
    "AU": "61",
    "NL": "31",
    "IE": "353",
    "ES": "34",
    "IT": "39",
    "CH": "41",
    "JP": "81",
    "SG": "65",
    "SE": "46",
}

US_STATE_CODES = {
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "DC",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
}
CA_PROVINCE_CODES = {
    "AB",
    "BC",
    "MB",
    "NB",
    "NL",
    "NS",
    "ON",
    "PE",
    "QC",
    "SK",
    "NT",
    "NU",
    "YT",
}
AU_STATE_CODES = {"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")
WEBSITE_RE = re.compile(r"^https://[a-z0-9][a-z0-9\-]*(\.[a-z0-9\-]+)*\.[a-z]{2,}$")
POSTAL_KEY_RE = re.compile(r"[^A-Z0-9]")
GENERIC_MAILBOXES = {
    "info",
    "support",
    "sales",
    "admin",
    "billing",
    "hello",
    "contact",
    "office",
    "accounts",
    "purchasing",
    "orders",
    "service",
    "team",
    "mail",
    "help",
    "enquiries",
    "inquiries",
}


def _fail(message: str) -> str:
    return "FIX: " + message


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")


def _parse_output(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = (output or "").strip()
    if not raw:
        return None, [
            _fail(
                "Output is empty. Output one JSON object with contact, address, and vcard."
            )
        ]
    if "```" in raw:
        return None, [
            _fail(
                "Remove the code fence. Output only the JSON object starting with { and ending with }."
            )
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            _fail("Output must be one JSON object with no words before or after it.")
        ]
    try:
        data = json.loads(raw)
    except ValueError as exc:
        return None, [_fail("Output is not valid JSON (%s)." % exc)]
    if not isinstance(data, dict):
        return None, [_fail("Top-level JSON value must be an object.")]
    return data, []


def _check_text(
    value: Any, path: str, fixes: list[str], *, optional: bool = False
) -> None:
    if value is None:
        if not optional:
            fixes.append(_fail("%s is null; copy the value from the record." % path))
        return
    if not isinstance(value, str):
        fixes.append(_fail("%s must be text." % path))
        return
    if not value.strip():
        fixes.append(_fail("%s is empty; copy the value from the record." % path))


def _postal_ok(value: str, country: str) -> bool:
    key = POSTAL_KEY_RE.sub("", value.upper())
    if country == "US":
        return bool(re.fullmatch(r"\d{5}|\d{9}", key))
    if country == "CA":
        return bool(re.fullmatch(r"[A-Z]\d[A-Z]\d[A-Z]\d", key))
    if country == "GB":
        return 5 <= len(key) <= 7 and bool(
            re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}", key)
        )
    if country == "NL":
        return bool(re.fullmatch(r"\d{4}[A-Z]{2}", key))
    if country == "IE":
        return bool(re.fullmatch(r"[A-Z]\d{2}[A-Z\d]{4}", key))
    if country == "JP":
        return bool(re.fullmatch(r"\d{7}", key))
    if country == "SE":
        return bool(re.fullmatch(r"\d{5}", key))
    if country in {"AU", "CH", "AT", "BE", "MX", "ZA"}:
        return bool(re.fullmatch(r"\d{4}", key))
    if country in {"DE", "FR", "ES", "IT", "IN"}:
        return bool(re.fullmatch(r"\d{5}", key))
    if country == "SG":
        return bool(re.fullmatch(r"\d{6}", key))
    return False


def _vcard_fixes(
    vcard: Any, contact: dict[str, Any], address: dict[str, Any]
) -> list[str]:
    fixes: list[str] = []
    if (
        not isinstance(vcard, list)
        or not vcard
        or not all(isinstance(x, str) for x in vcard)
    ):
        return [_fail("vcard must be a non-empty list of lines.")]
    if vcard[0] != "BEGIN:VCARD":
        fixes.append(_fail("vcard must start with BEGIN:VCARD."))
    if vcard[-1] != "END:VCARD":
        fixes.append(_fail("vcard must end with END:VCARD."))
    if vcard.count("VERSION:3.0") != 1:
        fixes.append(
            _fail(
                "vcard must hold exactly one VERSION:3.0 line, right after BEGIN:VCARD."
            )
        )
    if any(not line.strip() for line in vcard):
        fixes.append(_fail("vcard must not hold empty lines."))
    fn_lines = [line for line in vcard if line.startswith("FN:")]
    if len(fn_lines) != 1:
        fixes.append(_fail("vcard must hold exactly one FN line."))
    elif isinstance(contact.get("full_name"), str) and fn_lines[0] != "FN:" + _escape(
        contact["full_name"]
    ):
        fixes.append(_fail("the FN line must repeat contact.full_name."))
    if not any(line.startswith("N:") for line in vcard):
        fixes.append(_fail("vcard must hold one N line with family and given names."))
    org_lines = [line for line in vcard if line.startswith("ORG:")]
    if len(org_lines) != 1:
        fixes.append(_fail("vcard must hold exactly one ORG line."))
    adr_lines = [line for line in vcard if line.startswith("ADR")]
    if len(adr_lines) != 1:
        fixes.append(_fail("vcard must hold exactly one ADR line."))
    else:
        adr = adr_lines[0]
        if not adr.startswith("ADR;TYPE=WORK:;"):
            fixes.append(
                _fail("the ADR line must be ADR;TYPE=WORK:; with seven parts.")
            )
        tail = ";%s;%s" % (
            _escape(str(address.get("postal_code"))),
            address.get("country_code"),
        )
        if not adr.endswith(tail):
            fixes.append(
                _fail("the ADR line must end with the postal code and country code.")
            )
    tel_lines = [line for line in vcard if line.startswith("TEL")]
    email_lines = [line for line in vcard if line.startswith("EMAIL")]
    url_lines = [line for line in vcard if line.startswith("URL:")]
    phone = contact.get("phone_e164")
    email = contact.get("email")
    website = contact.get("website")
    if phone:
        if len(tel_lines) != 1 or not tel_lines[0].startswith(
            "TEL;TYPE=WORK,VOICE:" + str(phone)
        ):
            fixes.append(
                _fail(
                    "vcard needs one TEL;TYPE=WORK,VOICE line with contact.phone_e164."
                )
            )
    elif tel_lines:
        fixes.append(_fail("vcard has a TEL line but contact.phone_e164 is null."))
    if email:
        if len(email_lines) != 1 or not email_lines[0].startswith(
            "EMAIL;TYPE=WORK:" + str(email)
        ):
            fixes.append(
                _fail("vcard needs one EMAIL;TYPE=WORK line with contact.email.")
            )
    elif email_lines:
        fixes.append(_fail("vcard has an EMAIL line but contact.email is null."))
    if website:
        if len(url_lines) != 1 or url_lines[0] != "URL:" + str(website):
            fixes.append(_fail("vcard needs one URL line with contact.website."))
    elif url_lines:
        fixes.append(_fail("vcard has a URL line but contact.website is null."))
    return fixes


def _grounding_fixes(card: dict[str, Any], input_text: str) -> list[str]:
    fixes: list[str] = []
    if not input_text.strip():
        return fixes
    low = input_text.lower()
    fold = _fold(input_text)
    digits = re.sub(r"\D", "", input_text)
    contact = card["contact"]
    address = card["address"]

    for token in re.findall(r"[^\s]+", contact["full_name"]):
        if len(_fold(token)) >= 3 and _fold(token) not in fold:
            fixes.append(
                _fail(
                    "contact.full_name must be copied from the record, word for word."
                )
            )
            break
    company_tokens = [
        t for t in re.findall(r"[^\s]+", contact["company"]) if len(_fold(t)) >= 4
    ]
    if company_tokens and not all(_fold(t) in fold for t in company_tokens):
        fixes.append(
            _fail("contact.company must be copied from the record, word for word.")
        )
    if _fold(address["street"]) not in fold:
        fixes.append(
            _fail("address.street must be copied from the record, word for word.")
        )
    if _fold(address["city"]) not in fold:
        fixes.append(
            _fail("address.city must be copied from the record, word for word.")
        )
    if _fold(address["postal_code"]) not in fold:
        fixes.append(_fail("address.postal_code must be copied from the record."))
    email = contact["email"]
    if email:
        local = _fold(email.split("@")[0])
        if local and local not in fold:
            fixes.append(_fail("contact.email must be copied from the record."))
        if local in GENERIC_MAILBOXES:
            person = (
                _fold(contact["full_name"].split()[0])
                if contact["full_name"].split()
                else ""
            )
            for found in re.findall(
                r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", input_text
            ):
                if (
                    person
                    and _fold(found.split("@")[0]).startswith(person)
                    and found.lower() != email
                ):
                    fixes.append(
                        _fail(
                            "contact.email must be the named person's own address, not a shared or role mailbox."
                        )
                    )
                    break
    phone = contact["phone_e164"]
    if phone:
        code = CALLING_CODES.get(address["country_code"], "")
        national = phone.lstrip("+")
        if code and national.startswith(code):
            national = national[len(code) :]
        if national not in digits:
            fixes.append(
                _fail("contact.phone_e164 must use the digits printed in the record.")
            )
        elif re.search(r"(?im)^\s*(direct|did|mobile|cell|mob)\b", input_text):
            for line in input_text.splitlines():
                if national in re.sub(r"\D", "", line) and re.search(
                    r"(?i)\b(main office|switchboard|reception|toll free|fax)\b", line
                ):
                    fixes.append(
                        _fail(
                            "contact.phone_e164 must be the direct line, not the main office, switchboard, or fax line."
                        )
                    )
                    break
    street_fold = _fold(address["street"])
    for line in input_text.splitlines():
        if (
            street_fold
            and street_fold in _fold(line)
            and re.search(r"(?i)\b(ship from|return address|returns?|from:)\b", line)
        ):
            fixes.append(
                _fail(
                    "address.street must be the contact's own address, not a return or ship-from address."
                )
            )
            break
    website = contact["website"]
    if website:
        host = website[len("https://") :]
        if _fold(host) not in fold:
            fixes.append(
                _fail("contact.website must use the site printed in the record.")
            )
    return fixes


def check_runtime(input_text: Any, output: str) -> list[str]:
    data, fixes = _parse_output(output)
    if data is None:
        return fixes
    input_text = input_text if isinstance(input_text, str) else ""

    if set(data) != {"contact", "address", "vcard"}:
        fixes.append(
            _fail("the object must have exactly three keys: contact, address, vcard.")
        )
        return fixes
    contact, address = data["contact"], data["address"]
    if not isinstance(contact, dict) or not isinstance(address, dict):
        return fixes + [_fail("contact and address must each be a JSON object.")]

    if set(contact) != set(CONTACT_KEYS):
        return fixes + [
            _fail("contact must hold exactly: " + ", ".join(CONTACT_KEYS) + ".")
        ]
    if set(address) != set(ADDRESS_KEYS):
        return fixes + [
            _fail("address must hold exactly: " + ", ".join(ADDRESS_KEYS) + ".")
        ]

    for key in CONTACT_KEYS:
        _check_text(
            contact[key], "contact." + key, fixes, optional=key not in REQUIRED_CONTACT
        )
    for key in ADDRESS_KEYS:
        _check_text(
            address[key], "address." + key, fixes, optional=key not in REQUIRED_ADDRESS
        )

    country = address["country_code"]
    if not (isinstance(country, str) and re.fullmatch(r"[A-Z]{2}", country)):
        fixes.append(
            _fail("address.country_code must be a two-letter uppercase ISO code.")
        )
        country = ""
    elif country and country not in CALLING_CODES:
        fixes.append(_fail("address.country_code must be an ISO code this card knows."))

    email = contact["email"]
    if (
        isinstance(email, str)
        and email
        and (not EMAIL_RE.match(email) or email != email.lower())
    ):
        fixes.append(
            _fail("contact.email must be one lowercase plain address, name@domain.tld.")
        )

    phone = contact["phone_e164"]
    if isinstance(phone, str) and phone:
        if not PHONE_RE.match(phone):
            fixes.append(
                _fail(
                    "contact.phone_e164 must be E.164: a plus sign and 8 to 15 digits."
                )
            )
        elif country in CALLING_CODES and not phone.startswith(
            "+" + CALLING_CODES[country]
        ):
            fixes.append(
                _fail(
                    "contact.phone_e164 must start with the country calling code of address.country_code."
                )
            )

    website = contact["website"]
    if isinstance(website, str) and website and not WEBSITE_RE.match(website):
        fixes.append(
            _fail(
                "contact.website must be https:// plus a domain, lowercase, with no path."
            )
        )

    region = address["state_region"]
    postal = address["postal_code"]
    if (
        isinstance(postal, str)
        and postal
        and country
        and not _postal_ok(postal, country)
    ):
        fixes.append(
            _fail("address.postal_code is not a valid %s postal code." % country)
        )
    if (
        isinstance(region, str)
        and region
        and country == "US"
        and region not in US_STATE_CODES
    ):
        fixes.append(
            _fail("address.state_region must be the two-letter US state code.")
        )
    if (
        isinstance(region, str)
        and region
        and country == "CA"
        and region not in CA_PROVINCE_CODES
    ):
        fixes.append(
            _fail("address.state_region must be the two-letter Canadian province code.")
        )
    if (
        isinstance(region, str)
        and region
        and country == "AU"
        and region not in AU_STATE_CODES
    ):
        fixes.append(
            _fail("address.state_region must be the Australian state abbreviation.")
        )

    if contact.get("full_name") and address.get("street"):
        fixes.extend(_vcard_fixes(data["vcard"], contact, address))
        fixes.extend(_grounding_fixes(data, input_text))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input", ""), output)
    if errors:
        return errors
    data, _ = _parse_output(output)
    if data is None:
        return ["FAIL: Output is not a JSON object."]
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: The case expected value must be a JSON object."]

    exp_contact = expected.get("contact")
    exp_address = expected.get("address")
    exp_vcard = expected.get("vcard")
    if not isinstance(exp_contact, dict) or not isinstance(exp_address, dict):
        return ["FAIL: The case expected value needs contact and address objects."]

    for key in CONTACT_KEYS:
        want = exp_contact.get(key)
        got = data["contact"].get(key)
        if got != want:
            errors.append("FAIL: contact.%s is %r, expected %r." % (key, got, want))
    for key in ADDRESS_KEYS:
        want = exp_address.get(key)
        got = data["address"].get(key)
        if got != want:
            errors.append("FAIL: address.%s is %r, expected %r." % (key, got, want))

    if not isinstance(exp_vcard, list):
        errors.append("FAIL: The case expected value needs a vcard line list.")
    else:
        got_vcard = data["vcard"]
        if got_vcard != exp_vcard:
            limit = max(len(got_vcard), len(exp_vcard))
            for index in range(limit):
                got = got_vcard[index] if index < len(got_vcard) else None
                want = exp_vcard[index] if index < len(exp_vcard) else None
                if got != want:
                    errors.append(
                        "FAIL: vcard[%d] is %r, expected %r." % (index, got, want)
                    )
                    break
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
        check_runtime(case.get("input", ""), output)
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
    raise SystemExit(main())
