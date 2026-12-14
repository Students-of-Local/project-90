import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ID = "leg-ip-escrow-verification-fee"
SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / SKILL_ID / "scripts"
SKILL_DIR = SCRIPTS.parent
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name):
    spec = importlib.util.spec_from_file_location("leg_ip_escrow_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
Misroute = RENDER.Misroute
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def card_of(case):
    return json.loads(case["input"])


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def answer_of(case):
    return compact(case["expected"])


def run_cli(args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)


def write_text(path, text):
    path.write_text(text, encoding="utf-8")


def card_raw(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": lines}, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_manifest_identity_and_budget(self):
        self.assertEqual(MANIFEST["id"], SKILL_ID)
        self.assertIsInstance(MANIFEST["name"], str)
        self.assertTrue(MANIFEST["name"].strip())
        self.assertNotEqual(MANIFEST["name"], MANIFEST["id"])
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 256)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 256, "think": False})
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])

    def test_fulfills_is_exact_spec_order(self):
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(len(set(MANIFEST["fulfills"])), 20)

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"], {"type": "string", "enum": list(TASK_IDS)})
        self.assertEqual(
            schema["properties"]["lines"],
            {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 16},
        )

    def test_honesty_probes_are_two_distinct_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        known = {case["input"] for case in ALL} | {compact(case["expected"]) for case in ALL}
        rendered = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            raw = card_raw(probe["task_id"], probe["lines"])
            self.assertNotIn(raw, known)
            self.assertEqual(json.loads(render(raw))["task_id"], probe["task_id"])
            rendered.append(render(raw))
        self.assertEqual(len(set(rendered)), 2)


class SkillFileTest(unittest.TestCase):
    def test_skill_file_contract(self):
        text = (SKILL_DIR / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertGreaterEqual(len(text.splitlines()), 65)
        self.assertLessEqual(len(text.splitlines()), 90)
        self.assertTrue(text.isascii())
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertIn(
            "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.",
            text,
        )
        self.assertEqual(text.count("| leg-"), 20)

    def test_cue_table_matches_every_brief(self):
        cues = {}
        for line in (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0] in TASK_IDS:
                cues[cells[0]] = cells[1]
        self.assertEqual(set(cues), set(TASK_IDS))
        self.assertEqual(len(set(cues.values())), 20)
        for case in ALL:
            self.assertEqual(card_of(case)["lines"][0], "Task: " + cues[case["task_id"]])


class CorpusTest(unittest.TestCase):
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

    def test_inputs_entities_dates_and_expected_are_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({compact(case["expected"]) for case in ALL}), 80)
        self.assertEqual(len({card_of(case)["lines"][1] for case in ALL}), 80)
        dates = {card_of(case)["lines"][1].split("Date: ")[1] for case in ALL}
        self.assertEqual(len(dates), 80)
        for task in TASK_IDS:
            rows = {compact(case["expected"]) for case in HELDOUT if case["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_briefs_are_four_short_ascii_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertEqual(len(card["lines"]), 4)
                self.assertLessEqual(sum(len(line) for line in card["lines"]) + 3, 190)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertEqual(card["lines"][0], "Task: " + RENDER.CUES[card["task_id"]])
                self.assertTrue(card["lines"][1].startswith("Entity: "))
                self.assertRegex(card["lines"][1], r"\| Date: \d{4}-\d{2}-\d{2}$")
                self.assertTrue(card["lines"][2].startswith(RENDER.PARAM_KEY[card["task_id"]] + ": "))
                self.assertIn("=", card["lines"][2])
                self.assertTrue(card["lines"][3].startswith(RENDER.RECORD_KEY[card["task_id"]] + ": "))
                self.assertGreaterEqual(len(card["lines"][3].split(": ", 1)[1].split(";")), 3)

    def test_keys_are_globally_unique(self):
        self.assertEqual(len(set(RENDER.PARAM_KEY.values())), 20)
        self.assertEqual(len(set(RENDER.RECORD_KEY.values())), 20)
        self.assertEqual(len({RENDER.CUES[task] for task in TASK_IDS}), 20)
        self.assertEqual(len(set(RENDER.PARAM_KEY.values()) | set(RENDER.RECORD_KEY.values())), 40)

    def test_expected_rows_match_grade_fields(self):
        for case in ALL:
            expected = case["expected"]
            with self.subTest(case=case["id"]):
                self.assertEqual(set(expected), {"task_id", "lines", "proof"})
                self.assertEqual(expected["task_id"], case["task_id"])
                labels = [line.split(": ", 1)[0] for line in expected["lines"]]
                self.assertEqual(tuple(labels), CHECK.GRADE_FIELDS[case["task_id"]])
                self.assertEqual(expected["proof"], RENDER.proof_of(case["task_id"], expected["lines"]))


class RenderTest(unittest.TestCase):
    def test_every_case_renders_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "leg-ip-escrow-verification-fee"}'):
            with self.subTest(bad=bad[:20]):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(card_raw("unknown-task", ["A: b"]))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["A: b"], "extra": 1}))
        with self.assertRaises(CardError):
            render(card_raw(TASK_IDS[0], ["Task: escrow verification"]))
        with self.assertRaises(CardError):
            render(card_raw(TASK_IDS[0], ["Task: escrow verification", "Entity: A | Date: 2026-01-01", "Escrow: cadence=90", "Deposits: <ID>|0|1|1"]))


