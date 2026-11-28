#!/usr/bin/env python3
"""Deterministic generator for bibtex-from-crossref (REAL Crossref REST API metadata)."""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    build_instance,
    get_sealed_pools_dir,
    make_sendback_expected,
    normalize_input_key,
)

FAMILY_ID = "bibtex-from-crossref"
SOURCE_URL = "https://api.crossref.org/works"
SOURCE_VERSION = "BibTeX btxdoc; ACM acmart; Crossref REST API (fetched 2026-11-28)"
STANDARD_REF = "BibTeX (Patashnik btxdoc); ACM Reference Format"
LICENSE_STR = "Public factual bibliographic metadata (Crossref REST API)"


def _load_records(split: str) -> list[dict[str, Any]]:
    if split == "sealed":
        p = get_sealed_pools_dir() / "crossref-works-sealed.json"
        return json.loads(p.read_text(encoding="utf-8"))["records"]
    p = DATA_DIR / "crossref-works-public.json"
    recs = json.loads(p.read_text(encoding="utf-8"))["records"]
    return recs[:40] if split == "dev" else recs[40:]


def _fmt_citation(rng: random.Random, rec: dict[str, Any]) -> str:
    style = rng.choice(["apa", "acm"])
    authors = rec["authors"]
    if style == "apa":
        a_strs = [f"{a['family']}, {a['given'][0]}." for a in authors]
        a_join = a_strs[0] if len(a_strs) == 1 else (", ".join(a_strs[:-1]) + ", & " + a_strs[-1])
        vol_part = f", {rec['volume']}" if rec.get("volume") else ""
        pg_part = f", {rec['page']}" if rec.get("page") else ""
        return f"{a_join} ({rec['year']}). {rec['title']}. {rec['venue']}{vol_part}{pg_part}. https://doi.org/{rec['doi']}"
    else:
        a_strs = [f"{a['given']} {a['family']}" for a in authors]
        a_join = a_strs[0] if len(a_strs) == 1 else (", ".join(a_strs[:-1]) + ", and " + a_strs[-1])
        prefix = "In " if rec["type"] == "proceedings-article" else ""
        return f"{a_join}. {rec['year']}. {rec['title']}. {prefix}{rec['venue']}. DOI: {rec['doi']}"


def _fmt_bibtex(rec: dict[str, Any]) -> tuple[str, str]:
    etype = "inproceedings" if rec["type"] == "proceedings-article" else "article"
    venue_key = "booktitle" if etype == "inproceedings" else "journal"
    first_fam = re.sub(r"[^a-z0-9]", "", rec["authors"][0]["family"].lower()) or "ref"
    cite_key = f"{first_fam}{rec['year']}"
    author_val = " and ".join(f"{a['family']}, {a['given']}" for a in rec["authors"])
    lines = [
        f"@{etype}{{{cite_key},",
        f"  author = {{{author_val}}},",
        f"  title = {{{rec['title']}}},",
        f"  {venue_key} = {{{rec['venue']}}},",
        f"  year = {{{rec['year']}}},",
    ]
    if rec.get("volume"):
        lines.append(f"  volume = {{{rec['volume']}}},")
    if rec.get("page"):
        lines.append(f"  pages = {{{rec['page']}}},")
    lines.append(f"  doi = {{{rec['doi']}}}")
    lines.append("}")
    return etype, "\n".join(lines)


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.08))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    pool = list(_load_records(split))
    rng.shuffle(pool)

    for rec in pool:
        if len(rows) >= complete_target:
            break
        cite = _fmt_citation(rng, rec)
        etype, bib = _fmt_bibtex(rec)
        inp = {"context": f"Ref #{rng.randint(100, 99999)}", "citation_text": cite, "entry_type": etype}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "hard" if len(rec["authors"]) >= 4 else ("medium" if etype == "inproceedings" else "easy")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=bib,
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
                kind="real",
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        rid = rng.randint(100, 99999)
        mode = rng.choice(["missing_cite", "missing_type", "missing_both"])
        if mode == "missing_cite":
            inp = {"context": f"Ref #{rid} pending", "entry_type": "article"}
            missing = ["citation_text"]
        elif mode == "missing_type":
            rec = rng.choice(pool)
            inp = {"context": f"Ref #{rid}", "citation_text": _fmt_citation(rng, rec)}
            missing = ["entry_type"]
        else:
            inp = {"context": f"Ref #{rid} blank"}
            missing = ["citation_text", "entry_type"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
                kind="real",
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
