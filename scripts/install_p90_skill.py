#!/usr/bin/env python3
"""Link the portable P90 skill into each harness's skill directory.

The repository's `skill/` directory is the portable P90 meta-skill. Every harness
listed below reads skills from its own directory, so the same directory is linked
as `P90` into all of them:

    Claude Code     ~/.claude/skills/P90
    Codex           ~/.codex/skills/P90
    Shared agents   ~/.agents/skills/P90
    Pi              ~/.pi/agent/skills/P90
    OMP             ~/.omp/agent/skills/P90
    OpenCode        ~/.config/opencode/skills/P90

`--check` (the default) changes nothing and exits 1 if any link is missing, points
elsewhere, or the path is a real file or directory. `--apply` creates parent
directories, then creates the missing links. An existing symlink that already
points at this repository's `skill/` is OK and is left alone. Anything else is
refused and left untouched: this script never deletes or replaces a path.

Exit codes: 0 every link is correct, 1 a link is missing or refused, 2 the source
skill directory is missing.

Standard library only.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_SOURCE = REPO_ROOT / "skill"
SKILL_NAME = "P90"

STATE_OK = "OK"
STATE_MISSING = "MISSING"
STATE_LINKED = "LINKED"
STATE_REFUSE = "REFUSE"


@dataclass(frozen=True)
class Target:
    key: str
    label: str
    parts: tuple[str, ...]


TARGETS: tuple[Target, ...] = (
    Target("claude-code", "Claude Code", (".claude", "skills", SKILL_NAME)),
    Target("codex", "Codex", (".codex", "skills", SKILL_NAME)),
    Target("shared-agents", "Shared agents", (".agents", "skills", SKILL_NAME)),
    Target("pi", "Pi", (".pi", "agent", "skills", SKILL_NAME)),
    Target("omp", "OMP", (".omp", "agent", "skills", SKILL_NAME)),
    Target("opencode", "OpenCode", (".config", "opencode", "skills", SKILL_NAME)),
)


def classify(path: Path, source: Path) -> tuple[str, str]:
    """Return (state, detail) for one target path without changing anything."""
    if path.is_symlink():
        try:
            resolved = path.resolve(strict=True)
        except OSError:
            return STATE_REFUSE, "broken symlink, left untouched"
        if resolved == source:
            return STATE_OK, ""
        return STATE_REFUSE, f"symlink to {resolved}, left untouched"

    if path.exists():
        if path.is_dir():
            return STATE_REFUSE, "real directory, left untouched"
        return STATE_REFUSE, "real file, left untouched"

    parent = path.parent
    if parent.exists() and not parent.is_dir():
        return STATE_REFUSE, f"{parent} is not a directory"
    if not parent.exists():
        return STATE_MISSING, "parent directory missing"
    return STATE_MISSING, "link not installed"


def display(state: str, target: Target, path: Path, source: Path, detail: str) -> str:
    line = f"{state:<7} {target.key:<13} {path}"
    if state in (STATE_OK, STATE_LINKED):
        line += f" -> {source}"
    elif detail:
        line += f"  ({detail})"
    return line


def install(path: Path, source: Path) -> tuple[str, str]:
    """Create the link at path. Caller has already classified it as missing."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(source, path, target_is_directory=True)
    except FileExistsError:
        return classify(path, source)
    except OSError as exc:
        return STATE_REFUSE, f"could not create link: {exc}"
    return STATE_LINKED, ""


def run(home: Path, apply: bool) -> int:
    if not (SKILL_SOURCE / "SKILL.md").is_file():
        print(
            f"error: {SKILL_SOURCE / 'SKILL.md'} not found; run this from the project-90 checkout",
            file=sys.stderr,
        )
        return 2

    source = SKILL_SOURCE.resolve()
    counts = {STATE_OK: 0, STATE_LINKED: 0, STATE_MISSING: 0, STATE_REFUSE: 0}

    for target in TARGETS:
        path = home.joinpath(*target.parts)
        state, detail = classify(path, source)
        if apply and state == STATE_MISSING:
            state, detail = install(path, source)
            if state == STATE_OK:
                state, detail = STATE_LINKED, ""
        counts[state] += 1
        print(display(state, target, path, source, detail))

    problems = counts[STATE_MISSING] + counts[STATE_REFUSE]
    mode = "apply" if apply else "check"
    print(
        f"P90 skill {mode}: {counts[STATE_OK]} ok, {counts[STATE_LINKED]} linked, "
        f"{counts[STATE_MISSING]} missing, {counts[STATE_REFUSE]} refused"
    )
    if problems and not apply:
        print("Next: PYTHONPATH=src python3 scripts/install_p90_skill.py --apply")
    return 0 if problems == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check or install the portable P90 skill link in every harness skill directory.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check", action="store_true", help="report only; change nothing (default)"
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="create missing links and parent directories",
    )
    parser.add_argument(
        "--home", type=Path, default=None, help="home directory to use instead of $HOME"
    )
    args = parser.parse_args(argv)

    home = (args.home or Path.home()).expanduser()
    return run(home, apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
