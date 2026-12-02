"""Generator-stage refusal of older specs that fail current closed-text or answer-key gates."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import GATES, Author, closed_text_problem, protocol
from p90.factory.family import family_sha256, load_family
from p90.factory.generate import answer_key_problem
from p90.factory.outcomes import outcomes
from p90.factory.queue import OlderSpec, StageContext
from tests.factory_family_fixtures import (
    FAMILY_ID, ROOT, FakeRouter, context, make_worktree, spec_commit, test_sandbox,
)
from tests.test_factory_queue import QueueHarness

FIXTURES = ROOT / "tests" / "fixtures" / "older_spec"


def load_fixture_spec(family_id: str) -> tuple[dict, dict, str]:
    family = json.loads((ROOT / "factory" / "families" / f"{family_id}.json").read_text(encoding="utf-8"))
    manifest = json.loads((FIXTURES / family_id / "manifest.json").read_text(encoding="utf-8"))
    answer_py = (FIXTURES / family_id / "scripts" / "answer.py").read_text(encoding="utf-8")
    return family, manifest, answer_py


def stage_spec_files(worktree: Path, family_id: str, family: dict, manifest: dict, answer_py: str) -> None:
    fam_path = worktree / "factory" / "families" / f"{family_id}.json"
    fam_path.parent.mkdir(parents=True, exist_ok=True)
    fam_path.write_text(json.dumps(family, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    skill_dir = worktree / "skills" / family_id
    (skill_dir / "scripts").mkdir(parents=True, exist_ok=True)
    (skill_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (skill_dir / "scripts" / "answer.py").write_text(answer_py, encoding="utf-8")

    record = protocol(family, family_sha256(worktree, family_id), "student-1")
    assert record["gates"] == list(GATES)
    (skill_dir / "protocol.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def stable_s0678_spec(manifest: dict) -> tuple[dict, str]:
    """s0678 manifest + answer.py keeping every source in catalog order with decision and position."""
    fixed = copy.deepcopy(manifest)
    item = fixed["output_schema"]["properties"]["entries"]["items"]
    fixed["output_schema"]["properties"]["entries"]["items"] = {
        **item,
        "required": ["author", "year", "title", "level", "decision", "position"],
        "properties": {
            **item["properties"],
            "decision": {"type": "string", "enum": ["include", "exclude"]},
            "position": {"type": "integer"},
        },
    }
    answer_py = '''"""Compute the alignment-stable bibliography answer from facts."""
from __future__ import annotations


def answer(facts: dict) -> dict:
    level, count = facts["level"], facts["count"]
    picked = [i for i, s in enumerate(facts["sources"]) if s["level"] == level][:count]
    rank = {i: n + 1 for n, i in enumerate(picked)}
    return {
        "entries": [
            {
                "author": s["author"],
                "year": int(s["year"]),
                "title": s["title"],
                "level": s["level"],
                "decision": "include" if i in rank else "exclude",
                "position": rank.get(i, 0),
            }
            for i, s in enumerate(facts["sources"])
        ]
    }
'''
    return fixed, answer_py


class OlderSpecAnswerKeyAndClosedTextGates(unittest.TestCase):
    def make_author(self, root: Path) -> tuple[Author, FakeRouter]:
        router = FakeRouter(root / "ledger", [])
        author = Author(router=router, sandbox=test_sandbox, model="student-1", state=root / "state")
        return author, router

    def test_s0678_pre_196_spec_with_current_gates_is_refused_as_older_spec(self) -> None:
        family, manifest, answer_py = load_fixture_spec("s0678")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = root / "worktree"
            stage_spec_files(worktree, "s0678", family, manifest, answer_py)
            author, router = self.make_author(root)
            ctx = StageContext("s0678", "generator", (0, 1, 2), worktree, "", lambda rows: len(rows))

            expected_msg = (
                r"^generator refused: the spec fails the current answer key gate "
                r"\(x-from-fact index alignment on entries\[\]\.author\); rewind the family$"
            )
            with self.assertRaisesRegex(OlderSpec, expected_msg):
                author.refuse_an_older_spec(ctx, manifest, family)

            with self.assertRaisesRegex(OlderSpec, expected_msg):
                author(ctx)
            self.assertEqual(router.calls, [])
            self.assertEqual(outcomes(router.ledger), [])

    def test_s0750_pre_196_spec_with_current_gates_is_refused_as_older_spec(self) -> None:
        family, manifest, answer_py = load_fixture_spec("s0750")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = root / "worktree"
            stage_spec_files(worktree, "s0750", family, manifest, answer_py)
            author, router = self.make_author(root)
            ctx = StageContext("s0750", "generator", (0, 1, 2), worktree, "", lambda rows: len(rows))

            expected_msg = (
                r"^generator refused: the spec fails the current answer key gate "
                r"\(x-from-fact index alignment on corrections\[\]\.transcribed\); rewind the family$"
            )
            with self.assertRaisesRegex(OlderSpec, expected_msg):
                author.refuse_an_older_spec(ctx, manifest, family)
            self.assertEqual(router.calls, [])
            self.assertEqual(outcomes(router.ledger), [])

    def test_closed_text_failure_with_current_gates_is_refused_as_older_spec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = make_worktree(root)
            spec_commit(worktree)
            manifest = json.loads((worktree / "skills" / FAMILY_ID / "manifest.json").read_text(encoding="utf-8"))
            del manifest["output_schema"]["properties"]["name"]["x-from-fact"]
            (worktree / "skills" / FAMILY_ID / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            author, router = self.make_author(root)
            ctx = context(worktree, "generator", lambda rows: len(rows))
            with self.assertRaisesRegex(
                OlderSpec, r"^generator refused: the spec fails the current closed text \(name\); rewind the family$"
            ):
                author.refuse_an_older_spec(ctx, manifest, load_family(worktree, FAMILY_ID))
            self.assertEqual(router.calls, [])
            self.assertEqual(outcomes(router.ledger), [])

    def test_passing_fixture_and_alignment_stable_s0678_are_not_refused(self) -> None:
        # 1. Existing passing fixture passes refuse_an_older_spec.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = make_worktree(root)
            spec_commit(worktree)
            manifest = json.loads((worktree / "skills" / FAMILY_ID / "manifest.json").read_text(encoding="utf-8"))
            author, _ = self.make_author(root)
            ctx = context(worktree, "generator", lambda rows: len(rows))
            author.refuse_an_older_spec(ctx, manifest, load_family(worktree, FAMILY_ID))

        # 2. s0678 fixed to be alignment-stable passes closed_text_problem, answer_key_problem, and refuse_an_older_spec.
        family, orig_manifest, _ = load_fixture_spec("s0678")
        fixed_manifest, fixed_answer_py = stable_s0678_spec(orig_manifest)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = root / "worktree"
            stage_spec_files(worktree, "s0678", family, fixed_manifest, fixed_answer_py)
            answer_path = worktree / "skills" / "s0678" / "scripts" / "answer.py"
            self.assertIsNone(closed_text_problem(fixed_manifest))
            self.assertIsNone(answer_key_problem(fixed_manifest, answer_path, test_sandbox))

            author, _ = self.make_author(root)
            ctx = StageContext("s0678", "generator", (0, 1, 2), worktree, "", lambda rows: len(rows))
            author.refuse_an_older_spec(ctx, fixed_manifest, family)


class QueueRewindsOlderSpecFromAnswerKeyGate(QueueHarness):
    def test_queue_rewinds_s0678_older_spec_to_claimed_with_zero_attempts_and_no_outcome(self) -> None:
        family, manifest, answer_py = load_fixture_spec("s0678")
        fam_file = self.repo / "factory" / "families" / "s0678.json"
        fam_file.parent.mkdir(parents=True, exist_ok=True)
        fam_file.write_text(json.dumps(family, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "add family s0678")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")

        self.queue.add("s0678")
        claim = self.queue.row("s0678")["last_commit"]
        router = FakeRouter(self.root / "author-ledger", [])
        author = Author(router=router, sandbox=test_sandbox, model="student-1", state=self.state)

        def runner(ctx: StageContext) -> None:
            if ctx.stage == "spec":
                stage_spec_files(ctx.worktree, "s0678", family, manifest, answer_py)
            elif ctx.stage == "generator":
                author(ctx)
            else:
                raise AssertionError(f"unexpected stage {ctx.stage}")

        self.queue.resume(runner, "s0678")
        row = self.queue.row("s0678")
        self.assertEqual(
            (row["stage"], row["status"], row["attempts"], row["parked_reason"]),
            ("claimed", "queued", 0, ""),
        )
        remote_head = self.git(self.origin, "rev-parse", "factory/family-s0678")
        self.assertEqual(remote_head, row["last_commit"])
        self.assertEqual(
            self.git(self.repo, "rev-parse", f"{row['last_commit']}^{{tree}}"),
            self.git(self.repo, "rev-parse", f"{claim}^{{tree}}"),
        )
        self.assertEqual(router.calls, [])
        self.assertEqual(outcomes(router.ledger), [])

        log = self.state / "rewinds.jsonl"
        [line] = [json.loads(entry) for entry in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(line["family_id"], "s0678")
        self.assertEqual(line["stage_before"], "spec")
        self.assertEqual(line["cause"], "older factory")
        self.assertIn("x-from-fact index alignment on entries[].author", line["reason"])


if __name__ == "__main__":
    unittest.main()
