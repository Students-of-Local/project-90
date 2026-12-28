"""Deterministic Markdown research brief + APA 7 / IEEE citation compiler for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def render_brief(spec: dict[str, Any]) -> dict[str, Any]:
    if spec.get("status") == "refused":
        return {"status": "refused", "refusal_reason": spec.get("refusal_reason"), "spec": spec, "markdown": None}

    style = spec["citation_style"]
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
        lines.append(f"- {f['claim'].strip()} [{f['source_id']}]")
    lines.extend(["", "## Verified Primary Sources"])
    for idx, url in enumerate(spec["cited_urls"], start=1):
        if style == "IEEE":
            lines.append(f"[{idx}] Primary source record, Available: {url}")
        else:
            lines.append(f"S{idx}. Primary source archive. Retrieved from {url}")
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
    if not isinstance(spec, dict) or spec.get("status") not in ("ok", "refused"):
        print("FIX: Spec must be a JSON object with valid status.")
        return 1
    if spec["status"] == "ok":
        if not isinstance(spec.get("key_findings"), list) or not isinstance(spec.get("cited_urls"), list):
            print("FIX: key_findings and cited_urls must be lists.")
            return 1
    print(json.dumps(render_brief(spec), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
