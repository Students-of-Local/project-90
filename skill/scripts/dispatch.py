#!/usr/bin/env python3
"""Route a repetitive task to the P90 skill that covers it.

Reads the registry and `registry/coverage.json`, scores the query against task ids, titles, scopes,
tags and checkers, then maps the winning task's mechanism (or family) to a certified engine skill.
The model only has to follow the returned SKILL.md. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = SKILL_DIR.parent

# A mechanism to the engine skill that covers it, plus the words that point at it.
ENGINES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "json-card-extract": (
        "json-card-extract",
        (
            "extract",
            "field",
            "invoice",
            "receipt",
            "shipping",
            "contact",
            "parse",
            "json",
        ),
        "literal fields from text into one JSON card",
    ),
    "datetime-normalize": (
        "datetime-normalize",
        ("date", "time", "timezone", "dst", "rfc3339", "schedule", "calendar"),
        "natural date/time to one RFC 3339 timestamp",
    ),
    "csv-table-normalize": (
        "csv-table-normalize",
        ("csv", "table", "spreadsheet", "clean", "normalize", "column", "row"),
        "dirty CSV to canonical CSV",
    ),
    "html-head-audit": (
        "html-head-audit",
        ("html", "seo", "meta", "canonical", "og", "head", "h1", "viewport"),
        "HTML head audit JSON",
    ),
    "json-repair-validate": (
        "json-repair-validate",
        ("json", "yaml", "toml", "ini", "repair", "validate", "schema", "config"),
        "malformed JSON/config to valid JSON",
    ),
    "business-formula-calc": (
        "business-formula-calc",
        (
            "calculate",
            "formula",
            "prorate",
            "margin",
            "tax",
            "interest",
            "depreciation",
            "rebate",
            "roi",
            "payroll",
        ),
        "single-value business calculation with steps",
    ),
    "record-match-reconcile": (
        "record-match-reconcile",
        ("reconcile", "match", "bank", "ledger", "duplicate", "unmatched", "payment"),
        "two-sided match with exact totals",
    ),
    "schema-field-map": (
        "schema-field-map",
        ("map", "mapping", "import", "crm", "edi", "payload", "transform", "rename"),
        "source fields to a target schema",
    ),
    "policy-rule-audit": (
        "policy-rule-audit",
        (
            "policy",
            "compliance",
            "rule",
            "audit",
            "tolerance",
            "violation",
            "checklist",
        ),
        "records against rules to findings",
    ),
}

FAMILY_ENGINE = {
    "domain-formula-calc": "business-formula-calc",
    "reconciliation": "record-match-reconcile",
    "schema-map": "schema-field-map",
    "compliance": "policy-rule-audit",
}

CAPABILITIES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    (
        "multi-step-runner",
        ("then", "after that", "multi-step", "workflow", "pipeline", "chain"),
        "chain several certified skills with a resumable state file",
    ),
    (
        "chart-builder",
        ("chart", "graph", "plot", "visualize", "figure"),
        "polished SVG/PNG chart from a spec",
    ),
    (
        "spreadsheet-builder",
        ("xlsx", "workbook", "spreadsheet", "excel", "sell"),
        "polished .xlsx with live formulas",
    ),
    (
        "formula-advisor",
        ("excel formula", "formula for", "which formula", "spreadsheet formula"),
        "recommend or honor an Excel formula",
    ),
    (
        "data-profile-plan",
        ("profile", "recommend", "which chart", "analyze this data", "dataset report"),
        "profile a dataset and recommend charts/formulas",
    ),
    (
        "dataset-query",
        ("query", "many", "count", "sum", "average", "group", "total", "sql"),
        "plain-English question over local CSV/JSON",
    ),
    (
        "doc-find",
        ("find", "search", "locate", "which file", "passage"),
        "ranked passages from a local corpus",
    ),
    (
        "media-triage",
        ("image", "photo", "screenshot", "audio", "media", "receipt image"),
        "classify/filter images with Liquid d1",
    ),
    (
        "intent-router",
        ("route", "which skill", "pick a skill"),
        "Liquid decision routing",
    ),
    (
        "brief-clarifier-griller",
        ("grill", "clarify", "missing details", "incomplete brief", "questions"),
        "grill the user for missing real facts instead of inventing filler",
    ),
    (
        "research-lss-synthesis",
        ("research", "synthesis", "cite", "literature", "evidence brief"),
        "citation-grounded research brief from local search results",
    ),
)

STOP = {
    "the",
    "a",
    "an",
    "to",
    "of",
    "for",
    "and",
    "or",
    "in",
    "on",
    "by",
    "with",
    "from",
    "this",
    "that",
    "it",
    "is",
    "be",
    "into",
    "my",
    "me",
    "we",
}


def _tokens(text: str) -> set[str]:
    return {
        t for t in re.split(r"[^a-z0-9]+", text.lower()) if len(t) > 1 and t not in STOP
    }


def _load_registry(root: Path) -> dict[str, dict[str, Any]]:
    tasks: dict[str, dict[str, Any]] = {}
    paths = [
        root / "registry" / "tasks.json",
        *sorted((root / "registry" / "domains").glob("*.json")),
    ]
    for path in paths:
        if not path.is_file():
            continue
        for task in json.loads(path.read_text(encoding="utf-8")).get("tasks", []):
            tasks[str(task["id"])] = task
    return tasks


def _load_coverage(root: Path) -> dict[str, dict[str, Any]]:
    path = root / "registry" / "coverage.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(row["id"]): row for row in data.get("tasks", [])}


def route(query: str, root: Path) -> dict[str, Any]:
    tasks = _load_registry(root)
    coverage = _load_coverage(root)
    tokens = _tokens(query)

    best: tuple[float, str] | None = None
    for task_id, task in tasks.items():
        haystack = " ".join(
            str(task.get(k, "")) for k in ("id", "title", "scope", "checker", "tags")
        )
        overlap = len(tokens & _tokens(haystack))
        if overlap:
            # A hit on the task id or title is worth more than scope/checker noise.
            score = overlap + (
                2.5
                if tokens & _tokens(str(task.get("id", "")).replace("-", " "))
                else 0.0
            )
            if best is None or score > best[0]:
                best = (score, task_id)

    task_id = best[1] if best else None
    mechanism = coverage.get(task_id, {}).get("mechanism") if task_id else None
    family = coverage.get(task_id, {}).get("family") if task_id else None

    # Every engine and capability votes on its own keywords; a missing skill loses ties.
    routes = [
        (skill, words, why) for _mech, (skill, words, why) in ENGINES.items()
    ] + list(CAPABILITIES)
    votes: list[tuple[int, str, str]] = []
    for skill, words, why in routes:
        hits = len(tokens & set(words))
        if hits:
            available = (root / "skills" / skill / "SKILL.md").is_file()
            votes.append((hits, skill, why))
    votes.sort(
        key=lambda row: (-row[0], not (root / "skills" / row[1] / "SKILL.md").is_file())
    )

    skill = None
    why = ""
    if votes and votes[0][0] >= 2:
        skill, why = votes[0][1], votes[0][2]
    elif best and best[0] >= 3 and mechanism in ENGINES and tokens & set(ENGINES[mechanism][1]):
        skill, why = ENGINES[mechanism][0], ENGINES[mechanism][2]
    elif votes:
        skill, why = votes[0][1], votes[0][2]
    elif mechanism in ENGINES:
        skill, why = ENGINES[mechanism][0], ENGINES[mechanism][2]

    path = root / "skills" / skill if skill else None
    found = bool(path and (path / "SKILL.md").is_file())
    return {
        "tool": "p90-dispatch",
        "version": 1,
        "query": query,
        "task_id": task_id,
        "family": family,
        "mechanism": mechanism,
        "skill": skill,
        "skill_path": f"skills/{skill}/SKILL.md" if skill else None,
        "available": found,
        "why": why or None,
        "rule": "Open the skill's SKILL.md and follow it literally; do not re-derive the task from memory.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="*", help="the task in plain English")
    parser.add_argument("--root", type=Path, default=None, help="project-90 checkout")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    query = " ".join(args.query).strip()
    if not query:
        parser.error("a query is required")
    root = (args.root or DEFAULT_ROOT).resolve()
    card = route(query, root)
    print(json.dumps(card, indent=2 if args.pretty else None, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
