#!/usr/bin/env python3
"""Deterministic two-layer checker for the doc-find Project 90 skill.

Layer 1 (`runtime`) reads only the case input (root, query, glob, limit) and the
candidate JSON. It enforces the exact output shape and verifies every hit against
the corpus on disk: the file sits inside root, the line exists, the snippet is
byte-for-byte that line, scores never increase, the limit holds, and the query's
content words appear in `query_terms`.

Layer 2 (`grade`) runs Layer 1, then compares the answer with the hidden expected
record: file lines and snippets exactly, scores within 1e-6, searched exactly, and
`query_terms` as the same set of lowercase words.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

STOPWORDS = frozenset(
    """
    a an and are as at be been but by for from had has have i if in into is it its
    me my not of on or our so than that the their them then there these they this
    to up us was we were what when where which who will with you your
    """.split()
)
TOKEN_RE = re.compile(r"[a-z0-9]+")
HIT_KEYS = {"file", "line", "score", "snippet"}
OUT_KEYS = {"hits", "searched", "query_terms"}
SCORE_TOLERANCE = 1e-6


def content_terms(text: str) -> list[str]:
    out: list[str] = []
    for tok in TOKEN_RE.findall(text.lower()):
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        out.append(tok)
    return out


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_output(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, [
            "FIX: Output is empty. Print one JSON object with keys hits, searched, query_terms."
        ]
    if "```" in text:
        return None, [
            "FIX: Remove markdown code fences. Print ONLY the raw JSON object."
        ]
    if not (text.startswith("{") and text.endswith("}")):
        return None, [
            "FIX: Output must be one raw JSON object starting with `{` and ending with `}`."
        ]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc})."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def parse_input(input_text: str) -> dict:
    try:
        value = json.loads(input_text)
    except (json.JSONDecodeError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}


def load_lines(path: Path) -> list[str] | None:
    try:
        body = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return body.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _resolve_root(raw: object) -> Path | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    path = Path(raw.strip())
    if not path.is_absolute():
        path = Path.cwd() / path
    if path.is_symlink() or not path.exists() or not path.is_dir():
        return None
    return path.resolve()


def _check_hit(hit: object, index: int, root: Path | None) -> list[str]:
    prefix = f"hits[{index}]"
    if not isinstance(hit, dict):
        return [f"FIX: `{prefix}` must be a JSON object."]
    keys = set(hit)
    if keys != HIT_KEYS:
        missing = sorted(HIT_KEYS - keys)
        extra = sorted(keys - HIT_KEYS)
        problems = []
        if missing:
            problems.append(f"FIX: `{prefix}` is missing keys: {', '.join(missing)}.")
        if extra:
            problems.append(f"FIX: `{prefix}` has unexpected keys: {', '.join(extra)}.")
        return problems
    if not isinstance(hit["file"], str) or not hit["file"].strip():
        return [f"FIX: `{prefix}.file` must be a non-empty relative path string."]
    if not _is_int(hit["line"]) or hit["line"] < 1:
        return [f"FIX: `{prefix}.line` must be a positive integer line number."]
    if not _is_number(hit["score"]):
        return [f"FIX: `{prefix}.score` must be a JSON number."]
    if not isinstance(hit["snippet"], str) or not hit["snippet"]:
        return [f"FIX: `{prefix}.snippet` must be the exact non-empty line text."]

    rel = hit["file"]
    if rel.startswith("/") or "\\" in rel:
        return [f"FIX: `{prefix}.file` must be a relative path inside root."]
    if any(part == ".." for part in rel.split("/")):
        return [
            f"FIX: `{prefix}.file` must not contain `..`; hits must stay inside root."
        ]
    if root is None:
        return [
            "FIX: case `root` is not an existing directory, so hits cannot be verified."
        ]

    target = root / rel
    if target.is_symlink():
        return [f"FIX: `{prefix}.file` must not be a symlink."]
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        return [f"FIX: `{prefix}.file` resolves outside root."]
    if not resolved.is_file():
        return [f"FIX: `{prefix}.file` does not exist inside root."]

    lines = load_lines(resolved)
    if lines is None:
        return [f"FIX: `{prefix}.file` could not be read."]
    if hit["line"] > len(lines):
        return [f"FIX: `{prefix}.line` is past the end of that file."]
    actual = lines[hit["line"] - 1]
    if hit["snippet"] != actual:
        return [
            f"FIX: `{prefix}.snippet` is not the exact text of that file line. "
            "Copy that line character for character."
        ]
    return []


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = parse_output(output)
    if data is None:
        return fixes

    keys = set(data)
    if keys != OUT_KEYS:
        missing = sorted(OUT_KEYS - keys)
        extra = sorted(keys - OUT_KEYS)
        problems = []
        if missing:
            problems.append(f"FIX: Output is missing keys: {', '.join(missing)}.")
        if extra:
            problems.append(f"FIX: Remove unexpected keys: {', '.join(extra)}.")
        return problems

    if not isinstance(data["hits"], list):
        return ["FIX: `hits` must be a JSON array."]
    if not _is_int(data["searched"]) or data["searched"] < 0:
        return ["FIX: `searched` must be a non-negative integer."]
    terms = data["query_terms"]
    if not isinstance(terms, list) or not terms:
        return ["FIX: `query_terms` must be a non-empty JSON array of lowercase words."]
    for index, term in enumerate(terms):
        if not isinstance(term, str) or not term:
            return [f"FIX: `query_terms[{index}]` must be a non-empty string."]
        if term != term.lower() or not TOKEN_RE.fullmatch(term):
            return [
                f"FIX: `query_terms[{index}]` must be one lowercase word with no punctuation."
            ]
    if len(set(terms)) != len(terms):
        return ["FIX: `query_terms` must not repeat a word."]

    case_input = parse_input(input_text)
    limit = case_input.get("limit")
    if _is_int(limit) and len(data["hits"]) > limit:
        return ["FIX: `hits` has more rows than the input `limit` allows."]

    query = case_input.get("query")
    if isinstance(query, str):
        required = content_terms(query)
        missing_terms = [term for term in required if term not in set(terms)]
        if missing_terms:
            return ["FIX: `query_terms` must include every content word of the query."]

    root = _resolve_root(case_input.get("root"))
    previous = None
    problems: list[str] = []
    for index, hit in enumerate(data["hits"]):
        hit_fixes = _check_hit(hit, index, root)
        if hit_fixes:
            problems.extend(hit_fixes)
            continue
        score = float(hit["score"])
        if previous is not None and score > previous + SCORE_TOLERANCE:
            problems.append(
                f"FIX: `hits[{index}].score` is higher than the previous score; "
                "sort hits by score from highest to lowest."
            )
        previous = score
    return problems


def check_grade(case: dict, output: str) -> list[str]:
    fixes = check_runtime(str(case["input"]), output)
    if fixes:
        return fixes
    data = json.loads(output.strip())
    expected = case["expected"]

    problems: list[str] = []
    if data["searched"] != expected["searched"]:
        problems.append(
            f"FAIL: `searched` is {data['searched']}, expected {expected['searched']}."
        )
    if sorted(data["query_terms"]) != sorted(expected["query_terms"]):
        problems.append(
            f"FAIL: `query_terms` is {data['query_terms']}, expected {expected['query_terms']}."
        )

    got_hits = data["hits"]
    exp_hits = expected["hits"]
    if len(got_hits) != len(exp_hits):
        problems.append(
            f"FAIL: `hits` has {len(got_hits)} rows, expected {len(exp_hits)}."
        )

    for index in range(min(len(got_hits), len(exp_hits))):
        got = got_hits[index]
        exp = exp_hits[index]
        if got["file"] != exp["file"]:
            problems.append(
                f"FAIL: `hits[{index}].file` is {got['file']!r}, expected {exp['file']!r}."
            )
        if got["line"] != exp["line"]:
            problems.append(
                f"FAIL: `hits[{index}].line` is {got['line']}, expected {exp['line']}."
            )
        if got["snippet"] != exp["snippet"]:
            problems.append(
                f"FAIL: `hits[{index}].snippet` does not match the expected line text."
            )
        if abs(float(got["score"]) - float(exp["score"])) > SCORE_TOLERANCE:
            problems.append(
                f"FAIL: `hits[{index}].score` is {got['score']}, expected {exp['score']}."
            )
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
