#!/usr/bin/env python3
"""P90 resume card: re-orient an agent after context compaction.

Prints one compact JSON card with the repo root, registry size, certified
skill count, the best registry matches for a query, and the exact next
command to run. Stdlib only, read-only, no network and no subprocess, so it
is safe to run from any harness that installed this skill.

Usage:
    python3 skill/scripts/resume.py "conventional commit message from a diff"
    python3 skill/scripts/resume.py --json --limit 5 "<task>"
    python3 skill/scripts/resume.py --text "<task>"    # short human card
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RULE = "Run `p90 search` before writing a repetitive answer; never re-derive a certified skill from memory."
CARD_VERSION = 1
DEFAULT_LIMIT = 5
SEARCH_HINT = "PYTHONPATH=src python3 -m p90 search"


def _tokenize(text: str) -> set[str]:
    """Same tokenization as p90.catalog._tokenize so ranking stays consistent."""
    return {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) >= 2}


def _find_repo_root(explicit: str | None) -> Path | None:
    """Locate the project-90 checkout without trusting only the current directory."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    here = Path(__file__).resolve()
    candidates.extend(here.parents)
    try:
        candidates.extend(Path.cwd().resolve().parents)
    except OSError:
        pass
    candidates.append(Path.home() / "Projects" / "project-90")
    seen: set[Path] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if (candidate / "registry" / "tasks.json").is_file():
            return candidate
    return None


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_tasks(root: Path) -> list[dict]:
    """Merge registry/tasks.json with every registry/domains/*.json shard, like p90."""
    tasks: list[dict] = []
    seen: set[str] = set()

    def add(rows: object) -> None:
        if not isinstance(rows, list):
            return
        for row in rows:
            if not isinstance(row, dict):
                continue
            task_id = str(row.get("id") or "")
            if not task_id or task_id in seen:
                continue
            seen.add(task_id)
            tasks.append(row)

    add(_read_json(root / "registry" / "tasks.json").get("tasks", []))
    domains = root / "registry" / "domains"
    if domains.is_dir():
        for shard in sorted(domains.glob("*.json")):
            add(_read_json(shard).get("tasks", []))
    return tasks


def _load_certified(root: Path) -> dict[str, dict]:
    """Certified skills from results/<id>/p90-cert.json plus their manifest fulfills."""
    certified: dict[str, dict] = {}
    results = root / "results"
    if not results.is_dir():
        return certified
    for cert_path in sorted(results.glob("*/p90-cert.json")):
        cert = _read_json(cert_path)
        if cert.get("certified") is not True:
            continue
        skill_id = str(cert.get("skill_id") or cert_path.parent.name)
        manifest = _read_json(root / "skills" / skill_id / "manifest.json")
        fulfills = [str(x) for x in manifest.get("fulfills", []) if isinstance(x, str)]
        certified[skill_id] = {
            "id": skill_id,
            "skill_path": f"skills/{skill_id}/SKILL.md",
            "fulfills": fulfills or [skill_id],
        }
    return certified


def _coverage(tasks: list[dict], certified: dict[str, dict]) -> dict[str, dict]:
    """Map registry task id -> the skill that covers it, flagged when certified."""
    covered: dict[str, dict] = {}
    for task in tasks:
        task_id = str(task.get("id") or "")
        raw = task.get("fulfilled_by")
        if not isinstance(raw, str) or not raw.startswith("skills/"):
            continue
        skill_id = raw.split("/", 1)[1]
        record = certified.get(skill_id)
        if record is None:
            continue
        covered[task_id] = {
            "skill": skill_id,
            "skill_path": record["skill_path"],
            "certified": True,
        }
    for skill_id, record in certified.items():
        for task_id in record["fulfills"]:
            covered.setdefault(
                task_id,
                {
                    "skill": skill_id,
                    "skill_path": record["skill_path"],
                    "certified": True,
                },
            )
    return covered


def _score_task(task: dict, query: str) -> float:
    """Mirror p90.catalog.search_catalog relevance so the card matches `p90 search`."""
    q = query.strip().lower()
    if not q:
        return 0.0
    q_tokens = _tokenize(q)
    task_id = str(task.get("id", "")).lower()
    title = str(task.get("title", "")).lower()
    scope = str(task.get("scope", "")).lower()
    domain = str(task.get("domain", "")).lower()
    tags = " ".join(str(tag) for tag in task.get("tags", []) or []).lower()
    checker = str(task.get("checker", "")).lower()

    score = 0.0
    if q == task_id:
        score += 100.0
    elif q in task_id:
        score += 40.0
    if q in title:
        score += 30.0
    if q in scope:
        score += 25.0
    if q in tags:
        score += 25.0

    id_tokens = _tokenize(task_id.replace("-", " "))
    title_tokens = _tokenize(title)
    scope_tokens = _tokenize(scope)
    tag_tokens = _tokenize(tags)
    other_tokens = _tokenize(f"{domain} {checker}")

    for tok in q_tokens:
        if tok in id_tokens:
            score += 14.0
        if tok in tag_tokens:
            score += 12.0
        if tok in title_tokens:
            score += 9.0
        if tok in scope_tokens:
            score += 7.0
        if tok in other_tokens:
            score += 4.0
        if len(tok) >= 4:
            stem = tok[:-1] if tok.endswith("s") else tok
            if any(
                t.startswith(stem) or stem.startswith(t)
                for t in (id_tokens | tag_tokens | title_tokens | scope_tokens)
                if len(t) >= 4
            ):
                score += 5.0
    return score


