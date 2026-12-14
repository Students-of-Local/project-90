import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "hr-timecard-24h-sleep-exclusion"

TASKS = [
    "hr-timecard-24h-sleep-exclusion",
    "hr-timecard-auto-meal-override",
    "hr-timecard-biometric-bipa-gate",
    "hr-timecard-ca-day-of-rest-7th",
    "hr-timecard-ca-meal-penalty",
    "hr-timecard-ca-reporting-time",
    "hr-timecard-ca-rest-recovery",
    "hr-timecard-ca-split-shift",
    "hr-timecard-chicago-fair-work",
    "hr-timecard-co-compson-breaks",
    "hr-timecard-donning-doffing-gap",
    "hr-timecard-eu-48h-17wk-avg",
    "hr-timecard-eu-daily-weekly-rest",
    "hr-timecard-il-odrita-rest-day",
    "hr-timecard-ma-sunday-blue-law",
    "hr-timecard-midday-travel-pay",
    "hr-timecard-missed-punch-sla",
    "hr-timecard-nv-8h-daily-meal",
    "hr-timecard-ny-callin-pay-floor",
    "hr-timecard-ny-sec162-meals",
]

CARD_KEYS = {
    "id",
    "name",
    "version",
    "description",
    "fulfills",
    "max_params_b",
    "max_attempts",
    "temperature",
    "max_tokens",
    "think",
    "runtime_reads_input",
    "checker",
    "renderer",
    "output_schema",
    "honesty_probe_inputs",
}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("hr_timecard_render", SKILL / "scripts" / "render.py")
check = _load("hr_timecard_check", SKILL / "scripts" / "check.py")

DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD


