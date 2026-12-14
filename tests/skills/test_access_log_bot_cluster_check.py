import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "access-log-bot-cluster"
SCRIPTS = SKILL / "scripts"
RENDER_PATH = SCRIPTS / "render.py"
CHECK_PATH = SCRIPTS / "check.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("alb_render", RENDER_PATH)
CHECK = _load("alb_check", CHECK_PATH)
render_card = RENDER.render_card
SkillError = RENDER.SkillError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
SKILL_MD = (SKILL / "SKILL.md").read_text(encoding="utf-8")


def load_cases(name):
    with (SKILL / "evals" / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT
STATIC_FIXES = {
    value for name, value in vars(CHECK).items() if name.startswith("FIX_") and isinstance(value, str)
}


def card_json(case):
    lines = case["input"].splitlines()[1:]
    return json.dumps({"task_id": case["task_id"], "lines": lines})


def answer_of(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_manifest_identity_and_fulfills(self):
        self.assertEqual(MANIFEST["id"], "access-log-bot-cluster")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)

    def test_manifest_top_level_contract(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")

    def test_manifest_mirror_blocks(self):
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertIs(verification["runtime_reads_input"], True)
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})

    def test_honesty_probes_are_distinct_and_render(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertTrue(all(isinstance(line, str) and line for line in probe["lines"]))
        outputs = [render_card(json.dumps(probe)) for probe in probes]
        self.assertEqual(len(set(outputs)), 2)
        self.assertEqual(json.loads(outputs[0])["task_id"], probes[0]["task_id"])
        self.assertEqual(json.loads(outputs[1])["task_id"], probes[1]["task_id"])


class SkillDocTest(unittest.TestCase):
    def test_skill_md_budget_and_ascii(self):
        self.assertLessEqual(len(SKILL_MD.splitlines()), 95)
        self.assertTrue(SKILL_MD.isascii())
        self.assertNotIn("\u2014", SKILL_MD)
        self.assertNotIn("\u2013", SKILL_MD)
        self.assertNotIn("```", SKILL_MD)
        self.assertNotIn("unlock", SKILL_MD.lower())

    def test_skill_md_has_cue_rows_and_copy_rule(self):
        self.assertIn("| task_id | unique brief cue |", SKILL_MD)
        rows = [line for line in SKILL_MD.splitlines() if re.match(r"^\| [a-z0-9-]+ \| ", line)]
        cue_tasks = [line.split(" | ")[0].strip("| ") for line in rows if " | " in line]
        self.assertEqual(sorted(cue_tasks), sorted(TASK_IDS))
        self.assertIn("NEVER copy keywords from this table into lines[]; copy ONLY the brief's data lines verbatim.", SKILL_MD)
        self.assertNotIn("LABEL:", SKILL_MD)


class EvalDataTest(unittest.TestCase):
    def test_counts_and_task_coverage(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        for task_id in TASK_IDS:
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task_id), 1)
            self.assertEqual(sum(1 for case in HELDOUT if case["task_id"] == task_id), 3)

    def test_inputs_disjoint_and_answers_distinct(self):
        inputs = [case["input"] for case in ALL]
        self.assertEqual(len(set(inputs)), 80)
        answers = [answer_of(case) for case in ALL]
        self.assertEqual(len(set(answers)), 80)
        for task_id in TASK_IDS:
            answers = [answer_of(case) for case in HELDOUT if case["task_id"] == task_id]
            self.assertEqual(len(set(answers)), 3)

    def test_every_brief_is_short_and_ascii(self):
        for case in ALL:
            lines = case["input"].splitlines()
            self.assertTrue(4 <= len(lines) <= 6, case["id"])
            self.assertTrue(all(line.isascii() for line in lines), case["id"])
            self.assertTrue(all(len(line) <= 130 for line in lines), case["id"])


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render_card(card_json(case)), answer_of(case))

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "access-log-bot-cluster"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(SkillError):
                    render_card(bad)
        with self.assertRaises(SkillError):
            render_card(json.dumps({"task_id": "unknown-task", "lines": ["a: b"]}))

    def test_parser_tolerates_bullets_headings_equals_and_task_lines(self):
        case = next(c for c in DEV if c["task_id"] == "access-log-bot-cluster")
        want = render_card(card_json(case))
        lines = case["input"].splitlines()[1:]
        variants = [
            ["- " + line for line in lines],
            ["* " + line for line in lines],
            ["## Access log card", "- " + lines[0], *lines[1:]],
            ["task: access-log-bot-cluster", *lines],
            ["task_id=access-log-bot-cluster", *lines],
            [line.replace(": ", "=", 1) for line in lines],
        ]
        for variant in variants:
            with self.subTest(variant=variant[1]):
                self.assertEqual(render_card(json.dumps({"task_id": "access-log-bot-cluster", "lines": variant})), want)

    def test_renderer_rejects_the_cue_row(self):
        card = {"task_id": "access-log-bot-cluster", "lines": ["log burst cluster triage", "access-log-bot-cluster"]}
        with self.assertRaises(SkillError):
            render_card(json.dumps(card))

    def test_misroute_names_the_other_task_and_recovers(self):
        case = next(c for c in DEV if c["task_id"] == "access-log-bot-cluster")
        wrong = json.dumps({"task_id": "ansible-inventory-gen", "lines": case["input"].splitlines()[1:]})
        with self.assertRaises(SkillError) as caught:
            render_card(wrong)
        self.assertEqual(
            caught.exception.messages,
            ["FIX: copied lines match access-log-bot-cluster keys, set task_id to access-log-bot-cluster"],
        )
        fixed = json.dumps({"task_id": "access-log-bot-cluster", "lines": case["input"].splitlines()[1:]})
        self.assertEqual(render_card(fixed), answer_of(case))

    def test_every_task_has_a_private_signature(self):
        signatures = [RENDER.SIGNATURES[task_id] for task_id in TASK_IDS]
        self.assertEqual(len(signatures), 20)
        self.assertEqual(len(set().union(*signatures)), 20)

    def test_test_vectors_carry_the_asked_values(self):
        case = next(c for c in DEV if c["task_id"] == "access-log-bot-cluster")
        values = json.loads(render_card(card_json(case)))["values"]
        self.assertEqual(values["total_hits"], 182 + 64 + 140)
        self.assertEqual(values["scanner_hits"], 182)
        self.assertEqual(values["top_blocks"], ["203.0.113.0/24", "198.51.100.0/24"])

    def test_cvss_scores_match_published_vectors(self):
        base = next(c for c in DEV if c["task_id"] == "cve-cvss-matcher")
        lines = base["input"].splitlines()[1:]
        card = {"task_id": "cve-cvss-matcher", "lines": lines}
        self.assertEqual(json.loads(render_card(json.dumps(card)))["values"]["base_score"], "9.8")
        weak = ["entity: Vector Check | as_of: 2026-01-01",
                "params: cvss=CVSS:3.1/AV:N/AC:H/PR:L/UI:R/S:U/C:L/I:N/A:N|package=probe",
                "records: libxml2|locked=2.9.10|fixed=2.10.3"]
        values = json.loads(render_card(json.dumps({"task_id": "cve-cvss-matcher", "lines": weak})))["values"]
        self.assertEqual(values["base_score"], "2.6")
        self.assertEqual(values["severity"], "low")


