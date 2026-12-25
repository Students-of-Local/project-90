#!/usr/bin/env python3
"""Clean-room independent verifier for academic-citation-format."""
from __future__ import annotations

import argparse
from datetime import date as _dt_date
import json
import math as _m
from pathlib import Path
import re
from typing import Any


TITLE_TO_TASK: dict[str, str] = {
    "Journal article metadata to edition-pinned citation & note formats": "acad-cite-journal",
    "Authored book details to edition-pinned citation with publisher-city rule": "acad-cite-book",
    "Edited book chapter metadata to edition-pinned academic reference": "acad-cite-chapter",
    "Conference proceedings paper details to edition-pinned academic reference": "acad-cite-conference",
    "Website, report, or preprint details to edition-pinned academic reference": "acad-cite-web-preprint",
    "In-text citation batch to edition-pinned parenthetical & compressed ranges": "acad-cite-intext",
    "Citation metadata migration across academic style manuals and editions": "acad-cite-edition-migrate",
    "Academic style query to canonical pinned edition metadata and rules": "acad-cite-edition-resolve",
    "Dissertation or thesis record to edition-pinned academic reference": "acad-cite-thesis",
    "Research dataset or software package details to edition-pinned reference": "acad-cite-dataset-software",
}

STYLE_META: dict[str, dict[str, Any]] = {
    "apa-7": {"label": "APA 7th Edition (2020)", "yr": 2020, "sys": "author-date", "it_et": 3, "bib_et": 21, "city": "omitted", "doi": "https://doi.org/"},
    "apa-6": {"label": "APA 6th Edition (2010)", "yr": 2010, "sys": "author-date", "it_et": 6, "bib_et": 8, "city": "included", "doi": "doi:"},
    "mla-9": {"label": "MLA 9th Edition (2021)", "yr": 2021, "sys": "author-page", "it_et": 3, "bib_et": 3, "city": "omitted", "doi": "https://doi.org/"},
    "mla-8": {"label": "MLA 8th Edition (2016)", "yr": 2016, "sys": "author-page", "it_et": 3, "bib_et": 3, "city": "omitted", "doi": "doi.org/"},
    "chicago-18-nb": {"label": "Chicago 18th Edition Notes-Bibliography (2024)", "yr": 2024, "sys": "notes-bibliography", "it_et": 4, "bib_et": 7, "city": "pre_1900_only", "doi": "https://doi.org/"},
    "chicago-18-ad": {"label": "Chicago 18th Edition Author-Date (2024)", "yr": 2024, "sys": "author-date", "it_et": 4, "bib_et": 7, "city": "pre_1900_only", "doi": "https://doi.org/"},
    "chicago-17-nb": {"label": "Chicago 17th Edition Notes-Bibliography (2017)", "yr": 2017, "sys": "notes-bibliography", "it_et": 4, "bib_et": 11, "city": "included", "doi": "https://doi.org/"},
    "chicago-17-ad": {"label": "Chicago 17th Edition Author-Date (2017)", "yr": 2017, "sys": "author-date", "it_et": 4, "bib_et": 11, "city": "included", "doi": "https://doi.org/"},
    "ieee-2023": {"label": "IEEE (2023)", "yr": 2023, "sys": "numbered", "it_et": 7, "bib_et": 7, "city": "included", "doi": "doi: "},
    "ama-11": {"label": "AMA 11th Edition (2020)", "yr": 2020, "sys": "numbered", "it_et": 7, "bib_et": 7, "city": "omitted", "doi": "doi:"},
    "vancouver-2024": {"label": "Vancouver / ICMJE (2024)", "yr": 2024, "sys": "numbered", "it_et": 7, "bib_et": 7, "city": "included", "doi": "doi:"},
    "harvard-12": {"label": "Harvard Cite Them Right 12th (2022)", "yr": 2022, "sys": "author-date", "it_et": 4, "bib_et": 4, "city": "included", "doi": "https://doi.org/"},
    "turabian-9": {"label": "Turabian 9th Edition (2018)", "yr": 2018, "sys": "notes-bibliography", "it_et": 4, "bib_et": 11, "city": "included", "doi": "https://doi.org/"},
}

ALIAS_MAP: dict[str, str] = {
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

SMALL_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into",
    "nor", "of", "on", "onto", "or", "per", "so", "the", "to", "up", "via", "yet",
}

FULL_MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
SHORT_MONTH_NAMES = [
    "", "Jan.", "Feb.", "Mar.", "Apr.", "May", "June",
    "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.",
]
IEEE_MON = {
    "jan": "Jan.", "january": "Jan.", "feb": "Feb.", "february": "Feb.",
    "mar": "Mar.", "march": "Mar.", "apr": "Apr.", "april": "Apr.",
    "may": "May", "jun": "June", "june": "June", "jul": "July", "july": "July",
    "aug": "Aug.", "august": "Aug.", "sep": "Sept.", "sept": "Sept.", "september": "Sept.",
    "oct": "Oct.", "october": "Oct.", "nov": "Nov.", "november": "Nov.",
    "dec": "Dec.", "december": "Dec.",
}

REQUIRED_BY_WF: dict[str, list[str]] = {
    "acad-cite-journal": ["authors", "journal", "pages", "style", "title", "volume", "year"],
    "acad-cite-book": ["authors", "publisher", "style", "title", "year"],
    "acad-cite-chapter": ["authors", "book_title", "chapter_title", "editors", "pages", "publisher", "style", "year"],
    "acad-cite-conference": ["authors", "conference", "pages", "style", "title", "year"],
    "acad-cite-web-preprint": ["authors", "site_or_server", "source_kind", "style", "title", "url_or_id", "year"],
    "acad-cite-intext": ["entries", "style"],
    "acad-cite-edition-migrate": ["authors", "from_edition", "source_type", "title", "to_edition", "venue", "year"],
    "acad-cite-edition-resolve": ["query"],
    "acad-cite-thesis": ["authors", "degree", "institution", "published", "style", "title", "year"],
    "acad-cite-dataset-software": ["authors", "kind", "repository", "style", "title", "url_or_doi", "version", "year"],
}

OPTIONAL_BY_WF: dict[str, set[str]] = {
    "acad-cite-journal": {"doi", "issue", "month", "page_cited", "ref_num"},
    "acad-cite-book": {"city", "doi", "edition", "page_cited", "ref_num"},
    "acad-cite-chapter": {"city", "doi", "page_cited", "ref_num"},
    "acad-cite-conference": {"city", "doi", "publisher", "ref_num"},
    "acad-cite-web-preprint": {"access_date", "dynamic", "ref_num", "report_num"},
    "acad-cite-intext": set(),
    "acad-cite-edition-migrate": {"city", "doi", "issue", "mention", "pages", "ref_num", "volume"},
    "acad-cite-edition-resolve": set(),
    "acad-cite-thesis": {"city", "database_or_url", "ref_num"},
    "acad-cite-dataset-software": {"ref_num"},
}