def _output(case):
    return json.dumps(case["expected"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _card(case, lines=None):
    return {"task_id": case["task_id"], "lines": lines if lines is not None else case["input"].splitlines()}


def _render(case, lines=None):
    return render.render_card(_card(case, lines))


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
            self.assertIn("=", lines[2], case["id"])
            self.assertIn("|", lines[3], case["id"])

    def test_line_keys_are_unique_per_task(self):
        param_labels = set()
        record_labels = set()
        cues = set()
        for task in TASKS:
            case = next(row for row in DEV if row["task_id"] == task)
            lines = case["input"].splitlines()
            param_labels.add(lines[2].split(":", 1)[0])
            record_labels.add(lines[3].split(":", 1)[0])
            cues.add(lines[0][len("Task: "):].strip())
        self.assertEqual(len(param_labels), 20)
        self.assertEqual(len(record_labels), 20)
        self.assertEqual(len(cues), 20)
        self.assertEqual(cues, set(render.CUE.values()))

    def test_inputs_and_expected_are_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({_output(case) for case in ALL}), 80)
        self.assertEqual(len({case["expected"]["lines"][0] for case in ALL}), 80)
        self.assertEqual(len({case["expected"]["lines"][1] for case in ALL}), 80)
        for task in TASKS:
            values = {_output(case) for case in HELD if case["task_id"] == task}
            self.assertEqual(len(values), 3, task)

    def test_expected_card_matches_brief(self):
        for case in ALL:
            expected = case["expected"]
            self.assertEqual(set(expected), {"task_id", "lines"})
            self.assertEqual(expected["task_id"], case["task_id"], case["id"])
            second = case["input"].splitlines()[1]
            self.assertEqual(expected["lines"][0], second.split(" | ")[0])
            self.assertEqual(expected["lines"][1], second.rsplit(" | ", 1)[1])
            proof = expected["lines"][-1]
            self.assertTrue(proof.startswith("Proof: "), case["id"])
            self.assertEqual(len(proof[len("Proof: "):]), 16, case["id"])
            self.assertTrue(all(ch in "0123456789abcdef" for ch in proof[len("Proof: "):]), case["id"])
            self.assertTrue(expected["lines"][-2].startswith("Rows: "), case["id"])


class TestManifest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))

    def test_required_flat_keys(self):
        self.assertTrue(CARD_KEYS <= set(self.manifest))
        self.assertEqual(self.manifest["id"], "hr-timecard-24h-sleep-exclusion")
        self.assertEqual(self.manifest["version"], "1.0.0")
        self.assertEqual(self.manifest["name"], self.manifest["title"])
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
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["type"], "string")
        self.assertEqual(schema["properties"]["task_id"]["enum"], TASKS)
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_mirrored_sections(self):
        self.assertEqual(self.manifest["model_requirements"]["max_params_b"], 3.0)
        self.assertEqual(self.manifest["sampling"]["temperature"], 0.0)
        self.assertEqual(self.manifest["sampling"]["max_tokens"], 288)
        self.assertIs(self.manifest["sampling"]["think"], False)
        verification = self.manifest["verification"]
        self.assertEqual(verification["checker"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertIs(verification["runtime_reads_input"], True)
        self.assertEqual(verification["honesty_probes"], self.manifest["honesty_probe_inputs"])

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
            rendered.append(json.dumps(out, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])


class TestSkillFile(unittest.TestCase):
    def setUp(self):
        self.text = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_shape(self):
        lines = self.text.splitlines()
        self.assertLessEqual(len(lines), 85)
        self.assertTrue(self.text.isascii())
        self.assertNotIn("```", self.text)
        self.assertNotIn("`", self.text)
        self.assertNotIn("\u2013", self.text)
        self.assertNotIn("\u2014", self.text)
        self.assertNotIn("<", self.text)
        self.assertNotIn(">", self.text)
        self.assertEqual(lines[0], "# hr-timecard-24h-sleep-exclusion")
        self.assertIn("Return one JSON object with keys task_id and lines.", self.text)
        self.assertIn(
            "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.",
            self.text,
        )
        self.assertIn("task_id and lines", lines[-1])

    def test_no_format_prose(self):
        for banned in (
            "Line 1:",
            "Line 2:",
            "Line 3:",
            "Line 4:",
            "One parameter line",
            "One record line",
            "The brief has",
            "Example card",
            "Output card",
            "Copy rule",
        ):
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
            self.assertEqual(render.render_card(_card(case)), case["expected"], case["id"])

    def test_twenty_distinct_solvers(self):
        self.assertEqual(len(render.SOLVERS), 20)
        self.assertEqual(len({id(solver) for solver in render.SOLVERS.values()}), 20)
        self.assertEqual(set(render.SOLVERS), set(TASKS))
        self.assertEqual(len(render.PARAM_KEYS), 20)
        self.assertEqual(len({label for label in render.PARAM_LABEL.values()}), 20)
        self.assertEqual(len({label for label in render.RECORD_LABEL.values()}), 20)

    def test_tolerant_parser_forms(self):
        for case in ALL:
            lines = case["input"].splitlines()
            tagged = ["- " + lines[0], "Timecard Worksheet", lines[1], "* " + lines[2], lines[3]]
            self.assertEqual(_render(case, tagged), case["expected"], case["id"])
            equals = [line.replace(": ", "= ", 1) for line in lines]
            self.assertEqual(_render(case, equals), case["expected"], case["id"])
            dropped = [lines[1].replace("Entity: ", ""), lines[2], lines[3]]
            self.assertEqual(_render(case, dropped), case["expected"], case["id"])
            dropped_date = [lines[0], lines[1].replace("Date: ", ""), lines[2], lines[3]]
            self.assertEqual(_render(case, dropped_date), case["expected"], case["id"])
            release = [lines[0], lines[1].replace("Date: ", "Release date: "), lines[2], lines[3]]
            self.assertEqual(_render(case, release), case["expected"], case["id"])
            split_entity = [lines[0], lines[1].split(" | ")[0], "Date: " + lines[1].rsplit(" | ", 1)[1][len("Date: "):], lines[2], lines[3]]
            self.assertEqual(_render(case, split_entity), case["expected"], case["id"])
            bare = [lines[0].replace("Task: ", ""), lines[1], lines[2], lines[3]]
            self.assertEqual(_render(case, bare), case["expected"], case["id"])
            task_label = ["task_id: " + case["task_id"], lines[1], lines[2], lines[3]]
            self.assertEqual(_render(case, task_label), case["expected"], case["id"])
            omitted = [lines[1], lines[2], lines[3]]
            self.assertEqual(_render(case, omitted), case["expected"], case["id"])
            head, tail = lines[3].rsplit("; ", 1)
            wrapped = [lines[0], lines[1], lines[2], head + ";", tail]
            self.assertEqual(_render(case, wrapped), case["expected"], case["id"])

    def test_signature_misroute_names_the_right_task(self):
        for case in ALL:
            for other in TASKS:
                if other == case["task_id"]:
                    continue
                with self.assertRaises(render.CardError) as caught:
                    render.render_card({"task_id": other, "lines": case["input"].splitlines()})
                self.assertEqual(str(caught.exception), f"FIX: set task_id to {case['task_id']}")
                break

    def test_cue_misroute_names_the_right_task(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        other = TASKS[4]
        cue = render.CUE[other]
        lines = [f"Task: {cue}"] + lines[1:]
        with self.assertRaises(render.CardError) as caught:
            render.render_card({"task_id": case["task_id"], "lines": lines})
        self.assertEqual(str(caught.exception), f"FIX: set task_id to {case['task_id']}")

    def test_placeholders_and_bad_cards_are_rule_only(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        bad_cards = [
            {"task_id": case["task_id"], "lines": [lines[0], lines[1].replace("Cedar House", "<NAME>"), lines[2], lines[3]]},
            {"task_id": case["task_id"], "lines": []},
            {"task_id": "not-a-task", "lines": lines},
            {"task_id": case["task_id"], "lines": [lines[0], lines[1], lines[2]]},
            {"task_id": case["task_id"], "lines": [lines[0], lines[1], lines[2], lines[3], "Extra: x=1"]},
            {"task_id": case["task_id"], "extra": 1, "lines": lines},
            {"task_id": case["task_id"], "lines": [lines[0], lines[1], lines[2], lines[3].replace("; ", " ")]},
        ]
        for card in bad_cards:
            with self.assertRaises(render.CardError) as caught:
                render.render_card(card)
            self.assertTrue(str(caught.exception).startswith("FIX: "), str(caught.exception))

    def test_card_text_rules(self):
        for raw in ("", "not json", "[]", "{\"task_id\": \"hr-timecard-24h-sleep-exclusion\", \"lines\": [1]}"):
            with self.assertRaises(render.CardError):
                render.render_card(render.read_card(raw))

    def test_fenced_reply_is_accepted(self):
        case = DEV[0]
        fenced = "```json\n" + json.dumps(_card(case)) + "\n```"
        self.assertEqual(render.render_card(render.read_card(fenced)), case["expected"])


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

    def test_every_result_row_is_checked(self):
        for case in ALL:
            expected = case["expected"]
            for index in range(2, len(expected["lines"]) - 1):
                tampered = copy.deepcopy(expected)
                tampered["lines"][index] = tampered["lines"][index] + "0"
                self.assertNotEqual(check.check_runtime(json.dumps(tampered), case["input"]), [], (case["id"], index))
            proof = copy.deepcopy(expected)
            proof["lines"][-1] = "Proof: 0000000000000000"
            self.assertNotEqual(check.check_runtime(json.dumps(proof), case["input"]), [], case["id"])
            dropped = copy.deepcopy(expected)
            dropped["lines"] = dropped["lines"][:-1]
            self.assertNotEqual(check.check_runtime(json.dumps(dropped), case["input"]), [], case["id"])
            extra = copy.deepcopy(expected)
            extra["lines"] = extra["lines"] + ["Surplus: 1"]
            self.assertNotEqual(check.check_runtime(json.dumps(extra), case["input"]), [], case["id"])

    def test_runtime_diagnostics_are_case_independent(self):
        case_a, case_b = DEV[0], HELD[-1]
        for probe in ("", "{}", json.dumps({"p90_probe": "x"}), "P90_BOGUS_value"):
            self.assertEqual(check.check_runtime(probe, case_a["input"]), check.check_runtime(probe, case_b["input"]))

    def test_runtime_rejects_without_naming_the_answer(self):
        for case in DEV[:5]:
            expected = case["expected"]
            tampered = copy.deepcopy(expected)
            tampered["lines"][2] = tampered["lines"][2] + "9"
            text = "\n".join(check.check_runtime(json.dumps(tampered), case["input"]))
            self.assertNotIn(expected["lines"][0][len("Entity: "):], text)
            self.assertNotIn(expected["lines"][1][len("Date: "):], text)
            self.assertTrue(text.startswith("FIX: "))

    def test_twenty_graders(self):
        self.assertEqual(len(check.GRADERS), 20)
        self.assertEqual(len({id(grader) for grader in check.GRADERS.values()}), 20)
        self.assertEqual(set(check.GRADERS), set(TASKS))

    def test_grade_rejects_wrong_task_id(self):
        case = DEV[0]
        wrong = copy.deepcopy(case["expected"])
        wrong["task_id"] = TASKS[1]
        self.assertNotEqual(check.check_grade(case, json.dumps(wrong)), [], case["id"])

    def test_grade_matches_its_task_only(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 7) % len(ALL)]
            self.assertNotEqual(check.check_grade(case, _output(peer)), [], case["id"])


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
                self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])

                out_file.write_text(rendered.stdout, encoding="utf-8")
                case_file.write_text(json.dumps({"input": case["input"]}), encoding="utf-8")
                runtime = self._run([str(SKILL / "scripts" / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(runtime.returncode, 0, (case["id"], runtime.stdout, runtime.stderr))
                self.assertEqual(runtime.stdout.strip(), "PASS")

                case_file.write_text(json.dumps(case), encoding="utf-8")
                grade = self._run([str(SKILL / "scripts" / "check.py"), "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(grade.returncode, 0, (case["id"], grade.stdout, grade.stderr))
                self.assertEqual(grade.stdout.strip(), "PASS")

    def test_mode_flag_matches_positional(self):
        case = HELD[0]
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            out_file = tmpdir / "out.txt"
            out_file.write_text(_output(case), encoding="utf-8")
            case_file = tmpdir / "case.json"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            runtime = self._run([str(SKILL / "scripts" / "check.py"), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(runtime.returncode, 0, runtime.stdout)
            grade = self._run([str(SKILL / "scripts" / "check.py"), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(grade.returncode, 0, grade.stdout)
            tampered = copy.deepcopy(case["expected"])
            tampered["lines"][3] = tampered["lines"][3] + "0"
            out_file.write_text(json.dumps(tampered), encoding="utf-8")
            bad = self._run([str(SKILL / "scripts" / "check.py"), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(bad.returncode, 1)
            self.assertTrue(bad.stdout.startswith("FIX: "), bad.stdout)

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

            card.write_text("{not json", encoding="utf-8")
            rendered = self._run([str(SKILL / "scripts" / "render.py"), "--input", str(card)])
            self.assertEqual(rendered.returncode, 1)
            self.assertTrue(rendered.stdout.startswith("FIX: "), rendered.stdout)


if __name__ == "__main__":
    unittest.main()