def _rank(
    tasks: list[dict], query: str, covered: dict[str, dict], limit: int
) -> list[tuple[float, dict]]:
    if not query.strip():
        # Empty query: show tasks already covered by a certified skill.
        rows = [(0.0, task) for task in tasks if str(task.get("id") or "") in covered]
        return rows[:limit]
    scored: list[tuple[float, dict]] = []
    for task in tasks:
        score = _score_task(task, query)
        if score <= 0:
            continue
        if str(task.get("id") or "") in covered:
            score += 8.0
        scored.append((score, task))
    scored.sort(
        key=lambda pair: (
            -pair[0],
            0 if str(pair[1].get("id") or "") in covered else 1,
            str(pair[1].get("id") or ""),
        )
    )
    return scored[:limit]


def _hits(ranked: list[tuple[float, dict]], covered: dict[str, dict]) -> list[dict]:
    hits = []
    for score, task in ranked:
        task_id = str(task.get("id") or "")
        cover = covered.get(task_id, {})
        hits.append(
            {
                "id": task_id,
                "title": str(task.get("title") or task_id),
                "domain": str(task.get("domain") or ""),
                "score": round(score, 2),
                "certified": bool(cover.get("certified")),
                "skill": cover.get("skill_path"),
            }
        )
    return hits


def _shell_quote(text: str) -> str:
    return (
        '"'
        + text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
        + '"'
    )


def _next_command(root: Path | None, query: str, hits: list[dict]) -> str:
    quoted = _shell_quote(query)
    if root is None:
        return f"p90 search --remote {quoted}"
    top = hits[0] if hits else {}
    skill = top.get("skill")
    if isinstance(skill, str) and skill:
        return f"cd {_shell_quote(str(root))} && cat {skill}"
    return f"cd {_shell_quote(str(root))} && {SEARCH_HINT} {quoted}"


def build_card(
    query: str,
    *,
    root: Path | None = None,
    limit: int = DEFAULT_LIMIT,
    explicit_root: str | None = None,
) -> dict:
    resolved = root if root is not None else _find_repo_root(explicit_root)
    tasks: list[dict] = []
    certified: dict[str, dict] = {}
    covered: dict[str, dict] = {}
    if resolved is not None:
        tasks = _load_tasks(resolved)
        certified = _load_certified(resolved)
        covered = _coverage(tasks, certified)
    ranked = _rank(tasks, query, covered, max(1, limit))
    hits = _hits(ranked, covered)
    card = {
        "tool": "p90-resume",
        "version": CARD_VERSION,
        "rule": RULE,
        "repo_root": str(resolved) if resolved is not None else None,
        "repo_found": resolved is not None,
        "query": query,
        "registry_tasks": len(tasks),
        "certified_skills": len(certified),
        "hits": hits,
        "next_command": _next_command(resolved, query, hits),
        "search_command": f"{SEARCH_HINT} {_shell_quote(query)}",
    }
    if resolved is None:
        card["note"] = (
            "project-90 checkout not found; run the remote search from anywhere, "
            "then clone or point --root at the checkout."
        )
    return card


def _render_text(card: dict) -> str:
    root = card.get("repo_root") or "checkout not found"
    lines = [
        f"P90 resume | {card.get('registry_tasks', 0)} tasks | "
        f"{card.get('certified_skills', 0)} certified skills",
        f"repo: {root}",
        f"query: {card.get('query') or '(none)'}",
    ]
    for hit in card.get("hits", []):
        mark = "certified" if hit.get("certified") else "open"
        lines.append(f"  {hit.get('id')} [{mark}] {hit.get('title')}")
    lines.append(f"rule: {card.get('rule')}")
    lines.append(f"next: {card.get('next_command')}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="resume.py",
        description="Print a P90 resume card: repo root, counts, top registry hits, next command.",
    )
    parser.add_argument(
        "query", nargs="*", help="the repetitive task you are about to do"
    )
    parser.add_argument(
        "--json", action="store_true", help="machine-readable JSON card (default)"
    )
    parser.add_argument(
        "--text", action="store_true", help="short human-readable card instead of JSON"
    )
    parser.add_argument("--pretty", action="store_true", help="indent the JSON card")
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"hits to show (default {DEFAULT_LIMIT})",
    )
    parser.add_argument(
        "--root", default=None, help="project-90 checkout root (default: auto-detect)"
    )
    args = parser.parse_args(argv)

    query = " ".join(args.query).strip()
    card = build_card(query, limit=args.limit, explicit_root=args.root)
    if args.text:
        print(_render_text(card))
    elif args.pretty:
        print(json.dumps(card, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(card, separators=(",", ":"), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
