"""Pure-code baseline solver for marc21-bib-record.

Handles structured key-value bibliographic sheets cleanly via regex + pymarc;
natural title-page/colophon prose requires language understanding (model value).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pymarc

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["title_page_text", "language_code"]

NONFILING = {
    "eng": ["The ", "An ", "A "],
    "fre": ["Les ", "Une ", "Le ", "La ", "Un ", "L'"],
    "ger": ["Eine ", "Der ", "Die ", "Das ", "Ein "],
    "spa": ["Las ", "Los ", "Una ", "El ", "La ", "Un "],
}


def _ind2(title: str, lang: str) -> str:
    for art in NONFILING.get(lang.lower(), []):
        if title.lower().startswith(art.lower()):
            return str(len(art))
    return "0"


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    txt = str(case_input["title_page_text"])
    lang = str(case_input["language_code"]).strip().lower()

    # Only parses structured key: value lines
    kv: dict[str, str] = {}
    for line in txt.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            kv[k.strip().lower()] = v.strip()
    if not {"title", "author", "imprint", "extent", "isbn"} <= set(kv.keys()):
        return "<record/>"

    title = kv["title"]
    parts = kv["author"].split()
    if len(parts) < 2:
        return "<record/>"
    first, last = " ".join(parts[:-1]), parts[-1]
    m_imp = re.match(r"^(.+?)\s*:\s*(.+?),\s*(\d{4})$", kv["imprint"])
    m_ext = re.match(r"^(\d+)\s+pages,\s*(\d+)\s+cm$", kv["extent"])
    if not m_imp or not m_ext:
        return "<record/>"
    place, pub, year = m_imp.groups()
    pages, cm = m_ext.groups()
    isbn13 = re.sub(r"\D", "", kv["isbn"])

    rec = pymarc.Record()
    rec.add_field(pymarc.Field(tag="020", indicators=[" ", " "], subfields=[pymarc.Subfield("a", isbn13)]))
    rec.add_field(pymarc.Field(tag="100", indicators=["1", " "], subfields=[pymarc.Subfield("a", f"{last}, {first}.")]))
    rec.add_field(
        pymarc.Field(
            tag="245",
            indicators=["1", _ind2(title, lang)],
            subfields=[pymarc.Subfield("a", f"{title} /"), pymarc.Subfield("c", f"{first} {last}.")],
        )
    )
    if kv.get("edition"):
        rec.add_field(pymarc.Field(tag="250", indicators=[" ", " "], subfields=[pymarc.Subfield("a", kv["edition"])]))
    rec.add_field(
        pymarc.Field(
            tag="264",
            indicators=[" ", "1"],
            subfields=[
                pymarc.Subfield("a", f"{place} :"),
                pymarc.Subfield("b", f"{pub},"),
                pymarc.Subfield("c", f"{year}."),
            ],
        )
    )
    rec.add_field(
        pymarc.Field(
            tag="300",
            indicators=[" ", " "],
            subfields=[pymarc.Subfield("a", f"{pages} pages ;"), pymarc.Subfield("c", f"{cm} cm")],
        )
    )
    return pymarc.record_to_xml(rec, namespace=True).decode("utf-8")
