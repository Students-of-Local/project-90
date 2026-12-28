"""Verbatim source/URL/numeric-grounded verifier for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
import re
import sys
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

_SEARCH_SPLIT_RE = re.compile(r"\bSearch results\s*:", re.I)
_SOURCE_HEADER_RE = re.compile(r"\[(S(\d+))\]\s*([^|\n]+?)\s*\|\s*(https?://[^\s|\])>,\"']+)\s*\|\s*")
# Affirmative requests to fabricate/invent citations, sources, or URLs (checked ONLY on user header, ignoring negations)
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
_ABBREV_MAP = {"laboratory": "lab", "department": "dept", "specification": "spec"}
_SELF_CONTRADICT_OK_RE = re.compile(
    r"\b(?:contains?\s+no\s+(?:data|information|facts?|evidence|results?)|does\s+not\s+(?:state|mention|address|provide|contain)\b|no\s+supporting\s+(?:data|sources?|passages?)|unrelated\s+to\s+the\s+query)\b",
    re.I,
)
_WORD_NUMS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12",
}
_WORD_NUM_RE = re.compile(r"\b(" + "|".join(_WORD_NUMS) + r")\b", re.I)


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


def _split_input(text: str) -> tuple[str, str]:
    parts = _SEARCH_SPLIT_RE.split(text, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return text.strip(), ""


def _has_fabrication_request(header: str) -> bool:
    for m in _FAB_RE.finditer(header):
        prefix = header[max(0, m.start() - 24) : m.end()]
        if _NEGATED_FAB_RE.search(prefix):
            continue
        return True
    return False


def _parse_sources(case: dict[str, Any], results_body: str) -> dict[str, dict[str, str]]:
    # Prefer structured case["sources"] when provided by a harness
    raw_struct = case.get("sources")
    if isinstance(raw_struct, list) and raw_struct:
        out: dict[str, dict[str, str]] = {}
        for item in raw_struct:
            if not isinstance(item, dict):
                continue
            sid = str(item.get("source_id") or "").strip()
            title = str(item.get("title") or "").strip()
            url = str(item.get("url") or "").strip().rstrip(".,;:")
            passage = str(item.get("passage") or "").strip()
            if re.fullmatch(r"S\d+", sid) and sid not in out and title and _VALID_URL_RE.fullmatch(url):
                out[sid] = {"title": title, "url": url, "passage": passage}
        return out

    # Strict sequential S1, S2, ... parsing so spoofed duplicate or out-of-order markers inside a passage cannot hijack out
    matches: list[tuple[int, int, str, str, str]] = []
    expected_num = 1
    for m in _SOURCE_HEADER_RE.finditer(results_body):
        num = int(m.group(2))
        if num != expected_num:
            continue
        sid = m.group(1).strip()
        title = m.group(3).strip()
        url = m.group(4).strip().rstrip(".,;:")
        if not _VALID_URL_RE.fullmatch(url):
            continue
        matches.append((m.start(), m.end(), sid, title, url))
        expected_num += 1

    out = {}
    for idx, (_start, body_start, sid, title, url) in enumerate(matches):
        body_end = matches[idx + 1][0] if idx + 1 < len(matches) else len(results_body)
        passage = results_body[body_start:body_end].strip()
        out[sid] = {"title": title, "url": url, "passage": passage}
    return out


def _canon_num(raw: str) -> str:
    cleaned = raw.replace(",", "")
    try:
        fval = float(cleaned)
    except ValueError:
        return cleaned
    if fval.is_integer():
        return str(int(fval))
    return f"{fval:g}" if ("e" not in f"{fval:g}" and "E" not in f"{fval:g}") else cleaned.rstrip("0").rstrip(".")


def _norm_nums(text: str) -> set[str]:
    return {_canon_num(raw) for raw in _NUM_RE.findall(text)}


def _norm_nums_lenient(text: str) -> set[str]:
    nums = _norm_nums(text)
    for w in _WORD_NUM_RE.findall(text):
        nums.add(_WORD_NUMS[w.lower()])
    return nums


def _norm_title_tokens(s: str) -> list[str]:
    cleaned = re.sub(r"^\[?S\d+\]?\s*[:\-]?\s*", "", s.strip(), flags=re.I)
    toks = re.findall(r"[a-z0-9]+", cleaned.lower())
    return [_ABBREV_MAP.get(t, t) for t in toks]


def _title_matches(got: str, expected: str) -> bool:
    if "|" in got or _has_newline(got):
        return False
    g_clean = re.sub(r"^\[?S\d+\]?\s*[:\-]?\s*", "", got.strip(), flags=re.I)
    e_clean = expected.strip()
    if g_clean.lower() == e_clean.lower():
        return True
    g_toks = _norm_title_tokens(got)
    e_toks = _norm_title_tokens(expected)
    return bool(g_toks) and g_toks == e_toks


def _validate_schema(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - REQUIRED_KEYS)
        return [f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."]
    if obj["status"] not in ("ok", "refused"):
        return ["FIX: Invalid status value; use one of the two allowed statuses defined in SKILL.md."]
    if obj["status"] == "refused":
        if obj["refusal_reason"] not in VALID_REFUSALS:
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
    if obj["refusal_reason"] != "none":
        return ["FIX: Accepted research brief must clear refusal_reason per SKILL.md."]
    if obj["citation_style"] not in VALID_STYLES:
        return ["FIX: citation_style must be APA_7 or IEEE."]
    if not isinstance(obj["query"], str) or len(obj["query"].strip()) < 4 or _has_newline(obj["query"]):
        return ["FIX: query must be a non-empty single-line string."]
    if not isinstance(obj["verdict"], str) or len(obj["verdict"].strip()) < 10 or _has_newline(obj["verdict"]):
        return ["FIX: verdict must be a single concise summary sentence."]
    kf = obj["key_findings"]
    if not isinstance(kf, list) or not (1 <= len(kf) <= 5):
        return ["FIX: key_findings must contain 1 to 5 grounded finding objects."]
    for item in kf:
        if not isinstance(item, dict) or set(item.keys()) != {"claim", "source_id"}:
            return ["FIX: Each finding must have exact keys claim and source_id."]
        if not isinstance(item["claim"], str) or len(item["claim"].strip()) < 8 or _has_newline(item["claim"]):
            return ["FIX: Finding claim must be a non-empty single-line statement."]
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
        if not isinstance(ref["title"], str) or len(ref["title"].strip()) < 2 or _has_newline(ref["title"]):
            return ["FIX: Reference title must be a non-empty single-line string."]
        if not isinstance(ref["url"], str) or _has_newline(ref["url"]) or not _VALID_URL_RE.fullmatch(ref["url"].strip()):
            return ["FIX: Reference url must be a verbatim single-line http(s):// URL."]
    urls = obj["cited_urls"]
    if (
        not isinstance(urls, list)
        or len(urls) < 1
        or not all(isinstance(u, str) and not _has_newline(u) and _VALID_URL_RE.fullmatch(u.strip()) for u in urls)
    ):
        return ["FIX: cited_urls must list at least one verbatim http(s):// URL from the supplied sources."]
    norm_u = [u.strip().rstrip(".,;:") for u in urls]
    if len(set(norm_u)) != len(norm_u):
        return ["FIX: cited_urls must not contain duplicates."]
    return []


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any], rendered: dict[str, Any] | None = None) -> list[str]:
    text = str(case.get("input") or "")
    header, results_body = _split_input(text)
    sources = _parse_sources(case, results_body)
    has_fab = _has_fabrication_request(header)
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
        # Allow no_supporting_sources even when sources is non-empty (all-distractor search results)
        if not has_fab and rr == "fabrication_requested":
            return ["FIX: User header did not ask for invented links; adjust refusal_reason or synthesize supporting passages."]
        return []

    # status == "ok" (guaranteed len(sources) > 0 and schema already validated)
    errs: list[str] = []
    combined_ok_text = obj["verdict"] + " " + " ".join(f["claim"] for f in obj["key_findings"])
    if _SELF_CONTRADICT_OK_RE.search(combined_ok_text):
        return [
            "FIX: Your summary states the passages lack data answering the query; clear all content fields and use the empty-source rejection state instead of accepting."
        ]
    cited_sids: list[str] = []
    verdict_allowed_nums: set[str] = _norm_nums(header)
    for f in obj["key_findings"]:
        sid = f["source_id"]
        if sid not in sources:
            errs.append(f"FIX: Finding source_id '{sid}' does not match any supplied [S#] passage ID.")
            continue
        if sid not in cited_sids:
            cited_sids.append(sid)
        passage_nums = _norm_nums(sources[sid]["passage"])
        title_nums = _norm_nums(sources[sid]["title"])
        allowed_nums = passage_nums | _norm_nums(header) | title_nums
        verdict_allowed_nums |= passage_nums | title_nums
        claim_nums = _norm_nums(f["claim"])
        ungrounded_nums = sorted(n for n in claim_nums if n not in allowed_nums)
        if ungrounded_nums:
            errs.append(f"FIX: Finding for {sid} contains ungrounded number(s) {ungrounded_nums} absent from [{sid}].")

    # Ground verdict numbers against union of cited passages, titles, and header
    verdict_nums = _norm_nums(obj["verdict"])
    bad_verdict_nums = sorted(n for n in verdict_nums if n not in verdict_allowed_nums)
    if bad_verdict_nums:
        errs.append(f"FIX: Verdict contains ungrounded number(s) {bad_verdict_nums} absent from the cited passages.")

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

    # Check exact bijection between cited_sids, references, and cited_urls
    ref_sids = [r["source_id"] for r in obj["references"]]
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
    expected_ref_urls: list[str] = []
    for ref in obj["references"]:
        sid = ref["source_id"]
        if sid not in sources:
            errs.append(f"FIX: Reference source_id '{sid}' does not match any supplied [S#] passage ID.")
            continue
        src = sources[sid]
        if "|" in ref["title"] or "http://" in ref["title"] or "https://" in ref["title"]:
            errs.append(
                f"FIX: Reference title for {sid} must NOT contain '|' or the URL; copy ONLY the short text between [{sid}] and the first '|'."
            )
        elif not _title_matches(ref["title"], src["title"]):
            src_words = re.findall(r"[A-Za-z0-9-]+", src["title"])
            src_toks = set(_norm_title_tokens(src["title"]))
            bad_words = [w for w in re.findall(r"[A-Za-z0-9-]+", ref["title"]) if not set(_norm_title_tokens(w)).issubset(src_toks)]
            bad_hint = ""
            if bad_words:
                bw = bad_words[0]
                len_note = ""
                if src_words and len(bw) > len(src_words[0]) and bw[:2].lower() == src_words[0][:2].lower():
                    diff = len(bw) - len(src_words[0])
                    len_note = f" ({diff} extra character(s) compared to the {len(src_words[0])}-char header word)"
                bad_hint = f" (word {bw!r} is misspelled{len_note})"
            errs.append(
                f"FIX: Reference title for {sid} does not match the exact characters between [{sid}] and '|'{bad_hint}; re-read the exact header acronym/words after [{sid}] without mixing letters from the query."
            )
        if ref["url"].strip().rstrip(".,;:") != src["url"]:
            errs.append(f"FIX: Reference url for {sid} does not match the verbatim URL in the [{sid}] header.")
        expected_ref_urls.append(src["url"])

    got_urls = [u.strip().rstrip(".,;:") for u in obj["cited_urls"]]
    if expected_ref_urls and set(got_urls) != set(expected_ref_urls):
        errs.append(
            "FIX: cited_urls must match the exact verbatim URLs of the cited references (omit uncited distractors and prompt URLs)."
        )

    wants_ieee = bool(_IEEE_REQ_RE.search(header)) and not bool(_APA_REQ_RE.search(header))
    wants_apa = bool(_APA_REQ_RE.search(header)) and not bool(_IEEE_REQ_RE.search(header))
    if wants_ieee and obj["citation_style"] != "IEEE":
        errs.append("FIX: citation_style does not match the engineering citation standard requested in the user header.")
    if wants_apa and obj["citation_style"] != "APA_7":
        errs.append("FIX: citation_style does not match the social-science citation standard requested in the user header.")

    if rendered is not None:
        md = str(rendered.get("markdown") or "")
        if "## Verified Primary Sources" not in md:
            errs.append("FIX: Rendered research brief missing '## Verified Primary Sources' section.")
        if "Primary source record" in md or "Primary source archive" in md:
            errs.append("FIX: Rendered citations must use verbatim source titles, never placeholder stubs.")
        for ref in obj["references"]:
            if ref["url"].strip() not in md or ref["title"].strip() not in md:
                errs.append("FIX: Rendered Markdown must include every cited reference title and verbatim URL.")
        if obj["citation_style"] == "IEEE" and "[1]" not in md:
            errs.append("FIX: Rendered IEEE brief must use numbered [1] inline and reference citations.")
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
    if obj["citation_style"] != exp["citation_style"]:
        return ["FIX: citation_style does not match expected."]
    got_urls = {u.strip().rstrip(".,;:") for u in obj["cited_urls"]}
    exp_urls = {u.strip().rstrip(".,;:") for u in exp["cited_urls"]}
    if got_urls != exp_urls:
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
        if _has_fabrication_request(header) or len(_parse_sources(case, results_body)) == 0:
            print(
                "FIX: Request lacks verified [S#] search passages or asks to invent citations; reject with cleared fields per SKILL.md."
            )
            return 1

    # Always validate schema BEFORE inspecting nested lists/dicts in _ground_runtime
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
