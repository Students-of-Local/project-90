"""The pre-registered rubric states every rule the frame code enforces, in words that can be checked."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAME_DIR = ROOT / "research" / "frame"


def rubric_item(number: int) -> str:
    text = (FRAME_DIR / "RUBRIC.md").read_text(encoding="utf-8")
    match = re.search(rf"^{number}\. \*\*.*?(?=^\d+\. \*\*|^<!-- rubric:begin -->)", text, re.M | re.S)
    if match is None:
        raise AssertionError(f"RUBRIC.md has no item {number}")
    return " ".join(match.group(0).split())


class TestRubricText(unittest.TestCase):
    def test_lock_rule_counts_commits_on_origin_main(self) -> None:
        item = rubric_item(7)
        self.assertNotIn("exactly one commit ever touched", item)
        self.assertIn("exactly one commit on `origin/main` touched it", item)
        self.assertIn("history too shallow; fetch full history", item)

    def test_seed_comes_from_a_beacon_after_the_lock_is_public(self) -> None:
        item = rubric_item(8)
        for fact in ("52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971", "genesis 1692803367",
                     "period 3 seconds", "`M + 60` seconds", "https://api.drand.sh", "https://drand.cloudflare.com",
                     "/<chain hash>/public/<R>", "commits/<lock commit>/pulls", "without a pull request is refused",
                     "round R not yet published; draw after <time>", "`int(seed_sha256, 16) % 2**63`"):
            self.assertIn(fact, item)
        # The old seed came from frame membership, so the sample was computable before the freeze.
        self.assertNotIn("The seed is `int(ids_sha256, 16)", item)

    def test_reconcile_reads_only_published_labels(self) -> None:
        self.assertIn("is on `origin/main` exactly as committed here", rubric_item(6))

    def test_coverage_check_binds_once_per_skill_hash(self) -> None:
        item = rubric_item(9)
        for fact in ("`gemini-3.8-flash` when the skill's author model is a Claude model, else `claude-sonnet-5-5`",
                     "temperature 0", "`research/frame/COVERAGE.md`", "`research/frame/coverage/<skill>.jsonl`", "one check per (task ID, skill content hash)",
                     "the first logged verdict binds", "a new attempt under item 10", "`onet_task_ids`"):
            self.assertIn(fact, item)

    def test_attempts_are_defined_and_logged(self) -> None:
        item = rubric_item(10)
        for fact in ("`p90 eval --split heldout`", "`p90 certify`", "`research/frame/attempts/<skill>.jsonl`", "reads every skill's log",
                     "3 attempts", "cannot be written", "`__pycache__`"):
            self.assertIn(fact, item)

    def test_coverage_prompt_is_committed_between_markers(self) -> None:
        text = (FRAME_DIR / "COVERAGE.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("<!-- coverage:begin -->"), 1)
        self.assertEqual(text.count("<!-- coverage:end -->"), 1)
        body = text.split("<!-- coverage:begin -->")[1].split("<!-- coverage:end -->")[0]
        for verdict in ('"represents"', '"narrower"', '"different"'):
            self.assertIn(verdict, body)

    def test_coverage_prompt_stays_lf(self) -> None:
        out = subprocess.run(["git", "-C", str(ROOT), "check-attr", "eol", "--", "research/frame/COVERAGE.md"],
                             check=True, capture_output=True, text=True).stdout
        self.assertIn("eol: lf", out)


if __name__ == "__main__":
    unittest.main()
