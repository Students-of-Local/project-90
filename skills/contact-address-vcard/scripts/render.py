#!/usr/bin/env python3
"""Deterministic renderer for contact-address-vcard.

The student copies one raw contact card (12 flat strings). This script does every
mechanical step: E.164 phone, ISO country code, state or province code, postal
format, email case, website host, the unit/street split, and the vCard 3.0 lines.
It reads only the reply file, never a case or an expected answer.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "full_name",
    "role",
    "company",
    "email",
    "phone_raw",
    "street",
    "unit",
    "city",
    "state_region",
    "postal_code",
    "country_code",
    "website",
)

COUNTRY_ALIASES = {
    "united states": "US",
    "united states of america": "US",
    "usa": "US",
    "us": "US",
    "america": "US",
    "canada": "CA",
    "ca": "CA",
    "united kingdom": "GB",
    "great britain": "GB",
    "britain": "GB",
    "uk": "GB",
    "gb": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "germany": "DE",
    "deutschland": "DE",
    "de": "DE",
    "france": "FR",
    "fr": "FR",
    "australia": "AU",
    "au": "AU",
    "netherlands": "NL",
    "the netherlands": "NL",
    "holland": "NL",
    "nl": "NL",
    "ireland": "IE",
    "eire": "IE",
    "ie": "IE",
    "spain": "ES",
    "espana": "ES",
    "es": "ES",
    "italy": "IT",
    "italia": "IT",
    "it": "IT",
    "switzerland": "CH",
    "schweiz": "CH",
    "suisse": "CH",
    "ch": "CH",
    "japan": "JP",
    "jp": "JP",
    "singapore": "SG",
    "sg": "SG",
    "sweden": "SE",
    "se": "SE",
}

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

# Countries whose national numbers carry a trunk 0 that E.164 drops.
TRUNK_ZERO = {"GB", "DE", "FR", "AU", "NL", "IE", "ES", "CH", "JP", "SE"}

US_STATES = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "calif": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "washington dc": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "mass": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "ore": "OR",
    "pennsylvania": "PA",
    "penn": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}

CA_PROVINCES = {
    "alberta": "AB",
    "british columbia": "BC",
    "manitoba": "MB",
    "new brunswick": "NB",
    "newfoundland and labrador": "NL",
    "nova scotia": "NS",
    "ontario": "ON",
    "prince edward island": "PE",
    "quebec": "QC",
    "saskatchewan": "SK",
    "northwest territories": "NT",
    "nunavut": "NU",
    "yukon": "YT",
}

AU_STATES = {
    "new south wales": "NSW",
    "victoria": "VIC",
    "queensland": "QLD",
    "western australia": "WA",
    "south australia": "SA",
    "tasmania": "TAS",
    "australian capital territory": "ACT",
    "northern territory": "NT",
}

REGION_TABLES = {"US": US_STATES, "CA": CA_PROVINCES, "AU": AU_STATES}

UNIT_LABELS = {
    "apt": "Apt",
    "apartment": "Apt",
    "appt": "Apt",
    "suite": "Suite",
    "ste": "Suite",
    "unit": "Unit",
    "flat": "Flat",
    "floor": "Floor",
    "level": "Floor",
    "fl": "Floor",
    "rm": "Room",
    "room": "Room",
    "bldg": "Building",
    "building": "Building",
    "dept": "Dept",
    "lot": "Lot",
}

UNIT_LABEL_WORDS = "|".join(sorted(UNIT_LABELS, key=len, reverse=True))
UNIT_FIND_RE = re.compile(
    r"(?i)(?:^|,\s*|\s+)(?:"
    + UNIT_LABEL_WORDS
    + r")\b\.?\s*(?:no\.?|number|:)?\s*#?\s*[A-Za-z0-9][A-Za-z0-9\-]*"
)
UNIT_HEAD_RE = re.compile(
    r"(?i)^(" + UNIT_LABEL_WORDS + r")\b\.?\s*(?:no\.?|number|:)?\s*#?\s*(.+)$"
)
HONORIFIC_RE = re.compile(r"(?i)^(mr|mrs|ms|miss|dr|prof|professor|sir|madam|mx)\.?\s+")
CREDENTIAL_RE = re.compile(r"(?i),?\s+(ph\.?\s?d|m\.?\s?d|mba|cpa|p\.?\s?e|esq)\.?$")
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$"
)
POSTAL_DIGITS_RE = re.compile(r"[^A-Z0-9]")
TRAILING_PUNCT = " \t\r\n,;"


class Fix(Exception):
    """A student reply this renderer cannot turn into a valid card."""


def _clean(value: Any, key: str) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        raise Fix("'%s' must be text copied from the record." % key)
    if isinstance(value, (int, float)):
        value = str(value)
    if not isinstance(value, str):
        raise Fix("'%s' must be text copied from the record." % key)
    text = re.sub(r"\s+", " ", value).strip()
    text = text.strip("\"'")
    return text.strip(TRAILING_PUNCT)


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _name(raw: Any) -> str:
    text = _clean(raw, "full_name")
    if not text:
        raise Fix("'full_name' is empty; copy the person's name as printed.")
    text = HONORIFIC_RE.sub("", text)
    text = CREDENTIAL_RE.sub("", text)
    text = _clean(text, "full_name")
    if not text:
        raise Fix("'full_name' holds only a title; copy the person's name as printed.")
    return text


def _role(raw: Any) -> str | None:
    text = _clean(raw, "role")
    return text or None


def _company(raw: Any) -> str:
    text = _clean(raw, "company")
    if not text:
        raise Fix("'company' is empty; copy the organization name as printed.")
    return text


def _email(raw: Any) -> str | None:
    text = _clean(raw, "email")
    if not text:
        return None
    text = re.sub(r"(?i)\[\s*at\s*\]|\(\s*at\s*\)", "@", text)
    text = re.sub(r"(?i)\[\s*dot\s*\]|\(\s*dot\s*\)", ".", text)
    text = re.sub(r"\s+", "", text)
    if text.lower().startswith("mailto:"):
        text = text[7:]
    text = text.strip(".,;<>[]()").lower()
    if not EMAIL_RE.match(text):
        raise Fix(
            "'email' must be one plain address; copy it as printed with @ and the domain."
        )
    return text


def _phone(raw: Any, country: str) -> str | None:
    text = _clean(raw, "phone_raw")
    if not text:
        return None
    text = re.split(r"(?i)\s*(?:x|ext\.?|extension)\s*\d+\s*$", text)[0]
    has_plus = text.lstrip("(").startswith("+")
    digits = re.sub(r"\D", "", text)
    if not digits:
        raise Fix("'phone_raw' has no digits; copy the printed phone number.")
    code = CALLING_CODES[country]
    if digits.startswith("00"):
        digits = digits[2:]
        has_plus = True
    if has_plus:
        if not digits.startswith(code):
            digits = digits.lstrip("0")
            digits = code + digits
        elif country in TRUNK_ZERO and digits.startswith(code + "0"):
            digits = code + digits[len(code) + 1 :]
    elif country in {"US", "CA"}:
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        digits = code + digits
    else:
        digits = digits.lstrip("0") if country in TRUNK_ZERO else digits
        digits = code + digits
    if not 8 <= len(digits) <= 15:
        raise Fix(
            "'phone_raw' does not give a full phone number; copy every digit printed."
        )
    return "+" + digits


def _unit(raw: Any) -> str | None:
    text = _clean(raw, "unit")
    if not text:
        return None
    if text.startswith("#"):
        return "#" + re.sub(r"\s+", "", text[1:]).strip("-")
    text = text.replace("#", " ")
    head = UNIT_HEAD_RE.match(text)
    if head is not None:
        label = UNIT_LABELS[head.group(1).lower()]
        return label + " " + _clean(head.group(2), "unit")
    return text


def _street_and_unit(raw_street: Any, raw_unit: Any) -> tuple[str, str | None]:
    street = _clean(raw_street, "street")
    if not street:
        raise Fix("'street' is empty; copy the street line with its number.")
    unit = _unit(raw_unit)
    if unit is not None:
        tail = re.search(r"(?i),?\s*" + re.escape(unit) + r"\s*$", street)
        if tail is not None and tail.start() > 0:
            street = _clean(street[: tail.start()], "street")
        return street, unit
    found = UNIT_FIND_RE.search(street)
    if found is not None:
        unit = _unit(found.group(0))
        before = _clean(street[: found.start()], "street")
        after = _clean(street[found.end() :], "street")
        if before and not after:
            street = before
        elif after and not before:
            street = after
        elif before and after:
            street = before
        if not street:
            raise Fix(
                "'street' is empty after the unit; put the street line in 'street'."
            )
    return street, unit


def _region(raw: Any, country: str) -> str:
    text = _clean(raw, "state_region")
    if not text:
        raise Fix("'state_region' is empty; copy the state, province, or region.")
    table = REGION_TABLES.get(country)
    if table is None:
        return text
    key = re.sub(r"[.\s]+", " ", text.lower()).strip()
    if key in table:
        return table[key]
    compact = key.replace(" ", "")
    if compact in table:
        return table[compact]
    upper = text.upper().replace(" ", "")
    if upper in table.values():
        return upper
    raise Fix(
        "'state_region' is not a %s state or province name or code; copy it as printed."
        % country
    )


def _postal(raw: Any, country: str) -> str:
    text = _clean(raw, "postal_code")
    if not text:
        raise Fix("'postal_code' is empty; copy the postal code.")
    key = POSTAL_DIGITS_RE.sub("", text.upper())
    if country == "US":
        if re.fullmatch(r"\d{5}", key):
            return key
        if re.fullmatch(r"\d{9}", key):
            return key[:5] + "-" + key[5:]
    elif country == "CA":
        if re.fullmatch(r"[A-Z]\d[A-Z]\d[A-Z]\d", key):
            return key[:3] + " " + key[3:]
    elif country == "GB":
        if 5 <= len(key) <= 7 and re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}", key):
            return key[:-3] + " " + key[-3:]
    elif country == "NL":
        if re.fullmatch(r"\d{4}[A-Z]{2}", key):
            return key[:4] + " " + key[4:]
    elif country == "IE":
        if re.fullmatch(r"[A-Z]\d{2}[A-Z\d]{4}", key):
            return key[:3] + " " + key[3:]
    elif country == "JP":
        if re.fullmatch(r"\d{7}", key):
            return key[:3] + "-" + key[3:]
    elif country == "SE":
        if re.fullmatch(r"\d{5}", key):
            return key[:3] + " " + key[3:]
    elif country in {"AU", "CH", "AT", "BE", "MX", "ZA"}:
        if re.fullmatch(r"\d{4}", key):
            return key
    elif country in {"DE", "FR", "ES", "IT", "IN"}:
        if re.fullmatch(r"\d{5}", key):
            return key
    elif country == "SG":
        if re.fullmatch(r"\d{6}", key):
            return key
    raise Fix(
        "'postal_code' is not a %s postal code; copy every printed character." % country
    )


def _country(raw: Any) -> str:
    text = _clean(raw, "country_code")
    if not text:
        raise Fix("'country_code' is empty; copy the country printed in the record.")
    key = re.sub(r"[.\s]+", " ", text.lower()).strip()
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    upper = text.upper()
    if re.fullmatch(r"[A-Z]{2}", upper) and upper in CALLING_CODES:
        return upper
    raise Fix(
        "'country_code' is not a country this card knows; copy the country as printed."
    )


def _website(raw: Any) -> str | None:
    text = _clean(raw, "website")
    if not text:
        return None
    text = text.lower()
    text = re.sub(r"^[a-z]+://", "", text)
    text = text.split("/")[0]
    if text.startswith("www."):
        text = text[4:]
    text = text.strip(".,;")
    if not re.fullmatch(r"[a-z0-9][a-z0-9\-]*(\.[a-z0-9\-]+)*\.[a-z]{2,}", text):
        raise Fix("'website' must be one site address; copy the domain as printed.")
    return "https://" + text


def _repair_address(
    street: str, unit: str | None, city: str, region: str, postal: str, country: str
) -> tuple[str, str | None, str, str, str]:
    """Split one-line packings such as "815 W Fulton Market, Chicago, Illinois 60607"."""
    if not postal and re.search(r"\d", city):
        tail = re.search(r"(?i),?\s+([A-Z]{2})\s+(\d{5}(?:-\d{4})?)$", city)
        if tail is not None and country == "US":
            region = region or tail.group(1)
            postal = tail.group(2)
            city = _clean(city[: tail.start()], "city")
    if not postal and region:
        tail = re.search(r"\d{4,6}(?:-\d{3,4})?$", region)
        if tail is not None:
            postal = region[tail.start() :]
            region = _clean(region[: tail.start()], "state_region")
    for suffix in (
        ", %s, %s %s" % (city, region, postal),
        ", %s %s %s" % (city, region, postal),
        ", %s %s" % (region, postal),
        " %s %s" % (region, postal),
        ", %s" % city,
    ):
        suffix = suffix.replace("  ", " ").strip()
        if len(suffix) > 2 and street.lower().endswith(suffix.lower()):
            street = street[: len(street) - len(suffix)].strip().strip(",")
            break
    return street, unit, city, region, postal


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")


def _vcard(contact: dict[str, Any], address: dict[str, Any]) -> list[str]:
    name = contact["full_name"]
    words = name.split()
    given = " ".join(words[:-1]) if len(words) > 1 else ""
    family = words[-1]
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        "N:%s;%s;;;" % (_escape(family), _escape(given)),
        "FN:%s" % _escape(name),
        "ORG:%s" % _escape(contact["company"]),
    ]
    if contact["role"]:
        lines.append("TITLE:%s" % _escape(contact["role"]))
    if contact["email"]:
        lines.append("EMAIL;TYPE=WORK:%s" % contact["email"])
    if contact["phone_e164"]:
        lines.append("TEL;TYPE=WORK,VOICE:%s" % contact["phone_e164"])
    lines.append(
        "ADR;TYPE=WORK:;%s;%s;%s;%s;%s;%s"
        % (
            _escape(address["unit"] or ""),
            _escape(address["street"]),
            _escape(address["city"]),
            _escape(address["state_region"]),
            _escape(address["postal_code"]),
            address["country_code"],
        )
    )
    if contact["website"]:
        lines.append("URL:%s" % contact["website"])
    lines.append("END:VCARD")
    return lines


def compute(reply: Any) -> dict[str, Any]:
    if not isinstance(reply, dict):
        raise Fix("the reply must be one JSON object with the 12 card keys.")
    missing = [key for key in CARD_KEYS if key not in reply]
    extra = [key for key in reply if key not in CARD_KEYS]
    if missing:
        raise Fix("missing card keys: %s. Use all 12 keys." % ", ".join(missing))
    if extra:
        raise Fix(
            "remove extra card keys: %s. Use only the 12 keys." % ", ".join(extra)
        )

    name = _name(reply["full_name"])
    role = _role(reply["role"])
    company = _company(reply["company"])
    email = _email(reply["email"])
    country = _country(reply["country_code"])
    phone = _phone(reply["phone_raw"], country)
    street, unit = _street_and_unit(reply["street"], reply["unit"])
    city = _clean(reply["city"], "city")
    if not city:
        raise Fix("'city' is empty; copy the city or town.")
    region = _clean(reply["state_region"], "state_region")
    postal = _clean(reply["postal_code"], "postal_code")
    street, unit, city, region, postal = _repair_address(
        street, unit, city, region, postal, country
    )
    region = _region(region, country)
    postal = _postal(postal, country)
    website = _website(reply["website"])

    contact = {
        "full_name": name,
        "role": role,
        "company": company,
        "email": email,
        "phone_e164": phone,
        "website": website,
    }
    address = {
        "street": street,
        "unit": unit,
        "city": city,
        "state_region": region,
        "postal_code": postal,
        "country_code": country,
    }
    return {"contact": contact, "address": address, "vcard": _vcard(contact, address)}


def parse_reply(text: str) -> Any:
    raw = (text or "").strip()
    if not raw:
        raise Fix("the reply is empty; output one JSON object with the 12 card keys.")
    if raw.startswith("`") or "```" in raw:
        raise Fix("remove the code fence; output only the JSON object.")
    try:
        return json.loads(raw)
    except ValueError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise Fix(
                "the reply is not valid JSON; output one JSON object and no other words."
            )
        try:
            return json.loads(raw[start : end + 1])
        except ValueError:
            raise Fix(
                "the reply is not valid JSON; output one JSON object and no other words."
            )


def main() -> int:
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--input", required=True)
        args = parser.parse_args()
        text = Path(args.input).read_text(encoding="utf-8")
        card = compute(parse_reply(text))
        print(json.dumps(card, ensure_ascii=False))
        return 0
    except Fix as exc:
        print("FIX: " + str(exc))
        return 1
    except SystemExit:
        print("FIX: run with --input <file>.")
        return 1
    except Exception as exc:  # noqa: BLE001 - every failure becomes one FIX line
        print(
            "FIX: could not process the reply (%s); output one JSON object with the 12 card keys."
            % type(exc).__name__
        )
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:  # noqa: BLE001
        print("FIX: unexpected error; output one JSON object with the 12 card keys.")
        code = 1
    sys.exit(0 if code == 0 else 1)