def _loads_clean(src: str) -> Any:
    def _hook(items: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: dict[str, Any] = {}
        for key, val in items:
            if key in seen:
                raise ValueError("dup")
            seen[key] = val
        return seen

    def _bad_c(tok: str) -> Any:
        raise ValueError(tok)

    return json.loads(src, object_pairs_hook=_hook, parse_constant=_bad_c)


def _deep_same(lhs: Any, rhs: Any) -> bool:
    if type(lhs) is not type(rhs):
        return False
    if isinstance(lhs, dict):
        if len(lhs) != len(rhs):
            return False
        for k, v in lhs.items():
            if k not in rhs or not _deep_same(v, rhs[k]):
                return False
        return True
    if isinstance(lhs, list):
        if len(lhs) != len(rhs):
            return False
        return all(_deep_same(a, b) for a, b in zip(lhs, rhs))
    return lhs == rhs


def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads_clean(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?[0-9]+", st):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload)."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads_clean(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]
    payload: dict[str, Any] = {}
    for ln in body:
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
    return tid, payload


_parse_memo = _parse_messy_memo


def _valid_ascii_str(val: Any, max_len: int = 320, blank_ok: bool = False) -> str | None:
    if not isinstance(val, str):
        return None
    if len(val) > max_len:
        return None
    if val == "":
        return "" if blank_ok else None
    if val.strip() != val:
        return None
    if not all(32 <= ord(c) < 127 for c in val):
        return None
    return val


def _valid_int_range(val: Any, low: int, high: int) -> int | None:
    if isinstance(val, bool) or not isinstance(val, int):
        return None
    return val if low <= val <= high else None


def _valid_str_or_int(val: Any, max_len: int = 20, blank_ok: bool = False) -> str | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return _valid_ascii_str(str(val), max_len, blank_ok=blank_ok)
    return _valid_ascii_str(val, max_len, blank_ok=blank_ok)


def _valid_str_or_num(val: Any, max_len: int = 40, blank_ok: bool = False) -> str | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return _valid_ascii_str(str(val), max_len, blank_ok=blank_ok)
    if isinstance(val, float):
        if not _m.isfinite(val):
            return None
        return _valid_ascii_str(str(val), max_len, blank_ok=blank_ok)
    return _valid_ascii_str(val, max_len, blank_ok=blank_ok)


def _valid_edition_str(val: Any) -> str | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        if val < 1 or val > 99:
            return None
        rem = val % 100
        if 11 <= rem <= 13:
            tail = "th"
        elif val % 10 == 1:
            tail = "st"
        elif val % 10 == 2:
            tail = "nd"
        elif val % 10 == 3:
            tail = "rd"
        else:
            tail = "th"
        return f"{val}{tail}"
    return _valid_ascii_str(val, 24, blank_ok=True)


def _lookup_edition(query: Any) -> tuple[str, dict[str, Any]] | None:
    txt = _valid_ascii_str(query, 64)
    if txt is None:
        return None
    tokens = re.findall(r"[a-z0-9]+", txt.lower())
    if not tokens:
        return None
    joined = "-".join(tokens)
    if joined in ALIAS_MAP:
        cid = ALIAS_MAP[joined]
        return cid, STYLE_META[cid]
    pruned = [t for t in tokens if t not in {"edition", "ed", "style", "format", "manual", "version", "bibliography", "and"}]
    joined2 = "-".join(pruned)
    if joined2 in ALIAS_MAP:
        cid = ALIAS_MAP[joined2]
        return cid, STYLE_META[cid]
    return None


def _split_authors(raw: Any) -> list[dict[str, Any]] | None:
    txt = _valid_ascii_str(raw, 800)
    if txt is None:
        return None
    recs: list[dict[str, Any]] = []
    for entry in txt.split(";"):
        piece = entry.strip()
        if not piece or piece.count(",") != 1:
            return None
        surname, given = [x.strip() for x in piece.split(",", 1)]
        if not surname or not given:
            return None
        inits: list[str] = []
        for word in given.split():
            w = word.strip(".")
            letters = [ch for ch in w if ch.isalpha() and ch.isascii()]
            if not w or not letters:
                return None
            inits.append(letters[0].upper())
        recs.append({"last": surname, "given": given, "inits": inits})
    return recs if recs else None


def _clean_doi(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return ""
    s = re.sub(r"^(?:https?://doi\.org/|doi\.org/|doi:)\s*", "", s, flags=re.IGNORECASE)
    if not re.fullmatch(r"10\.[0-9]{4,}/\S+", s):
        return None
    return s


def _parse_ymd(val: Any) -> _dt_date | None:
    s = _valid_ascii_str(val, 10)
    if s is None or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        return None
    y, m, d = int(s[:4]), int(s[5:7]), int(s[8:10])
    if y < 1900 or y > 2100:
        return None
    try:
        return _dt_date(y, m, d)
    except ValueError:
        return None


def _keep_case_word(w: str) -> bool:
    alpha = [c for c in w if c.isalpha() and c.isascii()]
    if len(alpha) >= 2 and all(c.isupper() for c in alpha):
        return True
    return any(c.isupper() and c.isascii() for c in w[1:])


def _case_word(w: str, capitalize: bool) -> str:
    if not w or _keep_case_word(w):
        return w
    if "-" in w:
        parts = w.split("-")
        res = []
        for idx, p in enumerate(parts):
            if not p or _keep_case_word(p):
                res.append(p)
            elif capitalize and (idx == 0 or p.lower() not in SMALL_WORDS):
                res.append(p[0].upper() + p[1:].lower())
            else:
                res.append(p.lower())
        return "-".join(res)
    if not capitalize:
        return w.lower()
    for i, ch in enumerate(w):
        if ch.isalpha() and ch.isascii():
            return w[:i] + ch.upper() + w[i + 1:].lower()
    return w


def _sent_case(text: str) -> str:
    toks = text.split()
    res = []
    start = True
    for w in toks:
        res.append(_case_word(w, start))
        start = w.endswith((":", "?", "!"))
    return " ".join(res)


def _title_case(text: str) -> str:
    toks = text.split()
    res = []
    start = True
    last_i = len(toks) - 1
    for i, w in enumerate(toks):
        core = w.strip(".,;:!?\"'()[]").lower()
        cap = start or i == last_i or (core not in SMALL_WORDS)
        res.append(_case_word(w, cap))
        start = w.endswith((":", "?", "!"))
    return " ".join(res)


def _brief_title(text: str) -> str:
    head = text.split(":", 1)[0].strip()
    words = _title_case(head).split()
    return " ".join(words[:4])


def _author_fmt(a: dict[str, Any], style: str) -> str:
    if style == "apa":
        return f"{a['last']}, {' '.join(i + '.' for i in a['inits'])}"
    if style == "harv":
        return f"{a['last']}, {''.join(i + '.' for i in a['inits'])}"
    if style == "ieee":
        return f"{' '.join(i + '.' for i in a['inits'])} {a['last']}"
    if style == "med":
        return f"{a['last']} {''.join(a['inits'])}"
    if style == "lf":
        return f"{a['last']}, {a['given']}"
    return f"{a['given']} {a['last']}"


def _bib_authors(cid: str, auths: list[dict[str, Any]]) -> str:
    cnt = len(auths)
    if cid in ("apa-7", "apa-6"):
        cap, keep = (20, 19) if cid == "apa-7" else (7, 6)
        xs = [_author_fmt(a, "apa") for a in auths]
        if cnt == 1:
            return xs[0]
        if cnt <= cap:
            return ", ".join(xs[:-1]) + ", & " + xs[-1]
        return ", ".join(xs[:keep]) + ", ... " + xs[-1]
    if cid in ("mla-9", "mla-8"):
        if cnt == 1:
            return _author_fmt(auths[0], "lf")
        if cnt == 2:
            return f"{_author_fmt(auths[0], 'lf')}, and {_author_fmt(auths[1], 'fl')}"
        return f"{_author_fmt(auths[0], 'lf')}, et al."
    if cid in ("chicago-18-nb", "chicago-18-ad", "chicago-17-nb", "chicago-17-ad", "turabian-9"):
        if cnt == 1:
            return _author_fmt(auths[0], "lf")
        if cnt == 2:
            return f"{_author_fmt(auths[0], 'lf')}, and {_author_fmt(auths[1], 'fl')}"
        lim, cut = (7, 3) if cid.startswith("chicago-18") else (11, 7)
        if cnt >= lim:
            xs = [_author_fmt(auths[0], "lf")] + [_author_fmt(a, "fl") for a in auths[1:cut]]
            return ", ".join(xs) + ", et al."
        xs = [_author_fmt(auths[0], "lf")] + [_author_fmt(a, "fl") for a in auths[1:-1]]
        return ", ".join(xs) + ", and " + _author_fmt(auths[-1], "fl")
    if cid == "ieee-2023":
        xs = [_author_fmt(a, "ieee") for a in auths]
        if cnt == 1:
            return xs[0]
        if cnt == 2:
            return f"{xs[0]} and {xs[1]}"
        if cnt <= 6:
            return ", ".join(xs[:-1]) + ", and " + xs[-1]
        return f"{xs[0]} et al."
    if cid in ("ama-11", "vancouver-2024"):
        xs = [_author_fmt(a, "med") for a in auths]
        if cnt <= 6:
            return ", ".join(xs)
        cut = 3 if cid == "ama-11" else 6
        return ", ".join(xs[:cut]) + ", et al"
    xs = [_author_fmt(a, "harv") for a in auths]
    if cnt == 1:
        return xs[0]
    if cnt == 2:
        return f"{xs[0]} and {xs[1]}"
    if cnt == 3:
        return f"{xs[0]}, {xs[1]} and {xs[2]}"
    return f"{xs[0]} et al."


def _note_authors(auths: list[dict[str, Any]], short: bool = False) -> str:
    cnt = len(auths)
    vals = [a["last"] if short else _author_fmt(a, "fl") for a in auths]
    if cnt == 1:
        return vals[0]
    if cnt == 2:
        return f"{vals[0]} and {vals[1]}"
    if cnt == 3:
        return f"{vals[0]}, {vals[1]}, and {vals[2]}"
    return f"{vals[0]} et al."


def _intext_one(cid: str, auths: list[dict[str, Any]], yr: int, pg: str = "", ment: str = "first", num: int = 1) -> tuple[str, str, bool]:
    cnt = len(auths)
    lasts = [a["last"] for a in auths]
    if cid in ("ieee-2023", "ama-11", "vancouver-2024"):
        who = f"{lasts[0]} et al." if cnt >= 3 else (f"{lasts[0]} and {lasts[1]}" if cnt == 2 else lasts[0])
        if cid == "ieee-2023":
            return f"[{num}]", f"{who} [{num}]", cnt >= 3
        if cid == "ama-11":
            return f"^{num}", f"{who}^{num}", cnt >= 3
        return f"({num})", f"{who} ({num})", cnt >= 3
    if cid == "apa-7":
        et = cnt >= 3
        pa = lasts[0] if cnt == 1 else (f"{lasts[0]} & {lasts[1]}" if cnt == 2 else f"{lasts[0]} et al.")
        na = lasts[0] if cnt == 1 else (f"{lasts[0]} and {lasts[1]}" if cnt == 2 else f"{lasts[0]} et al.")
        loc = f", p. {pg}" if pg else ""
        return f"({pa}, {yr}{loc})", f"{na} ({yr}{loc})", et
    if cid == "apa-6":
        if cnt == 1:
            pa = na = lasts[0]; et = False
        elif cnt == 2:
            pa, na, et = f"{lasts[0]} & {lasts[1]}", f"{lasts[0]} and {lasts[1]}", False
        elif cnt <= 5 and ment == "first":
            pa = ", ".join(lasts[:-1]) + ", & " + lasts[-1]
            na = ", ".join(lasts[:-1]) + ", and " + lasts[-1]
            et = False
        else:
            pa = na = f"{lasts[0]} et al."; et = True
        loc = f", p. {pg}" if pg else ""
        return f"({pa}, {yr}{loc})", f"{na} ({yr}{loc})", et
    if cid in ("mla-9", "mla-8"):
        et = cnt >= 3
        who = lasts[0] if cnt == 1 else (f"{lasts[0]} and {lasts[1]}" if cnt == 2 else f"{lasts[0]} et al.")
        return (f"({who} {pg})" if pg else f"({who})"), (f"{who} ({pg})" if pg else who), et
    if cid == "harvard-12":
        et = cnt >= 4
        if cnt == 1:
            who = lasts[0]
        elif cnt == 2:
            who = f"{lasts[0]} and {lasts[1]}"
        elif cnt == 3:
            who = f"{lasts[0]}, {lasts[1]} and {lasts[2]}"
        else:
            who = f"{lasts[0]} et al."
        loc = f", p. {pg}" if pg else ""
        return f"({who}, {yr}{loc})", f"{who} ({yr}{loc})", et
    # Chicago AD, NB, Turabian
    et = cnt >= 4
    who = _note_authors(auths, short=True)
    loc = f", {pg}" if pg else ""
    return f"({who} {yr}{loc})", f"{who} ({yr}{loc})", et


def _trim_dot(s: str) -> str:
    return s.removesuffix(".")


def _build_journal(cid: str, meta: dict[str, Any], auths: list[dict[str, Any]], yr: int, title: str, journal: str, vol: str, pages: str, issue: str, doi: str, month: str, rnum: int, pc: str) -> dict[str, Any]:
    ba = _bib_authors(cid, auths)
    st, tt, jt = _sent_case(title), _title_case(title), _title_case(journal)
    itp, itn, _ = _intext_one(cid, auths, yr, pc, "first", rnum)
    fn = sn = None
    if cid in ("apa-7", "apa-6"):
        vi = f"*{vol}*({issue})" if issue else f"*{vol}*"
        ds = (f" https://doi.org/{doi}" if cid == "apa-7" else f" doi:{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. ({yr}). {st}. *{jt}*, {vi}, {pages}.{ds}"
    elif cid in ("mla-9", "mla-8"):
        vi = f"vol. {vol}, no. {issue}" if issue else f"vol. {vol}"
        ds = (f", https://doi.org/{doi}" if cid == "mla-9" else f", doi.org/{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. \"{tt}.\" *{jt}*, {vi}, {yr}, pp. {pages}{ds}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        vi = f"{vol}, no. {issue}" if issue else vol
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. \"{tt}.\" *{jt}* {vi} ({yr}): {pages}.{ds}"
        fdoi = f", https://doi.org/{doi}" if doi else ""
        fn = f"{_note_authors(auths)}, \"{tt},\" *{jt}* {vi} ({yr}): {pc or pages}{fdoi}."
        sn = f"{_note_authors(auths, True)}, \"{_brief_title(title)},\" {pc or pages}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        vi = f"{vol} ({issue})" if issue else vol
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. {yr}. \"{tt}.\" *{jt}* {vi}: {pages}.{ds}"
    elif cid == "ieee-2023":
        vi = f"vol. {vol}, no. {issue}" if issue else f"vol. {vol}"
        mt = IEEE_MON.get(month.lower(), month) if month else ""
        dt = f"{mt} {yr}" if mt else str(yr)
        ds = f", doi: {doi}" if doi else ""
        ref = f"[{rnum}] {ba}, \"{st},\" *{jt}*, {vi}, pp. {pages}, {dt}{ds}."
    elif cid == "ama-11":
        vi = f"{vol}({issue})" if issue else vol
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. {st}. *{jt}*. {yr};{vi}:{pages}.{ds}"
    elif cid == "vancouver-2024":
        vi = f"{vol}({issue})" if issue else vol
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. {st}. {jt}. {yr};{vi}:{pages}.{ds}"
    else:
        vi = f"{vol}({issue})" if issue else vol
        ds = f" Available at: https://doi.org/{doi}." if doi else ""
        ref = f"{ba} ({yr}) '{st}', *{jt}*, {vi}, pp. {pages}.{ds}"
    return {"resolved_edition": meta["label"], "canonical_style": cid, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn, "short_note": sn}


def _build_book(cid: str, meta: dict[str, Any], auths: list[dict[str, Any]], yr: int, title: str, pub: str, city: str, ed: str, doi: str, rnum: int, pc: str) -> dict[str, Any]:
    ba = _bib_authors(cid, auths)
    st, tt = _sent_case(title), _title_case(title)
    itp, itn, _ = _intext_one(cid, auths, yr, pc, "first", rnum)
    fn = sn = None
    has_city = bool(city) and (meta["city"] == "included" or (meta["city"] == "pre_1900_only" and yr < 1900))
    pb = f"{city}: {pub}" if has_city else pub
    if cid in ("apa-7", "apa-6"):
        es = f" ({ed} ed.)" if ed else ""
        ds = (f" https://doi.org/{doi}" if cid == "apa-7" else f" doi:{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. ({yr}). *{st}*{es}. {pb}.{ds}"
    elif cid in ("mla-9", "mla-8"):
        es = f" {ed} ed.," if ed else ""
        ds = (f", https://doi.org/{doi}" if cid == "mla-9" else f", doi.org/{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. *{tt}*.{es} {pub}, {yr}{ds}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        es = f" {ed} ed." if ed else ""
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. *{tt}*.{es} {pb}, {yr}.{ds}"
        efn = f", {ed} ed." if ed else ""
        pfn = f", {pc}" if pc else ""
        dfn = f", https://doi.org/{doi}" if doi else ""
        fn = f"{_note_authors(auths)}, *{tt}*{efn} ({pb}, {yr}){pfn}{dfn}."
        sn = f"{_note_authors(auths, True)}, *{_brief_title(title)}*{pfn}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        es = f" {ed} ed." if ed else ""
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. {yr}. *{tt}*.{es} {pb}.{ds}"
    elif cid == "ieee-2023":
        es = f", {ed} ed." if ed else ""
        ds = f", doi: {doi}" if doi else ""
        ref = f"[{rnum}] {ba}, *{tt}*{es}. {pb}, {yr}{ds}."
    elif cid == "ama-11":
        es = f" {ed} ed." if ed else ""
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. *{tt}*.{es} {pub}; {yr}.{ds}"
    elif cid == "vancouver-2024":
        es = f" {ed} ed." if ed else ""
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. {st}.{es} {pb}; {yr}.{ds}"
    else:
        es = f" {ed} edn." if ed else ""
        ds = f" Available at: https://doi.org/{doi}." if doi else ""
        ref = f"{ba} ({yr}) *{tt}*.{es} {pb}.{ds}"
    return {"resolved_edition": meta["label"], "canonical_style": cid, "city_included": has_city, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn, "short_note": sn}


def _v_journal(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    jo = _valid_ascii_str(d["journal"], 200)
    vo = _valid_str_or_int(d["volume"], 20)
    pg = _valid_ascii_str(d["pages"], 40)
    is_s = _valid_str_or_int(d.get("issue", ""), 20, blank_ok=True)
    dr = _valid_ascii_str(d.get("doi", ""), 120, blank_ok=True)
    mo = _valid_ascii_str(d.get("month", ""), 20, blank_ok=True)
    pc = _valid_str_or_num(d.get("page_cited", ""), 20, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, jo, vo, pg, is_s, dr, mo, pc, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    doi = _clean_doi(dr)
    if doi is None:
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    res = _build_journal(st[0], st[1], au, yr, ti, jo, vo, pg, is_s, doi, mo, rn, pc)
    return {"task_id": tid, "status": "valid", **res}


def _v_book(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    pu = _valid_ascii_str(d["publisher"], 160)
    ci = _valid_ascii_str(d.get("city", ""), 80, blank_ok=True)
    ed = _valid_edition_str(d.get("edition", ""))
    dr = _valid_ascii_str(d.get("doi", ""), 120, blank_ok=True)
    pc = _valid_str_or_num(d.get("page_cited", ""), 20, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, pu, ci, ed, dr, pc, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    doi = _clean_doi(dr)
    if doi is None:
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    res = _build_book(st[0], st[1], au, yr, ti, pu, ci, ed, doi, rn, pc)
    return {"task_id": tid, "status": "valid", **res}


def _v_chapter(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au, ed = _split_authors(d["authors"]), _split_authors(d["editors"])
    if not au or not ed:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ct = _valid_ascii_str(d["chapter_title"], 260)
    bt = _valid_ascii_str(d["book_title"], 260)
    pg = _valid_ascii_str(d["pages"], 40)
    pu = _valid_ascii_str(d["publisher"], 160)
    ci = _valid_ascii_str(d.get("city", ""), 80, blank_ok=True)
    dr = _valid_ascii_str(d.get("doi", ""), 120, blank_ok=True)
    pc = _valid_str_or_num(d.get("page_cited", ""), 20, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ct, bt, pg, pu, ci, dr, pc, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    doi = _clean_doi(dr)
    if doi is None:
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    cid, meta = st
    ba = _bib_authors(cid, au)
    cs, ctt, bs, btt = _sent_case(ct), _title_case(ct), _sent_case(bt), _title_case(bt)
    itp, itn, _ = _intext_one(cid, au, yr, pc, "first", rn)
    fn = sn = None
    has_city = bool(ci) and (meta["city"] == "included" or (meta["city"] == "pre_1900_only" and yr < 1900))
    pb = f"{ci}: {pu}" if has_city else pu
    ed_full = _author_fmt(ed[0], "fl") if len(ed) == 1 else (f"{_author_fmt(ed[0], 'fl')} and {_author_fmt(ed[1], 'fl')}" if len(ed) == 2 else ", ".join(_author_fmt(x, "fl") for x in ed[:-1]) + ", and " + _author_fmt(ed[-1], "fl"))
    if cid in ("apa-7", "apa-6"):
        ea = [_author_fmt(x, "ieee") for x in ed]
        es = f"{ea[0]} (Ed.)" if len(ea) == 1 else (f"{ea[0]} & {ea[1]} (Eds.)" if len(ea) == 2 else ", ".join(ea[:-1]) + ", & " + ea[-1] + " (Eds.)")
        ds = (f" https://doi.org/{doi}" if cid == "apa-7" else f" doi:{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. ({yr}). {cs}. In {es}, *{bs}* (pp. {pg}). {pb}.{ds}"
    elif cid in ("mla-9", "mla-8"):
        ds = (f", https://doi.org/{doi}" if cid == "mla-9" else f", doi.org/{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. \"{ctt}.\" *{btt}*, edited by {ed_full}, {pu}, {yr}, pp. {pg}{ds}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. \"{ctt}.\" In *{btt}*, edited by {ed_full}, {pg}. {pb}, {yr}.{ds}"
        fn = f"{_note_authors(au)}, \"{ctt},\" in *{btt}*, ed. {ed_full} ({pb}, {yr}), {pc or pg}."
        sn = f"{_note_authors(au, True)}, \"{_brief_title(ct)},\" {pc or pg}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. {yr}. \"{ctt}.\" In *{btt}*, edited by {ed_full}, {pg}. {pb}.{ds}"
    elif cid == "ieee-2023":
        es = ", ".join(_author_fmt(x, "ieee") for x in ed)
        lbl = "Ed." if len(ed) == 1 else "Eds."
        ds = f", doi: {doi}" if doi else ""
        ref = f"[{rn}] {ba}, \"{cs},\" in *{btt}*, {es}, {lbl} {pb}, {yr}, pp. {pg}{ds}."
    elif cid == "ama-11":
        es = ", ".join(_author_fmt(x, "med") for x in ed)
        lbl = "ed" if len(ed) == 1 else "eds"
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. {cs}. In: {es}, {lbl}. *{btt}*. {pu}; {yr}:{pg}.{ds}"
    elif cid == "vancouver-2024":
        es = ", ".join(_author_fmt(x, "med") for x in ed)
        lbl = "editor" if len(ed) == 1 else "editors"
        ref = f"{_trim_dot(ba)}. {cs}. In: {es}, {lbl}. {bs}. {pb}; {yr}. p. {pg}."
    else:
        es = _bib_authors(cid, ed)
        lbl = "(ed.)" if len(ed) == 1 else "(eds)"
        ref = f"{ba} ({yr}) '{cs}', in {es} {lbl} *{btt}*. {pb}, pp. {pg}."
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn, "short_note": sn}


def _v_conference(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    cf = _valid_ascii_str(d["conference"], 220)
    pg = _valid_ascii_str(d["pages"], 40)
    ci = _valid_ascii_str(d.get("city", ""), 80, blank_ok=True)
    pu = _valid_ascii_str(d.get("publisher", ""), 120, blank_ok=True)
    dr = _valid_ascii_str(d.get("doi", ""), 120, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, cf, pg, ci, pu, dr, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    doi = _clean_doi(dr)
    if doi is None:
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    cid, meta = st
    ba = _bib_authors(cid, au)
    s_t, t_t, c_t = _sent_case(ti), _title_case(ti), _title_case(cf)
    itp, itn, _ = _intext_one(cid, au, yr, "", "first", rn)
    fn = sn = None
    if cid in ("apa-7", "apa-6"):
        ps = f" {pu}." if pu else ""
        ds = (f" https://doi.org/{doi}" if cid == "apa-7" else f" doi:{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. ({yr}). {s_t}. In *{c_t}* (pp. {pg}).{ps}{ds}"
    elif cid in ("mla-9", "mla-8"):
        ps = f" {pu}," if pu else ""
        ds = (f", https://doi.org/{doi}" if cid == "mla-9" else f", doi.org/{doi}") if doi else ""
        ref = f"{_trim_dot(ba)}. \"{t_t}.\" *{c_t}*,{ps} {yr}, pp. {pg}{ds}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ps = f" {pu}," if pu else ""
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. \"{t_t}.\" In *{c_t}*, {pg}.{ps} {yr}.{ds}"
        fn = f"{_note_authors(au)}, \"{t_t},\" in *{c_t}* ({yr}), {pg}."
        sn = f"{_note_authors(au, True)}, \"{_brief_title(ti)},\" {pg}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        ps = f" {pu}." if pu else ""
        ds = f" https://doi.org/{doi}." if doi else ""
        ref = f"{_trim_dot(ba)}. {yr}. \"{t_t}.\" In *{c_t}*, {pg}.{ps}{ds}"
    elif cid == "ieee-2023":
        cs = f", {ci}" if ci else ""
        ds = f", doi: {doi}" if doi else ""
        ref = f"[{rn}] {ba}, \"{s_t},\" in *Proc. {c_t}*{cs}, {yr}, pp. {pg}{ds}."
    elif cid == "ama-11":
        ds = f" doi:{doi}" if doi else ""
        ref = f"{_trim_dot(ba)}. {s_t}. In: *{c_t}*. {yr}:{pg}.{ds}"
    elif cid == "vancouver-2024":
        cs = f" {ci};" if ci else ""
        ref = f"{_trim_dot(ba)}. {s_t}. In: {c_t};{cs} {yr}. p. {pg}."
    else:
        cs = f", {ci}" if ci else ""
        ref = f"{ba} ({yr}) '{s_t}', *{c_t}*{cs}, pp. {pg}."
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn, "short_note": sn}


def _v_web_preprint(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    sk = _valid_ascii_str(d["source_kind"], 20)
    if sk not in ("website", "report", "preprint"):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    yr = _valid_int_range(d["year"], 1900, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    site = _valid_ascii_str(d["site_or_server"], 160)
    uid = _valid_ascii_str(d["url_or_id"], 260)
    dyn = d.get("dynamic", False)
    if not isinstance(dyn, bool):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    rno = _valid_ascii_str(d.get("report_num", ""), 40, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    acc_raw = d.get("access_date", "")
    adt = None
    if acc_raw != "":
        adt = _parse_ymd(acc_raw)
        if adt is None:
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    if any(x is None for x in (yr, ti, site, uid, rno, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    cid, meta = st
    ba = _bib_authors(cid, au)
    s_t, t_t = _sent_case(ti), _title_case(ti)
    itp, itn, _ = _intext_one(cid, au, yr, "", "first", rn)
    fn = None
    is_arx = sk == "preprint" and bool(re.match(r"^(?:arxiv:|https?://arxiv\.org/abs/|[0-9]{4}\.)", uid, re.IGNORECASE))
    if is_arx:
        aid = re.sub(r"^(?:arxiv:|https?://arxiv\.org/abs/)", "", uid, flags=re.IGNORECASE).strip()
        url = f"https://arxiv.org/abs/{aid}"
        atag = f"arXiv:{aid}"
    else:
        url, atag = uid, ""
    m8u = re.sub(r"^https?://", "", url)
    inc = False
    rs = f" (Report No. {rno})" if (sk == "report" and rno) else ""
    if cid in ("apa-7", "apa-6"):
        if sk == "preprint":
            tg = f" {atag}." if atag else ""
            ref = f"{_trim_dot(ba)}. ({yr}). {s_t}. *{site}*.{tg} {url}"
        elif dyn and adt is not None:
            inc = True
            ref = f"{_trim_dot(ba)}. ({yr}). *{s_t}*{rs}. {site}. Retrieved {FULL_MONTH_NAMES[adt.month]} {adt.day}, {adt.year}, from {url}"
        else:
            ref = f"{_trim_dot(ba)}. ({yr}). *{s_t}*{rs}. {site}. {url}"
    elif cid in ("mla-9", "mla-8"):
        uu = url if cid == "mla-9" else m8u
        ac = ""
        if adt is not None:
            inc = True
            ac = f" Accessed {adt.day} {SHORT_MONTH_NAMES[adt.month]} {adt.year}."
        ref = f"{_trim_dot(ba)}. \"{t_t}.\" *{site}*, {yr}, {uu}.{ac}"
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ac = ""
        if adt is not None and (dyn or cid != "chicago-18-nb"):
            inc = True
            ac = f" Accessed {FULL_MONTH_NAMES[adt.month]} {adt.day}, {adt.year}."
        ref = f"{_trim_dot(ba)}. \"{t_t}.\" {site}, {yr}.{ac} {url}."
        fn = f"{_note_authors(au)}, \"{t_t},\" {site}, {yr}, {url}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        ac = ""
        if adt is not None and dyn:
            inc = True
            ac = f" Accessed {FULL_MONTH_NAMES[adt.month]} {adt.day}, {adt.year}."
        ref = f"{_trim_dot(ba)}. {yr}. \"{t_t}.\" {site}.{ac} {url}."
    elif cid == "ieee-2023":
        if is_arx:
            ref = f"[{rn}] {ba}, \"{s_t},\" {yr}, {atag}. [Online]. Available: {url}"
        else:
            ac = ""
            if adt is not None:
                inc = True
                ac = f" (accessed {SHORT_MONTH_NAMES[adt.month]} {adt.day}, {adt.year})."
            ref = f"[{rn}] {ba}, \"{s_t},\" {site}, {yr}. [Online]. Available: {url}{ac}"
    elif cid in ("ama-11", "vancouver-2024"):
        ac = ""
        if adt is not None:
            inc = True
            ac = f" Accessed {FULL_MONTH_NAMES[adt.month]} {adt.day}, {adt.year}."
        ref = f"{_trim_dot(ba)}. {s_t}. {site}. {yr}.{ac} {url}"
    else:
        ac = ""
        if adt is not None:
            inc = True
            ac = f" (Accessed: {adt.day} {FULL_MONTH_NAMES[adt.month]} {adt.year})."
        ref = f"{ba} ({yr}) *{t_t}*. Available at: {url}{ac}"
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "access_date_included": inc, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn}


def _v_intext(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    cid, meta = st
    raw = _valid_ascii_str(d["entries"], 1000)
    if raw is None:
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    chunks = [x.strip() for x in raw.split("|")]
    if not chunks or any(not x for x in chunks):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    rows = []
    for ch in chunks:
        cols = [c.strip() for c in ch.split("~")]
        if len(cols) != 5:
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
        au = _split_authors(cols[0])
        if not au:
            return {"task_id": tid, "status": "invalid", "error": "bad_author"}
        if not re.fullmatch(r"[0-9]{4}", cols[1]) or not (1450 <= int(cols[1]) <= 2100):
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
        yr = int(cols[1])
        pg = "" if cols[2] in ("", "-") else cols[2]
        if cols[3] not in ("first", "subsequent"):
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
        if not re.fullmatch(r"[0-9]+", cols[4]) or int(cols[4]) > 999:
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
        rnum = int(cols[4])
        if meta["sys"] == "numbered" and rnum < 1:
            return {"task_id": tid, "status": "invalid", "error": "bad_input"}
        rows.append((au, yr, pg, cols[3], rnum))

    if meta["sys"] == "numbered":
        uniq = sorted({r[4] for r in rows})
        spans: list[list[int]] = []
        for x in uniq:
            if not spans or x != spans[-1][1] + 1:
                spans.append([x, x])
            else:
                spans[-1][1] = x
        if cid == "ieee-2023":
            segs = [f"[{a}]-[{b}]" if b - a >= 2 else (f"[{a}], [{b}]" if b == a + 1 else f"[{a}]") for a, b in spans]
            paren = ", ".join(segs)
        else:
            segs = [f"{a}-{b}" if b - a >= 2 else (f"{a},{b}" if b == a + 1 else str(a)) for a, b in spans]
            paren = f"^{','.join(segs)}" if cid == "ama-11" else f"({','.join(segs)})"
        narrs = []
        et_any = False
        for au, yr, pg, mn, rn in rows:
            _, nr, et = _intext_one(cid, au, yr, pg, mn, rn)
            narrs.append(nr)
            et_any = et_any or et
        return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "parenthetical": paren, "narrative": "; ".join(narrs), "citation_count": len(rows), "etal_applied": et_any}

    ordered = sorted(rows, key=lambda r: (r[0][0]["last"].lower(), r[1])) if (cid in ("apa-7", "apa-6") and len(rows) > 1) else rows
    inners, narrs = [], []
    et_any = False
    for au, yr, pg, mn, rn in ordered:
        pr, nr, et = _intext_one(cid, au, yr, pg, mn, rn)
        inners.append(pr[1:-1])
        narrs.append(nr)
        et_any = et_any or et
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "parenthetical": "(" + "; ".join(inners) + ")", "narrative": "; ".join(narrs), "citation_count": len(rows), "etal_applied": et_any}


def _v_migrate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sf, st = _lookup_edition(d["from_edition"]), _lookup_edition(d["to_edition"])
    if not sf or not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    kind = _valid_ascii_str(d["source_type"], 20)
    if kind not in ("journal", "book"):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    ve = _valid_ascii_str(d["venue"], 200)
    ci = _valid_ascii_str(d.get("city", ""), 80, blank_ok=True)
    vo = _valid_str_or_int(d.get("volume", ""), 20, blank_ok=True)
    is_s = _valid_str_or_int(d.get("issue", ""), 20, blank_ok=True)
    pg = _valid_ascii_str(d.get("pages", ""), 40, blank_ok=True)
    dr = _valid_ascii_str(d.get("doi", ""), 120, blank_ok=True)
    mn = _valid_ascii_str(d.get("mention", "first"), 20)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, ve, ci, vo, is_s, pg, dr, mn, rn)) or mn not in ("first", "subsequent"):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    doi = _clean_doi(dr)
    if doi is None or (kind == "journal" and (not vo or not pg)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    if kind == "journal":
        b = _build_journal(sf[0], sf[1], au, yr, ti, ve, vo, pg, is_s, doi, "", rn, "")
        a = _build_journal(st[0], st[1], au, yr, ti, ve, vo, pg, is_s, doi, "", rn, "")
    else:
        b = _build_book(sf[0], sf[1], au, yr, ti, ve, ci, "", doi, rn, "")
        a = _build_book(st[0], st[1], au, yr, ti, ve, ci, "", doi, rn, "")
    ib, _, eb = _intext_one(sf[0], au, yr, "", mn, rn)
    ia, _, ea = _intext_one(st[0], au, yr, "", mn, rn)
    chg: set[str] = set()
    if sf[0] == "apa-6" and st[0] == "apa-7":
        if kind == "book" and ci:
            chg.add("apa_6_to_7_city_dropped")
        if doi:
            chg.add("apa_6_to_7_doi_url_format")
        if 3 <= len(au) <= 5 and mn == "first":
            chg.add("apa_6_to_7_etal_first_mention_3plus")
        if 8 <= len(au) <= 20:
            chg.add("apa_6_to_7_bib_author_cap_expanded_to_20")
    elif sf[0] in ("chicago-17-nb", "chicago-17-ad") and st[0] in ("chicago-18-nb", "chicago-18-ad"):
        if kind == "book" and ci and yr >= 1900:
            chg.add("chicago_17_to_18_city_dropped_1900plus")
        if 7 <= len(au) <= 10:
            chg.add("chicago_17_to_18_bib_etal_threshold_7plus")
    elif sf[0] == "mla-8" and st[0] == "mla-9" and doi:
        chg.add("mla_8_to_9_doi_https_added")
    if sf[1]["sys"] != st[1]["sys"]:
        chg.add("citation_system_changed")
    if sf[1]["doi"] != st[1]["doi"] and doi and not any("doi" in c for c in chg):
        chg.add("doi_prefix_changed")
    if eb != ea and not any("etal" in c for c in chg):
        chg.add("intext_etal_rule_changed")
    if b["reference"] != a["reference"] and not chg:
        chg.add("reference_punctuation_and_format_changed")
    return {"task_id": tid, "status": "valid", "resolved_from": sf[1]["label"], "resolved_to": st[1]["label"], "before": b["reference"], "after": a["reference"], "in_text_before": ib, "in_text_after": ia, "rule_changes": sorted(chg)}


def _v_resolve(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["query"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    cid, m = st
    return {"task_id": tid, "status": "valid", "canonical_style": cid, "resolved_edition": m["label"], "edition_year": m["yr"], "citation_system": m["sys"], "in_text_etal_threshold": m["it_et"], "bib_etal_threshold": m["bib_et"], "book_city_rule": m["city"], "doi_prefix": m["doi"]}


def _v_thesis(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    yr = _valid_int_range(d["year"], 1450, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    deg = _valid_ascii_str(d["degree"], 20)
    inst = _valid_ascii_str(d["institution"], 160)
    pub = d["published"]
    if not isinstance(pub, bool):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    db = _valid_ascii_str(d.get("database_or_url", ""), 200, blank_ok=True)
    ci = _valid_ascii_str(d.get("city", ""), 80, blank_ok=True)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, deg, inst, db, ci, rn)) or deg not in ("doctoral", "masters"):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    cid, meta = st
    ba = _bib_authors(cid, au)
    s_t, t_t = _sent_case(ti), _title_case(ti)
    itp, itn, _ = _intext_one(cid, au, yr, "", "first", rn)
    fn = None
    d_apa = "Doctoral dissertation" if deg == "doctoral" else "Master's thesis"
    d_chi = "PhD diss." if deg == "doctoral" else "master's thesis"
    d_iee = "Ph.D. dissertation" if deg == "doctoral" else "M.S. thesis"
    if cid in ("apa-7", "apa-6"):
        if pub:
            ref = f"{_trim_dot(ba)}. ({yr}). *{s_t}* [{d_apa}, {inst}].{(' ' + db + '.') if db else ''}"
        else:
            ref = f"{_trim_dot(ba)}. ({yr}). *{s_t}* [Unpublished {d_apa.lower()}]. {inst}."
    elif cid in ("mla-9", "mla-8"):
        ref = f"{_trim_dot(ba)}. *{t_t}*. {yr}. {inst}, {d_apa}{(', ' + db) if (pub and db) else ''}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ref = f"{_trim_dot(ba)}. \"{t_t}.\" {d_chi}, {inst}, {yr}.{(' ' + db + '.') if (pub and db) else ''}"
        fn = f"{_note_authors(au)}, \"{t_t}\" ({d_chi}, {inst}, {yr})."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        ref = f"{_trim_dot(ba)}. {yr}. \"{t_t}.\" {d_chi}, {inst}."
    elif cid == "ieee-2023":
        ref = f"[{rn}] {ba}, \"{s_t},\" {d_iee}, {inst}{(', ' + ci) if ci else ''}, {yr}."
    elif cid in ("ama-11", "vancouver-2024"):
        ref = f"{_trim_dot(ba)}. {s_t} [{d_apa.lower()}]. {inst}; {yr}."
    else:
        dh = "PhD thesis" if deg == "doctoral" else "Master's dissertation"
        ref = f"{ba} ({yr}) *{t_t}*. {dh}. {inst}."
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn}


def _v_dataset_software(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    st = _lookup_edition(d["style"])
    if not st:
        return {"task_id": tid, "status": "invalid", "error": "bad_style"}
    au = _split_authors(d["authors"])
    if not au:
        return {"task_id": tid, "status": "invalid", "error": "bad_author"}
    kd = _valid_ascii_str(d["kind"], 20)
    if kd not in ("dataset", "software"):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    yr = _valid_int_range(d["year"], 1950, 2100)
    ti = _valid_ascii_str(d["title"], 260)
    ver = _valid_str_or_num(d["version"], 40)
    rep = _valid_ascii_str(d["repository"], 160)
    uod = _valid_ascii_str(d["url_or_doi"], 260)
    rn = _valid_int_range(d.get("ref_num", 1), 1, 999)
    if any(x is None for x in (yr, ti, ver, rep, uod, rn)):
        return {"task_id": tid, "status": "invalid", "error": "bad_input"}
    cid, meta = st
    ba = _bib_authors(cid, au)
    s_t, t_t = _sent_case(ti), _title_case(ti)
    itp, itn, _ = _intext_one(cid, au, yr, "", "first", rn)
    fn = None
    tag = "Data set" if kd == "dataset" else "Computer software"
    url = f"https://doi.org/{uod}" if uod.startswith("10.") else uod
    if cid in ("apa-7", "apa-6"):
        ref = f"{_trim_dot(ba)}. ({yr}). *{s_t}* (Version {ver}) [{tag}]. {rep}. {url}"
    elif cid in ("mla-9", "mla-8"):
        uu = url if cid == "mla-9" else re.sub(r"^https://", "", url)
        ref = f"{_trim_dot(ba)}. *{t_t}*. Version {ver}, {rep}, {yr}, {uu}."
    elif cid in ("chicago-18-nb", "chicago-17-nb", "turabian-9"):
        ref = f"{_trim_dot(ba)}. *{t_t}*. Version {ver}. {rep}, {yr}. {url}."
        fn = f"{_note_authors(au)}, *{t_t}*, version {ver} ({rep}, {yr}), {url}."
    elif cid in ("chicago-18-ad", "chicago-17-ad"):
        ref = f"{_trim_dot(ba)}. {yr}. *{t_t}*. Version {ver}. {rep}. {url}."
    elif cid == "ieee-2023":
        ref = f"[{rn}] {ba}, \"{s_t},\" Version {ver}, {rep}, {yr}. [Online]. Available: {url}"
    elif cid in ("ama-11", "vancouver-2024"):
        ref = f"{_trim_dot(ba)}. {s_t} [{kd}]. Version {ver}. {rep}; {yr}. {url}"
    else:
        ref = f"{ba} ({yr}) *{t_t}* (Version {ver}) [{tag}]. Available at: {url}."
    return {"task_id": tid, "status": "valid", "resolved_edition": meta["label"], "canonical_style": cid, "reference": ref, "in_text_parenthetical": itp, "in_text_narrative": itn, "footnote": fn}


VERIFIERS = {
    "acad-cite-journal": _v_journal,
    "acad-cite-book": _v_book,
    "acad-cite-chapter": _v_chapter,
    "acad-cite-conference": _v_conference,
    "acad-cite-web-preprint": _v_web_preprint,
    "acad-cite-intext": _v_intext,
    "acad-cite-edition-migrate": _v_migrate,
    "acad-cite-edition-resolve": _v_resolve,
    "acad-cite-thesis": _v_thesis,
    "acad-cite-dataset-software": _v_dataset_software,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(REQUIRED_BY_WF[tid])}
    if type(payload) is not dict:
        return tid, {"task_id": tid, "status": "invalid", "error": "bad_shape"}
    valid_keys = set(REQUIRED_BY_WF[tid]) | OPTIONAL_BY_WF[tid]
    if any(k not in valid_keys for k in payload):
        return tid, {"task_id": tid, "status": "invalid", "error": "bad_shape"}
    missing = sorted(k for k in REQUIRED_BY_WF[tid] if k not in payload)
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return tid, VERIFIERS[tid](tid, payload)


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads_clean(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            if type(out.get("workflow")) is not str or out.get("workflow") not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow slug ({tid}) for this memo heading. Re-read the opening title line word-for-word and choose a different exact workflow slug from the mapping table."]
    if not _deep_same(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        if raw_pay is None:
            return ["FIX: memo has (no details provided). Emit fields as JSON null (not an empty object)."]
        if isinstance(raw_pay, dict) and not raw_pay:
            return ["FIX: memo has (empty submission). Emit fields as empty JSON object {}."]
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong container type.{cnt_hint} Copy only the exact bullet keys from the memo."]
        if out.get("status") == "needs_more_data" and (exp.get("status") != "needs_more_data" or len(out.get("missing", [])) > len(exp.get("missing", []))):
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every bullet line verbatim (including null, empty, or unfamiliar values)."]
        if out.get("status") == "valid" and exp.get("status") == "needs_more_data":
            return [f"FIX: extra bullet invented or unquoted null was quoted as a string.{cnt_hint} Emit only the memo bullets and keep unquoted null as JSON null."]
        if out.get("status") == "invalid" and exp.get("status") == "valid":
            ec = out.get("error")
            if ec == "bad_input":
                return [f"FIX: validation error (bad_input), usually from quoting an unquoted integer, decimal, or boolean as a string, or altering a date/code/URL.{cnt_hint} Unquoted numbers and booleans MUST be bare JSON numbers/booleans, not quoted strings."]
            if ec == "bad_author":
                return [f"FIX: validation error (bad_author), meaning a name list bullet was altered or split.{cnt_hint} Copy every name bullet verbatim as one plain JSON string."]
            return [f"FIX: validation error ({ec}) from altered bullet value or JSON type.{cnt_hint} Copy every bullet value verbatim with exact JSON types."]
        if out.get("status") == "valid" and exp.get("status") == "invalid":
            has_col = isinstance(raw_pay, dict) and any(isinstance(v, (list, dict)) for v in raw_pay.values())
            if has_col:
                return [f"FIX: an unquoted JSON array or object bullet was wrapped in string quotes.{cnt_hint} Keep [...] as a JSON array and {{...}} as a JSON object."]
            return [f"FIX: a bullet value or JSON type was silently auto-corrected (such as fixing malformed text, converting a quoted string into a boolean, or changing an unquoted boolean/number type).{cnt_hint} Copy every bullet verbatim with exact JSON types."]
        if out.get("status") == "valid" and exp.get("status") == "valid":
            if (out.get("canonical_style") != exp.get("canonical_style")
                or out.get("resolved_from") != exp.get("resolved_from")
                or out.get("resolved_to") != exp.get("resolved_to")):
                return [f"FIX: the edition/format bullet disagrees with the memo.{cnt_hint} Copy every bullet string verbatim."]
            if "city_included" in exp and out.get("city_included") != exp.get("city_included"):
                return [f"FIX: optional location bullet or integer bullet disagrees with the memo.{cnt_hint} Include every memo bullet verbatim with exact JSON types."]
            if "access_date_included" in exp and out.get("access_date_included") != exp.get("access_date_included"):
                return [f"FIX: boolean flag or date bullet disagrees with the memo.{cnt_hint} Keep unquoted booleans as JSON true/false and copy every bullet verbatim."]
            if "citation_count" in exp and out.get("citation_count") != exp.get("citation_count"):
                return [f"FIX: pipe-delimited batch bullet count disagrees with the memo.{cnt_hint} Copy the entire batch bullet verbatim as one single string."]
            if out.get("in_text_parenthetical") != exp.get("in_text_parenthetical"):
                return [f"FIX: name, numeric, or locator bullet disagrees with the memo.{cnt_hint} Copy every bullet verbatim with exact JSON types."]
            if "reference" in exp and out.get("reference") != exp.get("reference"):
                return [f"FIX: a text, label, venue, or multi-dot version bullet was altered or truncated (for example, keep trailing .0 and exact multi-dot strings like 1.2.0 as strings).{cnt_hint} Copy every bullet value verbatim character-for-character."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value character-for-character with exact JSON types."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads_clean(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _deep_same(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
