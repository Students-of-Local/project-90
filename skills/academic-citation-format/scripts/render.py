#!/usr/bin/env python3
"""Deterministic edition-pinned academic citation engine (renderer) for academic-citation-format."""
from __future__ import annotations

import argparse
from datetime import date
import json
import math
from pathlib import Path
import sys
from typing import Any, NamedTuple


class EditionSpec(NamedTuple):
    code: str
    label: str
    year: int
    system: str          # author-date | author-page | notes-bibliography | numbered
    intext_etal: int     # 1st-mention et al. threshold (count >= threshold uses et al.)
    bib_etal: int        # bibliography truncation threshold
    city_rule: str       # omitted | included | pre_1900_only
    doi_prefix: str


EDITIONS: dict[str, EditionSpec] = {
    "apa-7": EditionSpec("apa-7", "APA 7th Edition (2020)", 2020, "author-date", 3, 21, "omitted", "https://doi.org/"),
    "apa-6": EditionSpec("apa-6", "APA 6th Edition (2010)", 2010, "author-date", 6, 8, "included", "doi:"),
    "mla-9": EditionSpec("mla-9", "MLA 9th Edition (2021)", 2021, "author-page", 3, 3, "omitted", "https://doi.org/"),
    "mla-8": EditionSpec("mla-8", "MLA 8th Edition (2016)", 2016, "author-page", 3, 3, "omitted", "doi.org/"),
    "chicago-18-nb": EditionSpec("chicago-18-nb", "Chicago 18th Edition Notes-Bibliography (2024)", 2024, "notes-bibliography", 4, 7, "pre_1900_only", "https://doi.org/"),
    "chicago-18-ad": EditionSpec("chicago-18-ad", "Chicago 18th Edition Author-Date (2024)", 2024, "author-date", 4, 7, "pre_1900_only", "https://doi.org/"),
    "chicago-17-nb": EditionSpec("chicago-17-nb", "Chicago 17th Edition Notes-Bibliography (2017)", 2017, "notes-bibliography", 4, 11, "included", "https://doi.org/"),
    "chicago-17-ad": EditionSpec("chicago-17-ad", "Chicago 17th Edition Author-Date (2017)", 2017, "author-date", 4, 11, "included", "https://doi.org/"),
    "ieee-2023": EditionSpec("ieee-2023", "IEEE (2023)", 2023, "numbered", 7, 7, "included", "doi: "),
    "ama-11": EditionSpec("ama-11", "AMA 11th Edition (2020)", 2020, "numbered", 7, 7, "omitted", "doi:"),
    "vancouver-2024": EditionSpec("vancouver-2024", "Vancouver / ICMJE (2024)", 2024, "numbered", 7, 7, "included", "doi:"),
    "harvard-12": EditionSpec("harvard-12", "Harvard Cite Them Right 12th (2022)", 2022, "author-date", 4, 4, "included", "https://doi.org/"),
    "turabian-9": EditionSpec("turabian-9", "Turabian 9th Edition (2018)", 2018, "notes-bibliography", 4, 11, "included", "https://doi.org/"),
}

STYLE_ALIASES: dict[str, str] = {
    "apa": "apa-7", "apa7": "apa-7", "apa-7": "apa-7", "apa-7th": "apa-7", "latest-apa": "apa-7", "apa-2020": "apa-7",
    "apa6": "apa-6", "apa-6": "apa-6", "apa-6th": "apa-6", "apa-2010": "apa-6",
    "mla": "mla-9", "mla9": "mla-9", "mla-9": "mla-9", "mla-9th": "mla-9", "latest-mla": "mla-9", "mla-2021": "mla-9",
    "mla8": "mla-8", "mla-8": "mla-8", "mla-8th": "mla-8", "mla-2016": "mla-8",
    "chicago": "chicago-18-nb", "chicago-nb": "chicago-18-nb", "chicago-18": "chicago-18-nb",
    "chicago-18-nb": "chicago-18-nb", "chicago-18th": "chicago-18-nb", "chicago-18th-nb": "chicago-18-nb",
    "chicago-notes": "chicago-18-nb", "chicago-18-notes": "chicago-18-nb", "latest-chicago": "chicago-18-nb",
    "chicago-ad": "chicago-18-ad", "chicago-18-ad": "chicago-18-ad", "chicago-18th-ad": "chicago-18-ad",
    "chicago-author-date": "chicago-18-ad", "chicago-18-author-date": "chicago-18-ad",
    "chicago-17": "chicago-17-nb", "chicago-17-nb": "chicago-17-nb", "chicago-17th": "chicago-17-nb",
    "chicago-17th-nb": "chicago-17-nb", "chicago-17-notes": "chicago-17-nb",
    "chicago-17-ad": "chicago-17-ad", "chicago-17th-ad": "chicago-17-ad", "chicago-17-author-date": "chicago-17-ad",
    "ieee": "ieee-2023", "ieee-2023": "ieee-2023", "latest-ieee": "ieee-2023",
    "ama": "ama-11", "ama11": "ama-11", "ama-11": "ama-11", "ama-11th": "ama-11", "latest-ama": "ama-11",
    "vancouver": "vancouver-2024", "icmje": "vancouver-2024", "vancouver-2024": "vancouver-2024",
    "icmje-2024": "vancouver-2024", "latest-vancouver": "vancouver-2024",
    "harvard": "harvard-12", "harvard12": "harvard-12", "harvard-12": "harvard-12", "harvard-12th": "harvard-12",
    "cite-them-right": "harvard-12", "latest-harvard": "harvard-12",
    "turabian": "turabian-9", "turabian9": "turabian-9", "turabian-9": "turabian-9",
    "turabian-9th": "turabian-9", "latest-turabian": "turabian-9",
}

MINOR_WORDS = frozenset({
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "nor", "of", "on", "onto", "or", "per", "so", "the", "to", "up", "via", "yet",
})

