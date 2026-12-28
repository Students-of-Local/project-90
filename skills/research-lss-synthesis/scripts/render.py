"""Deterministic Markdown research brief + APA 7 / IEEE citation compiler for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _validate_render_input(spec: Any) -> str | None:
    if not isinstance(spec, dict) or spec.get("status") not in ("ok", "refused"):
        return "FIX: Spec must be a JSON object with status 'ok' or 'refused'."
    if spec["status"] == "refused":
        return None
    if spec.get("refusal_reason") not in (None, "none"):
        return "FIX: A refusal must set status='refused', citation_style='NONE', query='', verdict='', key_findings=[], references=[], and cited_urls=[]."
    if spec.get("citation_style") not in ("APA_7", "IEEE"):
        return "FIX: citation_style must be APA_7 or IEEE."
    if not isinstance(spec.get("query"), str) or not spec["query"].strip():
        return "FIX: query must be a non-empty string."
    if not isinstance(spec.get("verdict"), str) or not spec["verdict"].strip():
        return "FIX: verdict must be a non-empty string."
    kf = spec.get("key_findings")
    if not isinstance(kf, list) or not kf:
        return "FIX: key_findings must be a non-empty list."
    for item in kf:
        if not isinstance(item, dict) or not isinstance(item.get("claim"), str) or not isinstance(item.get("source_id"), str):
            return "FIX: Each key_findings entry must be an object with string claim and source_id."
    refs = spec.get("references")
    if not isinstance(refs, list) or not refs:
        return "FIX: references must be a non-empty list of {source_id, title, url} objects (or emit status='refused' if zero sources exist)."
    for ref in refs:
        if (
            not isinstance(ref, dict)
            or not isinstance(ref.get("source_id"), str)
            or not isinstance(ref.get("title"), str)
            or not isinstance(ref.get("url"), str)
            or not ref["title"].strip()
            or not ref["url"].strip().startswith("http")
        ):
            return "FIX: Each reference must have non-empty string source_id, title, and verbatim http(s) url (if zero sources exist, emit status='refused' with empty lists)."
    if not isinstance(spec.get("cited_urls"), list):
        return "FIX: cited_urls must be a list."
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
            # APA 7 static online source format: no "Retrieved from" for non-updating pages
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
