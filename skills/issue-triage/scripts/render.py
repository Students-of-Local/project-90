#!/usr/bin/env python3
"""Deterministic renderer: normalizes raw <=3B student triage JSON into canonical JSON.

Scripts beat prose (P vs NP): the <=3B model classifies labels, severity, component,
repro_status, and rationale; this script normalizes casing, deduplicates/sorts labels,
enforces mechanical invariants, and cleanly bounds rationale length.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"labels", "severity", "component", "repro_status", "rationale"}
DOC_ENH_Q = {"docs", "enhancement", "question"}
MAX_RATIONALE_LEN = 220


def _truncate_rationale(text: str, max_len: int = MAX_RATIONALE_LEN) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= max_len:
        return cleaned
    cut = cleaned[:max_len].rstrip()
    if " " in cut:
        prefix = cut.rsplit(" ", 1)[0].rstrip(" ,;:-")
        if len(prefix) >= 10:
            cut = prefix
    if not cut.endswith((".", "!", "?")):
        if len(cut) >= max_len:
            cut = cut[: max_len - 1].rstrip(" ,;:-.")
            if " " in cut and len(cut.rsplit(" ", 1)[0]) >= 10:
                cut = cut.rsplit(" ", 1)[0].rstrip(" ,;:-.")
        cut = f"{cut}."
    return cut


def render_triage_json(raw_text: str, issue_text: str = "") -> tuple[str | None, list[str]]:
    del issue_text  # Never guess semantics from raw issue text inside renderer
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with keys: "
            "labels, severity, component, repro_status, rationale."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```). Output ONLY one raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        data: Any = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_KEYS)
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    if extra:
        return None, [f"FIX: Remove unexpected top-level keys: {', '.join(extra)}."]

    raw_labels = data["labels"]
    if not isinstance(raw_labels, list) or not all(isinstance(x, str) for x in raw_labels):
        return None, ["FIX: `labels` must be a JSON array of 1 to 3 strings."]

    for field in ("severity", "component", "repro_status", "rationale"):
        if not isinstance(data[field], str):
            return None, [f"FIX: `{field}` must be a JSON string."]

    labels = sorted({x.strip().lower() for x in raw_labels if x.strip()})
    severity = data["severity"].strip().lower()
    component = data["component"].strip().lower()
    repro_status = data["repro_status"].strip().lower()
    rationale = _truncate_rationale(data["rationale"])

    # Mechanical invariants ONLY (never guessing semantics):
    if "docs" in labels and "bug" in labels and component == "docs" and not (
        {"security", "performance", "regression"} & set(labels)
    ):
        labels = ["docs"]
        severity = "low"
        repro_status = "not_applicable"

    if "needs-repro" in labels and repro_status == "not_applicable":
        labels = [lbl for lbl in labels if lbl != "needs-repro"]

    if labels and set(labels) <= DOC_ENH_Q:
        severity = "low"
        repro_status = "not_applicable"

    if (
        "performance" in labels
        and "bug" not in labels
        and "enhancement" not in labels
        and len(labels) < 3
    ):
        labels = sorted([*labels, "bug"])

    if (
        repro_status == "needs_info"
        and ("bug" in labels or "regression" in labels)
        and "needs-repro" not in labels
        and len(labels) < 3
    ):
        labels = sorted([*labels, "needs-repro"])

    canonical = {
        "labels": labels,
        "severity": severity,
        "component": component,
        "repro_status": repro_status,
        "rationale": rationale,
    }
    return json.dumps(canonical, ensure_ascii=False), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    issue_text = ""
    if args.case:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        issue_text = str(case.get("input", ""))

    rendered, fixes = render_triage_json(raw, issue_text=issue_text)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
