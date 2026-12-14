import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "hr-immig-itar-ear-deemed-export"
SCRIPTS = SKILL / "scripts"
EVALS = SKILL / "evals"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("hr_brief_render", SCRIPTS / "render.py")
CHECK = _load("hr_brief_check", SCRIPTS / "check.py")
render = RENDER.render
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS
PARAM_KEYS = RENDER.PARAM_KEYS
ROW_KEYS = RENDER.ROW_KEYS

MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def card_of(case):
    return json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()})


def expected_of(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


def run_script(args, raw_text=None, case=None, output=None):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        command = [sys.executable]
        if raw_text is not None:
            raw = tmp / "raw.txt"
            raw.write_text(raw_text, encoding="utf-8")
            command += [str(SCRIPTS / "render.py"), "--input", str(raw)]
        else:
            case_file = tmp / "case.json"
            out_file = tmp / "out.txt"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            out_file.write_text(output, encoding="utf-8")
            command += [str(SCRIPTS / "check.py"), *args, "--case", str(case_file), "--output", str(out_file)]
        return subprocess.run(command, capture_output=True, text=True)


class ManifestTest(unittest.TestCase):
    def test_flat_required_keys(self):
        for key in (
            "id", "version", "title", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
        ):
            self.assertIn(key, MANIFEST)
        self.assertEqual(MANIFEST["id"], "hr-immig-itar-ear-deemed-export")
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertIs(MANIFEST["think"], False)
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")

    def test_fulfills_are_exact_spec_order(self):
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(len(set(MANIFEST["fulfills"])), 20)

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_mirrored_blocks(self):
        self.assertEqual(MANIFEST["model_requirements"]["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertIs(verification["runtime_reads_input"], True)
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_probes_are_two_distinct_tasks_with_distinct_renders(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        outputs = []
        for probe in probes:
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            out = render(json.dumps(probe))
            self.assertEqual(json.loads(out)["task_id"], probe["task_id"])
            outputs.append(out)
        self.assertEqual(len(set(outputs)), 2)

    def test_skill_md_limits(self):
        lines = SKILL_TEXT.splitlines()
        self.assertLessEqual(len(lines), 85)
        self.assertTrue(SKILL_TEXT.isascii())
        self.assertNotIn("```", SKILL_TEXT)
        self.assertNotIn("\u2013", SKILL_TEXT)
        self.assertNotIn("\u2014", SKILL_TEXT)
        self.assertNotIn("unlock", SKILL_TEXT.lower())
        self.assertIn(
            "NEVER copy words or rows from this table into lines[]; copy only the exact lines from the user's input.",
            SKILL_TEXT,
        )
        self.assertIn("Return JSON with keys task_id and lines.", SKILL_TEXT)

    def test_cue_table_has_every_row(self):
        for task_id in TASK_IDS:
            self.assertIn("| " + task_id + " |", SKILL_TEXT)
        for case in DEV:
            cue = case["input"].splitlines()[0][len("Task: "):]
            self.assertIn("| " + cue + " |", SKILL_TEXT)


class BriefFormatTest(unittest.TestCase):
    def test_uniform_four_line_briefs(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                text = case["input"]
                lines = text.splitlines()
                self.assertEqual(len(lines), 4)
                self.assertLessEqual(len(text), 195)
                self.assertTrue(text.isascii())
                self.assertTrue(lines[0].startswith("Task: "))
                self.assertRegex(lines[1], r"^Entity: .+ \| Date: \d{4}-\d{2}-\d{2}$")
                self.assertRegex(lines[2], r"^[a-z][a-z0-9_]*: ")
                self.assertRegex(lines[3], r"^[a-z][a-z0-9_]*: ")
                self.assertNotIn("<", text)
                self.assertNotIn(">", text)

    def test_param_and_row_keys_are_unique_per_task(self):
        param_keys = {}
        row_keys = {}
        for case in ALL:
            lines = case["input"].splitlines()
            pkey = lines[2].split(":", 1)[0]
            rkey = lines[3].split(":", 1)[0]
            param_keys.setdefault(pkey, set()).add(case["task_id"])
            row_keys.setdefault(rkey, set()).add(case["task_id"])
        self.assertEqual(len(param_keys), 20)
        self.assertEqual(len(row_keys), 20)
        for mapping in (param_keys, row_keys):
            self.assertTrue(all(len(tasks) == 1 for tasks in mapping.values()))
        for case in ALL:
            lines = case["input"].splitlines()
            pkey = lines[2].split(":", 1)[0]
            rkey = lines[3].split(":", 1)[0]
            self.assertEqual(PARAM_KEYS[pkey], case["task_id"])
            self.assertEqual(ROW_KEYS[rkey], case["task_id"])

    def test_split_sizes_and_disjoint_inputs(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        for task_id in TASK_IDS:
            self.assertEqual(sum(1 for c in DEV if c["task_id"] == task_id), 1)
            self.assertEqual(sum(1 for c in HELDOUT if c["task_id"] == task_id), 3)
        inputs = [c["input"] for c in ALL]
        self.assertEqual(len(inputs), len(set(inputs)))
        dev_inputs = {c["input"] for c in DEV}
        self.assertFalse(dev_inputs & {c["input"] for c in HELDOUT})

    def test_heldout_expected_distinct_per_task(self):
        for task_id in TASK_IDS:
            answers = {expected_of(c) for c in HELDOUT if c["task_id"] == task_id}
            self.assertEqual(len(answers), 3)

    def test_task_id_matches_expected(self):
        for case in ALL:
            self.assertEqual(case["expected"]["task_id"], case["task_id"])
            self.assertEqual(json.loads(card_of(case))["task_id"], case["task_id"])


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(card_of(case)), expected_of(case))

    def test_every_output_is_canonical_two_key_card(self):
        for case in ALL:
            out = render(card_of(case))
            self.assertEqual(out, json.dumps(json.loads(out), sort_keys=True, separators=(",", ":")))
            self.assertEqual(set(json.loads(out)), {"task_id", "lines"})
            self.assertLessEqual(len(json.loads(out)["lines"]), 16)

    def test_misroute_names_the_right_task(self):
        case = DEV[0]
        wrong = json.dumps({"task_id": "hr-jd-ote-commission-clarity", "lines": case["input"].splitlines()})
        with self.assertRaises(RENDER.BriefError) as ctx:
            render(wrong)
        self.assertIn("FIX: set task_id to hr-immig-itar-ear-deemed-export", str(ctx.exception))

    def test_renderer_rejects_empty_malformed_and_empty_object(self):
        for raw in ("", "<<<P90_MALFORMED>>>", "{}", '{"task_id": "x"}'):
            with self.assertRaises(RENDER.BriefError):
                render(raw)


class ParserToleranceTest(unittest.TestCase):
    def test_bullets_and_bare_heading_are_tolerated(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        card = {"task_id": case["task_id"], "lines": ["Export gate audit", *[f"- {line}" for line in lines]]}
        out = json.loads(render(json.dumps(card)))
        self.assertEqual(out["lines"][:4], lines)
        self.assertEqual(out["task_id"], case["task_id"])

    def test_equals_separator_is_tolerated(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[2] = lines[2].replace(": ", "=", 1)
        lines[3] = lines[3].replace(": ", "=", 1)
        out = json.loads(render(json.dumps({"task_id": case["task_id"], "lines": lines})))
        self.assertEqual(out["task_id"], case["task_id"])
        self.assertEqual(out["lines"][4:], case["expected"]["lines"][4:])

    def test_entity_prefix_can_be_dropped(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[1] = lines[1][len("Entity: "):]
        out = json.loads(render(json.dumps({"task_id": case["task_id"], "lines": lines})))
        self.assertEqual(out["task_id"], case["task_id"])
        self.assertEqual(out["lines"][4:], case["expected"]["lines"][4:])

    def test_entity_and_date_prefixes_can_both_drop(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[1] = lines[1][len("Entity: "):].replace(" | Date: ", " | ")
        out = json.loads(render(json.dumps({"task_id": case["task_id"], "lines": lines})))
        self.assertEqual(out["task_id"], case["task_id"])
        self.assertEqual(out["lines"][4:], case["expected"]["lines"][4:])

    def test_task_line_can_be_omitted(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        out = json.loads(render(json.dumps({"task_id": case["task_id"], "lines": lines[1:]})))
        self.assertEqual(out["task_id"], case["task_id"])
        self.assertEqual(out["lines"], case["expected"]["lines"])

    def test_task_line_may_name_the_task_id(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[0] = "Task: " + case["task_id"]
        out = json.loads(render(json.dumps({"task_id": case["task_id"], "lines": lines})))
        self.assertEqual(out["task_id"], case["task_id"])

    def test_angle_placeholder_is_rejected(self):
        case = DEV[1]
        lines = case["input"].splitlines()
        lines[2] = "l1_params: <need>; span=1095"
        with self.assertRaises(RENDER.BriefError):
            render(json.dumps({"task_id": case["task_id"], "lines": lines}))

    def test_wrong_line_count_is_rejected(self):
        case = DEV[0]
        with self.assertRaises(RENDER.BriefError):
            render(json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()[:3]}))


class PrefixDropRuntimeTest(unittest.TestCase):
    def test_runtime_accepts_dropped_entity_prefix(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        lines[1] = lines[1][len("Entity: "):]
        output = render(json.dumps({"task_id": case["task_id"], "lines": lines}))
        self.assertEqual(check_runtime(case["input"], output), [])

    def test_runtime_accepts_omitted_task_line(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        output = render(json.dumps({"task_id": case["task_id"], "lines": lines[1:]}))
        self.assertEqual(check_runtime(case["input"], output), [])

    def test_runtime_accepts_entity_and_date_without_prefixes(self):
        case = DEV[2]
        lines = case["input"].splitlines()
        lines[1] = lines[1][len("Entity: "):].replace(" | Date: ", " | ")
        output = render(json.dumps({"task_id": case["task_id"], "lines": lines}))
        self.assertEqual(check_runtime(case["input"], output), [])


class CliRoundTripTest(unittest.TestCase):
    def test_eighty_cli_round_trips(self):
        passed = 0
        for case in ALL:
            with self.subTest(case=case["id"]):
                rendered = run_script([], raw_text=card_of(case))
                self.assertEqual(rendered.returncode, 0, rendered.stderr)
                self.assertEqual(rendered.stdout.strip(), expected_of(case))
                runtime = run_script(["runtime"], case=case, output=rendered.stdout)
                self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                grade = run_script(["grade"], case=case, output=rendered.stdout)
                self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
                passed += 1
        self.assertEqual(passed, 80)

    def test_mode_flag_matches_positional_phase(self):
        case = HELDOUT[-1]
        output = render(card_of(case))
        for phase in ("runtime", "grade"):
            positional = run_script([phase], case=case, output=output)
            flagged = run_script(["--mode", phase], case=case, output=output)
            self.assertEqual(positional.returncode, 0)
            self.assertEqual(flagged.returncode, 0)
            self.assertEqual(positional.stdout, flagged.stdout)


class NegativeTest(unittest.TestCase):
    def _mutate(self, mutate):
        case = HELDOUT[0]
        card = json.loads(render(card_of(case)))
        mutate(card)
        return case, json.dumps(card)

    def test_wrong_computed_value_fails_both_phases(self):
        def mutate(card):
            card["lines"][4] = card["lines"][4] + " drift=1"
        case, text = self._mutate(mutate)
        self.assertTrue(check_runtime(case["input"], text))
        self.assertTrue(check_grade(case, text))

    def test_dropped_computed_row_fails(self):
        case, text = self._mutate(lambda card: card["lines"].pop())
        self.assertTrue(check_runtime(case["input"], text))
        self.assertTrue(check_grade(case, text))

    def test_altered_copy_line_fails(self):
        def mutate(card):
            card["lines"][1] = re.sub(r"Date: \d{4}-\d{2}-\d{2}", "Date: 2030-01-01", card["lines"][1])
        case, text = self._mutate(mutate)
        self.assertTrue(check_runtime(case["input"], text))
        self.assertTrue(check_grade(case, text))

    def test_wrong_task_id_fails(self):
        def mutate(card):
            card["task_id"] = "hr-jd-ote-commission-clarity"
        case, text = self._mutate(mutate)
        self.assertTrue(check_runtime(case["input"], text))
        self.assertTrue(check_grade(case, text))

    def test_extra_key_fails(self):
        def mutate(card):
            card["proof"] = "deadbeef"
        case, text = self._mutate(mutate)
        self.assertTrue(check_runtime(case["input"], text))
        self.assertTrue(check_grade(case, text))

    def test_grade_rejects_another_case_answer(self):
        case = DEV[0]
        other = HELDOUT[1]
        text = render(card_of(other))
        self.assertTrue(check_grade(case, text))

    def test_runtime_is_case_blind_on_shape_errors(self):
        texts = {tuple(check_runtime(c["input"], "")) for c in (DEV[0], DEV[7], HELDOUT[-1])}
        self.assertEqual(len(texts), 1)


if __name__ == "__main__":
    unittest.main()
