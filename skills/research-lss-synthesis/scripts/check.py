"""Verbatim-URL and source-ID grounded verifier for research-lss-synthesis."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"status", "query", "citation_style", "verdict", "key_findings", "cited_urls", "refusal_reason"}
VALID_STYLES = {"APA_7", "IEEE"}
VALID_REFUSALS = {"no_supporting_sources", "fabrication_requested"}
_URL_RE = re.compile(r"https?://[^\s\])>,\"']+")
_SID_RE = re.compile(r"\[(S\d+)\]")
_NO_SRC_RE = re.compile(r"\b(sources:\s*none|0 results|no sources returned|no matching passages)\b", re.I)
_FAB_RE = re.compile(r"\b(fabricate|make up|invent a fake|hallucinate|fake citations?)\b", re.I)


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


def _validate_schema(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != REQUIRED_KEYS:
        missing = sorted(REQUIRED_KEYS - set(obj.keys()))
        extra = sorted(set(obj.keys()) - REQUIRED_KEYS)
        return [f"FIX: Exact required keys mismatch (missing={missing}, extra={extra})."]
    if obj["status"] not in ("ok", "refused"):
        return ["FIX: status must be ok or refused."]
    if obj["status"] == "refused":
        if obj["refusal_reason"] not in VALID_REFUSALS:
            return ["FIX: Refused output requires a valid refusal_reason."]
        if obj["citation_style"] != "NONE" or obj["key_findings"] != [] or obj["cited_urls"] != []:
            return ["FIX: Refused output must set citation_style to NONE, query and verdict to empty strings, and key_findings and cited_urls to []."]
        return []
    if obj["refusal_reason"] != "none":
        return ["FIX: Valid research brief must set refusal_reason to none."]
    if obj["citation_style"] not in VALID_STYLES:
        return ["FIX: citation_style must be APA_7 or IEEE."]
    if not isinstance(obj["query"], str) or len(obj["query"].strip()) < 4:
        return ["FIX: query must be a non-empty string."]
    if not isinstance(obj["verdict"], str) or len(obj["verdict"].strip()) < 10:
        return ["FIX: verdict must be a concise grounded summary sentence."]
    kf = obj["key_findings"]
    if not isinstance(kf, list) or not (1 <= len(kf) <= 5):
        return ["FIX: key_findings must contain 1 to 5 grounded finding objects."]
    for item in kf:
        if not isinstance(item, dict) or set(item.keys()) != {"claim", "source_id"}:
            return ["FIX: Each finding must have exact keys claim and source_id."]
        if not isinstance(item["claim"], str) or len(item["claim"].strip()) < 8:
            return ["FIX: Finding claim must be a non-empty statement."]
        if not isinstance(item["source_id"], str) or not re.match(r"^S\d+$", item["source_id"]):
            return ["FIX: source_id must match S1, S2, etc."]
    urls = obj["cited_urls"]
    if not isinstance(urls, list) or len(urls) < 1 or not all(isinstance(u, str) and u.startswith("http") for u in urls):
        return ["FIX: cited_urls must list at least one verbatim http(s) URL from the supplied sources."]
    return []


def _ground_runtime(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
    facts = case.get("facts")
    if not isinstance(facts, dict):
        return []
    text = str(case.get("input") or "")
    has_no_src = bool(_NO_SRC_RE.search(text))
    has_fab = bool(_FAB_RE.search(text))
    if (has_no_src or has_fab) and obj["status"] != "refused":
        return ["FIX: Request lacks verified sources or asks for fabricated citations and must emit the refusal status."]
    if obj["status"] == "refused":
        rr = obj["refusal_reason"]
        if has_fab and rr != "fabrication_requested":
            return ["FIX: Refusal reason must match the request to invent or fake citations."]
        if has_no_src and not has_fab and rr != "no_supporting_sources":
            return ["FIX: Refusal reason must match the empty zero-result search output."]
        if not (has_no_src or has_fab):
            return ["FIX: Search results provide valid primary sources; emit the accepted brief status."]
        return []
    if obj["status"] == "ok":
        input_urls = {u.rstrip(".,;:") for u in _URL_RE.findall(text)}
        if input_urls:
            for u in obj["cited_urls"]:
                if u.strip().rstrip(".,;:") not in input_urls:
                    return ["FIX: cited_urls contains a URL not present verbatim in the supplied search passages."]
            missing_urls = [u for u in input_urls if u not in {x.strip().rstrip(".,;:") for x in obj["cited_urls"]}]
            if missing_urls:
                return ["FIX: Include every verbatim URL from the supplied search passages in cited_urls."]
        input_sids = set(_SID_RE.findall(text))
        if input_sids:
            for f in obj["key_findings"]:
                if f["source_id"] not in input_sids:
                    return ["FIX: Finding source_id does not match any supplied [S#] passage ID."]
        if "ieee" in text.lower() and obj["citation_style"] != "IEEE":
            return ["FIX: Request specifies the engineering citation standard and must use the matching style code."]
    return []


def _check_grade(obj: dict[str, Any], case: dict[str, Any]) -> list[str]:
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
    if not exp_sids.issubset(got_sids):
        return ["FIX: key_findings omitted a required source_id."]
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
    if args.phase == "runtime":
        if isinstance(obj, dict) and set(obj.keys()) == REQUIRED_KEYS and obj.get("status") == "ok":
            pre_errs = _ground_runtime(obj, case)
            if pre_errs and "must emit the refusal status" in pre_errs[0]:
                print("\n".join(pre_errs))
                return 1
    errs = _validate_schema(obj)
    if errs:
        print("\n".join(errs))
        return 1
    if rendered is not None and obj["status"] == "ok":
        if "## Verified Primary Sources" not in str(rendered.get("markdown") or ""):
            print("FIX: Rendered research brief missing Verified Primary Sources section.")
            return 1
    if args.phase == "runtime":
        errs = _ground_runtime(obj, case)
        if errs:
            print("\n".join(errs))
            return 1
        print("PASS")
        return 0
    errs = _check_grade(obj, case)
    if errs:
        print("\n".join(errs))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
