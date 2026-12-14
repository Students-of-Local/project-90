import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "barbell-plate-loading"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("bpl_render", SKILL / "scripts" / "render.py")
check = _load("bpl_check", SKILL / "scripts" / "check.py")

MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD
TASKS = list(render.TASK_IDS)


def _card(case):
    return {"task_id": case["task_id"], "lines": [line for line in case["input"].splitlines() if line.strip()]}


def _render(case):
    return render.render(json.dumps(_card(case), ensure_ascii=False))


def _case(task_id, split=DEV):
    return next(case for case in split if case["task_id"] == task_id)


class ManifestTests(unittest.TestCase):
    def test_fulfills_exact_twenty_task_ids(self):
        self.assertEqual(list(MANIFEST["fulfills"]), TASKS)
        self.assertEqual(len(MANIFEST["fulfills"]), 20)

    def test_two_key_card_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(list(schema["properties"]["task_id"]["enum"]), TASKS)

    def test_budgets_and_runtime_flags(self):
        self.assertLessEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertFalse(MANIFEST["think"])
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")

    def test_mirror_blocks_match_top_level(self):
        self.assertEqual(MANIFEST["model_requirements"]["max_params_b"], MANIFEST["max_params_b"])
        self.assertEqual(MANIFEST["sampling"]["temperature"], MANIFEST["temperature"])
        self.assertEqual(MANIFEST["sampling"]["max_tokens"], MANIFEST["max_tokens"])
        self.assertEqual(MANIFEST["sampling"]["think"], MANIFEST["think"])
        self.assertEqual(MANIFEST["verification"]["script"], MANIFEST["checker"])
        self.assertEqual(MANIFEST["verification"]["renderer"], MANIFEST["renderer"])
        self.assertEqual(MANIFEST["verification"]["max_attempts"], MANIFEST["max_attempts"])
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])

    def test_skill_md_is_plain_and_short(self):
        self.assertLessEqual(len(SKILL_TEXT.splitlines()), 95)
        self.assertNotIn("```", SKILL_TEXT)
        self.assertNotIn("\u2014", SKILL_TEXT)
        self.assertNotIn("\u2013", SKILL_TEXT)
        self.assertNotIn("unlock", SKILL_TEXT.lower())
        self.assertEqual(SKILL_TEXT, SKILL_TEXT.encode("ascii", "ignore").decode("ascii"))
        self.assertIn("NEVER copy keywords from this table into lines[]; copy ONLY the brief's data lines verbatim.", SKILL_TEXT)
        self.assertNotIn("LABEL:", SKILL_TEXT)
        self.assertEqual(sum(1 for line in SKILL_TEXT.splitlines() if line.startswith("| ") and " | " in line and "task_id" not in line), 20)

    def test_honesty_probes_are_distinct_valid_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        outputs = [render.render(json.dumps(probe)) for probe in probes]
        self.assertNotEqual(outputs[0], outputs[1])
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASKS)
        eval_inputs = {case["input"] for case in ALL}
        for probe in probes:
            self.assertNotIn("\n".join(probe["lines"]), eval_inputs)
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)


class EvalTests(unittest.TestCase):
    def test_split_sizes_and_task_coverage(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual({case["task_id"] for case in DEV}, set(TASKS))
        self.assertEqual({case["task_id"] for case in HELD}, set(TASKS))
        for task_id in TASKS:
            self.assertEqual(sum(1 for case in HELD if case["task_id"] == task_id), 3)

    def test_cards_are_short_and_plain(self):
        for case in ALL:
            lines = [line for line in case["input"].splitlines() if line.strip()]
            self.assertGreaterEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(lines), 6, case["id"])
            self.assertLess(len(case["input"].split()), 220, case["id"])
            self.assertEqual(case["input"], case["input"].encode("ascii", "ignore").decode("ascii"), case["id"])
            self.assertNotIn("\t", case["input"])

    def test_inputs_and_expected_outputs_are_distinct(self):
        inputs = {case["input"] for case in ALL}
        expected = {json.dumps(case["expected"], sort_keys=True) for case in ALL}
        self.assertEqual(len(inputs), 80)
        self.assertEqual(len(expected), 80)

    def test_entities_and_dates_are_disjoint(self):
        entities = set()
        dates = set()
        for case in ALL:
            brief = check.parse_brief(case["input"])
            self.assertIsNotNone(brief, case["id"])
            self.assertNotIn(brief.entity, entities, case["id"])
            self.assertNotIn(brief.as_of.isoformat(), dates, case["id"])
            entities.add(brief.entity)
            dates.add(brief.as_of.isoformat())

    def test_every_expected_passes_runtime_and_grade(self):
        for case in ALL:
            expected_text = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(check.check_runtime(case["input"], expected_text), [], case["id"])
            self.assertEqual(check.check_grade(case, expected_text), [], case["id"])

    def test_renderer_reproduces_every_expected(self):
        for case in ALL:
            self.assertEqual(json.loads(_render(case)), case["expected"], case["id"])


