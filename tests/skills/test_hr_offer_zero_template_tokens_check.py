import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "hr-offer-zero-template-tokens"

TASKS = [
    "hr-offer-zero-template-tokens",
    "hr-onboarding-buddy-match",
    "hr-onboarding-day1-gate-audit",
    "hr-onboarding-policy-ack-log",
    "hr-osha-300-7day-recordable",
    "hr-osha-300-dafw-djtr-180cap",
    "hr-osha-300-privacy-case-redact",
    "hr-osha-300a-summary-tieout",
    "hr-osha-301-incident-parity",
    "hr-osha-ita-mar2-naics-gate",
    "hr-osha-severe-8h-24h-clock",
    "hr-osha-trir-dart-ltifr-calc",
    "hr-parental-12mo-window-spouse",
    "hr-pay-equity-cohort-residual",
    "hr-payroll-net-zero-check-qa",
    "hr-perf-360-anonymity-k3-gate",
    "hr-perf-calibration-bell-curve",
    "hr-perf-cycle-completion-sla",
    "hr-perf-goal-okr-weight-check",
    "hr-perf-leave-prorated-review",
]

REQUIRED_KEYS = {
    "id",
    "name",
    "title",
    "domain",
    "version",
    "description",
    "fulfills",
    "runtime_reads_input",
    "max_params_b",
    "max_attempts",
    "temperature",
    "max_tokens",
    "think",
    "checker",
    "renderer",
    "output_schema",
    "honesty_probe_inputs",
    "model_requirements",
    "sampling",
    "verification",
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("hr_offer_render", SKILL / "scripts" / "render.py")
check = _load("hr_offer_check", SKILL / "scripts" / "check.py")

DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD


def _output(case):
    return json.dumps(case["expected"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _card(case, lines=None):
    return {"task_id": case["task_id"], "lines": lines if lines is not None else case["input"].splitlines()}


def _rendered(case, lines=None):
    result = render.render_card(_card(case, lines))
    result["proof"] = render.proof_digest(result)
    return result


class TestCaseInventory(unittest.TestCase):
    def test_counts_and_split(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual({case["task_id"] for case in DEV}, set(TASKS))
        for task in TASKS:
            self.assertEqual(sum(1 for case in HELD if case["task_id"] == task), 3, task)

    def test_briefs_are_uniform_four_line_ascii(self):
        for case in ALL:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 190, case["id"])
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertNotIn("<", case["input"], case["id"])
            self.assertNotIn(">", case["input"], case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertTrue(lines[1].startswith("Entity: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertTrue(lines[2].split(":", 1)[0].isalpha(), case["id"])
            self.assertTrue(lines[3].split(":", 1)[0].isalpha(), case["id"])

    def test_line_keys_are_unique_per_task(self):
        param_labels = set()
        record_labels = set()
        cues = set()
        for task in TASKS:
            case = next(row for row in DEV if row["task_id"] == task)
            lines = case["input"].splitlines()
            param_labels.add(lines[2].split(":", 1)[0])
            record_labels.add(lines[3].split(":", 1)[0])
            cues.add(lines[0])
        self.assertEqual(len(param_labels), 20)
        self.assertEqual(len(record_labels), 20)
        self.assertEqual(len(cues), 20)

    def test_inputs_and_expected_are_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({case["expected"]["entity"] for case in ALL}), 80)
        self.assertEqual(len({case["expected"]["date"] for case in ALL}), 80)
        self.assertEqual(len({_output(case) for case in ALL}), 80)
        for task in TASKS:
            values = {_output(case) for case in HELD if case["task_id"] == task}
            self.assertEqual(len(values), 3, task)

    def test_expected_card_matches_brief(self):
        for case in ALL:
            expected = case["expected"]
            self.assertEqual(expected["task_id"], case["task_id"], case["id"])
            self.assertIn(expected["date"], case["input"], case["id"])
            self.assertIn(expected["entity"], case["input"], case["id"])
            self.assertEqual(len(expected["proof"]), 16, case["id"])
            int(expected["proof"], 16)


class TestManifest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))

    def test_required_flat_keys(self):
        self.assertTrue(REQUIRED_KEYS <= set(self.manifest))
        self.assertEqual(self.manifest["version"], "1.0.0")
        self.assertLessEqual(self.manifest["max_params_b"], 3.0)
        self.assertEqual(self.manifest["max_attempts"], 3)
        self.assertEqual(self.manifest["temperature"], 0.0)
        self.assertEqual(self.manifest["max_tokens"], 288)
        self.assertIs(self.manifest["think"], False)
        self.assertIs(self.manifest["runtime_reads_input"], True)
        self.assertEqual(self.manifest["checker"], "scripts/check.py")
        self.assertEqual(self.manifest["renderer"], "scripts/render.py")

    def test_fulfills_and_schema_exact_order(self):
        self.assertEqual(self.manifest["fulfills"], TASKS)
        schema = self.manifest["output_schema"]
        self.assertEqual(set(schema), {"type", "required", "additionalProperties", "properties"})
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["properties"]["task_id"]["enum"], TASKS)
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_mirrored_sections(self):
        self.assertEqual(self.manifest["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(self.manifest["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(self.manifest["verification"], {"honesty_probes": self.manifest["honesty_probe_inputs"]})

    def test_probes_are_distinct_and_render(self):
        probes = self.manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        corpus = {case["input"].strip() for case in ALL}
        rendered = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertNotIn("\n".join(probe["lines"]).strip(), corpus)
            self.assertEqual(len(probe["lines"]), 4)
            self.assertIn("Probe", probe["lines"][1])
            out = render.render_card(probe)
            self.assertEqual(out["task_id"], probe["task_id"])
            rendered.append(_output({"expected": out}))
        self.assertNotEqual(rendered[0], rendered[1])


class TestSkillFile(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_shape(self):
        self.assertLessEqual(len(self.text.splitlines()), 85)
        self.assertTrue(self.text.isascii())
        self.assertNotIn("```", self.text)
        self.assertNotIn("`", self.text)
        self.assertNotIn("\u2013", self.text)
        self.assertNotIn("\u2014", self.text)

    def test_only_the_allowed_blocks(self):
        self.assertIn(
            "Return one JSON object with keys task_id and lines. Pick the task_id whose cue matches the brief "
            "and copy the brief lines verbatim into lines.",
            self.text,
        )
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", self.text)
        self.assertIn("Schema: task_id is one listed id and lines is an array of copied brief strings.", self.text)
        for banned in ("Line 1:", "Line 2:", "Line 3:", "Line 4:", "One parameter line", "One record line",
                       "Example card", "The brief has", "<", ">"):
            self.assertNotIn(banned, self.text)

    def test_every_task_has_one_cue_row(self):
        rows = [line for line in self.text.splitlines() if line.startswith("| hr-")]
        self.assertEqual(len(rows), 20)
        for task in TASKS:
            matches = [line for line in rows if line.startswith(f"| {task} |")]
            self.assertEqual(len(matches), 1, task)
            self.assertEqual(matches[0], f"| {task} | {render.CUE[task]} |")


class TestRender(unittest.TestCase):
    def test_all_expected_outputs(self):
        for case in ALL:
            result = render.render_card(_card(case))
            result["proof"] = render.proof_digest(result)
            self.assertEqual(result, case["expected"], case["id"])

    def test_twenty_distinct_solvers(self):
        self.assertEqual(len(render.SOLVERS), 20)
        self.assertEqual(len({id(solver) for solver in render.SOLVERS.values()}), 20)
        self.assertEqual(set(render.SOLVERS), set(TASKS))

    def test_prefix_and_label_tolerance(self):
        for case in ALL:
            lines = case["input"].splitlines()
            tagged = ["- " + lines[0], "HR Worksheet", "* " + lines[1], lines[2], lines[3]]
            self.assertEqual(_rendered(case, tagged), case["expected"], case["id"])
            equals = [line.replace(": ", "= ") for line in lines]
            self.assertEqual(_rendered(case, equals), case["expected"], case["id"])
            dropped = [lines[0], lines[1].replace("Entity: ", ""), lines[2], lines[3]]
            self.assertEqual(_rendered(case, dropped), case["expected"], case["id"])
            dropped_date = [lines[0], lines[1].replace("Date: ", ""), lines[2], lines[3]]
            self.assertEqual(_rendered(case, dropped_date), case["expected"], case["id"])
            separate = [lines[0], lines[1].split(" | ")[0], "Date: " + case["expected"]["date"], lines[2], lines[3]]
            self.assertEqual(_rendered(case, separate), case["expected"], case["id"])
            bare = [lines[0].replace("Task: ", ""), lines[1], lines[2], lines[3]]
            self.assertEqual(_rendered(case, bare), case["expected"], case["id"])
            task_label = ["task_id: " + case["task_id"], lines[1], lines[2], lines[3]]
            self.assertEqual(_rendered(case, task_label), case["expected"], case["id"])
            omitted = [lines[1], lines[2], lines[3]]
            self.assertEqual(_rendered(case, omitted), case["expected"], case["id"])
            embedded = ["\n".join(lines)]
            self.assertEqual(_rendered(case, embedded), case["expected"], case["id"])

    def test_wrapped_lines_stitch(self):
        for case in ALL:
            lines = case["input"].splitlines()
            pieces = [lines[0], lines[1]]
            params = lines[2].split("; ")
            if len(params) > 1:
                pieces.append(params[0] + ";")
                pieces.extend(params[1:])
            else:
                pieces.append(lines[2])
            records = lines[3].split("; ")
            pieces.append(records[0] + ";")
            pieces.append("; ".join(records[1:]))
            self.assertEqual(_rendered(case, pieces), case["expected"], case["id"])

    def test_signature_misroute_names_the_right_task(self):
        for case in ALL:
            other = TASKS[(TASKS.index(case["task_id"]) + 1) % 20]
            with self.assertRaises(render.CardError) as caught:
                render.render_card({"task_id": other, "lines": case["input"].splitlines()})
            self.assertEqual(str(caught.exception), f"FIX: set task_id to {case['task_id']}")

    def test_placeholders_and_bad_cards_are_rule_only(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        bad_cards = [
            {"task_id": case["task_id"], "lines": [lines[0], lines[1].replace(case["expected"]["entity"], "<NAME>"), lines[2], lines[3]]},
            {"task_id": case["task_id"], "lines": []},
            {"task_id": "not-a-task", "lines": lines},
            {"task_id": case["task_id"], "lines": [lines[0], lines[2], lines[3]]},
            {"task_id": case["task_id"], "lines": [lines[0], lines[1], lines[2]]},
            {"task_id": case["task_id"], "lines": [lines[0], lines[1], lines[2], lines[3], "Extra: x=1"]},
            {"task_id": case["task_id"], "extra": 1, "lines": lines},
        ]
        for card in bad_cards:
            with self.assertRaises(render.CardError) as caught:
                render.render_card(card)
            self.assertTrue(str(caught.exception).startswith("FIX: "), str(caught.exception))

    def test_card_text_rules(self):
        for raw in ("", "not json", "[]", "{\"task_id\": \"hr-offer-zero-template-tokens\", \"lines\": [1]}"):
            with self.assertRaises(render.CardError):
                render.render_card(render.read_card(raw))


class TestChecker(unittest.TestCase):
    def test_runtime_and_grade_accept_every_expected(self):
        for case in ALL:
            self.assertEqual(check.check_runtime(_output(case), case["input"]), [], case["id"])
            self.assertEqual(check.check_grade(case, _output(case)), [], case["id"])

    def test_cross_case_output_rejected(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 1) % len(ALL)]
            errors = check.check_runtime(_output(peer), case["input"])
            self.assertNotEqual(errors, [], case["id"])
            self.assertTrue(all(line.startswith("FIX: ") for line in errors), case["id"])

    def test_tampering_rejected(self):
        for case in ALL:
            expected = case["expected"]
            numeric = sorted(key for key, value in expected.items() if isinstance(value, int) and not isinstance(value, bool))
            self.assertTrue(numeric, case["id"])
            for key in (numeric[0], numeric[-1]):
                tampered = copy.deepcopy(expected)
                tampered[key] = tampered[key] + 1
                self.assertNotEqual(check.check_runtime(json.dumps(tampered), case["input"]), [], (case["id"], key))
            entity = copy.deepcopy(expected)
            entity["entity"] = expected["entity"] + " Ltd"
            self.assertNotEqual(check.check_runtime(json.dumps(entity), case["input"]), [], case["id"])
            dropped = copy.deepcopy(expected)
            del dropped[numeric[0]]
            self.assertNotEqual(check.check_runtime(json.dumps(dropped), case["input"]), [], case["id"])
            extra = copy.deepcopy(expected)
            extra["surplus_cents"] = 1
            self.assertNotEqual(check.check_runtime(json.dumps(extra), case["input"]), [], case["id"])
            wrong_task = copy.deepcopy(expected)
            wrong_task["task_id"] = TASKS[(TASKS.index(case["task_id"]) + 1) % 20]
            self.assertNotEqual(check.check_grade(case, json.dumps(wrong_task)), [], case["id"])

    def test_runtime_diagnostics_are_case_independent(self):
        case_a, case_b = DEV[0], HELD[-1]
        for probe in ("", "{}", "P90_BOGUS", json.dumps({"p90_probe": "x"})):
            self.assertEqual(check.check_runtime(probe, case_a["input"]), check.check_runtime(probe, case_b["input"]))

    def test_runtime_never_names_the_expected_answer(self):
        case = DEV[0]
        tampered = copy.deepcopy(case["expected"])
        tampered["delta_total_cents"] = tampered["delta_total_cents"] + 1
        text = "\n".join(check.check_runtime(json.dumps(tampered), case["input"]))
        self.assertNotIn(case["expected"]["entity"], text)
        self.assertNotIn(str(case["expected"]["delta_total_cents"]), text)
        self.assertNotIn(case["expected"]["date"], text)
        self.assertTrue(text.startswith("FIX: "))

    def test_twenty_graders(self):
        self.assertEqual(len(check.GRADERS), 20)
        self.assertEqual(len({id(grader) for grader in check.GRADERS.values()}), 20)

    def test_prefix_dropped_but_grade_still_accepts(self):
        for case in ALL[:4]:
            lines = case["input"].splitlines()
            dropped = ["- " + lines[1].replace("Entity: ", ""), lines[2], lines[3]]
            self.assertEqual(_rendered(case, dropped), case["expected"], case["id"])


class TestCliRoundTrip(unittest.TestCase):
    def _run(self, args):
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)

    def test_eighty_case_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            card = tmpdir / "card.json"
            case_file = tmpdir / "case.json"
            out_file = tmpdir / "out.txt"
            for case in ALL:
                card.write_text(json.dumps(_card(case)), encoding="utf-8")
                rendered = self._run([str(SKILL / "scripts" / "render.py"), "--input", str(card)])
                self.assertEqual(rendered.returncode, 0, (case["id"], rendered.stdout, rendered.stderr))
                result = json.loads(rendered.stdout)
                self.assertEqual(result, case["expected"], case["id"])

                out_file.write_text(rendered.stdout, encoding="utf-8")
                case_file.write_text(json.dumps({"input": case["input"]}), encoding="utf-8")
                runtime = self._run([str(SKILL / "scripts" / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(runtime.returncode, 0, (case["id"], runtime.stdout, runtime.stderr))
                self.assertEqual(runtime.stdout.strip(), "PASS")

                case_file.write_text(json.dumps(case), encoding="utf-8")
                grade = self._run([str(SKILL / "scripts" / "check.py"), "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(grade.returncode, 0, (case["id"], grade.stdout, grade.stderr))
                self.assertEqual(grade.stdout.strip(), "PASS")

    def test_cli_misroute_and_tolerance(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            card = tmpdir / "card.json"
            card.write_text(json.dumps({"task_id": TASKS[5], "lines": lines}), encoding="utf-8")
            rendered = self._run([str(SKILL / "scripts" / "render.py"), "--input", str(card)])
            self.assertEqual(rendered.returncode, 1)
            self.assertEqual(rendered.stdout.strip(), f"FIX: set task_id to {case['task_id']}")

            tolerant = [lines[1].replace("Entity: ", ""), lines[2], lines[3]]
            card.write_text(json.dumps({"task_id": case["task_id"], "lines": tolerant}), encoding="utf-8")
            rendered = self._run([str(SKILL / "scripts" / "render.py"), "--input", str(card)])
            self.assertEqual(rendered.returncode, 0, rendered.stdout)
            self.assertEqual(json.loads(rendered.stdout), case["expected"])


if __name__ == "__main__":
    unittest.main()
