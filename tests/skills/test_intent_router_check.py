"""Tests for the intent-router skill: checker, renderer, fake decision server and the distilled loop."""

import importlib.util
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler  # noqa: F401  (documents the copied pattern)
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "intent-router" / "scripts"
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse, ModelInfo  # noqa: E402
from p90.decision import DecisionBackend  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import load_jsonl, load_skill  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load(SCRIPTS / "render.py", "intent_router_render")
CHECK = _load(SCRIPTS / "check.py", "intent_router_check")
FAKE = _load(ROOT / "scripts" / "decision_fake.py", "intent_router_fake")

check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
render = RENDER.render

DEV = [
    json.loads(line)
    for line in (ROOT / "skills" / "intent-router" / "evals" / "dev.jsonl")
    .read_text()
    .splitlines()
    if line.strip()
]
CASE = DEV[0]
CASE2 = DEV[1]
INPUT = CASE["input"]


def intermediate(case, matched=None, primary=None, multi_step=None):
    payload = json.loads(case["input"])
    expected = case["expected"]
    return {
        "choices": payload["CHOICES"],
        "matched": [row["skill"] for row in expected["route"]]
        if matched is None
        else matched,
        "primary": expected["primary"] if primary is None else primary,
        "multi_step": expected["multi_step"] if multi_step is None else multi_step,
    }


def output_for(case):
    return render(json.dumps(intermediate(case)))


