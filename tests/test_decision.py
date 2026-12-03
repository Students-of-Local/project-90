"""The decision-model arm (experiment only): field selection, questions, the decision client and applying its answers.

No network: a local http.server on 127.0.0.1 stands in for the decision server.
"""
from __future__ import annotations

import json
import socket
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.decision import (  # noqa: E402
    DecisionBackend, DecisionError, apply_decisions, build_questions, decision_fields,
)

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


if __name__ == "__main__":
    unittest.main()