class TolerantParserTests(unittest.TestCase):
    def test_bullets_titles_and_task_lines_are_ignored(self):
        case = _case("barbell-plate-loading")
        lines = [line for line in case["input"].splitlines() if line.strip()]
        noisy = ["Plate loading brief", "task_id: " + case["task_id"], "PARAM lines follow"]
        noisy += ["- " + line if index % 2 else "* " + line for index, line in enumerate(lines)]
        card = {"task_id": case["task_id"], "lines": noisy}
        self.assertEqual(json.loads(render.render(json.dumps(card))), case["expected"])

    def test_equals_signs_are_accepted_for_fields(self):
        case = _case("homebrew-abv-ibu-calc")
        lines = []
        for line in case["input"].splitlines():
            if line.startswith("PARAM: ") or line.startswith("RECORD: "):
                prefix, body = line.split(": ", 1)
                body = body.replace("=", ":")
                line = prefix + ": " + body
            lines.append(line)
        card = {"task_id": case["task_id"], "lines": lines}
        self.assertEqual(json.loads(render.render(json.dumps(card))), case["expected"])

    def test_entity_header_accepts_equals(self):
        case = _case("photo-exposure-ev-table")
        lines = [line.replace("Entity: ", "Entity=", 1).replace(" | As of: ", " | As of=", 1) for line in case["input"].splitlines()]
        card = {"task_id": case["task_id"], "lines": lines}
        self.assertEqual(json.loads(render.render(json.dumps(card))), case["expected"])

    def test_heading_without_separator_is_ignored(self):
        case = _case("league-standings-calc")
        lines = ["Standings brief"] + [line for line in case["input"].splitlines() if line.strip()]
        card = {"task_id": case["task_id"], "lines": lines}
        self.assertEqual(json.loads(render.render(json.dumps(card))), case["expected"])