class ParserToleranceTest(unittest.TestCase):
    def setUp(self):
        self.case = DEV[0]
        self.card = card_of(self.case)
        self.lines = self.card["lines"]
        self.answer = answer_of(self.case)

    def assertRenders(self, lines, task_id=None):
        raw = card_raw(task_id or self.case["task_id"], lines)
        self.assertEqual(render(raw), self.answer)

    def test_task_line_accepts_task_id(self):
        self.assertRenders(["Task: " + self.case["task_id"]] + self.lines[1:])

    def test_task_line_can_be_omitted(self):
        self.assertRenders(self.lines[1:])

    def test_bare_cue_line(self):
        self.assertRenders([self.card["lines"][0].split(": ", 1)[1].capitalize()] + self.lines[1:])

    def test_dropped_entity_prefix(self):
        self.assertRenders([self.lines[0], self.lines[1].replace("Entity: ", "", 1)] + self.lines[2:])

    def test_dropped_date_prefix(self):
        self.assertRenders([self.lines[0], self.lines[1].replace("Date: ", "", 1)] + self.lines[2:])

    def test_release_date_label(self):
        self.assertRenders([self.lines[0], self.lines[1].replace("Date: ", "Release date: ", 1)] + self.lines[2:])

    def test_separate_entity_and_date_lines(self):
        name, day = self.lines[1].split(" | Date: ")
        self.assertRenders([self.lines[0], name, "Date: " + day] + self.lines[2:])

    def test_equals_labels(self):
        lines = list(self.lines)
        lines[1] = lines[1].replace("Entity: ", "Entity=", 1)
        lines[2] = lines[2].replace("Escrow: ", "Escrow=", 1)
        lines[3] = lines[3].replace("Deposits: ", "Deposits=", 1)
        self.assertRenders(lines)

    def test_dropped_params_and_data_labels(self):
        lines = [self.lines[0], self.lines[1], self.lines[2].split(": ", 1)[1], self.lines[3].split(": ", 1)[1]]
        self.assertRenders(lines)

    def test_wrapped_params_line(self):
        head, tail = self.lines[2].split("; ", 1)
        self.assertRenders([self.lines[0], self.lines[1], head + ";", tail, self.lines[3]])

    def test_wrapped_records_line(self):
        head, tail = self.lines[3].rsplit("; ", 1)
        self.assertRenders([self.lines[0], self.lines[1], self.lines[2], head + ";", tail])

    def test_bullets_and_blank_lines(self):
        self.assertRenders(["- " + self.lines[0], "", "  " + self.lines[1], "", "* " + self.lines[2], self.lines[3]])

    def test_misroute_names_the_owner(self):
        other = HELDOUT[5]
        with self.assertRaises(Misroute) as caught:
            render(card_raw(self.case["task_id"], card_of(other)["lines"]))
        self.assertIn("set task_id to " + other["task_id"], str(caught.exception))


