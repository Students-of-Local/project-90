"""Deterministic checker for marc21-bib-record (MARC 21 Format for Bibliographic Data, LoC).

Accepts standard MARC 21 mnemonic (.mrk) format and parses into pymarc.Record for validation.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import pymarc

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    has_code_fence,
    make_classify,
    parse_abstain,
    parse_sendback,
)

REQUIRED_INPUTS = ["title_page_text", "language_code"]

# LoC MARC 21 Appendix E — Initial Definite and Indefinite Articles (nonfiling character counts)
NONFILING_ARTICLES: dict[str, list[str]] = {
    "eng": ["The ", "An ", "A "],
    "fre": ["Les ", "Une ", "Le ", "La ", "Un ", "L'"],
    "ger": ["Eine ", "Der ", "Die ", "Das ", "Ein "],
    "spa": ["Las ", "Los ", "Una ", "El ", "La ", "Un "],
}

_MRK_LINE_RE = re.compile(r"^=(\d{3})  (.)(.)(.+)$")


def expected_nonfiling_ind2(title: str, lang: str) -> str:
    t = title.strip()
    for art in NONFILING_ARTICLES.get(lang.lower(), []):
        if t.lower().startswith(art.lower()):
            return str(len(art))
    return "0"


def parse_mrk_to_pymarc(output: str) -> tuple[pymarc.Record | None, list[str]]:
    """Parse MARC 21 mnemonic (.mrk) lines into a pymarc.Record and verify round-trip binary MARC encoding."""
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    if has_code_fence(output):
        return None, ["FIX: Do not wrap MARC 21 mnemonic (.mrk) output in markdown code fences."]

    lines = [ln.rstrip("\r") for ln in output.strip().splitlines() if ln.strip()]
    if not lines:
        return None, ["FIX: Output contains no MARC 21 lines."]

    rec = pymarc.Record(force_utf8=True)
    for idx, line in enumerate(lines, start=1):
        if line.startswith("=LDR  "):
            continue
        m = _MRK_LINE_RE.match(line)
        if not m:
            return None, [f"FIX: Line {idx} is not valid MARC 21 mnemonic (.mrk) syntax '=TAG  I1I2$a...': {line!r}."]
        tag, raw_i1, raw_i2, rest = m.groups()
        i1 = " " if raw_i1 == "\\" else raw_i1
        i2 = " " if raw_i2 == "\\" else raw_i2
        if not rest.startswith("$"):
            return None, [f"FIX: Line {idx} (tag {tag}) subfields must begin with '$<code>'."]
        parts = rest.split("$")[1:]
        subfields: list[pymarc.Subfield] = []
        for p in parts:
            if len(p) < 2:
                return None, [f"FIX: Line {idx} (tag {tag}) has empty or malformed subfield '${p}'."]
            subfields.append(pymarc.Subfield(p[0], p[1:]))
        rec.add_field(pymarc.Field(tag=tag, indicators=[i1, i2], subfields=subfields))

    # Prove valid MARC 21 ISO 2709 binary round-trip via pymarc
    try:
        raw_marc = rec.as_marc()
        parsed_back = pymarc.Record(data=raw_marc, force_utf8=True)
    except Exception as exc:
        return None, [f"FIX: pymarc ISO 2709 serialization/parse failed: {exc}."]
    return parsed_back, []


def _isbn13_ok(isbn: str) -> bool:
    if not re.fullmatch(r"\d{13}", isbn):
        return False
    tot = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(isbn[:12]))
    return str((10 - (tot % 10)) % 10) == isbn[12]


def _extract_fields(rec: pymarc.Record) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for tag in ("020", "100", "245", "250", "264", "300"):
        f = rec.get_fields(tag)
        if f:
            fld = f[0]
            subs = {sf.code: sf.value.strip() for sf in fld.subfields}
            out[tag] = {"ind1": fld.indicator1, "ind2": fld.indicator2, "subfields": subs}
    return out


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_abstain(output) is not None or parse_sendback(output) is not None:
        return []

    rec, errs = parse_mrk_to_pymarc(output)
    if errs or rec is None:
        return errs

    fixes: list[str] = []
    fields = _extract_fields(rec)

    for req_tag in ("020", "100", "245", "264", "300"):
        if req_tag not in fields:
            fixes.append(f"FIX: Missing required MARC 21 field {req_tag}.")
    if fixes:
        return fixes

    isbn = fields["020"]["subfields"].get("a", "")
    if not _isbn13_ok(isbn):
        fixes.append(f"FIX: Field 020$a must be a valid 13-digit ISBN without hyphens (got {isbn!r}).")

    if fields["100"]["ind1"] != "1" or fields["100"]["ind2"] != " ":
        fixes.append("FIX: Field 100 must have ind1='1' (surname) and ind2='\\' (blank).")
    if not fields["100"]["subfields"].get("a"):
        fixes.append("FIX: Field 100$a (personal name) is required.")

    if fields["245"]["ind1"] != "1":
        fixes.append("FIX: Field 245 ind1 must be '1' (added entry) when field 100 is present.")
    title_a = fields["245"]["subfields"].get("a", "")
    if not title_a:
        fixes.append("FIX: Field 245$a (title) is required.")
    lang = str(case_input.get("language_code") or "").strip().lower()
    if not lang and isinstance(case_input.get("text"), str):
        m_lang = re.search(r"(?:language_code|lang)\s*[:=]\s*(eng|fre|ger|spa)\b", case_input["text"], re.I)
        if m_lang:
            lang = m_lang.group(1).lower()
    if lang:
        want_ind2 = expected_nonfiling_ind2(title_a, lang)
        if fields["245"]["ind2"] != want_ind2:
            fixes.append(
                f"FIX: Field 245 ind2 (nonfiling characters) must be {want_ind2!r} for language {lang!r} title {title_a!r}."
            )

    if fields["264"]["ind1"] != " " or fields["264"]["ind2"] != "1":
        fixes.append("FIX: Field 264 must have ind1='\\' (blank) and ind2='1' (Publication).")
    for sc in ("a", "b", "c"):
        if not fields["264"]["subfields"].get(sc):
            fixes.append(f"FIX: Field 264${sc} is required.")

    if not fields["300"]["subfields"].get("a") or not fields["300"]["subfields"].get("c"):
        fixes.append("FIX: Field 300$a (extent) and 300$c (dimensions) are required.")
    return fixes


def _norm_str(s: str) -> str:
    return re.sub(r"[\s.,:/;]+$", "", s.strip()).lower()


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got_rec, _ = parse_mrk_to_pymarc(output)
    exp_rec, exp_errs = parse_mrk_to_pymarc(case["expected"])
    if got_rec is None or exp_rec is None or exp_errs:
        return ["FAIL: Unable to parse MARC 21 mnemonic (.mrk) record."]

    gf = _extract_fields(got_rec)
    ef = _extract_fields(exp_rec)
    issues: list[str] = []

    if set(gf.keys()) != set(ef.keys()):
        issues.append(f"FAIL: MARC tag set mismatch: {sorted(gf.keys())} != {sorted(ef.keys())}.")
        return issues

    for tag in sorted(ef.keys()):
        if gf[tag]["ind1"] != ef[tag]["ind1"] or gf[tag]["ind2"] != ef[tag]["ind2"]:
            issues.append(
                f"FAIL: Tag {tag} indicators ({gf[tag]['ind1']!r},{gf[tag]['ind2']!r}) != ({ef[tag]['ind1']!r},{ef[tag]['ind2']!r})."
            )
        gs, es = gf[tag]["subfields"], ef[tag]["subfields"]
        if set(gs.keys()) != set(es.keys()):
            issues.append(f"FAIL: Tag {tag} subfields {sorted(gs.keys())} != {sorted(es.keys())}.")
            continue
        for sc in sorted(es.keys()):
            if _norm_str(gs[sc]) != _norm_str(es[sc]):
                issues.append(f"FAIL: Tag {tag}${sc} mismatch: {gs[sc]!r} != {es[sc]!r}.")
    return issues


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
