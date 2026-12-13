"""A skill that names its decision model (spec PR C, cases C1 to C15): validation, the distilled run, the eval CLI,
the held-out grader's probe and certification.

No network: a local http.server on 127.0.0.1 stands in for the decision server, and fakes for the student.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from p90 import cli
from p90.catalog import build_catalog, evaluate_certification, report_to_dict, skill_evidence_hashes
from p90.decision import DECISION_MODELS, DecisionBackend, DecisionError, DecisionUnavailable
from p90.factory.queue import DECISION_RECHECK_SECONDS, MAX_ATTEMPTS, DecisionServerDown, QueueError, StageContext, board_event
from p90.runner import evaluate_skill, run_trial
from p90.schema import load_jsonl, load_skill, validate_skill
from tests.test_decision import SCHEMA, FakeStudent, dead_url, dev_rows, start_server, write_skill
from tests.test_factory_grader import SKILL, Harness
from tests.test_factory_queue import QueueHarness, stage_file

GOLDEN = Path(__file__).resolve().parent / "fixtures" / "decision_distilled_golden.json"
D1 = {"id": "d1-2B", "parameter_count_b": 1.92, "disk_size_gb": 1.1}
ENV = "P90_DECISION_BASE_URL"


def keyed_skill(root: Path, skill_id: str = "demo", schema: dict = SCHEMA, decision_model: object = "d1-2B") -> Path:
    """The test_decision demo skill with 5 dev and 10 held-out fake rows, its manifest naming `decision_model`."""
    sdir = write_skill(root, skill_id, schema, {"dev.jsonl": dev_rows(5), "heldout.jsonl": dev_rows(10, "h")})
    path = sdir / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if decision_model is not None:
        manifest["decision_model"] = decision_model
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return sdir


def trial(spec, case, student, mode, decision=None):
    return run_trial(spec, case, student, "LFM3-1.7B", mode=mode, seed=1, temperature=0.1, max_tokens=64,
                     max_attempts=3, think=False, decision=decision)


class TempRoot(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop(ENV, None)


class Validation(TempRoot):
    def test_c1_allowlisted_model_with_an_enum_validates(self) -> None:
        keyed_skill(self.root)
        self.assertEqual(validate_skill("demo", self.root), [])

    def test_c2_unknown_model_is_named(self) -> None:
        keyed_skill(self.root, decision_model="d1-7B")
        errors = validate_skill("demo", self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("'d1-7B'", errors[0])

    def test_c3_no_enum_or_boolean_field(self) -> None:
        plain = {"type": "object", "properties": {"status": {"type": "string"}, "total": {"type": "number"}}}
        keyed_skill(self.root, schema=plain)
        errors = validate_skill("demo", self.root)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("decision_model with no enum or boolean field", errors[0])


class DistilledRun(TempRoot):
    def setUp(self) -> None:
        super().setUp()
        self.server = start_server(self)

    def students(self) -> tuple[type, list[FakeStudent]]:
        made: list[FakeStudent] = []

        class Recording(FakeStudent):
            def __init__(self, *args, **kw) -> None:
                super().__init__(*args, **kw)
                made.append(self)

        return Recording, made

    def test_c4_key_set_decision_fixes_the_reply_once_per_trial(self) -> None:
        keyed_skill(self.root)
        spec = load_skill("demo", self.root)
        student = FakeStudent()  # says status a; the decision server says c; the checker passes only c
        rec = trial(spec, load_jsonl(spec.dev_path)[0], student, "distilled", DecisionBackend(self.server.url))
        self.assertTrue(rec.grade_passed, rec)
        self.assertEqual(json.loads(rec.final_output)["status"], "c")
        self.assertEqual(len(self.server.requests), 1)
        self.assertEqual(rec.decisions["status"], {"value": "c", "confidence": 0.97})

    def test_c5_key_absent_ignores_the_backend(self) -> None:
        keyed_skill(self.root, decision_model=None)
        spec = load_skill("demo", self.root)
        case = load_jsonl(spec.dev_path)[0]
        with_backend, without = FakeStudent(), FakeStudent()
        rec_a = trial(spec, case, with_backend, "distilled", DecisionBackend(self.server.url))
        rec_b = trial(spec, case, without, "distilled")
        self.assertEqual(self.server.requests, [])
        self.assertEqual(with_backend.calls, without.calls)
        self.assertEqual(with_backend.calls[0][1], {"role": "user", "content": "row d0"})
        self.assertFalse(rec_a.grade_passed)
        self.assertEqual(rec_a, rec_b)

    def test_c6_bare_modes_never_call_the_decision_model(self) -> None:
        keyed_skill(self.root)
        os.environ[ENV] = self.server.url
        for mode in ("bare", "bare_schema"):
            for decision in (None, DecisionBackend(self.server.url)):
                with mock.patch("p90.runner.LocalBackend", FakeStudent):
                    result = evaluate_skill("demo", mode=mode, split="dev", seeds=1, model="LFM3-1.7B",
                                            root=self.root, verbose=False, decision=decision)
                self.assertNotIn("decision_model", result)
        self.assertEqual(self.server.requests, [])

    def test_c7_no_backend_and_no_env_refuses_before_any_trial(self) -> None:
        keyed_skill(self.root)
        recording, made = self.students()
        with mock.patch("p90.runner.LocalBackend", recording):
            with self.assertRaisesRegex(ValueError, "P90_DECISION_BASE_URL"):
                evaluate_skill("demo", mode="distilled", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                               verbose=False)
        self.assertEqual(sum(len(s.calls) for s in made), 0)
        self.assertEqual(self.server.requests, [])

    def test_c7_env_url_is_the_fallback_backend(self) -> None:
        keyed_skill(self.root)
        os.environ[ENV] = self.server.url
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            result = evaluate_skill("demo", mode="distilled", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                                    verbose=False)
        self.assertEqual(len(self.server.requests), 5)
        self.assertEqual(result["summary"]["failures"], 0)

    def test_c8_key_absent_result_matches_the_pre_change_golden(self) -> None:
        # The golden is this eval's result at the commit before PR C, minus the time, host and harness hash.
        write_skill(self.root, "demo", SCHEMA, {"dev.jsonl": dev_rows(2), "heldout.jsonl": dev_rows(1, "h")})
        os.environ[ENV] = self.server.url
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            result = evaluate_skill("demo", mode="distilled", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                                    verbose=False, decision=DecisionBackend(self.server.url))
        for key in ("timestamp_utc", "host"):
            result.pop(key)
        result["summary"].pop("wall_sec")
        result["provenance"].pop("harness_sha256")
        self.assertEqual(json.dumps(result, separators=(",", ":")) + "\n", GOLDEN.read_text(encoding="utf-8"))
        self.assertEqual(self.server.requests, [])

    def test_c9_key_set_result_records_the_decision_model(self) -> None:
        keyed_skill(self.root)
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            result = evaluate_skill("demo", mode="distilled", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                                    verbose=False, decision=DecisionBackend(self.server.url))
        self.assertEqual(result["decision_model"], D1)
        self.assertEqual(list(result)[list(result).index("model") + 1], "decision_model")
        self.assertNotIn("decision", result)  # the hybrid experiment's block, with its server URL, stays out
        self.assertEqual(result["trials"][0]["decisions"]["status"], {"value": "c", "confidence": 0.97})

    def test_h2_transport_failures_are_unavailable_and_a_bad_answer_is_not(self) -> None:
        questions = {"status": {"type": "choice", "instructions": "s", "criteria": {"a": "a", "c": "c"}},
                     "ok": {"type": "noul", "instructions": "o"}}
        with self.assertRaises(DecisionUnavailable):
            DecisionBackend(dead_url(), timeout=5).decide("x", questions)
        for behavior in ("error", "notjson"):
            self.server.behavior = behavior
            with self.assertRaises(DecisionUnavailable):
                DecisionBackend(self.server.url).decide("x", questions)
        self.server.behavior = "missing"
        with self.assertRaises(DecisionError) as caught:
            DecisionBackend(self.server.url).decide("x", questions)
        self.assertNotIsInstance(caught.exception, DecisionUnavailable)

    def test_h2_distilled_outage_raises_instead_of_failing_the_case(self) -> None:
        keyed_skill(self.root)
        spec = load_skill("demo", self.root)
        case = load_jsonl(spec.dev_path)[0]
        student = FakeStudent()
        with self.assertRaises(DecisionUnavailable):
            trial(spec, case, student, "distilled", DecisionBackend(dead_url(), timeout=5))
        self.assertEqual(student.calls, [])
        rec = trial(spec, case, FakeStudent(), "hybrid", DecisionBackend(dead_url(), timeout=5))  # hybrid: as before
        self.assertTrue(rec.runtime_log.startswith("decision backend error:"), rec.runtime_log)

    def test_h2_a_bad_answer_is_a_graded_failure_as_today(self) -> None:
        keyed_skill(self.root)
        spec = load_skill("demo", self.root)
        self.server.behavior = "missing"
        rec = trial(spec, load_jsonl(spec.dev_path)[0], FakeStudent(), "distilled", DecisionBackend(self.server.url))
        self.assertFalse(rec.grade_passed)
        self.assertEqual(rec.attempts, 0)
        self.assertTrue(rec.grade_log.startswith("decision backend error: no usable answer"), rec.grade_log)


class EvalCli(TempRoot):
    def test_c10_key_set_and_no_url_exits_before_running(self) -> None:
        keyed_skill(self.root)
        boom = mock.Mock(side_effect=AssertionError("must not run"))
        for mode in ("distilled", "both", "ablation"):
            for split in ("dev", "heldout"):
                out = io.StringIO()
                with mock.patch.object(cli, "repo_root", return_value=self.root), \
                        mock.patch.object(cli, "evaluate_skill", boom), \
                        mock.patch.object(cli, "_begin_attempt", boom), contextlib.redirect_stdout(out):
                    code = cli.main(["eval", "demo", "--mode", mode, "--split", split])
                self.assertNotEqual(code, 0)
                self.assertIn("needs a decision server: --decision-url or P90_DECISION_BASE_URL", out.getvalue())
        boom.assert_not_called()

    def test_decision_url_reaches_a_distilled_run(self) -> None:
        keyed_skill(self.root)
        seen: list = []

        def fake_eval(skill, **kw):
            seen.append((kw["mode"], getattr(kw["decision"], "base_url", None)))
            return {"summary": {"passed": 1, "total": 1, "failures": 0, "pass_rate": 100.0, "zero_failures": True,
                                "avg_attempts": 1, "avg_latency_ms": 1.0, "median_tok_per_sec": 1.0}}

        with mock.patch.object(cli, "repo_root", return_value=self.root), \
                mock.patch.object(cli, "evaluate_skill", fake_eval), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["eval", "demo", "--mode", "both", "--split", "dev", "--quiet",
                                       "--decision-url", "http://127.0.0.1:9"]), 0)
            os.environ[ENV] = "http://127.0.0.1:8"
            self.assertEqual(cli.main(["eval", "demo", "--mode", "distilled", "--split", "dev", "--quiet"]), 0)
            self.assertNotEqual(cli.main(["eval", "demo", "--mode", "bare", "--split", "dev",
                                          "--decision-url", "http://127.0.0.1:9"]), 0)
        self.assertEqual(seen, [("bare", None), ("distilled", "http://127.0.0.1:9"),
                                ("distilled", "http://127.0.0.1:8")])


class HeldoutProbe(Harness):
    def setUp(self) -> None:
        super().setUp()
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)

    def set_key(self) -> None:
        path = self.worktree / SKILL / "manifest.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "decision_model": "d1-2B"}))

    def test_c11_server_down_spends_no_attempt_and_no_cases(self) -> None:
        self.set_key()
        os.environ["P90_DECISION_BASE_URL"] = dead_url()
        with mock.patch("p90.attempts.begin") as begin:
            with self.assertRaisesRegex(DecisionServerDown, "^decision server down$"):
                self.grade("heldout")
            begin.assert_not_called()
        self.assertEqual(self.evaluated, [])
        self.assertFalse((self.worktree / SKILL / "evals" / "heldout.jsonl").exists())
        self.assertEqual(list(self.folder().glob("attempt-*.json")), [])

    def test_c11_server_up_grades_as_before(self) -> None:
        self.set_key()
        with mock.patch("p90.factory.grade.probe") as probe:
            self.grade("heldout")
        probe.assert_called_once()
        self.assertEqual(self.evaluated, [("bare", "student-1"), ("distilled", "student-1")])

    def test_m3_a_manifest_that_is_not_an_object_is_a_gate_failure(self) -> None:
        (self.worktree / SKILL / "manifest.json").write_text("[]")
        with mock.patch("p90.factory.grade.probe") as probe:
            with self.assertRaisesRegex(QueueError, "^held-out gate failed: manifest.json is not a JSON object$"):
                self.grade("heldout")
        probe.assert_not_called()
        self.assertEqual(self.evaluated, [])
        self.assertFalse((self.worktree / SKILL / "evals" / "heldout.jsonl").exists())

    def test_c12_key_absent_never_probes(self) -> None:
        with mock.patch("p90.factory.grade.probe") as probe:
            self.grade("heldout")
        probe.assert_not_called()
        self.assertEqual(self.evaluated, [("bare", "student-1"), ("distilled", "student-1")])


class QueueWait(QueueHarness):
    """H1: a down decision server parks the family with no try spent, however often it happens."""

    def setUp(self) -> None:
        super().setUp()
        self.events: list[dict] = []
        self.graded = 0
        self.queue.progress = self.events.append
        self.queue.grader = self.grade

    def author(self, ctx: StageContext) -> None:
        stage_file(ctx, ctx.stage)
        if ctx.stage == "generator":
            ctx.write_heldout([{"input": "a blind input for grading", "expected": "a blind answer"}])

    def grade(self, ctx) -> None:
        self.graded += 1
        raise DecisionServerDown("decision server down")

    def test_h1_three_probe_failures_spend_no_try_and_never_fail(self) -> None:
        self.queue.add("f1")
        clock = [self.queue.now()]
        self.queue.now = lambda: clock[0]
        for n in range(3):
            self.queue.resume(self.author, "f1")
            row = self.queue.row("f1")
            self.assertEqual((row["stage"], row["status"], row["attempts"]), ("dev_eval", "queued", 0))
            self.assertEqual(row["parked_reason"], "decision server down")
            self.assertEqual(len(self.queue.wakes), 1)
            self.assertGreater(self.queue.wakes[0], self.queue.now())
            self.queue.resume(self.author, "f1")  # before the wait is over: no probe, no new park
            self.assertEqual(self.graded, n + 1)
            clock[0] += timedelta(seconds=DECISION_RECHECK_SECONDS + 1)
        self.assertEqual(self.graded, 3)
        self.assertEqual(MAX_ATTEMPTS, 3)  # three counted tries would have failed the family
        self.assertFalse([e for e in self.events if e.get("status") == "failed"])
        parks = [e for e in self.events if e.get("family_id") == "f1" and e.get("status") == "parked"]
        self.assertEqual(len(parks), 3)
        note = board_event({**parks[-1], "lanes": []})["note"]
        self.assertIn("heldout waiting: decision server down; tries again in 5 minutes; no try spent (0 of", note)


class Certification(TempRoot):
    def evidence(self, decision: dict | None, student_disk: float = 1.1) -> None:
        rdir = self.root / "results" / "demo"
        rdir.mkdir(parents=True, exist_ok=True)
        spec = load_skill("demo", self.root)
        heldout_ids = [case["id"] for case in load_jsonl(spec.heldout_path)]
        model = {"model": "LFM3-1.7B", "parameter_count_b": 1.7, "disk_size_gb": student_disk}
        sampling = {"temperature": 0.1, "max_tokens": 128, "think": False}

        def run(mode: str, passed: int, decision_model: dict | None = None) -> dict:
            pairs = [(case_id, seed) for case_id in heldout_ids for seed in (1, 2, 3)]
            trials = [{"case_id": case_id, "seed": seed, "mode": mode, "grade_passed": index < passed,
                       "final_output": f"{mode}-{case_id}-{seed}"} for index, (case_id, seed) in enumerate(pairs)]
            summary = {"passed": passed, "total": len(trials), "failures": len(trials) - passed,
                       "pass_rate": round(passed / len(trials) * 100.0, 2), "zero_failures": passed == len(trials)}
            data = {"skill_id": "demo", "split": "heldout", "mode": mode, "seeds": 3, "cases_count": len(heldout_ids),
                    "model": model, "sampling": sampling, "provenance": skill_evidence_hashes(spec),
                    "summary": summary, "trials": trials}
            if decision_model is not None:
                data["decision_model"] = decision_model
            return data

        dist = run("distilled", len(heldout_ids) * 3, decision)
        bare = run("bare", 12)
        (rdir / "heldout_distilled.json").write_text(json.dumps(dist), encoding="utf-8")
        (rdir / "heldout_bare.json").write_text(json.dumps(bare), encoding="utf-8")

    def test_c13_decision_model_over_the_cap(self) -> None:
        keyed_skill(self.root)
        self.evidence({**D1, "parameter_count_b": 3.5})
        report = evaluate_certification("demo", self.root)
        self.assertFalse(report.certified)
        self.assertTrue(any("parameter_count_b=3.5" in r and "3.0B toaster cap" in r for r in report.reasons),
                        report.reasons)

    def test_c14_student_and_decision_disk_over_2_5_gb(self) -> None:
        keyed_skill(self.root)
        self.evidence({**D1, "disk_size_gb": 1.6}, student_disk=1.1)
        report = evaluate_certification("demo", self.root)
        self.assertFalse(report.certified)
        self.assertTrue(any("2.5 GB" in r for r in report.reasons), report.reasons)

    def test_c15_valid_d1_evidence_certifies_and_is_carried(self) -> None:
        keyed_skill(self.root)
        self.evidence(dict(D1))
        (self.root / "registry").mkdir()
        (self.root / "registry" / "tasks.json").write_text(
            json.dumps({"tasks": [{"id": "demo", "domain": "data-extract", "title": "Demo"}]}), encoding="utf-8")
        report = evaluate_certification("demo", self.root)
        self.assertEqual(report.reasons, [])
        self.assertTrue(report.certified)
        self.assertEqual(report_to_dict(report)["decision_model"], D1)
        skill = next(s for s in build_catalog(self.root)["skills"] if s["id"] == "demo")
        self.assertTrue(skill["p90_certified"])
        self.assertEqual(skill["evidence"]["decision_model"], D1)
        self.assertEqual(DECISION_MODELS["d1-2B"]["parameter_count_b"], D1["parameter_count_b"])

    def test_m1_manifest_names_a_decision_model_the_evidence_lacks(self) -> None:
        keyed_skill(self.root)
        self.evidence(None)  # the skill now ships d1-2B; its held-out run had none
        self.assertEqual(evaluate_certification("demo", self.root).reasons,
                         ["demo: manifest decision_model 'd1-2B' != distilled evidence None"])

    def test_m1_evidence_names_a_decision_model_the_manifest_lacks(self) -> None:
        keyed_skill(self.root, decision_model=None)
        self.evidence(dict(D1))
        self.assertEqual(evaluate_certification("demo", self.root).reasons,
                         ["demo: manifest decision_model None != distilled evidence 'd1-2B'"])

    def test_without_the_key_report_and_catalog_have_no_decision_model(self) -> None:
        keyed_skill(self.root, decision_model=None)
        self.evidence(None)
        (self.root / "registry").mkdir()
        (self.root / "registry" / "tasks.json").write_text(
            json.dumps({"tasks": [{"id": "demo", "domain": "data-extract", "title": "Demo"}]}), encoding="utf-8")
        report = evaluate_certification("demo", self.root)
        self.assertTrue(report.certified, report.reasons)
        self.assertNotIn("decision_model", report_to_dict(report))
        skill = next(s for s in build_catalog(self.root)["skills"] if s["id"] == "demo")
        self.assertNotIn("decision_model", skill["evidence"])

if __name__ == "__main__":
    unittest.main()
