#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for bibtex-from-crossref."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import re

REQUIRED_INPUTS = ["citation_text", "entry_type"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    cite = str(case_input["citation_text"]).strip()
    etype = str(case_input["entry_type"]).strip().lower()
    mdoi = re.search(r"(10\.\d{4,9}/[^\s]+)", cite)
    mapa = re.match(r"^(.+?)\s*\((\d{4})\)\.\s*(.+?)\.\s*(.+?)\.\s*https?://doi\.org/", cite)
    if not mdoi or not mapa:
        return json.dumps({"abstain": True, "reason": "non-APA citation format"})
    authors_raw, year, title, venue = mapa.group(1), mapa.group(2), mapa.group(3), mapa.group(4)
    # Strip trailing volume/pages from venue naively
    venue_clean = venue.split(",")[0].strip()
    # Split APA authors on ", & " or " & "
    a_list = [x.strip() for x in re.split(r",?\s*&\s*", authors_raw) if x.strip()]
    venue_k = "booktitle" if etype == "inproceedings" else "journal"
    return (
        f"@{etype}{{ref{year},\n"
        f"  author = {{{' and '.join(a_list)}}},\n"
        f"  title = {{{title}}},\n"
        f"  {venue_k} = {{{venue_clean}}},\n"
        f"  year = {{{year}}},\n"
        f"  doi = {{{mdoi.group(1).rstrip('.')}}}\n"
        f"}}"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
