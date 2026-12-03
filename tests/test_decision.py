"""The decision-model arm (experiment only): field selection, questions, answers, the confidence gate, the hybrid run and the eval CLI.

No network: a local http.server on 127.0.0.1 stands in for the decision server, and a fake backend for the student.
"""
from __future__ import annotations

import contextlib
import io
import json
import socket
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import cli  # noqa: E402
from p90.backends import ChatResponse, ModelInfo  # noqa: E402
from p90.decision import (  # noqa: E402
    DecisionBackend, DecisionError, apply_decisions, build_questions, decision_fields,
)
from p90.runner import evaluate_skill, run_trial  # noqa: E402
from p90.schema import load_jsonl, load_skill  # noqa: E402

SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["a", "b", "c"], "description": "The state."},
        "ok": {"type": "boolean"},
        "total": {"type": "number"},
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["x", "y"]}}}},
    },
}
SKILL_MD = "---\nname: hybrid-demo\ndescription: Demo.\n---\n\n# Demo\n\nReturn the status, ok and total as JSON.\n"
# Runtime wants a JSON object with a total; grade also wants the expected status.
CHECK_PY = '''import json


def check_runtime(case_input, output):
    try:
        obj = json.loads(output)
    except ValueError:
        return ["FIX: output is not JSON"]
    if not isinstance(obj, dict):
        return ["FIX: output is not an object"]
    if "total" not in obj:
        return ["FIX: total is missing"]
    return []


def check_grade(case, output):
    problems = check_runtime(case["input"], output)
    if problems:
        return problems
    obj = json.loads(output)
    if obj.get("status") != case["expected"]["status"]:
        return ["FAIL: status is " + repr(obj.get("status")) + ", expected " + repr(case["expected"]["status"])]
    return []


if __name__ == "__main__":
    import sys

    phase, case_path, output_path = sys.argv[1], sys.argv[3], sys.argv[5]
    with open(case_path, encoding="utf-8") as handle:
        case = json.load(handle)
    with open(output_path, encoding="utf-8") as handle:
        output = handle.read()
    issues = check_runtime(case.get("input"), output) if phase == "runtime" else check_grade(case, output)
    print("\\n".join(issues) or "PASS")
    sys.exit(1 if issues else 0)
'''


