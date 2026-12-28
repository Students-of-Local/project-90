"""Deterministic Markdown research brief + APA 7 / IEEE citation compiler for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_VALID_URL_RE = re.compile(r"^https?://[^\s<>\"']+$")
_VALID_REFUSALS = {"no_supporting_sources", "fabrication_requested"}


def _has_newline(val: str) -> bool:
    return "\n" in val or "\r" in val


def _validate_render_input(spec: Any) -> str | None:
    if not isinstance(spec, dict) or spec.get("status") not in ("ok", "refused"):
        return "FIX: Spec must be a JSON object with status 'ok' or 'refused'."
    if spec["status"] == "refused":
        if spec.get("refusal_reason") not in _VALID_REFUSALS:
            return "FIX: Refused spec requires refusal_reason 'no_supporting_sources' or 'fabrication_requested'."
        if (
            spec.get("citation_style") != "NONE"
            or spec.get("query") != ""
            or spec.get("verdict") != ""
            or spec.get("key_findings") != []
            or spec.get("references") != []
            or spec.get("cited_urls") != []
        ):
            return "FIX: Refused spec must clear query='', verdict='', citation_style='NONE', and empty lists."
        return None
    if spec.get("refusal_reason") not in (None, "none"):
        return "FIX: A refusal must set status='refused', citation_style='NONE', query='', verdict='', key_findings=[], references=[], and cited_urls=[]."
    if spec.get("citation_style") not in ("APA_7", "IEEE"):
        return "FIX: citation_style must be APA_7 or IEEE."
    if not isinstance(spec.get("query"), str) or not spec["query"].strip() or _has_newline(spec["query"]):
        return "FIX: query must be a non-empty single-line string."
    if not isinstance(spec.get("verdict"), str) or not spec["verdict"].strip() or _has_newline(spec["verdict"]):
        return "FIX: verdict must be a non-empty single-line string."
    kf = spec.get("key_findings")
    if not isinstance(kf, list) or not kf:
        return "FIX: key_findings must be a non-empty list."
    for item in kf:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("claim"), str)
            or not item["claim"].strip()
            or _has_newline(item["claim"])
            or not isinstance(item.get("source_id"), str)
            or not re.fullmatch(r"S\d+", item["source_id"])
        ):
            return "FIX: Each key_findings entry must have a single-line string claim and unbracketed source_id (S1, S2)."
    refs = spec.get("references")
    if not isinstance(refs, list) or not refs:
        return "FIX: references must be a non-empty list of {source_id, title, url} objects (or emit status='refused' if zero sources exist)."
    for ref in refs:
        if (
            not isinstance(ref, dict)
            or not isinstance(ref.get("source_id"), str)
            or not re.fullmatch(r"S\d+", ref["source_id"])
            or not isinstance(ref.get("title"), str)
            or not ref["title"].strip()
            or _has_newline(ref["title"])
            or not isinstance(ref.get("url"), str)
            or _has_newline(ref["url"])
            or not _VALID_URL_RE.fullmatch(ref["url"].strip())
        ):
            return "FIX: Each reference must have unbracketed source_id (S1, S2), single-line title, and valid http(s):// url."
    if not isinstance(spec.get("cited_urls"), list) or not all(
        isinstance(u, str) and not _has_newline(u) and _VALID_URL_RE.fullmatch(u.strip()) for u in spec["cited_urls"]
    ):
        return "FIX: cited_urls must be a list of valid single-line http(s):// URLs."
    return None


def render_brief(spec: dict[str, Any]) -> dict[str, Any]:
    if spec.get("status") == "refused":
        return {"status": "refused", "refusal_reason": spec.get("refusal_reason"), "spec": spec, "markdown": None}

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
        f"# Research Brief: {spec['query'].strip()}",
        "",
        f"**Citation Standard:** {style.replace('_', ' ')}",
        "",
        "## Verdict",
        spec["verdict"].strip(),
        "",
        "## Grounded Findings",
    ]
    for f in spec["key_findings"]:
        sid = f["source_id"].strip()
        claim = f["claim"].strip().rstrip(".")
        if sid in ref_map:
            idx, title, _url = ref_map[sid]
            cite = f"[{idx}]" if style == "IEEE" else f"({title})"
        else:
            cite = f"[{sid}]"
        lines.append(f"- {claim} {cite}.")

    lines.extend(["", "## Verified Primary Sources"])
    for idx, _sid, title, url in ordered_refs:
        if style == "IEEE":
            lines.append(f"[{idx}] {title}, [Online]. Available: {url}")
        else:
            lines.append(f"- {title}. (n.d.). {url}")

    return {
        "status": "ok",
        "spec": spec,
        "markdown": "\n".join(lines) + "\n",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    try:
        spec = json.loads(Path(args.input).read_text(encoding="utf-8").strip())
    except Exception:
        print("FIX: Input is not valid JSON.")
        return 1
    err = _validate_render_input(spec)
    if err:
        print(err)
        return 1
    print(json.dumps(render_brief(spec), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
