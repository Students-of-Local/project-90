import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "cx-ai-eval-release-gate"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location("cx_ai_eval_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS

EVALS = SCRIPTS.parent / "evals"
MANIFEST = json.loads((SCRIPTS.parent / "manifest.json").read_text(encoding="utf-8"))


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def sorted_json(value):
    return json.dumps(value, sort_keys=True)


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], separators=(",", ":"))


def lines_of(case):
    return list(case["expected"]["lines"])


def replace_line(case, index, text):
    card = copy.deepcopy(case["expected"])
    card["lines"][index] = text
    return json.dumps(card, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "cx-ai-eval-release-gate")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertFalse(MANIFEST["think"])
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(set(MANIFEST), {
            "id", "title", "domain", "version", "fulfills", "scope", "tags",
            "max_params_b", "max_attempts", "temperature", "max_tokens", "think",
            "skill_file", "checker", "renderer", "runtime_reads_input",
            "bare_prompt", "output_schema", "honesty_probe_inputs",
        })

    def test_output_schema_is_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertGreaterEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertLessEqual(schema["properties"]["lines"]["maxItems"], 10)

    def test_skill_file_contract(self):
        text = (SCRIPTS.parent / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 105)
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertTrue(text.isascii())
        self.assertEqual(text.count("| cx-"), 20)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy ONLY the brief's data lines", text)

    def test_probes_are_two_distinct_schema_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        values = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertIsInstance(probe["lines"], list)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            values.append(render(json.dumps(probe)))
        self.assertEqual(len(set(values)), 2)
        inputs = {case["input"] for case in ALL}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, separators=(",", ":")), inputs)


class EvalCorpusTest(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        dev_counts = {task: 0 for task in TASK_IDS}
        held_counts = {task: 0 for task in TASK_IDS}
        for case in DEV:
            dev_counts[case["task_id"]] += 1
        for case in HELDOUT:
            held_counts[case["task_id"]] += 1
        self.assertEqual(dev_counts, {task: 1 for task in TASK_IDS})
        self.assertEqual(held_counts, {task: 3 for task in TASK_IDS})

    def test_inputs_and_expected_are_all_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({sorted_json(case["expected"]) for case in ALL}), 80)
        for task in TASK_IDS:
            rows = {sorted_json(c["expected"]) for c in HELDOUT if c["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_cards_are_short_ascii_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertTrue(4 <= len(card["lines"]) <= 7)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertTrue(all(": " in line or "=" in line for line in card["lines"]))

    def test_entities_and_dates_do_not_repeat(self):
        entities = []
        dates = []
        for case in ALL:
            lines = card_of(case)["lines"]
            entities.append(lines[0].split(": ", 1)[1])
            dates.append(lines[1].split(": ", 1)[1])
        self.assertEqual(len(set(entities)), 80)
        self.assertEqual(len(set(dates)), 80)

    def test_every_task_output_has_grounded_identifier(self):
        for case in ALL:
            card = card_of(case)
            lines = lines_of(case)
            labels = [line.split(": ", 1)[0] for line in lines]
            for label in CHECK.GROUND_IDS[case["task_id"]]:
                self.assertIn(label, labels, case["id"])
            self.assertIn("entity", labels)
            self.assertIn("as_of", labels)
            self.assertIn("records", labels)
            self.assertTrue(all(re.match(r"^[a-z][a-z0-9_]*$", label) for label in labels), case["id"])


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_every_answer_is_a_two_key_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                card = json.loads(render(case["input"]))
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertIsInstance(card["lines"], list)
                self.assertTrue(2 <= len(card["lines"]) <= 10)
                self.assertTrue(all(isinstance(line, str) and line.isascii() for line in card["lines"]))
                self.assertTrue(all(": " in line for line in card["lines"]))

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "cx-ai-eval-release-gate"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": "unknown-task", "lines": ["A: b"]}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["A: b"], "extra": 1}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["no separator", "also none"]}))

    def test_renderer_tolerates_bullets_titles_and_equals(self):
        for case in DEV:
            card = card_of(case)
            lines = list(card["lines"])
            lines[0] = "- " + lines[0] if not lines[0].startswith("- ") else lines[0]
            lines[1] = lines[1].replace(": ", "=", 1)
            lines = lines[:2] + ["Release brief heading", "task_id: bogus-copy"] + lines[2:]
            raw = json.dumps({"task_id": card["task_id"], "lines": lines})
            with self.subTest(case=case["id"]):
                self.assertEqual(render(raw), answer_of(case))

    def test_renderer_accepts_a_multiline_string(self):
        case = DEV[0]
        card = card_of(case)
        raw = json.dumps({"task_id": card["task_id"], "lines": "\n".join(card["lines"])})
        self.assertEqual(render(raw), answer_of(case))

    def test_renderer_rejects_every_broken_dev_card(self):
        for case in DEV:
            card = card_of(case)
            broken = copy.deepcopy(card)
            broken["lines"] = [line for line in broken["lines"] if not line.startswith("Entity:")]
            with self.subTest(case=case["id"]):
                with self.assertRaises(CardError):
                    render(json.dumps(broken))


class RuntimeCheckTest(unittest.TestCase):
    def test_expected_outputs_pass_and_are_grounded(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_bad_outputs_are_rejected(self):
        case = DEV[0]
        for bad in ("", "   ", "P90_BOGUS_abcd", "{}", "[]", '{"task_id": "cx-ai-eval-release-gate"}'):
            with self.subTest(bad=bad):
                self.assertTrue(check_runtime(case["input"], bad))

    def test_wrong_shape_is_rejected(self):
        case = DEV[0]
        candidates = [
            json.dumps({"task_id": case["task_id"], "lines": "entity: x"}),
            json.dumps({"task_id": case["task_id"], "lines": []}),
            json.dumps({"task_id": case["task_id"], "lines": ["entity: x"]}),
            json.dumps({"task_id": "unknown-task", "lines": lines_of(case)}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case), "extra": 1}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1] + ["no separator"]}),
        ]
        for candidate in candidates:
            with self.subTest(candidate=candidate[:40]):
                self.assertTrue(check_runtime(case["input"], candidate))

    def test_wrong_values_are_named_by_row(self):
        for case in ALL:
            candidate = replace_line(case, 3, lines_of(case)[3].split(": ", 1)[0] + ": 918273645")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertIn("lines[3]", fixes[0])
                self.assertNotIn("918273645", "\n".join(fixes))

    def test_foreign_entity_fails_grounding(self):
        for case in ALL:
            candidate = replace_line(case, 0, "entity: Foreign Holdings Group")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertIn("verbatim", fixes[0])

    def test_foreign_record_id_fails_grounding(self):
        for case in ALL:
            labels = [line.split(": ", 1)[0] for line in lines_of(case)]
            label = CHECK.GROUND_IDS[case["task_id"]][0]
            index = labels.index(label)
            candidate = replace_line(case, index, f"{label}: ZZ-9999-foreign")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertIn("verbatim", fixes[0])

    def test_another_cases_answer_is_rejected(self):
        for case in ALL:
            peers = [peer for peer in ALL if peer["task_id"] != case["task_id"]]
            peer = peers[0]
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], answer_of(peer)))
                self.assertTrue(check_grade(case, answer_of(peer)))

    def test_grade_rejects_a_sibling_case_of_the_same_task(self):
        for task in TASK_IDS:
            group = [case for case in ALL if case["task_id"] == task]
            for case in group:
                peer = next(other for other in group if other["id"] != case["id"])
                with self.subTest(case=case["id"], peer=peer["id"]):
                    self.assertTrue(check_grade(case, answer_of(peer)))

    def test_grade_rejects_wrong_and_missing_rows(self):
        for case in ALL:
            wrong = replace_line(case, 3, lines_of(case)[3].split(": ", 1)[0] + ": 918273645")
            short = json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, wrong))
                self.assertTrue(check_grade(case, short))


