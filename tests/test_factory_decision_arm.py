"""The factory tries the decision model during dev_eval (spec PR D, cases D1 to D12).

Fake evaluators stand in for the student and a fake student for the runner; no network but a 127.0.0.1 fake decision
server for D11 and D12.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90.decision import DecisionBackend, DecisionUnavailable
from p90.factory.author import Author, evaluate_dev, graded_files, rebuild_fix_manifest, set_decision_model
from p90.factory.family import SEEDS
from p90.factory.outcomes import outcomes
from p90.factory.queue import FIX_KEYS, DecisionServerDown, QueueError
from p90.runner import run_trial
from p90.schema import load_jsonl, load_skill
from tests.factory_family_fixtures import FAMILY_ID, context, reply, test_sandbox
from tests.test_decision import CHECK_PY, SCHEMA, FakeStudent, dev_rows, start_server, write_skill
from tests.test_factory_grader import CHECK_PATH, SKILL, SKILL_MD_PATH, Harness
from tests.test_factory_queue import QueueHarness, stage_file, write_cases

ENV = "P90_DECISION_BASE_URL"
URL = "http://127.0.0.1:9"  # never reached: the evaluator is a fake
MANIFEST_PATH = f"{SKILL}/manifest.json"
HAIKU = "claude-haiku-5-5"
ABSENT = "absent"


def fix_reply(n: int) -> tuple[str, str]:
    return reply({SKILL_MD_PATH: f"---\nname: demo-fam\ndescription: try {n}\n---\n\n# Try {n}\n"}), HAIKU


class Arms(Harness):
    """dev_eval on a family whose output_schema gains a boolean field; each evaluation fails its planned count."""

    DECISION_FIELD = True

    def setUp(self) -> None:
        super().setUp()
        os.environ.pop(ENV, None)
        manifest = {**json.loads((self.worktree / MANIFEST_PATH).read_text()), "runtime_reads_input": True}
        if self.DECISION_FIELD:
            manifest["output_schema"]["properties"]["valid"] = {"type": "boolean"}
        (self.worktree / MANIFEST_PATH).write_text(json.dumps(manifest))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"factory({FAMILY_ID}): generator\n\nP90-Stage: generator")
        self.plan: list[int] = []
        self.calls: list[tuple[int, object, bool]] = []  # (first seed, decision kwarg, worktree has the key)

    def evaluate(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1, **kw) -> dict:
        if not self.plan:
            raise AssertionError(f"evaluation {len(self.calls) + 1} was not planned")
        failures = self.plan.pop(0)
        self.calls.append((first_seed, kw.get("decision", ABSENT), "decision_model" in self.manifest()))
        trials = [{"case_id": f"d-10-{k}", "seed": 1, "grade_passed": k >= failures, "final_output": '{"name": 1}',
                   "grade_log": "FIX: name must be str."} for k in range(6)]
        return {"summary": {"failures": failures}, "trials": trials}

    def manifest(self) -> dict:
        return json.loads((self.worktree / MANIFEST_PATH).read_text())

    def run_dev(self, plan: list[int], replies: list[tuple[str, str]], evaluate=None) -> list[str]:
        self.plan, self.router.replies, self.calls = list(plan), list(replies), []
        with self.assertLogs("p90.factory", "INFO") as logs:
            Author(router=self.router, model="student-1", state=self.state, evaluate=evaluate or self.evaluate)(
                context(self.worktree, "dev_eval"))
        self.assertEqual(self.plan, [], "planned evaluations left over")
        return [record.getMessage() for record in logs.records]

    def arm_lines(self, lines: list[str]) -> list[str]:
        return [line for line in lines if "decision arm" in line]


class NoArms(Arms):
    def test_d1_env_unset_runs_one_evaluation_as_today(self) -> None:
        before = (self.worktree / MANIFEST_PATH).read_bytes()
        lines = self.run_dev([0, 0], [])
        self.assertEqual(self.calls, [(1, ABSENT, False), (SEEDS + 1, ABSENT, False)])
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), before)
        self.assertEqual(self.arm_lines(lines), [])


class NoServer(Arms):
    """M2 of review round 1: only the factory sets decision_model, and only while a decision server is set."""

    def test_m2_a_teacher_written_key_is_stripped_at_spec(self) -> None:
        for value in ("d1-2B", "d1-7B"):
            with self.subTest(value):
                written = {**self.manifest(), "decision_model": value}
                (self.worktree / MANIFEST_PATH).write_text(json.dumps(written))
                Author(router=self.router, model="student-1", state=self.state).stamp_manifest(
                    context(self.worktree, "spec"), self.fam, HAIKU)
                stamped = self.manifest()
                self.assertNotIn("decision_model", stamped)
                self.assertEqual(stamped["output_schema"], written["output_schema"])

    def test_m2_a_key_without_a_decision_server_is_removed_before_evaluating(self) -> None:
        set_decision_model(self.worktree / MANIFEST_PATH, True)
        lines = self.run_dev([0, 0], [])
        self.assertEqual(self.calls, [(1, ABSENT, False), (SEEDS + 1, ABSENT, False)])
        self.assertNotIn("decision_model", self.manifest())
        self.assertEqual(self.arm_lines(lines), [f"family {FAMILY_ID}: decision arm off (no decision server)"])

    def test_m2_the_real_evaluation_runs_without_the_decision_model(self) -> None:
        set_decision_model(self.worktree / MANIFEST_PATH, True)
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            with self.assertRaisesRegex(ValueError, "needs a decision server"):  # the failure M2 fixes
                evaluate_dev(self.worktree, FAMILY_ID, "student-1", sandbox=test_sandbox)
            author = Author(router=self.router, model="student-1", state=self.state, sandbox=test_sandbox)
            trials = author.dev_trials(context(self.worktree, "dev_eval"), graded_files(self.worktree, FAMILY_ID))
        self.assertEqual(len(trials), 8 * SEEDS)  # 6 dev and 2 validation rows
        self.assertNotIn("decisions", trials[0])
        self.assertNotIn("decision_model", self.manifest())

    def test_m2_env_unset_and_no_key_is_as_today(self) -> None:
        before = (self.worktree / MANIFEST_PATH).read_bytes()
        lines = self.run_dev([1, 0, 0], [fix_reply(1)])
        self.assertEqual(lines, [
            f"family {FAMILY_ID}: dev eval round 0: 1 dev and 0 validation failures",
            f"family {FAMILY_ID}: dev eval round 1: 0 dev and 0 validation failures",
            f"family {FAMILY_ID}: dev eval round 1: 0 dev and 0 validation failures (confirming run)",
        ])
        self.assertEqual(self.calls, [(1, ABSENT, False), (1, ABSENT, False), (SEEDS + 1, ABSENT, False)])
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), before)


class NoDecisionField(Arms):
    DECISION_FIELD = False

    def test_d2_env_set_and_no_decision_field_runs_as_today(self) -> None:
        os.environ[ENV] = URL
        before = (self.worktree / MANIFEST_PATH).read_bytes()
        lines = self.run_dev([1, 0, 0], [fix_reply(1)])
        self.assertEqual(self.calls, [(1, ABSENT, False), (1, ABSENT, False), (SEEDS + 1, ABSENT, False)])
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), before)
        self.assertEqual(self.arm_lines(lines), [])


class DecisionArms(Arms):
    def setUp(self) -> None:
        super().setUp()
        os.environ[ENV] = URL

    def test_d3_the_decision_arm_with_fewer_failures_wins(self) -> None:
        # Round 0: as is (off) 5, decision 2. Round 1, now on: on 0, off 1. Confirming run on the decision arm.
        lines = self.run_dev([5, 2, 0, 1, 0], [fix_reply(1)])
        self.assertEqual(self.calls, [(1, False, False), (1, True, False), (1, True, True), (1, False, True),
                                      (SEEDS + 1, True, True)])
        self.assertEqual(self.manifest()["decision_model"], "d1-2B")
        self.assertEqual(self.arm_lines(lines), [f"family {FAMILY_ID}: decision arm on (2 vs 5 failures)",
                                                 f"family {FAMILY_ID}: decision arm on (0 vs 1 failures)"])
        self.assertIn(f"family {FAMILY_ID}: dev eval round 0: 2 dev and 0 validation failures", lines)
        prompt = self.router.calls[0]["prompt"]
        self.assertIn("fails 2 ", prompt)  # the fix prompt shows the winning arm's failures
        self.assertIn('"decision_model": "d1-2B"', prompt)

    def test_a_down_decision_server_waits_instead_of_failing_dev_eval(self) -> None:
        def evaluate(root: Path, sid: str, model: str, sandbox=None, first_seed=1, **kw) -> dict:
            if kw.get("decision"):
                raise DecisionUnavailable("decision server unreachable: Connection refused")
            return self.evaluate(root, sid, model, sandbox, first_seed, **kw)

        with self.assertRaises(DecisionServerDown) as caught:
            self.run_dev([5], [], evaluate=evaluate)
        self.assertEqual(str(caught.exception), "decision server down")
        self.assertNotIn("decision_model", self.manifest())
        self.assertEqual(self.router.calls, [])  # no fix round was bought

    def test_d4_a_tie_keeps_the_arm_without_the_decision_model(self) -> None:
        lines = self.run_dev([3, 3, 0, 0, 0], [fix_reply(1)])
        self.assertEqual(self.arm_lines(lines)[0], f"family {FAMILY_ID}: decision arm off (3 vs 3 failures)")
        self.assertNotIn("decision_model", self.router.calls[0]["prompt"])
        self.assertNotIn("decision_model", self.manifest())
        self.assertEqual([on for _, on, _ in self.calls], [False, True, False, True, False])

    def test_d5_the_confirming_run_evaluates_only_the_decision_arm_once(self) -> None:
        self.run_dev([1, 0, 0], [])
        self.assertEqual(self.calls, [(1, False, False), (1, True, False), (SEEDS + 1, True, True)])
        self.assertEqual(self.router.calls, [])
        self.assertEqual(self.manifest()["decision_model"], "d1-2B")

    def test_d6_a_key_from_an_earlier_round_is_removed_when_the_other_arm_wins(self) -> None:
        set_decision_model(self.worktree / MANIFEST_PATH, True)
        lines = self.run_dev([3, 1, 0, 0, 0], [fix_reply(1)])
        self.assertEqual(self.calls[:2], [(1, True, True), (1, False, True)])  # as is first, then toggled
        self.assertEqual(self.arm_lines(lines)[0], f"family {FAMILY_ID}: decision arm off (1 vs 3 failures)")
        self.assertNotIn("decision_model", self.router.calls[0]["prompt"])
        self.assertNotIn("decision_model", self.manifest())

    def test_d7_a_fixer_setting_decision_model_does_not_stand(self) -> None:
        self.assertNotIn("decision_model", FIX_KEYS)
        self.assertEqual(rebuild_fix_manifest({"id": "x", "decision_model": "d1-2B"}, {"id": "x"}),
                         {"id": "x", "decision_model": "d1-2B"})
        self.assertEqual(rebuild_fix_manifest({"id": "x"}, {"id": "x", "decision_model": "d1-2B"}), {"id": "x"})
        fixed = {**self.manifest(), "decision_model": "d1-2B"}
        fixer = reply({SKILL_MD_PATH: "---\nname: demo-fam\ndescription: fixed\n---\n\n# Fixed\n",
                       MANIFEST_PATH: json.dumps(fixed, indent=2)}), HAIKU
        lines = self.run_dev([1, 2, 0, 0, 0], [fixer])
        self.assertTrue(any("manifest grading key(s) [decision_model]" in line for line in lines))
        self.assertEqual(self.calls[2], (1, False, False))  # round 1 starts without the fixer's key
        self.assertNotIn("decision_model", self.manifest())
        dev = [(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"]
        self.assertEqual(dev, [(HAIKU, False), (HAIKU, True)])

    def test_d8_the_factory_write_does_not_trip_the_pinned_check(self) -> None:
        # Round 0 writes the key, round 1 removes it; both run between pinned checks.
        self.run_dev([2, 1, 0, 0, 0], [fix_reply(1)])
        self.assertEqual([has for _, _, has in self.calls], [False, False, True, True, False])
        self.assertNotIn("decision_model", self.manifest())

    def test_d9_a_change_to_a_graded_file_still_raises(self) -> None:
        route, check = self.router.route, (self.worktree / CHECK_PATH).read_text()

        def tamper_on_fix(*args, **kw):
            (self.worktree / CHECK_PATH).write_text((self.worktree / CHECK_PATH).read_text() + "\n")
            return route(*args, **kw)

        with mock.patch.object(self.router, "route", tamper_on_fix), self.assertRaisesRegex(
                QueueError, f"^dev eval gate failed: {re.escape(CHECK_PATH)} changed after the generator stage$"):
            self.run_dev([2, 1], [fix_reply(1)])
        self.assertEqual(self.manifest()["decision_model"], "d1-2B")  # the factory had written its arm
        (self.worktree / CHECK_PATH).write_text(check)

        def tamper_on_decision_arm(root, sid, model, sandbox=None, first_seed=1, **kw):
            if kw.get("decision"):
                (self.worktree / MANIFEST_PATH).write_text(json.dumps({**self.manifest(), "max_attempts": 2}))
            return self.evaluate(root, sid, model, sandbox, first_seed, **kw)

        with self.assertRaisesRegex(
                QueueError, f"^dev eval gate failed: {re.escape(MANIFEST_PATH)} changed after the generator stage$"):
            self.run_dev([2, 1], [], evaluate=tamper_on_decision_arm)


class EvaluateDevCopy(Arms):
    def test_the_arm_is_set_in_the_temp_copy_and_never_in_the_worktree(self) -> None:
        before = (self.worktree / MANIFEST_PATH).read_bytes()
        seen = []

        def fake_skill(skill_id, root, **_kw):
            seen.append(json.loads((root / "skills" / skill_id / "manifest.json").read_text()).get("decision_model"))
            return {"trials": []}

        with mock.patch("p90.runner.evaluate_skill", fake_skill):
            for decision in (True, False, None):
                evaluate_dev(self.worktree, FAMILY_ID, "student-1", decision=decision)
        self.assertEqual(seen, ["d1-2B", None, None])
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), before)

    def test_set_decision_model_touches_only_that_key(self) -> None:
        path = self.worktree / MANIFEST_PATH
        before = self.manifest()
        set_decision_model(path, True)
        self.assertEqual(path.read_text(), json.dumps({**before, "decision_model": "d1-2B"}, indent=2) + "\n")
        set_decision_model(path, False)
        self.assertEqual(json.loads(path.read_text()), before)


class StageCommit(QueueHarness):
    def test_d10_the_dev_eval_commit_carries_the_factory_key_and_nothing_more(self) -> None:
        spec = {"id": "x", "checker": "scripts/check.py", "max_attempts": 3, "think": False,
                "output_schema": {"type": "object", "properties": {"ok": {"type": "boolean"}}}}
        refused = "dev_eval stage changed a manifest key it may not"
        cases = {  # family: (manifest change dev_eval makes besides the factory's key, parked reason or None)
            "keyed": ({}, None),
            "keyed-input-on": ({"runtime_reads_input": True}, None),
            "keyed-and-more": ({"max_attempts": 4}, refused),
        }
        for family_id, (extra, reason) in cases.items():
            with self.subTest(family_id):
                def runner(ctx, extra=extra) -> None:
                    write_cases(ctx)
                    stage_file(ctx, ctx.stage)
                    manifest = ctx.worktree / "skills" / ctx.family_id / "manifest.json"
                    if ctx.stage == "spec":
                        manifest.write_text(json.dumps(spec))
                    elif ctx.stage == "dev_eval":
                        manifest.write_text(json.dumps({**spec, **extra}))
                        set_decision_model(manifest, True)

                self.queue.add(family_id)
                self.queue.resume(runner, family_id)
                row = self.queue.row(family_id)
                if reason is None:
                    shown = self.git(self.repo, "show", f"{row['branch']}:skills/{family_id}/manifest.json")
                    self.assertEqual((row["stage"], json.loads(shown)),
                                     ("pr", {**spec, **extra, "decision_model": "d1-2B"}))
                else:
                    self.assertEqual((row["stage"], row["parked_reason"]), ("generator", reason))


CHECK_STATUS_B = CHECK_PY.replace('''    if "total" not in obj:
        return ["FIX: total is missing"]
''', '''    if "total" not in obj:
        return ["FIX: total is missing"]
    if obj.get("status") != "b":
        return ["FIX: status must be b for this input"]
''')


class ReleasedField(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.server = start_server(self)  # decides status c, ok true

    def trial(self, check_py: str, replies: list[str]):
        sdir = write_skill(self.root, "demo", SCHEMA, {"dev.jsonl": dev_rows(1), "heldout.jsonl": dev_rows(1, "h")})
        (sdir / "scripts" / "check.py").write_text(check_py, encoding="utf-8")
        spec = load_skill("demo", self.root)
        student = FakeStudent()
        student.replies = replies
        case = {**load_jsonl(spec.dev_path)[0], "expected": {"status": "b"}}
        rec = run_trial(spec, case, student, "LFM3-1.7B", mode="hybrid", seed=1, temperature=0.1, max_tokens=64,
                        max_attempts=3, think=False, decision=DecisionBackend(self.server.url))
        return rec, student

    def test_d11_a_field_a_fix_line_names_keeps_the_students_value(self) -> None:
        rec, student = self.trial(CHECK_STATUS_B, ['{"status": "a", "ok": false, "total": 3}',
                                                   '{"status": "b", "ok": false, "total": 3}'])
        self.assertTrue(rec.grade_passed, rec)
        self.assertEqual(rec.attempts, 2)
        self.assertEqual(json.loads(rec.final_output), {"status": "b", "ok": True, "total": 3})  # ok keeps it
        self.assertEqual(json.loads(student.calls[1][2]["content"])["status"], "c")  # attempt 1 had the decision
        self.assertEqual(len(self.server.requests), 1)

    def test_d12_fix_text_naming_no_decision_field_keeps_every_decision(self) -> None:
        rec, _ = self.trial(CHECK_PY, ['{"status": "b", "ok": false}', '{"status": "b", "ok": false, "total": 3}'])
        self.assertEqual(rec.attempts, 2)
        self.assertEqual(json.loads(rec.final_output), {"status": "c", "ok": True, "total": 3})
        self.assertFalse(rec.grade_passed)  # the decision's c stands against the expected b


if __name__ == "__main__":
    unittest.main()
