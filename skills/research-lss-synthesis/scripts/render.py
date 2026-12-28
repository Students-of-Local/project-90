"""Deterministic Markdown research brief + APA 7 / IEEE citation compiler for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_VALID_URL_RE = re.compile(r"^https?://[^\s<>\"']+$")
_VALID_REFUSALS = {"no_supporting_sources", "fabrication_requested"}
_EMBEDDED_LINK_OR_URL_RE = re.compile(r"https?://|www\.|\[[^\]]+\]\([^)]+\)", re.I)


def _has_newline(val: str) -> bool:
    return "\n" in val or "\r" in val


def _escape_md_inline(val: str) -> str:
    """Escape Markdown link/bracket metacharacters in model-generated prose so inline citations cannot be spoofed."""
    return val.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;").replace(">", "&gt;")


def _validate_render_input(spec: Any) -> str | None:
    if not isinstance(spec, dict):
        return "FIX: Spec must be a JSON object."
    status = spec.get("status")
    if not isinstance(status, str) or status not in ("ok", "refused"):
        return "FIX: Spec must have status 'ok' or 'refused'."
    rr = spec.get("refusal_reason")
    if status == "refused":
        if not isinstance(rr, str) or rr not in _VALID_REFUSALS:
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
    if rr not in (None, "none"):
        return "FIX: Accepted spec must set refusal_reason to 'none'."
    style = spec.get("citation_style")
    if not isinstance(style, str) or style not in ("APA_7", "IEEE"):
        return "FIX: citation_style must be APA_7 or IEEE."
    for key in ("query", "verdict"):
        val = spec.get(key)
        if not isinstance(val, str) or not val.strip() or _has_newline(val) or _EMBEDDED_LINK_OR_URL_RE.search(val):
            return f"FIX: {key} must be a non-empty single-line plain-text string with no embedded URLs or Markdown links."
    kf = spec.get("key_findings")
    if not isinstance(kf, list) or not (1 <= len(kf) <= 5):
        return "FIX: key_findings must contain 1 to 5 finding objects."
    for item in kf:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("claim"), str)
            or not item["claim"].strip()
            or _has_newline(item["claim"])
            or _EMBEDDED_LINK_OR_URL_RE.search(item["claim"])
            or not isinstance(item.get("source_id"), str)
            or not re.fullmatch(r"S\d+", item["source_id"])
        ):
            return "FIX: Each key_findings entry must have a plain-text single-line claim (no URLs/links) and unbracketed source_id (S1, S2)."
    refs = spec.get("references")
    if not isinstance(refs, list) or not (1 <= len(refs) <= 5):
        return "FIX: references must list 1 to 5 {source_id, title, url} objects."
    for ref in refs:
        if (
            not isinstance(ref, dict)
            or not isinstance(ref.get("source_id"), str)
            or not re.fullmatch(r"S\d+", ref["source_id"])
            or not isinstance(ref.get("title"), str)
            or not ref["title"].strip()
            or _has_newline(ref["title"])
            or "|" in ref["title"]
            or _EMBEDDED_LINK_OR_URL_RE.search(ref["title"])
            or not isinstance(ref.get("url"), str)
            or _has_newline(ref["url"])
            or not _VALID_URL_RE.fullmatch(ref["url"].strip())
        ):
            return "FIX: Each reference must have unbracketed source_id, plain-text title (no '|' or URLs), and valid http(s):// url."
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
