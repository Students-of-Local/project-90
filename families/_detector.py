#!/usr/bin/env python3
"""Deterministic required-input detector for Project 90 standards-verified families.

Runs FIRST in every production pipeline (execution.steps[0], kind='code', replaces_model=true):
if any required_input is objectively absent in either structured JSON or messy free-text input,
returns the v2 send-back JSON object BEFORE any model is invoked.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected  # noqa: E402

# Complete descriptions for all 98 unique required_inputs field paths across all 50 families
FIELD_DESCRIPTIONS: dict[str, str] = {
    "after": "Target/post-change JSON document for RFC 6902 diff or RFC 7396 merge patch.",
    "amount_text": "Monetary amount text or numeric value to convert to ISO 4217 minor units.",
    "barcode": "GTIN-8/12/13/14 barcode digit string to validate.",
    "barcode_type": "Expected GS1 GTIN format ('GTIN-8', 'GTIN-12', 'GTIN-13', 'GTIN-14', or 'auto').",
    "base_uri": "RFC 3986 base URI for relative reference resolution.",
    "before": "Base/pre-change JSON document for RFC 6902 diff or RFC 7396 merge patch.",
    "calendar_date": "Calendar date or ISO week-date string to convert.",
    "canonical_form": "Requested RFC 5646 canonical form mode ('canonical' or 'extlang').",
    "canonical_style": "Target MAC/EUI-48 notation ('colon_lower', 'hyphen_upper', or 'cisco_dot').",
    "card_text": "Synthetic primary account number (PAN) string to Luhn-check and mask.",
    "cidr": "IPv4 or IPv6 CIDR network notation (address/prefixlen).",
    "citation_text": "Bibliographic citation text or Crossref metadata snippet.",
    "code_text": "ICD-10-CM code string in loose or canonical form.",
    "columns": "Ordered column header names for RFC 4180 CSV output.",
    "color_text": "CSS Color Level 4 color string (hex, rgb(), hsl(), or named color).",
    "coord_text": "Geographic coordinate string (DMS, DM, or ISO 6709) to convert to decimal degrees.",
    "count": "Number of recurrence occurrences to expand.",
    "counterparty_text": "Counterparty record text containing a 20-character ISO 17442 LEI.",
    "country": "ISO 3166-1 alpha-2 default region code for parsing national phone numbers.",
    "country_text": "Country name, alias, or ISO 3166-1 code string.",
    "currency_hint": "Currency code, symbol, or currency name identifying the ISO 4217 currency.",
    "date_order": "Explicit numeric date order convention ('DMY', 'MDY', or 'YMD').",
    "date_text": "Date text to parse and normalize to ISO 8601 YYYY-MM-DD.",
    "deobfuscate": "Boolean flag indicating whether obfuscated email forms (e.g. '[at]') should be deobfuscated.",
    "domain": "Internationalized domain name (Unicode or Punycode) to convert to IDNA2008 ASCII.",
    "dtstart": "Start timestamp (RFC 3339 / ISO 8601) for iCalendar RRULE expansion.",
    "duration_text": "Duration expression (ISO 8601 or natural language) to canonicalize.",
    "dv_basis": "21 CFR 101.9(d)(7)(ii) %DV calculation basis ('unrounded_actual').",
    "entry_type": "Target BibTeX entry type (e.g. 'article', 'inproceedings', 'book').",
    "format": "Document MRZ format ('TD1' or 'TD3').",
    "format_mode": "IBAN output formatting mode ('electronic' or 'print').",
    "format_profile": "IPv6 formatting profile ('rfc5952_canonical').",
    "hts_text": "Loose 10-digit USITC Harmonized Tariff Schedule number.",
    "hyphenated_ndc10": "10-digit hyphenated FDA NDC string (4-4-2, 5-3-2, or 5-4-1).",
    "iana_zone": "IANA Time Zone Database identifier (e.g. 'America/New_York').",
    "iban_text": "IBAN string (possibly with spaces/hyphens/lowercase) to validate.",
    "input_kind": "Expected identifier type tag (e.g. 'ISIN', 'NPI').",
    "instance": "JSON instance document to validate against the JSON Schema.",
    "intake_note": "Clinical intake prose or CSV row containing synthetic patient demographics and vital sign.",
    "ip_version": "IP address family ('ipv4' or 'ipv6') for CIDR calculation.",
    "isbn_text": "ISBN-10 or ISBN-13 string to validate and convert.",
    "isin_text": "12-character ISO 6166 ISIN string to validate.",
    "issn_text": "8-character ISO 3297 ISSN string to validate.",
    "ipv6_text": "IPv6 address text to canonicalize per RFC 5952.",
    "jwt": "Compact JWS/JWT string (header.payload.signature) to decode.",
    "language_code": "ISO 639-2/B language code (eng, fre, ger, spa) for MARC 245 ind2 nonfiling rules.",
    "license_text": "SPDX license expression or prose license statement to normalize.",
    "local_datetime": "Local wall-clock date-time string to convert to UTC.",
    "local_timestamp": "Timestamp with offset to format as RFC 9110 IMF-fixdate.",
    "mac_text": "48-bit MAC/EUI-48 address string to normalize.",
    "mask_policy": "PAN masking policy identifier (e.g. 'pci_6_4').",
    "mrz_lines": "Machine Readable Zone lines (2x44 for TD3, 3x30 for TD1).",
    "normalization_level": "RFC 3986 normalization scope ('syntax_6_2_2').",
    "normalize_format": "Target ISSN formatting mode ('hyphenated').",
    "npi_text": "10-digit CMS National Provider Identifier string.",
    "number": "Phone number string to parse and format as E.164.",
    "nutrients_per_serving": "Unrounded per-serving lab/recipe nutrient amounts (11 core nutrients).",
    "open_invoices": "List of open customer invoices with due_date and open_balance_cents.",
    "openapi_version": "Target OpenAPI specification version ('3.1.0').",
    "order": "SemVer sort direction ('ascending' or 'descending').",
    "output_format": "Target NDC output format ('11_digit_no_hyphens' or '11_digit_hyphenated').",
    "output_mode": "Target ISBN conversion mode ('both' or 'isbn13').",
    "packing_group_basis": "Packing group disambiguator (e.g. 'PG II' or 'unique_table_entry').",
    "payment_cents": "Exact received payment amount in integer cents.",
    "place_clause": "Named delivery place or port clause required by Incoterms 2020.",
    "po_text": "Purchase-order prose specifying an Incoterms 2020 commercial term.",
    "population": "FDA DRV reference population group ('adults_and_children_4_plus').",
    "precision_dp": "Decimal-degree rounding precision in decimal places (e.g. 6).",
    "preserve_offset": "Boolean indicating whether to preserve original UTC offset during RFC 3339 repair.",
    "raw_timestamp": "Timestamp string to validate or repair to strict RFC 3339.",
    "recorded_at": "ISO 8601 UTC observation timestamp (effectiveDateTime).",
    "records": "Tabular row array to serialize per RFC 4180 CSV.",
    "reference": "RFC 3986 relative or absolute URI reference to resolve.",
    "region": "VIN regulatory region scope ('north_america_49cfr565').",
    "remittance_text": "Remittance advice email or ISO 20022 camt.054 XML snippet.",
    "route_spec": "Natural-language or structured HTTP route specification for OpenAPI 3.1 Path Item.",
    "rrule": "RFC 5545 RRULE specification string.",
    "run_time": "Schedule cadence or target execution time specification.",
    "schedule_text": "Schedule specification in English prose or POSIX crontab form.",
    "schema": "JSON Schema Draft 2020-12 schema object.",
    "shipping_paper_text": "Shipping paper / bill of lading text containing a UN/NA hazmat number.",
    "short_pay_reason": "Short-pay deduction reason code (or 'not_applicable' when not a short-pay).",
    "spdx_version": "SPDX License List version identifier ('3.29.0').",
    "standard": "Target ISO 3166-1 code standard/format ('alpha_2', 'alpha_3', or 'numeric').",
    "tag_text": "Raw BCP 47 language tag string to canonicalize.",
    "target_space": "Target CSS color output format ('hex', 'rgb', or 'hsl').",
    "text": "Raw text/email snippet containing email address(es) to extract.",
    "timestamp_format": "Target timestamp output representation for UUIDv1/v7 inspection.",
    "title_page_text": "Book title-page transcription or bibliographic sheet.",
    "unit_policy": "Canonical ISO 8601 duration unit normalization policy.",
    "url": "URI/URL string to normalize per RFC 3986 §6.2.2.",
    "utc_offset": "UTC offset associated with local_timestamp.",
    "uts46_mode": "UTS #46 / IDNA2008 processing mode ('non_transitional').",
    "uuid_text": "UUID string to inspect per RFC 9562.",
    "validation_mode": "LEI validation mode ('iso17442_mod97').",
    "verify_signature": "Boolean indicating JWT decode-only mode (false = decode without verifying signature).",
    "versions": "List of SemVer 2.0.0 version strings to sort by precedence.",
    "vin": "17-character North American VIN string (49 CFR §565.15).",
    "ticket_id": "Issue or ticket identifier (e.g. 'ENG-4821').",
    "issue_title": "Issue or ticket title to turn into a kebab-case git branch slug.",
    "branch_type": "Git branch prefix type ('feat', 'fix', 'chore', 'docs', 'refactor', 'test', 'hotfix').",
    "markdown": "Markdown document text containing ATX headings (# .. ######).",
    "max_depth": "Maximum heading depth (1-6) included in the generated Table of Contents.",
    "month": "Budget reporting month in YYYY-MM format.",
    "categories": "List of budget category objects with planned_cents and actual_cents.",
    "source_format": "Source configuration format ('json', 'yaml', or 'toml').",
    "target_format": "Target configuration format ('json', 'yaml', or 'toml').",
    "content": "Configuration document content to convert losslessly.",
    "receipt_note": "Group dinner or trip receipt note listing personal and shared items.",
    "tax_cents": "Exact receipt tax amount in integer cents.",
    "tip_cents": "Exact receipt tip amount in integer cents.",
}

# Domain-specific messy free-text regex detectors (used for prose-embedded fields without key=value labels)
DOMAIN_MESSY_REGEX: dict[str, str] = {
    "intake_note": r"(?:Pt:|CSV:|ROW\||Chart entry|Intake summary|Walk-in note|Clinic arrival|Nurse log)",
    "recorded_at": r"\b20\d{2}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})\b",
    "po_text": r"\b(?:EXW|FCA|CPT|CIP|DAP|DPU|DDP|FAS|FOB|CFR|CIF|Ex Works|Free Carrier|Carriage Paid To|Carriage and Insurance Paid To|Delivered at Place|Delivered Duty Paid|Free Alongside Ship|Free on Board|Cost and Freight|Cost, Insurance and Freight)\b",
    "place_clause": r"(?:Delivery point|Named location|Named point|handed over at|destination/port|handover scheduled at|delivery obligation)",
    "title_page_text": r"(?:Title:|Title page transcription|Colophon record)",
    "language_code": r"(?:language_code|lang)\s*[:=]\s*(?:eng|fre|ger|spa)\b",
    "remittance_text": r"(?:<Ntfctn>|Wire advice|Remittance|AP notice|Hello AR|Short-pay notice|Bank credit|Unreferenced ACH|Payment advice|Wire of \$|Paying\s+(?:INV|AR)-)",
    "shipping_paper_text": r"\b(?:UN|NA)\s*\d{4}\b",
    "packing_group_basis": r"(?:Basis:|Packing group basis:|packing_group_basis\s*[:=])\s*(?:PG\s*(?:III|II|I)|unique_table_entry)\b",
    "local_datetime": r"\b20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?\b",
    "iana_zone": r"\b(?:UTC|Etc/UTC|[A-Z][a-zA-Z]+/[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)?)\b",
    "date_order": r"\b(?:DMY|MDY|YMD)\b",
    "country": r"\b(?:region|office|country)\s+(?:is\s+)?([A-Z]{2})\b|\bcountry\s*[:=]\s*[A-Z]{2}\b",
    "number": r"(?:call|mobile|phone|tel|reach me at|number\s*[:=])\s*[:=]?\s*[\+\(\d][\d\s().\-x]{5,}",
    "nutrients_per_serving": r"(?:Energy|calories)\s*[:=]\s*\d",
    "population": r"(?:\badults_and_children_4_plus\b|Adults 4\+)",
    "dv_basis": r"\b(?:unrounded_actual|actual-unrounded)\b",
    "receipt_note": r"(?:ITEM\||SHARED\||Dinner note:|Group tab summary:)",
}


def _labeled_field_pattern(path: str) -> str:
    """Exact anchored key[:=]value detector for free-text tickets/emails/logs."""
    return rf"(?:^|[\n;|]\s*){re.escape(path)}\s*[:=]\s*\S+"


def build_v2_required_inputs(field_paths: list[str], *, messy: bool = False) -> list[dict[str, Any]]:
    """Build catalog-entry.v2.json compliant required_inputs detector objects for a family."""
    out: list[dict[str, Any]] = []
    for p in field_paths:
        desc = FIELD_DESCRIPTIONS.get(p, f"Required input field '{p}'.")
        if messy:
            pat = DOMAIN_MESSY_REGEX.get(p) or _labeled_field_pattern(p)
            det = {"kind": "regex", "spec": pat}
        else:
            det = {"kind": "jsonpath", "spec": f"$.{p}"}
        out.append({
            "path": p,
            "description": desc,
            "detector": det,
            "required": True,
        })
    return out


def eval_python_detector(spec: str | dict[str, Any], case_input: Any, path: str) -> bool:
    """Declarative built-in Python detector (zero eval/exec)."""
    text = (
        case_input.get("text", "")
        if isinstance(case_input, dict) and isinstance(case_input.get("text"), str)
        else (case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False))
    )
    pat = DOMAIN_MESSY_REGEX.get(path) or _labeled_field_pattern(path)
    return bool(re.search(pat, text, re.I | re.M))


def detect_missing_messy(case_input: dict[str, Any], field_paths: list[str]) -> list[str]:
    """Deterministically detect absent required fields inside a messy free-text input."""
    text = str(case_input.get("text") or "")
    if not text.strip():
        return list(field_paths)
    missing: list[str] = []
    for p in field_paths:
        pat = DOMAIN_MESSY_REGEX.get(p)
        if pat is not None:
            found = bool(re.search(pat, text, re.I | re.M)) or bool(re.search(_labeled_field_pattern(p), text, re.I | re.M))
        else:
            found = bool(re.search(_labeled_field_pattern(p), text, re.I | re.M))
        if not found:
            missing.append(p)
    return missing


def run_detector(family_id: str, case_input: Any, required_paths: list[str]) -> dict[str, Any] | None:
    """Detector-first gate: return v2 send-back dict if any required input is missing, else None."""
    from families._common import missing_required_inputs

    miss = missing_required_inputs(case_input, required_paths)
    if miss:
        return make_sendback_expected(miss)
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic required-inputs detector (runs before any model)")
    ap.add_argument("--family", required=True)
    ap.add_argument("--input", required=True, help="Path to JSON file containing case input (or full case with 'input')")
    args = ap.parse_args(argv)

    from scripts.p90_families import load_checker

    chk = load_checker(args.family)
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    case_input = raw["input"] if isinstance(raw, dict) and "input" in raw and "expected" in raw else raw
    sb = run_detector(args.family, case_input, list(chk.REQUIRED_INPUTS))
    if sb is not None:
        print(json.dumps(sb, ensure_ascii=False, sort_keys=True))
        return 2
    print(json.dumps({"status": "complete", "missing": []}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