def write_skill(root: Path, skill_id: str, schema: dict, rows: dict[str, list[dict]]) -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True)
    (sdir / "evals").mkdir()
    (sdir / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(CHECK_PY, encoding="utf-8")
    manifest = {"id": skill_id, "title": "Hybrid demo", "domain": "data-extract", "version": "0.1.0",
                "max_params_b": 1.7, "max_attempts": 3, "temperature": 0.1, "max_tokens": 128, "think": False,
                "bare_prompt": "Return JSON.", "output_schema": schema}
    (sdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name, items in rows.items():
        (sdir / "evals" / name).write_text("".join(json.dumps(r) + "\n" for r in items), encoding="utf-8")
    return sdir


def dev_rows(n: int, prefix: str = "d") -> list[dict]:
    return [{"id": f"{prefix}{i}", "input": f"row {prefix}{i}", "expected": {"status": "c", "ok": True, "total": 3}}
            for i in range(n)]


class FakeStudent:
    """Stands in for LocalBackend: replies in turn (the last one repeats) and records every message list."""

    replies: list[str] = ['{"status": "a", "ok": false, "total": 3}']

    def __init__(self, backend: str = "openai", base_url: str | None = None, **_kw) -> None:
        self.base_url = base_url or "http://student.invalid"
        self.calls: list[list[dict]] = []
        self._lock = threading.Lock()

    def inspect_model(self, model: str) -> ModelInfo:
        return ModelInfo(model, "openai", self.base_url, 1.7, "Q4_K_M", 1.1)

    def chat(self, model, messages, **_kw) -> ChatResponse:
        with self._lock:
            self.calls.append([dict(m) for m in messages])
            reply = self.replies[min(len(self.calls), len(self.replies)) - 1]
        return ChatResponse(reply, "", 8, 8, 2.0, 10.0)


class DecisionServer(ThreadingHTTPServer):
    """A fake decision server. `behavior` is ok, error (HTTP 500), notjson, or missing (drops one answer)."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.behavior = "ok"
        self.answers = {"status": {"type": "choice", "choice": "c", "probabilities": {"c": 0.97}, "confidence": 0.97},
                        "ok": {"type": "noul", "noul": 0.9}}
        self.requests: list[dict] = []
        self._lock = threading.Lock()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Handler(BaseHTTPRequestHandler):
    server: DecisionServer

    def log_message(self, *_args) -> None:
        pass

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with self.server._lock:
            self.server.requests.append({"path": self.path, "body": body})
        behavior = self.server.behavior
        if behavior == "error":
            payload, status = b'{"error": "boom"}', 500
        elif behavior == "notjson":
            payload, status = b"<html>not json</html>", 200
        else:
            answers = {k: v for k, v in self.server.answers.items() if k in body["questions"]}
            if behavior == "missing":
                answers.pop(sorted(answers)[0], None)
            payload = json.dumps({"model": "fake", "answers": answers, "usage": {"input_tokens": 9}}).encode()
            status = 200
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def start_server(test: unittest.TestCase) -> DecisionServer:
    server = DecisionServer()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    test.addCleanup(thread.join, 5)
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    return server


def dead_url() -> str:
    """A loopback port with nothing listening."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def trial(spec, case, student, mode, decision=None, max_attempts=3):
    return run_trial(spec, case, student, "LFM3-1.7B", mode=mode, seed=1, temperature=0.1, max_tokens=64,
                     max_attempts=max_attempts, think=False, decision=decision)


class FieldsAndQuestions(unittest.TestCase):
    def test_case1_top_level_enum_and_boolean_only_in_order(self) -> None:
        self.assertEqual(list(decision_fields(SCHEMA)), ["status", "ok"])

    def test_case2_one_value_non_string_and_renderer_fields_skipped(self) -> None:
        schema = {"type": "object", "properties": {
            "single": {"type": "string", "enum": ["only"]},
            "numbers": {"enum": [1, 2, 3]},
            "computed": {"type": "string", "enum": ["x", "y"], "description": "Computed by render.py"},
            "computed_flag": {"type": "boolean", "description": "Set by RENDER.PY from the total"},
        }}
        self.assertEqual(decision_fields(schema), {})
        self.assertEqual(decision_fields(None), {})
        self.assertEqual(decision_fields({"type": "object"}), {})

    def test_case3_questions_without_skill_md(self) -> None:
        schema = {"type": "object", "properties": {**SCHEMA["properties"],
                                                   "phase": {"type": "string", "enum": ["in_progress", "done"]}}}
        q = build_questions(decision_fields(schema), None)
        self.assertEqual(list(q), ["status", "ok", "phase"])
        self.assertEqual(q["status"]["type"], "choice")
        self.assertEqual(list(q["status"]["criteria"]), ["a", "b", "c"])
        self.assertEqual(q["status"]["criteria"], {"a": "a", "b": "b", "c": "c"})
        self.assertTrue(q["status"]["instructions"].startswith("status:"))
        self.assertEqual(q["status"]["instructions"], "status: The state.")
        self.assertEqual(q["ok"], {"type": "noul", "instructions": "ok"})
        self.assertEqual(q["phase"]["criteria"], {"in_progress": "in progress", "done": "done"})

    def test_case4_skill_md_lines_in_instructions_and_criteria(self) -> None:
        status_lines = ["The status field names the queue state.", "Set status from the row header.",
                        "STATUS is never empty.", "Status must match the header word.", "Copy the status exactly."]
        b_line = "Pick b when the row is on hold."
        skill_md = "# Demo\n\n" + "\n".join(f"  {line}  " for line in status_lines) + f"\n{b_line}\nstatuses differ.\n"
        q = build_questions(decision_fields(SCHEMA), skill_md)
        self.assertEqual(q["status"]["instructions"], "status: The state.\n" + "\n".join(status_lines[:3]))
        self.assertEqual(q["status"]["criteria"], {"a": "a", "b": f"b: {b_line}", "c": "c"})
        self.assertEqual(q["ok"]["instructions"], "ok")

    def test_lines_are_cut(self) -> None:
        long_status = "status " + "x" * 400
        long_b = "b " + "y" * 400
        q = build_questions(decision_fields(SCHEMA), f"{long_status}\n{long_b}\n")
        self.assertEqual(q["status"]["instructions"], "status: The state.\n" + long_status[:300])
        self.assertEqual(q["status"]["criteria"]["b"], "b: " + long_b[:200])

    def test_json_example_lines_are_skipped(self) -> None:
        rule = "Set status to b when the row is on hold."
        skill_md = "\n".join([
            '{"status": "b", "ok": true, "total": 3}',
            'Example: {"status": "b"}',
            '["status", "b"]',
            "```status b",
            "   ",
            rule,
        ])
        q = build_questions(decision_fields(SCHEMA), skill_md)
        self.assertEqual(q["status"]["instructions"], "status: The state.\n" + rule)
        self.assertEqual(q["status"]["criteria"], {"a": "a", "b": f"b: {rule}", "c": "c"})
        self.assertEqual(q["ok"]["instructions"], "ok")


class ApplyDecisions(unittest.TestCase):
    fields = decision_fields(SCHEMA)

    def test_case5_choice_and_noul_replace_values(self) -> None:
        answers = {"status": {"type": "choice", "choice": "c"}, "ok": {"type": "noul", "noul": 0.9}}
        out = apply_decisions('{"status":"a","ok":false,"total":3}', self.fields, answers)
        self.assertEqual(json.loads(out), {"status": "c", "ok": True, "total": 3})

    def test_case6_low_noul_is_false_and_missing_field_inserted(self) -> None:
        answers = {"status": {"type": "choice", "choice": "b"}, "ok": {"type": "noul", "noul": 0.4}}
        out = json.loads(apply_decisions('{"status":"a","ok":true,"total":3}', self.fields, answers))
        self.assertIs(out["ok"], False)
        out = json.loads(apply_decisions('{"status":"a","total":3}', self.fields, answers))
        self.assertEqual(out, {"status": "b", "total": 3, "ok": False})

    def test_gate_choice_above_and_below(self) -> None:
        answers = {"status": {"type": "choice", "choice": "c", "probabilities": {"c": 0.5}, "confidence": 0.9}}
        reply = '{"status": "a", "total": 3}'
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, answers, min_confidence=0.9))["status"], "c")
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, answers, min_confidence=0.91))["status"], "a")

    def test_gate_noul_above_and_below(self) -> None:
        reply = '{"status": "a", "ok": true, "total": 3}'
        low = {"ok": {"type": "noul", "noul": 0.2}}  # confidence 0.8 that ok is false
        self.assertIs(json.loads(apply_decisions(reply, self.fields, low, min_confidence=0.75))["ok"], False)
        self.assertIs(json.loads(apply_decisions(reply, self.fields, low, min_confidence=0.85))["ok"], True)
        high = {"ok": {"type": "noul", "noul": 0.9}}
        reply_false = '{"status": "a", "ok": false, "total": 3}'
        self.assertIs(json.loads(apply_decisions(reply_false, self.fields, high, min_confidence=0.9))["ok"], True)
        self.assertIs(json.loads(apply_decisions(reply_false, self.fields, high, min_confidence=0.95))["ok"], False)

    def test_gate_missing_confidence_falls_back_to_probability(self) -> None:
        answers = {"status": {"type": "choice", "choice": "c", "probabilities": {"a": 0.3, "c": 0.7}}}
        reply = '{"status": "a"}'
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, answers, min_confidence=0.6))["status"], "c")
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, answers, min_confidence=0.8))["status"], "a")
        bare = {"status": {"type": "choice", "choice": "c"}}  # no confidence at all: only the default gate passes
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, bare))["status"], "c")
        self.assertEqual(json.loads(apply_decisions(reply, self.fields, bare, min_confidence=0.1))["status"], "a")

    def test_gate_decides_whether_a_missing_field_is_inserted(self) -> None:
        answers = {"ok": {"type": "noul", "noul": 0.6}}  # confidence 0.6
        self.assertEqual(json.loads(apply_decisions('{"status": "a"}', self.fields, answers, min_confidence=0.5)),
                         {"status": "a", "ok": True})
        self.assertEqual(json.loads(apply_decisions('{"status": "a"}', self.fields, answers, min_confidence=0.7)),
                         {"status": "a"})

    def test_no_change_returns_the_reply_byte_for_byte(self) -> None:
        answers = {"status": {"type": "choice", "choice": "c", "confidence": 0.8}, "ok": {"type": "noul", "noul": 0.9}}
        same = '{"status":"c",  "ok":true,"total":3,"total":4}'  # odd spacing and a duplicate key survive
        self.assertEqual(apply_decisions(same, self.fields, answers), same)
        gated = '{"status": "a",  "ok": true}'
        self.assertEqual(apply_decisions(gated, self.fields, answers, min_confidence=0.95), gated)
        self.assertEqual(json.loads(apply_decisions('{"status":"c","ok":1}', self.fields, answers))["ok"], True)
        self.assertIs(json.loads(apply_decisions('{"status":"c","ok":1}', self.fields, answers))["ok"], True)

    def test_noul_outside_zero_to_one_is_not_an_answer(self) -> None:
        from p90.decision import _answer_ok

        question = {"type": "noul", "instructions": "ok"}
        for value, ok in ((0.0, True), (1.0, True), (0.5, True), (1.5, False), (-0.1, False), (True, False)):
            with self.subTest(value=value):
                self.assertIs(_answer_ok(question, {"noul": value}), ok)

    def test_case7_non_object_reply_unchanged(self) -> None:
        answers = {"status": {"type": "choice", "choice": "c"}, "ok": {"type": "noul", "noul": 0.9}}
        for reply in ("not json", "[1,2]", '```json\n{"status": "a"}\n```'):
            with self.subTest(reply=reply):
                self.assertEqual(apply_decisions(reply, self.fields, answers), reply)