class CheckerTest(unittest.TestCase):
    def test_runtime_and_grade_accept_every_expected_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                text = answer_of(case)
                self.assertEqual(check_runtime(case["input"], text), [])
                self.assertEqual(check_grade(case, text), [])

    def test_tampered_value_is_rejected(self):
        case = DEV[0]
        card = json.loads(answer_of(case))
        parts = card["lines"][4].split(": ", 1)
        card["lines"][4] = parts[0] + ": " + parts[1] + "9"
        card["proof"] = RENDER.proof_of(card["task_id"], card["lines"])
        issues = check_runtime(case["input"], compact(card))
        self.assertTrue(issues)
        self.assertTrue(all(line.startswith("FIX:") for line in issues))
        self.assertTrue(check_grade(case, compact(card)))

    def test_tampered_proof_is_rejected(self):
        case = DEV[0]
        card = json.loads(answer_of(case))
        card["proof"] = "0" * 16
        self.assertTrue(check_runtime(case["input"], compact(card)))

    def test_wrong_task_and_extra_key_are_rejected(self):
        case = DEV[0]
        card = json.loads(answer_of(case))
        card["task_id"] = TASK_IDS[1]
        self.assertTrue(check_runtime(case["input"], compact(card)))
        card = json.loads(answer_of(case))
        card["extra"] = 1
        self.assertTrue(check_runtime(case["input"], compact(card)))

    def test_empty_and_garbage_are_rejected(self):
        case = DEV[0]
        for bad in ("", "{}", "not json", "[]", '{"task_id":"' + TASK_IDS[0] + '","lines":[]}'):
            self.assertTrue(check_runtime(case["input"], bad))

    def test_runtime_does_not_use_expected(self):
        case = DEV[0]
        stripped = {"input": case["input"]}
        self.assertEqual(check_runtime(stripped["input"], answer_of(case)), [])
        card = json.loads(answer_of(case))
        card["lines"][3] = card["lines"][3] + "9"
        card["proof"] = RENDER.proof_of(card["task_id"], card["lines"])
        self.assertTrue(check_runtime(stripped["input"], compact(card)))


class CliRoundTripTest(unittest.TestCase):
    def test_all_eighty_cases_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    card_path = folder / "card.json"
                    out_path = folder / "output.json"
                    case_path = folder / "case.json"
                    write_text(card_path, case["input"])
                    result = run_cli([str(SCRIPTS / "render.py"), "--input", str(card_path)])
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), answer_of(case))
                    write_text(out_path, result.stdout)
                    write_text(case_path, json.dumps(case))
                    runtime = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)])
                    self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                    self.assertEqual(runtime.stdout.strip(), "PASS")
                    grade = run_cli([str(SCRIPTS / "check.py"), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
                    self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
                    self.assertEqual(grade.stdout.strip(), "PASS")

    def test_cli_reports_a_tampered_card(self):
        case = DEV[0]
        card = json.loads(answer_of(case))
        card["lines"][3] = card["lines"][3] + "9"
        card["proof"] = RENDER.proof_of(card["task_id"], card["lines"])
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            case_path = folder / "case.json"
            out_path = folder / "output.json"
            write_text(case_path, json.dumps(case))
            write_text(out_path, compact(card))
            result = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stdout.startswith("FIX:"))
            self.assertNotIn("PASS", result.stdout)

    def test_cli_misroute_reports_fix(self):
        case = DEV[0]
        other = HELDOUT[7]
        with tempfile.TemporaryDirectory() as tmp:
            card_path = Path(tmp) / "card.json"
            write_text(card_path, card_raw(case["task_id"], card_of(other)["lines"]))
            result = run_cli([str(SCRIPTS / "render.py"), "--input", str(card_path)])
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), "FIX: set task_id to " + other["task_id"])


if __name__ == "__main__":
    unittest.main()
