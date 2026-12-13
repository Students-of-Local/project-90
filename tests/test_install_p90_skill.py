"""Tests for scripts/install_p90_skill.py using a temporary HOME (no real home changes)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "install_p90_skill.py"
SOURCE = (ROOT / "skill").resolve()

TARGETS = {
    "claude-code": (".claude", "skills", "P90"),
    "codex": (".codex", "skills", "P90"),
    "shared-agents": (".agents", "skills", "P90"),
    "pi": (".pi", "agent", "skills", "P90"),
    "omp": (".omp", "agent", "skills", "P90"),
    "opencode": (".config", "opencode", "skills", "P90"),
}


def target_path(home: Path, key: str) -> Path:
    return home.joinpath(*TARGETS[key])


def run_installer(home: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["PYTHONPATH"] = str(ROOT / "src")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--home", str(home), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def state_lines(stdout: str) -> dict[str, str]:
    """Map each harness key to the state word that starts its output line."""
    found: dict[str, str] = {}
    for line in stdout.splitlines():
        parts = line.split()
        if (
            len(parts) >= 2
            and parts[1] in TARGETS
            and parts[0] in {"OK", "MISSING", "LINKED", "REFUSE"}
        ):
            found[parts[1]] = parts[0]
    return found


class InstallerTests(unittest.TestCase):
    def test_check_fails_before_apply_and_changes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            result = run_installer(home)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(
                state_lines(result.stdout), {key: "MISSING" for key in TARGETS}
            )
            for key in TARGETS:
                self.assertFalse(target_path(home, key).exists(), key)
                self.assertFalse(target_path(home, key).is_symlink(), key)
            for parent in (".claude", ".codex", ".agents", ".pi", ".omp", ".config"):
                self.assertFalse((home / parent).exists(), parent)

    def test_apply_creates_all_six_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            result = run_installer(home, "--apply")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(
                state_lines(result.stdout), {key: "LINKED" for key in TARGETS}
            )
            for key in TARGETS:
                path = target_path(home, key)
                self.assertTrue(path.is_symlink(), key)
                self.assertEqual(path.resolve(), SOURCE, key)
                self.assertEqual(os.readlink(path), str(SOURCE), key)
                self.assertTrue((path / "SKILL.md").is_file(), key)

    def test_apply_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            first = run_installer(home, "--apply")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            before = {
                key: (
                    target_path(home, key).lstat().st_ino,
                    target_path(home, key).lstat().st_mtime_ns,
                )
                for key in TARGETS
            }

            second = run_installer(home, "--apply")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(state_lines(second.stdout), {key: "OK" for key in TARGETS})
            after = {
                key: (
                    target_path(home, key).lstat().st_ino,
                    target_path(home, key).lstat().st_mtime_ns,
                )
                for key in TARGETS
            }
            self.assertEqual(before, after)

            check = run_installer(home)
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertEqual(state_lines(check.stdout), {key: "OK" for key in TARGETS})

    def test_real_directory_is_refused_and_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            occupied = target_path(home, "claude-code")
            occupied.mkdir(parents=True)
            marker = occupied / "mine.txt"
            marker.write_text("keep me", encoding="utf-8")

            result = run_installer(home, "--apply")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            states = state_lines(result.stdout)
            self.assertEqual(states["claude-code"], "REFUSE")
            self.assertEqual(states["codex"], "LINKED")
            self.assertFalse(occupied.is_symlink())
            self.assertTrue(occupied.is_dir())
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep me")
            self.assertEqual(
                sorted(item.name for item in occupied.iterdir()), ["mine.txt"]
            )

    def test_other_symlink_is_refused_and_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            elsewhere = home / "elsewhere"
            elsewhere.mkdir()
            link = target_path(home, "codex")
            link.parent.mkdir(parents=True)
            os.symlink(elsewhere, link)

            result = run_installer(home, "--apply")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(state_lines(result.stdout)["codex"], "REFUSE")
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.path.realpath(link), os.path.realpath(elsewhere))
            self.assertEqual(os.readlink(link), str(elsewhere))


if __name__ == "__main__":
    unittest.main()