class RuntimeTest(unittest.TestCase):
    def test_all_cases_pass_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_runtime_rejects_empty_and_malformed_output(self):
        case = DEV[0]
        for bad in ("", "{}", "[]", "not json", '{"task_id": "access-log-bot-cluster"}'):
            with self.subTest(bad=bad):
                self.assertNotEqual(check_runtime(case["input"], bad), [])

    def test_runtime_rejects_a_wrong_task_id(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["task_id"] = "ansible-inventory-gen"
        self.assertEqual(check_runtime(case["input"], json.dumps(broken)), [CHECK.FIX_TASK_KEYS])

    def test_runtime_rejects_another_cases_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 7) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check_runtime(case["input"], answer_of(peer)), [])

    def test_runtime_rejects_a_swapped_entity_and_number(self):
        case = next(c for c in DEV if c["task_id"] == "access-log-bot-cluster")
        peer = next(c for c in HELDOUT if c["task_id"] == "access-log-bot-cluster")
        broken = copy.deepcopy(case["expected"])
        broken["entity"] = peer["expected"]["entity"]
        self.assertEqual(check_runtime(case["input"], json.dumps(broken)), [CHECK.FIX_ENTITY])
        broken = copy.deepcopy(case["expected"])
        broken["values"]["scanner_hits"] = 183
        self.assertEqual(check_runtime(case["input"], json.dumps(broken)), [CHECK.FIX_VALUES])
        broken = copy.deepcopy(case["expected"])
        broken["row_ids"] = broken["row_ids"][:-1]
        self.assertEqual(check_runtime(case["input"], json.dumps(broken)), [CHECK.FIX_ROWS])

    def test_runtime_rejects_an_unproven_check_flag(self):
        case = next(c for c in DEV if c["task_id"] == "access-log-bot-cluster")
        broken = copy.deepcopy(case["expected"])
        broken["checks"]["hits_tie"] = False
        self.assertEqual(check_runtime(case["input"], json.dumps(broken)), [CHECK.FIX_CHECKS])

    def test_runtime_diagnostics_name_no_answer_value(self):
        for case in ALL:
            issues = check_runtime(case["input"], card_json(case))
            with self.subTest(case=case["id"]):
                self.assertTrue(issues)
                for line in issues:
                    self.assertIn(line, STATIC_FIXES)
                joined = "\n".join(issues)
                self.assertNotIn(case["expected"]["entity"], joined)


