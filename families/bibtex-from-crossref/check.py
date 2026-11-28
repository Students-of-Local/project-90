#!/usr/bin/env python3
"""Deterministic checker for bibtex-from-crossref (BibTeX btxdoc; bibtexparser==2.1.0; cite key not graded)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import bibtexparser

REPO_ROOT = Path(__file__).resolve().parents[2]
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

REQUIRED_INPUTS = ["citation_text", "entry_type"]
REQUIRED_BY_TYPE = {
    "article": {"author", "title", "journal", "year"},
    "inproceedings": {"author", "title", "booktitle", "year"},
}


def _norm_text(s: str) -> str:
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return s.strip()


def _extract_family_names(author_field: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"\s+and\s+", author_field, flags=re.I) if p.strip()]
    fams: list[str] = []
    for p in parts:
        p = p.replace("{", "").replace("}", "").strip()
        if "," in p:
            fam = p.split(",", 1)[0].strip()
        else:
            toks = p.split()
            fam = toks[-1] if toks else ""
        fams.append(_norm_text(fam))
    return fams


def _parse_single_entry(output: str) -> tuple[Any | None, list[str]]:
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    if has_code_fence(output):
        return None, ["FIX: Do not wrap BibTeX output in markdown code fences."]
    raw = output.strip()
    if not raw.startswith("@") or not raw.endswith("}"):
        return None, ["FIX: Output must be a single BibTeX entry starting with '@' and ending with '}'."]
    try:
        lib = bibtexparser.parse_string(raw)
    except Exception as exc:
        return None, [f"FIX: BibTeX parse error: {exc}"]
    if lib.failed_blocks:
        return None, ["FIX: BibTeX contains unparseable block(s)."]
    if len(lib.entries) != 1:
        return None, [f"FIX: Expected exactly 1 BibTeX entry, got {len(lib.entries)}."]
    entry = lib.entries[0]
    etype = entry.entry_type.lower()
    if etype not in REQUIRED_BY_TYPE:
        return None, [f"FIX: Unsupported entry type @{etype} (expected @article or @inproceedings)."]
    fields = {k.lower(): str(v.value).strip() for k, v in entry.fields_dict.items()}
    missing = sorted(REQUIRED_BY_TYPE[etype] - set(fields.keys()))
    if missing:
        return None, [f"FIX: Missing required BibTeX field(s) for @{etype}: {', '.join(missing)}."]
    if not re.match(r"^\d{4}$", fields.get("year", "")):
        return None, ["FIX: BibTeX 'year' field must be a 4-digit year."]
    if "doi" not in fields or not fields["doi"].lower().startswith("10."):
        return None, ["FIX: Missing or malformed 'doi' field (must start with '10.')."]
    return (etype, fields), []


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    _, errs = _parse_single_entry(output)
    return errs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got_parsed, _ = _parse_single_entry(output)
    exp_parsed, exp_errs = _parse_single_entry(case["expected"])
    assert got_parsed is not None and exp_parsed is not None and not exp_errs
    g_type, g_f = got_parsed
    e_type, e_f = exp_parsed
    if g_type != e_type:
        return [f"FAIL: Entry type mismatch: expected @{e_type}, got @{g_type}."]
    if g_f["doi"].strip().lower() != e_f["doi"].strip().lower():
        return [f"FAIL: DOI mismatch: expected {e_f['doi']!r}, got {g_f['doi']!r}."]
    if g_f["year"].strip() != e_f["year"].strip():
        return [f"FAIL: Year mismatch: expected {e_f['year']!r}, got {g_f['year']!r}."]
    if _norm_text(g_f["title"]) != _norm_text(e_f["title"]):
        return ["FAIL: Normalized title mismatch."]
    venue_key = "journal" if e_type == "article" else "booktitle"
    if _norm_text(g_f[venue_key]) != _norm_text(e_f[venue_key]):
        return [f"FAIL: Normalized {venue_key} mismatch."]
    if _extract_family_names(g_f["author"]) != _extract_family_names(e_f["author"]):
        return [
            f"FAIL: Author family names mismatch: expected {_extract_family_names(e_f['author'])!r}, "
            f"got {_extract_family_names(g_f['author'])!r}."
        ]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
