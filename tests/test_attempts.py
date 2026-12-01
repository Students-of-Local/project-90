"""The attempt budget (RUBRIC.md item 10): every held-out run on an O*NET task is logged and capped."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import attempts  # noqa: E402
from p90.catalog import CertificationReport  # noqa: E402
from p90.cli import main  # noqa: E402

from tests.test_frame import git  # noqa: E402

SUMMARY = {"passed": 30, "total": 30, "failures": 0, "zero_failures": True, "pass_rate": 100.0,
           "avg_attempts": 1.0, "avg_latency_ms": 5.0, "median_tok_per_sec": 100.0}


class AttemptFixture(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skill = self.root / "skills" / "demo"
        (self.skill / "scripts" / "__pycache__").mkdir(parents=True)
        self.manifest = {"id": "demo", "onet_task_ids": ["2503", "15902"]}
        self.write_manifest()
        (self.skill / "SKILL.md").write_text("Reconcile the records.\n", encoding="utf-8")
        (self.skill / "scripts" / "check.py").write_text("print('ok')\n", encoding="utf-8")
        (self.skill / "scripts" / "__pycache__" / "check.cpython-314.pyc").write_bytes(b"\x00compiled")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "skill")

    def write_manifest(self) -> None:
        (self.skill / "manifest.json").write_text(json.dumps(self.manifest) + "\n", encoding="utf-8")

    def change_skill(self, n: int) -> None:
        (self.skill / "SKILL.md").write_text(f"Reconcile the records, version {n}.\n", encoding="utf-8")

    def log(self) -> list[dict]:
        return attempts.read_log(self.root)

    def refused(self, command: str, text: str) -> None:
        with self.assertRaises(attempts.AttemptError) as ctx:
            attempts.begin(self.root, "demo", command, "m")
        self.assertIn(text, str(ctx.exception))


class TestBudget(AttemptFixture):
    def test_skill_hash_covers_every_file_but_bytecode(self) -> None:
        lines = sorted(
            (f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(self.skill).as_posix()}\n"
             for p in self.skill.rglob("*") if p.is_file() and p.suffix != ".pyc"),
            key=lambda line: line[66:],
        )
        expected = hashlib.sha256("".join(lines).encode()).hexdigest()
        self.assertEqual(attempts.skill_sha256(self.skill), expected)
        (self.skill / "scripts" / "__pycache__" / "check.cpython-314.pyc").write_bytes(b"\x01other")
        self.assertEqual(attempts.skill_sha256(self.skill), expected)
        (self.skill / "evals").mkdir()
        (self.skill / "evals" / "heldout.jsonl").write_text("{}\n", encoding="utf-8")
        self.assertNotEqual(attempts.skill_sha256(self.skill), expected)

    def test_unchanged_skill_cannot_rerun_held_out(self) -> None:
        first = attempts.begin(self.root, "demo", "eval", "m")
        self.assertEqual(first["attempt"], {"2503": 1, "15902": 1})
        attempts.end(self.root, first, {"modes": {}})
        self.refused("eval", "already ran on O*NET task 2503 (attempt 1)")
        # Certify runs no model: it is logged under the same attempt, not a new one.
        again = attempts.begin(self.root, "demo", "certify", None)
        self.assertEqual(again["attempt"], {"2503": 1, "15902": 1})
        self.change_skill(2)
        self.assertEqual(attempts.begin(self.root, "demo", "eval", "m")["attempt"], {"2503": 2, "15902": 2})

    def test_a_task_gets_three_attempts(self) -> None:
        for n in range(1, 4):
            self.change_skill(n)
            self.assertEqual(attempts.begin(self.root, "demo", "eval", "m")["attempt"]["2503"], n)
        self.change_skill(4)
        self.refused("eval", "O*NET task 2503 already has 3 attempts")
        self.refused("certify", "O*NET task 2503 already has 3 attempts")
        # The budget is per task, across skills: another skill on 2503 is refused too.
        self.manifest = {"id": "demo", "onet_task_ids": ["2503"]}
        self.write_manifest()
        self.refused("eval", "already has 3 attempts")
        starts = [rec for rec in self.log() if rec["event"] == "start"]
        self.assertEqual(len(starts), 3)

    def test_each_skill_writes_its_own_log_and_the_budget_reads_them_all(self) -> None:
        for n in range(1, 3):
            self.change_skill(n)
            attempts.begin(self.root, "demo", "eval", "m")
        other = self.root / "skills" / "other"
        other.mkdir()
        (other / "manifest.json").write_text(json.dumps({"id": "other", "onet_task_ids": ["2503"]}), encoding="utf-8")
        self.assertEqual(attempts.begin(self.root, "other", "eval", "m")["attempt"], {"2503": 3})
        names = sorted(p.name for p in (self.root / attempts.ATTEMPTS_DIR).iterdir())
        self.assertEqual(names, ["demo.jsonl", "other.jsonl"])
        (other / "SKILL.md").write_text("changed\n", encoding="utf-8")
        with self.assertRaisesRegex(attempts.AttemptError, "already has 3 attempts"):
            attempts.begin(self.root, "other", "eval", "m")

    def test_a_legacy_single_log_still_counts(self) -> None:
        legacy = self.root / attempts.LEGACY_LOG
        legacy.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"event": "start", "skill": "old", "skill_sha256": f"h{n}", "task_ids": ["2503"], "utc": f"2026-01-0{n}T00:00:00Z"}
                for n in range(1, 4)]
        legacy.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        self.refused("eval", "O*NET task 2503 already has 3 attempts")

    def test_skill_without_onet_tasks_is_not_an_attempt(self) -> None:
        self.manifest = {"id": "demo"}
        self.write_manifest()
        self.assertIsNone(attempts.begin(self.root, "demo", "eval", "m"))
        self.assertFalse((self.root / attempts.ATTEMPTS_DIR).exists())
        self.manifest = {"id": "demo", "onet_task_ids": [2503]}
        self.write_manifest()
        self.refused("eval", "digit strings")

    def test_unwritable_log_refuses_the_run(self) -> None:
        (self.root / attempts.log_name("demo")).mkdir(parents=True)
        self.refused("eval", "cannot write research/frame/attempts/demo.jsonl")

    def test_log_must_keep_its_committed_records(self) -> None:
        attempts.end(self.root, attempts.begin(self.root, "demo", "eval", "m"), {"modes": {}})
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "attempt 1")
        (self.root / attempts.log_name("demo")).write_text("", encoding="utf-8")
        self.refused("eval", "no longer starts with its committed contents")

    def other_skill_logged(self) -> Path:
        """Another skill spends task 2503's whole budget and its log is committed."""
        log = self.root / attempts.log_name("prior")
        log.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"event": "start", "skill": "prior", "skill_sha256": f"p{n}", "task_ids": ["2503"], "command": "eval",
                 "utc": f"2026-01-0{n}T00:00:00Z"} for n in range(1, 4)]
        log.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "prior attempts")
        return log

    def test_another_skills_log_deleted_cut_or_renamed_is_refused(self) -> None:
        log = self.other_skill_logged()
        self.refused("eval", "already has 3 attempts")
        text = log.read_text(encoding="utf-8")
        for change, message in (
            (lambda: log.unlink(), "prior.jsonl no longer starts with its committed contents"),
            (lambda: log.write_text(text.splitlines()[0] + "\n", encoding="utf-8"), "no longer starts with"),
            (lambda: log.rename(log.with_name("prior.jsonl.bak")), "no longer starts with"),
            (lambda: log.rename(log.with_name("renamed.jsonl")), "no longer starts with"),
        ):
            with self.subTest(message=message):
                change()
                self.refused("eval", message)
                for stray in log.parent.iterdir():
                    stray.unlink()
                log.write_text(text, encoding="utf-8")
        self.refused("eval", "already has 3 attempts")

    def test_a_file_that_is_not_a_skill_log_is_refused(self) -> None:
        folder = self.root / attempts.ATTEMPTS_DIR
        folder.mkdir(parents=True)
        (folder / "notes.txt").write_text("x\n", encoding="utf-8")
        self.refused("eval", "notes.txt is not a <skill>.jsonl attempt log")

    def test_a_skill_id_that_leaves_the_attempts_folder_is_refused(self) -> None:
        for bad in ("../skills/demo", "Demo", "demo/x"):
            with self.subTest(bad=bad), self.assertRaises(attempts.AttemptError) as ctx:
                attempts.begin(self.root, bad, "eval", "m")
            self.assertIn("is not a skill id", str(ctx.exception))
        written = [p for p in self.root.rglob("*.jsonl")]
        self.assertEqual(written, [], "a refused id writes no log anywhere")

    def test_a_deleted_legacy_log_is_refused(self) -> None:
        legacy = self.root / attempts.LEGACY_LOG
        legacy.parent.mkdir(parents=True, exist_ok=True)
        legacy.write_text(json.dumps({"event": "start", "skill": "old", "skill_sha256": "h", "task_ids": ["2503"]}) + "\n",
                          encoding="utf-8")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "legacy")
        legacy.unlink()
        self.refused("eval", "attempts.jsonl no longer starts with its committed contents")

    def test_the_budget_is_checked_across_every_log(self) -> None:
        self.other_skill_logged()
        self.assertEqual(attempts.budget_errors(self.root), [])
        log = self.root / attempts.log_name("parallel")
        rows = [{"event": "start", "skill": "parallel", "skill_sha256": f"q{n}", "task_ids": ["2503"], "command": "eval",
                 "utc": f"2026-02-0{n}T00:00:00Z"} for n in range(1, 4)]
        rows.append({**rows[0], "utc": "2026-02-09T00:00:00Z"})
        log.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        self.assertEqual(attempts.budget_errors(self.root), [
            "O*NET task 2503: held-out eval reran skill hash q1",
            "O*NET task 2503: 6 skill hashes logged, over 3",
        ])

    def test_rubric_names_the_log_and_the_budget(self) -> None:
        text = " ".join((ROOT / "research" / "frame" / "RUBRIC.md").read_text(encoding="utf-8").split())
        self.assertIn(f"`{attempts.ATTEMPTS_DIR}/<skill>.jsonl`", text)
        self.assertIn(f"{attempts.MAX_ATTEMPTS} attempts", text)