class GradeCheckTest(unittest.TestCase):
    def test_every_expected_output_grades(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_twenty_task_specific_graders(self):
        self.assertEqual(len(CHECK.GRADERS), 20)
        self.assertEqual(set(CHECK.GRADERS), set(TASK_IDS))
        self.assertEqual(len({CHECK.GRADERS[task].__name__ for task in TASK_IDS}), 20)

    def test_grade_requires_matching_task_id(self):
        case = DEV[0]
        other = next(item for item in HELDOUT if item["task_id"] != case["task_id"])
        self.assertTrue(check_grade(case, answer_of(other)))

    def test_grade_rejects_malformed_expected(self):
        case = copy.deepcopy(DEV[0])
        case["expected"] = {"task_id": case["task_id"]}
        self.assertTrue(check_grade(case, answer_of(DEV[0])))

    def test_grade_does_not_read_expected_at_runtime(self):
        for case in ALL:
            peer = next(peer for peer in ALL if peer["task_id"] != case["task_id"])
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], answer_of(peer)))


class CliTest(unittest.TestCase):
    def test_render_then_runtime_and_grade(self):
        case = HELDOUT[0]
        with tempfile.TemporaryDirectory() as raw_dir:
            folder = Path(raw_dir)
            card_file = folder / "card.json"
            out_file = folder / "out.json"
            case_file = folder / "case.json"
            card_file.write_text(case["input"], encoding="utf-8")
            case_file.write_text(json.dumps(case), encoding="utf-8")
            rendered = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_file)],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(rendered.stdout.strip(), answer_of(case))
            out_file.write_text(rendered.stdout, encoding="utf-8")
            for phase in ("runtime", "grade"):
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "check.py"), phase,
                     "--case", str(case_file), "--output", str(out_file)],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
