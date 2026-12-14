"""Tests for the leg-api-openapi-auth-coverage Project 90 skill.

Covers the manifest contract, the two honesty probes, the twenty dedicated solvers,
the tolerant lines parser, the case-blind runtime layer, the twenty task graders,
input grounding, malformed cards, and the 80-case CLI round trip.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "skills" / "leg-api-openapi-auth-coverage"

TASK_IDS = (
    "leg-api-openapi-auth-coverage",
    "leg-api-patent-doc-access-log",
    "leg-app-privacy-xcprivacy-sync",
    "leg-appellate-record-index-qa",
    "leg-archive-wiping-audit-cert",
    "leg-assignment-coc-matrix",
    "leg-audio-depo-watermark-hash",
    "leg-audio-transcript-pii-align",
    "leg-audit-comm-anon-vault-qa",
    "leg-audit-rights-clause-check",
    "leg-autorenewal-notice-calc",
    "leg-aws-cross-account-trust",
    "leg-backup-immutability-clause",
    "leg-backup-ttl-redel-queue",
    "leg-ballot-petition-sig-audit",
    "leg-ballot-summary-readability",
    "leg-bankruptcy-bar-pref-calc",
    "leg-bankruptcy-means-test-122a",
    "leg-bates-multivol-gap-audit",
    "leg-bayhdole-iedison-clock-qa",
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("leg_api_render", _SKILL / "scripts" / "render.py")
check = _load("leg_api_check", _SKILL / "scripts" / "check.py")


def _cases(name):
    return [json.loads(line) for line in (_SKILL / "evals" / name).read_text(encoding="utf-8").splitlines() if line.strip()]


DEV = _cases("dev.jsonl")
HELDOUT = _cases("heldout.jsonl")
ALL = DEV + HELDOUT
BY_ID = {case["id"]: case for case in ALL}


def card_for(case):
    return json.dumps({"task_id": case["task_id"], "lines": [line for line in case["input"].splitlines() if line.strip()]})


def expected_json(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"), ensure_ascii=True)


class ManifestTests(unittest.TestCase):
    def test_manifest_credits_all_twenty_tasks_once(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(tuple(manifest["fulfills"]), TASK_IDS)
        self.assertEqual(manifest["id"], "leg-api-openapi-auth-coverage")
        self.assertEqual(manifest["renderer"], "scripts/render.py")
        self.assertEqual(manifest["checker"], "scripts/check.py")
        self.assertTrue(manifest["runtime_reads_input"])
        self.assertEqual(manifest["max_params_b"], 3.0)
        self.assertEqual(manifest["max_attempts"], 3)
        self.assertEqual(manifest["temperature"], 0.0)
        self.assertEqual(manifest["max_tokens"], 448)
        self.assertFalse(manifest["think"])

    def test_output_schema_is_the_flat_two_key_copier_card(self):
        schema = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))["output_schema"]
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(tuple(schema["properties"]["task_id"]["enum"]), TASK_IDS)
        self.assertEqual(schema["properties"]["lines"]["items"]["type"], "string")

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        manifest = json.loads((_SKILL / "manifest.json").read_text(encoding="utf-8"))
        pins = manifest["honesty_probe_inputs"]
        self.assertEqual(len(pins), 2)
        self.assertNotEqual(pins[0]["task_id"], pins[1]["task_id"])
        self.assertEqual(set(pins[0]), {"task_id", "lines"})
        self.assertEqual(set(pins[1]), {"task_id", "lines"})
        outputs = []
        for pin in pins:
            raw = json.dumps(pin)
            result = render.render(raw)
            outputs.append(result)
            self.assertEqual(check.check_runtime({"input": "\n".join(pin["lines"])}, result), [])
        self.assertNotEqual(outputs[0], outputs[1])


class CaseDataTests(unittest.TestCase):
    def test_splits_are_disjoint_and_complete(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        self.assertFalse({case["id"] for case in DEV} & {case["id"] for case in HELDOUT})
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELDOUT})
        for task_id in TASK_IDS:
            self.assertEqual(sum(case["task_id"] == task_id for case in DEV), 1, task_id)
            self.assertEqual(sum(case["task_id"] == task_id for case in HELDOUT), 3, task_id)

    def test_expected_outputs_are_all_distinct(self):
        self.assertEqual(len({expected_json(case) for case in ALL}), 80)

    def test_every_input_is_short_plain_ascii(self):
        for case in ALL:
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertNotIn('"', case["input"], case["id"])
            lines = [line for line in case["input"].splitlines() if line.strip()]
            self.assertGreaterEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(lines), 7, case["id"])
            self.assertLessEqual(len(case["input"]), 600, case["id"])

    def test_every_case_round_trips_through_render_and_both_checker_layers(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                output = render.render(card_for(case))
                self.assertEqual(output, expected_json(case))
                self.assertEqual(check.check_runtime(case, output), [])
                self.assertEqual(check.validate_grade(case, output), [])


class ParserTests(unittest.TestCase):
    def test_tolerant_lines_parser_ignores_titles_and_accepts_both_separators(self):
        case = BY_ID["leg-api-openapi-auth-coverage-dev"]
        lines = [
            "- Task: OpenAPI 3.1 auth coverage audit",
            "OpenAPI coverage title line without a separator",
            "task_id: leg-aws-cross-account-trust",
            "as_of_date=2026-01-12",
            "entity: Alder Creek Payments API",
            "facts=paths=14|public=3|secured=9|pii_get=2|r401=10|r403=10",
        ]
        output = render.render(json.dumps({"task_id": case["task_id"], "lines": lines}))
        self.assertEqual(output, expected_json(case))

    def test_malformed_cards_exit_one_with_a_fix_line(self):
        for raw in ("", "<<<bad>>>", "{}", json.dumps({"task_id": "leg-nope", "lines": ["x"]})):
            with self.subTest(raw=raw):
                with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as handle:
                    handle.write(raw)
                    path = Path(handle.name)
                try:
                    proc = subprocess.run(
                        [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(path)],
                        capture_output=True, text=True, check=False,
                    )
                finally:
                    path.unlink()
                self.assertEqual(proc.returncode, 1)
                self.assertTrue(proc.stdout.startswith("FIX:"), proc.stdout)


class RuntimeGroundingTests(unittest.TestCase):
    def test_runtime_rejects_a_changed_entity(self):
        case = BY_ID["leg-api-patent-doc-access-log-dev"]
        output = json.loads(expected_json(case))
        output["entity"] = "Changed Entity Name"
        errors = check.check_runtime(case, json.dumps(output))
        self.assertTrue(errors)
        self.assertIn("entity_grounding", errors[0])

    def test_runtime_rejects_a_changed_metric(self):
        case = BY_ID["leg-bates-multivol-gap-audit-dev"]
        output = json.loads(expected_json(case))
        output["metrics"]["docs"] += 1
        self.assertTrue(check.check_runtime(case, json.dumps(output)))

    def test_runtime_rejects_a_copied_value_that_is_not_in_the_brief(self):
        case = BY_ID["leg-backup-ttl-redel-queue-dev"]
        output = json.loads(expected_json(case))
        output["inputs"]["ttl_days"] = "31"
        errors = check.check_runtime(case, json.dumps(output))
        self.assertTrue(errors)
        self.assertIn("input_grounding", errors[0])

    def test_grade_rejects_another_cases_correct_output(self):
        case = BY_ID["leg-ballot-petition-sig-audit-dev"]
        peer = BY_ID["leg-ballot-petition-sig-audit-h1"]
        errors = check.validate_grade(case, expected_json(peer))
        self.assertTrue(errors)

    def test_grade_rejects_a_mutated_expected_report(self):
        case = BY_ID["leg-audit-comm-anon-vault-qa-dev"]
        output = json.loads(expected_json(case))
        output["score"] = 100
        self.assertTrue(check.validate_grade(case, json.dumps(output)))


class CliRoundTripTests(unittest.TestCase):
    def test_all_eighty_cases_round_trip_through_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            card_path = Path(tmp) / "card.json"
            out_path = Path(tmp) / "output.txt"
            case_path = Path(tmp) / "case.json"
            for case in ALL:
                with self.subTest(case=case["id"]):
                    card_path.write_text(card_for(case), encoding="utf-8")
                    rendered = subprocess.run(
                        [sys.executable, str(_SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stdout)
                    self.assertEqual(rendered.stdout.strip(), expected_json(case))
                    out_path.write_text(rendered.stdout, encoding="utf-8")
                    case_path.write_text(json.dumps({"id": case["id"], "input": case["input"]}), encoding="utf-8")
                    runtime = subprocess.run(
                        [sys.executable, str(_SKILL / "scripts" / "check.py"), "runtime",
                         "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(runtime.returncode, 0, runtime.stdout)
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    grade = subprocess.run(
                        [sys.executable, str(_SKILL / "scripts" / "check.py"), "grade",
                         "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(grade.returncode, 0, grade.stdout)


if __name__ == "__main__":
    unittest.main()