class Backend(unittest.TestCase):
    def setUp(self) -> None:
        self.server = start_server(self)
        self.questions = build_questions(decision_fields(SCHEMA), None)

    def test_case8_ok_returns_answers(self) -> None:
        backend = DecisionBackend(self.server.url + "/")
        answers = backend.decide("row 1", self.questions)
        self.assertEqual(answers["status"]["choice"], "c")
        self.assertEqual(answers["ok"]["noul"], 0.9)
        self.assertEqual(self.server.requests[0]["path"], "/v1/systemone")
        self.assertEqual(self.server.requests[0]["body"], {"state": "row 1", "questions": self.questions})
        self.assertGreater(backend.last_latency_ms, 0.0)

    def test_case8_failures_raise(self) -> None:
        for behavior in ("error", "notjson", "missing"):
            with self.subTest(behavior=behavior):
                self.server.behavior = behavior
                with self.assertRaises(DecisionError):
                    DecisionBackend(self.server.url).decide("row 1", self.questions)

    def test_unreachable_raises(self) -> None:
        with self.assertRaises(DecisionError):
            DecisionBackend(dead_url(), timeout=5).decide("row 1", self.questions)


class HybridTrial(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        write_skill(self.root, "demo", SCHEMA, {"dev.jsonl": dev_rows(2), "heldout.jsonl": dev_rows(1, "h")})
        self.spec = load_skill("demo", self.root)
        self.cases = load_jsonl(self.spec.dev_path)
        self.server = start_server(self)

    def test_case9_decision_fixes_status_once_per_trial(self) -> None:
        student = FakeStudent()
        # The first reply has no total, so the runtime check sends it back once; both say status a.
        student.replies = ['{"status": "a", "ok": false}', '{"status": "a", "ok": false, "total": 3}']
        rec = trial(self.spec, self.cases[0], student, "hybrid", DecisionBackend(self.server.url))
        self.assertTrue(rec.grade_passed, rec)
        self.assertEqual(rec.attempts, 2)
        self.assertEqual(len(self.server.requests), 1)
        self.assertEqual(json.loads(rec.final_output), {"status": "c", "ok": True, "total": 3})
        # The FIX turn carries the reply as the checker saw it, with the decision applied.
        self.assertEqual(json.loads(student.calls[1][2]["content"]), {"status": "c", "ok": True})
        self.assertEqual(student.calls[0], [{"role": "system", "content": self.spec_text()},
                                            {"role": "user", "content": "row d0"}])
        self.assertEqual(self.server.requests[0]["body"]["state"], "row d0")
        self.assertEqual(list(self.server.requests[0]["body"]["questions"]), ["status", "ok"])

    def test_hybrid_min_confidence_reaches_the_reply_and_decisions_are_recorded(self) -> None:
        backend = DecisionBackend(self.server.url)
        rec = run_trial(self.spec, self.cases[0], FakeStudent(), "LFM3-1.7B", mode="hybrid", seed=1, temperature=0.1,
                        max_tokens=64, max_attempts=1, think=False, decision=backend, decision_min_confidence=0.99)
        self.assertFalse(rec.grade_passed)  # status confidence 0.97 < 0.99, so the student's a stays
        self.assertEqual(json.loads(rec.final_output)["status"], "a")
        self.assertEqual(rec.decisions, {"status": {"value": "c", "confidence": 0.97},
                                         "ok": {"value": True, "confidence": 0.9}})
        rec = run_trial(self.spec, self.cases[0], FakeStudent(), "LFM3-1.7B", mode="hybrid", seed=1, temperature=0.1,
                        max_tokens=64, max_attempts=1, think=False, decision=backend, decision_min_confidence=0.95)
        self.assertTrue(rec.grade_passed, rec)

    def test_decisions_only_on_hybrid_trial_dicts(self) -> None:
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            hybrid = evaluate_skill("demo", mode="hybrid", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                                    verbose=False, decision=DecisionBackend(self.server.url),
                                    decision_min_confidence=0.5)
            distilled = evaluate_skill("demo", mode="distilled", split="dev", seeds=1, model="LFM3-1.7B",
                                       root=self.root, verbose=False)
        self.assertEqual(hybrid["decision"]["min_confidence"], 0.5)
        self.assertEqual(hybrid["trials"][0]["decisions"]["status"], {"value": "c", "confidence": 0.97})
        self.assertNotIn("decisions", distilled["trials"][0])
        self.assertEqual(set(hybrid["trials"][0]) - set(distilled["trials"][0]), {"decisions"})
        with self.assertRaises(ValueError):
            evaluate_skill("demo", mode="hybrid", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                           verbose=False, decision=DecisionBackend(self.server.url), decision_min_confidence=1.5)

    def test_case9_distilled_fails_without_decision(self) -> None:
        rec = trial(self.spec, self.cases[0], FakeStudent(), "distilled")
        self.assertFalse(rec.grade_passed)

    def spec_text(self) -> str:
        from p90.runner import _strip_frontmatter

        return _strip_frontmatter(SKILL_MD)

    def test_case10_distilled_ignores_decision_backend(self) -> None:
        with_decision, without = FakeStudent(), FakeStudent()
        rec_a = trial(self.spec, self.cases[0], with_decision, "distilled", DecisionBackend(self.server.url))
        rec_b = trial(self.spec, self.cases[0], without, "distilled")
        self.assertEqual(self.server.requests, [])
        self.assertEqual(with_decision.calls, without.calls)
        self.assertEqual(with_decision.calls[0], [{"role": "system", "content": self.spec_text()},
                                                  {"role": "user", "content": "row d0"}])
        self.assertEqual(rec_a.final_output, rec_b.final_output)
        for mode in ("bare",):
            a, b = FakeStudent(), FakeStudent()
            trial(self.spec, self.cases[0], a, mode, DecisionBackend(self.server.url))
            trial(self.spec, self.cases[0], b, mode)
            self.assertEqual(a.calls, b.calls)
        self.assertEqual(self.server.requests, [])

    def test_hybrid_without_backend_is_value_error(self) -> None:
        with self.assertRaises(ValueError):
            trial(self.spec, self.cases[0], FakeStudent(), "hybrid")
        with self.assertRaises(ValueError):
            evaluate_skill("demo", mode="hybrid", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                           verbose=False)

    def test_evaluate_refuses_hybrid_on_heldout(self) -> None:
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            with self.assertRaises(ValueError):
                evaluate_skill("demo", mode="hybrid", split="heldout", seeds=1, model="LFM3-1.7B", root=self.root,
                               verbose=False, decision=DecisionBackend(self.server.url))
        self.assertEqual(self.server.requests, [])

    def test_case11_decision_down_fails_trial_and_eval_goes_on(self) -> None:
        with mock.patch("p90.runner.LocalBackend", FakeStudent):
            result = evaluate_skill("demo", mode="hybrid", split="dev", seeds=1, model="LFM3-1.7B", root=self.root,
                                    verbose=False, decision=DecisionBackend(dead_url(), timeout=5))
        self.assertEqual(len(result["trials"]), 2)
        for rec in result["trials"]:
            self.assertFalse(rec["grade_passed"])
            self.assertTrue(rec["runtime_log"].startswith("decision backend error:"), rec["runtime_log"])
        self.assertEqual(result["summary"]["failures"], 2)

    def test_case11_one_bad_answer_fails_only_that_trial(self) -> None:
        self.server.behavior = "error"
        rec = trial(self.spec, self.cases[0], FakeStudent(), "hybrid", DecisionBackend(self.server.url))
        self.assertTrue(rec.runtime_log.startswith("decision backend error:"))
        self.server.behavior = "ok"
        rec = trial(self.spec, self.cases[1], FakeStudent(), "hybrid", DecisionBackend(self.server.url))
        self.assertTrue(rec.grade_passed, rec)

    def test_case12_no_decision_fields_matches_distilled(self) -> None:
        plain = {"type": "object", "properties": {"status": {"type": "string"}, "total": {"type": "number"}}}
        write_skill(self.root, "plain", plain, {"dev.jsonl": dev_rows(1), "heldout.jsonl": dev_rows(1, "h")})
        spec = load_skill("plain", self.root)
        case = load_jsonl(spec.dev_path)[0]
        hybrid_student, distilled_student = FakeStudent(), FakeStudent()
        rec_h = trial(spec, case, hybrid_student, "hybrid", DecisionBackend(self.server.url))
        rec_d = trial(spec, case, distilled_student, "distilled")
        self.assertEqual(self.server.requests, [])
        self.assertEqual(hybrid_student.calls, distilled_student.calls)
        for key in ("attempts", "runtime_passed", "grade_passed", "runtime_log", "grade_log", "final_output",
                    "latency_ms", "tokens_out"):
            self.assertEqual(getattr(rec_h, key), getattr(rec_d, key), key)


class EvalCli(unittest.TestCase):
    def test_case13_hybrid_on_heldout_refused(self) -> None:
        argv = ["eval", "conventional-commit", "--mode", "hybrid", "--split", "heldout",
                "--decision-url", "http://127.0.0.1:9"]
        boom = mock.Mock(side_effect=AssertionError("must not run"))
        out = io.StringIO()
        with mock.patch.object(cli, "evaluate_skill", boom), mock.patch.object(cli, "scan_path", boom), \
                mock.patch.object(cli, "_begin_attempt", boom), mock.patch.object(cli, "repo_root", boom), \
                contextlib.redirect_stdout(out):
            code = cli.main(argv)
        self.assertNotEqual(code, 0)
        self.assertIn("heldout", out.getvalue())
        boom.assert_not_called()
        # The default split is heldout, so hybrid without --split is refused the same way.
        with mock.patch.object(cli, "evaluate_skill", boom), mock.patch.object(cli, "scan_path", boom), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertNotEqual(cli.main(argv[:4] + argv[6:]), 0)
        boom.assert_not_called()

    def test_hybrid_needs_decision_url(self) -> None:
        boom = mock.Mock(side_effect=AssertionError("must not run"))
        with mock.patch.object(cli, "evaluate_skill", boom), mock.patch.object(cli, "scan_path", boom), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertNotEqual(cli.main(["eval", "conventional-commit", "--mode", "hybrid", "--split", "dev"]), 0)
            self.assertNotEqual(cli.main(["eval", "conventional-commit", "--mode", "distilled", "--split", "dev",
                                          "--decision-url", "http://127.0.0.1:9"]), 0)
            self.assertNotEqual(cli.main(["eval", "conventional-commit", "--mode", "distilled", "--split", "dev",
                                          "--decision-min-confidence", "0.8"]), 0)
            self.assertNotEqual(cli.main(["eval", "conventional-commit", "--mode", "hybrid", "--split", "dev",
                                          "--decision-url", "http://127.0.0.1:9", "--decision-min-confidence", "2"]), 0)
        boom.assert_not_called()


if __name__ == "__main__":
    unittest.main()