class MisrouteTests(unittest.TestCase):
    def test_wrong_task_id_gets_exact_fix_and_recovers(self):
        source = _case("bpm-delay-ms-table")
        wrong = {"task_id": "barbell-plate-loading", "lines": source["input"].splitlines()}
        with self.assertRaises(render.SkillError) as caught:
            render.render(json.dumps(wrong))
        self.assertEqual(str(caught.exception), "copied lines match bpm-delay-ms-table keys, set task_id to bpm-delay-ms-table")
        fixed = dict(wrong, task_id="bpm-delay-ms-table")
        self.assertEqual(json.loads(render.render(json.dumps(fixed))), source["expected"])

    def test_misroute_cli_prints_rule_only_fix(self):
        source = _case("photo-exposure-ev-table")
        card = {"task_id": "coffee-brew-ratio-calc", "lines": source["input"].splitlines()}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.json"
            path.write_text(json.dumps(card), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(proc.stdout.startswith("FIX: copied lines match "))
        self.assertIn("set task_id to photo-exposure-ev-table", proc.stdout)
        self.assertNotIn(source["input"].splitlines()[2], proc.stdout)


class NegativeRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.case = _case("chord-chart-transpose")
        self.expected = json.loads(_render(self.case))

    def _check(self, obj):
        return check.check_runtime(self.case["input"], json.dumps(obj, ensure_ascii=False))

    def test_wrong_entity_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["entity"] = "Quiet Harbor"
        self.assertIn(check.FIX_ENTITY, self._check(obj))

    def test_wrong_date_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["as_of"] = "2031-12-31"
        self.assertIn(check.FIX_DATE, self._check(obj))

    def test_wrong_record_count_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["totals"]["records"] = 2
        self.assertIn(check.FIX_COUNT, self._check(obj))

    def test_missing_row_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["chords"] = obj["chords"][:-1]
        obj["proof"]["identifiers"] = [row["chord"] for row in obj["chords"]]
        self.assertIn(check.FIX_ROWS, self._check(obj))

    def test_tampered_row_identifier_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["chords"][0]["chord"] = "Zz9"
        obj["proof"]["identifiers"][0] = "Zz9"
        self.assertIn(check.FIX_ROWS, self._check(obj))

    def test_tampered_parameter_echo_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["proof"]["echo"]["from_key"] = "Z"
        self.assertIn(check.FIX_ECHO, self._check(obj))

    def test_wrong_arithmetic_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["totals"]["semitones"] = (obj["totals"]["semitones"] + 1) % 12
        self.assertIn(check.FIX_SUM, self._check(obj))

    def test_extra_key_is_rejected(self):
        obj = copy.deepcopy(self.expected)
        obj["note"] = "extra"
        self.assertIn(check.FIX_OBJECT, self._check(obj))

    def test_cross_case_expected_is_rejected(self):
        peer = _case("chord-chart-transpose", HELD)
        self.assertNotEqual(check.check_runtime(self.case["input"], json.dumps(peer["expected"], ensure_ascii=False)), [])

    def test_cross_task_expected_is_rejected(self):
        peer = _case("barbell-plate-loading")
        self.assertNotEqual(check.check_runtime(self.case["input"], json.dumps(peer["expected"], ensure_ascii=False)), [])

    def test_grade_rejects_mutated_expected(self):
        obj = copy.deepcopy(self.expected)
        obj["totals"]["semitones"] = (obj["totals"]["semitones"] + 1) % 12
        case = {"task_id": self.case["task_id"], "input": self.case["input"], "expected": self.expected}
        self.assertIn(check.FIX_EXPECTED, check.check_grade(case, json.dumps(obj)))


class RendererRejectTests(unittest.TestCase):
    def test_renderer_rejects_empty_and_malformed(self):
        for raw in ("", "<<<P90_MALFORMED>>>", "{}", "[]"):
            with self.assertRaises(render.SkillError):
                render.render(raw)

    def test_renderer_rejects_unknown_task_and_extra_key(self):
        case = _case("barbell-plate-loading")
        with self.assertRaises(render.SkillError):
            render.render(json.dumps({"task_id": "nope", "lines": [case["input"].splitlines()[0]]}))
        with self.assertRaises(render.SkillError):
            render.render(json.dumps({"task_id": case["task_id"], "lines": ["Entity: X | As of: 2029-01-01"], "extra": 1}))

    def test_renderer_cli_writes_fix_and_exit_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "card.json"
            path.write_text("{}", encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(proc.stdout.startswith("FIX: "))


class GradeShapeTests(unittest.TestCase):
    def test_twenty_dedicated_grade_and_runtime_functions(self):
        self.assertEqual(len(check.GRADE), 20)
        self.assertEqual(len(check.RUNTIME), 20)
        self.assertEqual(set(check.GRADE), set(TASKS))
        self.assertEqual(set(check.RUNTIME), set(TASKS))


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_pass_render_and_both_checker_phases(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for index, case in enumerate(ALL):
                card_path = work / ("card%d.json" % index)
                case_path = work / ("case%d.json" % index)
                out_path = work / ("out%d.txt" % index)
                card_path.write_text(json.dumps(_card(case)), encoding="utf-8")
                payload = {"task_id": case["task_id"], "input": case["input"], "expected": case["expected"]}
                case_path.write_text(json.dumps(payload), encoding="utf-8")
                rendered = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(card_path)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(rendered.returncode, 0, case["id"])
                self.assertEqual(rendered.stdout.strip(), json.dumps(case["expected"], sort_keys=True, separators=(",", ":")))
                out_path.write_text(rendered.stdout, encoding="utf-8")
                for phase in ("runtime", "grade"):
                    checked = subprocess.run(
                        [sys.executable, str(SKILL / "scripts" / "check.py"), phase, "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(checked.returncode, 0, (case["id"], phase, checked.stdout))
                checked = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(checked.returncode, 0, (case["id"], "mode-grade", checked.stdout))


if __name__ == "__main__":
    unittest.main()
