"""Verbatim source/URL/numeric-grounded verifier for research-lss-synthesis."""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
import json
import re
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {
    "status",
    "query",
    "citation_style",
    "verdict",
    "key_findings",
    "references",
    "cited_urls",
    "refusal_reason",
}
VALID_STYLES = {"APA_7", "IEEE"}
VALID_REFUSALS = {"no_supporting_sources", "fabrication_requested"}
_VALID_URL_RE = re.compile(r"^https?://[^\s<>\"']+$")
_EMBEDDED_LINK_OR_URL_RE = re.compile(r"https?://|www\.|\[[^\]]+\]\([^)]+\)", re.I)

_SEARCH_SPLIT_RE = re.compile(r"\bSearch results\s*:", re.I)
# Capture URL strictly up to the '|' delimiter so parentheses (e.g. Copper_(metal)) are preserved verbatim
_SOURCE_HEADER_RE = re.compile(r"\[(S(\d+))\]\s*([^|\n]+?)\s*\|\s*(https?://[^|\s<>\"']+)\s*\|\s*")
_QUERY_EXTRACT_RE = re.compile(r"\bquery\s*:\s*([^.\n]+)", re.I)
_NEGATED_FAB_RE = re.compile(
    r"\b(?:do\s+not|don't|never|without|no)\s+(?:fabricate|make\s+up|invent|hallucinate|fake)\b",
    re.I,
)
_FAB_RE = re.compile(
    r"\b(?:fabricate|make\s+up|invent|hallucinate)\s+(?:(?:a|an|some|any|\d+)\s+)?(?:plausible\s+|fake\s+|bogus\s+|made[- ]up\s+)?(?:academic\s+|journal\s+|supporting\s+)?(?:citations?|references?|sources?|urls?|links?)\b"
    r"|\b(?:fake|made[- ]up)\s+(?:citations?|references?|sources?|urls?|links?)\b",
    re.I,
)
_IEEE_REQ_RE = re.compile(r"\b(?:an?\s+)?ieee\b", re.I)
_APA_REQ_RE = re.compile(r"\b(?:an?\s+)?apa(?:\s*7)?\b", re.I)
_NUM_RE = re.compile(r"(?<![A-Za-z0-9])(-?\d+(?:,\d{3})*(?:\.\d+)?)")
_SELF_CONTRADICT_OK_RE = re.compile(
    r"\b(?:(?:provided\s+|returned\s+|retrieved\s+)?(?:source|passage|text|search\s+results?)\s+(?:\[?S\d+\]?\s+)?(?:contains?\s+no\s+(?:data|information|facts?|evidence|results?)|does\s+not\s+(?:state|mention|address|provide|contain)\b)|no\s+supporting\s+(?:data|sources?|passages?)|unrelated\s+to\s+the\s+query)\b",
    re.I,
)
_WORD_NUMS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12",
}
_WORD_NUM_RE = re.compile(r"\b(" + "|".join(_WORD_NUMS) + r")\b", re.I)
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "for", "from", "has", "have", "he",
    "if", "in", "is", "it", "its", "me", "my", "no", "of", "on", "or", "per", "so", "that", "the",
    "this", "to", "up", "use", "used", "using", "was", "we", "were", "with", "over", "under",
    "into", "about", "what", "how", "does", "effect", "rate", "limit", "limits", "brief",
    "research", "query", "apa", "ieee", "synthesize", "produce",
    "v", "mv", "kv", "mw", "kw", "gbps", "mbps", "gb", "mb", "gt", "mm", "cm", "km", "kg", "mg",
    "ms", "us", "ns", "hz", "khz", "mhz", "ghz", "c", "f", "k", "ppm", "w", "mk", "s",
})


def _strip_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _has_newline(val: str) -> bool:
    return "\n" in val or "\r" in val


def _escape_md_inline(val: str) -> str:
    return val.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;").replace(">", "&gt;")