MONTH_FULL = (
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
MONTH_ABBR = (
    "", "Jan.", "Feb.", "Mar.", "Apr.", "May", "June",
    "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.",
)
IEEE_MONTHS = {
    "jan": "Jan.", "january": "Jan.", "feb": "Feb.", "february": "Feb.",
    "mar": "Mar.", "march": "Mar.", "apr": "Apr.", "april": "Apr.",
    "may": "May", "jun": "June", "june": "June", "jul": "July", "july": "July",
    "aug": "Aug.", "august": "Aug.", "sep": "Sept.", "sept": "Sept.", "september": "Sept.",
    "oct": "Oct.", "october": "Oct.", "nov": "Nov.", "november": "Nov.",
    "dec": "Dec.", "december": "Dec.",
}

REQ_MAP: dict[str, tuple[str, ...]] = {
    "acad-cite-journal": ("authors", "journal", "pages", "style", "title", "volume", "year"),
    "acad-cite-book": ("authors", "publisher", "style", "title", "year"),
    "acad-cite-chapter": ("authors", "book_title", "chapter_title", "editors", "pages", "publisher", "style", "year"),
    "acad-cite-conference": ("authors", "conference", "pages", "style", "title", "year"),
    "acad-cite-web-preprint": ("authors", "site_or_server", "source_kind", "style", "title", "url_or_id", "year"),
    "acad-cite-intext": ("entries", "style"),
    "acad-cite-edition-migrate": ("authors", "from_edition", "source_type", "title", "to_edition", "venue", "year"),
    "acad-cite-edition-resolve": ("query",),
    "acad-cite-thesis": ("authors", "degree", "institution", "published", "style", "title", "year"),
    "acad-cite-dataset-software": ("authors", "kind", "repository", "style", "title", "url_or_doi", "version", "year"),
}

ALLOW_MAP: dict[str, frozenset[str]] = {
    "acad-cite-journal": frozenset(REQ_MAP["acad-cite-journal"]) | frozenset({"doi", "issue", "month", "page_cited", "ref_num"}),
    "acad-cite-book": frozenset(REQ_MAP["acad-cite-book"]) | frozenset({"city", "doi", "edition", "page_cited", "ref_num"}),
    "acad-cite-chapter": frozenset(REQ_MAP["acad-cite-chapter"]) | frozenset({"city", "doi", "page_cited", "ref_num"}),
    "acad-cite-conference": frozenset(REQ_MAP["acad-cite-conference"]) | frozenset({"city", "doi", "publisher", "ref_num"}),
    "acad-cite-web-preprint": frozenset(REQ_MAP["acad-cite-web-preprint"]) | frozenset({"access_date", "dynamic", "ref_num", "report_num"}),
    "acad-cite-intext": frozenset(REQ_MAP["acad-cite-intext"]),
    "acad-cite-edition-migrate": frozenset(REQ_MAP["acad-cite-edition-migrate"]) | frozenset({"city", "doi", "issue", "mention", "pages", "ref_num", "volume"}),
    "acad-cite-edition-resolve": frozenset(REQ_MAP["acad-cite-edition-resolve"]),
    "acad-cite-thesis": frozenset(REQ_MAP["acad-cite-thesis"]) | frozenset({"city", "database_or_url", "ref_num"}),
    "acad-cite-dataset-software": frozenset(REQ_MAP["acad-cite-dataset-software"]) | frozenset({"ref_num"}),
}


class AuthorRec(NamedTuple):
    last: str
    given: str
    initials: tuple[str, ...]

    def apa_name(self) -> str:
        init = " ".join(f"{c}." for c in self.initials)
        return f"{self.last}, {init}"

    def harvard_name(self) -> str:
        init = "".join(f"{c}." for c in self.initials)
        return f"{self.last}, {init}"

    def ieee_name(self) -> str:
        init = " ".join(f"{c}." for c in self.initials)
        return f"{init} {self.last}"

    def med_name(self) -> str:
        return f"{self.last} {''.join(self.initials)}"

    def full_first_last(self) -> str:
        return f"{self.given} {self.last}"

    def full_last_first(self) -> str:
        return f"{self.last}, {self.given}"


def _strict_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError(f"duplicate key: {k}")
        res[k] = v
    return res


def _strict_const(tok: str) -> Any:
    raise ValueError(f"non-finite json constant: {tok}")


def _json_load_strict(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_strict_pairs, parse_constant=_strict_const)


def _err(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _need(tid: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(miss)}


def _clean_text(v: Any, cap: int = 320, *, allow_empty: bool = False) -> str | None:
    if type(v) is not str:
        return None
    if len(v) > cap:
        return None
    if not v:
        return "" if allow_empty else None
    if v != v.strip():
        return None
    for ch in v:
        o = ord(ch)
        if o < 32 or o >= 127:
            return None
    return v


def _clean_scalar_text(v: Any, cap: int = 40, *, allow_empty: bool = False) -> str | None:
    if type(v) is bool:
        return None
    if type(v) is int:
        return _clean_text(str(v), cap, allow_empty=allow_empty)
    if type(v) is float:
        return _clean_text(str(v), cap, allow_empty=allow_empty) if math.isfinite(v) else None
    return _clean_text(v, cap, allow_empty=allow_empty)


def _ascii_digits(s: str) -> bool:
    return bool(s) and all("0" <= ch <= "9" for ch in s)


def _clean_edition(v: Any) -> str | None:
    if type(v) is int:
        if not (1 <= v <= 99):
            return None
        if 11 <= (v % 100) <= 13:
            suf = "th"
        else:
            suf = {1: "st", 2: "nd", 3: "rd"}.get(v % 10, "th")
        return f"{v}{suf}"
    return _clean_text(v, 24, allow_empty=True)


def _clean_int(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int:
        return None
    return v if lo <= v <= hi else None


def _clean_bool(v: Any) -> bool | None:
    return v if type(v) is bool else None


def _parse_iso_date(v: Any) -> date | None:
    s = _clean_text(v, 10)
    if s is None or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    y_s, m_s, d_s = s[0:4], s[5:7], s[8:10]
    if not (_ascii_digits(y_s) and _ascii_digits(m_s) and _ascii_digits(d_s)):
        return None
    y, m, d = int(y_s), int(m_s), int(d_s)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _resolve_style(raw: Any) -> EditionSpec | None:
    s = _clean_text(raw, 64)
    if s is None:
        return None
    # Normalize spaces, slashes, underscores, commas, parens to hyphens
    parts: list[str] = []
    cur: list[str] = []
    for ch in s.lower():
        if ("a" <= ch <= "z") or ("0" <= ch <= "9"):
            cur.append(ch)
        else:
            if cur:
                parts.append("".join(cur))
                cur = []
    if cur:
        parts.append("".join(cur))
    if not parts:
        return None
    key = "-".join(parts)
    if key in STYLE_ALIASES:
        return EDITIONS[STYLE_ALIASES[key]]
    # Strip filler words like "edition", "style", "format", "manual"
    filtered = [w for w in parts if w not in ("edition", "ed", "style", "format", "manual", "version", "bibliography", "and")]
    key2 = "-".join(filtered)
    if key2 in STYLE_ALIASES:
        return EDITIONS[STYLE_ALIASES[key2]]
    return None


def _parse_authors(raw: Any) -> list[AuthorRec] | None:
    s = _clean_text(raw, 800)
    if s is None:
        return None
    out: list[AuthorRec] = []
    for chunk in s.split(";"):
        part = chunk.strip()
        if not part or "," not in part:
            return None
        last, given = part.split(",", 1)
        last = last.strip()
        given = given.strip()
        if not last or not given or "," in given:
            return None
        inits: list[str] = []
        for tok in given.split():
            cleaned = tok.strip(".")
            if not cleaned:
                return None
            # Handle hyphenated given names like Jean-Luc -> J.-L. or J
            alpha = [c for c in cleaned if ("a" <= c.lower() <= "z")]
            if not alpha:
                return None
            inits.append(alpha[0].upper())
        if not inits:
            return None
        out.append(AuthorRec(last=last, given=given, initials=tuple(inits)))
    return out if out else None


def _norm_doi(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return ""
    low = s.lower()
    for pref in ("https://doi.org/", "http://doi.org/", "doi.org/", "doi:"):
        if low.startswith(pref):
            s = s[len(pref):].strip()
            break
    if not s.startswith("10.") or "/" not in s or any(ch.isspace() for ch in s):
        return None
    pre, suf = s.split("/", 1)
    if len(pre) < 7 or not _ascii_digits(pre[3:]) or not suf:
        return None
    return s


def _is_acronym(word: str) -> bool:
    letters = [c for c in word if ("A" <= c <= "Z") or ("a" <= c <= "z")]
    if len(letters) < 2:
        return False
    return all("A" <= c <= "Z" for c in letters)


def _has_internal_cap(word: str) -> bool:
    return any("A" <= c <= "Z" for c in word[1:])


def _cap_token(tok: str) -> str:
    if not tok:
        return tok
    if _is_acronym(tok) or _has_internal_cap(tok):
        return tok
    if "-" in tok:
        segs = tok.split("-")
        res: list[str] = []
        for idx, sg in enumerate(segs):
            if not sg:
                res.append(sg)
            elif _is_acronym(sg) or _has_internal_cap(sg):
                res.append(sg)
            elif idx > 0 and sg.lower() in MINOR_WORDS:
                res.append(sg.lower())
            else:
                res.append(sg[0].upper() + sg[1:].lower())
        return "-".join(res)
    for idx, ch in enumerate(tok):
        if ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
            return tok[:idx] + ch.upper() + tok[idx + 1:].lower()
    return tok


def _lower_token(tok: str) -> str:
    if _is_acronym(tok) or _has_internal_cap(tok):
        return tok
    if "-" in tok:
        return "-".join(sg if (_is_acronym(sg) or _has_internal_cap(sg)) else sg.lower() for sg in tok.split("-"))
    return tok.lower()


def _to_sentence_case(title: str) -> str:
    words = title.split()
    out: list[str] = []
    cap_next = True
    for w in words:
        if cap_next:
            out.append(_cap_token(w))
        else:
            out.append(_lower_token(w))
        cap_next = w.endswith((":", "?", "!"))
    return " ".join(out)


def _to_title_case(title: str) -> str:
    words = title.split()
    n = len(words)
    out: list[str] = []
    cap_next = True
    for i, w in enumerate(words):
        bare = w.strip(".,;:!?\"'()[]")
        if cap_next or i == n - 1 or bare.lower() not in MINOR_WORDS:
            out.append(_cap_token(w))
        else:
            out.append(_lower_token(w))
        cap_next = w.endswith((":", "?", "!"))
    return " ".join(out)


def _short_title(title: str) -> str:
    main = title.split(":", 1)[0].strip()
    tc = _to_title_case(main)
    toks = tc.split()
    return " ".join(toks[:4]) if len(toks) > 4 else tc


def _strip_end_dot(s: str) -> str:
    return s[:-1] if s.endswith(".") else s


def _doi_tail(code: str, doi: str) -> str:
    if not doi:
        return ""
    if code == "apa-7":
        return f" https://doi.org/{doi}"
    if code in ("apa-6", "ama-11", "vancouver-2024"):
        return f" doi:{doi}"
    if code == "mla-9":
        return f", https://doi.org/{doi}"
    if code == "mla-8":
        return f", doi.org/{doi}"
    if code == "ieee-2023":
        return f", doi: {doi}"
    if code == "harvard-12":
        return f" Available at: https://doi.org/{doi}."
    return f" https://doi.org/{doi}."


def _cite_out(spec: EditionSpec, ref: str, paren: str, narr: str, fn: str | None = None, sn: str | None = None, *, include_sn: bool = True, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    res: dict[str, Any] = {
        "resolved_edition": spec.label,
        "canonical_style": spec.code,
        "reference": ref,
        "in_text_parenthetical": paren,
        "in_text_narrative": narr,
        "footnote": fn,
    }
    if include_sn:
        res["short_note"] = sn
    if extra:
        res.update(extra)
    return res


class CitationEngine:
    """Edition-pinned formatter across all 13 canonical academic citation styles."""

    def format_bib_authors(self, spec: EditionSpec, authors: list[AuthorRec]) -> str:
        n, c = len(authors), spec.code
        if c in ("apa-7", "apa-6"):
            cap, keep = (20, 19) if c == "apa-7" else (7, 6)
            names = [a.apa_name() for a in authors]
            return names[0] if n == 1 else ((", ".join(names[:-1]) + ", & " + names[-1]) if n <= cap else (", ".join(names[:keep]) + ", ... " + names[-1]))
        if c in ("mla-9", "mla-8"):
            return authors[0].full_last_first() if n == 1 else (f"{authors[0].full_last_first()}, and {authors[1].full_first_last()}" if n == 2 else f"{authors[0].full_last_first()}, et al.")
        if c in ("chicago-18-nb", "chicago-18-ad", "chicago-17-nb", "chicago-17-ad", "turabian-9"):
            if n == 1:
                return authors[0].full_last_first()
            if n == 2:
                return f"{authors[0].full_last_first()}, and {authors[1].full_first_last()}"
            thresh, keep = (7, 3) if c in ("chicago-18-nb", "chicago-18-ad") else (11, 7)
            if n >= thresh:
                return ", ".join([authors[0].full_last_first()] + [a.full_first_last() for a in authors[1:keep]]) + ", et al."
            return ", ".join([authors[0].full_last_first()] + [a.full_first_last() for a in authors[1:-1]]) + ", and " + authors[-1].full_first_last()
        if c == "ieee-2023":
            names = [a.ieee_name() for a in authors]
            return names[0] if n == 1 else (f"{names[0]} and {names[1]}" if n == 2 else ((", ".join(names[:-1]) + ", and " + names[-1]) if n <= 6 else f"{names[0]} et al."))
        if c in ("ama-11", "vancouver-2024"):
            names = [a.med_name() for a in authors]
            return ", ".join(names) if n <= 6 else (", ".join(names[:3 if c == "ama-11" else 6]) + ", et al")
        names = [a.harvard_name() for a in authors]
        return names[0] if n == 1 else (f"{names[0]} and {names[1]}" if n == 2 else (f"{names[0]}, {names[1]} and {names[2]}" if n == 3 else f"{names[0]} et al."))

    def format_note_authors(self, authors: list[AuthorRec]) -> str:
        n = len(authors)
        if n == 1: return authors[0].full_first_last()
        if n == 2: return f"{authors[0].full_first_last()} and {authors[1].full_first_last()}"
        if n == 3: return f"{authors[0].full_first_last()}, {authors[1].full_first_last()}, and {authors[2].full_first_last()}"
        return f"{authors[0].full_first_last()} et al."

    def format_short_authors(self, authors: list[AuthorRec]) -> str:
        n = len(authors)
        if n == 1: return authors[0].last
        if n == 2: return f"{authors[0].last} and {authors[1].last}"
        if n == 3: return f"{authors[0].last}, {authors[1].last}, and {authors[2].last}"
        return f"{authors[0].last} et al."

    def format_intext_single(self, spec: EditionSpec, authors: list[AuthorRec], year: int, page: str = "", mention: str = "first", ref_num: int = 1) -> tuple[str, str, bool]:
        c, n = spec.code, len(authors)
        if c in ("ieee-2023", "ama-11", "vancouver-2024"):
            lead = f"{authors[0].last} et al." if n >= 3 else (f"{authors[0].last} and {authors[1].last}" if n == 2 else authors[0].last)
            if c == "ieee-2023": return f"[{ref_num}]", f"{lead} [{ref_num}]", n >= 3
            if c == "ama-11": return f"^{ref_num}", f"{lead}^{ref_num}", n >= 3
            return f"({ref_num})", f"{lead} ({ref_num})", n >= 3
        etal = False
        if c == "apa-7":
            p_auth, n_auth, etal = (authors[0].last, authors[0].last, False) if n == 1 else ((f"{authors[0].last} & {authors[1].last}", f"{authors[0].last} and {authors[1].last}", False) if n == 2 else (f"{authors[0].last} et al.", f"{authors[0].last} et al.", True))
            p_loc = f", p. {page}" if page else ""
            return f"({p_auth}, {year}{p_loc})", f"{n_auth} ({year}{p_loc})", etal
        if c == "apa-6":
            if n == 1: p_auth = n_auth = authors[0].last
            elif n == 2: p_auth, n_auth = f"{authors[0].last} & {authors[1].last}", f"{authors[0].last} and {authors[1].last}"
            elif 3 <= n <= 5 and mention == "first":
                lasts = [a.last for a in authors]
                p_auth, n_auth = ", ".join(lasts[:-1]) + ", & " + lasts[-1], ", ".join(lasts[:-1]) + ", and " + lasts[-1]
            else:
                p_auth = n_auth = f"{authors[0].last} et al."; etal = True
            p_loc = f", p. {page}" if page else ""
            return f"({p_auth}, {year}{p_loc})", f"{n_auth} ({year}{p_loc})", etal
        if c in ("mla-9", "mla-8"):
            auth, etal = (authors[0].last, False) if n == 1 else ((f"{authors[0].last} and {authors[1].last}", False) if n == 2 else (f"{authors[0].last} et al.", True))
            return (f"({auth} {page})" if page else f"({auth})"), (f"{auth} ({page})" if page else auth), etal
        if c in ("chicago-18-ad", "chicago-17-ad"):
            auth, etal = (authors[0].last, False) if n == 1 else ((f"{authors[0].last} and {authors[1].last}", False) if n == 2 else ((f"{authors[0].last}, {authors[1].last}, and {authors[2].last}", False) if n == 3 else (f"{authors[0].last} et al.", True)))
            p_loc = f", {page}" if page else ""
            return f"({auth} {year}{p_loc})", f"{auth} ({year}{p_loc})", etal
        if c == "harvard-12":
            auth, etal = (authors[0].last, False) if n == 1 else ((f"{authors[0].last} and {authors[1].last}", False) if n == 2 else ((f"{authors[0].last}, {authors[1].last} and {authors[2].last}", False) if n == 3 else (f"{authors[0].last} et al.", True)))
            p_loc = f", p. {page}" if page else ""
            return f"({auth}, {year}{p_loc})", f"{auth} ({year}{p_loc})", etal
        auth = self.format_short_authors(authors)
        p_loc = f", {page}" if page else ""
        return f"({auth} {year}{p_loc})", f"{auth} ({year}{p_loc})", n >= 4

    def format_editors_apa(self, editors: list[AuthorRec]) -> str:
        names = [e.ieee_name() for e in editors]
        if len(names) == 1:
            return f"{names[0]} (Ed.)"
        if len(names) == 2:
            return f"{names[0]} & {names[1]} (Eds.)"
        return ", ".join(names[:-1]) + ", & " + names[-1] + " (Eds.)"

    def format_editors_full(self, editors: list[AuthorRec]) -> str:
        names = [e.full_first_last() for e in editors]
        if len(names) == 1:
            return names[0]
        if len(names) == 2:
            return f"{names[0]} and {names[1]}"
        return ", ".join(names[:-1]) + ", and " + names[-1]

    def format_journal(self, spec: EditionSpec, authors: list[AuthorRec], year: int, title: str, journal: str, volume: str, pages: str, issue: str = "", doi: str = "", month: str = "", ref_num: int = 1, page_cited: str = "") -> dict[str, Any]:
        c = spec.code
        bib_a = self.format_bib_authors(spec, authors)
        stitle, ttitle, jtitle = _to_sentence_case(title), _to_title_case(title), _to_title_case(journal)
        paren, narr, _ = self.format_intext_single(spec, authors, year, page=page_cited, ref_num=ref_num)
        fn: str | None = None
        sn: str | None = None
        doi_s = _doi_tail(c, doi)

        if c in ("apa-7", "apa-6"):
            vol_iss = f"*{volume}*({issue})" if issue else f"*{volume}*"
            ref = f"{_strip_end_dot(bib_a)}. ({year}). {stitle}. *{jtitle}*, {vol_iss}, {pages}.{doi_s}"
        elif c in ("mla-9", "mla-8"):
            vol_s = f"vol. {volume}, no. {issue}" if issue else f"vol. {volume}"
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" *{jtitle}*, {vol_s}, {year}, pp. {pages}{doi_s}."
        elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
            vol_s = f"{volume}, no. {issue}" if issue else volume
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" *{jtitle}* {vol_s} ({year}): {pages}.{doi_s}"
            n_pg = page_cited if page_cited else pages
            fn_doi = f", https://doi.org/{doi}" if doi else ""
            fn = f"{self.format_note_authors(authors)}, \"{ttitle},\" *{jtitle}* {vol_s} ({year}): {n_pg}{fn_doi}."
            sn = f"{self.format_short_authors(authors)}, \"{_short_title(title)},\" {n_pg}."
        elif c in ("chicago-18-ad", "chicago-17-ad"):
            vol_s = f"{volume} ({issue})" if issue else volume
            ref = f"{_strip_end_dot(bib_a)}. {year}. \"{ttitle}.\" *{jtitle}* {vol_s}: {pages}.{doi_s}"
        elif c == "ieee-2023":
            vol_s = f"vol. {volume}, no. {issue}" if issue else f"vol. {volume}"
            m_tok = IEEE_MONTHS.get(month.lower(), month) if month else ""
            date_s = f"{m_tok} {year}" if m_tok else str(year)
            ref = f"[{ref_num}] {bib_a}, \"{stitle},\" *{jtitle}*, {vol_s}, pp. {pages}, {date_s}{doi_s}."
        elif c == "ama-11":
            vol_s = f"{volume}({issue})" if issue else volume
            ref = f"{_strip_end_dot(bib_a)}. {stitle}. *{jtitle}*. {year};{vol_s}:{pages}.{doi_s}"
        elif c == "vancouver-2024":
            vol_s = f"{volume}({issue})" if issue else volume
            ref = f"{_strip_end_dot(bib_a)}. {stitle}. {jtitle}. {year};{vol_s}:{pages}.{doi_s}"
        else:
            vol_s = f"{volume}({issue})" if issue else volume
            ref = f"{bib_a} ({year}) '{stitle}', *{jtitle}*, {vol_s}, pp. {pages}.{doi_s}"
        return _cite_out(spec, ref, paren, narr, fn, sn)

    def format_book(self, spec: EditionSpec, authors: list[AuthorRec], year: int, title: str, publisher: str, city: str = "", edition: str = "", doi: str = "", ref_num: int = 1, page_cited: str = "") -> dict[str, Any]:
        c = spec.code
        bib_a = self.format_bib_authors(spec, authors)
        stitle, ttitle = _to_sentence_case(title), _to_title_case(title)
        paren, narr, _ = self.format_intext_single(spec, authors, year, page=page_cited, ref_num=ref_num)
        fn: str | None = None
        sn: str | None = None
        include_city = bool(city) and (spec.city_rule == "included" or (spec.city_rule == "pre_1900_only" and year < 1900))
        pub_block = f"{city}: {publisher}" if include_city else publisher
        doi_s = _doi_tail(c, doi)

        if c in ("apa-7", "apa-6"):
            ed_s = f" ({edition} ed.)" if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}*{ed_s}. {pub_block}.{doi_s}"
        elif c in ("mla-9", "mla-8"):
            ed_s = f" {edition} ed.," if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*.{ed_s} {publisher}, {year}{doi_s}."
        elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
            ed_s = f" {edition} ed." if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*.{ed_s} {pub_block}, {year}.{doi_s}"
            ed_fn = f", {edition} ed." if edition else ""
            pg_fn = f", {page_cited}" if page_cited else ""
            fn_doi = f", https://doi.org/{doi}" if doi else ""
            fn = f"{self.format_note_authors(authors)}, *{ttitle}*{ed_fn} ({pub_block}, {year}){pg_fn}{fn_doi}."
            sn = f"{self.format_short_authors(authors)}, *{_short_title(title)}*{pg_fn}."
        elif c in ("chicago-18-ad", "chicago-17-ad"):
            ed_s = f" {edition} ed." if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. {year}. *{ttitle}*.{ed_s} {pub_block}.{doi_s}"
        elif c == "ieee-2023":
            ed_s = f", {edition} ed." if edition else ""
            ref = f"[{ref_num}] {bib_a}, *{ttitle}*{ed_s}. {pub_block}, {year}{doi_s}."
        elif c == "ama-11":
            ed_s = f" {edition} ed." if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*.{ed_s} {publisher}; {year}.{doi_s}"
        elif c == "vancouver-2024":
            ed_s = f" {edition} ed." if edition else ""
            ref = f"{_strip_end_dot(bib_a)}. {stitle}.{ed_s} {pub_block}; {year}.{doi_s}"
        else:
            ed_s = f" {edition} edn." if edition else ""
            ref = f"{bib_a} ({year}) *{ttitle}*.{ed_s} {pub_block}.{doi_s}"
        return _cite_out(spec, ref, paren, narr, fn, sn, extra={"city_included": include_city})

    def format_chapter(self, spec: EditionSpec, authors: list[AuthorRec], year: int, chapter_title: str, editors: list[AuthorRec], book_title: str, pages: str, publisher: str, city: str = "", doi: str = "", ref_num: int = 1, page_cited: str = "") -> dict[str, Any]:
        c = spec.code
        bib_a = self.format_bib_authors(spec, authors)
        ch_s, ch_t = _to_sentence_case(chapter_title), _to_title_case(chapter_title)
        bk_s, bk_t = _to_sentence_case(book_title), _to_title_case(book_title)
        paren, narr, _ = self.format_intext_single(spec, authors, year, page=page_cited, ref_num=ref_num)
        fn: str | None = None
        sn: str | None = None
        include_city = bool(city) and (spec.city_rule == "included" or (spec.city_rule == "pre_1900_only" and year < 1900))
        pub_block = f"{city}: {publisher}" if include_city else publisher
        doi_s = _doi_tail(c, doi)

        if c in ("apa-7", "apa-6"):
            ref = f"{_strip_end_dot(bib_a)}. ({year}). {ch_s}. In {self.format_editors_apa(editors)}, *{bk_s}* (pp. {pages}). {pub_block}.{doi_s}"
        elif c in ("mla-9", "mla-8"):
            ref = f"{_strip_end_dot(bib_a)}. \"{ch_t}.\" *{bk_t}*, edited by {self.format_editors_full(editors)}, {publisher}, {year}, pp. {pages}{doi_s}."
        elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
            ed_s = self.format_editors_full(editors)
            ref = f"{_strip_end_dot(bib_a)}. \"{ch_t}.\" In *{bk_t}*, edited by {ed_s}, {pages}. {pub_block}, {year}.{doi_s}"
            n_pg = page_cited if page_cited else pages
            fn = f"{self.format_note_authors(authors)}, \"{ch_t},\" in *{bk_t}*, ed. {ed_s} ({pub_block}, {year}), {n_pg}."
            sn = f"{self.format_short_authors(authors)}, \"{_short_title(chapter_title)},\" {n_pg}."
        elif c in ("chicago-18-ad", "chicago-17-ad"):
            ref = f"{_strip_end_dot(bib_a)}. {year}. \"{ch_t}.\" In *{bk_t}*, edited by {self.format_editors_full(editors)}, {pages}. {pub_block}.{doi_s}"
        elif c == "ieee-2023":
            ed_s = ", ".join(e.ieee_name() for e in editors)
            ed_lbl = "Ed." if len(editors) == 1 else "Eds."
            ref = f"[{ref_num}] {bib_a}, \"{ch_s},\" in *{bk_t}*, {ed_s}, {ed_lbl} {pub_block}, {year}, pp. {pages}{doi_s}."
        elif c == "ama-11":
            ed_s = ", ".join(e.med_name() for e in editors)
            ed_lbl = "ed" if len(editors) == 1 else "eds"
            ref = f"{_strip_end_dot(bib_a)}. {ch_s}. In: {ed_s}, {ed_lbl}. *{bk_t}*. {publisher}; {year}:{pages}.{doi_s}"
        elif c == "vancouver-2024":
            ed_s = ", ".join(e.med_name() for e in editors)
            ed_lbl = "editor" if len(editors) == 1 else "editors"
            ref = f"{_strip_end_dot(bib_a)}. {ch_s}. In: {ed_s}, {ed_lbl}. {bk_s}. {pub_block}; {year}. p. {pages}."
        else:
            ed_s = self.format_bib_authors(spec, editors)
            ed_lbl = "(ed.)" if len(editors) == 1 else "(eds)"
            ref = f"{bib_a} ({year}) '{ch_s}', in {ed_s} {ed_lbl} *{bk_t}*. {pub_block}, pp. {pages}."
        return _cite_out(spec, ref, paren, narr, fn, sn)

    def format_conference(self, spec: EditionSpec, authors: list[AuthorRec], year: int, title: str, conference: str, pages: str, city: str = "", publisher: str = "", doi: str = "", ref_num: int = 1) -> dict[str, Any]:
        c = spec.code
        bib_a = self.format_bib_authors(spec, authors)
        stitle, ttitle, ctitle = _to_sentence_case(title), _to_title_case(title), _to_title_case(conference)
        paren, narr, _ = self.format_intext_single(spec, authors, year, ref_num=ref_num)
        fn: str | None = None
        sn: str | None = None
        doi_s = _doi_tail(c, doi)

        if c in ("apa-7", "apa-6"):
            pub_s = f" {publisher}." if publisher else ""
            ref = f"{_strip_end_dot(bib_a)}. ({year}). {stitle}. In *{ctitle}* (pp. {pages}).{pub_s}{doi_s}"
        elif c in ("mla-9", "mla-8"):
            pub_s = f" {publisher}," if publisher else ""
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" *{ctitle}*,{pub_s} {year}, pp. {pages}{doi_s}."
        elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
            pub_s = f" {publisher}," if publisher else ""
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" In *{ctitle}*, {pages}.{pub_s} {year}.{doi_s}"
            fn = f"{self.format_note_authors(authors)}, \"{ttitle},\" in *{ctitle}* ({year}), {pages}."
            sn = f"{self.format_short_authors(authors)}, \"{_short_title(title)},\" {pages}."
        elif c in ("chicago-18-ad", "chicago-17-ad"):
            pub_s = f" {publisher}." if publisher else ""
            ref = f"{_strip_end_dot(bib_a)}. {year}. \"{ttitle}.\" In *{ctitle}*, {pages}.{pub_s}{doi_s}"
        elif c == "ieee-2023":
            city_s = f", {city}" if city else ""
            ref = f"[{ref_num}] {bib_a}, \"{stitle},\" in *Proc. {ctitle}*{city_s}, {year}, pp. {pages}{doi_s}."
        elif c == "ama-11":
            ref = f"{_strip_end_dot(bib_a)}. {stitle}. In: *{ctitle}*. {year}:{pages}.{doi_s}"
        elif c == "vancouver-2024":
            city_s = f" {city};" if city else ""
            ref = f"{_strip_end_dot(bib_a)}. {stitle}. In: {ctitle};{city_s} {year}. p. {pages}."
        else:
            city_s = f", {city}" if city else ""
            ref = f"{bib_a} ({year}) '{stitle}', *{ctitle}*{city_s}, pp. {pages}."
        return _cite_out(spec, ref, paren, narr, fn, sn)

    def format_web_preprint(self, spec: EditionSpec, source_kind: str, authors: list[AuthorRec], year: int, title: str, site: str, url_or_id: str, access_dt: date | None, dynamic: bool, report_num: str, ref_num: int) -> dict[str, Any]:
        c = spec.code
        bib_a = self.format_bib_authors(spec, authors)
        stitle, ttitle = _to_sentence_case(title), _to_title_case(title)
        paren, narr, _ = self.format_intext_single(spec, authors, year, ref_num=ref_num)
        fn: str | None = None

        # Normalize arXiv / preprint ID
        is_arxiv = source_kind == "preprint" and (
            url_or_id.lower().startswith("arxiv:") or url_or_id.lower().startswith("https://arxiv.org/abs/")
            or url_or_id.lower().startswith("http://arxiv.org/abs/")
            or (len(url_or_id) >= 5 and _ascii_digits(url_or_id[:4]) and url_or_id[4] == ".")
        )
        if is_arxiv:
            aid = url_or_id
            if "arxiv.org/abs/" in aid.lower():
                aid = aid.split("/abs/", 1)[1].strip()
            elif aid.lower().startswith("arxiv:"):
                aid = aid[6:].strip()
            url = f"https://arxiv.org/abs/{aid}"
            arxiv_tag = f"arXiv:{aid}"
        else:
            url = url_or_id
            arxiv_tag = ""

        # MLA 8 strips http(s):// from URLs
        mla8_url = url[8:] if url.startswith("https://") else (url[7:] if url.startswith("http://") else url)
        access_included = False
        rep_s = f" (Report No. {report_num})" if (source_kind == "report" and report_num) else ""

        if c in ("apa-7", "apa-6"):
            if source_kind == "preprint":
                tag = f" {arxiv_tag}." if arxiv_tag else ""
                ref = f"{_strip_end_dot(bib_a)}. ({year}). {stitle}. *{site}*.{tag} {url}"
            else:
                if dynamic and access_dt is not None:
                    access_included = True
                    dt_s = f"{MONTH_FULL[access_dt.month]} {access_dt.day}, {access_dt.year}"
                    ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}*{rep_s}. {site}. Retrieved {dt_s}, from {url}"
                else:
                    ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}*{rep_s}. {site}. {url}"
        elif c in ("mla-9", "mla-8"):
            u_use = url if c == "mla-9" else mla8_url
            acc_s = ""
            if access_dt is not None:
                access_included = True
                acc_s = f" Accessed {access_dt.day} {MONTH_ABBR[access_dt.month]} {access_dt.year}."
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" *{site}*, {year}, {u_use}.{acc_s}"
        elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
            acc_s = ""
            if access_dt is not None and (dynamic or c != "chicago-18-nb"):
                access_included = True
                acc_s = f" Accessed {MONTH_FULL[access_dt.month]} {access_dt.day}, {access_dt.year}."
            ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" {site}, {year}.{acc_s} {url}."
            fn = f"{self.format_note_authors(authors)}, \"{ttitle},\" {site}, {year}, {url}."
        elif c in ("chicago-18-ad", "chicago-17-ad"):
            acc_s = ""
            if access_dt is not None and dynamic:
                access_included = True
                acc_s = f" Accessed {MONTH_FULL[access_dt.month]} {access_dt.day}, {access_dt.year}."
            ref = f"{_strip_end_dot(bib_a)}. {year}. \"{ttitle}.\" {site}.{acc_s} {url}."
        elif c == "ieee-2023":
            if is_arxiv:
                ref = f"[{ref_num}] {bib_a}, \"{stitle},\" {year}, {arxiv_tag}. [Online]. Available: {url}"
            else:
                acc_s = ""
                if access_dt is not None:
                    access_included = True
                    acc_s = f" (accessed {MONTH_ABBR[access_dt.month]} {access_dt.day}, {access_dt.year})."
                ref = f"[{ref_num}] {bib_a}, \"{stitle},\" {site}, {year}. [Online]. Available: {url}{acc_s}"
        elif c in ("ama-11", "vancouver-2024"):
            acc_s = ""
            if access_dt is not None:
                access_included = True
                acc_s = f" Accessed {MONTH_FULL[access_dt.month]} {access_dt.day}, {access_dt.year}."
            ref = f"{_strip_end_dot(bib_a)}. {stitle}. {site}. {year}.{acc_s} {url}"
        else:  # harvard-12
            acc_s = ""
            if access_dt is not None:
                access_included = True
                acc_s = f" (Accessed: {access_dt.day} {MONTH_FULL[access_dt.month]} {access_dt.year})."
            ref = f"{bib_a} ({year}) *{ttitle}*. Available at: {url}{acc_s}"

        return _cite_out(spec, ref, paren, narr, fn, include_sn=False, extra={"access_date_included": access_included})


ENGINE = CitationEngine()


def _compress_ranges(nums: list[int], style_code: str) -> str:
    uniq = sorted(set(nums))
    runs: list[tuple[int, int]] = []
    start = prev = uniq[0]
    for x in uniq[1:]:
        if x == prev + 1:
            prev = x
        else:
            runs.append((start, prev))
            start = prev = x
    runs.append((start, prev))

    if style_code == "ieee-2023":
        parts: list[str] = []
        for a, b in runs:
            if b - a >= 2:
                parts.append(f"[{a}]-[{b}]")
            elif b == a + 1:
                parts.append(f"[{a}], [{b}]")
            else:
                parts.append(f"[{a}]")
        return ", ".join(parts)

    parts = []
    for a, b in runs:
        if b - a >= 2:
            parts.append(f"{a}-{b}")
        elif b == a + 1:
            parts.append(f"{a},{b}")
        else:
            parts.append(str(a))
    joined = ",".join(parts)
    if style_code == "ama-11":
        return f"^{joined}"
    return f"({joined})"


def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _need(tid, list(REQ_MAP[tid]))
    if type(payload) is not dict:
        return _err(tid, "bad_shape")
    allowed = ALLOW_MAP[tid]
    for k in payload:
        if k not in allowed:
            return _err(tid, "bad_shape")
    miss = [k for k in REQ_MAP[tid] if k not in payload]
    if miss:
        return _need(tid, miss)
    return None


def _h_journal(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None: return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None: return _err(tid, "bad_author")
    year, title, journal = _clean_int(d["year"], 1450, 2100), _clean_text(d["title"], 260), _clean_text(d["journal"], 200)
    volume = _clean_text(str(d["volume"]) if type(d["volume"]) is int else d["volume"], 20) if type(d["volume"]) in (str, int) and type(d["volume"]) is not bool else None
    pages = _clean_text(d["pages"], 40)
    iss_r = d.get("issue", "")
    issue = _clean_text(str(iss_r) if type(iss_r) is int else iss_r, 20, allow_empty=True) if type(iss_r) in (str, int) and type(iss_r) is not bool else None
    doi_raw, month = _clean_text(d.get("doi", ""), 120, allow_empty=True), _clean_text(d.get("month", ""), 20, allow_empty=True)
    page_cited, ref_num = _clean_scalar_text(d.get("page_cited", ""), 20, allow_empty=True), _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, journal, volume, pages, issue, doi_raw, month, page_cited, ref_num): return _err(tid, "bad_input")
    doi = _norm_doi(doi_raw)
    if doi is None: return _err(tid, "bad_input")
    return {"task_id": tid, "status": "valid", **ENGINE.format_journal(spec, authors, year, title, journal, volume, pages, issue, doi, month, ref_num, page_cited)}


def _h_book(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None: return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None: return _err(tid, "bad_author")
    year, title, publisher = _clean_int(d["year"], 1450, 2100), _clean_text(d["title"], 260), _clean_text(d["publisher"], 160)
    city, edition = _clean_text(d.get("city", ""), 80, allow_empty=True), _clean_edition(d.get("edition", ""))
    doi_raw, page_cited, ref_num = _clean_text(d.get("doi", ""), 120, allow_empty=True), _clean_scalar_text(d.get("page_cited", ""), 20, allow_empty=True), _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, publisher, city, edition, doi_raw, page_cited, ref_num): return _err(tid, "bad_input")
    doi = _norm_doi(doi_raw)
    if doi is None: return _err(tid, "bad_input")
    return {"task_id": tid, "status": "valid", **ENGINE.format_book(spec, authors, year, title, publisher, city, edition, doi, ref_num, page_cited)}


def _h_chapter(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None: return _err(tid, "bad_style")
    authors, editors = _parse_authors(d["authors"]), _parse_authors(d["editors"])
    if authors is None or editors is None: return _err(tid, "bad_author")
    year, ch_t, bk_t = _clean_int(d["year"], 1450, 2100), _clean_text(d["chapter_title"], 260), _clean_text(d["book_title"], 260)
    pages, publisher, city = _clean_text(d["pages"], 40), _clean_text(d["publisher"], 160), _clean_text(d.get("city", ""), 80, allow_empty=True)
    doi_raw, page_cited, ref_num = _clean_text(d.get("doi", ""), 120, allow_empty=True), _clean_scalar_text(d.get("page_cited", ""), 20, allow_empty=True), _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, ch_t, bk_t, pages, publisher, city, doi_raw, page_cited, ref_num): return _err(tid, "bad_input")
    doi = _norm_doi(doi_raw)
    if doi is None: return _err(tid, "bad_input")
    return {"task_id": tid, "status": "valid", **ENGINE.format_chapter(spec, authors, year, ch_t, editors, bk_t, pages, publisher, city, doi, ref_num, page_cited)}


def _h_conference(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None: return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None: return _err(tid, "bad_author")
    year, title, conf, pages = _clean_int(d["year"], 1450, 2100), _clean_text(d["title"], 260), _clean_text(d["conference"], 220), _clean_text(d["pages"], 40)
    city, publisher = _clean_text(d.get("city", ""), 80, allow_empty=True), _clean_text(d.get("publisher", ""), 120, allow_empty=True)
    doi_raw, ref_num = _clean_text(d.get("doi", ""), 120, allow_empty=True), _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, conf, pages, city, publisher, doi_raw, ref_num): return _err(tid, "bad_input")
    doi = _norm_doi(doi_raw)
    if doi is None: return _err(tid, "bad_input")
    return {"task_id": tid, "status": "valid", **ENGINE.format_conference(spec, authors, year, title, conf, pages, city, publisher, doi, ref_num)}


def _h_web_preprint(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None:
        return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None:
        return _err(tid, "bad_author")
    kind = _clean_text(d["source_kind"], 20)
    if kind not in ("website", "report", "preprint"):
        return _err(tid, "bad_input")
    year = _clean_int(d["year"], 1900, 2100)
    title = _clean_text(d["title"], 260)
    site = _clean_text(d["site_or_server"], 160)
    url_or_id = _clean_text(d["url_or_id"], 260)
    dynamic = _clean_bool(d.get("dynamic", False))
    report_num = _clean_text(d.get("report_num", ""), 40, allow_empty=True)
    ref_num = _clean_int(d.get("ref_num", 1), 1, 999)
    acc_raw = d.get("access_date", "")
    access_dt: date | None = None
    if acc_raw != "":
        access_dt = _parse_iso_date(acc_raw)
        if access_dt is None:
            return _err(tid, "bad_input")
    if None in (year, title, site, url_or_id, dynamic, report_num, ref_num):
        return _err(tid, "bad_input")
    res = ENGINE.format_web_preprint(spec, kind, authors, year, title, site, url_or_id, access_dt, dynamic, report_num, ref_num)
    return {"task_id": tid, "status": "valid", **res}


def _h_intext(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None:
        return _err(tid, "bad_style")
    raw = _clean_text(d["entries"], 1000)
    if raw is None:
        return _err(tid, "bad_input")
    items = [p.strip() for p in raw.split("|")]
    if not items or any(not p for p in items):
        return _err(tid, "bad_input")

    parsed: list[tuple[list[AuthorRec], int, str, str, int]] = []
    for item in items:
        segs = item.split("~")
        if len(segs) != 5:
            return _err(tid, "bad_input")
        a_s, y_s, pg_s, m_s, n_s = [x.strip() for x in segs]
        auths = _parse_authors(a_s)
        if auths is None:
            return _err(tid, "bad_author")
        if not _ascii_digits(y_s) or not (1450 <= int(y_s) <= 2100):
            return _err(tid, "bad_input")
        yr = int(y_s)
        pg = "" if pg_s in ("", "-") else pg_s
        if m_s not in ("first", "subsequent"):
            return _err(tid, "bad_input")
        if not _ascii_digits(n_s) or not (0 <= int(n_s) <= 999):
            return _err(tid, "bad_input")
        rnum = int(n_s)
        if spec.system == "numbered" and rnum < 1:
            return _err(tid, "bad_input")
        parsed.append((auths, yr, pg, m_s, rnum))

    if spec.system == "numbered":
        nums = [x[4] for x in parsed]
        paren = _compress_ranges(nums, spec.code)
        narr_parts: list[str] = []
        any_etal = False
        for auths, yr, pg, ment, rnum in parsed:
            _, nr, et = ENGINE.format_intext_single(spec, auths, yr, pg, ment, rnum)
            narr_parts.append(nr)
            any_etal = any_etal or et
        return {
            "task_id": tid,
            "status": "valid",
            "resolved_edition": spec.label,
            "canonical_style": spec.code,
            "parenthetical": paren,
            "narrative": "; ".join(narr_parts),
            "citation_count": len(parsed),
            "etal_applied": any_etal,
        }

    # Author-year / author-page styles: sort alphabetically for APA multi-source parenthetical
    work_list = list(parsed)
    if spec.code in ("apa-7", "apa-6") and len(work_list) > 1:
        work_list.sort(key=lambda r: (r[0][0].last.lower(), r[1]))
    inners: list[str] = []
    narrs: list[str] = []
    any_etal = False
    for auths, yr, pg, ment, rnum in work_list:
        pr, nr, et = ENGINE.format_intext_single(spec, auths, yr, pg, ment, rnum)
        inners.append(pr[1:-1])
        narrs.append(nr)
        any_etal = any_etal or et
    return {
        "task_id": tid,
        "status": "valid",
        "resolved_edition": spec.label,
        "canonical_style": spec.code,
        "parenthetical": "(" + "; ".join(inners) + ")",
        "narrative": "; ".join(narrs),
        "citation_count": len(parsed),
        "etal_applied": any_etal,
    }


def _h_migrate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    s_from, s_to = _resolve_style(d["from_edition"]), _resolve_style(d["to_edition"])
    if s_from is None or s_to is None: return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None: return _err(tid, "bad_author")
    stype = _clean_text(d["source_type"], 20)
    if stype not in ("journal", "book"): return _err(tid, "bad_input")
    year, title, venue = _clean_int(d["year"], 1450, 2100), _clean_text(d["title"], 260), _clean_text(d["venue"], 200)
    city = _clean_text(d.get("city", ""), 80, allow_empty=True)
    vol_raw, iss_raw = d.get("volume", ""), d.get("issue", "")
    volume = _clean_text(str(vol_raw) if type(vol_raw) is int else vol_raw, 20, allow_empty=True) if type(vol_raw) in (str, int) and type(vol_raw) is not bool else None
    issue = _clean_text(str(iss_raw) if type(iss_raw) is int else iss_raw, 20, allow_empty=True) if type(iss_raw) in (str, int) and type(iss_raw) is not bool else None
    pages, doi_raw = _clean_text(d.get("pages", ""), 40, allow_empty=True), _clean_text(d.get("doi", ""), 120, allow_empty=True)
    mention, ref_num = _clean_text(d.get("mention", "first"), 20), _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, venue, city, volume, issue, pages, doi_raw, mention, ref_num) or mention not in ("first", "subsequent"):
        return _err(tid, "bad_input")
    doi = _norm_doi(doi_raw)
    if doi is None or (stype == "journal" and (not volume or not pages)): return _err(tid, "bad_input")
    if stype == "journal":
        b_res = ENGINE.format_journal(s_from, authors, year, title, venue, volume, pages, issue, doi, "", ref_num)
        a_res = ENGINE.format_journal(s_to, authors, year, title, venue, volume, pages, issue, doi, "", ref_num)
    else:
        b_res = ENGINE.format_book(s_from, authors, year, title, venue, city, "", doi, ref_num)
        a_res = ENGINE.format_book(s_to, authors, year, title, venue, city, "", doi, ref_num)
    it_b, _, et_b = ENGINE.format_intext_single(s_from, authors, year, mention=mention, ref_num=ref_num)
    it_a, _, et_a = ENGINE.format_intext_single(s_to, authors, year, mention=mention, ref_num=ref_num)
    changes: list[str] = []
    if s_from.code == "apa-6" and s_to.code == "apa-7":
        if stype == "book" and city: changes.append("apa_6_to_7_city_dropped")
        if doi: changes.append("apa_6_to_7_doi_url_format")
        if 3 <= len(authors) <= 5 and mention == "first": changes.append("apa_6_to_7_etal_first_mention_3plus")
        if 8 <= len(authors) <= 20: changes.append("apa_6_to_7_bib_author_cap_expanded_to_20")
    elif s_from.code in ("chicago-17-nb", "chicago-17-ad") and s_to.code in ("chicago-18-nb", "chicago-18-ad"):
        if stype == "book" and city and year >= 1900: changes.append("chicago_17_to_18_city_dropped_1900plus")
        if 7 <= len(authors) <= 10: changes.append("chicago_17_to_18_bib_etal_threshold_7plus")
    elif s_from.code == "mla-8" and s_to.code == "mla-9" and doi:
        changes.append("mla_8_to_9_doi_https_added")
    if s_from.system != s_to.system: changes.append("citation_system_changed")
    if s_from.doi_prefix != s_to.doi_prefix and doi and not any("doi" in x for x in changes): changes.append("doi_prefix_changed")
    if et_b != et_a and not any("etal" in x for x in changes): changes.append("intext_etal_rule_changed")
    if b_res["reference"] != a_res["reference"] and not changes: changes.append("reference_punctuation_and_format_changed")
    return {"task_id": tid, "status": "valid", "resolved_from": s_from.label, "resolved_to": s_to.label, "before": b_res["reference"], "after": a_res["reference"], "in_text_before": it_b, "in_text_after": it_a, "rule_changes": sorted(set(changes))}


def _h_resolve(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["query"])
    if spec is None:
        return _err(tid, "bad_style")
    return {
        "task_id": tid,
        "status": "valid",
        "canonical_style": spec.code,
        "resolved_edition": spec.label,
        "edition_year": spec.year,
        "citation_system": spec.system,
        "in_text_etal_threshold": spec.intext_etal,
        "bib_etal_threshold": spec.bib_etal,
        "book_city_rule": spec.city_rule,
        "doi_prefix": spec.doi_prefix,
    }


def _h_thesis(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None:
        return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None:
        return _err(tid, "bad_author")
    year = _clean_int(d["year"], 1450, 2100)
    title = _clean_text(d["title"], 260)
    degree = _clean_text(d["degree"], 20)
    inst = _clean_text(d["institution"], 160)
    published = _clean_bool(d["published"])
    db_url = _clean_text(d.get("database_or_url", ""), 200, allow_empty=True)
    city = _clean_text(d.get("city", ""), 80, allow_empty=True)
    ref_num = _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, degree, inst, published, db_url, city, ref_num) or degree not in ("doctoral", "masters"):
        return _err(tid, "bad_input")

    c = spec.code
    bib_a = ENGINE.format_bib_authors(spec, authors)
    stitle = _to_sentence_case(title)
    ttitle = _to_title_case(title)
    paren, narr, _ = ENGINE.format_intext_single(spec, authors, year, ref_num=ref_num)
    fn: str | None = None
    deg_apa = "Doctoral dissertation" if degree == "doctoral" else "Master's thesis"
    deg_chi = "PhD diss." if degree == "doctoral" else "master's thesis"
    deg_ieee = "Ph.D. dissertation" if degree == "doctoral" else "M.S. thesis"

    if c in ("apa-7", "apa-6"):
        if published:
            src_s = f" {db_url}." if db_url else ""
            ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}* [{deg_apa}, {inst}].{src_s}"
        else:
            ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}* [Unpublished {deg_apa.lower()}]. {inst}."
    elif c in ("mla-9", "mla-8"):
        db_s = f", {db_url}" if (published and db_url) else ""
        ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*. {year}. {inst}, {deg_apa}{db_s}."
    elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        db_s = f" {db_url}." if (published and db_url) else ""
        ref = f"{_strip_end_dot(bib_a)}. \"{ttitle}.\" {deg_chi}, {inst}, {year}.{db_s}"
        fn = f"{ENGINE.format_note_authors(authors)}, \"{ttitle}\" ({deg_chi}, {inst}, {year})."
    elif c in ("chicago-18-ad", "chicago-17-ad"):
        ref = f"{_strip_end_dot(bib_a)}. {year}. \"{ttitle}.\" {deg_chi}, {inst}."
    elif c == "ieee-2023":
        city_s = f", {city}" if city else ""
        ref = f"[{ref_num}] {bib_a}, \"{stitle},\" {deg_ieee}, {inst}{city_s}, {year}."
    elif c in ("ama-11", "vancouver-2024"):
        ref = f"{_strip_end_dot(bib_a)}. {stitle} [{deg_apa.lower()}]. {inst}; {year}."
    else:  # harvard-12
        deg_h = "PhD thesis" if degree == "doctoral" else "Master's dissertation"
        ref = f"{bib_a} ({year}) *{ttitle}*. {deg_h}. {inst}."

    return {"task_id": tid, "status": "valid", **_cite_out(spec, ref, paren, narr, fn, include_sn=False)}


def _h_dataset_software(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    spec = _resolve_style(d["style"])
    if spec is None:
        return _err(tid, "bad_style")
    authors = _parse_authors(d["authors"])
    if authors is None:
        return _err(tid, "bad_author")
    kind = _clean_text(d["kind"], 20)
    if kind not in ("dataset", "software"):
        return _err(tid, "bad_input")
    year = _clean_int(d["year"], 1950, 2100)
    title = _clean_text(d["title"], 260)
    version = _clean_scalar_text(d["version"], 40)
    repo = _clean_text(d["repository"], 160)
    url_or_doi = _clean_text(d["url_or_doi"], 260)
    ref_num = _clean_int(d.get("ref_num", 1), 1, 999)
    if None in (year, title, version, repo, url_or_doi, ref_num):
        return _err(tid, "bad_input")

    c = spec.code
    bib_a = ENGINE.format_bib_authors(spec, authors)
    stitle = _to_sentence_case(title)
    ttitle = _to_title_case(title)
    paren, narr, _ = ENGINE.format_intext_single(spec, authors, year, ref_num=ref_num)
    fn: str | None = None
    apa_tag = "Data set" if kind == "dataset" else "Computer software"
    url = f"https://doi.org/{url_or_doi}" if url_or_doi.startswith("10.") else url_or_doi

    if c in ("apa-7", "apa-6"):
        ref = f"{_strip_end_dot(bib_a)}. ({year}). *{stitle}* (Version {version}) [{apa_tag}]. {repo}. {url}"
    elif c in ("mla-9", "mla-8"):
        u_use = url if c == "mla-9" else (url[8:] if url.startswith("https://") else url)
        ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*. Version {version}, {repo}, {year}, {u_use}."
    elif c in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ref = f"{_strip_end_dot(bib_a)}. *{ttitle}*. Version {version}. {repo}, {year}. {url}."
        fn = f"{ENGINE.format_note_authors(authors)}, *{ttitle}*, version {version} ({repo}, {year}), {url}."
    elif c in ("chicago-18-ad", "chicago-17-ad"):
        ref = f"{_strip_end_dot(bib_a)}. {year}. *{ttitle}*. Version {version}. {repo}. {url}."
    elif c == "ieee-2023":
        ref = f"[{ref_num}] {bib_a}, \"{stitle},\" Version {version}, {repo}, {year}. [Online]. Available: {url}"
    elif c in ("ama-11", "vancouver-2024"):
        ref = f"{_strip_end_dot(bib_a)}. {stitle} [{kind}]. Version {version}. {repo}; {year}. {url}"
    else:  # harvard-12
        ref = f"{bib_a} ({year}) *{ttitle}* (Version {version}) [{apa_tag}]. Available at: {url}."

    return {"task_id": tid, "status": "valid", **_cite_out(spec, ref, paren, narr, fn, include_sn=False)}


HANDLERS = {
    "acad-cite-journal": _h_journal,
    "acad-cite-book": _h_book,
    "acad-cite-chapter": _h_chapter,
    "acad-cite-conference": _h_conference,
    "acad-cite-web-preprint": _h_web_preprint,
    "acad-cite-intext": _h_intext,
    "acad-cite-edition-migrate": _h_migrate,
    "acad-cite-edition-resolve": _h_resolve,
    "acad-cite-thesis": _h_thesis,
    "acad-cite-dataset-software": _h_dataset_software,
}


def render(text: str) -> str:
    obj = _json_load_strict(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"FIX: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