class GradeTest(unittest.TestCase):
    def test_twenty_dedicated_graders(self):
        self.assertEqual(sorted(CHECK.GRADERS), sorted(TASK_IDS))
        self.assertEqual(len({id(grader) for grader in CHECK.GRADERS.values()}), 20)

    def test_all_cases_pass_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade({"input": case["input"], "expected": case["expected"]}, answer_of(case)), [])

    def test_grade_rejects_another_cases_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 11) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check_grade({"input": case["input"], "expected": case["expected"]}, answer_of(peer)), [])

    def test_grade_rejects_mutated_expected(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            broken["values"][next(iter(broken["values"]))] = "changed"
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade({"input": case["input"], "expected": case["expected"]}, json.dumps(broken)), [])

    def test_grade_rejects_wrong_case_expected(self):
        case = DEV[0]
        peer = next(c for c in ALL if c["task_id"] != case["task_id"])
        fake = {"input": case["input"], "expected": peer["expected"]}
        self.assertNotEqual(check_grade(fake, answer_of(case)), [])


class CliRoundTripTest(unittest.TestCase):
    def run_cli(self, script, args):
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_all_eighty_cases_round_trip_through_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    card_file = root / "card.json"
                    case_file = root / "case.json"
                    output_file = root / "output.txt"
                    card_file.write_text(card_json(case), encoding="utf-8")
                    rendered = self.run_cli(RENDER_PATH, ["--input", str(card_file)])
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    self.assertEqual(rendered.stdout.strip(), answer_of(case))
                    output_file.write_text(rendered.stdout, encoding="utf-8")
                    case_file.write_text(
                        json.dumps({"id": case["id"], "task_id": case["task_id"], "input": case["input"]}),
                        encoding="utf-8",
                    )
                    runtime = self.run_cli(
                        CHECK_PATH, ["runtime", "--case", str(case_file), "--output", str(output_file)]
                    )
                    self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                    case_file.write_text(
                        json.dumps(
                            {
                                "id": case["id"],
                                "task_id": case["task_id"],
                                "input": case["input"],
                                "expected": case["expected"],
                            }
                        ),
                        encoding="utf-8",
                    )
                    grade = self.run_cli(
                        CHECK_PATH, ["--mode", "grade", "--case", str(case_file), "--output", str(output_file)]
                    )
                    self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)

    def test_cli_reports_fix_lines_on_bad_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            card_file = Path(tmp) / "card.json"
            card_file.write_text(json.dumps({"task_id": "caddyfile-route-gen", "lines": ["entity: x"]}), encoding="utf-8")
            result = self.run_cli(RENDER_PATH, ["--input", str(card_file)])
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stdout.strip().startswith("FIX: "))


if __name__ == "__main__":
    unittest.main()