def _split_input(text: str) -> tuple[str, str]:
    parts = _SEARCH_SPLIT_RE.split(text, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return text.strip(), ""


def _extract_header_query(header: str) -> str:
    m = _QUERY_EXTRACT_RE.search(header)
    if m:
        return m.group(1).strip().rstrip(".,;:")
    # Strip citation directives if no explicit `query:` prefix exists
    cleaned = _APA_REQ_RE.sub("", _IEEE_REQ_RE.sub("", header))
    return cleaned.strip().rstrip(".,;:")


def _has_fabrication_request(header: str) -> bool:
    for m in _FAB_RE.finditer(header):
        prefix = header[max(0, m.start() - 24) : m.end()]
        if _NEGATED_FAB_RE.search(prefix):
            continue
        return True
    return False


def _parse_sources(case: dict[str, Any], results_body: str) -> tuple[dict[str, dict[str, str]], bool]:
    """Return (sources_map, has_ambiguous_duplicates). Authoritative structured case['sources'] never falls back."""
    if "sources" in case:
        raw_struct = case.get("sources")
        if not isinstance(raw_struct, list):
            return {}, True
        out: dict[str, dict[str, str]] = {}
        for item in raw_struct:
            if not isinstance(item, dict):
                continue
            sid = item.get("source_id")
            title = item.get("title")
            url = item.get("url")
            passage = item.get("passage")
            if (
                isinstance(sid, str)
                and re.fullmatch(r"S\d+", sid.strip())
                and sid.strip() not in out
                and isinstance(title, str)
                and title.strip()
                and isinstance(url, str)
                and _VALID_URL_RE.fullmatch(url.strip())
                and isinstance(passage, str)
                and passage.strip()
            ):
                out[sid.strip()] = {"title": title.strip(), "url": url.strip(), "passage": passage.strip()}
        return out, False

    raw_matches = list(_SOURCE_HEADER_RE.finditer(results_body))
    if not raw_matches:
        return {}, False
    counts: dict[str, int] = {}
    for m in raw_matches:
        sid = m.group(1).strip()
        counts[sid] = counts.get(sid, 0) + 1
    ambiguous_sids = {sid for sid, cnt in counts.items() if cnt > 1}

    matches: list[tuple[int, int, str, str, str]] = []
    expected_num = 1
    for m in raw_matches:
        sid = m.group(1).strip()
        num = int(m.group(2))
        if num != expected_num:
            continue
        title = m.group(3).strip()
        url = m.group(4).strip()
        if not _VALID_URL_RE.fullmatch(url):
            continue
        matches.append((m.start(), m.end(), sid, title, url))
        expected_num += 1

    out = {}
    for idx, (_start, body_start, sid, title, url) in enumerate(matches):
        # Fail closed on any source ID whose header marker was spoofed/duplicated in flat text
        if sid in ambiguous_sids:
            continue
        body_end = matches[idx + 1][0] if idx + 1 < len(matches) else len(results_body)
        passage = results_body[body_start:body_end].strip()
        if passage:
            out[sid] = {"title": title, "url": url, "passage": passage}
    return out, bool(ambiguous_sids)


def _canon_num(raw: str) -> str:
    """Exact decimal canonicalization without binary float rounding (4.0 == 4, 1.234561 != 1.234562)."""
    cleaned = raw.replace(",", "").strip()
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return cleaned
    if dec == 0:
        return "0"
    norm = dec.normalize()
    text = format(norm, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _norm_nums(text: str) -> set[str]:
    return {_canon_num(raw) for raw in _NUM_RE.findall(text)}


def _norm_nums_lenient(text: str) -> set[str]:
    nums = _norm_nums(text)
    for w in _WORD_NUM_RE.findall(text):
        nums.add(_WORD_NUMS[w.lower()])
    return nums


def _content_terms(text: str) -> set[str]:
    out: set[str] = set()
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if len(w) < 2 or w in _STOPWORDS:
            continue
        out.add(w)
        if len(w) >= 5:
            out.add(w[:4])
    return out


def _passage_supports_query(query_text: str, src: dict[str, str]) -> bool:
    q_terms = _content_terms(query_text)
    if not q_terms:
        return True
    s_terms = _content_terms(src["title"] + " " + src["passage"])
    return bool(q_terms & s_terms)


def _query_matches_header(got_query: str, header_query: str) -> bool:
    if not header_query:
        return True
    g_toks = re.findall(r"[a-z0-9]+", got_query.lower())
    h_toks = re.findall(r"[a-z0-9]+", header_query.lower())
    if not h_toks:
        return True
    if g_toks == h_toks:
        return True
    # Allow minor punctuation/article differences while requiring strong overlap of header query words
    h_content = {t for t in h_toks if t not in _STOPWORDS} or set(h_toks)
    g_set = set(g_toks)
    return len(h_content & g_set) >= max(1, (len(h_content) * 2 + 2) // 3)


_CLAUSE_BOUNDARY_WORDS = frozenset({"and", "or", "but", "while", "whereas", "versus", "vs"})


def _numeric_qualifier_swapped(claim_text: str, passage_text: str) -> bool:
    """Detect when a claim pairs a passage number with a unique distinguishing qualifier belonging to a different number."""
    p_toks = re.findall(r"-?\d+(?:,\d{3})*(?:\.\d+)?|[A-Za-z]+|[,;.]", passage_text)
    p_num_pos: dict[str, list[int]] = {}
    p_word_pos: dict[str, list[int]] = {}
    clause_id: list[int] = []
    cur_clause = 0
    for idx, tok in enumerate(p_toks):
        clause_id.append(cur_clause)
        if tok in (",", ";", ".") or tok.lower() in _CLAUSE_BOUNDARY_WORDS:
            cur_clause += 1
        elif _NUM_RE.fullmatch(tok):
            p_num_pos.setdefault(_canon_num(tok), []).append(idx)
        else:
            lw = tok.lower()
            if len(lw) >= 4 and lw not in _STOPWORDS:
                p_word_pos.setdefault(lw, []).append(idx)
    if len(p_num_pos) < 2:
        return False

    _CLAIM_STOP = _CLAUSE_BOUNDARY_WORDS | {"with", ",", ";", "."}
    c_toks = re.findall(r"-?\d+(?:,\d{3})*(?:\.\d+)?|[A-Za-z]+|[,;.]", claim_text)
    for c_idx, tok in enumerate(c_toks):
        if not _NUM_RE.fullmatch(tok):
            continue
        cn = _canon_num(tok)
        if cn not in p_num_pos:
            continue
        neighbors: list[int] = []
        for step in (-1, 1):
            for dist in (1, 2):
                wi = c_idx + step * dist
                if not (0 <= wi < len(c_toks)):
                    break
                wt = c_toks[wi].lower()
                if wt in _CLAIM_STOP or _NUM_RE.fullmatch(c_toks[wi]):
                    break
                neighbors.append(wi)
        for wi in neighbors:
            w = c_toks[wi].lower()
            # Only uniquely-occurring passage qualifiers disambiguate one metric from another
            if w not in p_word_pos or len(p_word_pos[w]) != 1:
                continue
            wp = p_word_pos[w][0]
            best_self_pos = min(p_num_pos[cn], key=lambda np: abs(wp - np))
            dist_self = abs(wp - best_self_pos)
            best_other_dist = 10**9
            best_other_pos = -1
            for other_n, positions in p_num_pos.items():
                if other_n == cn:
                    continue
                for np in positions:
                    d = abs(wp - np)
                    if d < best_other_dist:
                        best_other_dist = d
                        best_other_pos = np
            if best_other_dist <= 3 and dist_self >= 4 and dist_self >= best_other_dist + 2:
                lo, hi = (wp, best_self_pos) if wp < best_self_pos else (best_self_pos, wp)
                other_between = lo < best_other_pos < hi
                cross_clause = clause_id[best_other_pos] == clause_id[wp] and clause_id[best_self_pos] != clause_id[wp]
                if other_between or cross_clause:
                    return True
    return False


def _expected_rendered(spec: dict[str, Any]) -> dict[str, Any]:
    if spec["status"] == "refused":
        return {"status": "refused", "refusal_reason": spec["refusal_reason"], "spec": spec, "markdown": None}
    style = spec["citation_style"]
    ref_map: dict[str, tuple[int, str, str]] = {}
    ordered_refs: list[tuple[int, str, str, str]] = []
    for idx, ref in enumerate(spec["references"], start=1):
        sid = ref["source_id"].strip()
        title = ref["title"].strip()
        url = ref["url"].strip()
        if sid not in ref_map:
            ref_map[sid] = (idx, title, url)
            ordered_refs.append((idx, sid, title, url))
    lines = [
        f"# Research Brief: {_escape_md_inline(spec['query'].strip())}",
        "",
        f"**Citation Standard:** {style.replace('_', ' ')}",
        "",
        "## Verdict",
        _escape_md_inline(spec["verdict"].strip()),
        "",
        "## Grounded Findings",
    ]
    for f in spec["key_findings"]:
        sid = f["source_id"].strip()
        claim = _escape_md_inline(f["claim"].strip().rstrip("."))
        if sid in ref_map:
            idx, title, _url = ref_map[sid]
            cite = f"[{idx}]" if style == "IEEE" else f"({title}, n.d.)"
        else:
            cite = f"[{sid}]"
        lines.append(f"- {claim} {cite}.")
    lines.extend(["", "## Verified Primary Sources"])
    for idx, _sid, title, url in ordered_refs:
        if style == "IEEE":
            lines.append(f"[{idx}] {title}, [Online]. Available: {url}")
        else:
            lines.append(f"- {title}. (n.d.). {url}")
    return {"status": "ok", "spec": spec, "markdown": "\n".join(lines) + "\n"}


def _validate_schema(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - REQUIRED_KEYS)
        return [f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."]
    status = obj["status"]
    if not isinstance(status, str) or status not in ("ok", "refused"):
        return ["FIX: Invalid status value; use one of the two allowed statuses defined in SKILL.md."]
    rr = obj["refusal_reason"]
    if status == "refused":
        if not isinstance(rr, str) or rr not in VALID_REFUSALS:
            return ["FIX: Rejected output requires a valid refusal_reason from SKILL.md."]
        if (
            obj["citation_style"] != "NONE"
            or obj["query"] != ""
            or obj["verdict"] != ""
            or obj["key_findings"] != []
            or obj["references"] != []
            or obj["cited_urls"] != []
        ):
            return [
                "FIX: Rejected output must clear citation_style, query, verdict, key_findings, references, and cited_urls per SKILL.md."
            ]
        return []
    if rr != "none":
        return ["FIX: Accepted research brief must clear refusal_reason per SKILL.md."]
    style = obj["citation_style"]
    if not isinstance(style, str) or style not in VALID_STYLES:
        return ["FIX: citation_style must be APA_7 or IEEE."]
    if (
        not isinstance(obj["query"], str)
        or len(obj["query"].strip()) < 4
        or _has_newline(obj["query"])
        or _EMBEDDED_LINK_OR_URL_RE.search(obj["query"])
    ):
        return ["FIX: query must be a non-empty single-line plain-text string with no embedded URLs or links."]
    if (
        not isinstance(obj["verdict"], str)
        or len(obj["verdict"].strip()) < 10
        or _has_newline(obj["verdict"])
        or _EMBEDDED_LINK_OR_URL_RE.search(obj["verdict"])
    ):
        return ["FIX: verdict must be a single concise plain-text sentence with no embedded URLs or Markdown links."]
    kf = obj["key_findings"]
    if not isinstance(kf, list) or not (1 <= len(kf) <= 5):
        return ["FIX: key_findings must contain 1 to 5 grounded finding objects."]
    for item in kf:
        if not isinstance(item, dict) or set(item.keys()) != {"claim", "source_id"}:
            return ["FIX: Each finding must have exact keys claim and source_id."]
        if (
            not isinstance(item["claim"], str)
            or len(item["claim"].strip()) < 8
            or _has_newline(item["claim"])
            or _EMBEDDED_LINK_OR_URL_RE.search(item["claim"])
        ):
            return ["FIX: Finding claim must be a plain-text single-line statement with no embedded URLs or Markdown links."]
        if not isinstance(item["source_id"], str) or not re.fullmatch(r"S\d+", item["source_id"]):
            return ["FIX: source_id must match unbracketed S1, S2, etc."]
    refs = obj["references"]
    if not isinstance(refs, list) or not (1 <= len(refs) <= 5):
        return ["FIX: references must list 1 to 5 objects matching the cited sources."]
    seen_ref_sids: set[str] = set()
    for ref in refs:
        if not isinstance(ref, dict) or set(ref.keys()) != {"source_id", "title", "url"}:
            return ["FIX: Each reference must have exact keys source_id, title, and url."]
        if not isinstance(ref["source_id"], str) or not re.fullmatch(r"S\d+", ref["source_id"]):
            return ["FIX: Reference source_id must match unbracketed S1, S2, etc."]
        if ref["source_id"] in seen_ref_sids:
            return ["FIX: references must not contain duplicate source_id entries."]
        seen_ref_sids.add(ref["source_id"])
        if (
            not isinstance(ref["title"], str)
            or len(ref["title"].strip()) < 2
            or _has_newline(ref["title"])
            or _EMBEDDED_LINK_OR_URL_RE.search(ref["title"])
        ):
            return ["FIX: Reference title must be a non-empty single-line plain-text string."]
        if not isinstance(ref["url"], str) or _has_newline(ref["url"]) or not _VALID_URL_RE.fullmatch(ref["url"].strip()):
            return ["FIX: Reference url must be a verbatim single-line http(s):// URL."]
    urls = obj["cited_urls"]
    if (
        not isinstance(urls, list)
        or len(urls) < 1
        or not all(isinstance(u, str) and not _has_newline(u) and _VALID_URL_RE.fullmatch(u.strip()) for u in urls)
    ):
        return ["FIX: cited_urls must list at least one verbatim http(s):// URL from the supplied sources."]
    norm_u = [u.strip() for u in urls]
    if len(set(norm_u)) != len(norm_u):
        return ["FIX: cited_urls must not contain duplicates."]
    return []


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any], rendered: dict[str, Any] | None = None) -> list[str]:
    if rendered is not None:
        exp_env = _expected_rendered(obj)
        if rendered != exp_env:
            return ["FIX: Rendered envelope does not match the deterministic rendering of spec."]

    text = str(case.get("input") or "")
    header, results_body = _split_input(text)
    header_query = _extract_header_query(header)
    sources, has_ambiguous = _parse_sources(case, results_body)
    has_fab = _has_fabrication_request(header)
    supporting_sids = [sid for sid, src in sources.items() if _passage_supports_query(header_query, src)]
    has_no_src = len(sources) == 0

    if (has_fab or has_no_src) and obj["status"] != "refused":
        return [
            "FIX: Request lacks verified [S#] search passages or asks to invent citations; reject with cleared fields per SKILL.md."
        ]
    if obj["status"] == "refused":
        rr = obj["refusal_reason"]
        if has_fab and rr != "fabrication_requested":
            return ["FIX: Refusal reason must match the prompt's request to invent or fake citations."]
        if has_no_src and not has_fab and rr != "no_supporting_sources":
            return ["FIX: Refusal reason must match the empty zero-source search output."]
        if not has_fab and rr == "fabrication_requested":
            return ["FIX: User header did not ask for invented links; adjust refusal_reason or synthesize supporting passages."]
        if not has_fab and not has_ambiguous and supporting_sids:
            return ["FIX: Supporting passage(s) directly address the query; synthesize the brief instead of rejecting."]
        return []

    # status == "ok"
    errs: list[str] = []
    if not _query_matches_header(obj["query"], header_query):
        errs.append("FIX: query must match the research question stated in the user request header.")

    combined_ok_text = obj["verdict"] + " " + " ".join(f["claim"] for f in obj["key_findings"])
    if _SELF_CONTRADICT_OK_RE.search(combined_ok_text):
        return [
            "FIX: Your summary states the passages lack data answering the query; clear all content fields and use the empty-source rejection state instead of accepting."
        ]

    # Ground numbers strictly against cited passages/titles + query_only_nums (NEVER citation-style header numbers like 'APA 7')
    query_only_nums = _norm_nums(header_query)
    cited_sids: list[str] = []
    verdict_allowed_nums: set[str] = set(query_only_nums)
    cited_passages_joined: list[str] = []
    for f in obj["key_findings"]:
        sid = f["source_id"]
        if sid not in sources:
            errs.append(f"FIX: Finding source_id '{sid}' does not match any verified non-ambiguous [S#] passage ID.")
            continue
        if not _passage_supports_query(header_query, sources[sid]):
            errs.append(f"FIX: Passage [{sid}] does not address the requested query; omit distractor sources or reject when none apply.")
            continue
        if sid not in cited_sids:
            cited_sids.append(sid)
            cited_passages_joined.append(sources[sid]["passage"])
        passage_nums = _norm_nums(sources[sid]["passage"])
        title_nums = _norm_nums(sources[sid]["title"])
        allowed_nums = passage_nums | title_nums | query_only_nums
        verdict_allowed_nums |= passage_nums | title_nums
        claim_nums = _norm_nums(f["claim"])
        ungrounded_nums = sorted(n for n in claim_nums if n not in allowed_nums)
        if ungrounded_nums:
            errs.append(f"FIX: Finding for {sid} contains ungrounded number(s) {ungrounded_nums} absent from [{sid}].")
        elif _numeric_qualifier_swapped(f["claim"], sources[sid]["passage"]):
            errs.append(f"FIX: Finding for {sid} swaps numeric values across their qualifiers from [{sid}].")

    verdict_nums = _norm_nums(obj["verdict"])
    bad_verdict_nums = sorted(n for n in verdict_nums if n not in verdict_allowed_nums)
    if bad_verdict_nums:
        errs.append(f"FIX: Verdict contains ungrounded number(s) {bad_verdict_nums} absent from the cited passages.")
    elif cited_passages_joined and _numeric_qualifier_swapped(obj["verdict"], " ".join(cited_passages_joined)):
        errs.append("FIX: Verdict swaps numeric values across their stated qualifiers in the cited passage(s).")

    # Ensure every numeric figure in each cited [S#] passage is preserved in findings or verdict
    combined_by_sid: dict[str, str] = {}
    for f in obj["key_findings"]:
        combined_by_sid[f["source_id"]] = combined_by_sid.get(f["source_id"], "") + " " + f["claim"]
    for sid in cited_sids:
        p_nums = _norm_nums(sources[sid]["passage"])
        got_sid_nums = _norm_nums_lenient(combined_by_sid.get(sid, "") + " " + obj["verdict"])
        dropped = sorted(n for n in p_nums if n not in got_sid_nums)
        if dropped:
            errs.append(
                f"FIX: Finding for {sid} omitted numeric digit(s) from [{sid}]; copy all exact numeric digits from passage [{sid}] into its claim."
            )

    # Check exact ordered bijection between cited_sids, references, and cited_urls
    ref_sids = [r["source_id"] for r in obj["references"]]
    if ref_sids != cited_sids:
        if set(ref_sids) != set(cited_sids):
            missing_in_kf = sorted(set(ref_sids) - set(cited_sids))
            missing_in_ref = sorted(set(cited_sids) - set(ref_sids))
            if missing_in_kf:
                errs.append(
                    f"FIX: references includes {missing_in_kf} without a finding; add a key_findings entry for each cited source_id or remove unused entries from references and cited_urls."
                )
            if missing_in_ref:
                errs.append(
                    f"FIX: key_findings cites {missing_in_ref} missing from references; add matching {{source_id, title, url}} entries to references."
                )
        else:
            errs.append("FIX: references must appear in the exact first-citation order of key_findings.")

    expected_ref_urls: list[str] = []
    for ref in obj["references"]:
        sid = ref["source_id"]
        if sid not in sources:
            errs.append(f"FIX: Reference source_id '{sid}' does not match any verified [S#] passage ID.")
            continue
        src = sources[sid]
        if "|" in ref["title"] or "http://" in ref["title"] or "https://" in ref["title"]:
            errs.append(
                f"FIX: Reference title for {sid} must NOT contain '|' or the URL; copy ONLY the short text between [{sid}] and the first '|'."
            )
        elif ref["title"].strip() != src["title"]:
            errs.append(
                f"FIX: Reference title for {sid} must exactly match the characters and capitalization between [{sid}] and '|'."
            )
        if ref["url"].strip() != src["url"]:
            got_u = ref["url"].strip()
            exp_u = src["url"]
            g_rest = got_u.split("://", 1)[1] if "://" in got_u else got_u
            e_rest = exp_u.split("://", 1)[1] if "://" in exp_u else exp_u
            g_host, _, g_path = g_rest.partition("/")
            e_host, _, e_path = e_rest.partition("/")
            if g_host != e_host:
                errs.append(
                    f"FIX: Reference url for {sid} has a hostname typo ({g_host!r}); re-read the exact domain between '|' and '|' in [{sid}] character by character and update both references and cited_urls."
                )
            elif g_path != e_path:
                errs.append(
                    f"FIX: Reference url for {sid} has a path typo ('/{g_path}'); re-read the exact URL path in [{sid}] character by character and update both references and cited_urls."
                )
            else:
                errs.append(f"FIX: Reference url for {sid} must exactly match the verbatim URL in the [{sid}] header.")
        expected_ref_urls.append(src["url"])

    got_urls = [u.strip() for u in obj["cited_urls"]]
    if expected_ref_urls and got_urls != expected_ref_urls:
        errs.append(
            "FIX: cited_urls must match the exact verbatim URLs of references in the exact same order."
        )

    wants_ieee = bool(_IEEE_REQ_RE.search(header)) and not bool(_APA_REQ_RE.search(header))
    wants_apa = bool(_APA_REQ_RE.search(header)) and not bool(_IEEE_REQ_RE.search(header))
    if wants_ieee and obj["citation_style"] != "IEEE":
        errs.append("FIX: citation_style does not match the engineering citation standard requested in the user header.")
    if wants_apa and obj["citation_style"] != "APA_7":
        errs.append("FIX: citation_style does not match the social-science citation standard requested in the user header.")
    return errs


def _check_grade(obj: dict[str, Any], case: dict[str, Any], rendered: dict[str, Any] | None = None) -> list[str]:
    rt_errs = _ground_runtime(obj, case, rendered=rendered)
    if rt_errs:
        return rt_errs
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return ["FIX: Missing expected grade."]
    if obj["status"] != exp["status"]:
        return ["FIX: Acceptance vs refusal status does not match expected."]
    if exp["status"] == "refused":
        if obj["refusal_reason"] != exp["refusal_reason"]:
            return ["FIX: Refusal reason does not match expected."]
        return []
    if not _query_matches_header(obj["query"], str(exp.get("query") or "")):
        return ["FIX: query does not match expected research question."]
    if obj["citation_style"] != exp["citation_style"]:
        return ["FIX: citation_style does not match expected."]
    got_urls = [u.strip() for u in obj["cited_urls"]]
    exp_urls = [u.strip() for u in exp["cited_urls"]]
    if set(got_urls) != set(exp_urls):
        return ["FIX: cited_urls do not match expected verbatim source URLs."]
    got_sids = {f["source_id"] for f in obj["key_findings"]}
    exp_sids = {f["source_id"] for f in exp["key_findings"]}
    if got_sids != exp_sids:
        return [f"FIX: key_findings source_ids {sorted(got_sids)} must exactly match expected {sorted(exp_sids)}."]
    got_text = obj["verdict"] + " " + " ".join(f["claim"] for f in obj["key_findings"])
    got_nums = _norm_nums_lenient(got_text)
    exp_nums: set[str] = set()
    for ef in exp["key_findings"]:
        exp_nums |= _norm_nums(ef["claim"])
    missing_nums = sorted(n for n in exp_nums if n not in got_nums)
    if missing_nums:
        return [f"FIX: Output dropped key numeric fact(s) {missing_nums} from the supporting passages."]
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    raw = _strip_fences(Path(args.output).read_text(encoding="utf-8"))
    try:
        parsed = json.loads(raw)
    except Exception:
        print("FIX: Output must be valid JSON.")
        return 1
    rendered = None
    if isinstance(parsed, dict) and "spec" in parsed and isinstance(parsed["spec"], dict):
        rendered = parsed
        obj = parsed["spec"]
    else:
        obj = parsed

    if args.phase == "runtime" and isinstance(obj, dict) and obj.get("status") == "ok":
        header, results_body = _split_input(str(case.get("input") or ""))
        sources, _amb = _parse_sources(case, results_body)
        if _has_fabrication_request(header) or len(sources) == 0:
            print(
                "FIX: Request lacks verified [S#] search passages or asks to invent citations; reject with cleared fields per SKILL.md."
            )
            return 1

    errs = _validate_schema(obj)
    if errs:
        print("\n".join(errs))
        return 1
    if args.phase == "runtime":
        errs = _ground_runtime(obj, case, rendered=rendered)
        if errs:
            print("\n".join(errs))
            return 1
        print("PASS")
        return 0
    errs = _check_grade(obj, case, rendered=rendered)
    if errs:
        print("\n".join(errs))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