class FakeStudent:
    """Replies with the recorded intermediate JSON, like the distilled student would."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def inspect_model(self, model):
        return ModelInfo(model, "openai", "http://student.invalid", 1.7, "Q4_K_M", 1.1)

    def chat(self, model, messages, **_kwargs):
        self.calls.append([dict(message) for message in messages])
        reply = self.replies[min(len(self.calls), len(self.replies)) - 1]
        return ChatResponse(reply, "", 8, 8, 2.0, 10.0)


class FakeServer:
    def __init__(self):
        self.server = FAKE.FakeDecisionServer(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self):
        return self.server.url

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


class CheckerPositives(unittest.TestCase):
    def test_every_dev_expected_passes(self):
        for case in DEV:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], output_for(case)), [])
                self.assertEqual(check_grade(case, output_for(case)), [])

    def test_renderer_route_matches_expected(self):
        for case in DEV:
            with self.subTest(case=case["id"]):
                got = json.loads(output_for(case))
                self.assertEqual(
                    [row["skill"] for row in got["route"]],
                    [row["skill"] for row in case["expected"]["route"]],
                )
                self.assertEqual(got["primary"], case["expected"]["primary"])
                self.assertEqual(got["multi_step"], case["expected"]["multi_step"])

    def test_route_keeps_choices_order_and_dedupes(self):
        case = CASE2
        payload = json.loads(case["input"])
        reply = json.dumps(
            {
                "choices": payload["CHOICES"],
                "matched": [
                    "spreadsheet-builder",
                    "chart-builder",
                    "spreadsheet-builder",
                ],
                "primary": "chart-builder",
                "multi_step": True,
            }
        )
        got = json.loads(render(reply))
        self.assertEqual(
            [row["skill"] for row in got["route"]],
            ["chart-builder", "spreadsheet-builder"],
        )
        self.assertEqual(got["primary"], "chart-builder")

    def test_multi_step_false_routes_only_the_primary(self):
        case = CASE2
        payload = json.loads(case["input"])
        reply = json.dumps(
            {
                "choices": payload["CHOICES"],
                "matched": ["chart-builder", "spreadsheet-builder"],
                "primary": "chart-builder",
                "multi_step": False,
            }
        )
        got = json.loads(render(reply))
        self.assertEqual([row["skill"] for row in got["route"]], ["chart-builder"])
        self.assertFalse(got["multi_step"])

    def test_primary_is_the_highest_confidence_entry(self):
        got = json.loads(output_for(CASE2))
        confidences = [row["confidence"] for row in got["route"]]
        primary_confidence = next(
            row["confidence"] for row in got["route"] if row["skill"] == got["primary"]
        )
        self.assertEqual(primary_confidence, max(confidences))


class CheckerNegatives(unittest.TestCase):
    def test_unknown_route_skill_fails(self):
        bad = json.loads(output_for(CASE))
        bad["route"][0]["skill"] = "ghost-skill"
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))
        self.assertTrue(
            any(
                "not in CHOICES" in line
                for line in check_runtime(INPUT, json.dumps(bad))
            )
        )

    def test_duplicate_route_entry_fails(self):
        bad = json.loads(output_for(CASE2))
        bad["route"].append(dict(bad["route"][0]))
        problems = check_runtime(CASE2["input"], json.dumps(bad))
        self.assertTrue(problems)
        self.assertTrue(any("more than once" in line for line in problems))

    def test_bad_confidence_fails(self):
        for value in (1.4, -0.1, "0.9", True):
            bad = json.loads(output_for(CASE))
            bad["route"][0]["confidence"] = value
            with self.subTest(value=value):
                problems = check_runtime(INPUT, json.dumps(bad))
                self.assertTrue(problems)
                self.assertTrue(any("confidence" in line for line in problems))

    def test_multi_step_wrong_fails(self):
        bad = json.loads(output_for(CASE2))
        bad["multi_step"] = False
        self.assertTrue(check_runtime(CASE2["input"], json.dumps(bad)))
        bad = json.loads(output_for(CASE))
        bad["multi_step"] = True
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))
        self.assertTrue(
            any("multi_step" in line for line in check_runtime(INPUT, json.dumps(bad)))
        )

    def test_primary_outside_choices_fails(self):
        bad = json.loads(output_for(CASE))
        bad["primary"] = "ghost-skill"
        self.assertTrue(check_runtime(INPUT, json.dumps(bad)))

    def test_primary_not_in_route_fails(self):
        bad = json.loads(output_for(CASE2))
        bad["primary"] = "spreadsheet-builder"
        bad["route"] = [
            row for row in bad["route"] if row["skill"] != "spreadsheet-builder"
        ]
        problems = check_runtime(CASE2["input"], json.dumps(bad))
        self.assertTrue(any("appear in route" in line for line in problems))

    def test_route_order_must_follow_choices(self):
        bad = json.loads(output_for(CASE2))
        bad["route"].reverse()
        self.assertTrue(check_runtime(CASE2["input"], json.dumps(bad)))

    def test_extra_or_missing_fields_fail(self):
        good = json.loads(output_for(CASE))
        extra = dict(good)
        extra["reason"] = "because"
        self.assertTrue(check_runtime(INPUT, json.dumps(extra)))
        for key in ("route", "primary", "multi_step"):
            missing = dict(good)
            del missing[key]
            self.assertTrue(check_runtime(INPUT, json.dumps(missing)), key)

    def test_fences_and_empty_fail(self):
        self.assertTrue(check_runtime(INPUT, ""))
        self.assertTrue(check_runtime(INPUT, "```json\n" + output_for(CASE) + "\n```"))

    def test_wrong_primary_fails_grade_only(self):
        bad = json.loads(output_for(CASE2))
        bad["primary"] = "spreadsheet-builder"
        # Make the route still valid: two entries, primary present, highest confidence.
        bad["route"] = [
            {"skill": "chart-builder", "confidence": 0.90},
            {"skill": "spreadsheet-builder", "confidence": 0.95},
        ]
        self.assertEqual(check_runtime(CASE2["input"], json.dumps(bad)), [])
        self.assertTrue(check_grade(CASE2, json.dumps(bad)))

    def test_missing_matched_skill_fails_grade(self):
        case = CASE2
        bad = json.loads(output_for(case))
        removed = [row for row in bad["route"] if row["skill"] != "spreadsheet-builder"]
        bad["route"] = removed
        bad["multi_step"] = False
        self.assertEqual(check_runtime(case["input"], json.dumps(bad)), [])
        self.assertTrue(check_grade(case, json.dumps(bad)))


class RendererErrors(unittest.TestCase):
    def test_unknown_choice_skill_is_rejected(self):
        reply = json.dumps(
            {
                "choices": [{"skill": "ghost-skill", "when": "anything"}],
                "matched": ["ghost-skill"],
                "primary": "ghost-skill",
                "multi_step": False,
            }
        )
        with self.assertRaises(RENDER.Bad) as caught:
            render(reply)
        self.assertIn("routing card", str(caught.exception))

    def test_matched_skill_outside_choices_is_rejected(self):
        payload = json.loads(CASE["input"])
        reply = json.dumps(
            {
                "choices": payload["CHOICES"],
                "matched": ["invoice-extract"],
                "primary": "chart-builder",
                "multi_step": False,
            }
        )
        with self.assertRaises(RENDER.Bad) as caught:
            render(reply)
        self.assertIn("not in choices", str(caught.exception))

    def test_non_json_and_fences_are_rejected(self):
        for text in ("", "not json", "```json\n{}\n```"):
            with self.subTest(text=text), self.assertRaises(RENDER.Bad):
                render(text)


class FakeDecisionServer(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer()
        self.addCleanup(self.server.close)

    def test_answers_the_decision_contract(self):
        backend = DecisionBackend(self.server.url)
        questions = {
            "primary": {
                "type": "choice",
                "instructions": "primary",
                "criteria": {"chart-builder": "chart", "spreadsheet-builder": "sheet"},
            },
            "multi_step": {"type": "noul", "instructions": "multi_step"},
        }
        answers = backend.decide(CASE2["input"], questions)
        self.assertEqual(answers["primary"]["choice"], "chart-builder")
        self.assertGreaterEqual(answers["multi_step"]["noul"], 0.5)
        self.assertEqual(self.server.server.requests[0]["path"], "/v1/systemone")

    def test_rule_answers_match_every_dev_case(self):
        for case in DEV:
            payload = json.loads(case["input"])
            questions = {
                "primary": {
                    "type": "choice",
                    "instructions": "primary",
                    "criteria": {
                        entry["skill"]: entry["skill"] for entry in payload["CHOICES"]
                    },
                },
                "multi_step": {"type": "noul", "instructions": "multi_step"},
            }
            answers = FAKE.answer(case["input"], questions)
            with self.subTest(case=case["id"]):
                self.assertEqual(
                    answers["primary"]["choice"], case["expected"]["primary"]
                )
                self.assertEqual(
                    answers["multi_step"]["noul"] >= 0.5, case["expected"]["multi_step"]
                )


class DistilledLoop(unittest.TestCase):
    def setUp(self):
        self.server = FakeServer()
        self.addCleanup(self.server.close)
        self.spec = load_skill("intent-router", ROOT)

    def test_distilled_trial_passes_with_the_fake_decision_server(self):
        case = CASE
        student = FakeStudent([json.dumps(intermediate(case))])
        record = run_trial(
            self.spec,
            case,
            student,
            "LFM3-1.7B",
            mode="distilled",
            seed=1,
            temperature=0.1,
            max_tokens=512,
            max_attempts=2,
            think=False,
            decision=DecisionBackend(self.server.url),
        )
        self.assertTrue(record.grade_passed, record.grade_log)
        self.assertIn("decisions", record.__dict__)
        self.assertEqual(
            json.loads(record.final_output)["primary"], case["expected"]["primary"]
        )

    def test_distilled_trial_fails_when_the_student_misses_a_skill(self):
        case = CASE2
        student = FakeStudent(
            [
                json.dumps(
                    intermediate(case, matched=["chart-builder"], multi_step=False)
                )
            ]
        )
        record = run_trial(
            self.spec,
            case,
            student,
            "LFM3-1.7B",
            mode="distilled",
            seed=1,
            temperature=0.1,
            max_tokens=512,
            max_attempts=1,
            think=False,
            decision=DecisionBackend(self.server.url),
        )
        self.assertFalse(record.grade_passed)
        self.assertTrue(record.grade_log.startswith("FAIL: route skills"))

    def test_dev_case_list_is_intact(self):
        cases = load_jsonl(self.spec.dev_path)
        self.assertEqual(len(cases), 8)
        self.assertEqual(len({case["input"] for case in cases}), len(cases))


if __name__ == "__main__":
    unittest.main()
