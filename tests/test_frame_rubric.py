"""The pre-registered rubric states every rule the frame code enforces, in words that can be checked."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
FRAME_DIR = ROOT / "research" / "frame"
# SHA-256 of the labeler text between the rubric markers. A new value voids every label made so far.
LABELER_TEXT_SHA256 = "2aba69a44afeac1946bf5bbf597d981acb67ef58e79e947d86d317bad07f688b"

from p90 import frame  # noqa: E402
from p90.frame_label import MAX_ATTEMPTS  # noqa: E402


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

    def test_post_label_rubric_blob_is_unchanged_and_amendment_records_cutover(self) -> None:
        manifest = json.loads((FRAME_DIR / "labels" / "manifest.json").read_text(encoding="utf-8"))
        rubric_sha = hashlib.sha256((FRAME_DIR / "RUBRIC.md").read_bytes()).hexdigest()
        self.assertEqual(set(manifest["rubric_sha256"].values()), {rubric_sha})
        amendments = (FRAME_DIR / "AMENDMENTS.md").read_text(encoding="utf-8")
        for fact in (
            "2026-12-05",
            "`baidu/ernie-5.5-flash-preview:free` when any xAI model wrote skill text, else `grok-4.7-medium`",
            "`gemini-3.8-flash` / `claude-sonnet-5-5`",
        ):
            self.assertIn(fact, amendments)

    def test_attempts_are_defined_and_logged(self) -> None:
        item = rubric_item(10)
        for fact in ("`p90 eval --split heldout`", "`p90 certify`", "`research/frame/attempts/<skill>.jsonl`", "reads every skill's log",
                     "3 attempts", "cannot be written", "`__pycache__`"):
            self.assertIn(fact, item)

    def test_c18_refusal_amendment_leaves_the_labeler_text_unchanged(self) -> None:
        block = frame.rubric_block((FRAME_DIR / "RUBRIC.md").read_text(encoding="utf-8"), "RUBRIC.md")
        self.assertEqual(hashlib.sha256(block.encode("utf-8")).hexdigest(), LABELER_TEXT_SHA256)
        main = subprocess.run(["git", "-C", str(ROOT), "show", "origin/main:research/frame/RUBRIC.md"],
                              capture_output=True, text=True)
        if main.returncode == 0:  # CI's shallow checkout has no origin/main; the pinned hash still holds there
            self.assertEqual(frame.rubric_block(main.stdout, "origin/main"), block)
        for number, facts in ((2, ("Amended 2026-12-01", "`refusal`", "`SAFETY`, `PROHIBITED_CONTENT`, `BLOCKLIST` or `SPII`",
                                   f"retry cap of {MAX_ATTEMPTS} tries", '`{"task_id", "refused", "tries"}`')),
                              (3, ("Kappa leaves out every statement with a first-pass refusal record",
                                   "publishes how many statements it used")),
                              (4, ("which sees only the labels that exist", "the statement is out of the frame",
                                   "Each labeler's refusal count is published")),
                              (5, ("A statement is left out of label error when its recheck or its adjudicator "
                                   "row is a refusal record.",))):
            for fact in facts:
                self.assertIn(fact, rubric_item(number))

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
