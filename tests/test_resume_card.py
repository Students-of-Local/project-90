"""The P90 resume card: an agent that lost its context must still find the certified skill.

Runs the real script from an unrelated working directory, the way a compacted session in another
harness would, and checks the card is valid JSON with the promised keys and a runnable next command.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skill" / "scripts" / "resume.py"
RULE = "Run `p90 search` before writing a repetitive answer; never re-derive a certified skill from memory."
QUERY = "conventional commit message from a git diff"


class ResumeCard(unittest.TestCase):
    def run_card(
        self, *args: str, timeout: int = 60
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            return subprocess.run(
                [sys.executable, str(SCRIPT), *args],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

    def card(self, *args: str) -> dict:
        done = self.run_card(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        try:
            return json.loads(done.stdout)
        except (
            json.JSONDecodeError
        ) as exc:  # pragma: no cover - failure message matters
            self.fail(f"resume.py did not print JSON: {exc}: {done.stdout[:400]}")

    def assert_card_shape(self, card: dict) -> None:
        for key in (
            "repo_root",
            "registry_tasks",
            "certified_skills",
            "hits",
            "next_command",
            "rule",
        ):
            self.assertIn(key, card)
        self.assertEqual(card["rule"], RULE)
        self.assertIn("p90 search", card["rule"])
        self.assertIsInstance(card["registry_tasks"], int)
        self.assertIsInstance(card["certified_skills"], int)
        self.assertIsInstance(card["hits"], list)
        self.assertIsInstance(card["next_command"], str)
        self.assertTrue(card["next_command"].strip(), "next_command must not be empty")

    def test_default_card_is_json_from_a_foreign_cwd(self) -> None:
        card = self.card(QUERY)
        self.assert_card_shape(card)
        self.assertEqual(card["repo_root"], str(ROOT))
        self.assertTrue(card["repo_found"])
        self.assertGreater(card["registry_tasks"], 1000)
        self.assertGreaterEqual(card["certified_skills"], 1)
        self.assertEqual(len(card["hits"]), 5)

        top = card["hits"][0]
        self.assertEqual(top["id"], "conventional-commit")
        self.assertTrue(top["certified"])
        self.assertEqual(top["skill"], "skills/conventional-commit/SKILL.md")
        self.assertTrue((ROOT / top["skill"]).is_file())

        self.assertIn("skills/conventional-commit/SKILL.md", card["next_command"])
        self.assertIn(QUERY, card["search_command"])

    def test_json_flag_and_limit(self) -> None:
        card = self.card("--json", "--limit", "2", QUERY)
        self.assert_card_shape(card)
        self.assertEqual(len(card["hits"]), 2)
        self.assertEqual(card["hits"][0]["id"], "conventional-commit")

    def test_pretty_json_still_parses(self) -> None:
        done = self.run_card("--pretty", QUERY)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("\n  ", done.stdout)
        self.assert_card_shape(json.loads(done.stdout))

    def test_text_card_is_short_and_names_the_next_command(self) -> None:
        done = self.run_card("--text", QUERY)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("P90 resume", done.stdout)
        self.assertIn("next:", done.stdout)
        self.assertNotIn("{", done.stdout.splitlines()[0])

    def test_no_match_points_at_search(self) -> None:
        card = self.card("qqzzxx")
        self.assert_card_shape(card)
        self.assertEqual(card["hits"], [])
        self.assertIn("p90 search", card["next_command"])

    def test_empty_query_lists_certified_work(self) -> None:
        card = self.card()
        self.assert_card_shape(card)
        self.assertEqual(len(card["hits"]), 5)
        self.assertTrue(all(hit["certified"] for hit in card["hits"]))
        self.assertIn("skills/", card["next_command"])

    def test_cwd_does_not_need_to_be_the_checkout(self) -> None:
        # run_card already uses a temporary cwd; prove the card resolves the real checkout.
        card = self.card("invoice text to JSON")
        self.assertEqual(Path(card["repo_root"]), ROOT)
        self.assertTrue((ROOT / "registry" / "tasks.json").is_file())
        self.assertEqual(card["hits"][0]["id"], "invoice-extract")


if __name__ == "__main__":
    unittest.main()