class TestCommands(AttemptFixture):
    def run_main(self, *argv: str, **patches) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch("p90.cli.repo_root", return_value=self.root))
            for name, value in patches.items():
                stack.enter_context(mock.patch(f"p90.cli.{name}", value))
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_held_out_eval_is_logged_and_not_rerun(self) -> None:
        fake = mock.Mock(return_value={"summary": SUMMARY})
        code, _, err = self.run_main("eval", "demo", "--split", "heldout", "--mode", "distilled", "--quiet",
                                     evaluate_skill=fake)
        self.assertEqual(code, 0, err)
        start, end = self.log()
        self.assertEqual((start["event"], end["event"]), ("start", "end"))
        self.assertEqual(start["task_ids"], ["2503", "15902"])
        self.assertEqual(start["skill_sha256"], attempts.skill_sha256(self.skill))
        self.assertEqual(start["commit"], git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(end["result"], {"modes": {"distilled": {"passed": 30, "total": 30, "failures": 0}}})
        fake.reset_mock()
        code, _, err = self.run_main("eval", "demo", "--split", "heldout", "--mode", "distilled", "--quiet",
                                     evaluate_skill=fake)
        self.assertEqual(code, 4)
        self.assertIn("REFUSING TO RUN EVAL", err)
        fake.assert_not_called()
        self.assertEqual(len(self.log()), 2)

    def test_crashed_eval_still_logs_its_end(self) -> None:
        fake = mock.Mock(side_effect=RuntimeError("server down"))
        with self.assertRaises(RuntimeError):
            self.run_main("eval", "demo", "--split", "heldout", "--mode", "distilled", "--quiet", evaluate_skill=fake)
        self.assertEqual(self.log()[-1]["result"]["error"], "RuntimeError: server down")

    def test_verify_fails_on_a_spent_budget(self) -> None:
        (self.root / "registry").mkdir()
        (self.root / "registry" / "tasks.json").write_text('{"tasks": []}', encoding="utf-8")
        log = self.root / attempts.log_name("prior")
        log.parent.mkdir(parents=True)
        log.write_text("".join(json.dumps({"event": "start", "skill": "prior", "skill_sha256": f"p{n}", "task_ids": ["2503"],
                                           "command": "eval", "utc": f"2026-01-0{n}T00:00:00Z"}) + "\n" for n in range(4)),
                       encoding="utf-8")
        code, out, _ = self.run_main("verify")
        self.assertEqual(code, 1)
        self.assertIn("attempt budget (RUBRIC.md item 10): O*NET task 2503: 4 skill hashes logged, over 3", out)

    def test_dev_eval_is_not_an_attempt(self) -> None:
        fake = mock.Mock(return_value={"summary": SUMMARY})
        for _ in range(2):
            code, _, err = self.run_main("eval", "demo", "--split", "dev", "--mode", "distilled", "--quiet",
                                         evaluate_skill=fake)
            self.assertEqual(code, 0, err)
        self.assertEqual(self.log(), [])

    def test_certify_is_logged(self) -> None:
        report = SimpleNamespace(certified=True, model="LFM3-1.7B", distilled_passed=30, distilled_total=30,
                                 distilled_failures=0, skill_id="demo", fulfills=[])
        honest = mock.Mock(return_value=SimpleNamespace(passed=True, findings=()))
        code, _, err = self.run_main("certify", "demo", "--json", evaluate_certification=mock.Mock(return_value=report),
                                     report_to_dict=mock.Mock(return_value={}), audit_skill_honesty=honest)
        self.assertEqual(code, 0, err)
        start, end = self.log()
        self.assertEqual((start["command"], end["result"]["certified"], end["result"]["failures"]), ("certify", True, 0))
        blocked, audit = mock.Mock(), mock.Mock()
        with mock.patch("p90.attempts._check_writable", side_effect=attempts.AttemptError("FIX: cannot write")):
            code, _, err = self.run_main("certify", "demo", "--json", evaluate_certification=blocked, audit_skill_honesty=audit)
        self.assertEqual(code, 4)
        blocked.assert_not_called()
        audit.assert_not_called()

    def test_certify_logs_the_honesty_verdict_not_the_raw_eval(self) -> None:
        report = CertificationReport(
            skill_id="demo", certified=True, security_passed=True, security_findings_count=0, official=True, fulfills=[],
            safety_note="", model="LFM3-1.7B", parameter_count_b=1.7, disk_size_gb=1.1, bare_passed=0, bare_total=30,
            bare_pass_rate=0.0, distilled_passed=30, distilled_total=30, distilled_failures=0, distilled_pass_rate=100.0,
            delta_pp=100.0, avg_attempts=1.0, avg_latency_ms=5.0, median_tok_per_sec=100.0, reasons=[], badge_markdown="badge",
        )
        finding = SimpleNamespace(code="HONESTY_RUNTIME_LEAKS_EXPECTED", file="scripts/check.py", line=None, message="leak", blocking=True)
        dishonest = mock.Mock(return_value=SimpleNamespace(passed=False, findings=(finding,)))
        code, _, err = self.run_main("certify", "demo", "--json", evaluate_certification=mock.Mock(return_value=report),
                                     report_to_dict=mock.Mock(return_value={}), audit_skill_honesty=dishonest)
        self.assertEqual(code, 2, err)
        self.assertFalse(self.log()[-1]["result"]["certified"])


if __name__ == "__main__":
    unittest.main()
