#!/usr/bin/env python3
"""Determine fail-closed CI scope for pull_request vs push runs.

When a pull_request modifies ONLY existing skill packages, their results,
existing skill unit tests, and generated catalog/scoreboard/site outputs,
returns ``scope=skills`` with the exact sanitized list of changed skills and
test modules so PR CI runs targeted tests + honesty audits while full-repo
sweeps remain enforced on push to main and on any framework, deletion, or CI edit.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess

ALLOWED_GENERATED = {
    "README.md",
    "docs/SCOREBOARD.md",
    "site/catalog.json",
    "site/status.json",
    "site/index.html",
}

SKILL_RE = re.compile(r"^(?:skills|results)/([A-Za-z0-9][A-Za-z0-9._-]*)/.+")
SKILL_TEST_RE = re.compile(r"^tests/skills/(test_[A-Za-z0-9_]+\.py)$")
SAFE_SKILL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SAFE_TEST_PATH_RE = re.compile(r"^tests/(?:skills/)?test_[A-Za-z0-9_]+\.py$")


def _full(reason: str) -> dict[str, object]:
    return {"scope": "full", "reason": reason, "skills": [], "tests": []}


def _is_safe_path(raw: str) -> bool:
    if not raw or raw != raw.strip():
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in raw):
        return False
    if "\n" in raw or "\r" in raw or "\x00" in raw:
        return False
    return True


def classify_paths(paths: list[str], repo_root: Path) -> dict[str, object]:
    if not paths:
        return _full("empty-diff")

    skills: set[str] = set()
    tests: set[str] = set()

    for raw in paths:
        if not _is_safe_path(raw):
            return _full("unsafe-path")
        if raw in ALLOWED_GENERATED:
            if not (repo_root / raw).is_file():
                return _full("deleted-generated")
            continue
        m_skill = SKILL_RE.match(raw)
        if m_skill:
            sid = m_skill.group(1)
            if not SAFE_SKILL_ID_RE.fullmatch(sid):
                return _full("unsafe-skill-id")
            if not (repo_root / "skills" / sid / "manifest.json").is_file():
                return _full("missing-skill-manifest")
            if not (repo_root / raw).is_file():
                return _full("deleted-skill-file")
            skills.add(sid)
            continue
        m_test = SKILL_TEST_RE.match(raw)
        if m_test:
            if not (repo_root / raw).is_file():
                return _full("deleted-skill-test")
            tests.add(raw)
            continue
        return _full("non-skill-path")

    if not skills:
        return _full("no-existing-skills-changed")

    tests_skills_dir = repo_root / "tests" / "skills"
    for sid in sorted(skills):
        prefix = f"test_{re.sub(r'[^A-Za-z0-9]+', '_', sid)}"
        if tests_skills_dir.is_dir():
            for cand_path in sorted(tests_skills_dir.glob(f"{prefix}*.py")):
                rel = f"tests/skills/{cand_path.name}"
                if cand_path.is_file() and SAFE_TEST_PATH_RE.fullmatch(rel):
                    tests.add(rel)

    if (repo_root / "tests" / "test_live_status.py").is_file():
        tests.add("tests/test_live_status.py")

    if not tests:
        return _full("no-matching-tests")

    sorted_skills = sorted(skills)
    sorted_tests = sorted(tests)
    if not all(SAFE_SKILL_ID_RE.fullmatch(s) for s in sorted_skills):
        return _full("unsafe-skill-output")
    if not all(SAFE_TEST_PATH_RE.fullmatch(t) for t in sorted_tests):
        return _full("unsafe-test-output")

    return {
        "scope": "skills",
        "reason": f"skill-only-pr:{len(sorted_skills)}",
        "skills": sorted_skills,
        "tests": sorted_tests,
    }


def git_changed_paths(repo_root: Path, base_ref: str) -> list[str] | None:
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
        safe_ev = re.sub(r"[^A-Za-z0-9_.-]+", "_", args.event) or "unknown"
        result = _full(f"event:{safe_ev}")
    else:
        paths = git_changed_paths(root, args.base_ref)
        result = _full("git-diff-failed") if paths is None else classify_paths(paths, root)

    lines = [
        f"scope={result['scope']}",
        f"reason={result['reason']}",
        f"skills={' '.join(result['skills'])}",
        f"tests={' '.join(result['tests'])}",
    ]
    assert all("\n" not in ln and "\r" not in ln for ln in lines)
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as fh:
            for ln in lines:
                fh.write(ln + "\n")
    for ln in lines:
        print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
