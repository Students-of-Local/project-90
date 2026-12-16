#!/usr/bin/env python3
"""Determine fail-closed CI scope for pull_request vs push runs.

When a pull_request modifies ONLY skill packages, their results, skill unit tests,
and generated catalog/scoreboard/site outputs, return ``scope=skills`` with the exact
list of changed skills and test modules so PR CI runs targeted tests + honesty audits
while full-repo sweeps remain enforced on push to main and on any framework/CI edit.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys

ALLOWED_GENERATED = {
    "README.md",
    "docs/SCOREBOARD.md",
    "site/catalog.json",
    "site/status.json",
    "site/index.html",
}

SKILL_RE = re.compile(r"^(?:skills|results)/([A-Za-z0-9][A-Za-z0-9._-]*)/")
SKILL_TEST_RE = re.compile(r"^tests/skills/(test_[A-Za-z0-9_]+\.py)$")


def classify_paths(paths: list[str], repo_root: Path) -> dict[str, object]:
    if not paths:
        return {"scope": "full", "reason": "empty-diff", "skills": [], "tests": []}

    skills: set[str] = set()
    tests: set[str] = set()

    for raw in paths:
        path = raw.strip()
        if not path:
            continue
        if path in ALLOWED_GENERATED:
            continue
        m_skill = SKILL_RE.match(path)
        if m_skill:
            sid = m_skill.group(1)
            if (repo_root / "skills" / sid / "manifest.json").is_file():
                skills.add(sid)
            continue
        m_test = SKILL_TEST_RE.match(path)
        if m_test:
            if (repo_root / path).is_file():
                tests.add(path)
            continue
        return {"scope": "full", "reason": f"non-skill-path:{path}", "skills": [], "tests": []}

    if not skills:
        return {"scope": "full", "reason": "no-existing-skills-changed", "skills": [], "tests": []}

    for sid in sorted(skills):
        cand = f"tests/skills/test_{sid.replace('-', '_')}_check.py"
        if (repo_root / cand).is_file():
            tests.add(cand)
    if (repo_root / "tests" / "test_live_status.py").is_file():
        tests.add("tests/test_live_status.py")

    return {
        "scope": "skills",
        "reason": f"skill-only-pr:{len(skills)}",
        "skills": sorted(skills),
        "tests": sorted(tests),
    }


def git_changed_paths(repo_root: Path, base_ref: str) -> list[str] | None:
    # GitHub pull_request checkouts with fetch-depth >= 2 have a synthetic merge commit
    # whose first parent (HEAD^1) is the exact base commit, avoiding any network fetch.
    parents = subprocess.run(
        ["git", "rev-list", "--parents", "-n", "1", "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if parents.returncode == 0 and len(parents.stdout.strip().split()) >= 3:
        diff = subprocess.run(
            ["git", "diff", "--no-renames", "--name-only", "-z", "HEAD^1", "HEAD"],
            cwd=repo_root,
            capture_output=True,
        )
        if diff.returncode == 0:
            return [chunk.decode("utf-8", errors="surrogateescape") for chunk in diff.stdout.split(b"\x00") if chunk]

    fetch = subprocess.run(
        ["git", "fetch", "--no-tags", "origin", f"+{base_ref}:refs/remotes/origin/{base_ref}"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if fetch.returncode != 0:
        return None
    diff = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", "-z", f"origin/{base_ref}...HEAD"],
        cwd=repo_root,
        capture_output=True,
    )
    if diff.returncode != 0:
        return None
    return [chunk.decode("utf-8", errors="surrogateescape") for chunk in diff.stdout.split(b"\x00") if chunk]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fail-closed CI scope classifier")
    ap.add_argument("--event", required=True)
    ap.add_argument("--base-ref", default="")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--github-output", default="")
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    if args.event != "pull_request" or not args.base_ref:
        result = {"scope": "full", "reason": f"event:{args.event}", "skills": [], "tests": []}
    else:
        paths = git_changed_paths(root, args.base_ref)
        if paths is None:
            result = {"scope": "full", "reason": "git-diff-failed", "skills": [], "tests": []}
        else:
            result = classify_paths(paths, root)

    lines = [
        f"scope={result['scope']}",
        f"reason={result['reason']}",
        f"skills={' '.join(result['skills'])}",
        f"tests={' '.join(result['tests'])}",
    ]
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as fh:
            for ln in lines:
                fh.write(ln + "\n")
    for ln in lines:
        print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
